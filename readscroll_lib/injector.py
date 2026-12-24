"""uinput virtual mouse: high-resolution wheel events with legacy notches."""

from .config import MAX_CATCHUP_NOTCH_EVENTS, UNITS_PER_NOTCH


class WheelInjector:
    """Emits real hardware mouse events through /dev/uinput.

    Registers the full EV_REL (REL_X, REL_Y, REL_WHEEL, REL_WHEEL_HI_RES) and
    EV_KEY (BTN_LEFT, BTN_RIGHT) capability set under the name
    "readscroll-virtual-mouse", so libinput (in Wayland and X11 sessions
    alike) recognizes it as a complete mouse and never drops scroll events.

    SANITY (accumulator <-> notch relationship): scroll_units(60) followed by
    scroll_units(60) accumulates 2x60 = 120 hi-res units and emits exactly ONE
    REL_WHEEL notch in the second call's SYN frame. Verified by:
        injector.scroll_units(60); assert injector._notches_emitted == 0
        injector.scroll_units(60); assert injector._notches_emitted == 1
    """

    def __init__(self) -> None:
        from evdev import UInput, ecodes

        e = ecodes
        self._ui = UInput(
            name="readscroll-virtual-mouse",
            events={
                e.EV_REL: [e.REL_X, e.REL_Y, e.REL_WHEEL, e.REL_WHEEL_HI_RES],
                e.EV_KEY: [e.BTN_LEFT, e.BTN_RIGHT],
            },
            bustype=e.BUS_USB,
            vendor=0x1D6B,  # Linux Foundation
            product=0x0003,  # generic hub-ish placeholder
            version=0x0001,
        )
        self._ecodes = e
        self._notch_acc = 0        # residual hi-res units toward the next notch
        self._notches_emitted = 0  # lifetime REL_WHEEL notch counter (debugging)

    def scroll_units(self, units: int) -> None:
        """Emit `units` hi-res wheel units (+/-120 units = one legacy notch).

        Writes REL_WHEEL_HI_RES = units, then emits REL_WHEEL +/-1 for every
        full 120 units accumulated, all in a single SYN frame. The residual
        fractional remainder is kept, so slow speeds still produce tiny,
        steady sub-notch steps exactly like a real hi-res wheel.
        Sign convention: +1 = scroll up, -1 = scroll down.
        """
        if units == 0:
            return
        e = self._ecodes
        self._notch_acc += units
        self._ui.write(e.EV_REL, e.REL_WHEEL_HI_RES, units)

        notches = 0
        while abs(self._notch_acc) >= UNITS_PER_NOTCH and notches < MAX_CATCHUP_NOTCH_EVENTS:
            notch = 1 if self._notch_acc > 0 else -1
            self._ui.write(e.EV_REL, e.REL_WHEEL, notch)
            self._notch_acc -= notch * UNITS_PER_NOTCH
            notches += 1
            self._notches_emitted += 1
        if abs(self._notch_acc) >= UNITS_PER_NOTCH:
            # Pathological catch-up burst (should never happen at sane speeds):
            # drop the excess rather than queueing an unbounded event storm.
            self._notch_acc = 0
        self._ui.syn()

    def close(self) -> None:
        try:
            self._ui.close()
        except Exception:
            pass
