"""Gradual boost and cool-down around firmware Auto."""

import unittest

from nitrofan.ramp import FanRamp


def run(ramp, temps, start=0):
    """Feed one sample per second and return the percent after each."""
    return [ramp.update(temp, float(start + i)) for i, temp in enumerate(temps)]


def changes(percents):
    return [p for i, p in enumerate(percents) if i == 0 or p != percents[i - 1]]


class TestFanRamp(unittest.TestCase):
    def test_cool_machine_stays_on_firmware_auto(self):
        self.assertEqual(changes(run(FanRamp(80), [60] * 300)), [None])

    def test_single_spikes_do_not_boost(self):
        self.assertEqual(changes(run(FanRamp(80), ([64] * 9 + [79]) * 30)), [None])

    def test_sustained_heat_steps_up_before_the_emergency(self):
        percents = run(FanRamp(80), [60] * 30 + [77] * 120)
        self.assertEqual(changes(percents), [None, 50, 60, 70, 80, 90, 100])

    def test_cooldown_holds_then_steps_down_slowly(self):
        ramp = FanRamp(80)
        ramp.update(60, 0.0)
        ramp.hold_max(0.0)
        percents = run(ramp, [60] * 400, start=1)
        self.assertEqual(changes(percents), [100, 90, 80, 70, 60, 50, 40, None])
        self.assertEqual(percents.index(90), 59)
        self.assertEqual(percents.index(None), 329)

    def test_cooldown_waits_while_still_warm(self):
        ramp = FanRamp(80)
        ramp.update(71, 0.0)
        ramp.hold_max(0.0)
        self.assertEqual(changes(run(ramp, [71] * 600, start=1)), [100])

    def test_missed_reading_holds_the_speed(self):
        ramp = FanRamp(80)
        ramp.hold_max(0.0)
        self.assertEqual(ramp.update(None, 500.0), 100)

    def test_reset_releases_the_fans(self):
        ramp = FanRamp(80)
        ramp.hold_max(0.0)
        ramp.reset()
        self.assertIsNone(ramp.update(60, 1.0))


if __name__ == "__main__":
    unittest.main()
