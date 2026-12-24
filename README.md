# readscroll

Headless, privacy-first, hands-free scrolling for Linux — **any distribution**,
Wayland or X11 alike — using a webcam, MediaPipe Hand Landmarker, and a
kernel-level `uinput` virtual mouse. Hold your hand above or below its resting
anchor to scroll smoothly — like a trackpad — with tiny finger movements from
a reclined chair.

Developed and tested on Fedora KDE Plasma, but nothing Fedora-specific:
readscroll relies only on standard Linux kernel interfaces (`/dev/uinput`,
V4L2 webcam), so it runs the same on any modern distro.

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue)](#requirements)
![Platform: Linux](https://img.shields.io/badge/platform-Linux-lightgrey)
![MediaPipe](https://img.shields.io/badge/mediapipe-HandLandmarker-orange)
[![Privacy: local only](https://img.shields.io/badge/privacy-local--only-brightgreen)](#privacy)

## Contents

- [Quick start](#quick-start)
- [Features](#features)
- [Privacy](#privacy)
- [Requirements](#requirements)
- [Usage](#usage)
- [Layout](#layout)
- [Troubleshooting](#troubleshooting)
- [License](#license)

## Quick start

### 1. Install the Python 3.12 headers and a C compiler

The `evdev` package compiles a small C extension, so pip needs the Python
3.12 headers and a C compiler. Pick your distro's equivalent:

```bash
# Fedora (tested):
sudo dnf install -y python3.12-devel gcc

# Debian / Ubuntu:
sudo apt install -y python3.12-dev build-essential
```

On any other distro, install the equivalent Python 3.12 development headers
and a C compiler with your package manager.

### 2. Clone and install dependencies

```bash
git clone https://github.com/SuDefRequests/readScroll.git
cd readscroll
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

### 3. (Optional) Add an alias to `~/.bashrc`

```bash
alias readscroll='~/path/to/readscroll/.venv/bin/python ~/path/to/readscroll/readscroll.py'
```

### 4. First run — calibrate before you scroll

```bash
readscroll --calibrate   # live anchor / offset readout, emits no scroll events
readscroll               # normal mode once the readout looks right
```

See [Requirements](#requirements) for the full prerequisite list and
[Usage](#usage) for all flags and gestures.

## Features

- **No GUI, no disk writes, no network after first run.** Frames are 320×240 @
  30 FPS in volatile RAM only. The MediaPipe model is downloaded once on first
  run and then cached locally.
- **Smooth hi-res scrolling.** A dedicated 120 Hz thread eases target velocity
  and emits fractional `REL_WHEEL_HI_RES` deltas (one legacy `REL_WHEEL` notch
  per 120 units), so scrolling glides instead of stepping.
- **Wayland and X11 alike.** Scroll events come from a real kernel virtual
  mouse (`/dev/uinput`), which libinput treats exactly like physical hardware
  in any session or desktop environment — browsers, document viewers,
  terminals, everywhere.
- **Forgiving gestures.** Deadzone, EMA-smoothed tracking, dynamic anchor,
  auto re-anchor while resting, and a directional return guard that blocks
  only the opposite direction on your way back — same-direction waves work
  instantly, with no pause required.
- **Clean exits.** Ctrl+C / SIGTERM / 5-minute no-hand idle timeout all release
  the webcam (LED off) and remove the virtual mouse.

## Privacy

**Your camera frames never leave your machine.**

- **Local processing only.** Webcam frames (320×240 @ 30 FPS) are processed
  in volatile RAM by MediaPipe on your own CPU and are never uploaded,
  streamed, or written to disk.
- **No network after first run.** The only outbound request readscroll ever
  makes is the one-time download of Google's official `hand_landmarker.task`
  model on first run (URL in `readscroll_lib/config.py`, fetched by
  `readscroll_lib/model.py`). After that the model is cached locally
  (`hand_landmarker.task`) and the app runs fully offline.
- **No tracking.** No telemetry, analytics, ads, accounts, or cloud services
  of any kind.
- **Verifiable.** There is exactly one network call in the codebase —
  `urllib.request.urlopen(MODEL_URL, ...)` in `model.py` — so you can audit
  this yourself instead of taking our word for it.

## Requirements

readscroll runs on **any modern Linux distribution** (Wayland or X11, any
desktop environment). It is developed and tested on Fedora KDE Plasma, but
that is only the test environment — nothing in the code is Fedora-specific.
You need:

- **Linux with `/dev/uinput`** — standard kernel interface available on every
  modern distro. Runs as a normal user with no root (the script refuses to run
  as root); on some distros your user may first need access to `/dev/uinput`
  via the `input` group or a udev rule — see [Troubleshooting](#troubleshooting).
- **A webcam at `/dev/video0`** (standard V4L2).
- **Python 3.12** — MediaPipe does not support Python 3.15 yet.
- **Python 3.12 headers + a C compiler** (e.g. Fedora: `python3.12-devel` +
  `gcc`, Debian/Ubuntu: `python3.12-dev` + `build-essential`) — the `evdev`
  package has no prebuilt Linux wheels and must compile a small C extension.

## Usage

```bash
readscroll                       # normal mode
readscroll --calibrate            # live anchor / y / offset / target speed, no scrolling
readscroll --deadzone 0.05        # require a larger hand excursion before scrolling
readscroll --return-guard 300     # longer return-direction suppression (ms)
readscroll --max-speed 3000       # faster top speed (hi-res units/sec; 120 = 1 notch)
readscroll --smoothing 0.3        # steadier tracking (1.0 disables smoothing)
readscroll --point palm           # track wrist/knuckle instead of fingertips
readscroll --idle-timeout 600     # auto-exit after 10 min with no hand
```

### Gestures

1. Put your hand in frame. It takes ~200 ms to arm (so raising your hand
   doesn't scroll). Your entry position becomes the anchor.
2. Move your hand **below** the anchor + deadzone → scroll **down**; **above**
   it → scroll **up**. Distance past the deadzone sets the speed: ~150 u/s at
   the edge up to `--max-speed` at full deflection. No fast swipes needed.
3. To stop, return your hand to within the deadzone (or lower it out of frame).
   Only the opposite (return) direction is briefly suppressed until your hand
   settles in the deadzone for `--return-guard` ms (default 200). Same-direction
   waves work instantly — no pause or extra hand rotation needed.
4. Hold still in the inner half of the deadzone for ~1.2 s to re-anchor if your
   posture drifts. Taking your hand out of frame and back in also re-anchors.

## Layout

```
readscroll.py            thin launcher (keeps the `readscroll` alias working)
readscroll_lib/
  config.py              constants + smoothstep speed curve
  cli.py                 CLI flags
  model.py               one-time model download
  camera.py              V4L2 capture (320x240 @ 30 FPS, 1-frame buffer)
  tracker.py             MediaPipe HandLandmarker wrapper
  injector.py            uinput virtual mouse + hi-res wheel events
  scroller.py            120 Hz easing/accumulator thread
  app.py                 main loop, signal handling, shutdown
tests/                   unittest suite (python -m unittest discover -s tests)
```

The `hand_landmarker.task` model is **not** committed (it is fetched from
Google's official URL on first run).

## Troubleshooting

- **`Cannot open /dev/video0`** — another app (Brave, OBS, another readscroll
  instance) holds the webcam. Close it and retry.
- **No scrolling in an app** — some apps ignore synthetic input? Verify the
  virtual device exists with `cat /proc/bus/input/devices | grep -A4 readscroll`;
  it should show handlers like `mouse3 event19`. If permission errors occur on
  your distro, add your user to the `input` group or install the appropriate
  udev rule for `/dev/uinput`.
- **Too sensitive / not sensitive enough** — tune `--deadzone` and `--smoothing`;
  `--calibrate` shows exactly where your offsets land.

## License

MIT License — free to use, copy, modify, merge, publish, distribute,
sublicense, and/or sell copies of this software, subject to including the
copyright and permission notice below. The canonical copy is the
[`LICENSE`](LICENSE) file in this repository.

Copyright (c) 2026 Suraj (SuDefRequests)

<details>
<summary>Full MIT License text</summary>

```text
MIT License

Copyright (c) 2026 Suraj (SuDefRequests)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

</details>
