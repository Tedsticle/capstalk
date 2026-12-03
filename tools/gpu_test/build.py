"""Packs the graphics-card test (run.py) into a zip that runs by itself on a tester's PC.

  .venv-dml\\Scripts\\python.exe tools\\gpu_test\\build.py

Makes dist\\gpu_test\\CapsTalkGpuTest\\ (the program, two launchers, a read-me, the licences) and
dist\\gpu_test\\CapsTalkGpuTest.zip. It needs the second environment (.venv-dml: the same libraries
as the app, with onnxruntime-directml in place of onnxruntime, plus psutil and pyinstaller; how to
make it is written in tools\\gpu_test\\requirements.txt) and the test recordings
(tests\\fetch_samples.py, and --add cs).

What must never be inside: the key of "Report a glitch" (the kit sends nothing anywhere), and
anything about the PC that builds it. Both are checked here, and the build stops if one is found.
"""
import importlib.metadata as md
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
NAME = "CapsTalkGpuTest"
WORK = os.path.join(ROOT, "build", "gpu_test")
DIST = os.path.join(ROOT, "dist", "gpu_test")
KIT = os.path.join(DIST, NAME)
CLIPS_PER_LANGUAGE = 4
CRLF = "\r\n"

LAUNCHER = """@echo off
title CapsTalk graphics-card test
cd /d "%~dp0"
if not exist "{exe}" (
  echo Please extract the whole zip into a folder first: right-click the zip, "Extract All".
  echo Veuillez d'abord extraire tout le zip dans un dossier : clic droit, "Extraire tout".
  pause
  exit /b 1
)
"{exe}" {arguments}
"""

EXTRA_NOTICES = """\
==============================================================================
ADDED FOR THE GRAPHICS-CARD TEST (this kit only; not part of the CapsTalk installer)
==============================================================================

Test recordings (the folder gpu_test_samples): from FLEURS, by Google Research (Conneau et al.,
  "FLEURS: Few-shot Learning Evaluation of Universal Representations of Speech", 2022).
  Licence: Creative Commons Attribution 4.0 (CC BY 4.0). Converted to 16 kHz WAV, otherwise unchanged.
  https://huggingface.co/datasets/google/fleurs   https://creativecommons.org/licenses/by/4.0/

Whisper large-v3-turbo as ONNX files (downloaded by the test, not inside this kit), by OpenAI,
  converted by the ONNX Community. Licence: MIT.
  https://huggingface.co/onnx-community/whisper-large-v3-turbo

DirectML (DirectML.dll, inside the ONNX Runtime package), by Microsoft. Not open source:
  redistributed unchanged under the Microsoft DirectML licence terms.
  https://www.nuget.org/packages/Microsoft.AI.DirectML/

"""


def samples():
    """The clips the test uses, with their texts, into build\\gpu_test\\samples."""
    import run
    source = os.path.join(ROOT, "tests", "samples")
    target = os.path.join(WORK, "samples")
    shutil.rmtree(target, ignore_errors=True)
    os.makedirs(target)
    with open(os.path.join(source, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    with open(os.path.join(source, "references.json"), encoding="utf-8") as f:
        refs = json.load(f)
    chosen = []
    for lang in run.LANGS:
        mine = [m for m in manifest if m["lang"] == lang][:CLIPS_PER_LANGUAGE]
        if len(mine) < CLIPS_PER_LANGUAGE:
            sys.exit(f"STOP: only {len(mine)} test recordings for '{lang}' (tests\\fetch_samples.py --add {lang})")
        chosen += mine
    ids = {m["id"] for m in chosen}
    for m in chosen:
        os.makedirs(os.path.dirname(os.path.join(target, m["file"])), exist_ok=True)
        shutil.copyfile(os.path.join(source, m["file"]), os.path.join(target, m["file"]))
    with open(os.path.join(target, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump([{k: m[k] for k in ("lang", "id", "file", "text")} for m in chosen], f, ensure_ascii=False)
    with open(os.path.join(target, "references.json"), "w", encoding="utf-8") as f:
        json.dump({lang: {i: t for i, t in texts.items() if i in ids} for lang, texts in refs.items()},
                  f, ensure_ascii=False)
    return target, len(chosen)


def licence_of(package):
    """The licence text a package carries in its installed files."""
    try:
        dist = md.distribution(package)
    except md.PackageNotFoundError:
        return ""
    for file in dist.files or []:
        name = str(file).replace("\\", "/").rsplit("/", 1)[-1].lower()
        if name.startswith(("license", "licence", "copying")) and not name.endswith((".py", ".pyc")):
            try:
                text = dist.locate_file(file).read_text(encoding="utf-8", errors="strict")
            except (OSError, UnicodeDecodeError):
                continue
            return f"{package} {dist.version}\n\n{text.strip()}\n"
    return f"{package} {dist.version}: see https://pypi.org/project/{package}/\n"


def build():
    target, count = samples()
    print(f"{count} test recordings prepared")
    command = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--console", "--name", NAME,
        "--icon", os.path.join(ROOT, "icon.ico"), "--noupx",
        "--distpath", DIST, "--workpath", os.path.join(WORK, "work"), "--specpath", WORK,
        "--paths", ROOT, "--paths", os.path.join(ROOT, "tests"), "--paths", HERE,
        "--collect-all", "faster_whisper", "--collect-all", "ctranslate2", "--collect-all", "onnxruntime",
        "--collect-all", "sentencepiece", "--collect-data", "opencc",
        "--add-data", f"{target};gpu_test_samples",
        "--add-data", f"{os.path.join(ROOT, 'dtx', 'locales')};dtx/locales",
        "--hidden-import", "run_eval", "--hidden-import", "meter",
        # the kit reports nothing by itself and shows no window
        "--exclude-module", "dtx._report_key", "--exclude-module", "dtx.report",
        "--exclude-module", "dtx.report_dialog", "--exclude-module", "dtx.app",
        "--exclude-module", "nvidia", "--exclude-module", "hf_xet", "--exclude-module", "tkinter",
        "--exclude-module", "pytest",
        os.path.join(HERE, "run.py"),
    ]
    subprocess.run(command, check=True, cwd=ROOT)


def finish():
    exe = NAME + ".exe"
    for file, arguments in (("1 - Test (close your games first).bat", ""),
                            ("2 - Test while playing.bat", "--playing")):
        with open(os.path.join(KIT, file), "w", encoding="ascii", newline="") as f:
            f.write(LAUNCHER.format(exe=exe, arguments=arguments).replace("\n", CRLF))
    with open(os.path.join(HERE, "README-kit.txt"), encoding="utf-8") as f:
        text = f.read()
    with open(os.path.join(KIT, "READ ME - LISEZ-MOI.txt"), "w", encoding="utf-8-sig", newline="") as f:
        f.write(text.replace("\r\n", "\n").replace("\n", CRLF))
    shutil.copyfile(os.path.join(ROOT, "LICENSE"), os.path.join(KIT, "LICENSE.txt"))
    with open(os.path.join(ROOT, "THIRD_PARTY_NOTICES.txt"), encoding="utf-8") as f:
        notices = f.read()
    notices += "\n" + EXTRA_NOTICES + "\n".join(licence_of(p) for p in ("onnxruntime-directml", "psutil"))
    with open(os.path.join(KIT, "THIRD_PARTY_NOTICES.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(notices)


def no_key():
    """The key of "Report a glitch" must not be in the kit: not as a module, not as text."""
    from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader
    archive = CArchiveReader(os.path.join(KIT, NAME + ".exe"))
    names = set(archive.toc)
    for entry in list(archive.toc):
        if entry.lower().endswith(".pyz"):
            path = os.path.join(WORK, "embedded.pyz")
            with open(path, "wb") as f:
                f.write(archive.extract(entry))
            names |= set(ZlibArchiveReader(path).toc)
    bad = sorted(n for n in names if "report_key" in n or n in ("dtx.report", "dtx.report_dialog"))
    key_file = os.path.join(ROOT, "report_key.txt")
    key = b""
    if os.path.exists(key_file):
        with open(key_file, "rb") as f:
            key = f.read().strip()
    if len(key) >= 20:
        for folder, _dirs, files in os.walk(KIT):
            for file in files:
                with open(os.path.join(folder, file), "rb") as f:
                    if key in f.read():
                        bad.append(os.path.relpath(os.path.join(folder, file), KIT))
    if bad:
        sys.exit("STOP: the report key or its module is inside the kit: " + ", ".join(bad))
    print(f'no "Report a glitch" key inside ({len(names)} packed modules and every file looked at)')


def main():
    os.makedirs(WORK, exist_ok=True)
    shutil.rmtree(KIT, ignore_errors=True)
    build()
    finish()
    no_key()
    subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_private.py"), KIT], check=True, cwd=ROOT)
    archive = shutil.make_archive(os.path.join(DIST, NAME), "zip", DIST, NAME)
    print(f"Kit ready: {os.path.relpath(archive, ROOT)} ({os.path.getsize(archive) >> 20} MB)")


if __name__ == "__main__":
    main()
