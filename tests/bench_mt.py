"""Compare text-translation models on FLEURS reference sentences (no audio involved).

Usage: python tests/bench_mt.py <hf-repo> [cpu|cuda] [sentences]
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from dtx.config import DEFAULTS  # noqa: E402
from dtx.translate import TextTranslator  # noqa: E402
from run_eval import SAMPLES, chrf  # noqa: E402

PAIRS = [("en", "zh"), ("en", "fr"), ("en", "es"), ("en", "de"), ("en", "ja"), ("en", "ko"),
         ("en", "ru"), ("en", "pt"), ("en", "hi"), ("en", "ar"),
         ("fr", "zh"), ("zh", "fr"), ("es", "de"), ("ja", "ko"), ("ru", "es"), ("zh", "ja")]

repo = sys.argv[1]
device = sys.argv[2] if len(sys.argv) > 2 else "cpu"
n = int(sys.argv[3]) if len(sys.argv) > 3 else 20
cfg = dict(DEFAULTS)
cfg.update({"mt_model": repo, "mt_device": device, "cpu_threads": 4})
refs = json.load(open(os.path.join(SAMPLES, "references.json"), encoding="utf-8"))
tr = TextTranslator(cfg)
tr.translate("hello there", "en", "fr")
common = sorted(set.intersection(*(set(v) for v in refs.values())), key=int)[:n]
scores, times, examples = {}, [], []
for src, tgt in PAIRS:
    vals = []
    for sid in common:
        t = time.perf_counter()
        hyp = tr.translate(refs[src][sid], src, tgt)
        times.append(time.perf_counter() - t)
        vals.append(chrf(hyp, refs[tgt][sid]))
        if sid == common[0] and tgt in ("zh", "fr", "ja"):
            examples.append(f"   {src}>{tgt}: {hyp}")
    scores[f"{src}>{tgt}"] = round(float(np.mean(vals)), 1)
from_en = [v for k, v in scores.items() if k.startswith("en>")]
other = [v for k, v in scores.items() if not k.startswith("en>")]
print(f"{repo} [{device}]  en>X {np.mean(from_en):.1f}  X>Y {np.mean(other):.1f}  "
      f"avg {np.mean(times):.2f}s  worst {np.max(times):.2f}s per sentence")
print("  ", scores)
print("\n".join(examples))
