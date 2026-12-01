"""Called by build.bat: turns report_key.txt into dtx/_report_key.py for the build.

report_key.txt holds the GitHub key that lets "Report a glitch" create an issue.
Both files are ignored by git, so the key never reaches the repository; it only
travels inside builds. With no report_key.txt the build still works and the
button offers "Copy report" instead of sending.

The key must be a fine-grained token limited to this one repository with only
"Issues: read and write", because anyone determined can dig it out of a build.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dtx import report  # noqa: E402

source = os.path.join(ROOT, "report_key.txt")
target = os.path.join(ROOT, "dtx", "_report_key.py")
token = open(source, encoding="utf-8").read().strip() if os.path.exists(source) else ""
with open(target, "w", encoding="utf-8") as f:
    f.write('"""Written by tools/pack_report_key.py for a build. Not in the repository."""\n')
    f.write(f'KEY = "{report.pack_key(token) if token else ""}"\n')
print("report key:", "included" if token else "none (the button will offer Copy report only)")
