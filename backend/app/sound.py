"""Sound as models for speech want it: WAV with one channel, 16,000 values a second and 16 bits for each.

The browser converts to that, so that Asthra needs no program for all the other kinds of files.
"""
import os
import wave

RATE = 16_000
LONGEST = 30 * 60  # seconds


class NotThis(ValueError):
    """It is no such file."""


def seconds(path: str) -> float:
    """How long it is."""
    try:
        with wave.open(path, "rb") as file:
            form = file.getnchannels(), file.getframerate(), file.getsampwidth()
            values = file.getnframes()
    except (wave.Error, EOFError):
        raise NotThis from None
    if form != (1, RATE, 2) or not values or os.path.getsize(path) < 2 * values:
        raise NotThis
    return values / RATE
