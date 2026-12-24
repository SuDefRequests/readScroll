"""MediaPipe HandLandmarker wrapper (VIDEO mode, one hand)."""

from pathlib import Path

import cv2
import numpy as np

from .config import POINT_MODES


class HandTracker:
    """Thin wrapper around MediaPipe HandLandmarker (VIDEO mode, 1 hand)."""

    def __init__(self, model_path: Path) -> None:
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision

        base_options = mp_python.BaseOptions(model_asset_path=str(model_path))
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._mp = mp

    def hand_y(self, frame_bgr: np.ndarray, timestamp_ms: int,
               point: str = "fingertip") -> float | None:
        """Return the normalized vertical position of the tracked hand, or None.

        point="fingertip" tracks the average of the middle and ring fingertips —
        sensitive to small finger waves. point="palm" tracks wrist + middle MCP
        for steadier, larger-scale movement.
        """
        if point not in POINT_MODES:
            raise ValueError(
                f"unknown tracking point {point!r}; expected one of {sorted(POINT_MODES)}"
            )
        ids = POINT_MODES[point]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)
        if not result.hand_landmarks:
            return None
        landmarks = result.hand_landmarks[0]
        return sum(landmarks[i].y for i in ids) / len(ids)

    def close(self) -> None:
        try:
            self._landmarker.close()
        except Exception:
            pass
