"""Dedicated 120 Hz scroller thread: velocity easing + fractional accumulation."""

import math
import threading
import time

from .config import (
    SCROLLER_HZ,
    TAU_SLOWDOWN_S,
    TAU_SPEEDUP_S,
    VEL_SNAP_TOLERANCE,
)
from .injector import WheelInjector


class ScrollEngine:
    """Decouples scrolling from the camera loop.

    Consumes a shared target velocity (hi-res units/sec, guarded by a Lock)
    and converts it into sub-notch REL_WHEEL_HI_RES deltas with fractional
    accumulation, plus legacy REL_WHEEL notches every +/-120 units.
    """

    def __init__(self, injector: WheelInjector) -> None:
        self._injector = injector
        self._lock = threading.Lock()
        self._target = 0.0   # units/sec, +up / -down
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def set_target(self, velocity: float) -> None:
        """Set the target scroll velocity in hi-res units/sec (thread-safe)."""
        with self._lock:
            self._target = float(velocity)

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="readscroll-scroller", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Signal the thread to stop and join it (must run before injector.close())."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def _loop(self) -> None:
        interval = 1.0 / SCROLLER_HZ
        current = 0.0  # eased velocity, units/sec
        acc = 0.0      # fractional hi-res unit accumulator
        last = time.monotonic()
        while not self._stop.is_set():
            time.sleep(interval)
            now = time.monotonic()
            dt = min(now - last, 0.05)  # clamp so hiccups can't burst-fire
            last = now

            with self._lock:
                target = self._target

            # Ease current velocity toward the target. Use the longer tau when
            # slowing down or reversing so scrolling glides instead of cutting.
            if target == 0.0 or abs(target) < abs(current) or (
                current != 0.0 and (target > 0) != (current > 0)
            ):
                tau = TAU_SLOWDOWN_S
            else:
                tau = TAU_SPEEDUP_S
            current += (target - current) * (1.0 - math.exp(-dt / tau))

            # Snap to zero so the wheel fully rests when the hand is neutral.
            if target == 0.0 and abs(current) < VEL_SNAP_TOLERANCE:
                current = 0.0

            if current != 0.0:
                acc += current * dt
                units = int(acc)  # truncate toward zero; remainder stays
                if units != 0:
                    acc -= units
                    self._injector.scroll_units(units)

            # Direction flips ease through zero naturally: the target sign
            # change simply pulls `current` across zero via the exponential
            # easing above -- no jumps.
