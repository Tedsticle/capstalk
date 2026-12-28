"""'Report a glitch': what is sent, and sending it.

A report becomes an issue on the project's GitHub page. It holds the app version,
the Windows version and graphics card, the settings that change how the app
behaves, and the last lines of app.log (status and errors only). It never holds
subtitles, transcripts or anything anyone said, and the person sees the exact
text before it goes anywhere (report_dialog.py).

"Send feedback" goes the same way with its own title and label, so glitches and
opinions can be told apart on the project page. It holds the person's words, the app
version, the languages and the performance mode ("the translation is bad" cannot be
answered without knowing which models were at work): nothing about the PC, no log.
"""
import base64
import json
import os
import platform
import re
import socket
import sys
import urllib.error
import urllib.request

from . import downloads
from .appinfo import APP_ID, APP_NAME, REPO, VERSION
from .config import APP_DIR, DATA_DIR
from .i18n import tr
from .languages import base
from .tiers import current_tier
from .translate import model_of
from .winsys import app_label, graphics_cards

LOG_LINES = 40
# kind of report -> the label its issue gets on the project page
LABELS = {"glitch": "glitch-report", "idea": "suggestion"}
_MASK = b"subtitles-not-secrets"


def _short_path(path):
    """The old-style short form Windows may also use for a folder (JEANDU~1), or '' if there is none."""
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(520)
        return buf.value if ctypes.windll.kernel32.GetShortPathNameW(path, buf, 520) else ""
    except Exception:  # noqa: BLE001
        return ""


def scrub(text):
    """Remove what identifies the person: the Windows user name, the profile folder, the folder the
    app runs from (a portable copy can sit in a folder named after someone) and the PC's name."""
    home = os.path.expanduser("~")
    app = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else APP_DIR
    folders = [(home, "%USERPROFILE%"), (_short_path(home), "%USERPROFILE%"),
               (app, "<app folder>"), (_short_path(app), "<app folder>")]
    for folder, label in sorted(folders, key=lambda item: -len(item[0])):
        for variant in {folder, folder.replace("\\", "/"), folder.replace("\\", "\\\\")}:
            if len(variant) > 3:
                text = re.sub(re.escape(variant), lambda _m: label, text, flags=re.IGNORECASE)
    for name, label in ((os.environ.get("USERNAME", ""), "<user>"), (os.environ.get("COMPUTERNAME", ""), "<pc>")):
        if len(name) >= 3:
            text = re.sub(r"(?<![A-Za-z0-9])" + re.escape(name) + r"(?![A-Za-z0-9])", label, text,
                          flags=re.IGNORECASE)
    return text


def log_tail(lines=LOG_LINES):
    try:
        with open(os.path.join(DATA_DIR, "app.log"), encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:]).strip()
    except OSError:
        return ""


def compose(cfg, description, status="", kind="glitch"):
    """(title, body) of the report. Everything in it is shown to the user first."""
    description = " ".join(description.split())
    summary = description[:70] + ("…" if len(description) > 70 else "")
    heard = str(cfg["languages"]).strip() or "any"
    mode = (f"- Performance mode: {current_tier(cfg)} (speech model {cfg['model']} on {cfg['device']}, "
            f"translation model {model_of(cfg)} on {cfg['mt_device']})")
    if kind == "idea":
        lines = ["**Feedback**", description or "(not described)", "",
                 f"- App: {APP_NAME} {VERSION}",
                 f"- Language: {cfg['my_language']}, hears: {heard}",
                 mode]
        return scrub(f"Feedback ({VERSION}): {summary or 'no description'}"), scrub("\n".join(lines))
    title = f"Glitch report ({VERSION}): {summary or 'no description'}"
    source = "all system audio" if cfg["capture_all"] else app_label(cfg["source_exe"])
    packaged = "installed copy" if getattr(sys, "frozen", False) else "run from source"
    lines = [
        "**What happened**",
        description or "(not described)",
        "",
        f"- App: {APP_NAME} {VERSION} ({packaged})",
        f"- Windows: {platform.platform()}",
        f"- Graphics: {'; '.join(graphics_cards()) or 'unknown'}",
        f"- Language: {cfg['my_language']} (interface), hears: {heard}",
        mode,
        f"- Translating into {base(cfg['my_language'])}: {'on' if cfg['translate'] else 'off'}, "
        f"live preview: {'on' if cfg['live_preview'] else 'off'}, "
        f"speaker letters: {'on' if cfg['speaker_labels'] else 'off'}, "
        f"hide unclear sounds: {'on' if cfg['hide_unclear'] else 'off'}, "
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


def _test_override(name):
    """Settings used by tests/check_logic.py. An installed copy never honours them, so nothing on
    the PC can redirect a report (and the key that goes with it) somewhere else."""
    return "" if getattr(sys, "frozen", False) else os.environ.get(name, "")


def _key():
    if _test_override("DTX_REPORT_KEY"):
        return _test_override("DTX_REPORT_KEY")
    try:
        from ._report_key import KEY  # written by build.bat from report_key.txt; never in the repo
        data = base64.b64decode(KEY)
        return bytes(b ^ _MASK[i % len(_MASK)] for i, b in enumerate(data)).decode()
    except Exception:  # noqa: BLE001
        return ""


def can_send():
    return bool(_key())


def send(title, body, kind="glitch"):
    """Create the issue. Returns its number; raises OSError (or a subclass) when it could not be sent."""
    url = _test_override("DTX_REPORT_URL") or f"https://api.github.com/repos/{REPO}/issues"
    headers = {"User-Agent": APP_ID, "Accept": "application/vnd.github+json",
               "Authorization": "Bearer " + _key(), "Content-Type": "application/json",
               "X-GitHub-Api-Version": "2022-11-28"}

    def post(payload):
        request = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(request, timeout=30, context=downloads.https_context()) as r:
            return json.load(r).get("number", 0)

    try:
        return post({"title": title, "body": body, "labels": [LABELS[kind]]})
    except urllib.error.HTTPError as e:
        if e.code != 422:
            raise
        return post({"title": title, "body": body})  # the label could not be applied: send without it


def why_not_sent(error):
    """Why a report did not go out, in words that are true and that help whoever is shown them.

    It used to say "no internet connection" for every failure to connect, also when the internet
    was fine and this PC could not check GitHub's certificate. Now only a PC that cannot look up
    an address at all is called offline; anything else names what really happened.
    """
    if isinstance(error, urllib.error.HTTPError):
        return scrub(str(error))  # GitHub answered and said no: "HTTP Error 401: Unauthorized"
    cause = getattr(error, "reason", None)
    cause = cause if isinstance(cause, BaseException) else error
    if isinstance(cause, socket.gaierror):
        return tr("no internet connection")
    detail = scrub(f"{type(cause).__name__}: {str(cause)[:200]}")
    if downloads.kind_of(error) == "offline":
        return tr("the project's page on GitHub could not be reached") + f" ({detail})"
    return detail
