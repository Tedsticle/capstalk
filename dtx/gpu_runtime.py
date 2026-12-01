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
import urllib.request
import zipfile

from .config import DATA_DIR
from .i18n import tr

GPU_DIR = os.path.join(DATA_DIR, "nvidia")
PACKAGES = {"nvidia-cublas-cu12": "12.9.2.10", "nvidia-cudnn-cu12": "9.28.1.4"}
_added = False


def _dll_dirs():
    dirs = []
    for root in getattr(site, "getsitepackages", lambda: [])():
        dirs += glob.glob(os.path.join(root, "nvidia", "*", "bin"))
    if os.path.isdir(GPU_DIR):
        dirs.append(GPU_DIR)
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
    """Download the libraries if needed. Returns True when GPU libraries are available."""
    if libs_present():
        add_dll_dirs()
        return True
    try:
        os.makedirs(GPU_DIR, exist_ok=True)
        for package, version in PACKAGES.items():
            meta = json.load(urllib.request.urlopen(
                f"https://pypi.org/pypi/{package}/{version}/json", timeout=60))
            wheel = next(f for f in meta["urls"] if f["filename"].endswith("win_amd64.whl"))
            total, done = wheel["size"], 0
            tmp = os.path.join(GPU_DIR, package + ".download")
            with urllib.request.urlopen(wheel["url"], timeout=120) as r, open(tmp, "wb") as out:
                while True:
                    block = r.read(1 << 20)
                    if not block:
                        break
                    out.write(block)
                    done += len(block)
                    if on_progress:
                        on_progress(tr("GPU libraries"), done, total)
            with zipfile.ZipFile(tmp) as z:
                for name in z.namelist():
                    if name.lower().endswith(".dll"):
                        with z.open(name) as src, open(os.path.join(GPU_DIR, os.path.basename(name)), "wb") as f:
                            shutil.copyfileobj(src, f)
            os.remove(tmp)
            if on_progress:
                on_progress("", 0, 0)
        add_dll_dirs()
        return libs_present()
    except Exception as e:  # noqa: BLE001
        if on_progress:
            on_progress("", 0, 0)
        on_status(tr("Could not download GPU libraries: {}").format(e), "error")
        return False
