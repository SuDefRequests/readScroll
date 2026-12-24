"""Model management: auto-download the official MediaPipe model if missing."""

from pathlib import Path

from .config import MODEL_URL


def ensure_model(model_path: Path) -> Path:
    """Download hand_landmarker.task into the project folder if not present.

    The only network traffic in the whole application happens here, once, on
    first run. Frames never leave the machine.
    """
    if model_path.is_file() and model_path.stat().st_size > 0:
        return model_path

    import urllib.request

    print(f"[readscroll] Downloading {MODEL_URL}")
    print(f"[readscroll]          -> {model_path}")
    tmp_path = model_path.with_suffix(model_path.suffix + ".part")
    try:
        with urllib.request.urlopen(MODEL_URL, timeout=60) as resp, open(tmp_path, "wb") as fh:
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                fh.write(chunk)
        tmp_path.replace(model_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    print(f"[readscroll] Model ready ({model_path.stat().st_size} bytes)")
    return model_path
