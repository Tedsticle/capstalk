"""Quick checks of the parts that need no speech model: update comparison, glitch reports,
download error messages, the program list. Takes a few seconds, uses no GPU, sends nothing
outside this PC (the "GitHub" it talks to is a stand-in running inside this script).

  python tests/check_logic.py
"""
import http.server
import json
import os
import sys
import threading
import urllib.error

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dtx import downloads, report, updates, vocab, winsys  # noqa: E402
from dtx.config import DEFAULTS  # noqa: E402

failures = []


def check(name, condition, detail=""):
    print(("ok   " if condition else "FAIL ") + name + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        failures.append(name)


# ---- update notice -------------------------------------------------------------
def releases(*tags, drafts=()):
    return lambda: [{"tag_name": t, "prerelease": "-" in t, "draft": t in drafts,
                     "html_url": "https://example.invalid/" + t} for t in tags]


order = ["0.3.1", "0.4.0-beta.1", "0.4.0-beta.2", "0.4.0-beta.10", "0.4.0-rc.1", "0.4.0", "0.4.1", "1.0.0"]
check("versions sort in release order", sorted(order, key=updates.parse) == order)
check("beta sees a newer beta",
      updates.newer_release("0.4.0-beta.1", releases("v0.3.1", "v0.4.0-beta.2")) ==
      ("0.4.0-beta.2", "https://example.invalid/v0.4.0-beta.2"))
check("beta sees the full release", updates.newer_release("0.4.0-beta.2", releases("v0.4.0"))[0] == "0.4.0")
check("full release ignores betas", updates.newer_release("1.0.0", releases("v1.1.0-beta.1", "v0.9.0")) is None)
check("full release sees a full release", updates.newer_release("1.0.0", releases("v1.0.1", "v1.1.0-beta.1"))[0] == "1.0.1")
check("same version is not news", updates.newer_release("0.4.0-beta.1", releases("v0.4.0-beta.1")) is None)
check("drafts are ignored", updates.newer_release("0.4.0", releases("v0.5.0", drafts=("v0.5.0",))) is None)
check("odd tags are ignored", updates.newer_release("0.4.0", releases("nightly", "v0.4.1"))[0] == "0.4.1")


def offline():
    raise urllib.error.URLError("no network")


check("no internet means no notice, no crash", updates.newer_release("0.4.0", offline) is None)

# ---- download problems ---------------------------------------------------------
check("no internet is recognised", downloads.kind_of(urllib.error.URLError("x")) == "offline")
check("a timeout is recognised", downloads.kind_of(TimeoutError()) == "offline")
check("a full disk is recognised", downloads.kind_of(OSError(28, "No space left on device")) == "space")
check("a server error is recognised",
      downloads.kind_of(urllib.error.HTTPError("u", 503, "x", None, None)) == "server")
check("other errors are not retried", downloads.kind_of(ValueError("bad model")) == "")
check("out of memory gets a plain message",
      "lighter performance mode" in downloads.explain(RuntimeError("CUDA failed with error out of memory")))
try:
    downloads.check_space(ROOT, 10 ** 15)
    check("too little disk space is caught before downloading", False)
except downloads.DownloadProblem as e:
    check("too little disk space is caught before downloading", e.kind == "space" and "GB" in str(e))
downloads.check_space(ROOT, 1)

# The engine, asked for a model it does not have while "offline": plain words, and marked for retry.
from dtx.engine import Transcriber  # noqa: E402

said = []
real_open = downloads._open
downloads._open = lambda *a, **k: (_ for _ in ()).throw(urllib.error.URLError("simulated: no network"))
try:
    offline_cfg = dict(DEFAULTS, model="nobody/not-a-downloaded-model", device="cpu")
    t = Transcriber(offline_cfg, lambda text, kind=None: said.append((kind, text)))
    loaded = t.load()
finally:
    downloads._open = real_open
check("engine does not load without the model", loaded is False)
check("engine explains no internet in plain words",
      said and said[-1][0] == "error" and "No internet connection" in said[-1][1], str(said[-1:]))
check("engine marks it to be tried again", t.retryable is True)

# ---- glitch report -------------------------------------------------------------
cfg = dict(DEFAULTS)
cfg["hints"] = vocab.PRESETS["Hunt: Showdown"]
user = os.environ.get("USERNAME", "")
home = os.path.expanduser("~")
title, body = report.compose(cfg, f"It  crashed when {user} opened\n{home}\\file.txt", "Listening to Discord")
check("report names the version", "0." in title and "Glitch report" in title)
check("report has no Windows user name", len(user) < 3 or user.lower() not in (title + body).lower(),
      "user name found")
check("report has no profile folder", home.lower() not in body.lower())
check("report does not include the vocabulary words", "Mithridatist" not in body)
check("report lists the graphics card", "Graphics:" in body)
check("report says what it listens to", "Listening to: Discord" in body)
check("key survives packing", report.pack_key("github_pat_TEST") != "github_pat_TEST")

received = {}


class FakeGitHub(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        received.setdefault("calls", []).append((payload, self.headers.get("Authorization")))
        if "labels" in payload and received.get("reject_labels"):
            self.send_response(422)
            self.end_headers()
            return
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({"number": 7}).encode())

    def log_message(self, *_args):
        pass


server = http.server.HTTPServer(("127.0.0.1", 0), FakeGitHub)
threading.Thread(target=server.serve_forever, daemon=True).start()
os.environ["DTX_REPORT_URL"] = f"http://127.0.0.1:{server.server_port}/repos/x/y/issues"
os.environ["DTX_REPORT_KEY"] = "test-key"
check("a report can be sent", report.send(title, body) == 7)
sent, auth = received["calls"][-1]
check("the sent report is exactly what was shown", sent["title"] == title and sent["body"] == body)
check("the key is used", auth == "Bearer test-key")
received["reject_labels"] = True
check("a report still goes through without the label", report.send(title, body) == 7)
server.shutdown()
del os.environ["DTX_REPORT_KEY"], os.environ["DTX_REPORT_URL"]

# ---- programs ------------------------------------------------------------------
table = winsys.processes()
check("the process list is readable", len(table) > 10 and os.getpid() in table)
check("this script is found running", winsys.is_running(os.getpid()))
check("a made-up program is not found", winsys.root_pid("no-such-program-xyz.exe") is None)
check("program names lose .exe", winsys.app_label("Discord.exe") == "Discord" and winsys.app_label("vlc") == "vlc")
fake = {10: ("Game.exe", 1), 11: ("Game.exe", 10), 12: ("game.exe", 11), 1: ("explorer.exe", 0)}
check("the top-most process of a program is picked", winsys.root_pid("game", fake) == 10)
check("windows can be listed", isinstance(winsys.apps_with_windows(), list))
check("fullscreen question answers", winsys.exclusive_fullscreen_running() in (True, False))

# ---- game vocabulary -----------------------------------------------------------
check("no words means no game", vocab.preset_of("") == "")
check("the Hunt list is recognised", vocab.preset_of(vocab.PRESETS["Hunt: Showdown"]) == "Hunt: Showdown")
check("own words are custom", vocab.preset_of("Tarkov, Scav") == "custom")
check("new installs start with no vocabulary", DEFAULTS["hints"] == "")

print("\n" + (f"{len(failures)} FAILED: {failures}" if failures else "all checks passed"))
sys.exit(1 if failures else 0)
