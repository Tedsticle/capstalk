"""CapsTalk."""
import os

# The maths library under the speech and translation models keeps its worker threads spinning
# for 200 ms after every piece of work, in case more comes. Between sentences that is processor
# time taken from the game for nothing: 1 ms does the same work (measured 2026-12-03: the same
# speed and text; 5% less processor time in Light mode, a third less where the work comes in
# short bursts). It has to be set before the library is first loaded.
os.environ.setdefault("KMP_BLOCKTIME", "1")
