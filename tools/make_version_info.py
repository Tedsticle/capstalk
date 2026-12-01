"""Called by build.bat: writes the "Details" Windows shows for the program and the installer
(product name, version, publisher, description), taken from dtx/appinfo.py.

An exe with these fields blank looks anonymous, both to people checking its Properties and to
antivirus heuristics.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dtx.appinfo import APP_ID, APP_NAME, PUBLISHER, REPO, VERSION  # noqa: E402

numbers = [int(n) for n in re.findall(r"\d+", VERSION)][:4]
numbers += [0] * (4 - len(numbers))  # 0.4.0-beta.1 -> 0.4.0.1
TEMPLATE = """\
VSVersionInfo(
  ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', '{publisher}'),
      StringStruct('FileDescription', '{description}'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', '{internal}'),
      StringStruct('LegalCopyright', 'Copyright (C) 2026 {publisher}. Free software under the GNU GPL version 3 or later.'),
      StringStruct('OriginalFilename', '{internal}.exe'),
      StringStruct('ProductName', '{product}'),
      StringStruct('ProductVersion', '{version}'),
      StringStruct('Comments', 'https://github.com/{repo}')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""
os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
for name, internal, description in (
        ("version_app.txt", APP_ID, f"{APP_NAME}: live translated subtitles"),
        ("version_setup.txt", APP_ID + "Setup", f"{APP_NAME} installer")):
    with open(os.path.join(ROOT, "build", name), "w", encoding="utf-8") as f:
        f.write(TEMPLATE.format(numbers=tuple(numbers), publisher=PUBLISHER, description=description,
                                version=VERSION, internal=internal, product=APP_NAME, repo=REPO))
print("version details written for", APP_NAME, VERSION)
