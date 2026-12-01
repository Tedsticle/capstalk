# CapsTalk: live translated subtitles for anything you hear on your PC.
# Copyright (C) 2026 Tedsticle
#
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, either version 3 of
# the License, or (at your option) any later version. It is distributed in the hope that it will
# be useful, but WITHOUT ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
# FITNESS FOR A PARTICULAR PURPOSE. See the LICENSE file for the full text, and
# THIRD_PARTY_NOTICES.txt for the libraries and models it is built on.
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
