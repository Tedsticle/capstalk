"""Evaluation harness: feeds recorded speech through the real pipeline and scores it.

Clips from several languages are stitched into one "conversation" with pauses,
pushed through the same Segmenter + Transcriber the app uses, and compared with
reference text. No speakers, no Discord, faster than real time.

Examples:
  python tests/run_eval.py                         # everything -> English
  python tests/run_eval.py --my zh --only en,fr    # English/French -> Chinese
  python tests/run_eval.py --model small --device cpu --langs en,fr,zh
"""
import argparse
import json
import os
import random
import subprocess
import sys
import time
import unicodedata
from collections import Counter, defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
SAMPLES = os.path.join(HERE, "samples")
RESULTS = os.path.join(HERE, "results")

from dtx.audio_capture import SAMPLE_RATE  # noqa: E402
from dtx.config import DEFAULTS  # noqa: E402
from dtx.engine import Segmenter, Transcriber  # noqa: E402


def load_wav(path):
    """Minimal WAV reader (16-bit PCM or 32-bit float), resampled to 16 kHz mono."""
    import struct
    data = open(path, "rb").read()
    pos, fmt, audio = 12, None, None
    while pos + 8 <= len(data):
        tag, size = data[pos:pos + 4], struct.unpack("<I", data[pos + 4:pos + 8])[0]
        body = data[pos + 8:pos + 8 + size]
        if tag == b"fmt ":
            fmt = struct.unpack("<HHIIHH", body[:16])
        elif tag == b"data":
            kind, channels, rate, bits = fmt[0], fmt[1], fmt[2], fmt[5]
            if kind == 3 and bits == 32:
                audio = np.frombuffer(body[:len(body) // 4 * 4], dtype=np.float32)
            elif bits == 16:
                audio = np.frombuffer(body[:len(body) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768
            else:
                raise ValueError(f"unsupported wav format in {path}")
            break
        pos += 8 + size + (size & 1)
    if channels > 1:
        audio = audio.reshape(-1, channels).mean(axis=1)
    if rate != SAMPLE_RATE:
        n = int(len(audio) * SAMPLE_RATE / rate)
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio)
    return audio.astype(np.float32)


def normalize(text):
    text = unicodedata.normalize("NFKC", text).lower()
    text = "".join(" " if unicodedata.category(ch)[0] in "PS" else ch for ch in text)
    return " ".join(text.split())


def chrf(hyp, ref, max_n=6, beta=2.0):
    """Character n-gram F-score (0-100). Works for any script; higher is better."""
    hyp, ref = normalize(hyp).replace(" ", ""), normalize(ref).replace(" ", "")
    if not hyp or not ref:
        return 0.0
    scores = []
    for n in range(1, max_n + 1):
        h = Counter(hyp[i:i + n] for i in range(len(hyp) - n + 1))
        r = Counter(ref[i:i + n] for i in range(len(ref) - n + 1))
        if not h or not r:
            continue
        overlap = sum((h & r).values())
        p, rc = overlap / sum(h.values()), overlap / sum(r.values())
        scores.append(0.0 if p + rc == 0 else (1 + beta ** 2) * p * rc / (beta ** 2 * p + rc))
    return 100 * sum(scores) / len(scores) if scores else 0.0


def wer(hyp, ref):
    h, r = normalize(hyp).split(), normalize(ref).split()
    if not r:
        return 0.0
    d = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        prev, d[0] = d[0], i
        for j, hw in enumerate(h, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (rw != hw))
    return 100 * d[len(h)] / len(r)


def vram_used():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=10).stdout
        return int(out.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--my", default="en", help="language to translate into")
    ap.add_argument("--langs", default=None, help="expected languages setting ('' = any)")
    ap.add_argument("--only", default="", help="only use clips in these languages")
    ap.add_argument("--limit", type=int, default=0, help="max clips per language")
    ap.add_argument("--model", default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--set", action="append", default=[], help="override any setting: key=value (JSON)")
    ap.add_argument("--name", default="", help="name for the results file")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--transcribe", action="store_true", help="no translation: score text in the spoken language")
    args = ap.parse_args()

    cfg = dict(DEFAULTS)
    cfg.update({"my_language": args.my, "hints": "", "show_original": False,
                "show_same_language": True, "translate": True})
    manifest = json.load(open(os.path.join(SAMPLES, "manifest.json"), encoding="utf-8"))
    refs = json.load(open(os.path.join(SAMPLES, "references.json"), encoding="utf-8"))
    only = [s.strip() for s in args.only.split(",") if s.strip()]
    clips, per = [], defaultdict(int)
    for m in manifest:
        if only and m["lang"] not in only:
            continue
        if m.get("extra") and not only:
            continue  # added for one question (fetch_samples.py --add): not part of the standard set
        if args.limit and per[m["lang"]] >= args.limit:
            continue
        if not args.transcribe and m["id"] not in refs.get(args.my, {}):
            continue
        per[m["lang"]] += 1
        clips.append(m)
    cfg["languages"] = ", ".join(sorted(per)) if args.langs is None else args.langs
    if args.transcribe:
        cfg["translate"] = False
    if args.model:
        cfg["model"] = args.model
    if args.device:
        cfg["device"] = args.device
    for item in args.set:
        key, value = item.split("=", 1)
        try:
            cfg[key] = json.loads(value)
        except ValueError:
            cfg[key] = value

    random.Random(0).shuffle(clips)
    gap = np.zeros(int(1.2 * SAMPLE_RATE), dtype=np.float32)
    stream, spans, pos = [gap], [], len(gap)
    for c in clips:
        audio = load_wav(os.path.join(SAMPLES, c["file"]))
        spans.append((pos, pos + len(audio)))
        stream += [audio, gap]
        pos += len(audio) + len(gap)
    stream = np.concatenate(stream)
    audio_s = sum(e - s for s, e in spans) / SAMPLE_RATE

    statuses = []
    vram_before = vram_used()
    tr = Transcriber(cfg, lambda text, kind=None: statuses.append(text))
    if not tr.load():
        print("model failed to load:", statuses[-1])
        return 1
    tr.preload()  # load the text translator outside the timing
    vram_after = vram_used()
    seg = Segmenter(cfg)
    outputs = defaultdict(list)
    proc = psutil_proc()
    cpu0, work_s, n_segs, worst = cpu_seconds(proc), 0.0, 0, 0.0
    step = SAMPLE_RATE // 5
    for i in range(0, len(stream), step):
        for _id, start, audio in seg.feed(stream[i:i + step]):
            if audio is None:
                continue
            t = time.perf_counter()
            # --set test_rushed=true: every sentence the way the app does it when it is behind
            result = tr.process(audio, final=True, rushed=bool(cfg.get("test_rushed")))
            took = time.perf_counter() - t
            work_s += took
            worst = max(worst, took)
            n_segs += 1
            if result:
                mid = start + len(audio) // 2
                idx = min(range(len(spans)), key=lambda k: abs((spans[k][0] + spans[k][1]) // 2 - mid))
                outputs[idx].append((len(audio), result))
    cpu_used = cpu_seconds(proc) - cpu0

    rows, by_lang = [], defaultdict(list)
    for idx, c in enumerate(clips):
        parts = outputs.get(idx, [])
        hyp = " ".join(r["text"] for _n, r in parts)
        detected = max(parts, key=lambda p: p[0])[1]["lang"] if parts else ""
        ref = c["text"] if args.transcribe else refs[args.my][c["id"]]
        row = {"lang": c["lang"], "id": c["id"], "detected": detected, "hyp": hyp, "ref": ref,
               "chrf": round(chrf(hyp, ref), 1), "segments": len(parts)}
        if c["lang"] == args.my and args.my not in ("zh", "ja", "ko", "th"):
            row["wer"] = round(wer(hyp, ref), 1)
        rows.append(row)
        by_lang[c["lang"]].append(row)

    print(f"\nmodel={cfg['model']} device={'cpu' if tr.on_cpu else 'gpu'} into={args.my} "
          f"expected='{cfg['languages']}'")
    print(f"{'lang':5}{'clips':>6}{'lang-ID':>9}{'chrF':>7}{'WER':>7}{'missed':>8}")
    for lang in sorted(by_lang):
        rs = by_lang[lang]
        acc = 100 * sum(r["detected"] == lang for r in rs) / len(rs)
        wers = [r["wer"] for r in rs if "wer" in r]
        print(f"{lang:5}{len(rs):>6}{acc:>8.0f}%{np.mean([r['chrf'] for r in rs]):>7.1f}"
              f"{(f'{np.mean(wers):.1f}' if wers else '-'):>7}{sum(not r['hyp'] for r in rs):>8}")
    foreign = [r["chrf"] for r in rows if r["lang"] != args.my]
    summary = {
        "model": cfg["model"], "device": "cpu" if tr.on_cpu else "gpu", "into": args.my,
        "expected": cfg["languages"], "clips": len(rows), "audio_s": round(audio_s, 1),
        "lang_id_acc": round(100 * sum(r["detected"] == r["lang"] for r in rows) / len(rows), 1),
        "chrf_translated": round(float(np.mean(foreign)), 1) if foreign else None,
        "chrf_all": round(float(np.mean([r["chrf"] for r in rows])), 1),
        "work_s_per_audio_min": round(60 * work_s / audio_s, 1),
        "avg_s_per_sentence": round(work_s / max(1, n_segs), 2),
        "worst_s_per_sentence": round(worst, 2),
        "cpu_s_per_audio_min": round(60 * cpu_used / audio_s, 1),
        "vram_mb": (vram_after - vram_before) if vram_before is not None and not tr.on_cpu else 0,
        "tidied": tr.tidied, "unsure": tr.unsure,
    }
    print(json.dumps(summary))
    os.makedirs(RESULTS, exist_ok=True)
    name = args.name or f"{cfg['model']}_{summary['device']}_{args.my}"
    with open(os.path.join(RESULTS, name + ".json"), "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "settings": cfg, "rows": rows}, f, ensure_ascii=False, indent=1)
    if not args.quiet:
        worst_rows = sorted(rows, key=lambda r: r["chrf"])[:6]
        print("\nlowest-scoring clips:")
        for r in worst_rows:
            print(f"  [{r['lang']}→{r['detected'] or '?'}] chrF {r['chrf']}\n     got: {r['hyp']}\n     ref: {r['ref']}")
    return 0


def psutil_proc():
    import psutil
    return psutil.Process()


def cpu_seconds(proc):
    t = proc.cpu_times()
    return t.user + t.system


if __name__ == "__main__":
    sys.exit(main())
