"""Debug helper: run individual clips through each stage and print what happens."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from dtx.config import DEFAULTS  # noqa: E402
from dtx.engine import Segmenter, Transcriber  # noqa: E402
from run_eval import SAMPLES, load_wav  # noqa: E402

lang = sys.argv[1]
cfg = dict(DEFAULTS)
cfg.update({"hints": "", "languages": sys.argv[2] if len(sys.argv) > 2 else ""})
tr = Transcriber(cfg, lambda text, kind=None: print(text))
tr.load()
manifest = json.load(open(os.path.join(SAMPLES, "manifest.json"), encoding="utf-8"))
for m in [m for m in manifest if m["lang"] == lang][:int(sys.argv[3]) if len(sys.argv) > 3 else 12]:
    a = load_wav(os.path.join(SAMPLES, m["file"]))
    rms = 20 * np.log10(max(float(np.sqrt(np.mean(a * a))), 1e-9))
    seg = Segmenter(cfg)
    pieces = seg.feed(np.concatenate([np.zeros(16000, np.float32), a, np.zeros(32000, np.float32)]))
    lang_d, prob, _ = tr.model.detect_language(a)
    raw, info = tr.model.transcribe(a, language=lang, vad_filter=False, without_timestamps=True,
                                    condition_on_previous_text=False)
    raw = [(round(s.avg_logprob, 2), round(s.no_speech_prob, 2), s.text[:50]) for s in raw]
    out = [tr.process(p[2]) if p[2] is not None else "short" for p in pieces]
    print(f"{m['file']} {len(a) / 16000:.1f}s rms {rms:.0f}dB peak {np.abs(a).max():.2f} | segs {len(pieces)} "
          f"| detect {lang_d} {prob:.2f} | raw {raw} | out {[o['text'][:40] if isinstance(o, dict) else o for o in out]}")
