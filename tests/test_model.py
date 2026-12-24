"""Tests for readscroll_lib.model.ensure_model (network stubbed out)."""

import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

from readscroll_lib.model import ensure_model


class _FakeResponse:
    def __init__(self, payload: bytes):
        self._chunks = [payload]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, _n):
        return self._chunks.pop(0) if self._chunks else b""


class EnsureModelTests(unittest.TestCase):
    def test_existing_nonempty_model_skips_download(self):
        with tempfile.TemporaryDirectory() as d:
            model = Path(d) / "hand_landmarker.task"
            model.write_bytes(b"model-bytes")
            with mock.patch.object(urllib.request, "urlopen") as urlopen:
                self.assertEqual(ensure_model(model), model)
            urlopen.assert_not_called()

    def test_download_creates_missing_parent_and_writes_file(self):
        with tempfile.TemporaryDirectory() as d:
            model = Path(d) / "nested" / "hand_landmarker.task"
            with mock.patch.object(
                urllib.request, "urlopen", return_value=_FakeResponse(b"abc123")
            ):
                ensure_model(model)
            self.assertEqual(model.read_bytes(), b"abc123")
            self.assertFalse(Path(str(model) + ".part").exists())

    def test_empty_download_is_rejected_and_leaves_no_file(self):
        with tempfile.TemporaryDirectory() as d:
            model = Path(d) / "hand_landmarker.task"
            with mock.patch.object(
                urllib.request, "urlopen", return_value=_FakeResponse(b"")
            ):
                with self.assertRaises(RuntimeError):
                    ensure_model(model)
            self.assertFalse(model.exists())

    def test_failed_download_leaves_no_partial_file(self):
        with tempfile.TemporaryDirectory() as d:
            model = Path(d) / "hand_landmarker.task"
            with mock.patch.object(
                urllib.request, "urlopen", side_effect=OSError("boom")
            ):
                with self.assertRaises(OSError):
                    ensure_model(model)
            self.assertFalse(model.exists())
            self.assertFalse(Path(str(model) + ".part").exists())


if __name__ == "__main__":
    unittest.main()
