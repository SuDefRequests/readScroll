"""V4L2 webcam capture: low resolution/FPS, one-frame buffer, no disk writes."""

import cv2
import numpy as np

from .config import CAM_FPS, CAM_HEIGHT, CAM_INDEX, CAM_WIDTH


class Camera:
    """V4L2 capture kept strictly in RAM at low resolution/FPS."""

    def __init__(self, index: int = CAM_INDEX) -> None:
        self._cap = cv2.VideoCapture(index)
        if not self._cap.isOpened():
            raise RuntimeError(
                f"Cannot open /dev/video{index}. "
                "Check the webcam is connected and not held by another app."
            )
        self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, CAM_WIDTH)
        self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_HEIGHT)
        self._cap.set(cv2.CAP_PROP_FPS, CAM_FPS)
        # Small pipeline: keep at most one buffered frame to minimize latency.
        self._cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        actual_fps = self._cap.get(cv2.CAP_PROP_FPS)
        if actual_fps and actual_fps + 0.1 < CAM_FPS:
            print(f"[readscroll] WARNING: camera reports {actual_fps:.1f} FPS "
                  f"(requested {CAM_FPS}). Continuing, but scroll latency may be higher.")

    def read(self) -> np.ndarray | None:
        ok, frame = self._cap.read()
        return frame if ok else None

    def close(self) -> None:
        # Release the device so the webcam LED turns off immediately.
        try:
            self._cap.release()
        except Exception:
            pass
