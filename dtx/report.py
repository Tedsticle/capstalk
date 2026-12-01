"""'Report a glitch': what is sent, and sending it.

A report becomes an issue on the project's GitHub page. It holds the app version,
the Windows version and graphics card, the settings that change how the app
behaves, and the last lines of app.log (status and errors only). It never holds
subtitles, transcripts or anything anyone said, and the person sees the exact
text before it goes anywhere (report_dialog.py).
"""
import base64
import json
import os
import platform
import re
import sys
import urllib.error
import urllib.request

from .appinfo import APP_ID, APP_NAME, REPO, VERSION
from .config import DATA_DIR
from .languages import base
from .tiers import current_tier
from .winsys import app_label, graphics_cards

LOG_LINES = 40
_MASK = b"subtitles-not-secrets"


def scrub(text):
    """Remove the Windows user name and profile folder, which often are the person's real name."""
    home = os.path.expanduser("~")
    user = os.environ.get("USERNAME", "")
    for variant in {home, home.replace("\\", "/"), home.replace("\\", "\\\\")}:
        if len(variant) > 3:
            text = re.sub(re.escape(variant), "%USERPROFILE%", text, flags=re.IGNORECASE)
    if len(user) >= 3:
        text = re.sub(r"(?<![A-Za-z0-9])" + re.escape(user) + r"(?![A-Za-z0-9])", "<user>", text,
                      flags=re.IGNORECASE)
    return text


def log_tail(lines=LOG_LINES):
    try:
        with open(os.path.join(DATA_DIR, "app.log"), encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:]).strip()
    except OSError:
        return ""


def compose(cfg, description, status=""):
    """(title, body) of the report. Everything in it is shown to the user first."""
    description = " ".join(description.split())
    summary = description[:70] + ("…" if len(description) > 70 else "")
    title = f"Glitch report ({VERSION}): {summary or 'no description'}"
    source = "all system audio" if cfg["capture_all"] else app_label(cfg["source_exe"])
    heard = str(cfg["languages"]).strip() or "any"
    packaged = "installed copy" if getattr(sys, "frozen", False) else "run from source"
    lines = [
        "**What happened**",
        description or "(not described)",
        "",
        f"- App: {APP_NAME} {VERSION} ({packaged})",
        f"- Windows: {platform.platform()}",
        f"- Graphics: {'; '.join(graphics_cards()) or 'unknown'}",
        f"- Language: {cfg['my_language']} (interface), hears: {heard}",
        f"- Performance mode: {current_tier(cfg)} (speech model {cfg['model']} on {cfg['device']}, "
        f"translation model {cfg['mt_model']} on {cfg['mt_device']})",
        f"- Translating into {base(cfg['my_language'])}: {'on' if cfg['translate'] else 'off'}, "
        f"live preview: {'on' if cfg['live_preview'] else 'off'}, "
        f"speaker letters: {'on' if cfg['speaker_labels'] else 'off'}, "
        f"game vocabulary: {'yes' if str(cfg['hints']).strip() else 'none'}",
        f"- Listening to: {source}",
        f"- Status when reported: {status or 'unknown'}",
        "",
        "**Recent log** (status and errors only, never what was said)",
        "```",
        log_tail() or "(empty)",
        "```",
    ]
    return scrub(title), scrub("\n".join(lines))


# ---- sending -------------------------------------------------------------------
def pack_key(token):
    """Scramble the reporting key for build.bat. This only keeps it from being found by a plain
    text search of the program files; it is not protection, which is why the key must be one
    that can do nothing except create issues on this one project."""
    data = token.strip().encode()
    return base64.b64encode(bytes(b ^ _MASK[i % len(_MASK)] for i, b in enumerate(data))).decode()


def _key():
    if os.environ.get("DTX_REPORT_KEY"):
        return os.environ["DTX_REPORT_KEY"]
    try:
        from ._report_key import KEY  # written by build.bat from report_key.txt; never in the repo
        data = base64.b64decode(KEY)
        return bytes(b ^ _MASK[i % len(_MASK)] for i, b in enumerate(data)).decode()
    except Exception:  # noqa: BLE001
        return ""


def can_send():
    return bool(_key())


def send(title, body):
    """Create the issue. Returns its number; raises OSError (or a subclass) when it could not be sent."""
    url = os.environ.get("DTX_REPORT_URL") or f"https://api.github.com/repos/{REPO}/issues"
    headers = {"User-Agent": APP_ID, "Accept": "application/vnd.github+json",
               "Authorization": "Bearer " + _key(), "Content-Type": "application/json",
               "X-GitHub-Api-Version": "2022-11-28"}

    def post(payload):
        request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=30) as r:
            return json.load(r).get("number", 0)

    try:
        return post({"title": title, "body": body, "labels": ["glitch-report"]})
    except urllib.error.HTTPError as e:
        if e.code != 422:
            raise
        return post({"title": title, "body": body})  # the label could not be applied: send without it
