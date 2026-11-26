from __future__ import annotations

import queue
import threading
from dataclasses import dataclass


@dataclass
class Sample:
    """Absolute head orientation in degrees. yaw + = right, pitch + = up, roll + = tilt to right shoulder."""
    t: float
    yaw: float
    pitch: float
    roll: float


class Source:
    """Background thread that pushes Samples into a queue."""

    def __init__(self, cfg=None):
        self.cfg = cfg
        self.q: "queue.Queue[Sample]" = queue.Queue(maxsize=2000)
        self.stop_event = threading.Event()
        self.thread = None
        self.error = None

    def start(self):
        self.thread = threading.Thread(target=self._guard, daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=1.5)

    def push(self, sample: Sample):
        try:
            self.q.put_nowait(sample)
        except queue.Full:
            try:
                self.q.get_nowait()
                self.q.put_nowait(sample)
            except queue.Empty:
                pass

    def drain(self):
        out = []
        while True:
            try:
                out.append(self.q.get_nowait())
            except queue.Empty:
                return out

    def _guard(self):
        try:
            self._run()
        except Exception as exc:  # surfaced to the main loop
            self.error = f"{type(self).__name__} failed: {exc}"

    def _run(self):
        raise NotImplementedError
