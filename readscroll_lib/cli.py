"""Command-line argument parsing."""

import argparse
from pathlib import Path

from .config import (
    DEFAULT_DEADZONE,
    DEFAULT_IDLE_TIMEOUT_S,
    DEFAULT_MAX_SPEED_UPS,
    MODEL_FILENAME,
    POINT_MODES,
    RETURN_GUARD_MS,
    SMOOTHING_ALPHA,
)

# Model lives next to the launcher script (project root), not inside the package.
DEFAULT_MODEL_PATH = Path(__file__).resolve().parent.parent / MODEL_FILENAME


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="readscroll",
        description="Headless hands-free scrolling via natural hand position (Wayland-native uinput).",
    )
    parser.add_argument(
        "--calibrate",
        action="store_true",
        help="Print live anchor_y, hand y, offset, and target scroll speed without emitting scroll events.",
    )
    parser.add_argument(
        "--idle-timeout",
        type=float,
        default=DEFAULT_IDLE_TIMEOUT_S,
        metavar="SECONDS",
        help=f"Exit cleanly after this long with no hand detected (default: {DEFAULT_IDLE_TIMEOUT_S}).",
    )
    parser.add_argument(
        "--deadzone",
        type=float,
        default=DEFAULT_DEADZONE,
        metavar="DELTA",
        help=(
            "How far (normalized y) you must move your hand past the anchor "
            f"before scrolling starts (default: {DEFAULT_DEADZONE})."
        ),
    )
    parser.add_argument(
        "--max-speed",
        type=float,
        default=DEFAULT_MAX_SPEED_UPS,
        metavar="UPS",
        help=(
            "Scroll speed at full deflection in hi-res units/sec "
            f"(120 units = one wheel notch; default: {DEFAULT_MAX_SPEED_UPS:.0f})."
        ),
    )
    parser.add_argument(
        "--return-guard",
        type=float,
        default=RETURN_GUARD_MS,
        metavar="MS",
        help=(
            "After a scroll, suppress only the opposite (return) direction "
            f"until your hand settles in the deadzone this long (default: {RETURN_GUARD_MS:.0f}ms)."
        ),
    )
    parser.add_argument(
        "--smoothing",
        type=float,
        default=SMOOTHING_ALPHA,
        metavar="ALPHA",
        help=(
            "EMA smoothing of the tracked hand y: 0 < alpha <= 1, where 1.0 "
            f"disables smoothing (default: {SMOOTHING_ALPHA})."
        ),
    )
    parser.add_argument(
        "--point",
        choices=sorted(POINT_MODES),
        default="fingertip",
        help=(
            "Which hand point to track: 'fingertip' (default) reacts to small "
            "finger waves; 'palm' needs larger arm movement but is steadier."
        ),
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help="Path to hand_landmarker.task (default: alongside the launcher script).",
    )
    args = parser.parse_args(argv)

    # Reject nonsensical ranges here (argparse exits 2) instead of letting
    # them silently corrupt tuning: e.g. a negative deadzone flips the
    # |offset| <= deadzone test, and --max-speed below the curve minimum
    # inverts the speed ramp.
    from .config import MIN_SPEED_UPS

    if args.deadzone < 0:
        parser.error("--deadzone must be >= 0")
    if args.max_speed < MIN_SPEED_UPS:
        parser.error(f"--max-speed must be >= {MIN_SPEED_UPS:.0f}")
    if args.idle_timeout <= 0:
        parser.error("--idle-timeout must be > 0")
    if args.return_guard < 0:
        parser.error("--return-guard must be >= 0")
    if not (0.0 < args.smoothing <= 1.0):
        parser.error("--smoothing must be in (0, 1]")
    return args
