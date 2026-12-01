import os
import sys

# A windowed app has no console: give libraries that print progress somewhere to write.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

# Plain HTTP downloads: the newer "xet" backend hangs inside the packaged app.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

from dtx.app import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
