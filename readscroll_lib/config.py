"""Tunable constants and the continuous speed curve.

All distances are normalized image coordinates (0..1), all speeds are
hi-res wheel units/sec (120 units = one legacy wheel notch).
"""

# --- Model / camera ----------------------------------------------------------

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
MODEL_FILENAME = "hand_landmarker.task"

CAM_INDEX = 0
CAM_WIDTH = 320
CAM_HEIGHT = 240
CAM_FPS = 30

# --- Tracking points ---------------------------------------------------------

# fingertip — average of middle (8) and ring (12) fingertips: moves a lot with
#             small finger waves, ideal for a reclined reading posture.
# palm      — average of wrist (0) + middle MCP (9): steadier, needs more arm
#             movement.
POINT_MODES = {
    "fingertip": (8, 12),
    "palm": (0, 9),
}

# --- Anchor / deadzone scroll model ------------------------------------------

ENTRY_SETTLE_MS = 200    # ignore scroll for this long after the hand enters frame
RETURN_GUARD_MS = 200    # deadzone dwell that releases the return-direction guard
DEFAULT_DEADZONE = 0.035 # |y - anchor_y| within this emits nothing
FULL_SPEED_EXTRA = 0.10  # deflection past the deadzone that reaches max speed
MIN_SPEED_UPS = 150.0    # hi-res units/sec right at the deadzone edge
DEFAULT_MAX_SPEED_UPS = 2400.0  # hi-res units/sec at full deflection (= 20 notches/s)
REANCHOR_AFTER_MS = 1200 # hold hand well inside the deadzone this long to re-anchor
HAND_LOST_GRACE_MS = 400 # keep the anchor (target=0) this long before resetting it

# --- Input smoothing (EMA on the tracked hand y) -----------------------------

SMOOTHING_ALPHA = 0.4    # higher = more responsive, 1.0 = raw (no smoothing)

# --- Scroller thread ---------------------------------------------------------

SCROLLER_HZ = 120                       # scroller loop rate (~8 ms iterations)
TAU_SPEEDUP_S = 0.08                    # velocity easing when speeding up
TAU_SLOWDOWN_S = 0.12                   # velocity easing when slowing/stopping
VEL_SNAP_TOLERANCE = 5.0                # snap |velocity| below this to 0 when target is 0
UNITS_PER_NOTCH = 120                   # hi-res units per legacy REL_WHEEL notch
MAX_CATCHUP_NOTCH_EVENTS = 4            # max REL_WHEEL notches per scroll_units() call

# --- Idle timeout ------------------------------------------------------------

DEFAULT_IDLE_TIMEOUT_S = 300  # 5 minutes


def speed_for_deflection(extra: float, max_speed: float) -> float:
    """Continuous smoothstep speed in hi-res units/sec.

    extra: deflection past the deadzone edge (normalized y, >= 0).
    Returns 0 for extra <= 0, then ramps smoothly from MIN_SPEED_UPS at the
    edge up to max_speed at FULL_SPEED_EXTRA deflection.
    """
    if extra <= 0.0:
        return 0.0
    t = min(extra / FULL_SPEED_EXTRA, 1.0)
    smooth = t * t * (3.0 - 2.0 * t)
    # Clamp: a max_speed below MIN_SPEED_UPS would otherwise make the curve
    # DECREASE with deflection (150 at the edge falling to max_speed).
    effective_max = max(float(max_speed), MIN_SPEED_UPS)
    return MIN_SPEED_UPS + (effective_max - MIN_SPEED_UPS) * smooth
