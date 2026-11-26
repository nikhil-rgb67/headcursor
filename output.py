"""Output backends. `make_output` picks the real Windows one or a dry-run printer."""
from __future__ import annotations

import sys


class FakeOutput:
    """Records events instead of touching the OS. Used by tests and `--dry-run`."""

    def __init__(self, verbose=False, size=(1920, 1080)):
        self.verbose = verbose
        self.size = size
        self.pos = (size[0] // 2, size[1] // 2)
        self.events = []
        self.hotkey_queue = []

    def _log(self, *ev):
        self.events.append(ev)
        if self.verbose:
            print("[dry-run]", *ev)

    def cursor_pos(self):
        return self.pos

    def set_cursor(self, x, y):
        self.pos = (int(x), int(y))

    def bounds(self):
        return (0, 0, self.size[0], self.size[1])

    def click(self, button="left", count=1):
        self._log("click", button, count, self.pos)

    def button(self, button, down):
        self._log("down" if down else "up", button)

    def scroll(self, dx, dy):
        self._log("scroll", dx, dy)

    def key(self, vk):
        self._log("key", vk)

    def beep(self):
        pass

    def poll_hotkeys(self):
        q, self.hotkey_queue = self.hotkey_queue, []
        return q

    def close(self):
        pass


def make_output(dry_run: bool = False):
    if dry_run:
        return FakeOutput(verbose=True)
    if sys.platform != "win32":
        raise SystemExit("HeadCursor controls the Windows pointer. On other systems use --dry-run.")
    from .winout import WinOutput
    return WinOutput()
