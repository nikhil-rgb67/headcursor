"""Fake head: slow circle plus a nod every 6 s. For testing the pipeline without any hardware."""
from __future__ import annotations

import math
import time

from .base import Sample, Source


class SimSource(Source):
    def _run(self):
        t0 = time.monotonic()
        while not self.stop_event.is_set():
            t = time.monotonic()
            e = t - t0
            yaw = 20 * math.sin(e * 0.6)
            pitch = 12 * math.cos(e * 0.6)
            ph = e % 6.0
            if 4.0 <= ph < 4.6:
                pitch -= 16 * math.sin(math.pi * (ph - 4.0) / 0.6)
            self.push(Sample(t, yaw, pitch, 0.0))
            time.sleep(1 / 60)
