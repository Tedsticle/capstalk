"""Settings stored as JSON next to the app."""
import json
import os
import sys
import threading

APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Running from source keeps settings next to the code; the packaged app uses the user profile.
DATA_DIR = (os.path.join(os.environ.get("APPDATA", APP_DIR), "DiscordTranslator")
            if getattr(sys, "frozen", False) else APP_DIR)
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
    "my_language": "en", "languages": "zh", "translate": True, "live_preview": True,
    "preview_interval": 2.5,
    "mt_model": "jncraton/m2m100_418M-ct2-int8", "mt_device": "cpu",
    "hints": "Hunt: Showdown, bounty, extraction, compound, boss lair, banish, clue, Butcher, Spider, Assassin, Scrapbeak, Rotjaw, Hellborn, Ursa Mortis, Meathead, Immolator, Hive, Armored, Grunt. Traits: Mithridatist, Whispersmith, Bulletgrubber, Packmule, Salveskin, Kiteskin, Hornskin, Blademancer, Beastface, Scopesmith, Necromancer, Quartermaster, Levering, Fanning, Bulwark, Greyhound, Lightfoot, Surefoot, Poltergeist, Magpie, Vulture, Serpent, Ghoul, Conduit, Catalyst, Physician, Dauntless, Martialist, Bloodless, Frontiersman, Gator Legs, Death Cheat, Corpse Seer, Blade Seer, Pitcher, Berserker, Assailant, Vigilant, Resilience, Relentless",
    # hotkeys
    "hotkey_toggle": "Ctrl+Alt+T", "hotkey_edit": "Ctrl+Alt+E",
    "hotkey_clear": "Ctrl+Alt+C", "hotkey_pause": "Ctrl+Alt+P",
    # misc
    "log_to_file": False, "speaker_labels": True,
    "config_version": 2, "setup_done": False, "ui_language": "en",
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
