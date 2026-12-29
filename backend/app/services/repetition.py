"""Notices a model that goes round in circles. Small ones do, and those not made for chatting.

Only the same text word for word counts, and only once there is a lot of it: people may ask for a
sentence sixty times, and tables have many rows alike.
"""
import re

# How much of the end of a text has to be the same thing again, and how long that thing may be.
_SPANS = ((2000, 250), (4000, 1000))
_PROBE = 40  # characters that have to come again before all of them are compared

CHECK_EVERY = 400  # characters of a reply, so that checking costs next to nothing


def _period(text: str) -> int:
    """The length of what a text repeats at its end. 0 if it does not."""
    for span, longest in _SPANS:
        if len(text) < span:
            break
        end = text[-span:]
        at = end.find(end[:_PROBE], 1)
        while 0 < at <= longest:
            if end[at:] == end[:-at]:
                # A table of zeros or a long line is nothing that a model gets lost in.
                return at if re.search(r"[^\W\d_]", end[:at]) else 0
            at = end.find(end[:_PROBE], at + 1)
    return 0


def loops(text: str) -> bool:
    return _period(text) > 0


def once(text: str) -> str:
    """The text with what it repeats at its end only once."""
    period = _period(text)
    if not period:
        return text
    start = len(text) - period
    while start > 0 and text[start - 1] == text[start - 1 + period]:
        start -= 1
    end = start + period
    if not re.search(r"[.!?…]\s*$|\n$", text[:end]):
        # The loop began in the middle of a sentence, which is completed here.
        rest = re.search(r"[.!?…](?=\s)|\n", text[end:end + period])
        end += rest.end() if rest else 0
    return text[:end]
