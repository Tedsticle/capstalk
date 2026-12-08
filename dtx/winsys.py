"""Small questions put to Windows: which programs are running, which have a window,
is a game in exclusive fullscreen, which graphics cards are fitted.

None of this opens, reads or touches another process. It only reads lists that
Windows itself publishes (the process snapshot, the window manager, the shell).
"""
import ctypes
import os
from ctypes import wintypes

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_user32 = ctypes.WinDLL("user32", use_last_error=True)

TH32CS_SNAPPROCESS = 0x2
INVALID_HANDLE = wintypes.HANDLE(-1).value


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


_k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
_k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
_k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


def processes():
    """{pid: (exe name, parent pid)} from a system snapshot (no process is opened)."""
    table = {}
    snap = _k32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if not snap or snap == INVALID_HANDLE:
        return table
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        ok = _k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            table[entry.th32ProcessID] = (entry.szExeFile, entry.th32ParentProcessID)
            ok = _k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        _k32.CloseHandle(snap)
    return table


def is_running(pid):
    return pid in processes()


_k32.GetCurrentProcess.restype = wintypes.HANDLE
_k32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_k32.GetPriorityClass.argtypes = [wintypes.HANDLE]
BELOW_NORMAL, NORMAL = 0x4000, 0x20


def set_own_priority(below_normal):
    """Run this app (and only this app) below normal priority, so a game gets the processor first."""
    _k32.SetPriorityClass(_k32.GetCurrentProcess(), BELOW_NORMAL if below_normal else NORMAL)


def own_priority_is_below_normal():
    return _k32.GetPriorityClass(_k32.GetCurrentProcess()) == BELOW_NORMAL


def app_label(exe_name):
    """'Discord.exe' -> 'Discord': the name as people know it."""
    name = os.path.basename(str(exe_name or "").strip())
    return name[:-4] if name.lower().endswith(".exe") else name


def root_pid(exe_name, table=None):
    """PID of the top-most process with this exe name (its children are captured too)."""
    wanted = app_label(exe_name).lower() + ".exe"
    table = processes() if table is None else table
    pids = {pid for pid, (name, _parent) in table.items() if name.lower() == wanted}
    for pid in sorted(pids):
        if table[pid][1] not in pids:
            return pid
    return None


# Windows' own shells and hosts: they have windows but are not something to listen to.
_NOT_APPS = {"explorer.exe", "applicationframehost.exe", "textinputhost.exe", "systemsettings.exe",
             "shellexperiencehost.exe", "searchhost.exe", "startmenuexperiencehost.exe", "lockapp.exe",
             "dwm.exe", "taskmgr.exe", "widgets.exe", "nvidia overlay.exe", "nvcontainer.exe"}

_EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
_user32.EnumWindows.argtypes = [_EnumProc, wintypes.LPARAM]
_user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
_user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
_user32.IsWindowVisible.argtypes = [wintypes.HWND]
_user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetWindow.restype = wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]


def _cloaked(hwnd):
    """True for the invisible placeholder windows Windows keeps for store apps."""
    try:
        value = ctypes.c_int(0)
        ctypes.windll.dwmapi.DwmGetWindowAttribute(wintypes.HWND(hwnd), 14, ctypes.byref(value), 4)
        return bool(value.value)
    except Exception:  # noqa: BLE001
        return False


def apps_with_windows():
    """[(exe name, window title)] for programs showing a normal window, front-most first.

    One entry per program. This is what the "Listen to" list offers.
    """
    table = processes()
    me = os.getpid()
    found, seen = [], set()

    def visit(hwnd, _lparam):
        if not _user32.IsWindowVisible(hwnd) or _user32.GetWindow(hwnd, 4):  # 4 = owned window
            return True
        if _user32.GetWindowLongW(hwnd, -20) & 0x80:  # tool window
            return True
        length = _user32.GetWindowTextLengthW(hwnd)
        if not length or _cloaked(hwnd):
            return True
        pid = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        name = table.get(pid.value, ("", 0))[0]
        key = name.lower()
        if not name or pid.value == me or key in _NOT_APPS or key in seen:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        _user32.GetWindowTextW(hwnd, buf, length + 1)
        seen.add(key)
        found.append((name, buf.value))
        return True

    _user32.EnumWindows(_EnumProc(visit), 0)
    return found


def foreground_window():
    """The handle of the window the user is working in right now, as a number (0 if none).

    Qt's "active window" is not this: a window can be the active one of its own program while
    another program, a game say, has the screen."""
    try:
        _user32.GetForegroundWindow.restype = wintypes.HWND
        return int(_user32.GetForegroundWindow() or 0)
    except Exception:  # noqa: BLE001
        return 0


def exclusive_fullscreen_running():
    """True while a program holds the screen in exclusive fullscreen (Windows' own answer).

    In that mode no desktop window can be drawn over the game, subtitles included.
    """
    try:
        state = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return False
        return state.value == 3  # QUNS_RUNNING_D3D_FULL_SCREEN
    except Exception:  # noqa: BLE001
        return False


class _DISPLAY_DEVICEW(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("DeviceName", wintypes.WCHAR * 32),
                ("DeviceString", wintypes.WCHAR * 128), ("StateFlags", wintypes.DWORD),
                ("DeviceID", wintypes.WCHAR * 128), ("DeviceKey", wintypes.WCHAR * 128)]


def graphics_cards():
    """Names of the graphics cards Windows lists, e.g. ['NVIDIA GeForce RTX 4080']."""
    names = []
    try:
        index = 0
        while True:
            device = _DISPLAY_DEVICEW()
            device.cb = ctypes.sizeof(device)
            if not _user32.EnumDisplayDevicesW(None, index, ctypes.byref(device), 0):
                break
            if device.DeviceString and device.DeviceString not in names:
                names.append(device.DeviceString)
            index += 1
    except Exception:  # noqa: BLE001
        pass
    return names
