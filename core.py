"""Pure-Python motion maths: no OS or camera code in here, so it is easy to test."""
from __future__ import annotations

import math
from collections import deque


def wrap180(a: float) -> float:
    return (a + 180.0) % 360.0 - 180.0


class Differentiator:
    """Turns absolute angles (deg) into angular rates (deg/s), wrap-around and gap safe."""

    def __init__(self, max_gap: float = 0.5):
        self.max_gap = max_gap
        self.prev = None

    def reset(self):
        self.prev = None

    def update(self, t, yaw, pitch, roll):
        prev, self.prev = self.prev, (t, yaw, pitch, roll)
        if prev is None:
            return None
        dt = t - prev[0]
        if dt <= 1e-4 or dt > self.max_gap:
            return None
        return (wrap180(yaw - prev[1]) / dt,
                wrap180(pitch - prev[2]) / dt,
                wrap180(roll - prev[3]) / dt)


class PointerMapper:
    """Velocity mapping: pointer speed follows how fast the head turns (no calibration, no drift).

    Convention: yaw rate + = head turning right, pitch rate + = head turning up.
    """

    def __init__(self, cfg):
        self.cfg = cfg

    def _axis(self, rate: float) -> float:
        c = self.cfg
        s = abs(rate)
        if s <= c.dead_zone:
            return 0.0
        s -= c.dead_zone
        gain = 1.0 + c.accel * min(s / c.accel_ref, 1.0)
        return math.copysign(s * gain * c.sensitivity, rate)

    def velocity(self, yaw_rate: float, pitch_rate: float):
        vx = self._axis(yaw_rate)
        vy = self._axis(-pitch_rate)          # screen y grows downwards
        if self.cfg.invert_x:
            vx = -vx
        if self.cfg.invert_y:
            vy = -vy
        return vx, vy


class VelocitySmoother:
    def __init__(self, tau_s: float):
        self.tau = tau_s
        self.vx = 0.0
        self.vy = 0.0

    def step(self, tx, ty, dt):
        a = 1.0 if self.tau <= 0 or dt <= 0 else 1.0 - math.exp(-dt / self.tau)
        self.vx += (tx - self.vx) * a
        self.vy += (ty - self.vy) * a
        return self.vx, self.vy


def count_swings(values, min_amp):
    """Count direction swings of at least `min_amp`. Returns (swings, index_where_motion_began)."""
    if len(values) < 2:
        return 0, 0
    swings, direction, ext = 0, 0, values[0]
    start_idx = None
    for i, v in enumerate(values[1:], start=1):
        if start_idx is None and abs(v - values[0]) >= 0.3 * min_amp:
            start_idx = max(i - 1, 0)
        if direction == 0:
            if abs(v - ext) >= min_amp:
                direction, ext, swings = (1 if v > ext else -1), v, swings + 1
        elif direction == 1:
            if v > ext:
                ext = v
            elif ext - v >= min_amp:
                direction, ext, swings = -1, v, swings + 1
        else:
            if v < ext:
                ext = v
            elif v - ext >= min_amp:
                direction, ext, swings = 1, v, swings + 1
    return swings, (start_idx or 0)


class GestureDetector:
    """Detects nod, shake and held tilts from a stream of absolute angles."""
    WINDOW = 1.0

    def __init__(self, cfg):
        self.cfg = cfg
        self.hist = deque()
        self.last_fire = -1e9
        self._tilt_since = {"tilt_left": None, "tilt_right": None}
        self._tilt_armed = True

    def update(self, t, yaw, pitch, roll):
        """Returns a list of (gesture_name, time_motion_started)."""
        c, h = self.cfg, self.hist
        h.append((t, yaw, pitch, roll))
        while h and t - h[0][0] > self.WINDOW:
            h.popleft()
        cooling = (t - self.last_fire) < c.gesture_cooldown

        name = self._tilt(t, roll, cooling)
        if name:
            self.last_fire = t
            return [(name, t)]
        if cooling or len(h) < 5:
            return []

        y0, p0 = h[0][1], h[0][2]
        yaws = [wrap180(s[1] - y0) for s in h]
        pitches = [wrap180(s[2] - p0) for s in h]
        p_sw, p_start = count_swings(pitches, c.nod_deg)
        y_sw, y_start = count_swings(yaws, c.shake_deg)
        y_rng = max(yaws) - min(yaws)
        p_rng = max(pitches) - min(pitches)

        event = None
        if y_sw >= 3 and p_sw < 2:
            event = ("shake", h[y_start][0])
        elif p_sw >= 2 and y_sw < 2 and y_rng < 0.7 * p_rng:
            event = ("nod", h[p_start][0])
        if event:
            self.last_fire = t
            h.clear()
            return [event]
        return []

    def _tilt(self, t, roll, cooling):
        c = self.cfg
        fired = None
        for name, cond in (("tilt_right", roll >= c.tilt_deg), ("tilt_left", roll <= -c.tilt_deg)):
            if not cond:
                self._tilt_since[name] = None
            elif self._tilt_since[name] is None:
                self._tilt_since[name] = t
            elif (self._tilt_armed and not cooling and t - self._tilt_since[name] >= c.tilt_hold
                  and c.gestures.get(name, "none") != "none"):
                self._tilt_armed = False
                fired = name
        if abs(roll) < c.tilt_deg / 2:
            self._tilt_armed = True
        return fired
