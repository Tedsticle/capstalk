"""Settings window. Every control writes straight into the config and applies live."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFontComboBox,
                               QFormLayout, QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit,
                               QProgressBar, QPushButton, QSpinBox, QTabWidget, QVBoxLayout,
                               QWidget)


GPU_PRESET = {"model": "large-v3", "device": "cuda", "live_preview": False,
              "preview_interval": 2.5, "pause_ms": 600, "max_segment_s": 14}
CPU_PRESET = {"model": "small", "device": "cpu", "cpu_threads": 4, "live_preview": False,
              "preview_interval": 2.5, "pause_ms": 800, "max_segment_s": 20}


class SettingsWindow(QWidget):
    changed = Signal(str)          # config key
    edit_toggled = Signal(bool)
    test_message = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.setWindowTitle("Discord Translator – Settings")
        self.setMinimumWidth(460)
        self._geo = {}
        self._refreshers = []
        tabs = QTabWidget()
        tabs.addTab(self._overlay_tab(), "Overlay")
        tabs.addTab(self._messages_tab(), "Messages")
        tabs.addTab(self._audio_tab(), "Audio")
        tabs.addTab(self._speech_tab(), "Translation")
        tabs.addTab(self._hotkeys_tab(), "Hotkeys")
        root = QVBoxLayout(self)
        root.addWidget(tabs)
        self.status = QLabel("Starting…")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color: gray;")
        root.addWidget(self.status)

    # ---- control helpers -------------------------------------------------
    def _set(self, key, value):
        if self.cfg[key] != value:
            self.cfg[key] = value
            self.changed.emit(key)

    def _register(self, key, widget, setter):
        def refresh():
            widget.blockSignals(True)
            setter(self.cfg[key])
            widget.blockSignals(False)
        self._refreshers.append(refresh)

    def _apply_preset(self, values):
        self.cfg.data.update(values)
        for refresh in self._refreshers:
            refresh()
        self.changed.emit("device")

    def _spin(self, key, lo, hi, suffix="", step=1):
        w = QSpinBox()
        w.setRange(lo, hi)
        w.setSingleStep(step)
        w.setSuffix(suffix)
        w.setValue(int(self.cfg[key]))
        w.valueChanged.connect(lambda v: self._set(key, v))
        self._register(key, w, lambda v: w.setValue(int(v)))
        return w

    def _dspin(self, key, lo, hi, suffix="", step=0.5):
        w = QDoubleSpinBox()
        w.setRange(lo, hi)
        w.setSingleStep(step)
        w.setDecimals(1)
        w.setSuffix(suffix)
        w.setValue(float(self.cfg[key]))
        w.valueChanged.connect(lambda v: self._set(key, round(v, 1)))
        self._register(key, w, lambda v: w.setValue(float(v)))
        return w

    def _check(self, key, label):
        w = QCheckBox(label)
        w.setChecked(bool(self.cfg[key]))
        w.toggled.connect(lambda v: self._set(key, v))
        self._register(key, w, lambda v: w.setChecked(bool(v)))
        return w

    def _combo(self, key, options):
        w = QComboBox()
        for label, value in options:
            w.addItem(label, value)
        w.setCurrentIndex(max(0, w.findData(self.cfg[key])))
        w.currentIndexChanged.connect(lambda _i: self._set(key, w.currentData()))
        self._register(key, w, lambda v: w.setCurrentIndex(max(0, w.findData(v))))
        return w

    def _line(self, key):
        w = QLineEdit(str(self.cfg[key]))
        w.editingFinished.connect(lambda: self._set(key, w.text().strip()))
        return w

    def _color(self, key):
        w = QPushButton()

        def paint():
            w.setText(self.cfg[key])
            w.setStyleSheet(f"background:{self.cfg[key]}; color:"
                            f"{'#000' if QColor(self.cfg[key]).lightness() > 128 else '#fff'};")

        def pick():
            col = QColorDialog.getColor(QColor(self.cfg[key]), self)
            if col.isValid():
                self._set(key, col.name().upper())
                paint()

        paint()
        w.clicked.connect(pick)
        return w

    def _hotkey(self, key):
        w = QKeySequenceEdit(QKeySequence(self.cfg[key]))
        w.setMaximumSequenceLength(1)
        w.editingFinished.connect(lambda: self._set(key, w.keySequence().toString()))
        return w

    @staticmethod
    def _note(text):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setStyleSheet("color: gray;")
        return label

    # ---- tabs ------------------------------------------------------------
    def _overlay_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        self.edit_btn = QPushButton("Move / resize overlay with the mouse")
        self.edit_btn.setCheckable(True)
        self.edit_btn.toggled.connect(self.edit_toggled)
        form.addRow(self.edit_btn)
        row = QHBoxLayout()
        for key, label in (("x", "X"), ("y", "Y"), ("w", "W"), ("h", "H")):
            lo = -20000 if key in "xy" else 80
            spin = self._spin(key, lo, 20000, " px", 10)
            self._geo[key] = spin
            row.addWidget(QLabel(label))
            row.addWidget(spin)
        form.addRow("Position / size", row)
        font = QFontComboBox()
        font.setCurrentFont(self.cfg["font_family"])
        font.currentFontChanged.connect(lambda f: self._set("font_family", f.family()))
        form.addRow("Font", font)
        form.addRow("Font size", self._spin("font_size", 8, 60, " pt"))
        form.addRow("", self._check("bold", "Bold"))
        form.addRow("Text colour", self._color("text_color"))
        form.addRow("Accent colour", self._color("accent_color"))
        form.addRow("Background darkness", self._spin("bg_opacity", 0, 100, " %", 5))
        form.addRow("", self._check("outline", "Black outline around text (easier to read over the game)"))
        form.addRow("Messages stack from", self._combo("anchor", [("Bottom (newest at bottom)", "bottom"),
                                                                  ("Top", "top")]))
        test = QPushButton("Show a test message")
        test.clicked.connect(self.test_message)
        form.addRow(test)
        form.addRow(self._note("The game must be in Borderless or Windowed mode for the overlay "
                               "to appear on top. Exclusive fullscreen hides every desktop window."))
        return page

    def _messages_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        form.addRow("Message stays for", self._dspin("decay_seconds", 0, 600, " s"))
        form.addRow("", self._note("0 = never disappears (only pushed out by newer messages)."))
        form.addRow("Fade-out time", self._dspin("fade_seconds", 0, 30, " s"))
        form.addRow("Max messages shown", self._spin("max_messages", 1, 30))
        form.addRow("", self._check("show_same_language", "Show English speech too (untick = only show translated speech)"))
        form.addRow("", self._check("show_original", "Show the original-language text under the translation"))
        form.addRow("", self._check("show_tag", "Show language tag (e.g. ZH→EN)"))
        form.addRow("", self._check("show_status", "Show status notices in the overlay"))
        form.addRow("", self._check("log_to_file", "Save a transcript to the “transcripts” folder"))
        return page

    def _audio_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        form.addRow("Listen to app", self._line("source_exe"))
        form.addRow("", self._check("capture_all", "Listen to ALL system audio instead (includes game sound)"))
        self.meter = QProgressBar()
        self.meter.setRange(-80, 0)
        self.meter.setValue(-80)
        self.meter.setFormat("%v dB")
        form.addRow("Input level", self.meter)
        form.addRow("Speech threshold", self._spin("gate_db", -80, -10, " dB"))
        form.addRow("", self._note("Audio louder than the threshold counts as speech. Lower it if "
                                   "quiet talkers get missed."))
        form.addRow("Pause that ends a sentence", self._spin("pause_ms", 200, 3000, " ms", 50))
        form.addRow("Longest single message", self._spin("max_segment_s", 4, 28, " s"))
        return page

    def _speech_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        presets = QHBoxLayout()
        for label, values in (("GPU preset (best quality)", GPU_PRESET), ("CPU preset (GPU left to the game)", CPU_PRESET)):
            btn = QPushButton(label)
            btn.clicked.connect(lambda _c=False, v=values: self._apply_preset(v))
            presets.addWidget(btn)
        form.addRow(presets)
        form.addRow("Model", self._combo("model", [
            ("large-v3 – best translation (~3 GB VRAM)", "large-v3"),
            ("medium – lighter (~1.5 GB VRAM)", "medium"),
            ("small – lightest, rougher translation", "small")]))
        form.addRow("Run on", self._combo("device", [("Auto (GPU if available)", "auto"),
                                                     ("GPU", "cuda"), ("CPU", "cpu")]))
        form.addRow("CPU threads (CPU mode)", self._spin("cpu_threads", 1, 16))
        form.addRow("", self._note("How many CPU threads the model may use. Fewer leaves more for the "
                                   "game but makes subtitles slower. On CPU, use the small model."))
        form.addRow("Expected languages", self._line("languages"))
        form.addRow("", self._note("Comma-separated codes, e.g. “en, zh” (zh = Mandarin, yue = Cantonese, "
                                   "ja, ko, es…). Limiting this stops short phrases being mistaken for "
                                   "another language. Leave empty to allow any language."))
        form.addRow("", self._check("translate", "Translate non-English speech to English"))
        form.addRow("", self._check("live_preview", "Live preview while someone is still talking"))
        form.addRow("Preview refresh every", self._dspin("preview_interval", 0.5, 10, " s"))
        form.addRow("", self._note("Each preview refresh is one extra burst of work. Longer = less load."))
        form.addRow("Vocabulary hints", self._line("hints"))
        form.addRow("", self._note("Names and game terms that help the model spell things correctly. The model "
                                   "only reads about 150 words of this; if it is longer, the start is ignored."))
        return page

    def _hotkeys_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        form.addRow("Show / hide overlay", self._hotkey("hotkey_toggle"))
        form.addRow("Move / resize mode", self._hotkey("hotkey_edit"))
        form.addRow("Clear messages", self._hotkey("hotkey_clear"))
        form.addRow("Pause / resume listening", self._hotkey("hotkey_pause"))
        self.hotkey_note = self._note("")
        form.addRow(self.hotkey_note)
        return page

    # ---- updates from the app -------------------------------------------
    def refresh_geometry(self):
        for key, spin in self._geo.items():
            spin.blockSignals(True)
            spin.setValue(int(self.cfg[key]))
            spin.blockSignals(False)

    def set_edit_checked(self, on):
        self.edit_btn.blockSignals(True)
        self.edit_btn.setChecked(on)
        self.edit_btn.blockSignals(False)

    def set_level(self, db):
        if self.isVisible():
            self.meter.setValue(int(max(-80, min(0, db))))

    def set_status(self, text):
        self.status.setText(text)

    def set_hotkey_failures(self, failed):
        self.hotkey_note.setText(
            "Could not register: " + ", ".join(failed) + " (already used by another app, or "
            "unsupported key)." if failed else "Hotkeys work while the game is focused.")
