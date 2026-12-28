"""Splits captured audio into utterances and turns them into subtitles.

Speech in the user's own language is transcribed. Anything else is translated
into the user's language: directly by Whisper when that language is English,
otherwise by transcribing and then translating the text (see translate.py).
"""
import glob
import os
import queue
import threading
import time
from collections import deque

import numpy as np
from PySide6.QtCore import QObject, Signal

from . import downloads, storage, winsys
from .audio_capture import SAMPLE_RATE, AudioCapture
from .i18n import tr
from .languages import base

FRAME = 512  # 32 ms, the frame size the voice detector expects
FRAME_S = FRAME / SAMPLE_RATE
PREROLL_FRAMES = 10
MIN_VOICED_S = 0.25

WHISPER_REPOS = {"small": "Systran/faster-whisper-small", "medium": "Systran/faster-whisper-medium",
                 "large-v3": "Systran/faster-whisper-large-v3",
                 "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo"}
WHISPER_FILES = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]

# Things Whisper likes to invent when handed noise or near-silence.
JUNK = ("thanks for watching", "thank you for watching", "subtitles by", "amara.org",
        "please subscribe", "like and subscribe", "字幕", "請不吝點贊", "明镜", "点赞",
        "sous-titres", "sous-titrage", "untertitel", "subtítulos", "продолжение следует")


RETRY_S = 20  # how often a failed download is tried again

# How much sound the speech model is handed for one sentence. Whisper pads whatever it gets to
# 30 seconds, and most of its work goes into listening to that padding. Handing it the sentence
# plus a second instead gives the same text for a fraction of the work (tests/results, the
# "window" runs). 0 frames = leave the model's own 30 seconds alone.
FRAMES_PER_S = 100
_window = {"min_frames": 0, "pad_frames": 0}


def fit_window(seconds, pad_seconds=3.0):
    """Hand the speech model each sentence plus `pad_seconds` of silence, `seconds` at least.

    The silence matters: without a little of it after the last word the model does not notice
    the sentence has ended and says it again.
    """
    _window["min_frames"] = int(max(0.0, float(seconds)) * FRAMES_PER_S)
    _window["pad_frames"] = int(max(0.0, float(pad_seconds)) * FRAMES_PER_S)
    try:
        import faster_whisper.transcribe as fwt
        if getattr(fwt.pad_or_trim, "fitted", False):
            return True
        full = fwt.pad_or_trim

        def pad_or_trim(array, length=3000, *, axis=-1):
            low = _window["min_frames"]
            if low and length == 3000:
                have = array.shape[axis]
                length = min(3000, max(low, -(-have // FRAMES_PER_S) * FRAMES_PER_S + _window["pad_frames"]))
            return full(array, length, axis=axis)

        pad_or_trim.fitted = True
        fwt.pad_or_trim = pad_or_trim
        return True
    except Exception:  # noqa: BLE001
        return False  # a different version of the speech library: it keeps its 30 seconds


def _add_cuda_dll_dirs():
    from . import gpu_runtime
    gpu_runtime.add_dll_dirs()


def describe_error(error):
    """An error as it may appear in the status line and the log.

    Failures from the system or the speech libraries (no memory, a missing file, a GPU fault)
    keep their message. Anything else is reduced to its type, so that text being worked on
    can never travel into the log inside an error message.
    """
    if isinstance(error, (OSError, RuntimeError, MemoryError)):
        return f"{type(error).__name__}: {str(error)[:300]}"
    return type(error).__name__


def _cuda_available():
    """True when an NVIDIA card can be used (so "auto" never downloads GPU files for nothing)."""
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:  # noqa: BLE001
        return False


def says_it_twice(text):
    """True when a stretch of the text comes back word for word: the model looping, not a person."""
    text = " ".join(text.lower().split())
    span = 25 if text.isascii() else 12  # one character says more in Chinese, Japanese or Korean
    return any(text.find(text[i:i + span], i + span) >= 0 for i in range(0, len(text) - 2 * span + 1, 3))


# A short phrase this many times in a row is the model, not a person. On the gameplay recordings
# people repeated a word 3 to 5 times; a stuck model wrote it 53 to 112 times (it goes on until
# its room for one sentence is full), and what was really said then was once or nothing.
RUNAWAY = 10


def _cut_repeats(items, key, long_unit, max_unit, runaway_unit=1):
    """items with any unit of 1..max_unit items that comes back again and again cut short.

    runaway_unit: the shortest unit the RUNAWAY rule applies to. Where items are single
    characters it is 2: one character many times is laughter ("哈哈哈哈哈哈"), and three of it
    read as one laugh, not as a word said three times.
    """
    out, i, n = [], 0, len(items)
    while i < n:
        for size in range(1, min(max_unit, (n - i) // 2) + 1):  # shortest first: the true repeat
            unit = key[i:i + size]
            if not any(unit) or "".join(unit).isdigit():  # the zeros of 10000 are a number
                continue
            count = 1
            while key[i + count * size:i + (count + 1) * size] == unit:
                count += 1
            # A whole phrase twice in a row is the model stuttering: keep one. A word or two may
            # really have been shouted several times ("behind, behind, behind"): keep three,
            # unless it comes so often that it can only be the model stuck: keep one.
            stuck = count >= RUNAWAY and size >= runaway_unit
            keep = 1 if size >= long_unit or stuck else 3
            if count > keep:
                out += items[i:i + size * keep]
                if not stuck:  # a stuck model breaks off anywhere: its last copy closes nothing
                    out[-1] = items[i + size * count - 1]  # the last copy carries the closing punctuation
                i += size * count
                break
        else:
            out.append(items[i])
            i += 1
    return out


def tidy_repeats(text):
    """The text with runaway repetition cut short.

    Speech models get stuck: "I know, I know, I know" becomes forty of them, or a whole sentence
    comes out twice. Gamers also really do repeat themselves, so short repeats are kept up to
    three times; only the excess goes. From RUNAWAY copies on it is the model alone, and one
    copy stays: three would read as if the word had been said three times.
    """
    words = text.split()
    if len(words) >= 4:
        key = [w.strip(".,!?…;:\"'“”‘’()[]-—。，！？、").lower() for w in words]
        kept = _cut_repeats(words, key, 4, 40)
        # Cut at the very end, the text would stop on the comma between two copies.
        return text if len(kept) == len(words) else " ".join(kept).rstrip(",，、 ")
    if len(text) >= 8 and not text.isascii():  # Chinese, Japanese: no spaces between words
        chars = list(text)
        kept = _cut_repeats(chars, [c if c.isalnum() else "" for c in chars], 6, 40, runaway_unit=2)
        return text if len(kept) == len(chars) else "".join(kept).rstrip(",，、 ")
    return text


def allowed_languages(cfg):
    """Languages detection may choose from. Empty list = any language.

    The user's own language is always included, so listing just "fr" means
    "my language plus French", never "everything is French".
    """
    listed = [s.strip().lower() for s in str(cfg["languages"]).split(",") if s.strip()]
    if not listed:
        return []
    mine = base(cfg["my_language"])
    return [mine] + [code for code in listed if code != mine]


class Transcriber:
    """Whisper model plus the transcribe/translate decision. No Qt, no threads."""

    def __init__(self, cfg, on_status=lambda text, kind=None: None, on_progress=None):
        self.cfg = cfg
        self.on_status = on_status
        self.on_progress = on_progress
        self.model = None
        self.on_cpu = False
        self.on_dml = False  # experimental: the encoder on any DirectX 12 card (see dml.py)
        self.retryable = False  # the last failure was a download problem worth trying again
        self.problem = ""  # which one: 'space', 'offline', 'server' (downloads.kind_of), '' = none or another
        self.gpu_failed = False  # the graphics card was asked for and could not be used
        self.tidied = 0  # sentences in which runaway repetition was cut short
        self.unsure = 0  # sounds dropped because the model could not tell what language they were
        self._key = None
        self._translator = None
        self._opencc = {}
        self._rushed = False

    def load(self):
        cfg = self.cfg
        key = (cfg["model"], cfg["device"], cfg["cpu_threads"])
        if self.model is not None and self._key == key:
            self._set_window()
            return True
        self.model = None
        self.gpu_failed = False
        self.problem = ""
        from faster_whisper import WhisperModel

        attempts = []
        if cfg["device"] == "cuda" or (cfg["device"] == "auto" and _cuda_available()):
            # int8_float16 needs about half the VRAM of float16 at the same speed,
            # which matters when a game is already using most of the card.
            attempts.append(("cuda", "int8_float16"))
        if cfg["device"] == "dml":
            attempts.append(("dml", "int8"))
        if cfg["device"] in ("auto", "cpu"):
            attempts.append(("cpu", "int8"))
        self.on_status(tr("Loading speech model “{}”… (the first run downloads it)").format(cfg["model"]),
                       "loading")
        error = None
        for device, compute in attempts:
            try:
                if device == "cuda":
                    from . import gpu_runtime
                    gpu_runtime.ensure(self.on_status, self.on_progress)
                path = downloads.model_dir(WHISPER_REPOS.get(cfg["model"], cfg["model"]), WHISPER_FILES,
                                           ["model.bin"], tr("speech model"), self.on_progress)
                model = WhisperModel(path, device="cpu" if device == "dml" else device,
                                     compute_type=compute, cpu_threads=int(cfg["cpu_threads"]))
                if device == "dml":
                    from . import dml
                    dml.attach(model, dml.Encoder(
                        dml.encoder_file(cfg["model"], tr("speech model"), self.on_progress),
                        cfg["dml_adapter"]))
                # Warm up; this is also where missing GPU libraries would surface.
                list(model.transcribe(np.zeros(SAMPLE_RATE, dtype=np.float32), language="en")[0])
                self.model, self._key = model, key
                self.on_cpu = device == "cpu"
                self.on_dml = device == "dml"
                self._set_window()
                # On CPU, run below normal priority so the game always gets the cores first.
                # (With DirectML the writing half of the model still runs on the processor.)
                winsys.set_own_priority(below_normal=self.on_cpu or self.on_dml)
                self.on_status(tr("Speech model ready on CPU (slower)") if self.on_cpu
                               else tr("Speech model ready on GPU"))
                return True
            except Exception as e:  # noqa: BLE001
                error = e
        # No internet or a full disk can be put right by the user: the engine keeps retrying those.
        self.problem = downloads.kind_of(error)
        self.retryable = bool(self.problem)
        # The card itself (driver, memory) said no: the main window offers the processor instead.
        self.gpu_failed = not self.retryable and bool(attempts) and attempts[-1][0] in ("cuda", "dml")
        self.on_status(tr("Could not load the speech model: {}").format(downloads.explain(error)), "error")
        return False

    def _set_window(self):
        """On the processor the model is handed a window fitted to the sentence: a third of the work
        for the same text. On a graphics card the work is small either way and the full 30 seconds
        were slightly more accurate, so it keeps them (tests/results, the "window" runs)."""
        cfg = self.cfg
        # (The DirectML encoder file only takes the full 30 seconds.)
        fitted = self.on_cpu or (cfg["window_on_gpu"] and not self.on_dml)
        fit_window(cfg["window_s"] if fitted else 0, cfg["window_pad_s"])

    # ---- language ----------------------------------------------------------
    @staticmethod
    def _pick(allowed, lang, all_probs):
        if allowed and all_probs:
            probs = dict(all_probs)
            lang = max(allowed, key=lambda code: probs.get(code, 0.0))
        return lang

    def _unsure(self, allowed, all_probs):
        """True when the model cannot tell what language this is: most likely not speech at all.

        Real speech, even two words of it, is nearly always recognised as its language with
        confidence. A gunshot, music or a grunt gets a spread of guesses over unrelated languages,
        and whatever "translation" follows is made up. With expected languages set, their share of
        the guess is what counts; without, the single best guess.
        """
        threshold = float(self.cfg["language_sure"]) if self.cfg["hide_unclear"] else 0.0
        probs = dict(all_probs or [])
        if threshold <= 0 or not probs:
            return False
        sure = sum(probs.get(code, 0.0) for code in allowed) if allowed else max(probs.values())
        if sure < threshold:
            self.unsure += 1
            return True
        return False

    def _detect(self, audio):
        """Which language is this? Returns (best guess, [(language, probability), ...])."""
        if self.on_dml:
            # One run of the encoder instead of two: transcribe() works the language out before
            # it writes anything (the writing only starts when its result is read), from the same
            # sound picture the writing then uses, and the DirectML encoder keeps its last result.
            try:
                _unread, info = self.model.transcribe(
                    audio, language=None, without_timestamps=True, condition_on_previous_text=False,
                    vad_filter=True, vad_parameters={"min_silence_duration_ms": 400})
                if info.all_language_probs:
                    return info.language, info.all_language_probs
            except Exception:  # noqa: BLE001
                pass
        lang, _prob, all_probs = self.model.detect_language(audio)
        return lang, all_probs

    def _text_translator(self):
        if self._translator is None:
            from .translate import TextTranslator
            self._translator = TextTranslator(self.cfg, self.on_status, self.on_progress)
        return self._translator

    def needs_text_translation(self):
        cfg = self.cfg
        return bool(cfg["translate"]) and (base(cfg["my_language"]) != "en" or "turbo" in cfg["model"])

    def preload(self):
        """Load (and on first run download) the text-translation model up front. False if that failed."""
        if not self.needs_text_translation():
            return True
        try:
            self._text_translator().translate("hello", "en", "fr")
            return True
        except Exception as e:  # noqa: BLE001
            self.problem = downloads.kind_of(e)
            self.retryable = bool(self.problem)
            self.on_status(tr("Could not load the translation model: {}").format(downloads.explain(e)),
                           "error")
            return False

    # ---- main entry --------------------------------------------------------
    def process(self, audio, final=True, rushed=False):
        """Returns {text, original, lang, translated, tag} or None for nothing to show.
        `rushed`: the PC is behind, so do it the faster, slightly less careful way."""
        cfg = self.cfg
        mine = base(cfg["my_language"])
        self._rushed = bool(rushed)
        try:
            allowed = allowed_languages(cfg)
            # CPU fast path: one pass instead of two. Asking Whisper to "translate"
            # English simply yields the English text, so no separate detection pass.
            # (When own-language speech is hidden we detect first, so it costs almost nothing.)
            # The turbo model was never trained to translate, so it always takes the two-step path.
            direct = mine == "en" and "turbo" not in cfg["model"]
            if (self.on_cpu and direct and cfg["translate"] and cfg["show_same_language"]
                    and len(allowed) != 1):
                text, info = self._decode(audio, None, "translate", final)
                lang = self._pick(allowed, info.language, info.all_language_probs)
                if not text or self._unsure(allowed, info.all_language_probs):
                    return None
                return self._result(text, "", lang, lang != "en")

            if len(allowed) == 1:
                lang = allowed[0]
            else:
                lang, all_probs = self._detect(audio)
                if self._unsure(allowed, all_probs):
                    return None
                lang = self._pick(allowed, lang, all_probs)
            foreign = lang != mine
            if not foreign and not cfg["show_same_language"]:
                return None
            if not foreign or not cfg["translate"]:
                text, _ = self._decode(audio, lang, "transcribe", final)
                return self._result(text, "", lang, False) if text else None
            if direct:
                text, _ = self._decode(audio, lang, "translate", final)
                if not text:
                    return None
                original = ""
                if final and cfg["show_original"]:
                    original = self._decode(audio, lang, "transcribe", True)[0]
                return self._result(text, original, lang, True)
            # Two steps: write it down in the spoken language, then translate the text.
            original, _ = self._decode(audio, lang, "transcribe", final)
            if not original:
                return None
            text = self._text_translator().translate(
                original, lang, mine, beam=int(cfg["rush_text_beam"]) if self._rushed else None)
            if not text:
                return self._result(original, "", lang, False)
            return self._result(text, original if cfg["show_original"] else "", lang, True)
        except Exception as e:  # noqa: BLE001
            self.on_status(tr("Transcription error: {}").format(describe_error(e)))
            return None

    def _result(self, text, original, lang, translated):
        mine = self.cfg["my_language"]
        if base(mine) == "zh" and (translated or lang == "zh"):
            text = self._chinese_script(text, mine)
        tag = lang.upper() + (f"→{base(mine).upper()}" if translated else "")
        return {"text": text, "original": original, "lang": lang,
                "translated": translated, "tag": tag}

    def _chinese_script(self, text, mine):
        """Show Chinese in the script the user picked (Traditional for zh-TW)."""
        try:
            import opencc
            kind = "s2twp" if mine == "zh-TW" else "t2s"
            if kind not in self._opencc:
                self._opencc[kind] = opencc.OpenCC(kind)
            return self._opencc[kind].convert(text)
        except Exception:  # noqa: BLE001
            return text

    def _decode(self, audio, lang, task, final):
        text, info = self._decode_once(audio, lang, task, final)
        tidy = tidy_repeats(text)
        if tidy != text:
            self.tidied += 1
        return tidy, info

    def _decode_once(self, audio, lang, task, final):
        # Hints are English vocabulary; they only help when the output is English.
        hints = self.cfg["hints"].strip() if (task == "translate" or lang == "en") else ""
        segments, info = self.model.transcribe(
            audio, language=lang, task=task,
            beam_size=(int(self.cfg["rush_speech_beam"]) if self._rushed else 5) if final else 1,
            temperature=(0.0, 0.4) if final else 0.0,
            condition_on_previous_text=False,
            # 0 unless the experimental repeat guard is switched on (see config.py).
            no_repeat_ngram_size=int(self.cfg["repeat_guard"]),
            without_timestamps=True,
            vad_filter=final,
            vad_parameters={"min_silence_duration_ms": 400} if final else None,
            initial_prompt=hints or None,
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


class VoiceDetector:
    """Streaming Silero voice-activity detector (the model bundled with faster-whisper).

    Speech is detected by what it sounds like, not how loud it is, so quiet
    talkers are caught and keyboard clatter or game noise is not.
    """

    CONTEXT = 64

    def __init__(self):
        import faster_whisper
        import onnxruntime
        path = glob.glob(os.path.join(os.path.dirname(faster_whisper.__file__),
                                      "assets", "silero_vad*.onnx"))[0]
        opts = onnxruntime.SessionOptions()
        opts.inter_op_num_threads = 1
        opts.intra_op_num_threads = 1
        opts.log_severity_level = 4
        self._session = onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"],
                                                     sess_options=opts)
        self.reset()

    def reset(self):
        self._h = np.zeros((1, 1, 128), dtype=np.float32)
        self._c = np.zeros((1, 1, 128), dtype=np.float32)
        self._context = np.zeros(self.CONTEXT, dtype=np.float32)
        self._peak = 0.0

    def probabilities(self, frames):
        """frames: (k, 512) float32 -> speech probability per frame."""
        # Automatic gain: scale towards a normal speaking level so very quiet
        # voices look the same to the detector as loud ones.
        scaled = np.empty_like(frames)
        for i, frame in enumerate(frames):
            # Fast release (about a second) so a quiet voice right after a loud one is still heard.
            self._peak = max(float(np.abs(frame).max()), self._peak * 0.97)
            scaled[i] = frame * min(0.25 / max(self._peak, 1e-6), 3000.0)
        np.clip(scaled, -1.0, 1.0, out=scaled)
        context = np.concatenate((self._context[None, :], scaled[:-1, -self.CONTEXT:]))
        self._context = scaled[-1, -self.CONTEXT:].copy()
        out, self._h, self._c = self._session.run(
            None, {"input": np.concatenate((context, scaled), axis=1), "h": self._h, "c": self._c})
        return out.reshape(-1)


def pause_s(cfg):
    """The silence that ends a sentence, in seconds (it is part of every finished sentence)."""
    return float(cfg["pause_ms"]) / 1000


def spoken_s(audio, cfg):
    """About how many seconds of a finished sentence are speech: its length without the lead-in
    kept before the first word and the pause that ended it."""
    return len(audio) / SAMPLE_RATE - PREROLL_FRAMES * FRAME_S - pause_s(cfg)


class Segmenter:
    """Cuts a stream of audio chunks into utterances using voice-activity detection."""

    def __init__(self, cfg):
        self.cfg = cfg
        self._next_id = 1
        self.level_db = -100.0
        self.position = 0  # samples consumed so far
        self._vad = VoiceDetector()
        self.reset()

    def reset(self):
        self._vad.reset()
        self._pending = np.zeros(0, dtype=np.float32)
        self._preroll = deque(maxlen=PREROLL_FRAMES)
        self._speech = []
        self.active = False
        self.seg_id = 0
        self.seg_start = 0
        self._silence = 0
        self.voiced = 0

    @property
    def length_frames(self):
        return len(self._speech)

    def audio(self):
        return np.concatenate(self._speech)

    def feed(self, chunk):
        """Returns finished utterances as (seg_id, start_sample, audio or None-if-too-short)."""
        cfg = self.cfg
        done = []
        self._pending = np.concatenate((self._pending, chunk))
        floor = 10 ** (cfg["gate_db"] / 20)  # anything quieter than this is ignored outright
        pause_frames = max(3, int(cfg["pause_ms"] / 1000 / FRAME_S))
        max_frames = int(cfg["max_segment_s"] / FRAME_S)
        n_frames = len(self._pending) // FRAME
        if not n_frames:
            return done
        frames = self._pending[:n_frames * FRAME].reshape(n_frames, FRAME)
        levels = np.sqrt(np.mean(frames * frames, axis=1))
        # Pure silence (what Discord plays when nobody talks) costs nothing.
        probs = self._vad.probabilities(frames) if levels.max() > floor else np.zeros(n_frames)
        for i in range(n_frames):
            frame = frames[i]
            self.level_db = 20 * np.log10(max(float(levels[i]), 1e-5))
            loud = levels[i] > floor and probs[i] >= (0.35 if self.active else 0.5)
            self.position += FRAME
            if not self.active:
                self._preroll.append(frame)
                if loud:
                    self.active, self._speech = True, list(self._preroll)
                    self.seg_start = self.position - FRAME * len(self._speech)
                    self._preroll.clear()
                    self._silence, self.voiced = 0, 1
                    self.seg_id = self._next_id
                    self._next_id += 1
                continue
            self._speech.append(frame)
            if loud:
                self.voiced += 1
                self._silence = 0
            else:
                self._silence += 1
            if self._silence >= pause_frames or len(self._speech) >= max_frames:
                ok = self.voiced * FRAME_S >= MIN_VOICED_S
                done.append((self.seg_id, self.seg_start, self.audio() if ok else None))
                self._speech, self.active = [], False
        self._pending = self._pending[n_frames * FRAME:]
        return done


class Engine(QObject):
    status = Signal(str)
    partial = Signal(int, str, str)   # id, text, tag
    final = Signal(int, dict)         # id, {text, original, lang, translated, tag}
    dropped = Signal(int)             # a previewed utterance turned out to be nothing
    level = Signal(float)             # input level in dBFS, for the settings meter
    progress = Signal(str, int, int)  # download label, MB done, MB total (0 total = finished)
    heard = Signal()                  # speech was detected (even if nothing was shown)
    behind = Signal(int)              # sentences skipped so far because this PC could not keep up
    hurried = Signal(int, int)        # while behind: sentences done the fast way, short sounds left out
    state = Signal(str, str)          # loading / listening / waiting / error, with its message

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.paused = False
        self.transcriber = Transcriber(cfg, self._status, self._on_progress)
        self.speakers = None
        self._stop = threading.Event()
        self._thread = None
        self._capture = None
        # One worker at a time loads models and listens. A new worker waits here until the one
        # before it has finished, so two never download into the same file or load a model twice.
        self._turn = threading.Lock()

    def start(self):
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(self._stop, queue.Queue()),
                                        name="engine", daemon=True)
        self._thread.start()

    def stop(self, wait_s=20.0):
        self._stop.set()
        if self._capture:
            self._capture.stop()
            self._capture = None
        if self._thread:
            self._thread.join(timeout=wait_s)
            self._thread = None

    def _status(self, text, kind=None):
        self.status.emit(text)
        if kind:
            self.state.emit(kind, text)

    def _on_progress(self, label, done, total):
        self.progress.emit(label, done >> 20, (total + (1 << 20) - 1) >> 20)

    def reset_speakers(self):
        if self.speakers:
            self.speakers.reset()

    def _speaker(self, audio):
        if not self.cfg["speaker_labels"]:
            return 0
        try:
            if self.speakers is None:
                from .speakers import SpeakerTracker
                self.speakers = SpeakerTracker(on_progress=self._on_progress)
            return self.speakers.identify(audio)
        except Exception as e:  # noqa: BLE001
            self.status.emit(tr("Transcription error: {}").format(describe_error(e)))
            return 0

    def restart(self):
        # Called from the window when a setting changes. It must not wait for the old worker
        # (that froze the window for 20 seconds when a download was running): the old one is
        # told to stop, and the new one takes over as soon as it has (see _turn).
        self.stop(wait_s=0.2)
        self.start()

    def _run(self, stop, q):
        with self._turn:
            if stop.is_set():
                return
            downloads.stop_when(stop.is_set)
            try:
                self._work(stop, q)
            except downloads.Cancelled:
                pass  # stopped in the middle of a download; the next worker carries on from there
            finally:
                capture, self._capture = self._capture, None
                if capture:
                    capture.stop()

    def _settle(self):
        """Bring downloads that are still somewhere else to the folder now chosen for them: after
        the person picked another drive, or what a file in use held back last time. Runs before
        anything is loaded, in the one worker that downloads, so nothing else is writing them."""
        try:
            if storage.waiting():
                self._status(tr("Moving the downloaded files to {}…").format(storage.folder()), "loading")
                storage.gather(downloads._check_stop)
            # The places that still hold something stay in the settings; one that is empty is
            # forgotten, and saved as forgotten, so no later start or uninstall looks there again.
            left = [p for p in storage.waiting() if os.path.normcase(p) != os.path.normcase(storage.HOME)]
            if left != list(self.cfg["storage_left"]):
                self.cfg["storage_left"] = left
                storage.use(self.cfg["storage_dir"], left)
                if hasattr(self.cfg, "save"):
                    self.cfg.save()
        except Exception:  # noqa: BLE001 - whatever stays behind goes on working from where it is
            pass

    def _work(self, stop, q):
        t = self.transcriber
        self._settle()
        while not stop.is_set():
            # A translation model that will not load does not stop own-language subtitles,
            # unless it is a download problem: then wait for it like for the speech model.
            if t.load() and (t.preload() or not t.retryable):
                break
            if not t.retryable or stop.wait(RETRY_S):
                return
        if stop.is_set():
            return
        cfg = self.cfg
        # Every piece of sound is stamped with the moment it arrived, so that the loop below
        # knows how far behind the present it is working.
        self._capture = AudioCapture(lambda chunk: q.put((time.monotonic(), chunk)), self._status,
                                     exe_name=cfg["source_exe"], capture_all=cfg["capture_all"])
        self._capture.start()
        seg = Segmenter(cfg)
        previewed = set()
        preview_at = 0
        last_level = 0.0
        skipped = rushed = left_out = 0

        while not stop.is_set():
            try:
                arrived, chunk = q.get(timeout=0.2)
            except queue.Empty:
                continue
            if self.paused:
                if seg.active and seg.seg_id in previewed:
                    self.dropped.emit(seg.seg_id)
                seg.reset()
                continue

            was_active = seg.active
            for seg_id, _start, audio in seg.feed(chunk):
                # A PC that cannot keep up (a busy processor, a game using every core) used to
                # fall further and further behind, to subtitles a minute old. What it does about
                # it now, mildest first (each can be switched off, see config.py):
                late = time.monotonic() - arrived
                limit = float(cfg["max_late_s"])
                hurry = late > float(cfg["behind_after_s"])
                if audio is None:
                    pass
                elif limit > 0 and late > limit:
                    # too old to be worth showing: leaving it out costs nothing and brings the
                    # next ones back to the present
                    audio = None
                    skipped += 1
                    self.behind.emit(skipped)
                elif hurry and cfg["drop_short_when_behind"] and spoken_s(audio, cfg) < float(cfg["short_sound_s"]):
                    # a single word or a noise: the first thing to go
                    audio = None
                    left_out += 1
                    self.hurried.emit(rushed, left_out)
                elif hurry and cfg["rush_when_behind"]:
                    rushed += 1
                    self.hurried.emit(rushed, left_out)
                result = None
                if audio is not None:
                    quick = hurry and bool(cfg["rush_when_behind"])
                    result = (self.transcriber.process(audio, final=True, rushed=True) if quick
                              else self.transcriber.process(audio, final=True))
                if result:
                    result["speaker"] = self._speaker(audio)
                    # how long after the sentence ended (the pause that ends it included)
                    result["late_s"] = time.monotonic() - arrived + pause_s(cfg)
                    self.final.emit(seg_id, result)
                elif seg_id in previewed:
                    self.dropped.emit(seg_id)
                previewed.discard(seg_id)
            if seg.active and not was_active:
                preview_at = 0
                self.heard.emit()
            now = time.monotonic()
            if now - last_level > 0.1:
                last_level = now
                self.level.emit(seg.level_db)

            # Live preview while someone is still talking.
            if (seg.active and cfg["live_preview"] and q.qsize() < 8
                    and seg.voiced * FRAME_S >= 0.6
                    and (seg.length_frames - preview_at) * FRAME_S >= float(cfg["preview_interval"])):
                preview_at = seg.length_frames
                result = self.transcriber.process(seg.audio(), final=False)
                if result:
                    previewed.add(seg.seg_id)
                    self.partial.emit(seg.seg_id, result["text"] + " …", result["tag"])

        if self._capture:
            self._capture.stop()
            self._capture = None
