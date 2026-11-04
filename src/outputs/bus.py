"""Control bus: named 0-1 values shared by the video and light outputs.

Writers (the mapping layer, envelopes) set targets; readers (renderers running
at their own frame rate, possibly in other threads) sample values at their
frame time. Nothing runs in the background: glides and pulses are evaluated
when read, so each renderer sees exact, frame-accurate values.

- ``set()`` glides to a new value with the same rules as MIDI CC glides:
  min(ms_per_unit x distance, glide_ms, time since the previous update).
- ``pulse()`` plays a triangle envelope lo -> hi -> lo on top of the value
  (the result is the larger of the two); retriggering restarts it.
"""

import threading
import time
from dataclasses import dataclass
from typing import Dict, Iterable, Optional

from .targets import DEFAULTS


@dataclass
class _Glide:
    start: float
    target: float
    started_at: float
    duration_s: float

    def at(self, now: float) -> float:
        if self.duration_s <= 0 or now >= self.started_at + self.duration_s:
            return self.target
        progress = max(0.0, (now - self.started_at) / self.duration_s)
        return self.start + (self.target - self.start) * progress


@dataclass
class _Pulse:
    lo: float
    hi: float
    started_at: float
    duration_s: float

    def at(self, now: float) -> Optional[float]:
        elapsed = now - self.started_at
        if self.duration_s <= 0 or elapsed >= self.duration_s:
            return None
        half = self.duration_s / 2
        frac = elapsed / half if elapsed < half else (self.duration_s - elapsed) / half
        return self.lo + (self.hi - self.lo) * max(0.0, frac)


class ControlBus:
    def __init__(self, glide_ms: float = 80.0, glide_ms_per_unit: float = 2.0, adaptive: bool = True):
        self.glide_s = max(0.0, glide_ms) / 1000.0
        self.glide_ms_per_unit = max(0.0, glide_ms_per_unit)
        self.adaptive = adaptive
        self._lock = threading.Lock()
        self._values: Dict[str, _Glide] = {}
        self._last_set: Dict[str, float] = {}
        self._pulses: Dict[str, Dict[int, _Pulse]] = {}
        self.updates = 0

    def _base(self, name: str, now: float) -> float:
        glide = self._values.get(name)
        return glide.at(now) if glide else DEFAULTS.get(name, 0.0)

    def set(self, name: str, value: float, smooth: bool = True):
        """Move ``name`` to ``value`` (0-1), gliding unless ``smooth`` is False."""
        value = max(0.0, min(1.0, float(value)))
        now = time.perf_counter()
        with self._lock:
            self.updates += 1
            previous = self._last_set.get(name)
            self._last_set[name] = now
            start = self._base(name, now)
            if not smooth or self.glide_s <= 0 or name not in self._values:
                self._values[name] = _Glide(value, value, now, 0.0)
                return
            # Same units as MIDI glides: ms per 1/127 of the range
            duration = min(self.glide_s, abs(value - start) * 127 * self.glide_ms_per_unit / 1000.0)
            if self.adaptive and previous is not None:
                duration = min(duration, now - previous)
            self._values[name] = _Glide(start, value, now, duration)

    def pulse(self, name: str, lo: float, hi: float, duration_s: float, source: int = 0):
        """Play lo -> hi -> lo over ``duration_s``. ``source`` identifies the envelope,
        so retriggering one envelope restarts it while different ones overlap."""
        with self._lock:
            self._pulses.setdefault(name, {})[source] = _Pulse(lo, hi, time.perf_counter(), duration_s)

    def get(self, name: str, now: Optional[float] = None) -> float:
        now = time.perf_counter() if now is None else now
        with self._lock:
            return self._get_locked(name, now)

    def _get_locked(self, name: str, now: float) -> float:
        value = self._base(name, now)
        pulses = self._pulses.get(name)
        if pulses:
            for key, pulse in list(pulses.items()):
                level = pulse.at(now)
                if level is None:
                    del pulses[key]
                else:
                    value = max(value, level)
        return value

    def snapshot(self, names: Iterable[str], now: Optional[float] = None) -> Dict[str, float]:
        """Values of several controls at one instant (one lock, consistent frame)."""
        now = time.perf_counter() if now is None else now
        with self._lock:
            return {name: self._get_locked(name, now) for name in names}

    def is_set(self, name: str) -> bool:
        """Whether anything has written to ``name`` (vs still at its default)."""
        with self._lock:
            return name in self._values or bool(self._pulses.get(name))

    def reset(self):
        with self._lock:
            self._values.clear()
            self._last_set.clear()
            self._pulses.clear()
