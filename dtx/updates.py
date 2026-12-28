"""Is there a newer version on the project's GitHub releases page? And fetching it.

One small request to GitHub when the app starts (it can be turned off in Advanced
settings). Test versions are told about newer test versions and full releases;
full releases are only told about full releases.

An installed copy can fetch the new version's installer itself, when the user asks for it:
only from this project's own releases, and it is run only if it is, byte for byte, the file
GitHub lists (size and SHA-256). That catches a broken or swapped download; it cannot catch
a release that was published by someone who took over the project's GitHub account.
"""
import json
import os
import re
import sys
import time
import urllib.request

from . import downloads
from .appinfo import APP_ID, RELEASES_URL, REPO, VERSION
from .config import DATA_DIR

SETUP_NAME = APP_ID + "Setup.exe"
FILES_URL = f"https://github.com/{REPO}/releases/download/"
UPDATE_DIR = os.path.join(DATA_DIR, "update")
MAX_SIZE = 1 << 30  # the installer is about 150 MB: a file many times that is not it


class UpdateProblem(Exception):
    """The new version could not be fetched, or what arrived is not the published file."""


def parse(version):
    """'v1.2.3-beta.4' -> a value that sorts in release order. Raises ValueError if it is not a version."""
    core, _, pre = version.strip().lstrip("vV").partition("-")
    numbers = tuple(int(n) for n in core.split("."))
    if not numbers:
        raise ValueError(version)
    # A full release sorts after its own test versions; "beta.10" sorts after "beta.9".
    parts = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in pre.split(".")) if pre else ()
    return numbers, 0 if pre else 1, parts


def _fetch():
    # The override exists for tests; an installed copy never honours it.
    override = "" if getattr(sys, "frozen", False) else os.environ.get("DTX_UPDATES_URL")
    url = override or f"https://api.github.com/repos/{REPO}/releases?per_page=30"
    request = urllib.request.Request(url, headers={"User-Agent": APP_ID,
                                                   "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=15, context=downloads.https_context()) as r:
        return json.load(r)


def _sound(found):
    """True for an installer this app may fetch and run: one of this project's own release
    files, with a size and a SHA-256 to hold it against."""
    try:
        url, size, sha = found["url"], found["size"], found["sha256"]
    except (KeyError, TypeError):
        return False
    return (isinstance(url, str) and ".." not in url
            and re.fullmatch(re.escape(FILES_URL) + r"[A-Za-z0-9._+-]+/" + re.escape(SETUP_NAME), url) is not None
            and isinstance(size, int) and not isinstance(size, bool) and 0 < size <= MAX_SIZE
            and isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha) is not None)


def installer_of(release):
    """{"url", "size", "sha256"} of a release's installer as GitHub lists it, or None.

    None also when anything about it is missing or odd: the window then opens the release's
    page, as it did before the app could update itself."""
    tag = str(release.get("tag_name", ""))
    for asset in release.get("assets") or ():
        if asset.get("name") != SETUP_NAME or asset.get("state") != "uploaded":
            continue
        digest = str(asset.get("digest") or "").lower()
        found = {"url": asset.get("browser_download_url"), "size": asset.get("size"),
                 "sha256": digest[len("sha256:"):] if digest.startswith("sha256:") else ""}
        if _sound(found) and found["url"] == FILES_URL + tag + "/" + SETUP_NAME:
            return found
    return None


def can_install():
    """Only an installed copy replaces itself; one run from the source is updated with git."""
    return bool(getattr(sys, "frozen", False))


def intact(path, found):
    try:
        return (os.path.getsize(path) == found["size"]
                and downloads.fingerprint(path) == found["sha256"])
    except OSError:
        return False


def tidy(folder=UPDATE_DIR, keep=""):
    """Clear the update folder of everything but `keep` (and what is downloaded of it so far)."""
    wanted = {os.path.basename(keep), os.path.basename(keep) + ".part"} if keep else set()
    try:
        names = os.listdir(folder)
    except OSError:
        return
    for name in names:
        if name not in wanted:
            try:
                os.remove(os.path.join(folder, name))
            except OSError:
                pass  # still in use (the installer that has just run): the next start takes it


def fetch_installer(found, on_progress=None, folder=UPDATE_DIR, download=None):
    """Download a release's installer and return its path, once it is the published file.

    `found` is what installer_of gave. on_progress(done_bytes, total_bytes) is called while
    it downloads. A download that was interrupted carries on where it stopped. Raises
    UpdateProblem when it cannot be fetched or is not the file GitHub lists (then nothing is
    kept), and lets downloads.Cancelled through.
    """
    if not _sound(found):
        raise UpdateProblem("not an installer from this project's releases")
    # Named after its fingerprint: a half-downloaded older version is never continued as this one.
    dest = os.path.join(folder, f"{APP_ID}Setup-{found['sha256'][:16]}.exe")
    last = [0.0]

    def report(done):
        now = time.monotonic()
        if on_progress and (done >= found["size"] or now - last[0] > 0.2):
            last[0] = now
            on_progress(done, found["size"])

    try:
        os.makedirs(folder, exist_ok=True)
        tidy(folder, keep=dest)
        if not intact(dest, found):
            downloads.check_space(folder, found["size"])
            (download or downloads._download)(found["url"], dest, found["size"], report)
    except Exception as e:  # noqa: BLE001 - whatever stopped it, the window says "could not be downloaded"
        raise UpdateProblem(f"download failed: {type(e).__name__}") from e
    if not intact(dest, found):
        tidy(folder)
        raise UpdateProblem("the downloaded installer is not the published file")
    return dest


def newer_release(current=VERSION, fetch=_fetch):
    """(version, page address, installer) of the newest release newer than this copy, or None.
    The installer is what installer_of gives: None when the release has none to fetch.

    Never raises: no internet, or no public releases yet, simply means "nothing to report".
    """
    try:
        mine = parse(current)
        testing = "-" in current
        best = None
        for release in fetch():
            tag = str(release.get("tag_name", ""))
            if release.get("draft") or ((release.get("prerelease") or "-" in tag) and not testing):
                continue
            try:
                version = parse(tag)
            except ValueError:
                continue
            if version > mine and (best is None or version > best[0]):
                # The "Download" button only ever opens this project's own pages.
                page = str(release.get("html_url") or "")
                best = (version, tag.lstrip("vV"),
                        page if page.startswith(f"https://github.com/{REPO}/") else RELEASES_URL,
                        installer_of(release))
        return best[1:] if best else None
    except Exception:  # noqa: BLE001
        return None
