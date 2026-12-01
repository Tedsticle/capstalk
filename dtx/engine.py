"""Splits captured audio into utterances and runs Whisper on them.

English speech is transcribed; any other language is translated to English.
"""
import glob
import os
import queue
import site
import threading
import time
from collections import deque

import numpy as np
import psutil
from PySide6.QtCore import QObject, Signal

from .audio_capture import SAMPLE_RATE, AudioCapture

FRAME = 480  # 30 ms
FRAME_S = FRAME / SAMPLE_RATE
PREROLL_FRAMES = 10
MIN_VOICED_S = 0.25

# Things Whisper likes to invent when handed noise or near-silence.
JUNK = ("thanks for watching", "thank you for watching", "subtitles by", "amara.org",
        "please subscribe", "like and subscribe", "字幕", "請不吝點贊", "明镜", "点赞")


def _add_cuda_dll_dirs():
    """Make the pip-installed NVIDIA runtime DLLs findable by CTranslate2."""
    for root in site.getsitepackages():
        for d in glob.glob(os.path.join(root, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(d)
            except OSError:
                pass
            if d not in os.environ["PATH"]:
                os.environ["PATH"] = d + os.pathsep + os.environ["PATH"]


class Engine(QObject):
    status = Signal(str)
    partial = Signal(int, str, str)   # id, text, tag
    final = Signal(int, dict)         # id, {text, original, lang, translated, tag}
    dropped = Signal(int)             # a previewed utterance turned out to be nothing
    level = Signal(float)             # input level in dBFS, for the settings meter

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.paused = False
        self._model = None
        self._model_key = None
        self._on_cpu = False
        self._queue = queue.Queue()
        self._stop = threading.Event()
        self._thread = None
        self._capture = None
        self._next_id = 1

    # ---- lifecycle -------------------------------------------------------
    def start(self):
        self._stop = threading.Event()
        self._queue = queue.Queue()
        self._thread = threading.Thread(target=self._run, args=(self._stop, self._queue),
                                        name="engine", daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._capture:
            self._capture.stop()
            self._capture = None
        if self._thread:
            self._thread.join(timeout=20)
            self._thread = None

    def restart(self):
        self.stop()
        self.start()

    # ---- model -----------------------------------------------------------
    def _load_model(self):
        cfg = self.cfg
        key = (cfg["model"], cfg["device"], cfg["cpu_threads"])
        if self._model is not None and self._model_key == key:
            return True
        self._model = None
        from faster_whisper import WhisperModel

        attempts = []
        if cfg["device"] in ("auto", "cuda"):
            # int8_float16 needs about half the VRAM of float16 at the same speed,
            # which matters when a game is already using most of the card.
            attempts.append(("cuda", "int8_float16"))
        if cfg["device"] in ("auto", "cpu"):
            attempts.append(("cpu", "int8"))
        self.status.emit(f"Loading speech model “{cfg['model']}”… (the first run downloads it)")
        error = None
        for device, compute in attempts:
            try:
                if device == "cuda":
                    _add_cuda_dll_dirs()
                model = WhisperModel(cfg["model"], device=device, compute_type=compute,
                                     cpu_threads=int(cfg["cpu_threads"]))
                # Warm up; this is also where missing GPU libraries would surface.
                list(model.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), language="en")[0])
                self._model, self._model_key = model, key
                self._on_cpu = device == "cpu"
                # On CPU, run below normal priority so the game always gets the cores first.
                psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if self._on_cpu
                                      else psutil.NORMAL_PRIORITY_CLASS)
                where = "GPU" if device == "cuda" else "CPU (slower)"
                self.status.emit(f"Speech model ready on {where}")
                return True
            except Exception as e:  # noqa: BLE001
                error = e
        self.status.emit(f"Could not load the speech model: {error}")
        return False

    # ---- main loop -------------------------------------------------------
    def _run(self, stop, q):
        if not self._load_model() or stop.is_set():
            return
        cfg = self.cfg
        self._capture = AudioCapture(q.put, self.status.emit,
                                     exe_name=cfg["source_exe"], capture_all=cfg["capture_all"])
        self._capture.start()

        pending = np.zeros(0, dtype=np.float32)
        preroll = deque(maxlen=PREROLL_FRAMES)
        speech, in_speech, silence, voiced = [], False, 0, 0
        seg_id, partial_at, previewed = 0, 0, False
        last_level = 0.0

        while not stop.is_set():
            try:
                chunk = q.get(timeout=0.2)
            except queue.Empty:
                continue
            if self.paused:
                if previewed:
                    self.dropped.emit(seg_id)
                pending = pending[:0]
                speech, in_speech, previewed = [], False, False
                preroll.clear()
                continue

            pending = np.concatenate((pending, chunk))
            threshold = 10 ** (cfg["gate_db"] / 20)
            pause_frames = max(3, int(cfg["pause_ms"] / 1000 / FRAME_S))
            max_frames = int(cfg["max_segment_s"] / FRAME_S)

            n_frames = len(pending) // FRAME
            for i in range(n_frames):
                frame = pending[i * FRAME:(i + 1) * FRAME]
                rms = float(np.sqrt(np.mean(frame * frame)))
                loud = rms > threshold
                now = time.monotonic()
                if now - last_level > 0.1:
                    last_level = now
                    self.level.emit(20 * np.log10(max(rms, 1e-5)))
                if not in_speech:
                    preroll.append(frame)
                    if loud:
                        in_speech, speech = True, list(preroll)
                        preroll.clear()
                        silence, voiced, partial_at, previewed = 0, 1, 0, False
                        seg_id = self._next_id
                        self._next_id += 1
                    continue
                speech.append(frame)
                if loud:
                    voiced += 1
                    silence = 0
                else:
                    silence += 1
                if silence >= pause_frames or len(speech) >= max_frames:
                    self._finish(seg_id, speech, voiced, previewed)
                    speech, in_speech, previewed = [], False, False
            pending = pending[n_frames * FRAME:]

            # Live preview while someone is still talking.
            if (in_speech and cfg["live_preview"] and q.qsize() < 8
                    and voiced * FRAME_S >= 0.6
                    and (len(speech) - partial_at) * FRAME_S >= float(cfg["preview_interval"])):
                partial_at = len(speech)
                result = self._transcribe(np.concatenate(speech), final=False)
                if result:
                    previewed = True
                    self.partial.emit(seg_id, result["text"] + " …", result["tag"])

        if self._capture:
            self._capture.stop()
            self._capture = None

    def _finish(self, seg_id, frames, voiced, previewed):
        result = None
        if voiced * FRAME_S >= MIN_VOICED_S:
            result = self._transcribe(np.concatenate(frames), final=True)
        if result:
            self.final.emit(seg_id, result)
        elif previewed:
            self.dropped.emit(seg_id)

    # ---- whisper ---------------------------------------------------------
    def _allowed(self):
        return [s.strip().lower() for s in self.cfg["languages"].split(",") if s.strip()]

    @staticmethod
    def _pick(allowed, lang, all_probs):
        if allowed and all_probs:
            probs = dict(all_probs)
            lang = max(allowed, key=lambda code: probs.get(code, 0.0))
        return lang

    def _transcribe(self, audio, final):
        cfg = self.cfg
        try:
            allowed = self._allowed()
            # (When English is hidden we detect first instead, so English costs almost nothing.)
            if (self._on_cpu and cfg["translate"] and cfg["show_same_language"]
                    and len(allowed) != 1):
                # CPU fast path: one pass instead of two. Asking Whisper to "translate"
                # English simply yields the English text, so no separate detection pass.
                text, info = self._decode(audio, None, "translate", final)
                lang = self._pick(allowed, info.language, info.all_language_probs)
                foreign = lang != "en"
                if not foreign and not cfg["show_same_language"]:
                    return None
                translate = foreign
            else:
                if len(allowed) == 1:
                    lang = allowed[0]
                else:
                    lang, _prob, all_probs = self._model.detect_language(audio)
                    lang = self._pick(allowed, lang, all_probs)
                foreign = lang != "en"
                if not foreign and not cfg["show_same_language"]:
                    return None
                translate = foreign and cfg["translate"]
                text, _ = self._decode(audio, lang, "translate" if translate else "transcribe",
                                       final)
            if not text:
                return None
            original = ""
            if final and translate and cfg["show_original"]:
                original = self._decode(audio, lang, "transcribe", True)[0]
            tag = lang.upper() + ("→EN" if translate else "")
            return {"text": text, "original": original, "lang": lang,
                    "translated": translate, "tag": tag}
        except Exception as e:  # noqa: BLE001
            self.status.emit(f"Transcription error: {e}")
            return None

    def _decode(self, audio, lang, task, final):
        segments, info = self._model.transcribe(
            audio, language=lang, task=task,
            beam_size=5 if final else 1,
            temperature=(0.0, 0.4) if final else 0.0,
            condition_on_previous_text=False,
            without_timestamps=True,
            vad_filter=final,
            vad_parameters={"min_silence_duration_ms": 400} if final else None,
            initial_prompt=(self.cfg["hints"].strip() or None),
        )
        parts = []
        for s in segments:
            if s.no_speech_prob > 0.6 and s.avg_logprob < -0.8:
                continue
            if s.avg_logprob < (-1.4 if final else -1.0):
                continue
            parts.append(s.text.strip())
        text = " ".join(p for p in parts if p).strip()
        low = text.lower()
        if (any(j in low for j in JUNK) or low.strip(" .!?…") in ("you", "")
                or not any(ch.isalnum() for ch in text)):
            return "", info
        return text, info
