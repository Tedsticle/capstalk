"""Model downloads with real progress reporting and resume.

Files come straight from Hugging Face over HTTPS into the app's own `models`
folder, so the UI can show "512 / 1547 MB" instead of a line that looks frozen.
Models already in the standard Hugging Face cache (older installs) are reused.
"""
import errno
import fnmatch
import hashlib
import http.client
import json
import os
import shutil
import socket
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from . import pins, storage
from .appinfo import APP_ID
from .i18n import tr

HEADERS = {"User-Agent": APP_ID}
SPACE_MARGIN = 300 << 20  # keep this much free beyond the download itself


class Cancelled(BaseException):
    """The download was told to stop: the app is closing, or a setting changed and the engine is
    starting over. What has arrived stays on disk and the next attempt carries on from there.

    Not an Exception on purpose (like KeyboardInterrupt): the code around a download catches
    Exception to report a failure or to fall back to the processor, and this is neither."""


_task = threading.local()


def stop_when(check):
    """Downloads made by the calling thread from now on end with Cancelled once check() is true."""
    _task.stop = check


def _check_stop():
    check = getattr(_task, "stop", None)
    if check and check():
        raise Cancelled()


class DownloadProblem(Exception):
    """A download cannot go ahead. The message is already written for the user."""

    def __init__(self, message, kind):
        super().__init__(message)
        self.kind = kind


def kind_of(error):
    """Why a download failed: 'space', 'offline', 'server', or '' when it was something else.

    The first three are worth retrying by themselves once the user has fixed the cause.
    """
    if error is None:
        return ""
    if isinstance(error, DownloadProblem):
        return error.kind
    cause = getattr(error, "reason", None)
    cause = cause if isinstance(cause, BaseException) else error
    if isinstance(cause, OSError) and (cause.errno == errno.ENOSPC or getattr(cause, "winerror", None) == 112):
        return "space"
    if isinstance(error, urllib.error.HTTPError):
        return "server"
    if isinstance(error, (urllib.error.URLError, TimeoutError, ConnectionError, socket.gaierror,
                          ssl.SSLError, http.client.HTTPException)):
        return "offline"
    return ""


def explain(error):
    """The failure as a sentence someone with no technical background can act on."""
    if isinstance(error, DownloadProblem):
        return str(error)
    kind = kind_of(error)
    if kind == "space":
        return tr("The disk is full. Free up some space; the app keeps trying by itself.")
    if kind == "offline":
        return tr("No internet connection, or the download site cannot be reached. The models are "
                  "downloaded once; the app keeps trying by itself.")
    if kind == "server":
        return tr("The download site answered with an error ({}). The app keeps trying by "
                  "itself.").format(error.code)
    if "out of memory" in str(error).lower():
        return tr("The graphics card ran out of memory. Close other programs or choose a lighter "
                  "performance mode.")
    return str(error)


def check_space(folder, needed):
    """Stop before a download that cannot fit, with a message that says how much is missing."""
    os.makedirs(folder, exist_ok=True)
    free = shutil.disk_usage(folder).free
    if free < needed + SPACE_MARGIN:
        drive = (os.path.splitdrive(os.path.abspath(folder))[0] or folder).rstrip(":")
        raise DownloadProblem(
            tr("Not enough free disk space on drive {}: {} GB needed, {} GB free. Free up some space; "
               "the app keeps trying by itself.").format(
                drive, f"{(needed + SPACE_MARGIN) / 2 ** 30:.1f}", f"{free / 2 ** 30:.1f}"), "space")


_contexts = {}


def https_context(system=True):
    """How the app checks that a site is the one it claims to be: against the list of certificate
    authorities it brings itself (certifi, the list Firefox uses) plus the one in Windows.

    Windows alone is not enough. It fetches an authority's certificate the first time one of its
    own programs needs it, and Python only reads what is already there: on a PC that had never
    needed the authority behind GitHub, the update check and "Report a glitch" failed while the
    internet was fine. Windows' list still counts, because an antivirus or a company network
    that inspects connections puts its own certificate there. system=False leaves it out (tests).
    """
    if system not in _contexts:
        context = ssl.create_default_context() if system else ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        try:
            import certifi
            context.load_verify_locations(certifi.where())
        except (ImportError, OSError, ssl.SSLError):
            if not system:
                raise
        _contexts[system] = context
    return _contexts[system]


def _open(url, extra=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers={**HEADERS, **(extra or {})}),
                                  timeout=60, context=https_context())


def _matches(path, patterns):
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def _inside(folder, relative):
    """Where a listed file goes. A name that would land outside the folder is refused."""
    parts = relative.split("/")
    root = os.path.abspath(folder)
    dest = os.path.abspath(os.path.join(root, *parts))
    if ("\\" in relative or ":" in relative or any(p in ("", ".", "..") for p in parts)
            or not dest.startswith(root + os.sep)):
        raise ValueError(f"unexpected file name in download list: {relative!r}")
    return dest


def fingerprint(path, kind="sha256"):
    """SHA-256 of a file, or (kind="git") the id git gives the same content."""
    if kind == "git":
        digest = hashlib.sha1(b"blob %d\0" % os.path.getsize(path))  # noqa: S324 - git's own id, not a secret
    else:
        digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify(path, expected):
    """Keep a downloaded file only if its fingerprint is the published one.

    `expected` is a SHA-256 (64 characters) or, for small text files, a git id (40 characters).
    """
    if fingerprint(path, "git" if len(expected) == 40 else "sha256") != expected.lower():
        try:
            os.remove(path)
        except OSError:
            pass
        raise DownloadProblem(tr("A downloaded file did not match the published one and was thrown "
                                 "away. The app keeps trying by itself."), "server")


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
        _check_stop()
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
                        _check_stop()
            if not size or have >= size:
                break
        except OSError as e:
            if attempt == 4 or kind_of(e) == "space":  # a full disk will not fix itself in 2 s
                raise
            time.sleep(2)
    os.replace(part, dest)


def model_dir(repo, patterns, required, label="", on_progress=None):
    """Local folder holding the repo's files matching `patterns`; downloads them if needed.

    on_progress(label, done_bytes, total_bytes) is called while downloading and
    once with total_bytes=0 when finished.
    """
    name = repo.replace("/", "__")
    # A complete copy is used wherever it is: in the folder for the downloads, or where they
    # were kept before that folder was changed (storage.gather moves those over in time).
    for place in storage.places():
        if os.path.exists(os.path.join(place, "models", name, ".complete")):
            return os.path.join(place, "models", name)
    target = os.path.join(storage.models_dir(), name)
    done_marker = os.path.join(target, ".complete")
    cached = _cached_elsewhere(repo, patterns, required)
    if cached:
        return cached

    os.makedirs(target, exist_ok=True)
    # The models the app offers are fetched at one exact published version and checked against
    # fingerprints kept in pins.py. A model name typed in by hand has no pin: it is taken as
    # published today and checked against the fingerprints the site itself lists.
    revision, pinned = pins.MODELS.get(repo, ("main", None))
    quoted = urllib.parse.quote(repo)
    tree = json.load(_open(f"https://huggingface.co/api/models/{quoted}/tree/{revision}?recursive=true"))
    files = [f for f in tree if f.get("type") == "file" and _matches(f["path"], patterns)]
    total = sum(f.get("size", 0) for f in files)
    missing = 0
    for f in files:
        dest = _inside(target, f["path"])
        if not (os.path.exists(dest) and os.path.getsize(dest) == f.get("size", 0)):
            part = dest + ".part"
            missing += max(0, f.get("size", 0) - (os.path.getsize(part) if os.path.exists(part) else 0))
    check_space(target, missing)
    finished = 0
    last_report = [0.0]

    def report(done, force=False):
        now = time.monotonic()
        if on_progress and (force or now - last_report[0] > 0.25):
            last_report[0] = now
            on_progress(label, done, total)

    try:
        for f in files:
            dest = _inside(target, f["path"])
            size = f.get("size", 0)
            if not (os.path.exists(dest) and os.path.getsize(dest) == size):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                url = f"https://huggingface.co/{quoted}/resolve/{revision}/{urllib.parse.quote(f['path'])}"
                _download(url, dest, size, lambda have, base=finished: report(base + have))
            finished += size
            report(finished, force=True)
        for f in files:
            listed = (f.get("lfs") or {}).get("oid") or f.get("oid")
            if pinned is not None and f["path"] not in pinned:
                raise ValueError(f"file not in the pinned list: {f['path']!r}")
            expected = pinned[f["path"]] if pinned is not None else listed
            if expected:
                verify(_inside(target, f["path"]), expected)
        with open(done_marker, "w") as marker:
            marker.write("ok")
    finally:
        if on_progress:
            on_progress(label, 0, 0)
    return target