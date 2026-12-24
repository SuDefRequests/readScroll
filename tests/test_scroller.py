"""Tests for ScrollEngine with a recording fake injector (timing kept loose)."""

import time
import unittest

from readscroll_lib.injector import WheelInjector
from readscroll_lib.scroller import ScrollEngine


class _RecordingInjector(WheelInjector):
    def __init__(self):
        self.units = []

    def scroll_units(self, units):
        self.units.append(units)


class ScrollEngineTests(unittest.TestCase):
    def _run(self, actions):
        injector = _RecordingInjector()
        engine = ScrollEngine(injector)
        engine.start()
        try:
            for target, seconds in actions:
                engine.set_target(target)
                time.sleep(seconds)
        finally:
            engine.stop()
        return injector.units

    def test_zero_target_emits_nothing(self):
        self.assertEqual(self._run([(0.0, 0.15)]), [])

    def test_positive_target_emits_positive_units(self):
        units = self._run([(2400.0, 0.35)])
        self.assertTrue(units)
        self.assertTrue(all(u > 0 for u in units))
        self.assertGreater(sum(units), 120)  # at least one notch worth

    def test_reversal_eventually_emits_negative_units(self):
        units = self._run([(2400.0, 0.3), (-2400.0, 0.5)])
        self.assertTrue(any(u > 0 for u in units))
        self.assertTrue(any(u < 0 for u in units))

    def test_stop_without_start_is_safe_and_restartable(self):
        engine = ScrollEngine(_RecordingInjector())
        engine.stop()  # never started: must not hang or raise
        engine.start()
        engine.stop()
        engine.start()  # restart after stop
        engine.stop()


if __name__ == "__main__":
    unittest.main()
