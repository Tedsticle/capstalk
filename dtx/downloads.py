"""Model downloads with real progress reporting and resume.

Files come straight from Hugging Face over HTTPS into the app's own `models`
folder, so the UI can show "512 / 1547 MB" instead of a line that looks frozen.
Models already in the standard Hugging Face cache (older installs) are reused.
"""
import fnmatch
import json
import os
import time
import urllib.parse
import urllib.request

from .config import DATA_DIR

MODELS_DIR = os.path.join(DATA_DIR, "models")
HEADERS = {"User-Agent": "discord-translator"}


def _open(url, extra=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers={**HEADERS, **(extra or {})}),
                                  timeout=60)


def _matches(path, patterns):
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def _cached_elsewhere(repo, patterns, required):
    """A complete copy in the Hugging Face cache, if the user already has one."""
    try:
        from huggingface_hub import snapshot_download
        path = snapshot_download(repo, allow_patterns=patterns, local_files_only=True)
        if all(os.path.exists(os.path.join(path, name)) for name in required):
            return path
    except Exception:  # noqa: BLE001
        pass
    return None


def _download(url, dest, size, on_bytes):
    """Fetch one file to `dest`, resuming a partial download if there is one."""
    part = dest + ".part"
    for attempt in range(5):
        have = os.path.getsize(part) if os.path.exists(part) else 0
        if size and have > size:
            os.remove(part)
            have = 0
        if size and have == size:
            break
        try:
            with _open(url, {"Range": f"bytes={have}-"} if have else None) as r:
                resumed = bool(have) and r.status == 206
                if not resumed:
                    have = 0
                with open(part, "ab" if resumed else "wb") as out:
                    while True:
                        block = r.read(1 << 18)
                        if not block:
                            break
                        out.write(block)
                        have += len(block)
                        on_bytes(have)
            if not size or have >= size:
                break
        except OSError:
            if attempt == 4:
                raise
            time.sleep(2)
    os.replace(part, dest)


def model_dir(repo, patterns, required, label="", on_progress=None):
    """Local folder holding the repo's files matching `patterns`; downloads them if needed.

    on_progress(label, done_bytes, total_bytes) is called while downloading and
    once with total_bytes=0 when finished.
    """
    target = os.path.join(MODELS_DIR, repo.replace("/", "__"))
    done_marker = os.path.join(target, ".complete")
    if os.path.exists(done_marker):
        return target
    cached = _cached_elsewhere(repo, patterns, required)
    if cached:
        return cached

    os.makedirs(target, exist_ok=True)
    tree = json.load(_open(f"https://huggingface.co/api/models/{repo}/tree/main?recursive=true"))
    files = [f for f in tree if f.get("type") == "file" and _matches(f["path"], patterns)]
    total = sum(f.get("size", 0) for f in files)
    finished = 0
    last_report = [0.0]

    def report(done, force=False):
        now = time.monotonic()
        if on_progress and (force or now - last_report[0] > 0.25):
            last_report[0] = now
            on_progress(label, done, total)

    try:
        for f in files:
            dest = os.path.join(target, *f["path"].split("/"))
            size = f.get("size", 0)
            if not (os.path.exists(dest) and os.path.getsize(dest) == size):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                url = f"https://huggingface.co/{repo}/resolve/main/{urllib.parse.quote(f['path'])}"
                _download(url, dest, size, lambda have, base=finished: report(base + have))
            finished += size
            report(finished, force=True)
        with open(done_marker, "w") as marker:
            marker.write("ok")
    finally:
        if on_progress:
            on_progress(label, 0, 0)
    return target