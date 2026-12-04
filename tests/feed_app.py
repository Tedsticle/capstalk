"""Runs the real app (windows, overlay, engine) with speech fed from the test recordings instead
of from a program, at the speed of real talk, optionally while other programs hog the processor.
Nothing is played: the sound goes straight into the engine. Shows windows on this screen.

  python tests/feed_app.py --out some\\folder                       two minutes of talk, as set up for a new user
  python tests/feed_app.py --out f --busy 12                       ... with 12 processor threads kept busy
  python tests/feed_app.py --out f --busy 12 --set max_late_s=0 --set rush_when_behind=false
  python tests/feed_app.py --out f --slower 10                     as a PC would do it that is ten times slower

(--busy barely slows a fast PC down, and Windows' sharing of a single core between this app and a
busy program swings between no effect and sixty times slower, so --slower is the dependable way
to see the app fall behind: the real models do the real work, and then it waits in proportion.)

It uses settings of its own (never this PC's config.json) and writes into --out: result.json
(how late each subtitle was, what was hurried, left out and skipped), app.log, and pictures of
the overlay and the windows. Made to see on a real PC what the app does when it cannot keep up.
"""
import argparse
import json
import os
import random
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import numpy as np  # noqa: E402

from run_eval import SAMPLES, load_wav  # noqa: E402
from dtx import config  # noqa: E402
from dtx.appinfo import VERSION  # noqa: E402
from dtx.audio_capture import SAMPLE_RATE  # noqa: E402


def conversation(langs, clips_per_language, short_every):
    """Clips one after the other, 1.2 s apart; after every `short_every`-th a half-second scrap of
    speech on its own (a stand-in for a single word or a noise)."""
    with open(os.path.join(SAMPLES, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    clips = []
    for lang in langs:
        clips += [m for m in manifest if m["lang"] == lang][:clips_per_language]
    random.Random(0).shuffle(clips)
    gap = np.zeros(int(1.2 * SAMPLE_RATE), dtype=np.float32)
    parts, shorts = [gap], 0
    for n, clip in enumerate(clips, 1):
        audio = load_wav(os.path.join(SAMPLES, clip["file"]))
        parts += [audio, gap]
        if short_every and n % short_every == 0:
            middle = len(audio) // 2
            parts += [audio[middle:middle + int(0.55 * SAMPLE_RATE)], gap]
            shorts += 1
    return np.concatenate(parts), len(clips), shorts


class FileFeed:
    """Stands in for dtx.audio_capture.AudioCapture: the same calls, the sound from recordings."""
    stream = None
    seconds = 120.0

    def __init__(self, on_audio, on_status, exe_name="", capture_all=False):
        self.on_audio, self.on_status = on_audio, on_status
        self._stop = threading.Event()

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def stop(self):
        self._stop.set()

    def _run(self):
        self.on_status("Listening to test recordings", "listening")
        step = SAMPLE_RATE // 10
        start, i = time.monotonic(), 0
        while not self._stop.is_set():
            due = start + (i + 1) * step / SAMPLE_RATE
            wait = due - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            at = i * step
            talking = at / SAMPLE_RATE < self.seconds and at < len(self.stream)
            self.on_audio(self.stream[at:at + step] if talking else np.zeros(step, dtype=np.float32))
            i += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=120, help="how long people talk")
    ap.add_argument("--after", type=float, default=25, help="how long to keep watching after the talk")
    ap.add_argument("--busy", type=int, default=0, help="processor threads kept busy by other programs")
    ap.add_argument("--slower", type=float, default=1.0,
                    help="imitate a slower PC: every sentence's work takes this many times as long as here")
    ap.add_argument("--langs", default="en,fr,de,es,ru,cs")
    ap.add_argument("--short-every", type=int, default=2)
    ap.add_argument("--set", action="append", default=[], help="a setting: key=value (JSON)")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    # settings of this run only
    settings = dict(config.DEFAULTS)
    settings.update({"setup_done": True, "my_language": "fr", "languages": "", "model": "small", "device": "cpu",
                     "cpu_threads": 4, "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cpu",
                     "live_preview": False, "pause_ms": 800, "max_segment_s": 20, "show_delay": True,
                     "speaker_labels": False, "check_updates": False, "checklist_hidden": True,
                     "seen_version": VERSION,  # no "What is new" window in the way
                     "x": 60, "y": 60, "w": 900, "h": 330, "max_messages": 8, "decay_seconds": 30})
    for item in args.set:
        key, value = item.split("=", 1)
        try:
            settings[key] = json.loads(value)
        except ValueError:
            settings[key] = value
    config.CONFIG_PATH = os.path.join(args.out, "config.json")
    with open(config.CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(settings, f)

    from PySide6.QtCore import QTimer
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtWidgets import QApplication
    from dtx import app as app_module, engine, i18n, theme

    stream, clips, shorts = conversation(args.langs.split(","), 4, args.short_every)
    FileFeed.stream, FileFeed.seconds = stream, args.seconds
    engine.AudioCapture = FileFeed
    app_module.DATA_DIR = args.out  # app.log goes there
    log = os.path.join(args.out, "app.log")
    if os.path.exists(log):
        os.remove(log)

    qt = QApplication(sys.argv)
    qt.setQuitOnLastWindowClosed(False)
    cfg = config.Config()
    theme.apply(qt, cfg["theme"])
    i18n.set_language("en")
    app = app_module.App(qt, cfg, False)

    result = {"settings": {k: settings[k] for k in ("model", "my_language", "max_late_s", "rush_when_behind",
                                                    "drop_short_when_behind", "behind_after_s", "short_sound_s")},
              "busy_threads": args.busy, "times_slower_than_this_pc": args.slower, "talk_s": args.seconds, "subtitles": [], "skipped": 0, "rushed": 0,
              "left_out": 0}
    burners, started = [], []

    def on_state(kind, _text):
        if kind == "listening" and not started:
            started.append(time.monotonic())
            for _ in range(args.busy):
                burners.append(subprocess.Popen([sys.executable, "-c", "while True: pass"]))
            for at in (0.35, 0.6, 0.85, 1.0):
                QTimer.singleShot(int(1000 * at * args.seconds), lambda at=at: picture(f"overlay at {int(at * 100)}%"))
            QTimer.singleShot(int(1000 * (args.seconds + args.after)), finish)

    def on_final(_id, payload):
        # never the words: only when, how late and from which language
        result["subtitles"].append({"at_s": round(time.monotonic() - started[0], 1),
                                    "late_s": round(payload["late_s"], 1), "tag": payload["tag"]})

    def picture(name):
        overlay = app.overlay.grab().toImage()
        image = QImage(overlay.size(), QImage.Format_RGB32)
        image.fill(QColor("#3a4a3a"))  # something like a game behind it
        painter = QPainter(image)
        painter.drawImage(0, 0, overlay)
        painter.end()
        image.save(os.path.join(args.out, name + ".png"))

    def finish():
        for burner in burners:
            burner.kill()
        picture("overlay at the end")
        app.home.grab().save(os.path.join(args.out, "main window.png"))
        app.show_settings()
        qt.processEvents()
        from PySide6.QtWidgets import QTabWidget
        tabs = app.settings.findChild(QTabWidget)
        for index in range(tabs.count()):
            if tabs.tabText(index) in ("Messages", "Translation"):
                tabs.setCurrentIndex(index)
                qt.processEvents()
                app.settings.grab().save(os.path.join(args.out, f"settings {tabs.tabText(index)}.png"))
        late = sorted(s["late_s"] for s in result["subtitles"])
        text_model = app.engine.transcriber._translator  # noqa: SLF001
        result.update({
            "translation_model_in_use": text_model._key[0] if text_model and text_model._key else None,  # noqa: SLF001
            "big_translation_model_refused": bool(text_model and text_model.big_refused),
            "sentences_spoken": clips, "short_sounds_spoken": shorts, "shown": len(late),
            "late_typical_s": late[len(late) // 2] if late else None,
            "late_nine_in_ten_s": late[min(len(late) - 1, int(0.9 * len(late)))] if late else None,
            "late_worst_s": late[-1] if late else None,
            "last_subtitle_s_after_talk_ended": round(max(0.0, result["subtitles"][-1]["at_s"] - args.seconds), 1)
            if late else None})
        with open(os.path.join(args.out, "result.json"), "w", encoding="utf-8") as f:
            json.dump(result, f, indent=1)
        app.quit()

    if args.slower > 1:
        work = app.engine.transcriber.process

        def slow_work(audio, final=True, **more):
            began = time.monotonic()
            try:
                return work(audio, final=final, **more)
            finally:
                time.sleep((time.monotonic() - began) * (args.slower - 1))

        app.engine.transcriber.process = slow_work
    app.engine.state.connect(on_state)
    app.engine.final.connect(on_final)
    app.engine.behind.connect(lambda count: result.update(skipped=count))
    app.engine.hurried.connect(lambda rushed, left_out: result.update(rushed=rushed, left_out=left_out))
    try:
        return qt.exec()
    finally:
        for burner in burners:
            burner.kill()


if __name__ == "__main__":
    sys.exit(main())
