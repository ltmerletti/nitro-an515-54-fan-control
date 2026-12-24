"""
ramp.py - Gradual fan boost and cool-down around the firmware's automatic mode.

Without this, an emergency forces 100% and then drops straight back to
firmware Auto as soon as the CPU sensor reads cool, which takes a few seconds.
The heatsink is still hot then, so the CPU heats up again and the fans cycle.

FanRamp works on a smoothed temperature, because the CPU sensor jumps 10-15 C
between one-second samples. Pure state, no I/O; the caller supplies the clock.
"""

from __future__ import annotations

import math

SMOOTHING_S = 15.0  # Time constant of the smoothed temperature.
HOLD_S = 60.0  # Time at 100% after an emergency clears.
STEP_PERCENT = 10
STEP_DOWN_S = 45.0
STEP_UP_S = 10.0
BOOST_PERCENT = 50  # First step up from firmware Auto.
# Last step before returning to firmware Auto, which idles near 3,400 RPM.
# On the AN515-54, 60% is about 4,900 RPM and 70% about 5,600.
FLOOR_PERCENT = 40
BOOST_BELOW_EMERGENCY_C = 6.0  # Step up at or above this smoothed temperature.
RELEASE_BELOW_EMERGENCY_C = 12.0  # Step down at or below this one.


class FanRamp:
    """Minimum fan percent to hold, or None when firmware Auto is enough."""

    def __init__(self, emergency_c: float) -> None:
        self.boost_c = emergency_c - BOOST_BELOW_EMERGENCY_C
        self.release_c = emergency_c - RELEASE_BELOW_EMERGENCY_C
        self.percent: int | None = None
        self.smoothed_c: float | None = None
        self._last_sample: float | None = None
        self._next_up = -math.inf
        self._next_down = -math.inf

    def reset(self) -> None:
        """Release the fans and forget past temperatures."""
        self.percent = None
        self.smoothed_c = None
        self._last_sample = None
        self._next_up = self._next_down = -math.inf

    def hold_max(self, now: float) -> None:
        """Go to 100% and stay there for the full hold time."""
        self.percent = 100
        self._next_down = now + HOLD_S

    def update(self, temp_c: float | None, now: float) -> int | None:
        """Take one temperature sample and move at most one step."""
        if temp_c is None:
            return self.percent  # Hold through a missed reading.
        if self.smoothed_c is None or self._last_sample is None:
            self.smoothed_c = temp_c
        else:
            weight = 1.0 - math.exp(-max(0.0, now - self._last_sample) / SMOOTHING_S)
            self.smoothed_c += weight * (temp_c - self.smoothed_c)
        self._last_sample = now

        if self.smoothed_c >= self.boost_c:
            if self.percent != 100 and now >= self._next_up:
                self.percent = (BOOST_PERCENT if self.percent is None
                                else min(100, self.percent + STEP_PERCENT))
                self._next_up = now + STEP_UP_S
                self._next_down = now + STEP_DOWN_S
        elif (self.percent is not None and self.smoothed_c <= self.release_c
              and now >= self._next_down):
            lower = self.percent - STEP_PERCENT
            self.percent = lower if lower >= FLOOR_PERCENT else None
            self._next_down = now + STEP_DOWN_S
        return self.percent
