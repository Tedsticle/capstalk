"""Settings stored as JSON next to the app."""
import json
import os
import sys
import threading

from .appinfo import APP_ID, OLD_APP_ID

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _data_dir():
    """Running from source keeps settings next to the code; the packaged app uses the user profile."""
    if not getattr(sys, "frozen", False):
        return APP_DIR
    base = os.environ.get("APPDATA", APP_DIR)
    new, old = os.path.join(base, APP_ID), os.path.join(base, OLD_APP_ID)
    if not os.path.exists(new) and os.path.isdir(old):
        # Installed under the old name: keep the settings and the gigabytes of downloaded models.
        try:
            os.rename(old, new)
        except OSError:
            pass  # the old version is still running; start fresh rather than fail
    return new


DATA_DIR = _data_dir()
os.makedirs(DATA_DIR, exist_ok=True)
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
LOG_DIR = os.path.join(DATA_DIR, "transcripts")

DEFAULTS = {
    # overlay window
    "x": None, "y": None, "w": 640, "h": 300,
    "font_family": "Segoe UI", "font_size": 15, "bold": True,
    "text_color": "#FFFFFF", "accent_color": "#7CD4FF",
    "bg_opacity": 45, "outline": True,
    "anchor": "bottom", "max_messages": 6,
    "decay_seconds": 12.0, "fade_seconds": 1.5,
    "show_tag": True, "show_original": False,
    "show_same_language": True, "show_status": True,
    # audio
    "source_exe": "Discord.exe", "capture_all": False,
    "gate_db": -70, "pause_ms": 600, "max_segment_s": 14,
    # transcription
    "model": "large-v3", "device": "auto", "cpu_threads": 4,
    # Experimental: device "dml" runs the speech model's encoder on any DirectX 12 graphics card
    # (AMD, Intel) through DirectML. dml_adapter is the card's number, -1 = the one with most memory.
    "dml_adapter": -1,
    "my_language": "en", "languages": "zh", "translate": True, "live_preview": True,
    "preview_interval": 2.5,
    # On the processor the speech model is handed the sentence plus window_pad_s of silence,
    # window_s at least, instead of its usual 30 seconds: a third of the work for the same text.
    # window_s 0 = always the full 30. On a graphics card it keeps the 30 unless window_on_gpu.
    "window_s": 10, "window_pad_s": 3, "window_on_gpu": False,
    # Experimental, off: forbid the speech model from saying the same run of this many word pieces
    # twice. At 8 it stopped runaway repetition and recovered what was said after it, but it also
    # turned one real sentence of 1,500 into dots, for a reason not yet understood.
    "repeat_guard": 0,
    # "Hide unclear sounds": when on, a sound is shown only if the model is at least
    # language_sure (0-1) certain that it is speech in a language the user expects.
    "hide_unclear": False, "language_sure": 0.5,
    # When the PC cannot keep up (a busy processor, a game using every core), in this order:
    # once it is behind_after_s behind it works faster and a little less carefully
    # (rush_when_behind) and leaves out sounds with less than short_sound_s of speech in them,
    # single words and noises (drop_short_when_behind); a sentence it only gets to max_late_s
    # after it ended is skipped. max_late_s 0 = never skip: everything is shown, however late.
    "max_late_s": 20, "rush_when_behind": True, "drop_short_when_behind": True,
    "behind_after_s": 3, "short_sound_s": 1.0,
    # how the faster way works (see the "rush" runs in tests/results)
    "rush_speech_beam": 1, "rush_text_beam": 1,
    # overlay: after the language tag, how many seconds after the sentence its subtitle appeared
    "show_delay": False,
    "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cpu",
    "mt_big": False,  # the bigger translation model on an NVIDIA card (translate.model_of)
    # game vocabulary: empty unless the user picks a game (see vocab.py)
    "hints": "",
    # hotkeys
    "hotkey_toggle": "Ctrl+Alt+T", "hotkey_edit": "Ctrl+Alt+E",
    "hotkey_clear": "Ctrl+Alt+C", "hotkey_pause": "Ctrl+Alt+P",
    # misc
    "log_to_file": False, "speaker_labels": True,
    "config_version": 2, "setup_done": False, "ui_language": "en",
    # getting-started checklist: steps already ticked, and whether it has been completed and put away
    "checklist": [], "checklist_hidden": False,
    # update notice: look for new versions on start, and the version the user said "not now" to
    "check_updates": True, "update_dismissed": "",
    # the version whose "What is new" window this person has seen (see whatsnew.py)
    "seen_version": "",
    # the look of the windows: "system" (follow Windows), "light" or "dark" (see theme.py)
    "theme": "system",
    # Where the models and the NVIDIA libraries are kept: "" = with the settings, else a folder
    # the person chose (another drive when this one is full). storage_left: earlier folders that
    # still hold some of them, until they have been moved over (see storage.py).
    "storage_dir": "", "storage_left": [],
}


class Config:
    def __init__(self):
        self._lock = threading.Lock()
        self.data = dict(DEFAULTS)
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                saved = json.load(f)
            self.data.update({k: v for k, v in saved.items() if k in DEFAULTS})
            self._migrate(saved)
        except (OSError, ValueError):
            pass
        from . import storage  # here, not at the top: storage itself needs this module
        storage.use(self.data["storage_dir"], self.data["storage_left"])

    def _migrate(self, saved):
        """Bring settings saved by an older version up to date."""
        if saved.get("config_version", 1) < 2:
            # The loudness gate became a floor under a real voice detector.
            self.data["gate_db"] = DEFAULTS["gate_db"]
            # The user's own language is now a separate setting and always allowed.
            listed = [s.strip() for s in str(saved.get("languages", "")).split(",") if s.strip()]
            self.data["languages"] = ", ".join(code for code in listed if code != "en")
            self.data["log_to_file"] = bool(saved.get("log_to_file", False))
            self.data["setup_done"] = True  # existing users skip the first-run setup
            self.data["config_version"] = 2
            self.save()

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def save(self):
        with self._lock:
            tmp = CONFIG_PATH + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, CONFIG_PATH)
