"""Is there a newer version on the project's GitHub releases page?

One small request to GitHub when the app starts (it can be turned off in Advanced
settings). Test versions are told about newer test versions and full releases;
full releases are only told about full releases.
"""
import json
import os
import sys
import urllib.request

from .appinfo import APP_ID, RELEASES_URL, REPO, VERSION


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
    with urllib.request.urlopen(request, timeout=15) as r:
        return json.load(r)


def newer_release(current=VERSION, fetch=_fetch):
    """(version, page address) of the newest release newer than this copy, or None.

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
                        page if page.startswith(f"https://github.com/{REPO}/") else RELEASES_URL)
        return best[1:] if best else None
    except Exception:  # noqa: BLE001
        return None
