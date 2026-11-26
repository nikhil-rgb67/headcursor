# HeadCursor (Windows)

Move the Windows mouse pointer with your head. Turn to point, nod to click, shake to pause.
Inspired by [AirCursor](https://github.com/m-afham/AirCursor) (macOS), but it does **not** depend on AirPods.

## Why not "any earbuds"?

AirCursor reads the motion sensors inside AirPods through an Apple-only API. Ordinary earbuds and
headphones have no motion sensors, and Windows has no API for AirPods' sensors. So HeadCursor
takes head pose from sources that work with **any** headphones (or none):

| Source | Needs | Notes |
|---|---|---|
| `webcam` (default) | any webcam | MediaPipe Face Mesh, runs locally, nothing is sent anywhere |
| `udp` | any tracker that sends the *opentrack UDP* format | IMU boards, phone apps, other trackers; port 4242 |
| `sim` | nothing | fake head, to test the pipeline |

## Install (Windows 10/11, Python 3.9 - 3.12)

```
setup.bat
.venv\Scripts\python -m headcursor --preview
```

`--preview` shows the camera with a green dot on your nose so you can check tracking.

## Controls (defaults)

| You do | HeadCursor does |
|---|---|
| Turn head | Moves the pointer (velocity mapping: no calibration, no drift) |
| Nod | Left click, landing where you were pointing *before* the nod |
| Shake head | Pause / resume |
| Rest still (`--dwell 0.8`) | Click after resting; **off by default** (it can't tell text from buttons) |
| Tilt left/right | Off by default; set to `back` / `forward` etc. in the config |

Hotkeys: **Ctrl+Alt+T** pause, **Ctrl+Alt+S** scroll mode (look up/down/left/right), **Ctrl+Alt+C** recenter,
**Ctrl+Alt+D** drag lock, **Ctrl+Alt+Q** quit.

Actions you can bind to nod / shake / tilt_left / tilt_right: `left_click right_click double_click
middle_click drag_lock pause recenter scroll_mode back forward quit none`.

## Options

```
python -m headcursor --source udp --udp-port 4242
python -m headcursor --sensitivity 30 --dwell 0.8
python -m headcursor --nod-action double_click --shake-action pause
python -m headcursor --invert-x --invert-y        # if a direction feels reversed
python -m headcursor --dry-run --source sim       # print actions, don't touch the real pointer
python -m headcursor --sensitivity 25 --save-config
```

Config file: `%APPDATA%\HeadCursor\config.json` (every field is documented in `headcursor/config.py`).

## Tuning tips

- Pointer jittery: raise `dead_zone` or `smoothing_ms`. Pointer sluggish: raise `sensitivity`.
- Nods missed or too easy: change `nod_deg`. Webcam angles are approximate (not calibrated degrees), so expect to tune.
- Sit with your face lit from the front; strong backlight hurts tracking.
- The pointer stops by itself when the face is lost for 0.25 s.

## UDP input

Send 48 bytes per packet: six little-endian doubles `x, y, z, yaw, pitch, roll` (cm / degrees).
Convention used here: yaw + = turn right, pitch + = look up, roll + = tilt to the right shoulder.
By default it listens on 127.0.0.1 only; use `--udp-host 0.0.0.0` to accept a phone on your Wi-Fi
(anyone on that network could then move your pointer, so use it on trusted networks only).

## Layout

```
headcursor/core.py         differentiator, pointer mapping, nod/shake/tilt detection (pure Python)
headcursor/controller.py   state machine: pause, scroll, drag lock, dwell, click-where-you-pointed
headcursor/winout.py       Win32 SendInput / SetCursorPos via ctypes
headcursor/sources/        webcam, udp, sim
tests/test_core.py         python -m unittest discover -s tests
```

## Status

Version 0.1. The motion logic, gestures, controller and UDP input are unit-tested. The Win32 output layer
and the live webcam path were written for Windows but have not been run on real Windows hardware yet, so expect to
tune thresholds and please report issues. A tray icon / settings window and Windows UI Automation
(to click only real buttons, like AirCursor's hover click) are the natural next steps.

MIT licensed.
