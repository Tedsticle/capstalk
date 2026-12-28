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

from dtx import downloads, pins, report, updates, vocab, winsys  # noqa: E402
from dtx.appinfo import RELEASES_URL, REPO  # noqa: E402
from dtx.config import DEFAULTS  # noqa: E402

failures = []


def check(name, condition, detail=""):
    print(("ok   " if condition else "FAIL ") + name + (f"  [{detail}]" if detail and not condition else ""))
    if not condition:
        failures.append(name)


# ---- update notice -------------------------------------------------------------
PAGES = f"https://github.com/{REPO}/releases/tag/"


def releases(*tags, drafts=(), pages=PAGES):
    return lambda: [{"tag_name": t, "prerelease": "-" in t, "draft": t in drafts,
                     "html_url": pages + t} for t in tags]


order = ["0.3.1", "0.4.0-beta.1", "0.4.0-beta.2", "0.4.0-beta.10", "0.4.0-rc.1", "0.4.0", "0.4.1", "1.0.0"]
check("versions sort in release order", sorted(order, key=updates.parse) == order)
check("beta sees a newer beta",
      updates.newer_release("0.4.0-beta.1", releases("v0.3.1", "v0.4.0-beta.2"))[:2] ==
      ("0.4.0-beta.2", PAGES + "v0.4.0-beta.2"))
check("the Download button never leaves the project's own pages",
      updates.newer_release("0.4.0", releases("v0.5.0", pages="https://evil.example/"))[1] == RELEASES_URL)
check("beta sees the full release", updates.newer_release("0.4.0-beta.2", releases("v0.4.0"))[0] == "0.4.0")
check("full release ignores betas", updates.newer_release("1.0.0", releases("v1.1.0-beta.1", "v0.9.0")) is None)
check("full release sees a full release", updates.newer_release("1.0.0", releases("v1.0.1", "v1.1.0-beta.1"))[0] == "1.0.1")
check("same version is not news", updates.newer_release("0.4.0-beta.1", releases("v0.4.0-beta.1")) is None)
check("drafts are ignored", updates.newer_release("0.4.0", releases("v0.5.0", drafts=("v0.5.0",))) is None)
check("odd tags are ignored", updates.newer_release("0.4.0", releases("nightly", "v0.4.1"))[0] == "0.4.1")


def offline():
    raise urllib.error.URLError("no network")


check("no internet means no notice, no crash", updates.newer_release("0.4.0", offline) is None)

# ---- updating from inside the app -------------------------------------------------
import hashlib  # noqa: E402
import tempfile  # noqa: E402

SETUP = b"pretend installer"
SETUP_SHA = hashlib.sha256(SETUP).hexdigest()
FILES = f"https://github.com/{REPO}/releases/download/"


def published(tag="v0.5.0", **changes):
    """A release as GitHub lists it, with its two files. `changes` alter the installer's entry."""
    setup = {"name": "CapsTalkSetup.exe", "size": len(SETUP), "state": "uploaded",
             "digest": "sha256:" + SETUP_SHA, "browser_download_url": FILES + tag + "/CapsTalkSetup.exe"}
    setup.update(changes)
    other = {"name": "CapsTalk.zip", "size": 5, "state": "uploaded", "digest": "sha256:" + "1" * 64,
             "browser_download_url": FILES + tag + "/CapsTalk.zip"}
    return lambda: [{"tag_name": tag, "prerelease": "-" in tag, "draft": False, "html_url": PAGES + tag,
                     "assets": [other, setup]}]


def installer(**changes):
    return updates.newer_release("0.4.0", published(**changes))[2]


check("a release's installer is found with its size and fingerprint",
      installer() == {"url": FILES + "v0.5.0/CapsTalkSetup.exe", "size": len(SETUP), "sha256": SETUP_SHA})
check("a release without files still gives the notice, with no installer",
      updates.newer_release("0.4.0", releases("v0.5.0")) == ("0.5.0", PAGES + "v0.5.0", None))
check("an installer kept anywhere but this project's releases is refused",
      installer(browser_download_url="https://evil.example/CapsTalkSetup.exe") is None
      and installer(browser_download_url=FILES.replace(REPO, "someone/else") + "v0.5.0/CapsTalkSetup.exe") is None
      and installer(browser_download_url=FILES + "v0.1.0/CapsTalkSetup.exe") is None
      and installer(browser_download_url=FILES + "v0.5.0/../../x/CapsTalkSetup.exe") is None)
check("an installer without a published fingerprint is refused",
      installer(digest=None) is None and installer(digest="md5:" + "0" * 32) is None
      and installer(digest="sha256:xyz") is None)
check("an installer of no size, of an absurd size or still being uploaded is refused",
      installer(size=0) is None and installer(size=5 << 30) is None and installer(state="starter") is None)
check("the installer's fingerprint is taken in small letters",
      installer(digest="sha256:" + SETUP_SHA.upper())["sha256"] == SETUP_SHA)
check("a copy run from the source cannot update itself", not updates.can_install())
sys.frozen = True
try:
    check("an installed copy can update itself", updates.can_install())
finally:
    del sys.frozen


def fake_download(content, calls=None):
    def download(url, dest, size, on_bytes):
        if calls is not None:
            calls.append(url)
        with open(dest, "wb") as f:
            f.write(content)
        on_bytes(len(content))
    return download


with tempfile.TemporaryDirectory() as tmp:
    found = installer()
    seen, calls = [], []
    path = updates.fetch_installer(found, lambda done, total: seen.append((done, total)),
                                   folder=tmp, download=fake_download(SETUP, calls))
    check("the installer is downloaded into the update folder",
          os.path.dirname(path) == tmp and open(path, "rb").read() == SETUP and path.lower().endswith(".exe"))
    check("the download reports how far it is", seen and seen[-1] == (len(SETUP), len(SETUP)))
    check("it is fetched from the address GitHub listed", calls == [found["url"]])
    again = updates.fetch_installer(found, folder=tmp, download=fake_download(b"not asked for", calls))
    check("an installer already downloaded and intact is not fetched twice",
          again == path and len(calls) == 1 and open(path, "rb").read() == SETUP)

    for name, content in (("altered", b"pretend installeR"), ("cut short", SETUP[:5]), ("too long", SETUP + b"x")):
        with tempfile.TemporaryDirectory() as other:
            try:
                updates.fetch_installer(found, folder=other, download=fake_download(content))
                check(f"an installer that arrives {name} is refused", False)
            except updates.UpdateProblem:
                check(f"an installer that arrives {name} is refused and deleted", os.listdir(other) == [])

    def stopped(url, dest, size, on_bytes):
        raise downloads.Cancelled()

    with tempfile.TemporaryDirectory() as other:
        try:
            updates.fetch_installer(found, folder=other, download=stopped)
            check("a cancelled update download is not reported as a failure", False)
        except downloads.Cancelled:
            check("a cancelled update download is not reported as a failure", True)

    def no_network(url, dest, size, on_bytes):
        raise urllib.error.URLError("simulated: no network")

    with tempfile.TemporaryDirectory() as other:
        try:
            updates.fetch_installer(found, folder=other, download=no_network)
            check("no internet during the update is a problem the window can show", False)
        except updates.UpdateProblem:
            check("no internet during the update is a problem the window can show", True)

    for bad in ({"url": "https://evil.example/CapsTalkSetup.exe"}, {"sha256": "../../x"}, {"size": 0}):
        try:
            updates.fetch_installer(dict(found, **bad), folder=tmp, download=fake_download(SETUP))
            check(f"the download itself refuses what the list would refuse ({list(bad)[0]})", False)
        except updates.UpdateProblem:
            check(f"the download itself refuses what the list would refuse ({list(bad)[0]})", True)

    open(os.path.join(tmp, "CapsTalkSetup-0000.exe"), "wb").write(b"an older update")
    open(os.path.join(tmp, "CapsTalkSetup-0000.exe.part"), "wb").write(b"half")
    updates.tidy(tmp, keep=path)
    check("old update files are cleared away, the current one stays", os.listdir(tmp) == [os.path.basename(path)])
    updates.tidy(tmp)
    check("after the update nothing is left behind", os.listdir(tmp) == [])
    updates.tidy(os.path.join(tmp, "never made"))  # a folder that does not exist is no error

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
try:
    downloads.check_space(ROOT, 10 ** 15)
except downloads.DownloadProblem as e:
    check("the message names the drive once, without a second colon", "::" not in str(e), str(e))

# ---- the big downloads can live on another drive -----------------------------------
# (A tester's C: had 1.0 GB free; everything the app downloads went there and nothing could be
# changed, so the app could never load its models.)
from dtx import gpu_runtime, storage  # noqa: E402
from dtx.appinfo import APP_ID  # noqa: E402

check("without a choice the downloads stay with the settings", storage.folder() == storage.HOME
      and storage.models_dir() == os.path.join(storage.HOME, "models"))
with tempfile.TemporaryDirectory() as tmp:
    first, second = os.path.join(tmp, "first drive"), os.path.join(tmp, "second drive")
    os.makedirs(first)
    os.makedirs(second)
    spot = storage.chosen(second)
    check("the app keeps to a folder of its own inside the one that was picked",
          spot == os.path.join(second, APP_ID) and storage.chosen(spot) == spot, spot)
    check("a drive itself can be picked", storage.chosen("D:\\") == "D:\\" + APP_ID)
    check("an ordinary folder is accepted", storage.refusal(spot) == "" and os.path.isdir(spot))
    program = os.path.join(tmp, "Programs", APP_ID)
    os.makedirs(program)
    check("the program's own folder is refused: an update replaces everything in it",
          storage.refusal(os.path.join(program, "data", APP_ID), program=program) == "program")
    check("a folder that cannot be made is refused",
          storage.refusal(os.path.join(tmp, 'not<>a|name', APP_ID)) == "unwritable")

    # What was downloaded before the change: one finished model, one half-fetched, the card's files.
    old = os.path.join(first, APP_ID)
    done = os.path.join(old, "models", "org__finished")
    half = os.path.join(old, "models", "org__half")
    os.makedirs(os.path.join(done, "sub"))
    os.makedirs(half)
    os.makedirs(os.path.join(old, "nvidia"))
    open(os.path.join(done, "model.bin"), "wb").write(b"m" * 5000)
    open(os.path.join(done, "sub", "vocab.txt"), "wb").write(b"words")
    open(os.path.join(done, ".complete"), "w").write("ok")
    open(os.path.join(half, "model.bin.part"), "wb").write(b"h" * 700)
    open(os.path.join(old, "nvidia", "cublas64_12.dll"), "wb").write(b"c" * 300)
    open(os.path.join(old, "nvidia", "cudnn64_9.dll"), "wb").write(b"d" * 300)
    open(os.path.join(old, "config.json"), "w").write("{}")  # the settings are not a download

    real_home = storage.HOME
    try:
        storage.HOME = old
        storage.use("")
        check("a model already fetched is found where it is",
              downloads.model_dir("org/finished", ["*"], ["model.bin"]) == done)
        storage.use(spot)
        check("after the choice, new downloads go to the new folder",
              storage.models_dir() == os.path.join(spot, "models")
              and storage.gpu_dir() == os.path.join(spot, "nvidia"))
        check("what is still in the old place goes on working until it is moved",
              downloads.model_dir("org/finished", ["*"], ["model.bin"]) == done
              and gpu_runtime.libs_present())
        check("the old place is known to hold files", storage.waiting() == [old], str(storage.waiting()))
        left = storage.gather()
        moved = os.path.join(spot, "models", "org__finished")
        check("the files are moved to the new folder, finished and half-fetched alike",
              left == [] and open(os.path.join(moved, "model.bin"), "rb").read() == b"m" * 5000
              and os.path.exists(os.path.join(moved, "sub", "vocab.txt"))
              and os.path.exists(os.path.join(moved, ".complete"))
              and os.path.getsize(os.path.join(spot, "models", "org__half", "model.bin.part")) == 700
              and os.path.exists(os.path.join(spot, "nvidia", "cudnn64_9.dll")), str(left))
        check("nothing of it stays on the full drive, and the settings are left alone",
              sorted(os.listdir(old)) == ["config.json"], str(sorted(os.listdir(old))))
        check("the moved model is used from the new folder",
              downloads.model_dir("org/finished", ["*"], ["model.bin"]) == moved and gpu_runtime.libs_present())

        # Back again, with one file that is in use (a library the running app has loaded) and so
        # cannot be taken away: it is copied, the old one stays until the next start, nothing breaks.
        storage.use("", [spot])
        busy = os.path.join(spot, "nvidia", "cublas64_12.dll")
        real_remove, real_same = os.remove, storage.same_drive
        storage.os.remove = lambda path: (_ for _ in ()).throw(PermissionError(13, "in use")) \
            if os.path.normcase(path) == os.path.normcase(busy) else real_remove(path)
        storage.same_drive = lambda a, b: False  # as between two drives: files are copied, not renamed
        try:
            left = storage.gather()
        finally:
            storage.os.remove, storage.same_drive = real_remove, real_same
        check("a file that is in use is copied and its old copy waits for the next start",
              left == [spot] and os.path.exists(busy)
              and os.path.exists(os.path.join(old, "nvidia", "cublas64_12.dll"))
              and os.path.exists(os.path.join(old, "models", "org__finished", ".complete")), str(left))
        check("the next start clears away what was left", storage.gather() == [] and not os.path.exists(busy)
              and not os.path.exists(os.path.join(spot, "models")))

        # Stopped half-way (the app is closing): nothing half-written is left looking like a file.
        storage.use(spot)
        calls = []

        def stop_soon():
            calls.append(1)
            if len(calls) > 2:
                raise downloads.Cancelled()

        try:
            storage.gather(stop_soon)
            check("a move can be stopped", False)
        except downloads.Cancelled:
            scraps = [name for _d, _s, names in os.walk(spot) for name in names if name.endswith(".moving")]
            check("a move can be stopped, and leaves no half-written file", scraps == [], str(scraps))
        check("a stopped move carries on at the next try", storage.gather() == []
              and os.path.exists(os.path.join(moved, ".complete")) and sorted(os.listdir(old)) == ["config.json"])

        # Too little room over there: nothing is moved, and what is here goes on working.
        storage.use("", [spot])
        real_usage = storage.shutil.disk_usage
        storage.shutil.disk_usage = lambda _path: type("U", (), {"free": 10})()
        storage.same_drive = lambda a, b: False
        try:
            left = storage.gather()
        finally:
            storage.shutil.disk_usage = real_usage
            storage.same_drive = real_same
        check("with too little room in the new place nothing is moved",
              left == [spot] and os.path.exists(os.path.join(moved, "model.bin"))
              and not os.path.exists(os.path.join(old, "models")), str(left))
    finally:
        storage.HOME = real_home
        storage.use("")

# Uninstalling: the downloads on the other drive go too, and nothing else that is there.
import subprocess  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "installer"))
import setup_main  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    roaming = os.path.join(tmp, "Roaming")
    kept = os.path.join(tmp, "D", "Jeux d'été", APP_ID)          # the app's own folder on the other drive
    before = os.path.join(tmp, "E", APP_ID)                      # an earlier choice, not yet emptied
    with_own = os.path.join(tmp, "F", APP_ID)                    # ... in which the person put something
    not_ours = os.path.join(tmp, "G", "Games")                   # a settings file gone wrong points here
    for place in (kept, before, with_own, not_ours):
        os.makedirs(os.path.join(place, "models", "org__model"))
        os.makedirs(os.path.join(place, "nvidia"))
        open(os.path.join(place, "models", "org__model", "model.bin"), "wb").write(b"x")
    open(os.path.join(tmp, "D", "Jeux d'été", "save.dat"), "wb").write(b"mine")
    open(os.path.join(with_own, "notes.txt"), "wb").write(b"mine")
    os.makedirs(os.path.join(roaming, APP_ID))
    with open(os.path.join(roaming, APP_ID, "config.json"), "w", encoding="utf-8") as f:
        json.dump({"storage_dir": kept, "storage_left": [before, with_own, not_ours]}, f, ensure_ascii=False)
    check("the uninstaller is plain text Windows can run whatever the user's name",
          setup_main.uninstall_script().isascii() and "%APPDATA%" in setup_main.uninstall_script())
    order = setup_main.uninstall_script()
    check("the downloads are removed before the settings that say where they are",
          order.index("storage_dir") < order.index(f'rmdir /s /q "%APPDATA%\\{APP_ID}"'))
    subprocess.run(setup_main.remove_downloads_line(), shell=True, env=dict(os.environ, APPDATA=roaming),
                   capture_output=True, check=False)
    check("uninstalling removes the downloads kept on another drive, and the app's folder there",
          not os.path.exists(kept) and not os.path.exists(before))
    check("uninstalling leaves everything else on that drive alone",
          os.path.exists(os.path.join(tmp, "D", "Jeux d'été", "save.dat"))
          and os.path.exists(os.path.join(with_own, "notes.txt")) and not os.path.exists(os.path.join(with_own, "models")))
    check("a folder that is not the app's own is never touched, whatever the settings say",
          os.path.exists(os.path.join(not_ours, "models", "org__model", "model.bin")))
    open(os.path.join(roaming, APP_ID, "config.json"), "w").write("not json at all")
    done = subprocess.run(setup_main.remove_downloads_line(), shell=True, env=dict(os.environ, APPDATA=roaming),
                          capture_output=True, check=False)
    check("unreadable settings do not stop the uninstaller", done.returncode == 0, str(done.returncode))

# ---- the installer asks where to install -------------------------------------------------
# Without a choice everything is where it always was. With one, the app gets a folder of its own
# in the picked place: the program in "program" inside it, the downloads next to it.
import winreg  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    usual = setup_main.default_target()
    check("without a choice the program goes where it always went",
          usual == os.path.join(os.environ["LOCALAPPDATA"], "Programs", APP_ID)
          and setup_main.base_for("") == usual and setup_main.target_of(usual) == usual
          and setup_main.downloads_of(usual) == "")
    drive = os.path.join(tmp, "D")
    base = setup_main.base_for(drive)
    check("a picked drive or folder gets a folder of the app's own",
          base == os.path.join(drive, APP_ID) and setup_main.base_for(base) == base)
    check("there the program has a folder of its own, next to the downloads",
          setup_main.target_of(base) == os.path.join(base, "program") and setup_main.downloads_of(base) == base
          and setup_main.base_of(os.path.join(base, "program")) == base)
    check("picking the usual place again is no choice at all",
          setup_main.base_for(os.path.dirname(usual)) == usual and setup_main.base_for(usual) == usual)
    check("a program folder that does not look like ours counts as not installed",
          setup_main.base_of(os.path.join(tmp, "Games", "bin")) is None and setup_main.base_of(usual) == usual)

    # Where the settings say the downloads are. They follow the program, unless the person
    # chose a place for them inside the app: that choice is never undone by an installer.
    settings = os.path.join(tmp, "Roaming", APP_ID, "config.json")

    def saved():
        with open(settings, encoding="utf-8") as f:
            return json.load(f)

    def save(data):
        os.makedirs(os.path.dirname(settings), exist_ok=True)
        with open(settings, "w", encoding="utf-8") as f:
            json.dump(data, f)

    other = os.path.join(tmp, "E", APP_ID)
    setup_main.place_downloads(settings, usual, base)
    check("installing on another drive, with no settings yet, sends the downloads there too",
          saved() == {"storage_dir": base, "config_version": DEFAULTS["config_version"]})
    # (Settings without their version number are taken for those of a very old copy, which
    # skips the first-run setup: the app must see these as a new install's.)
    from dtx import config as config_module  # noqa: E402
    real_path = config_module.CONFIG_PATH
    config_module.CONFIG_PATH = settings
    try:
        fresh = config_module.Config()
    finally:
        config_module.CONFIG_PATH = real_path
        storage.use("")
    check("with the settings the installer starts, the app still runs its first-time setup",
          fresh["setup_done"] is False and fresh["storage_dir"] == base and saved()["storage_dir"] == base)
    save({"setup_done": True, "my_language": "fr"})
    setup_main.place_downloads(settings, usual, base)
    check("an update to another drive keeps the settings and moves the downloads over",
          saved() == {"setup_done": True, "my_language": "fr", "storage_dir": base})
    setup_main.place_downloads(settings, base, base)
    check("an update in place changes nothing", saved()["storage_dir"] == base and "storage_left" not in saved())
    setup_main.place_downloads(settings, base, other)
    check("moving the program to a third drive takes the downloads along, the old place still looked at",
          saved()["storage_dir"] == other and saved()["storage_left"] == [base])
    setup_main.place_downloads(settings, other, usual)
    check("moving back to the usual place brings the downloads back",
          saved()["storage_dir"] == "" and sorted(saved()["storage_left"]) == sorted([base, other]))
    # The case the owner asked about: the program on the Windows drive, the models on another
    # one because there was no room. No installer may ever undo that.
    save({"setup_done": True, "storage_dir": other, "storage_left": []})
    setup_main.place_downloads(settings, usual, usual)
    check("program on the Windows drive, models on another: an update leaves it so",
          saved() == {"setup_done": True, "storage_dir": other, "storage_left": []})
    setup_main.place_downloads(settings, usual, base)
    check("... and so does installing the program somewhere else", saved()["storage_dir"] == other)
    with open(settings, "w") as f:
        f.write("not json at all")
    setup_main.place_downloads(settings, usual, base)
    check("settings that cannot be read are left as they are", open(settings).read() == "not json at all")

    # Can it be installed there?
    taken = os.path.join(tmp, "F", APP_ID)
    os.makedirs(os.path.join(taken, "program"))
    open(os.path.join(taken, "program", "thesis.docx"), "wb").write(b"mine")
    ours = os.path.join(tmp, "G", APP_ID)
    os.makedirs(os.path.join(ours, "program"))
    open(os.path.join(ours, "program", APP_ID + ".exe"), "wb").write(b"x")
    check("a folder that holds something else is refused, an earlier copy of the app is not",
          setup_main.refusal(taken) == "cannot" and setup_main.refusal(ours) == "" and setup_main.refusal(base) == "")
    check("asking whether it can be installed somewhere leaves nothing behind", not os.path.exists(base))
    file_in_the_way = os.path.join(tmp, "a file")
    open(file_in_the_way, "wb").write(b"x")
    check("a place where no folder can be made is refused",
          setup_main.refusal(os.path.join(file_in_the_way, APP_ID)) == "cannot")
    real_usage = setup_main.shutil.disk_usage
    setup_main.shutil.disk_usage = lambda _path: type("U", (), {"free": 100 << 20})()
    try:
        check("too little room for the program is seen before anything is unpacked",
              setup_main.refusal(base, need=350 << 20) == "room" and setup_main.refusal(base, need=50 << 20) == "")
        check("the room an earlier copy takes up counts as free: it is replaced",
              setup_main.free_for(ours) == (100 << 20) + 1)
    finally:
        setup_main.shutil.disk_usage = real_usage

    # Uninstalling a copy that is somewhere else. The uninstaller asks Windows where the program
    # is (a scratch entry here, never the real one).
    scratch_key = f"Software\\{APP_ID}Check{os.getpid()}"
    program = os.path.join(base, "program")

    def installed_at(folder, with_exe=True):
        os.makedirs(folder, exist_ok=True)
        if with_exe:
            open(os.path.join(folder, APP_ID + ".exe"), "wb").write(b"x")
        os.makedirs(os.path.join(folder, "_internal"), exist_ok=True)
        open(os.path.join(folder, "_internal", "lib.dll"), "wb").write(b"x")
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, scratch_key) as key:
            winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, folder)

    def uninstall_program():
        return subprocess.run(setup_main.remove_program_line(scratch_key), shell=True, capture_output=True,
                              check=False).returncode

    try:
        installed_at(program)
        open(os.path.join(drive, "save.dat"), "wb").write(b"mine")
        code = uninstall_program()
        check("uninstalling removes a program installed on another drive, and the app's empty folder",
              code == 0 and not os.path.exists(base) and os.path.exists(os.path.join(drive, "save.dat")),
              f"{code} {os.path.exists(program)} {os.path.exists(base)}")
        installed_at(program)
        open(os.path.join(base, "notes.txt"), "wb").write(b"mine")
        uninstall_program()
        check("... but not that folder when the person put something in it",
              not os.path.exists(program) and os.path.exists(os.path.join(base, "notes.txt")))
        accent = os.path.join(tmp, "Jeux d'été", APP_ID, "program")
        installed_at(accent)
        uninstall_program()
        check("... also from a folder with an apostrophe and an accent", not os.path.exists(os.path.dirname(accent)))
        stranger = os.path.join(tmp, "Documents")
        installed_at(stranger, with_exe=False)
        uninstall_program()
        check("a folder without the program in it is never removed, whatever Windows was told",
              os.path.exists(os.path.join(stranger, "_internal", "lib.dll")))
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, scratch_key)
        check("no entry in Windows does not stop the uninstaller", uninstall_program() == 0)
    finally:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, scratch_key)
        except OSError:
            pass
    script = setup_main.uninstall_script()
    check("the uninstaller removes the program wherever it is, before the models and the settings",
          script.isascii() and script.index("InstallLocation") < script.index("storage_dir")
          < script.index(f'rmdir /s /q "%APPDATA%\\{APP_ID}"') and script.index("InstallLocation") < script.index("reg.exe"))
    check("the installer has every one of its texts in every language",
          all(set(texts) == set(setup_main.TEXT["en"]) for texts in setup_main.TEXT.values())
          and all("{" + name + "}" in text or "{" + name + "}" not in setup_main.TEXT["en"][key]
                  for texts in setup_main.TEXT.values() for key, text in texts.items()
                  for name in ("app", "drive", "free", "need")))
    check("the installer can ask where to install", {"where", "change", "note", "no_room", "cannot", "install",
                                                    "cancel", "pick"} <= set(setup_main.TEXT["en"]))

# ---- checking a site's certificate does not depend on what Windows happens to have ---------
# (Windows fetches the certificates of the certificate authorities when one of its own programs
# first needs them. Python reads only what is already there, so on a PC that had never needed
# GitHub's, sending a report failed with "no internet connection" while the internet was fine.)
import socket  # noqa: E402
import ssl  # noqa: E402

from dtx import i18n  # noqa: E402

home_dir = os.path.expanduser("~")
own = downloads.https_context(system=False)
known = {dict(pair[0] for pair in cert.get("subject", ())).get("commonName") for cert in own.get_ca_certs()}
check("the app brings the certificate authorities' list itself",
      {"ISRG Root X1", "ISRG Root X2", "Starfield Services Root Certificate Authority - G2",
       "GlobalSign Root R46"} <= known, f"{len(known)} known")
check("Windows' own list is used as well (an antivirus or a company may add theirs there)",
      downloads.https_context().cert_store_stats()["x509_ca"] >= own.cert_store_stats()["x509_ca"])
check("certificates are still checked, and the site's name with them",
      own.verify_mode == ssl.CERT_REQUIRED and own.check_hostname)

unverified = urllib.error.URLError(ssl.SSLCertVerificationError(
    1, "[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get issuer certificate"))
no_network = urllib.error.URLError(socket.gaierror(11001, "getaddrinfo failed"))
i18n.set_language("en")
check("a report that fails for another reason than no internet does not claim no internet",
      "no internet" not in report.why_not_sent(unverified).lower()
      and "CERTIFICATE_VERIFY_FAILED" in report.why_not_sent(unverified), report.why_not_sent(unverified))
check("no internet is still called no internet", report.why_not_sent(no_network) == "no internet connection",
      report.why_not_sent(no_network))
check("a refusal by GitHub keeps its number",
      "401" in report.why_not_sent(urllib.error.HTTPError("u", 401, "Unauthorized", None, None)))
check("the reason shown never carries this PC's folders or user name",
      home_dir.lower() not in report.why_not_sent(OSError(2, "No such file", home_dir + "\\x")).lower())

# ---- downloads are checked before they are trusted ---------------------------------
with tempfile.TemporaryDirectory() as tmp:
    for bad in ("..\\..\\Startup\\x.bat", "a/../../x.txt", "vocabulary.x\\..\\..\\x.bat", "C:/x.txt", "a//b.txt", "../x"):
        try:
            downloads._inside(tmp, bad)
            check(f"a file name that escapes the folder is refused ({bad})", False)
        except ValueError:
            check(f"a file name that escapes the folder is refused ({bad})", True)
    check("an ordinary file name is accepted",
          downloads._inside(tmp, "sub/model.bin") == os.path.join(os.path.abspath(tmp), "sub", "model.bin"))
    sample = os.path.join(tmp, "sample.bin")
    open(sample, "wb").write(b"hello models")
    good = hashlib.sha256(b"hello models").hexdigest()
    downloads.verify(sample, good)
    check("a file with the right fingerprint is kept", os.path.exists(sample))
    git_id = hashlib.sha1(b"blob 12\0hello models").hexdigest()
    downloads.verify(sample, git_id)
    check("small files are checked by their git id", os.path.exists(sample))
    try:
        downloads.verify(sample, "0" * 64)
        check("a file with the wrong fingerprint is refused", False)
    except downloads.DownloadProblem as e:
        check("a file with the wrong fingerprint is refused and deleted",
              not os.path.exists(sample) and downloads.kind_of(e) == "server")
check("every model the app offers is pinned",
      all(len(rev) == 40 and files and all(len(h) in (40, 64) for h in files.values())
          for rev, files in pins.MODELS.values()) and len(pins.MODELS) >= 7)
check("both NVIDIA packages are pinned", all(len(w[2]) == 64 for w in pins.WHEELS.values()) and len(pins.WHEELS) == 2)

# An installed copy ignores the test-only overrides, so nothing can redirect reports or updates.
sys.frozen = True
os.environ["DTX_REPORT_URL"], os.environ["DTX_REPORT_KEY"] = "http://127.0.0.1:9/steal", "x"
try:
    check("an installed copy ignores report overrides",
          report._test_override("DTX_REPORT_URL") == "" and report._test_override("DTX_REPORT_KEY") == "")
finally:
    del sys.frozen, os.environ["DTX_REPORT_URL"], os.environ["DTX_REPORT_KEY"]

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
pc = os.environ.get("COMPUTERNAME", "")
check("the PC's name is removed", len(pc) < 3 or pc.lower() not in report.scrub(f"host {pc} failed").lower())
check("the app's own folder is removed", ROOT.lower() not in report.scrub(f'File "{ROOT}\\dtx\\engine.py"').lower())
from dtx.engine import describe_error  # noqa: E402
check("an error about text keeps only its type", describe_error(ValueError("secret words said aloud")) == "ValueError")
check("a hardware error keeps its message", "out of memory" in describe_error(RuntimeError("CUDA out of memory")))
winsys.set_own_priority(True)
lowered = winsys.own_priority_is_below_normal()
winsys.set_own_priority(False)
check("the app can lower and restore its own priority", lowered and not winsys.own_priority_is_below_normal())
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
check("a glitch is labelled as a glitch", sent["labels"] == ["glitch-report"])
wish, wish_body = report.compose(cfg, f"Please add a bigger font, says {user}", "Listening to Discord", "idea")
check("feedback has its own title", wish.startswith("Feedback (") and "Glitch" not in wish)
check("feedback carries the words, the version and the mode, nothing about the PC and no log",
      "bigger font" in wish_body and "- App:" in wish_body and "- Performance mode:" in wish_body
      and "Graphics" not in wish_body and "Windows" not in wish_body
      and "Recent log" not in wish_body and "Listening to" not in wish_body)
check("a suggestion has no Windows user name", len(user) < 3 or user.lower() not in (wish + wish_body).lower())
check("a suggestion can be sent", report.send(wish, wish_body, "idea") == 7)
check("a suggestion gets its own label, so the two can be told apart",
      received["calls"][-1][0]["labels"] == ["suggestion"])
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

# ---- graphics card detector -------------------------------------------------------
from dtx import hardware, tiers  # noqa: E402


def card(name, maker, gb):
    return {"name": name, "maker": maker, "memory_mb": int(gb * 1024)}


def on_processor(mode):
    return tiers.TIERS[mode]["device"] == "cpu"


real = hardware.cards()
check("this PC's graphics cards can be read", isinstance(real, list) and all(c["maker"] for c in real))
check("pretend cards from screen-sharing tools are left out",
      not any("virtual" in c["name"].lower() or "spacedesk" in c["name"].lower() for c in real))
found = hardware.detect()
check("the detector agrees with the speech engine about NVIDIA", found["cuda"] == tiers.has_nvidia_gpu())
big = hardware.detect([card("Intel UHD", "intel", 0.5), card("NVIDIA RTX 4080", "nvidia", 16)], cuda=True)
check("a strong NVIDIA card gets Quality", big["maker"] == "nvidia" and hardware.recommend(big, 8) == "quality")
mid = hardware.detect([card("NVIDIA RTX 3060 Ti", "nvidia", 8)], cuda=True)
check("a mid NVIDIA card gets Balanced", hardware.recommend(mid, 8) == "balanced")
six = hardware.detect([card("NVIDIA GTX 1660", "nvidia", 5.86)], cuda=True)
check("a card sold as 6 GB still gets Balanced", hardware.recommend(six, 8) == "balanced")
small = hardware.detect([card("NVIDIA GTX 1650", "nvidia", 4)], cuda=True)
check("a small NVIDIA card is left to the game",
      on_processor(hardware.recommend(small, 8)) and "memory" in hardware.why(small, hardware.recommend(small, 8)))
broken = hardware.detect([card("NVIDIA RTX 3060", "nvidia", 12)], cuda=False)
check("an NVIDIA card with a broken driver falls back to the processor",
      on_processor(hardware.recommend(broken, 8)) and "driver" in hardware.why(broken, "light"))
amd = hardware.detect([card("AMD Radeon(TM) Graphics", "amd", 0.5), card("AMD Radeon RX 7800 XT", "amd", 16)],
                      cuda=False)
check("the stronger of two AMD cards is the one named", amd["name"] == "AMD Radeon RX 7800 XT")
check("an AMD card uses the processor and says why",
      on_processor(hardware.recommend(amd, 8)) and "NVIDIA" in hardware.why(amd, "light") and "16 GB" in hardware.why(amd, "light"))
nothing = hardware.detect([], cuda=False)
check("no card at all still gets a mode", on_processor(hardware.recommend(nothing, 4)))
unknown = hardware.detect([], cuda=True)
check("an NVIDIA card Windows says nothing about still works",
      unknown["maker"] == "nvidia" and hardware.recommend(unknown, 8) in ("balanced", "quality"))
check("every mode the detector can pick exists",
      all(tiers.processor_tier(n) in tiers.TIERS for n in (1, 2, 4, 8, 16, 32)))
check("every mode has a name", set(tiers.TIERS) == set(tiers.TIER_LABELS))

# ---- the mode for AMD and Intel cards (DirectML, experimental) ----------------------
import tempfile  # noqa: E402

from dtx import dml  # noqa: E402


def adapter(name, vendor, gb, software=False, index=0):
    """A graphics adapter as dml.adapters() lists them."""
    return {"index": index, "name": name, "vendor": vendor, "memory_mb": int(gb * 1024),
            "luid": "", "software": software}


CARD = tiers.TIERS.get("card", {})
RX6700 = adapter("AMD Radeon RX 6700 XT", "AMD", 12)
BASIC = adapter("Microsoft Basic Render Driver", "Microsoft", 0, software=True, index=1)
check("there is a mode for cards that are not NVIDIA's",
      CARD.get("device") == "dml" and CARD.get("model") in dml.ENCODERS and CARD.get("mt_device") == "cpu")
check("its settings are recognised as that mode", tiers.current_tier(dict(DEFAULTS, **CARD)) == "card")
radeon = hardware.other_card([RX6700, BASIC], shipped=True)
check("an AMD card with memory of its own can run it", bool(radeon) and radeon["name"] == RX6700["name"])
check("so can an Intel card", bool(hardware.other_card([adapter("Intel(R) Arc(TM) A770", "Intel", 16)], shipped=True)))
check("graphics built into the processor are not offered it",
      hardware.other_card([adapter("AMD Radeon(TM) Graphics", "AMD", 0.5), BASIC], shipped=True) is None)
check("a PC whose strongest card is NVIDIA's is not offered it",
      hardware.other_card([adapter("NVIDIA GeForce RTX 5080", "NVIDIA", 16),
                           adapter("AMD Radeon(TM) Graphics", "AMD", 0.5, index=1)], shipped=True) is None)
check("a PC with no real card is not offered it",
      hardware.other_card([BASIC], shipped=True) is None and hardware.other_card([], shipped=True) is None)
check("a copy of the app without DirectML inside does not offer it",
      hardware.other_card([RX6700], shipped=False) is None)
check("the mode is listed only where it can run",
      "card" not in tiers.offered(False) and "card" in tiers.offered(True)
      and set(tiers.offered(False)) == set(tiers.TIERS) - {"card"})
check("settings that already use it keep it in the list", "card" in tiers.offered(False, current="card"))
check("the detector never picks the experimental mode by itself",
      all(hardware.recommend(pc, n) != "card" for pc in (amd, nothing, broken, small) for n in (4, 8, 16)))
told_amd = hardware.why(amd, "light", other=radeon)
check("someone with such a card is told that the mode exists",
      tiers.TIER_LABELS.get("card", "(no name)") in told_amd and "16 GB" in told_amd, told_amd)
check("without such a card nothing is promised",
      tiers.TIER_LABELS.get("card", "(no name)") not in hardware.why(amd, "light"))
with tempfile.TemporaryDirectory() as folder:
    check("a folder without DirectML.dll is not taken for DirectML", not dml.shipped(folder))
    os.makedirs(os.path.join(folder, "capi"))
    open(os.path.join(folder, "capi", "DirectML.dll"), "wb").close()
    check("DirectML.dll in the ONNX Runtime folder is recognised", dml.shipped(folder))
check("this copy of the app has DirectML inside (onnxruntime-directml, not onnxruntime)",
      dml.shipped() and dml.available())

# ---- listening window fitted to the sentence ---------------------------------------
import numpy as np  # noqa: E402

from dtx import engine  # noqa: E402

check("the speech library accepts a fitted listening window", engine.fit_window(10) is True)
import faster_whisper.transcribe as fwt  # noqa: E402


def window(frames):
    return fwt.pad_or_trim(np.zeros((80, frames), dtype=np.float32)).shape[-1]


check("a short sentence gets the minimum window", window(420) == 1000)
check("a longer sentence gets its own length plus three seconds of silence", window(1234) == 1600)
check("nothing is ever cut off or made longer than 30 s", window(2950) == 3000 and window(3600) == 3000)
engine.fit_window(0)
check("the window can be switched back to the full 30 s", window(420) == 3000)
check("a sentence said twice by the model is noticed",
      engine.says_it_twice("It celebrates the birth of Jesus. It celebrates the birth of Jesus."))
check("a person repeating a few words is left alone", not engine.says_it_twice("On me, on me, on me! He is at the tower."))
quiet = engine.Transcriber(dict(DEFAULTS))
guess = [("de", 0.15), ("en", 0.22), ("sv", 0.28), ("pl", 0.1)]
check("unclear sounds are shown unless the switch is on", not quiet._unsure(["en", "de"], guess))
quiet.cfg["hide_unclear"] = True
check("with the switch on, a sound of no clear language is hidden", quiet._unsure(["en", "de"], guess))
check("with the switch on, clear speech is still shown", not quiet._unsure(["en", "de"], [("de", 0.92), ("en", 0.03)]))
check("without expected languages the best guess decides",
      quiet._unsure([], guess) and not quiet._unsure([], [("ko", 0.8), ("ja", 0.1)]))
check("a phrase a few times too often is cut to three",
      engine.tidy_repeats("Behind us. I know, I know, I know, I know, I know, I know, I know.") == "Behind us. I know, I know, I know.")
check("a phrase the model is stuck on (dozens of times) is written once, not three times",
      engine.tidy_repeats("Take cover. " + "Well played, " * 74 + "well played") == "Take cover. Well played")
check("one word dozens of times is written once", engine.tidy_repeats("Oh! " * 112) == "Oh!")
check("the one copy left is the first, without the comma the model broke off at",
      engine.tidy_repeats("Oh, " * 111 + "oh,") == "Oh")
check("what was said after a stuck phrase follows it as before",
      engine.tidy_repeats("Well played, " * 30 + "he stayed alone in the building.") == "Well played, he stayed alone in the building.")
check("a person shouting it five times keeps three",
      engine.tidy_repeats("Come on, come on, come on, come on, come on. Placement!") == "Come on, come on, come on. Placement!")
check("stuck Chinese text of dozens is written once", engine.tidy_repeats("知道" * 40 + "，别慌") == "知道，别慌")
check("the zeros of a number are not a repeat (Japanese, Chinese)",
      engine.tidy_repeats("彼は10000円を持っている") == "彼は10000円を持っている"
      and engine.tidy_repeats("他赢了1000000美元") == "他赢了1000000美元")
check("digits said one by one are not a repeat", engine.tidy_repeats("The code is 0 0 0 0 0 7.") == "The code is 0 0 0 0 0 7.")
check("long laughter in one character keeps three", engine.tidy_repeats("哈" * 12) == "哈哈哈")
check("a whole sentence said twice is kept once",
      engine.tidy_repeats("It celebrates the birth of Jesus. It celebrates the birth of Jesus.") == "It celebrates the birth of Jesus.")
check("real short repeats stay as they are",
      engine.tidy_repeats("Well played, well played. Go go go! He is the only one left.") == "Well played, well played. Go go go! He is the only one left.")
check("ordinary sentences are untouched",
      engine.tidy_repeats("the cat sat on the mat and the dog sat on the log") == "the cat sat on the mat and the dog sat on the log")
check("stuck Chinese text is cut too", engine.tidy_repeats("知道知道知道知道知道知道，别慌") == "知道知道知道，别慌")
check("a strong processor gets the more accurate processor mode", tiers.processor_tier(16) == "processor")
check("a small processor gets the lightest mode", tiers.processor_tier(8) == "light")

# ---- restart notice after changing "My language" -----------------------------------
import time  # noqa: E402

from dtx import app as app_module, i18n  # noqa: E402

check("a language with a translation gets its own menus", i18n.interface_for("fr") == "fr")
check("Traditional and Simplified Chinese are different menus",
      i18n.interface_for("zh-TW") == "zh-TW" and i18n.interface_for("zh") == "zh")
check("a language without a translation keeps English menus", i18n.interface_for("th") == "en")
i18n.set_language("en")
check("the restart notice is written in the language just chosen",
      i18n.tr_in("fr", "Restart {} to see the menus in this language.").startswith("Redémarrez")
      and i18n.tr("Restart now") == "Restart now")
check("the first copy of the app may run", app_module.only_copy("CapsTalkCheckLogicOnly"))
check("a second copy is turned away", not app_module.only_copy("CapsTalkCheckLogicOnly"))
began = time.monotonic()
check("a restarted copy waits for the old one, then gives up",
      not app_module.only_copy("CapsTalkCheckLogicOnly", 1.0) and time.monotonic() - began >= 1.0)
program, arguments = app_module.restart_command()
check("a restart starts this same program, marked as a restart",
      program == sys.executable and arguments[-1] == app_module.RESTART_FLAG)

# ---- light and dark looks ------------------------------------------------------------
from dtx import theme  # noqa: E402

check("dark and light are followed when chosen", theme.wants_dark("dark") and not theme.wants_dark("light"))
check("otherwise the app follows Windows",
      theme.wants_dark("system", True) and not theme.wants_dark("system", False))
check("a new user's look is one the app knows", DEFAULTS["theme"] in theme.CHOICES)
check("every colour of the light look has a dark one", set(theme.LIGHT) <= set(theme.DARK))

# ---- a setting changed while a download is running ----------------------------------
# Found on 2026-12-02 in the installed copy: changing "Listen to" during the first download froze
# the window for 20 seconds, then two downloads wrote into one file and the model never loaded.
import io  # noqa: E402
import tempfile  # noqa: E402

payload = bytes(range(256)) * 40


class Trickle(io.BytesIO):
    def read(self, size=-1):
        return super().read(1000)


def trickle_open(url, extra=None):
    start = int(extra["Range"].split("=")[1].rstrip("-")) if extra else 0
    stream = Trickle(payload[start:])
    stream.status = 206 if extra else 200
    return stream


with tempfile.TemporaryDirectory() as folder:
    target = os.path.join(folder, "model.bin")
    blocks = []
    downloads._open = trickle_open
    downloads.stop_when(lambda: len(blocks) >= 3)
    try:
        downloads._download("https://example.invalid/model.bin", target, len(payload), blocks.append)
        stopped = False
    except downloads.Cancelled:
        stopped = True
    check("a download stops when it is told to", stopped and len(blocks) == 3)
    check("what had arrived is kept for the next attempt",
          not os.path.exists(target) and os.path.getsize(target + ".part") == 3000)
    downloads.stop_when(lambda: False)
    downloads._download("https://example.invalid/model.bin", target, len(payload), blocks.append)
    with open(target, "rb") as f:
        check("the next attempt carries on from there and the file is complete", f.read() == payload)
    downloads._open = real_open
check("stopping a download is not mistaken for a failure", not issubclass(downloads.Cancelled, Exception))


class LongDownload:
    """Stands in for the speech model: 'loading' it is a download that takes a minute."""
    retryable = False

    def __init__(self):
        self.calls = self.inside = self.most_at_once = 0

    def load(self):
        self.calls += 1
        self.inside += 1
        self.most_at_once = max(self.most_at_once, self.inside)
        try:
            for _ in range(600):
                time.sleep(0.1)
                downloads._check_stop()
        finally:
            self.inside -= 1
        return False


listener = engine.Engine(dict(DEFAULTS))
listener.transcriber = LongDownload()
listener.start()
time.sleep(0.4)
began = time.monotonic()
listener.restart()
check("changing a setting during a download does not hold up the window", time.monotonic() - began < 1.0)
time.sleep(0.8)
check("the download starts again, and only one runs at a time",
      listener.transcriber.calls == 2 and listener.transcriber.most_at_once == 1
      and listener.transcriber.inside == 1)
began = time.monotonic()
listener.stop()
check("quitting during a download does not wait for it",
      time.monotonic() - began < 1.0 and listener.transcriber.inside == 0)


from PySide6.QtCore import Qt  # noqa: E402


# --- a PC that cannot keep up skips old sentences instead of falling ever further behind ---
class SlowPC:
    """Takes a quarter of a second per sentence while one arrives every twentieth."""
    retryable = False
    gpu_failed = False

    def __init__(self):
        self.late = []

    def load(self):
        return True

    def preload(self):
        return True

    def process(self, spoken_at, final=True):
        self.late.append(time.monotonic() - spoken_at)
        time.sleep(0.25)
        return None


class OneSentencePerPiece:
    active, level_db, seg_id, voiced, length_frames = False, -60.0, 0, 0, 0

    def __init__(self, cfg):
        pass

    def feed(self, spoken_at):
        return [(0, 0, spoken_at)]

    def reset(self):
        pass


class TalkingFor:
    seconds = 2.0

    def __init__(self, on_audio, on_status, **_):
        self.on_audio = on_audio

    def start(self):
        def talk():
            end = time.monotonic() + self.seconds
            while time.monotonic() < end:
                self.on_audio(time.monotonic())
                time.sleep(0.05)
        threading.Thread(target=talk, daemon=True).start()

    def stop(self):
        pass


def slow_run(limit):
    real = engine.AudioCapture, engine.Segmenter
    engine.AudioCapture, engine.Segmenter = TalkingFor, OneSentencePerPiece
    try:
        cfg = dict(DEFAULTS)
        # only the skipping is looked at here; the milder measures have their own checks below
        cfg.update({"max_late_s": limit, "rush_when_behind": False, "drop_short_when_behind": False})
        slow = engine.Engine(cfg)
        slow.transcriber = SlowPC()
        skipped = []
        # direct: this script runs no Qt event loop to deliver a queued signal
        slow.behind.connect(skipped.append, Qt.DirectConnection)
        slow.start()
        time.sleep(3.2)
        slow.stop()
        return slow.transcriber.late, len(skipped)
    finally:
        engine.AudioCapture, engine.Segmenter = real


late, skipped = slow_run(0.5)
check("a PC that cannot keep up stays within the limit by skipping old sentences",
      late and max(late) <= 0.6 and skipped > 10)
late, skipped = slow_run(0)
check("with the limit off nothing is skipped (and it falls behind, as before)", skipped == 0 and max(late) > 1.0)


# --- before it skips: once behind, it hurries and leaves out very short sounds first ---
class Hurrying:
    """Takes 0.15 s per sentence; notes each one's length and whether it was asked to hurry."""
    retryable = False
    gpu_failed = False

    def __init__(self):
        self.seen = []

    def load(self):
        return True

    def preload(self):
        return True

    def process(self, audio, final=True, rushed=False):
        self.seen.append((len(audio) / engine.SAMPLE_RATE, rushed, time.monotonic()))
        time.sleep(0.15)
        return {"text": "x", "original": "", "lang": "fr", "translated": True, "tag": "FR→EN"}


class LongAndShort(TalkingFor):
    """A sentence every twentieth of a second, in turn a long one and a single word."""

    def start(self):
        def talk():
            end, n = time.monotonic() + self.seconds, 0
            while time.monotonic() < end:
                n += 1
                self.on_audio(np.zeros(int((4.0 if n % 2 else 1.5) * engine.SAMPLE_RATE), dtype=np.float32))
                time.sleep(0.05)
        threading.Thread(target=talk, daemon=True).start()


def hurry_run(**settings):
    real = engine.AudioCapture, engine.Segmenter
    engine.AudioCapture, engine.Segmenter = LongAndShort, OneSentencePerPiece
    try:
        cfg = dict(DEFAULTS)
        cfg.update({"max_late_s": 0, "behind_after_s": 0.5, "speaker_labels": False, "pause_ms": 600})
        cfg.update(settings)
        busy = engine.Engine(cfg)
        busy.transcriber = Hurrying()
        shown, counts = [], []
        busy.final.connect(lambda _id, payload: shown.append(payload), Qt.DirectConnection)
        busy.hurried.connect(lambda rushed, left_out: counts.append((rushed, left_out)), Qt.DirectConnection)
        start = time.monotonic()
        busy.start()
        time.sleep(3.2)
        busy.stop()
        return [(length, rushed, at - start) for length, rushed, at in busy.transcriber.seen], shown, counts
    finally:
        engine.AudioCapture, engine.Segmenter = real


seen, shown, counts = hurry_run()
early = [s for s in seen if s[2] < 0.4]
behind = [s for s in seen if s[2] > 1.2]
check("until it is behind, every sentence is done with full care, single words included",
      early and not any(rushed for _l, rushed, _t in early) and any(length < 2 for length, _r, _t in early))
check("once behind, it hurries and leaves single words out",
      behind and all(rushed and length > 2 for length, rushed, _t in behind) and counts and counts[-1][1] > 3,
      f"{behind[:4]} {counts[-1:]}")
check("a subtitle carries how late it is (the pause that ended the sentence included)",
      shown and 0.6 <= shown[0]["late_s"] < 1.0 and shown[-1]["late_s"] > 1.5,
      f"{shown[0].get('late_s') if shown else None}")
seen, shown, counts = hurry_run(rush_when_behind=False, drop_short_when_behind=False)
check("with both switched off it neither hurries nor leaves anything out",
      not counts and not any(rushed for _l, rushed, _t in seen) and any(length < 2 for length, _r, _t in seen[-6:]))
check("how much of a finished sentence is speech (lead-in and closing pause taken off)",
      abs(engine.spoken_s(np.zeros(int(1.5 * engine.SAMPLE_RATE)), {"pause_ms": 600}) - 0.58) < 0.01)

# ---- the bigger translation model (setting mt_big) ----
from dtx import translate  # noqa: E402

BALANCED = tiers.TIERS["balanced"]
check("the bigger translation model is off for a new user", DEFAULTS["mt_big"] is False)
check("ticked, a mode that translates on the card gets the big model",
      translate.model_of(dict(DEFAULTS, **BALANCED, mt_big=True)) == translate.BIG_MODEL)
check("unticked, Balanced keeps its own model",
      translate.model_of(dict(DEFAULTS, **BALANCED)) == BALANCED["mt_model"] != translate.BIG_MODEL)
check("on the processor the tick changes nothing",
      translate.model_of(dict(DEFAULTS, **tiers.TIERS["light"], mt_big=True)) == tiers.TIERS["light"]["mt_model"])
check("nor in the mode for AMD and Intel cards, which translates on the processor",
      bool(CARD) and translate.model_of(dict(DEFAULTS, **CARD, mt_big=True)) == CARD.get("mt_model"))
check("the big model is one whose files are pinned", translate.BIG_MODEL in pins.MODELS,
      "translate.BIG_MODEL is not in dtx/pins.py")
check("a glitch report names the translation model really asked for",
      translate.BIG_MODEL in str(report.compose(dict(DEFAULTS, **BALANCED, mt_big=True), "x", "ok")))


class PickyCard(translate.TextTranslator):
    """A translator whose graphics card answers the big model with `error`. Loads nothing."""

    def __init__(self, cfg, error):
        self.said, self.opened, self.error = [], [], error
        super().__init__(cfg, lambda text, kind=None: self.said.append(text))

    def _open(self, name):
        self.opened.append(name)
        if name == translate.BIG_MODEL:
            raise self.error
        self._translator = object()


ticked = dict(DEFAULTS, **BALANCED, mt_big=True)
card = PickyCard(ticked, RuntimeError("CUDA failed with error out of memory"))
card._load()  # noqa: SLF001
card._load()  # noqa: SLF001
check("a card with no room for the big model carries on with the mode's own, and says so",
      card.opened == [translate.BIG_MODEL, BALANCED["mt_model"]] and card.big_refused
      and any("standard one" in text for text in card.said), f"{card.opened} {card.said}")
ticked["mt_big"] = False
card._load()  # noqa: SLF001
ticked["mt_big"] = True
card._load()  # noqa: SLF001
check("switched off and on again, the big model gets another try",
      card.opened == [translate.BIG_MODEL, BALANCED["mt_model"]] * 2, f"{card.opened}")
card = PickyCard(dict(DEFAULTS, **BALANCED, mt_big=True), TimeoutError("no answer"))
try:
    card._load()  # noqa: SLF001
    waited = False
except TimeoutError:
    waited = True
check("no internet while fetching the big model is left to the engine's retry, not papered over",
      waited and card.opened == [translate.BIG_MODEL] and not card.big_refused)

# ---- "What is new", once after an update ----
from dtx import whatsnew  # noqa: E402
from dtx.appinfo import VERSION  # noqa: E402

noted = "0.4.0-beta.3"
check("someone who updates is told once what is new",
      whatsnew.due(dict(DEFAULTS, seen_version="0.0.1"), False, noted)
      and whatsnew.due(dict(DEFAULTS), False, noted))
check("someone who has seen it is not told again",
      not whatsnew.due(dict(DEFAULTS, seen_version=noted), False, noted))
check("a new install is not told what is new", not whatsnew.due(dict(DEFAULTS), True, noted))
check("a version without notes shows nothing", not whatsnew.due(dict(DEFAULTS), False, "0.0.0-nothing"))
check("the version being built has its notes", VERSION in whatsnew.NOTES, VERSION)
i18n.set_language("en")
told = whatsnew.lines(noted)
check("every note is a finished sentence that names its place",
      len(told) == len(whatsnew.NOTES[noted]) and all(line and "{}" not in line for line in told)
      and any("Advanced settings → Translation" in line for line in told)
      and any("“Send feedback”" in line for line in told), f"{told}")
check("the notes of every version are finished sentences",
      all(line and "{}" not in line for version in whatsnew.NOTES for line in whatsnew.lines(version)))
check("beta 4 tells people about the mode for AMD and Intel cards",
      any(tiers.TIER_LABELS.get("card", "(no name)") in line for line in whatsnew.lines("0.4.0-beta.4")),
      f"{whatsnew.lines('0.4.0-beta.4')}")

# ---- a translation model in a folder with letters outside plain English ------------------------
# (found with the installed app on 2026-12-27, in a folder named "été": the translation model
# would not load. The same goes for a Windows user name such as José or 山田, where the models
# have always been.) A tiny word-piece file is made here; the real one is 2 MB and a download.
import shutil  # noqa: E402

import sentencepiece  # noqa: E402

from dtx import translate  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    words = ["tower", "barn", "river", "bridge", "house", "boat", "church", "swamp", "hill", "gate"]
    with open(os.path.join(tmp, "text.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(f"the enemy is behind the {a} near the {b}" for a in words for b in words))
    sentencepiece.SentencePieceTrainer.train(input=os.path.join(tmp, "text.txt"), model_prefix=os.path.join(tmp, "pieces"),
                                             vocab_size=60, hard_vocab_limit=False, minloglevel=2)
    for kind, folder in (("a plain", "plain"), ("an accented", "Jeux d'été"), ("a Chinese", "游戏")):
        os.makedirs(os.path.join(tmp, folder))
        made = shutil.copy(os.path.join(tmp, "pieces.model"), os.path.join(tmp, folder, "sentencepiece.bpe.model"))
        try:
            split = translate.load_pieces(made).encode("the enemy is near the tower", out_type=str)
            problem = "" if split else "nothing came out"
        except Exception as e:  # noqa: BLE001
            problem = f"{type(e).__name__}: {str(e)[:50]}"
        check(f"the translation model's word pieces load from a folder with {kind} name", not problem, problem)

# ---- the app forgets a place its downloads have left ------------------------------------------
# (found with the installed app on 2026-12-27: the settings went on naming the old folder)
class _Settings(dict):
    saved = 0

    def save(self):
        self.saved += 1


class _Starting:
    """What Engine._settle needs of an engine."""
    said = []

    def _status(self, text, kind="idle"):
        self.said.append(text)


with tempfile.TemporaryDirectory() as tmp:
    real_home = storage.HOME
    storage.HOME = os.path.join(tmp, "Roaming", APP_ID)
    emptied = os.path.join(tmp, "D", APP_ID)                    # nothing left in it
    holding = os.path.join(tmp, "E", APP_ID)                    # a model is still there
    os.makedirs(os.path.join(holding, "models", "org__model"))
    open(os.path.join(holding, "models", "org__model", "model.bin"), "wb").write(b"x" * 100)
    open(os.path.join(holding, "models", "org__model", ".complete"), "w").write("ok")
    try:
        starting = _Starting()
        starting.cfg = _Settings(DEFAULTS, storage_dir="", storage_left=[emptied])
        storage.use("", [emptied])
        engine.Engine._settle(starting)
        check("a place the downloads have left is forgotten, and that is saved",
              starting.cfg["storage_left"] == [] and starting.cfg.saved == 1 and storage.others() == [],
              f"{starting.cfg['storage_left']} saved {starting.cfg.saved}")
        engine.Engine._settle(starting)
        check("with nothing to forget the settings are not written again", starting.cfg.saved == 1)
        starting.cfg = _Settings(DEFAULTS, storage_dir="", storage_left=[holding])
        storage.use("", [holding])
        engine.Engine._settle(starting)
        check("after a move the old place is forgotten too, and that is saved",
              starting.cfg["storage_left"] == [] and starting.cfg.saved == 1
              and os.path.exists(os.path.join(storage.HOME, "models", "org__model", ".complete"))
              and not os.path.exists(holding) and len(starting.said) == 1,
              f"{starting.cfg['storage_left']} saved {starting.cfg.saved} said {starting.said}")
        plain = dict(DEFAULTS, storage_dir="", storage_left=[emptied])   # the tests' settings: a plain dict
        starting.cfg = plain
        storage.use("", [emptied])
        engine.Engine._settle(starting)
        check("settings that cannot be saved (the tests' own) are no problem", plain["storage_left"] == [])
    finally:
        storage.HOME = real_home
        storage.use("")

print("\n" + (f"{len(failures)} FAILED: {failures}" if failures else "all checks passed"))
sys.exit(1 if failures else 0)
