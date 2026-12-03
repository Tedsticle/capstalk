"""Records the exact published version and SHA-256 fingerprints of everything the app downloads,
into dtx/pins.py. The app refuses a download that does not match.

  python tools/update_pins.py

Run it only when deliberately moving to a newer model or NVIDIA library version, then read the
diff of dtx/pins.py before committing: every changed line is a file users will be given.
"""
import json
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dtx.dml import ENCODERS  # noqa: E402
from dtx.engine import WHISPER_REPOS  # noqa: E402
from dtx.gpu_runtime import PACKAGES  # noqa: E402
from dtx.speakers import MODEL_REPO  # noqa: E402
from dtx.tiers import TIERS  # noqa: E402


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "pin-lookup"})
    return json.load(urllib.request.urlopen(request, timeout=60))


def main():
    repos = sorted(set(WHISPER_REPOS.values()) | {t["mt_model"] for t in TIERS.values()} | {MODEL_REPO}
                   | {repo for repo, _file in ENCODERS.values()})
    # Repositories of which the app takes single files (they hold dozens of other variants).
    wanted = {repo: file for repo, file in ENCODERS.values()}
    models = {}
    for repo in repos:
        revision = get(f"https://huggingface.co/api/models/{repo}")["sha"]
        tree = get(f"https://huggingface.co/api/models/{repo}/tree/{revision}?recursive=true")
        # Large files carry a SHA-256; small text files are identified by their git id.
        models[repo] = (revision, {f["path"]: (f.get("lfs") or {}).get("oid") or f["oid"]
                                   for f in tree if f.get("type") == "file"
                                   and (repo not in wanted or f["path"] == wanted[repo])})
        print(repo, revision[:10], len(models[repo][1]), "files")
    wheels = {}
    for package, version in PACKAGES.items():
        meta = get(f"https://pypi.org/pypi/{package}/{version}/json")
        wheel = next(f for f in meta["urls"] if f["filename"].endswith("win_amd64.whl"))
        wheels[package] = (version, wheel["filename"], wheel["digests"]["sha256"])
        print(package, version, wheel["filename"])
    with open(os.path.join(ROOT, "dtx", "pins.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write('"""Exact versions and SHA-256 fingerprints of everything the app downloads.\n\n'
                "Written by tools/update_pins.py. A download that does not match is thrown away, so a\n"
                "damaged, swapped or tampered file never gets loaded.\n"
                '"""\n\n'
                "# model repository -> (revision, {file: sha256, or git id for small text files})\n"
                "MODELS = {\n")
        for repo, (revision, files) in models.items():
            f.write(f'    "{repo}": ("{revision}", {{\n')
            for path, digest in sorted(files.items()):
                f.write(f'        "{path}": "{digest}",\n')
            f.write("    }),\n")
        f.write("}\n\n# NVIDIA package -> (version, wheel file, sha256)\nWHEELS = {\n")
        for package, (version, filename, digest) in wheels.items():
            f.write(f'    "{package}": ("{version}", "{filename}",\n        "{digest}"),\n')
        f.write("}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
