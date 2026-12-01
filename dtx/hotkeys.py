"""Global hotkeys via RegisterHotKey (the standard OS API; no keyboard hooks)."""
import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

WM_HOTKEY = 0x0312
MODS = {"ctrl": 0x2, "alt": 0x1, "shift": 0x4, "meta": 0x8, "win": 0x8}
MOD_NOREPEAT = 0x4000
NAMED = {"space": 0x20, "tab": 0x09, "home": 0x24, "end": 0x23, "ins": 0x2D, "del": 0x2E,
         "pgup": 0x21, "pgdown": 0x22, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27}

_user32 = ctypes.WinDLL("user32", use_last_error=True)


def parse(sequence):
    """'Ctrl+Alt+T' -> (modifiers, virtual key) or None."""
    parts = [p.strip().lower() for p in sequence.split(",")[0].split("+") if p.strip()]
    if not parts:
        return None
    mods = 0
    for p in parts[:-1]:
        if p not in MODS:
            return None
        mods |= MODS[p]
    key = parts[-1]
    if len(key) == 1 and key.isalnum():
        return mods, ord(key.upper())
    if key[0] == "f" and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        return mods, 0x6F + int(key[1:])
    if key in NAMED:
        return mods, NAMED[key]
    return None


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self):
        super().__init__()
        self._callbacks = {}

    def register(self, bindings):
        """bindings: list of (sequence, callback). Returns sequences that failed."""
        for id_ in self._callbacks:
            _user32.UnregisterHotKey(None, id_)
        self._callbacks = {}
        failed = []
        for id_, (sequence, callback) in enumerate(bindings, start=1):
            if not sequence:
                continue
            parsed = parse(sequence)
            if parsed and _user32.RegisterHotKey(None, id_, parsed[0] | MOD_NOREPEAT, parsed[1]):
                self._callbacks[id_] = callback
            else:
                failed.append(sequence)
        return failed

    def unregister_all(self):
        self.register([])

    def nativeEventFilter(self, event_type, message):
        if event_type in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                callback = self._callbacks.get(msg.wParam)
                if callback:
                    callback()
                    return True, 0
        return False, 0
