"""Windows mouse/keyboard output via the Win32 API (ctypes only, no extra dependencies)."""
from __future__ import annotations

import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
ULONG_PTR = wintypes.WPARAM

MOUSEEVENTF = {
    "left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040),
}
WHEEL, HWHEEL, KEYUP = 0x0800, 0x1000, 0x0002
INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
# Ctrl+Alt+<key>
HOTKEYS = {0x54: "pause", 0x53: "scroll_mode", 0x43: "recenter", 0x44: "drag_lock", 0x51: "quit"}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class _U(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _U)]


class WinOutput:
    def __init__(self):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)   # real pixels on scaled displays
        except Exception:
            user32.SetProcessDPIAware()
        try:
            ctypes.windll.winmm.timeBeginPeriod(1)           # ~1 ms sleep resolution
        except Exception:
            pass
        self._prev_hotkeys = {}
        self.beep_enabled = True

    # --- pointer -------------------------------------------------------------------------
    def cursor_pos(self):
        p = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(p))
        return p.x, p.y

    def set_cursor(self, x, y):
        user32.SetCursorPos(int(x), int(y))

    def bounds(self):
        l, t = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
        return l, t, l + user32.GetSystemMetrics(78), t + user32.GetSystemMetrics(79)

    # --- input synthesis -----------------------------------------------------------------
    def _send_mouse(self, flags, data=0):
        inp = INPUT(type=INPUT_MOUSE)
        inp.mi = MOUSEINPUT(0, 0, data & 0xFFFFFFFF, flags, 0, 0)
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    def button(self, button, down):
        down_f, up_f = MOUSEEVENTF[button]
        self._send_mouse(down_f if down else up_f)

    def click(self, button="left", count=1):
        for _ in range(count):
            self.button(button, True)
            self.button(button, False)

    def scroll(self, dx, dy):
        """dx, dy in wheel units (120 = one notch). dy > 0 scrolls up, dx > 0 scrolls right."""
        if dy:
            self._send_mouse(WHEEL, int(dy))
        if dx:
            self._send_mouse(HWHEEL, int(dx))

    def key(self, vk):
        for flags in (0, KEYUP):
            inp = INPUT(type=INPUT_KEYBOARD)
            inp.ki = KEYBDINPUT(vk, 0, flags, 0, 0)
            user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))

    # --- misc ----------------------------------------------------------------------------
    def beep(self):
        if not self.beep_enabled:
            return
        try:
            import winsound
            winsound.PlaySound("SystemAsterisk", winsound.SND_ALIAS | winsound.SND_ASYNC)
        except Exception:
            pass

    def poll_hotkeys(self):
        down = lambda vk: bool(user32.GetAsyncKeyState(vk) & 0x8000)
        mods = down(0x11) and down(0x12)  # Ctrl + Alt
        fired = []
        for vk, name in HOTKEYS.items():
            pressed = mods and down(vk)
            if pressed and not self._prev_hotkeys.get(vk):
                fired.append(name)
            self._prev_hotkeys[vk] = pressed
        return fired

    def close(self):
        try:
            ctypes.windll.winmm.timeEndPeriod(1)
        except Exception:
            pass
