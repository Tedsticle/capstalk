"""NVIDIA runtime libraries for GPU mode.

The downloadable app does not bundle them (they are over 1 GB). When GPU mode is
used and they are missing, they are fetched once from PyPI — the official
`nvidia-cublas-cu12` and `nvidia-cudnn-cu12` wheels — and only the DLLs are kept.
"""
import glob
import json
import os
import shutil
import site
import time
import zipfile

from . import downloads, pins, storage
from .i18n import tr

PACKAGES = {"nvidia-cublas-cu12": "12.9.2.10", "nvidia-cudnn-cu12": "9.28.1.4"}
_added = False


def _dll_dirs():
    dirs = []
    for root in getattr(site, "getsitepackages", lambda: [])():
        dirs += glob.glob(os.path.join(root, "nvidia", "*", "bin"))
    # the folder for the downloads, and where they were before it was changed (see storage.py)
    for place in storage.places():
        if os.path.isdir(os.path.join(place, "nvidia")):
            dirs.append(os.path.join(place, "nvidia"))
    return dirs


def libs_present():
    names = set()
    for d in _dll_dirs():
        names.update(n.lower() for n in os.listdir(d))
    return any(n.startswith("cublas64") for n in names) and any(n.startswith("cudnn") for n in names)


def add_dll_dirs():
    """Make the NVIDIA DLLs findable by CTranslate2."""
    global _added
    for d in _dll_dirs():
        try:
            os.add_dll_directory(d)
        except OSError:
            pass
        if d not in os.environ["PATH"]:
            os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]
    _added = True


def ensure(on_status=lambda text, kind=None: None, on_progress=None):
    """Download the libraries if needed. Raises when they cannot be made available
    (downloads.explain turns the error into a message for the user)."""
    if libs_present():
        add_dll_dirs()
        return True
    label = tr("GPU libraries")
    GPU_DIR = storage.gpu_dir()
    try:
        os.makedirs(GPU_DIR, exist_ok=True)
        for package, version in PACKAGES.items():
            pinned_version, filename, fingerprint = pins.WHEELS[package]
            if pinned_version != version:
                raise RuntimeError(f"pins.py is out of date for {package}: run tools/update_pins.py")
            meta = json.load(downloads._open(f"https://pypi.org/pypi/{package}/{version}/json"))
            wheel = next(f for f in meta["urls"] if f["filename"] == filename)
            total = wheel["size"]
            tmp = os.path.join(GPU_DIR, package + ".download")
            # The wheel and the DLLs unpacked from it are on disk together for a moment.
            have = os.path.getsize(tmp + ".part") if os.path.exists(tmp + ".part") else 0
            downloads.check_space(GPU_DIR, 2 * total - have)
            last = [0.0]

            def report(done, total=total):
                now = time.monotonic()
                if on_progress and now - last[0] > 0.25:
                    last[0] = now
                    on_progress(label, done, total)

            downloads._download(wheel["url"], tmp, total, report)  # resumes a partial download
            # These files are loaded as code, so only the exact published wheel is accepted.
            downloads.verify(tmp, fingerprint)
            with zipfile.ZipFile(tmp) as z:
                for name in z.namelist():
                    if name.lower().endswith(".dll"):
                        with z.open(name) as src, open(os.path.join(GPU_DIR, os.path.basename(name)), "wb") as f:
                            shutil.copyfileobj(src, f)
            os.remove(tmp)
    finally:
        if on_progress:
            on_progress("", 0, 0)
    add_dll_dirs()
    if not libs_present():
        raise RuntimeError("GPU libraries are not available")
    return True
