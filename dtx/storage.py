"""Where the big downloads are kept: the speech and translation models and the NVIDIA libraries.

By default they sit with the settings (config.DATA_DIR, on the Windows drive in an installed
copy). That drive can be nearly full while another has room, so the person can point the app
at a folder of their choice (setting `storage_dir`); the app then uses a folder of its own
inside it, named after the app, and never touches anything else there.

What was downloaded before the change goes on working from where it is, and gather() moves it
over: at once when nothing holds the files, otherwise piece by piece at the following starts.
The settings, the log and a downloaded update always stay in config.DATA_DIR.
"""
import os
import shutil
import sys

from .appinfo import APP_ID
from .config import DATA_DIR

HOME = DATA_DIR                # where the downloads are without a choice
PARTS = ("models", "nvidia")   # the folders that are downloads; nothing else is ever moved or removed
MARGIN = 300 << 20             # room left free on a drive after a move
_state = {"folder": "", "also": []}


def _norm(path):
    return os.path.abspath(os.path.normpath(path))


def _same(a, b):
    return os.path.normcase(_norm(a)) == os.path.normcase(_norm(b))


def same_drive(a, b):
    return os.path.splitdrive(_norm(a))[0].lower() == os.path.splitdrive(_norm(b))[0].lower()


def use(path="", also=()):
    """Set the folder for the downloads ("" = with the settings) and the earlier folders that may
    still hold some (setting `storage_left`)."""
    _state["folder"] = "" if not path or _same(path, HOME) else _norm(path)
    _state["also"] = [_norm(p) for p in also if p]


def folder():
    return _state["folder"] or HOME


def models_dir():
    return os.path.join(folder(), "models")


def gpu_dir():
    return os.path.join(folder(), "nvidia")


def others():
    """Every other place downloads may still be in: the default one and the earlier choices."""
    found = []
    for place in [HOME] + _state["also"]:
        if not _same(place, folder()) and not any(_same(place, f) for f in found):
            found.append(place)
    return found


def places():
    """Where to look for something already downloaded: the chosen folder first."""
    return [folder()] + others()


def chosen(picked):
    """The folder the app uses when the person points at `picked`: one of its own inside it, so
    that a drive or a folder full of other things can be picked without anything being mixed up
    (or, at uninstalling, removed)."""
    picked = _norm(picked)
    return picked if os.path.basename(picked).lower() == APP_ID.lower() else os.path.join(picked, APP_ID)


def refusal(path, program=None):
    """'' when the downloads can be kept in `path` (the folder is made), else why not:
    'program' = inside the installed program, which every update empties; 'unwritable'."""
    if program is None:
        program = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else ""
    if program and os.path.normcase(_norm(path) + os.sep).startswith(os.path.normcase(_norm(program) + os.sep)):
        return "program"
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write-test")
        with open(probe, "w"):
            pass
        os.remove(probe)
    except (OSError, ValueError):
        return "unwritable"
    return ""


def _files(place):
    """(file, its path below the place) of every download in a place; the markers that say
    "this model is complete" come last, so a model is never called complete before it is."""
    found = []
    for part in PARTS:
        for root, _dirs, names in os.walk(os.path.join(place, part)):
            for name in names:
                path = os.path.join(root, name)
                found.append((path, os.path.relpath(path, place)))
    return sorted(found, key=lambda item: os.path.basename(item[0]) == ".complete")


def waiting():
    """The other places that still hold downloads."""
    return [place for place in others() if _files(place)]


def _there(src, dest):
    return os.path.exists(dest) and os.path.getsize(dest) == os.path.getsize(src)


def _move(src, dest, check):
    """Bring one file over. False when its old copy could not be taken away (a library the
    running app has loaded): it is tried again at the next start."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if not _there(src, dest):
        if same_drive(src, dest):
            try:
                os.replace(src, dest)  # on one drive a move is a new name: instant
                return True
            except OSError:
                pass
        tmp = dest + ".moving"
        try:
            with open(src, "rb") as old, open(tmp, "wb") as new:
                while True:
                    check()
                    block = old.read(1 << 22)
                    if not block:
                        break
                    new.write(block)
            os.replace(tmp, dest)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
    try:
        os.remove(src)
        return True
    except OSError:
        return False


def _tidy(place):
    """Remove the folders a move has emptied (never one that still holds anything)."""
    for part in PARTS:
        for root, _dirs, _names in os.walk(os.path.join(place, part), topdown=False):
            try:
                os.rmdir(root)
            except OSError:
                pass
    if not _same(place, HOME):
        try:
            os.rmdir(place)
        except OSError:
            pass


def gather(check=lambda: None):
    """Move the downloads still in other places to the current folder. Returns the places that
    still hold some afterwards (too little room over here, or a file in use).

    check() is called between the pieces and may raise to stop the move (downloads.Cancelled
    when the app is closing); what has been moved stays moved, the rest follows next time."""
    here = folder()
    for place in waiting():
        files = _files(place)
        if not same_drive(place, here):
            need = sum(os.path.getsize(src) for src, rel in files if not _there(src, os.path.join(here, rel)))
            try:
                os.makedirs(here, exist_ok=True)
                if need and shutil.disk_usage(here).free < need + MARGIN:
                    continue  # it does not fit: what is there goes on working from there
            except OSError:
                continue
        try:
            for src, rel in files:
                check()
                try:
                    _move(src, os.path.join(here, rel), check)
                except OSError:
                    break  # the drive filled up or went away: keep what is where it is
        finally:
            _tidy(place)
    return waiting()
