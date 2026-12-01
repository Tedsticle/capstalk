"""The main window: is it working, and the few settings most people need."""
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QProgressBar,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget)

from .i18n import tr
from .languages import LANGUAGES, base, label as lang_label, name_for
from .tiers import TIER_LABELS, TIERS, current_tier

STATE_COLORS = {"listening": "#2E9E4F", "loading": "#D08A00", "waiting": "#D08A00",
                "paused": "#808080", "error": "#C62828"}


def heard_codes(cfg):
    return [s.strip().lower() for s in str(cfg["languages"]).split(",") if s.strip()]


class LanguagePicker(QDialog):
    """Tick the other languages you expect to hear."""

    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Other languages I hear"))
        mine = base(cfg["my_language"])
        chosen = set(heard_codes(cfg))
        box = QVBoxLayout(self)
        note = QLabel(tr("Tick the languages other people speak. Leave everything unticked to allow "
                         "any language (slightly less reliable on short phrases)."))
        note.setWordWrap(True)
        box.addWidget(note)
        grid = QGridLayout()
        self._boxes = {}
        codes = [c for c in LANGUAGES if "-" not in c and c != mine]
        for i, code in enumerate(codes):
            cb = QCheckBox(name_for(code, cfg["my_language"]))
            cb.setToolTip(LANGUAGES[code][1])
            cb.setChecked(code in chosen)
            self._boxes[code] = cb
            grid.addWidget(cb, i // 4, i % 4)
        box.addLayout(grid)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        box.addWidget(buttons)

    def selected(self):
        return ", ".join(code for code, cb in self._boxes.items() if cb.isChecked())


class HomeWindow(QWidget):
    changed = Signal(str)            # config key
    preset_applied = Signal()        # several settings changed at once
    edit_toggled = Signal(bool)
    pause_toggled = Signal(bool)
    test_message = Signal()
    advanced_requested = Signal()
    quit_requested = Signal()
    hidden_to_tray = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.setWindowTitle("Discord Translator")
        self.setMinimumWidth(460)
        root = QVBoxLayout(self)

        # ---- status ----------------------------------------------------------
        row = QHBoxLayout()
        self.dot = QLabel("●")
        self.dot.setStyleSheet("font-size: 26px; color: #D08A00;")
        self.state_label = QLabel(tr("Starting…"))
        self.state_label.setStyleSheet("font-size: 17px; font-weight: 600;")
        row.addWidget(self.dot)
        row.addWidget(self.state_label, 1)
        root.addLayout(row)
        self.detail = QLabel("")
        self.detail.setWordWrap(True)
        self.detail.setStyleSheet("color: gray;")
        root.addWidget(self.detail)
        self.progress = QProgressBar()
        self.progress.hide()
        root.addWidget(self.progress)

        meter_row = QHBoxLayout()
        meter_row.addWidget(QLabel(tr("Sound from Discord")))
        self.meter = QProgressBar()
        self.meter.setRange(-80, 0)
        self.meter.setValue(-80)
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(10)
        meter_row.addWidget(self.meter, 1)
        root.addLayout(meter_row)
        self.last = QLabel(tr("No speech heard yet. Join a voice channel and it will show up here."))
        self.last.setWordWrap(True)
        self.last.setStyleSheet("color: gray;")
        root.addWidget(self.last)

        buttons = QHBoxLayout()
        test = QPushButton(tr("Show a test subtitle"))
        test.clicked.connect(self.test_message)
        self.edit_btn = QPushButton(tr("Move / resize subtitles"))
        self.edit_btn.setCheckable(True)
        self.edit_btn.toggled.connect(self._on_edit)
        self.pause_btn = QPushButton(tr("Pause"))
        self.pause_btn.setCheckable(True)
        self.pause_btn.toggled.connect(self.pause_toggled)
        for b in (test, self.edit_btn, self.pause_btn):
            buttons.addWidget(b)
        root.addLayout(buttons)
        self.place_hint = QLabel(tr("Drag the dashed box to where you want subtitles, drag its edges to "
                                    "resize it, then click the button again to lock it in place."))
        self.place_hint.setWordWrap(True)
        self.place_hint.setStyleSheet("background: #FFF4CC; color: #4A3B00; padding: 6px; border-radius: 4px;")
        self.place_hint.hide()
        root.addWidget(self.place_hint)

        root.addWidget(self._line())

        # ---- everyday settings -----------------------------------------------
        form = QFormLayout()
        self.lang = QComboBox()
        for code in LANGUAGES:
            self.lang.addItem(lang_label(code), code)
        self.lang.currentIndexChanged.connect(lambda _i: self._set("my_language", self.lang.currentData()))
        form.addRow(tr("My language"), self.lang)
        self.heard_btn = QPushButton()
        self.heard_btn.clicked.connect(self._pick_languages)
        form.addRow(tr("Other languages I hear"), self.heard_btn)
        self.tier = QComboBox()
        self.tier.currentIndexChanged.connect(self._on_tier)
        form.addRow(tr("Performance"), self.tier)
        self.decay = QDoubleSpinBox()
        self.decay.setRange(0, 600)
        self.decay.setDecimals(0)
        self.decay.setSuffix(" s")
        self.decay.valueChanged.connect(lambda v: self._set("decay_seconds", float(v)))
        form.addRow(tr("Subtitles stay for"), self.decay)
        self.size = QSpinBox()
        self.size.setRange(8, 60)
        self.size.setSuffix(" pt")
        self.size.valueChanged.connect(lambda v: self._set("font_size", v))
        form.addRow(tr("Text size"), self.size)
        self.same = QCheckBox(tr("Also show speech that is already in my language"))
        self.same.toggled.connect(lambda v: self._set("show_same_language", v))
        form.addRow("", self.same)
        self.speakers = QCheckBox(tr("Mark who is speaking with a coloured letter"))
        self.speakers.toggled.connect(lambda v: self._set("speaker_labels", v))
        form.addRow("", self.speakers)
        root.addLayout(form)

        root.addWidget(self._line())

        # ---- tips --------------------------------------------------------------
        self.tips = QLabel()
        self.tips.setWordWrap(True)
        self.tips.setTextFormat(Qt.RichText)
        root.addWidget(self.tips)

        bottom = QHBoxLayout()
        advanced = QPushButton(tr("Advanced settings…"))
        advanced.clicked.connect(self.advanced_requested)
        quit_btn = QPushButton(tr("Quit"))
        quit_btn.clicked.connect(self.quit_requested)
        bottom.addWidget(advanced)
        bottom.addStretch(1)
        bottom.addWidget(quit_btn)
        root.addLayout(bottom)
        self.refresh()

    @staticmethod
    def _line():
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setStyleSheet("color: #cccccc;")
        return line

    # ---- settings --------------------------------------------------------------
    def _set(self, key, value):
        if self.cfg[key] != value:
            self.cfg[key] = value
            self.changed.emit(key)

    def refresh(self):
        """Show the current settings (they may have been changed in the advanced window)."""
        cfg = self.cfg
        for w in (self.lang, self.tier, self.decay, self.size, self.same, self.speakers):
            w.blockSignals(True)
        self.lang.setCurrentIndex(max(0, self.lang.findData(cfg["my_language"])))
        self.tier.clear()
        current = current_tier(cfg)
        for name in TIERS:
            self.tier.addItem(tr(TIER_LABELS[name]), name)
        if current == "custom":
            self.tier.addItem(tr("Custom (set in Advanced)"), "custom")
        self.tier.setCurrentIndex(self.tier.findData(current))
        self.decay.setValue(float(cfg["decay_seconds"]))
        self.size.setValue(int(cfg["font_size"]))
        self.same.setChecked(bool(cfg["show_same_language"]))
        self.speakers.setChecked(bool(cfg["speaker_labels"]))
        for w in (self.lang, self.tier, self.decay, self.size, self.same, self.speakers):
            w.blockSignals(False)
        codes = [c for c in heard_codes(cfg) if c != base(cfg["my_language"])]
        names = [name_for(c, cfg["my_language"]) for c in codes]
        self.heard_btn.setText(", ".join(names) if names else tr("Any language (click to choose)"))
        self.tips.setText(
            "<b>" + tr("Good to know") + "</b><br>"
            + tr("• Set your game to Borderless or Windowed mode, or the subtitles stay hidden behind it.") + "<br>"
            + tr("• {} moves the subtitles, {} hides them, {} clears them, {} pauses.").format(
                *(f"<b>{cfg[k] or '—'}</b>" for k in ("hotkey_edit", "hotkey_toggle", "hotkey_clear", "hotkey_pause")))
            + "<br>" + tr("• Closing this window keeps the app running. Find it again by the icon next to the clock."))

    def _pick_languages(self):
        dialog = LanguagePicker(self.cfg, self)
        if dialog.exec():
            self._set("languages", dialog.selected())
            self.refresh()

    def _on_tier(self, _index):
        name = self.tier.currentData()
        if name in TIERS and name != current_tier(self.cfg):
            self.cfg.data.update(TIERS[name])
            self.preset_applied.emit()
            self.refresh()

    def _on_edit(self, on):
        self.edit_btn.setText(tr("Lock subtitles in place") if on else tr("Move / resize subtitles"))
        self.place_hint.setVisible(on)
        self.edit_toggled.emit(on)

    # ---- updates from the app --------------------------------------------------
    def set_edit_checked(self, on):
        self.edit_btn.blockSignals(True)
        self.edit_btn.setChecked(on)
        self.edit_btn.blockSignals(False)
        self.edit_btn.setText(tr("Lock subtitles in place") if on else tr("Move / resize subtitles"))
        self.place_hint.setVisible(on)

    def set_pause_checked(self, on):
        self.pause_btn.blockSignals(True)
        self.pause_btn.setChecked(on)
        self.pause_btn.blockSignals(False)

    def set_state(self, kind, text):
        self.dot.setStyleSheet(f"font-size: 26px; color: {STATE_COLORS.get(kind, '#808080')};")
        self.state_label.setText(text)

    def set_detail(self, text):
        self.detail.setText(text)

    def set_progress(self, label, done_mb, total_mb):
        if total_mb <= 0:
            self.progress.hide()
            return
        self.progress.setRange(0, total_mb)
        self.progress.setValue(min(done_mb, total_mb))
        self.progress.setFormat(tr("Downloading {}: {} / {} MB").format(label, done_mb, total_mb))
        self.progress.show()

    def set_level(self, db):
        if self.isVisible():
            self.meter.setValue(int(max(-80, min(0, db))))

    def speech_heard(self):
        self.last.setText(tr("Speech heard at {}").format(time.strftime("%H:%M:%S")))

    def show_last(self, text):
        self.last.setText(tr("Last subtitle ({}): {}").format(time.strftime("%H:%M:%S"), text))

    def closeEvent(self, event):
        event.ignore()
        self.hide()
        self.hidden_to_tray.emit()
