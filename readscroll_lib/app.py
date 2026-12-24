"""Main application loop, signal handling, and shutdown orchestration."""

import os
import signal
import sys
import time

from .camera import Camera
from .cli import parse_args
from .config import (
    CAM_FPS,
    ENTRY_SETTLE_MS,
    HAND_LOST_GRACE_MS,
    MIN_SPEED_UPS,
    REANCHOR_AFTER_MS,
    RETURN_GUARD_MS,
    SCROLLER_HZ,
    TAU_SLOWDOWN_S,
    TAU_SPEEDUP_S,
    UNITS_PER_NOTCH,
    speed_for_deflection,
)
from .injector import WheelInjector
from .model import ensure_model
from .scroller import ScrollEngine
from .tracker import HandTracker


class Shutdown(Exception):
    """Raised internally to unwind the main loop on SIGINT/SIGTERM."""


_shutdown_requested = False


def _install_signal_handlers() -> None:
    def handler(signum, _frame):
        global _shutdown_requested
        _shutdown_requested = True
        print(
            f"\n[readscroll] Signal {signum} received — stopping scroller, "
            "releasing webcam and closing uinput...",
            flush=True,
        )
        raise Shutdown()

    signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGTERM, handler)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    deadzone = args.deadzone
    alpha = args.smoothing
    return_guard_ms = args.return_guard

    if not (0.0 < alpha <= 1.0):
        print("[readscroll] --smoothing must be in (0, 1].", file=sys.stderr)
        return 2

    if os.geteuid() == 0:
        print("[readscroll] Refusing to run as root (uinput works fine unprivileged).", file=sys.stderr)
        return 2

    # Install handlers before any device/model setup so an early Ctrl+C
    # unwinds cleanly instead of printing a traceback.
    _install_signal_handlers()

    injector = engine = camera = tracker = None
    try:
        model_path = ensure_model(args.model)
        injector = WheelInjector()
        engine = ScrollEngine(injector)
        camera = Camera()
        tracker = HandTracker(model_path)
    except (Shutdown, KeyboardInterrupt):
        print("\n[readscroll] Stopped during startup.")
        if engine is not None:
            engine.stop()
        if tracker is not None:
            tracker.close()
        if camera is not None:
            camera.close()
        if injector is not None:
            injector.close()
        return 130
    except Exception:
        # A later constructor failing (e.g. no webcam) must not leak the
        # already-created uinput device / camera.
        if engine is not None:
            engine.stop()
        if tracker is not None:
            tracker.close()
        if camera is not None:
            camera.close()
        if injector is not None:
            injector.close()
        raise

    print("[readscroll] Starting: camera 320x240 @ "
          f"{CAM_FPS} FPS, headless, no GUI.")
    print(f"[readscroll] Tracking point: {args.point} | hand enters frame -> anchor set, "
          f"{ENTRY_SETTLE_MS}ms settle, then position scrolling arms.")
    print(f"[readscroll] Deadzone ±{deadzone} | hold hand below anchor = scroll DOWN, "
          f"above = scroll UP.")
    print(f"[readscroll] Speed: {MIN_SPEED_UPS:.0f} units/s at deadzone edge -> "
          f"{args.max_speed:.0f} units/s at full deflection "
          f"({args.max_speed / UNITS_PER_NOTCH:.0f} notches/s), smoothstep ramp.")
    print(f"[readscroll] Scroller thread: {SCROLLER_HZ} Hz with velocity easing "
          f"(tau {TAU_SPEEDUP_S}/{TAU_SLOWDOWN_S}s) — smooth, sub-notch steps.")
    print(f"[readscroll] After scrolling: only the RETURN direction is suppressed, "
          f"released after {return_guard_ms:.0f}ms in deadzone; same-direction waves stay instant.")
    print(f"[readscroll] Hold still in the deadzone ~{REANCHOR_AFTER_MS / 1000:.0f}s to re-anchor.")
    print("[readscroll] Ctrl+C to stop; auto-exits after "
          f"{args.idle_timeout:.0f}s with no hand in frame.")

    if args.calibrate:
        print("[readscroll] CALIBRATION MODE — no scroll events will be emitted. Press Ctrl+C to quit.")

    # Anchor / scroll state (owned by the camera/tracking loop).
    anchor_y: float | None = None
    smoothed_y: float | None = None   # EMA-smoothed tracked y
    activate_at_ms = 0.0     # end of the 200ms entry settle
    entry_pending = False    # True until the entry settle expires
    guard_dir = 0            # direction suppressed on the return trip (+1 up / -1 down)
    guard_settle_since_ms = 0.0  # when the hand first settled in the deadzone under guard
    last_scroll_dir = 0      # direction of the most recent scroll episode
    was_scrolling = False    # True on the last frame that had a nonzero target
    resting_since_ms = 0.0   # when the hand last entered the inner resting zone
    lost_since_ms = 0.0      # monotonic ms when the hand was last seen

    idle_no_hand_s = 0.0
    last_frame_t = time.monotonic()
    frame_index = 0
    last_ts_ms = -1  # MediaPipe timestamps must be strictly increasing

    exit_code = 0
    try:
        if not args.calibrate:
            engine.start()

        while not _shutdown_requested:
            frame = camera.read()
            if frame is None:
                # Camera stall: refresh last_frame_t so the stall does not get
                # absorbed into idle_no_hand_s on the next hand-missing frame.
                last_frame_t = time.monotonic()
                time.sleep(0.01)
                continue

            now_ms = time.monotonic() * 1000.0
            ts_ms = int(frame_index * (1000.0 / CAM_FPS))
            if ts_ms <= last_ts_ms:
                ts_ms = last_ts_ms + 1
            last_ts_ms = ts_ms
            frame_index += 1

            y_raw = tracker.hand_y(frame, ts_ms, point=args.point)

            if y_raw is None:
                # Hand missing: keep counting idle time, but only reset the
                # anchor after the grace period. During grace the scroller
                # simply glides to a stop (target = 0 via easing).
                idle_no_hand_s += time.monotonic() - last_frame_t
                last_frame_t = time.monotonic()

                engine.set_target(0.0)
                # Hand loss cancels the return guard: re-entry always goes
                # through the normal 200ms settle with a fresh anchor.
                guard_dir = 0
                guard_settle_since_ms = 0.0
                last_scroll_dir = 0
                entry_pending = False
                was_scrolling = False
                if lost_since_ms == 0.0:
                    lost_since_ms = now_ms

                if (now_ms - lost_since_ms) > HAND_LOST_GRACE_MS and anchor_y is not None:
                    anchor_y = None
                    smoothed_y = None
                    resting_since_ms = 0.0
                    activate_at_ms = 0.0

                if idle_no_hand_s >= args.idle_timeout:
                    print(f"[readscroll] No hand for {args.idle_timeout:.0f}s — exiting cleanly.")
                    break

                if args.calibrate:
                    state = "lost" if anchor_y is not None else "none"
                    sys.stdout.write(
                        f"\rhand: {state:<9} anchor={anchor_y if anchor_y is not None else 0:.3f} "
                        f"y=---     offset=---    target=0 u/s        "
                    )
                    sys.stdout.flush()
                continue

            idle_no_hand_s = 0.0
            lost_since_ms = 0.0
            last_frame_t = time.monotonic()

            # --- Dynamic anchor on (re)entry; EMA smoothing starts fresh.
            if anchor_y is None:
                anchor_y = y_raw
                smoothed_y = y_raw
                activate_at_ms = now_ms + ENTRY_SETTLE_MS
                entry_pending = True
                guard_dir = 0
                guard_settle_since_ms = 0.0
                last_scroll_dir = 0
                was_scrolling = False
                resting_since_ms = 0.0

            # --- EMA input smoothing on the tracked y.
            smoothed_y = alpha * y_raw + (1.0 - alpha) * smoothed_y
            y = smoothed_y
            offset = y - anchor_y

            # --- Expire the entry settle: scrolling is now live.
            if entry_pending and now_ms >= activate_at_ms:
                entry_pending = False

            if args.calibrate:
                # Mirror the live-mode return-guard state machine so this
                # readout matches real behaviour (guard_dir otherwise stays
                # 0 here and the "guard (return)" state is unreachable).
                if not entry_pending:
                    if abs(offset) <= deadzone:
                        if was_scrolling:
                            was_scrolling = False
                            guard_dir = -last_scroll_dir
                            guard_settle_since_ms = 0.0
                        if guard_dir != 0:
                            if guard_settle_since_ms == 0.0:
                                guard_settle_since_ms = now_ms
                            elif now_ms - guard_settle_since_ms >= return_guard_ms:
                                guard_dir = 0
                                guard_settle_since_ms = 0.0
                    else:
                        guard_settle_since_ms = 0.0
                        live_dir = -1 if offset > 0 else 1
                        if guard_dir != live_dir:
                            was_scrolling = True
                            last_scroll_dir = live_dir
                wanted_dir = 0 if abs(offset) <= deadzone else (-1 if offset > 0 else 1)
                blocked = guard_dir != 0 and guard_dir == wanted_dir
                target_mag = (
                    0.0 if (blocked or entry_pending) else
                    speed_for_deflection(max(abs(offset) - deadzone, 0.0), args.max_speed)
                )
                if entry_pending:
                    state = "settling"
                elif blocked:
                    state = "guard (return)"
                elif offset > deadzone:
                    state = f"DOWN {target_mag:.0f} u/s"
                elif offset < -deadzone:
                    state = f"UP   {target_mag:.0f} u/s"
                else:
                    state = "deadzone"
                sys.stdout.write(
                    f"\rhand: tracked  anchor={anchor_y:.3f} y={y:.3f} "
                    f"offset={offset:+.3f}  target={target_mag:>7.0f} u/s  {state:<14} "
                )
                sys.stdout.flush()
                continue

            # --- Settle period after hand entry: no scrolling yet.
            if entry_pending:
                engine.set_target(0.0)
                continue

            # --- Forgiving deadzone: rest posture and tremor emit nothing.
            if abs(offset) <= deadzone:
                engine.set_target(0.0)

                # A scroll episode just ended: guard ONLY the opposite (return)
                # direction. Same-direction waves remain instantly available,
                # so you never have to pause or over-rotate between scrolls.
                if was_scrolling:
                    was_scrolling = False
                    guard_dir = -last_scroll_dir
                    guard_settle_since_ms = 0.0
                if guard_dir != 0:
                    if guard_settle_since_ms == 0.0:
                        guard_settle_since_ms = now_ms
                    elif now_ms - guard_settle_since_ms >= return_guard_ms:
                        guard_dir = 0
                        guard_settle_since_ms = 0.0

                # Auto re-anchor: hold well inside the deadzone (inner half)
                # for a moment and the anchor drifts to your current position,
                # recovering from awkward entry poses or slow posture drift.
                if abs(offset) <= deadzone * 0.5:
                    if resting_since_ms == 0.0:
                        resting_since_ms = now_ms
                    elif now_ms - resting_since_ms >= REANCHOR_AFTER_MS:
                        anchor_y = y
                        resting_since_ms = 0.0
                else:
                    resting_since_ms = 0.0
                continue
            guard_settle_since_ms = 0.0

            # --- Natural directional scrolling, speed scales with deflection.
            # Hand below anchor -> scroll DOWN (negative velocity).
            if offset > 0:
                direction = -1
            else:
                direction = +1

            # Suppress only the return direction while the guard is active.
            if guard_dir == direction:
                engine.set_target(0.0)
                continue

            target = direction * speed_for_deflection(abs(offset) - deadzone, args.max_speed)
            was_scrolling = True
            last_scroll_dir = direction
            engine.set_target(target)

    except Shutdown:
        pass
    except KeyboardInterrupt:
        pass
    finally:
        print()
        # Shutdown order matters: stop the scroller thread first so it cannot
        # emit events into a closing device, then release tracker/camera/
        # injector (webcam LED off, virtual mouse removed).
        engine.stop()
        tracker.close()
        camera.close()
        injector.close()
        print("[readscroll] Stopped. Webcam released, uinput device closed.")

    return exit_code
