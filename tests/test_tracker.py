"""Tests for HandTracker.hand_y with a stubbed MediaPipe landmarker."""

import types
import unittest

import mediapipe as mp
import numpy as np

from readscroll_lib.tracker import HandTracker

FRAME = np.zeros((8, 8, 3), dtype=np.uint8)


def _landmarks(ys):
    landmarks = [types.SimpleNamespace(y=0.0) for _ in range(21)]
    for idx, y in ys.items():
        landmarks[idx].y = y
    return landmarks


class _StubLandmarker:
    def __init__(self, result):
        self._result = result

    def detect_for_video(self, _image, _ts_ms):
        return self._result


def _make_tracker(hand_landmarks):
    tracker = HandTracker.__new__(HandTracker)
    tracker._landmarker = _StubLandmarker(
        types.SimpleNamespace(hand_landmarks=hand_landmarks)
    )
    tracker._mp = mp
    return tracker


class HandYTests(unittest.TestCase):
    def test_no_hand_returns_none(self):
        tracker = _make_tracker([])
        self.assertIsNone(tracker.hand_y(FRAME, 0))

    def test_fingertip_averages_middle_and_ring(self):
        tracker = _make_tracker([_landmarks({8: 0.2, 12: 0.4})])
        self.assertAlmostEqual(tracker.hand_y(FRAME, 0, point="fingertip"), 0.3)

    def test_palm_averages_wrist_and_middle_mcp(self):
        tracker = _make_tracker([_landmarks({0: 0.0, 9: 1.0})])
        self.assertAlmostEqual(tracker.hand_y(FRAME, 0, point="palm"), 0.5)

    def test_unknown_point_raises_instead_of_falling_back(self):
        tracker = _make_tracker([_landmarks({8: 0.2, 12: 0.4})])
        with self.assertRaises(ValueError):
            tracker.hand_y(FRAME, 0, point="elbow")


if __name__ == "__main__":
    unittest.main()
