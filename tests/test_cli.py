"""Tests for readscroll_lib.cli.parse_args range validation."""

import unittest

from readscroll_lib.cli import parse_args
from readscroll_lib.config import (
    DEFAULT_DEADZONE,
    DEFAULT_IDLE_TIMEOUT_S,
    DEFAULT_MAX_SPEED_UPS,
    MIN_SPEED_UPS,
    RETURN_GUARD_MS,
    SMOOTHING_ALPHA,
)


class ParseArgsTests(unittest.TestCase):
    def assertRejected(self, argv):
        with self.assertRaises(SystemExit) as cm:
            parse_args(argv)
        self.assertEqual(cm.exception.code, 2)

    def test_defaults(self):
        args = parse_args([])
        self.assertEqual(args.deadzone, DEFAULT_DEADZONE)
        self.assertEqual(args.max_speed, DEFAULT_MAX_SPEED_UPS)
        self.assertEqual(args.idle_timeout, DEFAULT_IDLE_TIMEOUT_S)
        self.assertEqual(args.return_guard, RETURN_GUARD_MS)
        self.assertEqual(args.smoothing, SMOOTHING_ALPHA)
        self.assertEqual(args.point, "fingertip")
        self.assertFalse(args.calibrate)

    def test_boundary_values_accepted(self):
        args = parse_args([
            "--deadzone", "0", "--max-speed", str(MIN_SPEED_UPS),
            "--return-guard", "0", "--smoothing", "1", "--point", "palm",
        ])
        self.assertEqual(args.point, "palm")

    def test_negative_deadzone_rejected(self):
        self.assertRejected(["--deadzone", "-1"])

    def test_max_speed_below_minimum_rejected(self):
        self.assertRejected(["--max-speed", str(MIN_SPEED_UPS - 1)])

    def test_nonpositive_idle_timeout_rejected(self):
        self.assertRejected(["--idle-timeout", "0"])
        self.assertRejected(["--idle-timeout", "-5"])

    def test_negative_return_guard_rejected(self):
        self.assertRejected(["--return-guard", "-100"])

    def test_smoothing_out_of_range_rejected(self):
        self.assertRejected(["--smoothing", "0"])
        self.assertRejected(["--smoothing", "2"])


if __name__ == "__main__":
    unittest.main()
