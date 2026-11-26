from __future__ import annotations

import math
import time
from collections import deque

from .core import Differentiator, GestureDetector, PointerMapper, VelocitySmoother

VK_BROWSER_BACK, VK_BROWSER_FORWARD = 0xA6, 0xA7
CLICK_ACTIONS = ("left_click", "right_click", "double_click", "middle_click")


class Controller:
    STALE = 0.25           # seconds without samples before the pointer stops
    RELEASE_DRAG = 2.0     # seconds without samples before a held drag is released

    def __init__(self, cfg, source, out, clock=time.monotonic, log=print):
        self.cfg, self.source, self.out, self.clock, self.log = cfg, source, out, clock, log
        self.mapper = PointerMapper(cfg)
        self.smoother = VelocitySmoother(cfg.smoothing_ms / 1000.0)
        self.diff = Differentiator()
        self.gestures = GestureDetector(cfg)
        self.rate = (0.0, 0.0)
        self.last_sample_at = None
        self.paused = False
        self.scroll_mode = False
        self.drag_locked = False
        self.quit = False
        self._res = [0.0, 0.0]
        self._scroll_acc = [0.0, 0.0]
        self.history = deque(maxlen=600)
        self._last_tick = None
        self._dwell_anchor = None
        self._dwell_since = 0.0
        self._dwell_armed = True
        self._dwell_origin = None

    # --- main loop -----------------------------------------------------------------------
    def run(self, hz: float = 120.0):
        period = 1.0 / hz
        while not self.quit:
            t0 = self.clock()
            self.tick(t0)
            if getattr(self.source, "error", None):
                raise SystemExit(self.source.error)
            time.sleep(max(0.0, period - (self.clock() - t0)))

    def tick(self, now=None):
        now = self.clock() if now is None else now
        dt = 0.0 if self._last_tick is None else min(now - self._last_tick, 0.1)
        self._last_tick = now

        for name in self.out.poll_hotkeys():
            self.perform(name, now, gesture=False)
        for s in self.source.drain():
            self.last_sample_at = now
            self._on_sample(s)

        silent = float("inf") if self.last_sample_at is None else now - self.last_sample_at
        stale = silent > self.STALE
        if stale:
            self.rate = (0.0, 0.0)
            self.diff.reset()
        if self.drag_locked and silent > self.RELEASE_DRAG:
            self.perform("drag_lock", now, gesture=False)

        if stale or self.paused:
            target = (0.0, 0.0)
        else:
            target = self.mapper.velocity(*self.rate)
        vx, vy = self.smoother.step(*target, dt)

        x, y = self.out.cursor_pos()
        if dt > 0 and not self.paused:
            if self.scroll_mode:
                self._scroll(vx, vy, dt)
            else:
                x, y = self._move(vx, vy, dt, x, y)
        self.history.append((now, x, y))
        self._dwell(now, x, y)

    # --- internals -----------------------------------------------------------------------
    def _on_sample(self, s):
        r = self.diff.update(s.t, s.yaw, s.pitch, s.roll)
        if r:
            self.rate = (r[0], r[1])
        for name, t0 in self.gestures.update(s.t, s.yaw, s.pitch, s.roll):
            self.perform(self.cfg.gestures.get(name, "none"), t0, gesture=True)

    def _move(self, vx, vy, dt, x, y):
        self._res[0] += vx * dt
        self._res[1] += vy * dt
        ix, iy = int(self._res[0]), int(self._res[1])
        if not (ix or iy):
            return x, y
        self._res[0] -= ix
        self._res[1] -= iy
        l, t, r, b = self.out.bounds()
        nx, ny = min(max(x + ix, l), r - 1), min(max(y + iy, t), b - 1)
        self.out.set_cursor(nx, ny)
        return nx, ny

    def _scroll(self, vx, vy, dt):
        unit = 120.0 / self.cfg.scroll_px_per_notch
        self._scroll_acc[0] += vx * dt * unit            # look right -> scroll right
        self._scroll_acc[1] += -vy * dt * unit           # look down  -> scroll down
        send = [0, 0]
        for i in (0, 1):
            if abs(self._scroll_acc[i]) >= 20:
                send[i] = int(self._scroll_acc[i])
                self._scroll_acc[i] -= send[i]
        if send[0] or send[1]:
            self.out.scroll(send[0], send[1])

    def _pos_at(self, t):
        pos = None
        for ts, x, y in self.history:
            if ts <= t:
                pos = (x, y)
            else:
                break
        return pos

    def _dwell(self, now, x, y):
        c = self.cfg
        if c.dwell_seconds <= 0 or self.paused or self.scroll_mode or self.drag_locked:
            self._dwell_anchor = None
            return
        pos = (x, y)
        if self._dwell_anchor is None or math.dist(self._dwell_anchor, pos) > c.dwell_radius:
            self._dwell_anchor, self._dwell_since = pos, now
            if not self._dwell_armed and self._dwell_origin and \
                    math.dist(self._dwell_origin, pos) > 3 * c.dwell_radius:
                self._dwell_armed = True
            return
        if self._dwell_armed and now - self._dwell_since >= c.dwell_seconds:
            self._dwell_armed, self._dwell_origin = False, pos
            self.out.click("left")
            self._beep()

    def _beep(self):
        if self.cfg.beep:
            self.out.beep()

    def perform(self, action, t, gesture=False):
        if action in ("none", "", None):
            return
        if action == "quit":
            self.quit = True
            return
        if self.paused and action != "pause":
            return
        if action == "pause":
            self.paused = not self.paused
            if self.paused and self.drag_locked:
                self.out.button("left", False)
                self.drag_locked = False
            self.log("Paused" if self.paused else "Resumed")
            self._beep()
            return
        if action in CLICK_ACTIONS and gesture:
            pos = self._pos_at(t)
            if pos:                                   # land where you were pointing before the gesture
                self.out.set_cursor(*pos)
        if action == "left_click":
            self.out.click("left")
        elif action == "right_click":
            self.out.click("right")
        elif action == "double_click":
            self.out.click("left", 2)
        elif action == "middle_click":
            self.out.click("middle")
        elif action == "drag_lock":
            self.drag_locked = not self.drag_locked
            self.out.button("left", self.drag_locked)
            self.log("Drag lock ON" if self.drag_locked else "Drag lock OFF")
        elif action == "scroll_mode":
            self.scroll_mode = not self.scroll_mode
            self.log("Scroll mode ON" if self.scroll_mode else "Scroll mode OFF")
        elif action == "recenter":
            l, tp, r, b = self.out.bounds()
            self.out.set_cursor((l + r) // 2, (tp + b) // 2)
        elif action == "back":
            self.out.key(VK_BROWSER_BACK)
        elif action == "forward":
            self.out.key(VK_BROWSER_FORWARD)
        if action in CLICK_ACTIONS:
            self._beep()

    def shutdown(self):
        if self.drag_locked:
            self.out.button("left", False)
            self.drag_locked = False
        self.source.stop()
        self.out.close()
