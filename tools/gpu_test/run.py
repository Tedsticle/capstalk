"""CapsTalk graphics-card test: a self-running check for a PC without an NVIDIA card.

It answers, on the tester's own PC and without anyone having to watch it:
  * can the graphics card (AMD, Intel) run the speech model through DirectML, and how fast;
  * how accurate and how heavy is that, next to the "Light" mode the app uses on such a PC today;
  * with people talking, how long after a sentence would its subtitle appear, and how many
    sentences would have to be skipped (also while a game is running: --playing).

It plays nothing and records nothing: the "speech" is test recordings read from files (FLEURS,
CC BY 4.0). It writes one text file with the results, which the tester sends back.

  python tools/gpu_test/run.py                 the whole test (about 10 minutes after the downloads)
  python tools/gpu_test/run.py --playing       the same sentences in real time while a game runs
  python tools/gpu_test/run.py --quick         a short version, for trying the kit itself

Each step runs in a process of its own, so a graphics driver that crashes takes one step with it
and not the whole test. The packaged kit (tools/gpu_test/build.bat) is this file as a program.
"""
import argparse
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time

KIT_VERSION = 1
FROZEN = getattr(sys, "frozen", False)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = sys._MEIPASS if FROZEN else os.path.dirname(os.path.dirname(HERE))  # noqa: SLF001
OUT_DIR = os.path.dirname(sys.executable) if FROZEN else os.path.join(ROOT, "dist", "gpu test results")
for extra in (ROOT, os.path.join(ROOT, "tests"), HERE):
    if extra not in sys.path:
        sys.path.insert(0, extra)
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

SAMPLES = os.path.join(ROOT, "gpu_test_samples") if FROZEN else os.path.join(ROOT, "tests", "samples")
LANGS = ["en", "fr", "cs", "de", "es", "ru"]
MAX_LATE_S = 8          # as in the app: a sentence it only gets to later than this is skipped
TOO_SLOW_S = 4.0        # a card that needs longer than this for one sentence is no use for this model
COUNTDOWN_S = 180       # --playing: time to get into the game before the test begins
# The model's writing half as a file for the graphics card: only timed here (step "writer"), to
# learn whether moving that half off the processor as well would be worth building.
WRITER = ("onnx-community/whisper-large-v3-turbo", "360ebcde2559d60bb474678be3c1de9ef347d01a",
          "onnx/decoder_model_fp16.onnx", 344003183,
          "56026785e9d0ae5c93e76c5d5ac9560e0568051ff664fb56c3a9eb32745bd6c5")


def configs():
    from dtx.tiers import TIERS
    light = dict(TIERS["light"])
    directml = dict(TIERS["balanced"])
    directml.update({"device": "dml", "mt_device": "cpu", "cpu_threads": 4})
    return {"light": light, "directml": directml}


NAMES = {"light": "Light mode (what the app uses on this PC today: small model on the processor)",
         "directml": "DirectML (big model, its listening half on the graphics card)"}


def say(text=""):
    print(text, flush=True)


# ---------------------------------------------------------------- the PC ----
def app_is_running():
    """True when CapsTalk itself is open (it would share the processor with the test)."""
    import ctypes
    from dtx.appinfo import APP_ID
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenMutexW.restype = ctypes.c_void_p
    kernel32.OpenMutexW.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel32.OpenMutexW(0x00100000, False, APP_ID + "OverlaySingleton")  # SYNCHRONIZE
    if handle:
        kernel32.CloseHandle(handle)
    return bool(handle)


def describe_pc():
    import platform
    import psutil
    from dtx import dml, hardware
    info = {"kit_version": KIT_VERSION, "windows": platform.platform(),
            "processor": platform.processor(), "logical_processors": psutil.cpu_count(),
            "cores": psutil.cpu_count(logical=False),
            "memory_gb": round(psutil.virtual_memory().total / (1 << 30), 1),
            "adapters": dml.adapters(), "cards_registry": hardware.cards(),
            "directml_available": dml.available(), "capstalk_running": app_is_running()}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            info["processor"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
            info["processor_mhz"] = winreg.QueryValueEx(key, "~MHz")[0]
    except OSError:
        pass
    try:  # driver version and date of each card, from where Windows keeps them
        import winreg
        drivers = []
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, hardware.DISPLAY_CLASS) as parent:
            for i in range(32):
                try:
                    with winreg.OpenKey(parent, f"{i:04d}") as key:
                        drivers.append({"name": winreg.QueryValueEx(key, "DriverDesc")[0],
                                        "driver": winreg.QueryValueEx(key, "DriverVersion")[0],
                                        "date": winreg.QueryValueEx(key, "DriverDate")[0]})
                except OSError:
                    continue
        info["drivers"] = drivers
    except OSError:
        pass
    try:  # the tester's own CapsTalk, if installed: only its language and mode
        from dtx.config import CONFIG_PATH
        with open(CONFIG_PATH, encoding="utf-8") as f:
            saved = json.load(f)
        info["app_settings"] = {k: saved.get(k) for k in ("my_language", "model", "device", "cpu_threads")}
    except (OSError, ValueError):
        info["app_settings"] = None
    try:
        import shutil
        from dtx import storage
        os.makedirs(storage.models_dir(), exist_ok=True)
        info["free_disk_gb"] = round(shutil.disk_usage(storage.models_dir()).free / (1 << 30), 1)
    except OSError:
        pass
    return info


# ------------------------------------------------------------ test sound ----
def load_clips(per_language):
    with open(os.path.join(SAMPLES, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    with open(os.path.join(SAMPLES, "references.json"), encoding="utf-8") as f:
        refs = json.load(f)
    clips = []
    for lang in LANGS:
        clips += [m for m in manifest if m["lang"] == lang][:per_language]
    return clips, refs


def conversation(clips, gap_s=1.2):
    """The clips one after the other with a short silence between: (sound, [(start, end) of each clip])."""
    import numpy as np
    from run_eval import SAMPLE_RATE, load_wav
    import random
    clips = list(clips)
    random.Random(0).shuffle(clips)
    gap = np.zeros(int(gap_s * SAMPLE_RATE), dtype=np.float32)
    parts, spans, pos = [gap], [], len(gap)
    for c in clips:
        audio = load_wav(os.path.join(SAMPLES, c["file"]))
        spans.append((pos, pos + len(audio)))
        parts += [audio, gap]
        pos += len(audio) + len(gap)
    return clips, np.concatenate(parts), spans


class Progress:
    """Download progress on one line every few percent."""

    def __init__(self):
        self.last = -1

    def __call__(self, label, done, total):
        if not total:
            return
        step = int(20 * done / total)
        if step != self.last:
            self.last = step
            say(f"      downloading {label}: {done >> 20} of {total >> 20} MB")


def transcriber(name, my, clips=None, adapter=-1):
    from dtx.config import DEFAULTS
    from dtx.engine import Transcriber
    cfg = dict(DEFAULTS)
    cfg.update(configs()[name])
    cfg.update({"my_language": my, "hints": "", "show_original": False, "show_same_language": True,
                "translate": True, "dml_adapter": adapter, "max_late_s": MAX_LATE_S,
                "languages": ", ".join(sorted({c["lang"] for c in clips})) if clips else ""})
    notes = []
    tr = Transcriber(cfg, lambda text, kind=None: notes.append(text), Progress())
    if not tr.load():
        raise RuntimeError(notes[-1] if notes else "the speech model did not load")
    if not tr.preload():
        raise RuntimeError(notes[-1] if notes else "the translation model did not load")
    return cfg, tr


# ----------------------------------------------------------------- steps ----
def step_fetch(args):
    """Downloads what one mode needs and loads it once, so that no download lands inside a timed step."""
    transcriber(args.config, args.my)
    return {}


def step_adapter(args):
    """One graphics card: can DirectML run the encoder on it, and how long does a sentence take?"""
    import numpy as np
    from dtx import dml
    from faster_whisper.feature_extractor import FeatureExtractor
    from run_eval import load_wav
    clips, _refs = load_clips(1)
    audio = load_wav(os.path.join(SAMPLES, clips[0]["file"]))
    features = FeatureExtractor(feature_size=128)(audio)[:, :dml.FRAMES]
    features = np.pad(features, ((0, 0), (0, dml.FRAMES - features.shape[1])))
    path = dml.encoder_file("large-v3-turbo", "speech model (graphics-card part)", Progress())
    began = time.perf_counter()
    encoder = dml.Encoder(path, args.adapter)
    out = {"load_s": round(time.perf_counter() - began, 2), "runs_s": []}
    for i in range(5):
        encoder._last = (None, None)  # noqa: SLF001  (measure a real run each time)
        began = time.perf_counter()
        result = np.array(encoder(features))
        out["runs_s"].append(round(time.perf_counter() - began, 3))
        if out["runs_s"][-1] > 3 * TOO_SLOW_S:
            break
    out["median_s"] = sorted(out["runs_s"][1:] or out["runs_s"])[len(out["runs_s"][1:] or out["runs_s"]) // 2]
    out["result_ok"] = bool(np.isfinite(result).all() and result.shape == (1, 1500, 1280)
                            and float(np.abs(result).max()) > 0.5)
    return out


def step_fast(args):
    """Accuracy and work, fed as fast as the PC takes it (the same measure as tests/run_eval.py)."""
    import numpy as np
    import psutil
    from meter import Meter
    from dtx.engine import Segmenter
    from run_eval import SAMPLE_RATE, chrf, wer
    clips, refs = load_clips(args.clips)
    clips = [c for c in clips if c["id"] in refs.get(args.my, {})]
    cfg, tr = transcriber(args.config, args.my, clips, args.adapter)
    clips, stream, spans = conversation(clips)
    audio_s = sum(e - s for s, e in spans) / SAMPLE_RATE
    seg = Segmenter(cfg)
    proc = psutil.Process()
    # Where the time goes: listening (the encoder), translating the text, and the rest (writing).
    stage = {"listen": 0.0, "translate": 0.0}
    listen = tr.model.encode

    def timed_listen(features):
        began = time.perf_counter()
        try:
            return listen(features)
        finally:
            stage["listen"] += time.perf_counter() - began

    tr.model.encode = timed_listen
    if tr.needs_text_translation():
        translator = tr._text_translator()  # noqa: SLF001
        translate = translator.translate

        def timed_translate(text, source, target):
            began = time.perf_counter()
            try:
                return translate(text, source, target)
            finally:
                stage["translate"] += time.perf_counter() - began

        translator.translate = timed_translate
    meter = Meter()
    meter.mark("run")
    meter.start()
    outputs, times = {}, []
    cpu0 = sum(proc.cpu_times()[:2])
    step = SAMPLE_RATE // 5
    for i in range(0, len(stream), step):
        for _id, start, audio in seg.feed(stream[i:i + step]):
            if audio is None:
                continue
            began = time.perf_counter()
            result = tr.process(audio, final=True)
            times.append(time.perf_counter() - began)
            if result:
                mid = start + len(audio) // 2
                idx = min(range(len(spans)), key=lambda k: abs((spans[k][0] + spans[k][1]) // 2 - mid))
                outputs.setdefault(idx, []).append((len(audio), result))
    cpu = sum(proc.cpu_times()[:2]) - cpu0
    meter.stop()
    rows = []
    for idx, c in enumerate(clips):
        parts = outputs.get(idx, [])
        hyp = " ".join(r["text"] for _n, r in parts)
        detected = max(parts, key=lambda p: p[0])[1]["lang"] if parts else ""
        ref = refs[args.my][c["id"]]
        row = {"lang": c["lang"], "detected": detected, "chrf": round(chrf(hyp, ref), 1)}
        if c["lang"] == args.my:
            row["wer"] = round(wer(hyp, ref), 1)
        rows.append(row)
    foreign = [r["chrf"] for r in rows if r["lang"] != args.my]
    own = [r["wer"] for r in rows if "wer" in r]
    by_lang = {}
    for r in rows:
        by_lang.setdefault(r["lang"], []).append(r["chrf"])
    return {
        "clips": len(rows), "speech_s": round(audio_s, 1), "sentences": len(times),
        "language_right_pct": round(100 * sum(r["detected"] == r["lang"] for r in rows) / len(rows), 1),
        "chrf_translated": round(float(np.mean(foreign)), 1) if foreign else None,
        "chrf_by_language": {k: round(float(np.mean(v)), 1) for k, v in sorted(by_lang.items())},
        "own_language_wer": round(float(np.mean(own)), 1) if own else None,
        "s_per_sentence": round(float(np.mean(times)), 2) if times else None,
        "worst_s_per_sentence": round(max(times), 2) if times else None,
        "processor_s_per_minute_of_speech": round(60 * cpu / audio_s, 1),
        "s_per_sentence_by_stage": {
            "listening": round(stage["listen"] / max(1, len(times)), 2),
            "translating": round(stage["translate"] / max(1, len(times)), 2),
            "writing": round((sum(times) - stage["listen"] - stage["translate"]) / max(1, len(times)), 2)},
        "encoder_runs": getattr(listen, "runs", None),
        "load": meter.summary("run"),
    }


def step_live(args):
    """The same conversation at its real speed: how late is each subtitle, how many are skipped?"""
    import numpy as np
    from meter import Meter
    from dtx.engine import Segmenter
    from run_eval import SAMPLE_RATE
    clips, _refs = load_clips(args.clips)
    cfg, tr = transcriber(args.config, args.my, clips, args.adapter)
    clips, stream, spans = conversation(clips)
    seg = Segmenter(cfg)
    step = SAMPLE_RATE // 5
    pieces = [stream[i:i + step] for i in range(0, len(stream), step)]
    arrivals = queue.Queue()
    start = time.monotonic() + 0.5

    def talk():
        for i, piece in enumerate(pieces):
            due = start + (i + 1) * step / SAMPLE_RATE  # the moment this sound has been "heard"
            wait = due - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            arrivals.put((due, piece))
        arrivals.put((None, None))

    meter = Meter()
    meter.mark("run")
    meter.start()
    threading.Thread(target=talk, daemon=True).start()
    delays, work, skipped, shown = [], [], 0, 0
    while True:
        due, piece = arrivals.get()
        if piece is None:
            break
        for _id, _start, audio in seg.feed(piece):
            if audio is None:
                continue
            if time.monotonic() - due > MAX_LATE_S:
                skipped += 1
                continue
            began = time.perf_counter()
            result = tr.process(audio, final=True)
            work.append(time.perf_counter() - began)
            delays.append(time.monotonic() - due)
            shown += bool(result)
    meter.stop()
    pause = cfg["pause_ms"] / 1000  # the app waits this long to be sure the sentence is over
    after = sorted(d + pause for d in delays)
    pick = lambda share: round(after[min(len(after) - 1, int(share * len(after)))], 1) if after else None  # noqa: E731
    return {
        "speech_s": round(sum(e - s for s, e in spans) / SAMPLE_RATE, 1),
        "lasted_s": round(len(stream) / SAMPLE_RATE, 1),
        "sentences": len(delays) + skipped, "shown": shown, "skipped_as_too_late": skipped,
        "subtitle_s_after_last_word": {"typical": pick(0.5), "nine_in_ten_within": pick(0.9), "worst": pick(1.0)},
        "work_s_per_sentence": round(float(np.mean(work)), 2) if work else None,
        "load": meter.summary("run"),
    }


def writer_file():
    """The decoder file, downloaded once and checked against its fingerprint."""
    from dtx import downloads, storage
    repo, revision, name, size, digest = WRITER
    dest = os.path.join(storage.models_dir(), "gpu-test-only", os.path.basename(name))
    if not (os.path.exists(dest) and os.path.getsize(dest) == size):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        downloads.check_space(os.path.dirname(dest), size)
        progress = Progress()
        downloads._download(f"https://huggingface.co/{repo}/resolve/{revision}/{name}", dest, size,  # noqa: SLF001
                            lambda have: progress("a second model file", have, size))
    if downloads.fingerprint(dest) != digest:
        os.remove(dest)
        raise OSError("the downloaded file is not the expected one; it was deleted")
    return dest


def step_writer(args):
    """The model's writing half on the graphics card: how long does one step (one word piece) take?
    Timed with made-up input; nothing is written with it."""
    import numpy as np
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.enable_mem_pattern = False
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.log_severity_level = 3
    # (the fuller optimisation fails on this file in ONNX Runtime 1.24)
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    path = writer_file()
    began = time.perf_counter()
    session = ort.InferenceSession(path, options,
                                   providers=[("DmlExecutionProvider", {"device_id": args.adapter})])
    if "DmlExecutionProvider" not in session.get_providers():
        raise RuntimeError("DirectML did not start on this graphics card")
    out = {"load_s": round(time.perf_counter() - began, 2), "ms_per_step": {}}
    kinds = {i.name: (np.float16 if "float16" in i.type else np.float32) for i in session.get_inputs()}
    rng = np.random.default_rng(0)
    for beams, length in ((1, 8), (1, 32), (5, 8), (5, 32)):
        feed = {"input_ids": rng.integers(1000, 40000, (beams, length), dtype=np.int64),
                "encoder_hidden_states": (0.5 * rng.standard_normal((beams, 1500, 1280)))
                .astype(kinds.get("encoder_hidden_states", np.float32))}
        took = []
        for _ in range(8):
            began = time.perf_counter()
            session.run(None, feed)
            took.append(time.perf_counter() - began)
            if took[-1] > 5:
                break
        out["ms_per_step"][f"{beams} beam(s), {length} word pieces so far"] = round(1000 * sorted(took[1:] or took)[len(took[1:] or took) // 2], 1)
    return out


STEPS = {"fetch": step_fetch, "adapter": step_adapter, "fast": step_fast, "live": step_live,
         "writer": step_writer}


# ------------------------------------------------------------ the runner ----
def child(step, timeout, **options):
    """Runs one step in a process of its own; returns its result or {"error": ...}."""
    handle, path = tempfile.mkstemp(suffix=".json")
    os.close(handle)
    command = [sys.executable] if FROZEN else [sys.executable, os.path.abspath(__file__)]
    command += ["--step", step, "--out", path]
    for key, value in options.items():
        command += [f"--{key}", str(value)]
    try:
        done = subprocess.run(command, timeout=timeout)
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if text.strip():
            return json.loads(text)
        code = done.returncode & 0xFFFFFFFF
        return {"error": f"the step stopped without a result (exit code {code:#x})"}
    except subprocess.TimeoutExpired:
        return {"error": f"the step took longer than {timeout // 60} minutes and was stopped"}
    except (OSError, ValueError) as e:
        return {"error": type(e).__name__}  # (its text could hold a folder name)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def run_step(args):
    """The --step entry: do the work, write the result as JSON."""
    try:
        result = STEPS[args.step](args)
    except BaseException as e:  # noqa: BLE001
        from dtx.engine import describe_error
        result = {"error": describe_error(e) if isinstance(e, Exception) else type(e).__name__}
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f)
    return 0


def card_names(pc):
    return {a["luid"]: f"{a['name']} (card {a['index']})" for a in pc.get("adapters", [])}


def load_lines(load, names, indent="      "):
    if not load:
        return []
    lines = [f"{indent}whole processor: {load['cpu_all']['avg']}% busy on average (peak {load['cpu_all']['max']}%), "
             f"of which this test {load['cpu_this_test']['avg']}% (peak {load['cpu_this_test']['max']}%)"]
    for luid, card in load.get("cards", {}).items():
        if card["busy_all"]["max"] < 1 and card["memory_mb_this_test"]["max"] < 1:
            continue
        lines.append(f"{indent}{names.get(luid, luid)}: {card['busy_all']['avg']}% busy on average "
                     f"(peak {card['busy_all']['max']}%), of which this test {card['busy_this_test']['avg']}% "
                     f"(peak {card['busy_this_test']['max']}%); its memory in use {card['memory_mb_all']['max']:.0f} MB, "
                     f"this test {card['memory_mb_this_test']['max']:.0f} MB")
    return lines


def report(results):
    """The results as text a person can read, followed by the same as data."""
    pc = results.get("pc", {})
    names = card_names(pc)
    lines = [f"CapsTalk graphics-card test (kit {KIT_VERSION}), {results.get('when', '')}"
             + ("  -- WHILE PLAYING" if results.get("playing") else ""), ""]
    lines += [f"Processor: {pc.get('processor')} ({pc.get('cores')} cores, {pc.get('logical_processors')} threads), "
              f"{pc.get('memory_gb')} GB memory", f"Windows: {pc.get('windows')}"]
    for a in pc.get("adapters", []):
        lines.append(f"Graphics card {a['index']}: {a['name']} ({a['vendor']}, {a['memory_mb']} MB)"
                     + (" [software]" if a["software"] else ""))
    for d in pc.get("drivers", []):
        lines.append(f"   driver of {d['name']}: {d['driver']} ({d['date']})")
    lines.append(f"Subtitles into: {results.get('my')}")
    if pc.get("capstalk_running"):
        lines.append("NOTE: CapsTalk itself was open during the test (it shares the processor).")
    lines.append("")
    if "fetch" in results and results["fetch"].get("error"):
        lines += [f"DOWNLOADS FAILED: {results['fetch']['error']}", ""]
    if (results.get("fetch_directml") or {}).get("error"):
        lines += [f"Loading the graphics-card mode failed: {results['fetch_directml']['error']}", ""]
    if results.get("adapters"):
        lines.append("1. Can the graphics card run the speech model (DirectML)?")
        for index, r in results["adapters"].items():
            name = next((a["name"] for a in pc.get("adapters", []) if str(a["index"]) == str(index)), "?")
            if "error" in r:
                lines.append(f"   card {index} ({name}): NO -- {r['error']}")
            else:
                lines.append(f"   card {index} ({name}): {'yes' if r['result_ok'] else 'RUNS BUT THE RESULT LOOKS WRONG'}, "
                             f"{r['median_s']} s per sentence for the listening half "
                             f"(first run {r['runs_s'][0]} s, loading {r['load_s']} s)")
        lines.append(f"   chosen: card {results.get('adapter')}" if results.get("adapter") is not None
                     else "   no card can be used")
        lines.append("")
    for kind, title in (("fast", "2. Accuracy and work (as fast as the PC goes)"),
                        ("live", "3. In real time: how late are the subtitles?")):
        if not results.get(kind):
            continue
        lines.append(title)
        for name, r in results[kind].items():
            lines.append(f"   {NAMES.get(name, name)}")
            if "error" in r:
                lines.append(f"      FAILED: {r['error']}")
            elif kind == "fast":
                lines.append(f"      translation score {r['chrf_translated']} (higher is better), language right "
                             f"{r['language_right_pct']}%, own-language word errors {r['own_language_wer']}%")
                lines.append(f"      {r['s_per_sentence']} s per sentence (worst {r['worst_s_per_sentence']} s), "
                             f"{r['processor_s_per_minute_of_speech']} s of processor time per minute of speech")
                b = r.get("s_per_sentence_by_stage") or {}
                lines.append(f"      of each sentence: listening {b.get('listening')} s, writing {b.get('writing')} s, "
                             f"translating {b.get('translating')} s")
                lines += load_lines(r.get("load"), names)
            else:
                d = r["subtitle_s_after_last_word"]
                lines.append(f"      subtitle appears {d['typical']} s after the last word (9 in 10 within "
                             f"{d['nine_in_ten_within']} s, worst {d['worst']} s); "
                             f"{r['skipped_as_too_late']} of {r['sentences']} sentences skipped as too late")
                lines += load_lines(r.get("load"), names)
        lines.append("")
    w = results.get("writer")
    if w:
        lines.append("4. The writing half on the graphics card (timing only)")
        if "error" in w:
            lines.append(f"   FAILED: {w['error']}")
        else:
            lines += [f"   {k}: {v} ms per step" for k, v in w["ms_per_step"].items()]
        lines.append("")
    lines += ["Nothing in this file is about what anyone said: the test only read its own recordings.",
              "", "---- the same as data (please leave it in) ----", json.dumps(results)]
    return "\n".join(lines) + "\n"


def save(results, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(report(results))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--playing", action="store_true")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--my", default="")
    ap.add_argument("--wait", type=int, default=COUNTDOWN_S)
    ap.add_argument("--step", default="")
    ap.add_argument("--out", default="")
    ap.add_argument("--config", default="light")
    ap.add_argument("--adapter", type=int, default=-1)
    ap.add_argument("--clips", type=int, default=4)
    args = ap.parse_args()
    if args.step:
        return run_step(args)

    when = time.strftime("%Y-%m-%d %H:%M")
    kind = "while playing" if args.playing else "PC idle"
    path = os.path.join(OUT_DIR, f"CapsTalk test results ({kind}) {time.strftime('%Y-%m-%d %H%M')}.txt")
    say("CapsTalk graphics-card test")
    say("===========================")
    say("It plays no sound and records nothing. Leave this window open until it says DONE.")
    say()
    pc = describe_pc()
    my = args.my or (pc.get("app_settings") or {}).get("my_language") or "fr"
    my = my.split("-")[0]
    with open(os.path.join(SAMPLES, "references.json"), encoding="utf-8") as f:
        if my not in json.load(f):  # no reference texts in that language: score into English
            my = "en"
    results = {"when": when, "playing": args.playing, "my": my, "pc": pc}
    save(results, path)
    say(f"PC: {pc.get('processor')}, {pc.get('memory_gb')} GB")
    for a in pc["adapters"]:
        say(f"Graphics card {a['index']}: {a['name']} ({a['memory_mb']} MB)")
    say(f"Subtitles into: {my}")
    if pc.get("capstalk_running"):
        say("NOTE: CapsTalk is open. For a fair test, quit it (tray icon > Quit) and start again.")
    say()

    say("Step 1 of 4: downloading what the test needs (up to 4 GB the first time)...")
    results["fetch"] = child("fetch", 3 * 3600, config="light", my=my)
    save(results, path)
    if results["fetch"].get("error"):
        say("   " + results["fetch"]["error"])
        say("The test cannot go on without its files. Please send the results file anyway.")
        return finish(path)
    # (a graphics card that cannot do it must not stop the rest: the next step looks at each card)
    results["fetch_directml"] = child("fetch", 3 * 3600, config="directml", my=my)
    save(results, path)

    say("Step 2 of 4: trying each graphics card...")
    results["adapters"] = {}
    best = None
    seen = set()
    for a in pc["adapters"]:
        if a["software"] or (a["name"], a["memory_mb"]) in seen:
            continue
        seen.add((a["name"], a["memory_mb"]))
        r = child("adapter", 600, adapter=a["index"])
        results["adapters"][str(a["index"])] = r
        if "error" in r:
            say(f"   card {a['index']} ({a['name']}): cannot be used: {r['error']}")
        else:
            say(f"   card {a['index']} ({a['name']}): {r['median_s']} s per sentence")
            if r["result_ok"] and (best is None or r["median_s"] < best[1]):
                best = (a["index"], r["median_s"])
        save(results, path)
    usable = best is not None and best[1] <= TOO_SLOW_S
    results["adapter"] = best[0] if best else None
    results["directml_usable"] = usable
    if best and not usable:
        say(f"   the fastest card needs {best[1]} s per sentence: too slow for this model, so only Light is tested")
    names = ["light"] + (["directml"] if usable else [])
    adapter = best[0] if best else -1
    if usable and not args.playing:
        say("   one more timing on that card (a 330 MB file the first time)...")
        results["writer"] = child("writer", 900, adapter=adapter)
        say("      " + (results["writer"].get("error") or "done"))
        save(results, path)

    if args.playing:
        say()
        say(f"START YOUR GAME NOW and play as usual. The test begins by itself in {args.wait // 60} minutes")
        say("and then runs for about 6 minutes. You do not have to come back to this window.")
        for left in range(args.wait, 0, -30):
            say(f"   {left // 60}:{left % 60:02d} to go")
            time.sleep(min(30, left))
    else:
        say("Step 3 of 4: accuracy and work...")
        results["fast"] = {}
        for name in names:
            say(f"   {NAMES[name]}")
            r = child("fast", 1800, config=name, my=my, adapter=adapter, clips=1 if args.quick else 4)
            results["fast"][name] = r
            say("      " + (r["error"] if "error" in r else
                            f"score {r['chrf_translated']}, {r['s_per_sentence']} s per sentence, "
                            f"{r['processor_s_per_minute_of_speech']} s of processor per minute of speech"))
            save(results, path)

    say("Step 4 of 4: the same sentences in real time (about 3 minutes each)...")
    results["live"] = {}
    for name in names:
        say(f"   {NAMES[name]}")
        r = child("live", 1800, config=name, my=my, adapter=adapter, clips=1 if args.quick else 2)
        results["live"][name] = r
        say("      " + (r["error"] if "error" in r else
                        f"subtitle {r['subtitle_s_after_last_word']['typical']} s after the last word "
                        f"(worst {r['subtitle_s_after_last_word']['worst']} s), "
                        f"{r['skipped_as_too_late']} of {r['sentences']} skipped"))
        save(results, path)
    return finish(path)


def finish(path):
    say()
    say("DONE. Please send this file to Ted:")
    say("   " + os.path.basename(path))
    if FROZEN:
        try:
            os.startfile(os.path.dirname(path))  # noqa: S606  (opens the folder with the results file)
        except OSError:
            pass
        say()
        say("You can close this window.")
        try:
            input()
        except EOFError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
