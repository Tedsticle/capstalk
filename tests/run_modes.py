"""Runs tests/run_eval.py once per performance mode, with exactly the settings the app uses in that mode.

  python tests/run_modes.py --my fr --only cs                 all four modes, Czech speech into French
  python tests/run_modes.py quality,balanced --my cs --only fr --tag fr2cs
  python tests/run_modes.py light --my fr --only cs --set pivot=true

Everything after the optional list of modes is handed to run_eval.py. Results are named
<mode>_<tag>.json (tag: --tag, or "<only>2<my>").
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from dtx.tiers import TIERS  # noqa: E402


def main():
    args = sys.argv[1:]
    modes = list(TIERS)
    if args and not args[0].startswith("-"):
        modes = args.pop(0).split(",")
    tag = ""
    if "--tag" in args:
        at = args.index("--tag")
        tag = args[at + 1]
        del args[at:at + 2]
    if not tag:
        value = lambda flag, default: args[args.index(flag) + 1] if flag in args else default  # noqa: E731
        tag = f"{value('--only', 'all').replace(',', '+')}2{value('--my', 'en')}"
    for mode in modes:
        settings = []
        for key, val in TIERS[mode].items():
            settings += ["--set", f"{key}={json.dumps(val)}"]
        print(f"\n===== {mode} =====", flush=True)
        subprocess.run([sys.executable, os.path.join(HERE, "run_eval.py"), *settings, *args,
                        "--name", f"{mode}_{tag}", "--quiet"], check=False)


if __name__ == "__main__":
    main()
