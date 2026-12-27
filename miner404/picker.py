"""Which of two versions of a module is closer to the photo, from their close-ups alone and without a request."""

import gc
import threading
import time
from collections.abc import Callable, Sequence
from functools import cmp_to_key
from typing import TypeVar

from . import nets
from .compare import UNSURE, Rater, above

VIEWS = 4  # the networks read the two sides, from below and from above
SCALE = 1000
LEAD, GLANCE_KEPT = 0.1, 4  # a last version must be ahead by LEAD; GLANCE_KEPT of them are read by all networks
FIRST = 3  # readings of one version by all networks, one by each
WAITS = (1, 5, 15)  # seconds before the next try
SHA256 = "a1791d05768c25ca82aafa5593b877caf55290dd979be3b37934d4839c44219f"  # of the files of the three networks in weights/, one after the other by name
Version = tuple[str, Sequence[bytes]]
Answer = TypeVar("Answer")
AT_ONCE = threading.BoundedSemaphore(4)
_OPEN: dict[bytes, Rater] = {}
_LOCK = threading.Lock()


class PickerError(RuntimeError):
    """A fault of this machine (memory, files), not of the pictures. The photo is run again: another machine would decide differently."""


def rater(photo: bytes) -> Rater:
    """One per photo until forget(): it remembers what the networks saw of the photo and of every version."""
    with _LOCK:
        found = _OPEN.get(photo)
    if found is None:
        found = nets.rater(photo)
        with _LOCK:
            found = _OPEN.setdefault(photo, found)
    return found


def forget(photo: bytes) -> None:
    with _LOCK:
        _OPEN.pop(photo, None)


def steady(ask: Callable[[], Answer]) -> Answer:
    """`ask` once more, up to four times in all, when memory is short or a file cannot be read: what a failed try held is free then,
    and what the networks have already seen is kept. An error of this kind would end the photo for good in a replay."""
    for wait in (*WAITS, None):
        try:
            with AT_ONCE:
                return ask()
        except (MemoryError, OSError) as error:
            if wait is None:
                raise PickerError(f"The comparison failed: {error!r}") from error
        gc.collect()
        time.sleep(wait)
    raise AssertionError


def compare(photo: bytes, before: Sequence[bytes], after: Sequence[bytes]) -> int | None:
    """Above 0: the new version is closer; below 0: the one before it; 0: the same pictures. None: no word.

    Only the sign decides. Close calls are counted again in double precision, so that every machine finds the same sign;
    the size is for the log. The weights are read at the first call, whatever it compares."""
    room: list[bool] = []  # decided once: a second try finds some of the readings made

    def word() -> int | None:
        nets.loaded()
        if min(len(before), len(after)) < VIEWS:
            return None
        if list(before) == list(after):
            return 0
        try:
            own = rater(photo)
            room[:] = room or [own.left(after) >= FIRST]
            if not room[0]:  # the work allowed for one photo is used up
                return None
            size = max(1, round(abs(own.rate(after) - own.rate(before)) * SCALE))
            return size if above(own, "rate", after, before, 0.0) else -size
        except (MemoryError, OSError):
            raise
        except Exception:  # the same on every machine: no word, and the later edits go on
            return None

    return steady(word)


def left(photo: bytes, views: Sequence[bytes]) -> float:
    """How many readings of a version like this one the work allowed for one photo still holds, with those of this one already made."""
    return steady(lambda: rater(photo).left(views))


def best(photo: bytes, versions: Sequence[Version], sound: Callable[[str], bool]) -> tuple[int, float]:
    """The number of the best version that is ahead of the first one by LEAD and sound, else 0; and how far ahead of the first one
    the best of those read by all networks is, for the log."""
    kept, *others = versions
    if not others:
        return 0, 0.0

    def pick() -> tuple[int, float]:
        own = rater(photo)

        def ahead(kind: str, one: Version, other: Version, least: float = 0.0) -> bool:
            return above(own, kind, one[1], other[1], least)

        def ranked(some: Sequence[Version], kind: str) -> list[Version]:
            return sorted(some, key=cmp_to_key(lambda one, other: ahead(kind, other, one) - ahead(kind, one, other)))

        gaps = sorted(((own.glance(one[1]) - own.glance(kept[1]), one) for one in others), key=lambda pair: -pair[0])
        if len(gaps) > GLANCE_KEPT and gaps[GLANCE_KEPT - 1][0] >= UNSURE + max(0.0, gaps[GLANCE_KEPT][0]):
            hopeful = [one for _, one in gaps[:GLANCE_KEPT]]
        else:
            hopeful = [one for one in others if ahead("glance", one, kept)]
            hopeful = hopeful if len(hopeful) <= GLANCE_KEPT else ranked(hopeful, "glance")[:GLANCE_KEPT]
        leads = {one[0]: own.rate(one[1]) - own.rate(kept[1]) for one in hopeful}
        chosen = next((one for one in ranked([one for one in hopeful if ahead("rate", one, kept, LEAD)], "rate") if sound(one[0])), None)
        return (0, max(leads.values(), default=0.0)) if chosen is None else (versions.index(chosen), leads[chosen[0]])

    return steady(pick)
