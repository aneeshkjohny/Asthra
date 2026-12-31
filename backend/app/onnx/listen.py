"""Speech in text, with a model of the Whisper family: https://github.com/openai/whisper

Such a model hears 30 seconds at once. Its encoder gets them as a spectrogram, and its decoder is asked
for one word (or a part of one) after the other. Some of its "words" are times.
"""
import json
import math
import wave
import zlib
from collections.abc import Callable, Iterator
from typing import Any

import numpy as np

from .base import Unusable

RATE = 16_000  # values a second
_STEP, _WINDOW = 160, 400  # values: a column of the spectrogram each 10 ms, from 25 ms
_PIECE = 3000  # columns: 30 seconds
_SHORTEST = 100  # columns: what is left at the end and is shorter was already heard
_MOST = 224  # words in a piece
_FURTHER = 1.0  # seconds: a piece has to get so far, or it is not heard again from there
_FIRST_TIME = 50  # a piece begins with a time of at most a second, in steps of 20 ms
_QUIET = 1e-4  # as a share of the loudest that there can be
_LIVELY = 2.0  # so many times louder than its quiet moments is speech, but no noise or tone
_WARMTH = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)  # more and more chance, if a result cannot be right:
_UNSURE, _REPEATS, _SILENT = -1.0, 2.4, 0.6  # less sure, repeating itself more, or likely silence
Values = Any  # a NumPy array


def filters(bands: int) -> Values:
    """How much each frequency counts for each of the bands, which are narrow where we hear best."""
    def hertz(mel: Values) -> Values:  # the scale of Slaney's Auditory Toolbox
        return np.where(mel < 15, mel * 200 / 3, 1000 * np.exp((mel - 15) * math.log(6.4) / 27))
    edges = hertz(np.linspace(0, 15 + 27 * math.log(8) / math.log(6.4), bands + 2))
    low, middle, high = edges[:-2, None], edges[1:-1, None], edges[2:, None]
    frequencies = np.fft.rfftfreq(_WINDOW, 1 / RATE)
    slopes = np.minimum((frequencies - low) / (middle - low), (high - frequencies) / (high - middle))
    return (np.maximum(0, slopes) * 2 / (high - low)).astype(np.float32)


def spectrogram(sound: Values, bands: int) -> Values:
    """How loud each band is in each step, as the models know it."""
    sound = np.pad(sound, _WINDOW // 2, mode="reflect")
    windows = np.lib.stride_tricks.sliding_window_view(sound, _WINDOW)[::_STEP][:-1]
    shape, weights = np.hanning(_WINDOW + 1)[:-1].astype(np.float32), filters(bands)
    parts = [weights @ (np.abs(np.fft.rfft(windows[i:i + _PIECE] * shape)) ** 2).T.astype(np.float32)
             for i in range(0, len(windows), _PIECE)]  # all at once would need much memory
    loudness = np.log10(np.maximum(np.concatenate(parts, axis=1), 1e-10))
    return ((np.maximum(loudness, loudness.max() - 8) + 4) / 4).astype(np.float32)


def is_lively(sound: Values) -> bool:
    """Whether somebody could be speaking. For silence and noise, these models make something up."""
    tenth = RATE // 10
    if len(sound) < 2 * tenth:
        return False
    loudness = np.sqrt((sound[:len(sound) // tenth * tenth].reshape(-1, tenth) ** 2).mean(axis=1))
    return bool(loudness.max() > max(_QUIET, _LIVELY * np.percentile(loudness, 10)))


def _bytes() -> dict[str, int]:
    """The files write each byte of a word as a character that can be seen."""
    seen = [*range(33, 127), *range(161, 173), *range(174, 256)]
    others = [byte for byte in range(256) if byte not in seen]
    return {chr(byte): byte for byte in seen} | {chr(256 + i): byte for i, byte in enumerate(others)}


def _likelihoods(scores: Values) -> Values:
    """Of all words, as logarithms."""
    scores = scores - scores.max()
    return scores - np.log(np.exp(scores).sum())


class Whisper:
    """`load` opens an ONNX file."""

    def __init__(self, files: dict[str, str], load: Callable[[str], Any]) -> None:
        self.encoder, self.decoder = load(files["encoder"]), load(files["decoder"])
        try:
            about, usual, words = (self._read(files[name])
                                   for name in ("config", "generation_config", "tokenizer"))
            self.bands = int(about["num_mel_bins"])
            self.heads = int(about["decoder_attention_heads"])
            self.width = int(about["d_model"]) // self.heads
            ids = words["model"]["vocab"] | {word["content"]: word["id"] for word in words["added_tokens"]}
            self.words = {int(i): str(word) for word, i in ids.items()}
            self.start, self.end = ids["<|startoftranscript|>"], ids["<|endoftext|>"]
            self.no_times, self.write = ids["<|notimestamps|>"], ids["<|transcribe|>"]
            self.silence = ids.get("<|nospeech|>", ids.get("<|nocaptions|>"))
            self.never = [int(i) for i in usual.get("suppress_tokens") or [] if int(i) != self.end]
            self.languages = {str(code)[2:-2]: int(i) for code, i in (usual.get("lang_to_id") or {}).items()}
            self.memory = [i.name for i in self.decoder.get_inputs() if i.name.startswith("past_key_values.")]
            if not (0 < self.bands < 1000 and self.width > 0 and self.memory):
                raise ValueError("This is another kind of model")
        except (LookupError, ValueError, TypeError, AttributeError, ZeroDivisionError) as e:
            raise Unusable("is damaged, or is no Whisper model of the kind that Asthra can use.") from e
        self.outputs = [output.name for output in self.decoder.get_outputs()]
        self.first_time = self.no_times + 1
        self.bytes = _bytes()

    @staticmethod
    def _read(path: str) -> Any:
        with open(path, encoding="utf-8") as file:
            return json.load(file)

    def _text(self, ids: list[int]) -> str:
        """A character can have several bytes, and these can be in different words."""
        letters = "".join(self.words.get(i, "") for i in ids if i < self.end)
        return bytes(self.bytes[c] for c in letters if c in self.bytes).decode("utf-8", "replace")

    def _ask(self, ids: list[int], heard: Values, memory: dict[str, Values] | None) -> tuple[Values, Any]:
        """How likely each word is after each of these, and what the decoder wants to get back next time."""
        first = memory is None
        if memory is None:
            memory = {name: np.zeros((1, self.heads, 0, self.width), np.float32) for name in self.memory}
        found = self.decoder.run(None, {
            "input_ids": np.array([ids], np.int64), "encoder_hidden_states": heard,
            "use_cache_branch": np.array([not first]), **memory})
        by_name = dict(zip(self.outputs, found, strict=True))
        # What it keeps of the sound comes only once.
        memory = {name: by_name[name.replace("past_key_values", "present")]
                  if first or ".decoder." in name else old for name, old in memory.items()}
        return by_name["logits"][0], memory

    def _language(self, heard: Values) -> str:
        scores, _ = self._ask([self.start], heard, None)
        return max(self.languages, key=lambda code: scores[0][self.languages[code]])

    def _allowed(self, scores: Values, ids: list[int]) -> Values:
        """Times come in pairs, the end of one sentence and the start of the next, and never go back."""
        scores = scores.astype(np.float64)
        scores[[*self.never, self.no_times]] = -np.inf
        scores[self.end + 1:self.first_time] = -np.inf
        times = [i for i in ids if i >= self.first_time]
        if not ids:
            scores[:self.first_time] = -np.inf
            scores[self.first_time + _FIRST_TIME + 1:] = -np.inf
        elif ids[-1] >= self.first_time:
            single = len(ids) > 1 and ids[-2] < self.first_time
            if single:
                scores[:self.end] = -np.inf
                scores[self.first_time:times[-1]] = -np.inf
            else:
                scores[self.first_time:] = -np.inf
        else:
            scores[self.first_time:times[-1] + 1] = -np.inf
        chances = _likelihoods(scores)
        if ids and np.log(np.exp(chances[self.first_time:]).sum() + 1e-30) > chances[:self.first_time].max():
            chances[:self.first_time] = -np.inf  # some time is more likely than any word
            chances = _likelihoods(chances)
        return chances

    def _write(self, heard: Values, language: str, warmth: float,
               chance: Any) -> tuple[list[int], float, float]:
        """The words and times of a piece, how sure the model is of them, and how likely silence is."""
        prompt = [self.start, self.languages[language], self.write] if self.languages else [self.start]
        scores, memory = self._ask(prompt, heard, None)
        silent = float(np.exp(_likelihoods(scores[0])[self.silence])) if self.silence else 0.0
        ids: list[int] = []
        total = 0.0
        while len(ids) < _MOST:
            chances = self._allowed(scores[-1], ids)
            if warmth:
                shares = np.exp((chances - chances.max()) / warmth)
                word = int(chance.choice(len(shares), p=shares / shares.sum()))
            else:
                word = int(chances.argmax())
            total += float(chances[word])
            if word == self.end:
                break
            ids.append(word)
            scores, memory = self._ask([word], heard, memory)
        return ids, total / (len(ids) + 1), silent

    def _best(self, heard: Values, language: str, chance: Any) -> list[int]:
        """Again with more chance if it cannot be right. Nothing if it is likely silence."""
        ids: list[int] = []
        for warmth in _WARMTH:
            ids, sure, silent = self._write(heard, language, warmth, chance)
            if silent > _SILENT and sure < _UNSURE:
                return []
            text = self._text(ids).encode()
            if sure >= _UNSURE and len(text) <= _REPEATS * len(zlib.compress(text)):
                break
        return ids

    def _sentences(self, ids: list[int], length: float) -> tuple[list[tuple[float, float, str]], float]:
        """Those of a piece, in seconds, and up to where it was understood."""
        found: list[tuple[float, float, str]] = []
        words: list[int] = []
        start = end = again = 0.0
        for i in ids:
            if i < self.first_time:
                words.append(i)
                continue
            time = min((i - self.first_time) / 50, length)
            if words:
                found.append((start, time, self._text(words).strip()))
                words, end = [], time
            elif found:  # two times: another sentence begins
                again = end
            start = time
        whole = bool(ids) and ids[-1] >= self.first_time and ids[-2:-1] < [self.first_time]
        if again >= _FURTHER and not whole:  # that sentence was cut off, so the next piece begins with it
            return self._real(found, length), again
        if words:
            found.append((start, length, self._text(words).strip()))
        return self._real(found, length), length

    @staticmethod
    def _real(found: list[tuple[float, float, str]], length: float) -> list[tuple[float, float, str]]:
        """Without what begins after the sound has ended: that is made up."""
        return [(start, end, text) for start, end, text in found if text and start < length]

    def listen(self, sound: Values, language: str | None) -> Iterator[dict[str, Any]]:
        """The language, each sentence with its times, and after each piece up to where it is done."""
        if language and language not in (self.languages or {"en": 0}):
            raise Unusable("does not know this language." if self.languages else "knows only English.")
        told = False
        whole = spectrogram(np.concatenate([sound, np.zeros(_PIECE * _STEP, np.float32)]), self.bands)
        columns, chance = len(sound) // _STEP, np.random.default_rng(0)  # the same result each time
        at = 0
        while at < columns and (not at or columns - at >= _SHORTEST):
            length = min(_PIECE, columns - at)
            after = length / 100
            if is_lively(sound[at * _STEP:(at + length) * _STEP]):
                heard = self.encoder.run(None, {"input_features": whole[None, :, at:at + _PIECE]})[0]
                language = language or (self._language(heard) if self.languages else "en")
                if not told:
                    yield {"language": language}
                    told = True
                sentences, after = self._sentences(self._best(heard, language, chance), length / 100)
                for start, end, text in sentences:
                    yield {"from": round(at / 100 + start, 2), "to": round(at / 100 + end, 2), "text": text}
            at += max(1, round(after * 100))
            yield {"at": at / 100}


def read(path: str) -> Values:
    with wave.open(path, "rb") as file:  # what this is was checked when it came: see sound.py
        return np.frombuffer(file.readframes(file.getnframes()), "<i2").astype(np.float32) / 32768
