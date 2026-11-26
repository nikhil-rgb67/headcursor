from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, fields

ACTIONS = (
    "none", "left_click", "right_click", "double_click", "middle_click",
    "drag_lock", "pause", "recenter", "scroll_mode", "back", "forward", "quit",
)
GESTURES = ("nod", "shake", "tilt_left", "tilt_right")


@dataclass
class Config:
    # input
    source: str = "webcam"          # webcam | udp | sim
    camera_index: int = 0
    webcam_scale: float = 150.0     # approx. degrees per unit of face-landmark offset
    udp_host: str = "127.0.0.1"     # use 0.0.0.0 to accept packets from a phone on your LAN
    udp_port: int = 4242            # opentrack default
    preview: bool = False
    # pointer
    sensitivity: float = 20.0       # pixels per degree of head turn
    dead_zone: float = 4.0          # deg/s ignored (kills jitter)
    accel: float = 1.0              # extra gain at high speed (0 = linear)
    accel_ref: float = 60.0         # deg/s where acceleration is maxed out
    smoothing_ms: float = 60.0
    invert_x: bool = False
    invert_y: bool = False
    # dwell ("hover") click; 0 = off
    dwell_seconds: float = 0.0
    dwell_radius: int = 12
    # gestures (angles are in degrees)
    nod_deg: float = 12.0
    shake_deg: float = 14.0
    tilt_deg: float = 20.0
    tilt_hold: float = 0.5
    gesture_cooldown: float = 1.0
    gestures: dict = field(default_factory=lambda: {
        "nod": "left_click", "shake": "pause",
        "tilt_left": "none", "tilt_right": "none",
    })
    # scrolling
    scroll_px_per_notch: float = 60.0
    beep: bool = True


def config_path() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    return os.path.join(base, "HeadCursor", "config.json")


def load(path: str | None = None) -> Config:
    cfg = Config()
    try:
        with open(path or config_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return cfg
    known = {f.name for f in fields(Config)}
    for key, value in data.items():
        if key not in known:
            continue
        if key == "gestures" and isinstance(value, dict):
            cfg.gestures.update(value)
        else:
            setattr(cfg, key, value)
    return cfg


def save(cfg: Config, path: str | None = None) -> str:
    from dataclasses import asdict
    path = path or config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(asdict(cfg), f, indent=2)
    return path
