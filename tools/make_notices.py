"""Writes THIRD_PARTY_NOTICES.txt: every library and model the app ships or downloads, with its
licence. build.bat runs this, so the notices always match what is actually installed.

  python tools/make_notices.py

The list of libraries is worked out from requirements.txt and requirements-nodeps.txt (and
everything those need that is installed), and each licence text is copied from the library's
own installed files.
"""
import importlib.metadata as md
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "THIRD_PARTY_NOTICES.txt")
LICENCE_FILE = re.compile(r"(^|[\\/])(licen[cs]e|copying|notice|authors)[^\\/]*$", re.IGNORECASE)
RULE = "=" * 78

# Packages that do not carry their licence text in their installed files: where it is published.
LICENCE_LINKS = {
    "ctranslate2": "https://github.com/OpenNMT/CTranslate2/blob/master/LICENSE",
    "flatbuffers": "https://github.com/google/flatbuffers/blob/master/LICENSE",
    "sentencepiece": "https://github.com/google/sentencepiece/blob/master/LICENSE",
    "tokenizers": "https://github.com/huggingface/tokenizers/blob/main/LICENSE",
}

# Things that are not Python packages, or need a word of explanation.
EXTRA = """\
Python (the language runtime inside the program)
  Licence: Python Software Foundation License Version 2
  https://docs.python.org/3/license.html

Qt (through PySide6)
  Licence: GNU Lesser General Public License version 3 (LGPL-3.0). Qt is used unmodified, as
  separate library files in the program folder, which you may replace with your own build.
  Source code: https://download.qt.io/official_releases/qt/  and  https://code.qt.io/

FFmpeg libraries (inside the PyAV package)
  Licence: LGPL-2.1-or-later / GPL-2.0-or-later depending on the components built in.
  Source code: https://ffmpeg.org/  and  https://github.com/PyAV-Org/pyav-ffmpeg

DirectML (the file DirectML.dll, inside the ONNX Runtime package), by Microsoft
  Used only by the mode for AMD and Intel graphics cards. Not open source: it is passed on
  unchanged under the Microsoft Software License Terms for Microsoft DirectX Machine Learning
  (DirectML), which allow distributing it inside applications for Windows. It is not covered by
  this program's licence (see the additional permission in the README).
  https://www.nuget.org/packages/Microsoft.AI.DirectML/1.15.4/License

SPEECH AND TRANSLATION MODELS (downloaded on first use, not part of the installer)

Whisper speech models, by OpenAI. Licence: MIT. https://github.com/openai/whisper
  Converted for CTranslate2 by SYSTRAN (small, medium, large-v3) and Mobius Labs (large-v3-turbo):
  https://huggingface.co/Systran  https://huggingface.co/mobiuslabsgmbh/faster-whisper-large-v3-turbo

Whisper large-v3-turbo as ONNX files (only for the mode for AMD and Intel graphics cards), by
  OpenAI, converted by the ONNX Community. Licence: MIT.
  https://huggingface.co/onnx-community/whisper-large-v3-turbo

M2M-100 translation models, by Meta AI (Fan et al., "Beyond English-Centric Multilingual Machine
  Translation", 2020). Licence: MIT. Converted for CTranslate2 by jncraton:
  https://huggingface.co/jncraton/m2m100_418M-ct2-int8  https://huggingface.co/jncraton/m2m100_1.2B-ct2-int8

Silero VAD voice detector, by the Silero team. Licence: MIT. https://github.com/snakers4/silero-vad
  (shipped inside the faster-whisper package)

WeSpeaker ResNet34 speaker model (VoxCeleb). Licence: Creative Commons Attribution 4.0 (CC BY 4.0).
  https://github.com/wenet-e2e/wespeaker   https://creativecommons.org/licenses/by/4.0/

NVIDIA cuBLAS and cuDNN (GPU mode only)
  Not part of this program or its installer. When GPU mode is used, the app downloads NVIDIA's own
  packages (nvidia-cublas-cu12, nvidia-cudnn-cu12) from PyPI to your PC, under NVIDIA's licence
  terms: https://docs.nvidia.com/deeplearning/cudnn/latest/reference/eula.html
"""


def top_level():
    names = []
    for file in ("requirements.txt", "requirements-nodeps.txt"):
        for line in open(os.path.join(ROOT, file), encoding="utf-8"):
            line = line.split("#")[0].strip()
            if line and not line.lower().startswith("nvidia-"):  # NVIDIA files are never shipped
                names.append(re.split(r"[=<>!~\[; ]", line)[0])
    return names


def closure(names):
    """The named packages plus everything they need on this system, as {normalised name: distribution}."""
    from packaging.requirements import Requirement
    found, todo = {}, list(names)
    while todo:
        name = todo.pop()
        key = re.sub(r"[-_.]+", "-", name).lower()
        if key in found:
            continue
        try:
            dist = md.distribution(name)
        except md.PackageNotFoundError:
            continue
        found[key] = dist
        for line in dist.requires or []:
            req = Requirement(line)
            if req.marker is None or req.marker.evaluate({"extra": ""}):
                todo.append(req.name)
    return found


def is_text_name(path):
    """Not a script or a compiled script. A package ships `licenses/AUTHORS.py`; Python's compiled
    copy of it (`__pycache__/AUTHORS.cpython-312.pyc`) was taken for a licence text and put this
    PC's folder path, which such files contain, into the published notices (found 2026-12-02)."""
    return "__pycache__" not in path and not path.lower().endswith((".py", ".pyc", ".pyo", ".pyd"))


def private_details(text):
    """Things of the PC this runs on that must never be in a published file."""
    places = {os.path.expanduser("~"), ROOT, os.environ.get("COMPUTERNAME", "")}
    found = [place for place in places if place and place.lower() in text.lower()]
    if "\0" in text or "�" in text:
        found.append("characters that are not text")
    return found


def licence_name(meta):
    if meta.get("License-Expression"):
        return meta["License-Expression"]
    declared = (meta.get("License") or "").strip()
    if declared and "\n" not in declared and len(declared) < 80:
        return declared
    kinds = [c.split("::")[-1].strip() for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    return ", ".join(kinds) or "see the licence text below"


def home_page(meta):
    for line in meta.get_all("Project-URL") or []:
        label, _, url = line.partition(",")
        if label.strip().lower() in ("homepage", "source", "repository", "source code", "github"):
            return url.strip()
    return meta.get("Home-page") or ""


def main():
    dists = closure(top_level())
    parts = [
        "CapsTalk: third-party notices",
        "",
        "CapsTalk itself is free software under the GNU General Public License version 3 or later",
        "(see the LICENSE file). It is built on the work below. Each item stays under its own licence.",
        "",
        RULE, "LIBRARIES INSIDE THE PROGRAM", RULE, "",
    ]
    missing = []
    for key in sorted(dists):
        dist = dists[key]
        meta = dist.metadata
        parts.append(f"{meta['Name']} {dist.version}")
        parts.append(f"  Licence: {licence_name(meta)}")
        if home_page(meta):
            parts.append(f"  {home_page(meta)}")
        texts = []
        for f in dist.files or []:
            if LICENCE_FILE.search(str(f)) and str(f).count("/") <= 3 and is_text_name(str(f)):
                try:
                    raw = dist.locate_file(f).read_bytes()
                except OSError:
                    continue
                if b"\0" not in raw:  # a licence is text; anything with zero bytes in it is not one
                    texts.append(raw.decode("utf-8", errors="replace").strip())
        if not texts and key in LICENCE_LINKS:
            parts.append(f"  Licence text: {LICENCE_LINKS[key]}")
        elif not texts:
            missing.append(meta["Name"])
        for text in dict.fromkeys(texts):
            parts += ["", *("    " + line for line in text.splitlines())]
        parts += ["", "-" * 78, ""]
    parts += [RULE, "OTHER COMPONENTS", RULE, "", EXTRA]
    text = "\n".join(parts).rstrip() + "\n"
    leaked = private_details(text)
    if leaked:
        print("NOT WRITTEN: the notices would contain", "; ".join(leaked))
        return 1
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{len(dists)} libraries written to {os.path.basename(OUT)} "
          f"({os.path.getsize(OUT) // 1024} KB)")
    if missing:
        print("no licence text found inside the package for:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    sys.exit(main())
