"""Tests for WheelInjector notch accounting (uinput device faked out)."""

import types
import unittest

from readscroll_lib.config import MAX_CATCHUP_NOTCH_EVENTS, UNITS_PER_NOTCH
from readscroll_lib.injector import WheelInjector


class _FakeUInput:
    def __init__(self):
        self.writes = []
        self.syn_calls = 0

    def write(self, type_, code, value):
        self.writes.append((type_, code, value))

    def syn(self):
        self.syn_calls += 1


def _make_injector():
    inj = WheelInjector.__new__(WheelInjector)
    inj._ui = _FakeUInput()
    inj._ecodes = types.SimpleNamespace(
        EV_REL=2, REL_WHEEL=8, REL_WHEEL_HI_RES=11,
    )
    inj._notch_acc = 0
    inj._notches_emitted = 0
    return inj


class WheelInjectorTests(unittest.TestCase):
    def test_sub_notch_units_emit_no_notch_yet(self):
        inj = _make_injector()
        inj.scroll_units(60)
        self.assertEqual(inj._notches_emitted, 0)
        self.assertEqual(inj._ui.writes, [(2, 11, 60)])

    def test_accumulated_units_emit_exactly_one_notch(self):
        # The sanity invariant documented on WheelInjector.
        inj = _make_injector()
        inj.scroll_units(60)
        inj.scroll_units(60)
        self.assertEqual(inj._notches_emitted, 1)
        self.assertEqual(inj._notch_acc, 0)
        self.assertIn((2, 8, 1), inj._ui.writes)

    def test_negative_direction_emits_negative_notch(self):
        inj = _make_injector()
        inj.scroll_units(-UNITS_PER_NOTCH)
        self.assertEqual(inj._notches_emitted, 1)
        self.assertIn((2, 8, -1), inj._ui.writes)

    def test_zero_units_writes_nothing(self):
        inj = _make_injector()
        inj.scroll_units(0)
        self.assertEqual(inj._ui.writes, [])
        self.assertEqual(inj._ui.syn_calls, 0)

    def test_pathological_burst_is_capped_and_remainder_dropped(self):
        inj = _make_injector()
        inj.scroll_units(UNITS_PER_NOTCH * 100)
        self.assertEqual(inj._notches_emitted, MAX_CATCHUP_NOTCH_EVENTS)
        self.assertEqual(inj._notch_acc, 0)


if __name__ == "__main__":
    unittest.main()
