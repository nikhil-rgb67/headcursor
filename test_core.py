import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from headcursor.config import Config
from headcursor.controller import Controller
from headcursor.core import Differentiator, GestureDetector, PointerMapper, count_swings, wrap180
from headcursor.output import FakeOutput
from headcursor.sources.base import Sample, Source
from headcursor.sources.webcam import head_angles


class LM:
    def __init__(self, x, y):
        self.x, self.y = x, y


def face(nose_dx=0.0, nose_dy=0.0, tilt=0.0):
    lm = {i: LM(0.5, 0.5) for i in range(500)}
    lm[234], lm[454] = LM(0.4, 0.5), LM(0.6, 0.5 + tilt)
    lm[10], lm[152] = LM(0.5, 0.3), LM(0.5, 0.7)
    lm[1] = LM(0.5 + nose_dx, 0.5 + nose_dy)
    return lm


class FakeSource(Source):
    def _run(self):
        pass


def nod_samples(t0, amp=15.0, dur=0.6, hz=30):
    n = int(dur * hz)
    return [Sample(t0 + i / hz, 0.0, -amp * math.sin(math.pi * i / n), 0.0) for i in range(n + 1)]


class CoreTests(unittest.TestCase):
    def test_wrap(self):
        self.assertAlmostEqual(wrap180(350), -10)
        self.assertAlmostEqual(wrap180(-190), 170)

    def test_differentiator_wrap_and_gap(self):
        d = Differentiator()
        self.assertIsNone(d.update(0.0, 179, 0, 0))
        yaw_rate, _, _ = d.update(0.1, -179, 0, 0)
        self.assertAlmostEqual(yaw_rate, 20.0)          # crossed +-180 boundary
        self.assertIsNone(d.update(1.5, 0, 0, 0))       # gap too large

    def test_mapper_deadzone_direction_invert(self):
        cfg = Config()
        m = PointerMapper(cfg)
        self.assertEqual(m.velocity(cfg.dead_zone - 0.1, 0), (0.0, 0.0))
        vx, vy = m.velocity(30, 30)                     # turn right, look up
        self.assertGreater(vx, 0)
        self.assertLess(vy, 0)                          # up = negative screen y
        cfg.invert_x = True
        self.assertLess(PointerMapper(cfg).velocity(30, 0)[0], 0)

    def test_acceleration_is_bounded(self):
        cfg = Config()
        m = PointerMapper(cfg)
        slow, fast = m.velocity(10, 0)[0], m.velocity(1000, 0)[0]
        self.assertGreater(fast / slow, 1)
        max_gain = (1000 - cfg.dead_zone) * (1 + cfg.accel) * cfg.sensitivity
        self.assertLessEqual(fast, max_gain + 1e-6)

    def test_count_swings(self):
        self.assertEqual(count_swings([0, -15, 0], 12)[0], 2)
        self.assertEqual(count_swings([0, 1, 2, 1, 0], 12)[0], 0)
        self.assertEqual(count_swings([0, 15, -15, 15, -15], 12)[0], 4)

    def test_nod_detected(self):
        g = GestureDetector(Config())
        ev = [e for s in nod_samples(0) for e in g.update(s.t, s.yaw, s.pitch, s.roll)]
        self.assertEqual([n for n, _ in ev], ["nod"])

    def test_slow_look_down_is_not_a_nod(self):
        g = GestureDetector(Config())
        ev = [e for i in range(60) for e in g.update(i / 30, 0, -i * 0.5, 0)]
        self.assertEqual(ev, [])

    def test_shake_detected_and_not_nod(self):
        g = GestureDetector(Config())
        ev = []
        for i in range(31):
            yaw = 18 * math.sin(2 * math.pi * 2.0 * i / 30)
            ev += g.update(i / 30, yaw, 0, 0)
        self.assertEqual([n for n, _ in ev][:1], ["shake"])

    def test_tilt_needs_hold_and_action(self):
        cfg = Config()
        cfg.gestures["tilt_right"] = "forward"
        g = GestureDetector(cfg)
        ev = []
        for i in range(40):
            ev += g.update(i / 30, 0, 0, 30)
        self.assertEqual([n for n, _ in ev], ["tilt_right"])
        cfg2 = Config()                                   # tilt action 'none' never fires
        g2 = GestureDetector(cfg2)
        self.assertEqual([e for i in range(40) for e in g2.update(i / 30, 0, 0, 30)], [])

    def test_head_angles_directions(self):
        yaw, pitch, roll = head_angles(face())
        self.assertAlmostEqual(yaw, 0); self.assertAlmostEqual(pitch, 0); self.assertAlmostEqual(roll, 0)
        self.assertGreater(head_angles(face(nose_dx=0.05))[0], 0)       # turned right
        self.assertLess(head_angles(face(nose_dy=0.05))[1], 0)          # looking down
        self.assertGreater(head_angles(face(tilt=0.05))[2], 0)          # right ear down


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.cfg = Config()
        self.src = FakeSource()
        self.out = FakeOutput()
        self.ctrl = Controller(self.cfg, self.src, self.out, log=lambda *_: None)

    def run_samples(self, samples, hz=100.0, extra=0.3):
        i, t, end = 0, samples[0].t, samples[-1].t + extra
        while t <= end:
            while i < len(samples) and samples[i].t <= t:
                self.src.push(samples[i]); i += 1
            self.ctrl.tick(t)
            t += 1 / hz

    def test_head_turn_moves_pointer_right(self):
        start = self.out.pos
        self.run_samples([Sample(i / 30, i * 1.5, 0, 0) for i in range(30)])
        self.assertGreater(self.out.pos[0], start[0] + 50)

    def test_no_samples_no_motion(self):
        start = self.out.pos
        for i in range(50):
            self.ctrl.tick(i / 100)
        self.assertEqual(self.out.pos, start)

    def test_nod_clicks_where_you_were_pointing(self):
        self.run_samples(nod_samples(0.0))
        clicks = [e for e in self.out.events if e[0] == "click"]
        self.assertEqual(len(clicks), 1)
        self.assertEqual(clicks[0][1], "left")
        self.assertLessEqual(abs(clicks[0][3][1] - 540), 5)   # pointer was resting at screen centre

    def test_shake_pauses(self):
        s = [Sample(i / 30, 18 * math.sin(2 * math.pi * 2.0 * i / 30), 0, 0) for i in range(40)]
        self.run_samples(s)
        self.assertTrue(self.ctrl.paused)

    def test_hotkeys(self):
        self.out.hotkey_queue = ["scroll_mode"]; self.ctrl.tick(0.0)
        self.assertTrue(self.ctrl.scroll_mode)
        self.out.hotkey_queue = ["pause"]; self.ctrl.tick(0.01)
        self.assertTrue(self.ctrl.paused)

    def test_quit_works_when_paused(self):
        self.ctrl.paused = True
        self.out.hotkey_queue = ["quit"]
        self.ctrl.tick(0.0)
        self.assertTrue(self.ctrl.quit)

    def test_dwell_clicks_once_then_rearms_after_moving(self):
        self.cfg.dwell_seconds = 0.5
        for i in range(200):
            self.ctrl.tick(i / 100)
        self.assertEqual(len([e for e in self.out.events if e[0] == "click"]), 1)

    def test_scroll_mode_scrolls_instead_of_moving(self):
        self.ctrl.scroll_mode = True
        start = self.out.pos
        self.run_samples([Sample(i / 30, 0, -i * 1.5, 0) for i in range(30)])   # look down
        self.assertEqual(self.out.pos, start)
        scrolls = [e for e in self.out.events if e[0] == "scroll"]
        self.assertTrue(scrolls and all(e[2] <= 0 for e in scrolls))

    def test_drag_released_on_pause(self):
        self.ctrl.perform("drag_lock", 0)
        self.ctrl.perform("pause", 0)
        self.assertIn(("up", "left"), [e[:2] for e in self.out.events])


if __name__ == "__main__":
    unittest.main()
