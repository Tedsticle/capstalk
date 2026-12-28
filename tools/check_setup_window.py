"""The installer's question "install, and where?": does everything fit, in every language, and
do its buttons do what they say? Shows no window: like check_clipping.py it first moves to a
Windows desktop of its own that is never displayed.

  python tools/check_setup_window.py                 the check
  python tools/check_setup_window.py --pictures DIR  also saves a picture of the window per language
"""
import ctypes
import os
import sys
import tempfile
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "installer"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from check_clipping import leave_the_screen  # noqa: E402

leave_the_screen()   # before any window exists; raises when the move did not work

import tkinter as tk  # noqa: E402
from tkinter import ttk  # noqa: E402

import setup_main  # noqa: E402

NEED = 400 << 20
failures = []


def check(name, condition, detail=""):
    if not condition:
        failures.append(name)
        print("FAIL " + name + (f"  [{detail}]" if detail else ""))


def labels(widget):
    for child in widget.winfo_children():
        if isinstance(child, ttk.Label):
            yield child
        yield from labels(child)


def picture(root, path):
    """The window as Windows draws it for a copy (it is on a desktop nobody sees)."""
    user32, gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
    user32.GetParent.restype = wintypes.HWND
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetWindowDC.restype = wintypes.HDC
    user32.GetWindowDC.argtypes = [wintypes.HWND]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
    gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT, wintypes.LPVOID,
                                wintypes.LPVOID, wintypes.UINT]
    window = user32.GetParent(root.winfo_id())
    box = wintypes.RECT()
    user32.GetWindowRect(window, ctypes.byref(box))
    width, height = box.right - box.left, box.bottom - box.top
    screen = user32.GetWindowDC(window)
    memory = gdi32.CreateCompatibleDC(screen)
    bitmap = gdi32.CreateCompatibleBitmap(screen, width, height)
    gdi32.SelectObject(memory, bitmap)
    user32.PrintWindow(window, memory, 0)
    header = (ctypes.c_uint32 * 10)(40, width, (-height) & 0xFFFFFFFF, 1 | (32 << 16), 0, 0, 0, 0, 0, 0)
    bits = ctypes.create_string_buffer(width * height * 4)
    gdi32.GetDIBits(memory, bitmap, 0, height, bits, header, 0)
    from PySide6.QtGui import QImage
    QImage(bits.raw, width, height, width * 4, QImage.Format.Format_RGB32).save(path)


def main():
    pictures = sys.argv[sys.argv.index("--pictures") + 1] if "--pictures" in sys.argv else ""
    root = tk.Tk()
    root.withdraw()
    root.title(setup_main.APP)
    root.resizable(False, False)
    limit = setup_main.Ask.WIDTH
    with tempfile.TemporaryDirectory() as tmp:
        roomy = os.path.join(tmp, "D")
        long_one = os.path.join(tmp, "a folder with quite a long name", "AnotherFolderWithoutAnySpaceInItsName" * 3)
        taken = os.path.join(tmp, "F", setup_main.FOLDER)
        os.makedirs(os.path.join(taken, setup_main.PROGRAM))
        open(os.path.join(taken, setup_main.PROGRAM, "thesis.docx"), "wb").write(b"mine")
        states = (("the usual place", setup_main.default_target(), None),
                  ("a long path", setup_main.base_for(long_one), None),
                  ("a folder it cannot use", taken, None),
                  ("too little room", setup_main.base_for(roomy), 100 << 20))
        real_usage = setup_main.shutil.disk_usage
        for code in setup_main.TEXT:
            t = setup_main.texts(code)
            for state, base, free in states:
                if free is not None:   # a drive with that little room
                    setup_main.shutil.disk_usage = lambda _path, free=free: type("U", (), {"free": free})()
                try:
                    ask = setup_main.Ask(root, t, base, NEED, pick=lambda start: "")
                finally:
                    setup_main.shutil.disk_usage = real_usage
                root.update_idletasks()
                where = f"{code}, {state}"
                for label in labels(ask.frame):
                    # (a label is its text plus a pixel or two of its own edge)
                    check(f"{where}: a text is wider than the window", label.winfo_reqwidth() <= limit + 4,
                          f"{label.winfo_reqwidth()} px: {str(label.cget('text'))[:40]!r}")
                check(f"{where}: 'Install in' and its button do not fit on one line",
                      ask.change.winfo_reqwidth() + ask.change.master.winfo_children()[0].winfo_reqwidth() + 8 <= limit)
                check(f"{where}: the two buttons do not fit on one line",
                      ask.install.winfo_reqwidth() + ask.cancel.winfo_reqwidth() + 8 <= limit)
                check(f"{where}: the window is too big for a small screen",
                      ask.frame.winfo_reqwidth() <= 520 and ask.frame.winfo_reqheight() <= 420,
                      f"{ask.frame.winfo_reqwidth()} x {ask.frame.winfo_reqheight()}")
                stopped = state in ("a folder it cannot use", "too little room")
                check(f"{where}: the warning and the Install button do not match the folder",
                      bool(ask.warning.cget("text")) == stopped
                      and (str(ask.install.cget("state")) == "disabled") == stopped)
                check(f"{where}: a text still has a blank to fill in",
                      not any("{" in str(label.cget("text")) for label in labels(ask.frame)))
                if pictures and state in ("the usual place", "too little room"):
                    os.makedirs(pictures, exist_ok=True)
                    root.deiconify()
                    root.update()
                    picture(root, os.path.join(pictures, f"{code} - {state}.png"))
                    root.withdraw()
                ask.frame.destroy()

        # What the buttons do.
        t = setup_main.texts("en")
        asked = []
        answer = {"folder": ""}

        def pick(start):
            asked.append(start)
            return answer["folder"]

        ask = setup_main.Ask(root, t, setup_main.default_target(), NEED, pick=pick)
        ask.change.invoke()
        check("'Change…' does not ask for a folder, starting from one that exists",
              len(asked) == 1 and os.path.isdir(asked[0]), str(asked))
        check("closing the folder window without a choice changes something",
              ask.base == setup_main.default_target())
        answer["folder"] = roomy
        ask.change.invoke()
        check("a picked folder is not shown as the app's own folder in it",
              ask.base == os.path.join(roomy, setup_main.FOLDER) and ask.path.cget("text") == ask.base)
        check("picking a folder made something on the disk", not os.path.exists(roomy))
        ask.install.invoke()
        check("'Install' does not answer with the folder shown", ask.result == os.path.join(roomy, setup_main.FOLDER))
        ask.cancel.invoke()
        check("'Cancel' does not answer no", ask.result is None)
        answer["folder"] = os.path.dirname(taken)
        ask.change.invoke()
        ask.install.invoke()
        ask.yes()
        check("a folder that cannot be used can be agreed to",
              ask.base == taken and ask.result is None and bool(ask.warning.cget("text")))
        answer["folder"] = os.path.dirname(setup_main.default_target())
        ask.change.invoke()
        ask.yes()
        check("picking the usual place again is not the usual install", ask.result == setup_main.default_target())
        ask.frame.destroy()
    root.destroy()
    print(f"{len(setup_main.TEXT)} languages, {len(states)} states each: "
          + ("everything fits and the buttons do what they say" if not failures else f"{len(failures)} problems"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
