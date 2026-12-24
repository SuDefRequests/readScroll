"""Tests for readscroll_lib.config.speed_for_deflection."""

import unittest

from readscroll_lib.config import (
    FULL_SPEED_EXTRA,
    MIN_SPEED_UPS,
    speed_for_deflection,
)


class SpeedForDeflectionTests(unittest.TestCase):
    def test_zero_at_and_below_edge(self):
        self.assertEqual(speed_for_deflection(0.0, 2400.0), 0.0)
        self.assertEqual(speed_for_deflection(-0.1, 2400.0), 0.0)

    def test_min_speed_just_past_edge(self):
        self.assertAlmostEqual(speed_for_deflection(1e-9, 2400.0), MIN_SPEED_UPS, places=3)

    def test_reaches_max_at_full_deflection_and_stays(self):
        self.assertAlmostEqual(speed_for_deflection(FULL_SPEED_EXTRA, 2400.0), 2400.0)
        self.assertAlmostEqual(speed_for_deflection(10 * FULL_SPEED_EXTRA, 2400.0), 2400.0)

    def test_monotonic_increasing(self):
        speeds = [speed_for_deflection(e, 2400.0)
                  for e in (0.0, 0.02, 0.05, 0.08, 0.1)]
        self.assertEqual(speeds, sorted(speeds))

    def test_max_below_minimum_does_not_invert_curve(self):
        # Regression: max_speed < MIN_SPEED_UPS used to make speed DECREASE
        # with deflection (150 at the edge falling to max_speed).
        speeds = [speed_for_deflection(e, 100.0)
                  for e in (0.001, 0.05, FULL_SPEED_EXTRA, 1.0)]
        self.assertEqual(speeds, sorted(speeds))
        self.assertTrue(all(s >= MIN_SPEED_UPS for s in speeds))


if __name__ == "__main__":
    unittest.main()
