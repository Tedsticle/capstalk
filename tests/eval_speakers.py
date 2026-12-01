"""Check the voice grouping: do two halves of one clip match, and do different people differ?

Each FLEURS clip is one person. Halves of the same clip must land on the same
speaker; clips in different languages are certainly different people.
"""
import json
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from dtx.speakers import SpeakerTracker  # noqa: E402
from run_eval import SAMPLES, load_wav  # noqa: E402

manifest = json.load(open(os.path.join(SAMPLES, "manifest.json"), encoding="utf-8"))
tracker = SpeakerTracker()
halves = []
for m in manifest:
    a = load_wav(os.path.join(SAMPLES, m["file"]))
    if len(a) < 6 * 16000:
        continue
    mid = len(a) // 2
    halves.append((m["lang"], m["file"], tracker.embed(a[:mid]), tracker.embed(a[mid:]), a[:mid], a[mid:]))
same = [float(h[2] @ h[3]) for h in halves]
diff = [float(a[2] @ b[3]) for a in halves for b in halves if a[0] != b[0]]
print(f"clips {len(halves)}  same-voice similarity: mean {np.mean(same):.2f} min {np.min(same):.2f} "
      f"5th pct {np.percentile(same, 5):.2f}")
print(f"different-voice similarity: mean {np.mean(diff):.2f} 95th pct {np.percentile(diff, 95):.2f} "
      f"99th {np.percentile(diff, 99):.2f} max {np.max(diff):.2f}")
for th in (0.3, 0.35, 0.4, 0.45, 0.5, 0.55):
    miss = np.mean(np.array(same) < th)
    false = np.mean(np.array(diff) >= th)
    print(f"  threshold {th:.2f}: same voice split {100 * miss:.1f}%   different voices merged {100 * false:.2f}%")

# Simulated conversations: N people (one clip each, from different languages), halves in random order.
rng = random.Random(1)
for n in (2, 3, 4, 6):
    correct = total = extra = 0
    for _ in range(40):
        langs = rng.sample(sorted({h[0] for h in halves}), n)
        people = [rng.choice([h for h in halves if h[0] == lang]) for lang in langs]
        turns = [(i, part) for i, p in enumerate(people) for part in (p[4], p[5])]
        rng.shuffle(turns)
        tracker.reset()
        seen = {}
        for person, audio in turns:
            label = tracker.identify(audio)
            if person in seen:
                total += 1
                correct += label == seen[person]
            else:
                seen[person] = label
        extra += len(tracker._centroids) - n
    print(f"{n} speakers: second sentence given the same label {100 * correct / total:.0f}% of the time; "
          f"extra speakers invented per conversation {extra / 40:.2f}")
