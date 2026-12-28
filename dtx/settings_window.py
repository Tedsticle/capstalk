"""Settings window. Every control writes straight into the config and applies live."""
import os

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QKeySequence
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFontComboBox,
                               QFormLayout, QHBoxLayout, QKeySequenceEdit, QLabel, QLineEdit,
                               QProgressBar, QPushButton, QSpinBox, QTabWidget, QVBoxLayout,
                               QWidget)

from . import hardware, storage, theme, vocab
from .appinfo import APP_NAME, IS_BETA, RELEASES_URL, REPO, version_label
from .config import APP_DIR
from .i18n import tr
from .languages import LANGUAGES, label as lang_label
from .tiers import CARD_NOTE, TIER_LABELS, TIER_NOTE, TIERS, current_tier, offered
from .widgets import Note, ScrollPage, natural_size, pick_storage, share_width


class SettingsWindow(QWidget):
    changed = Signal(str)          # config key
    edit_toggled = Signal(bool)
    test_message = Signal()
    report_requested = Signal()
    idea_requested = Signal()
    open_url = Signal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.setWindowTitle(tr("{} – Settings").format(APP_NAME))
        self.setMinimumWidth(480)
        self._geo = {}
        self._refreshers = []
        tabs = QTabWidget()
        for build, title in ((self._overlay_tab, "Overlay"), (self._messages_tab, "Messages"),
                             (self._speech_tab, "Translation"), (self._audio_tab, "Audio"),
                             (self._hotkeys_tab, "Hotkeys"), (self._about_tab, "About")):
            tabs.addTab(ScrollPage(build()), tr(title))  # scrolls on a small screen
        share_width([tabs.widget(i) for i in range(tabs.count())])
        root = QVBoxLayout(self)
        root.addWidget(tabs)
        self.status = QLabel(tr("Starting…"))
        self.status.setWordWrap(True)
        theme.mark(self.status, "muted")
        root.addWidget(self.status)
        self.resize(natural_size(self))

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

    @staticmethod
    def _add(form, *args):
        form.addRow(*(tr(a) if isinstance(a, str) else a for a in args))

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

    def _check(self, key, text):
        w = QCheckBox(tr(text))
        w.setChecked(bool(self.cfg[key]))
        w.toggled.connect(lambda v: self._set(key, v))
        self._register(key, w, lambda v: w.setChecked(bool(v)))
        return w

    def _combo(self, key, options, translate=True):
        w = QComboBox()
        for text, value in options:
            w.addItem(tr(text) if translate else text, value)
        w.setCurrentIndex(max(0, w.findData(self.cfg[key])))
        w.currentIndexChanged.connect(lambda _i: self._set(key, w.currentData()))
        self._register(key, w, lambda v: w.setCurrentIndex(max(0, w.findData(v))))
        return w

    def _line(self, key):
        w = QLineEdit(str(self.cfg[key]))
        w.editingFinished.connect(lambda: self._set(key, w.text().strip()))
        self._register(key, w, lambda v: w.setText(str(v)))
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

    def _languages_button(self):
        from .home_window import LanguagePicker, show_heard
        w = QPushButton()

        def paint(_value=None):
            show_heard(w, self.cfg)

        def pick():
            dialog = LanguagePicker(self.cfg, self)
            if dialog.exec():
                self._set("languages", dialog.selected())
                paint()

        paint()
        w.clicked.connect(pick)
        self._register("languages", w, paint)
        return w

    def _hotkey(self, key):
        w = QKeySequenceEdit(QKeySequence(self.cfg[key]))
        w.setMaximumSequenceLength(1)
        w.editingFinished.connect(lambda: self._set(key, w.keySequence().toString()))
        return w

    @staticmethod
    def _note(text):
        return theme.mark(Note(tr(text)), "muted")

    # ---- tabs ------------------------------------------------------------
    def _overlay_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        self.edit_btn = QPushButton(tr("Move / resize overlay with the mouse"))
        self.edit_btn.setCheckable(True)
        self.edit_btn.toggled.connect(self.edit_toggled)
        form.addRow(self.edit_btn)
        row = QHBoxLayout()
        for key, name in (("x", "X"), ("y", "Y"), ("w", "W"), ("h", "H")):
            lo = -20000 if key in "xy" else 80
            spin = self._spin(key, lo, 20000, " px", 10)
            self._geo[key] = spin
            row.addWidget(QLabel(name))
            row.addWidget(spin)
        self._add(form, "Position / size", row)
        font = QFontComboBox()
        font.setCurrentFont(self.cfg["font_family"])
        font.currentFontChanged.connect(lambda f: self._set("font_family", f.family()))
        self._add(form, "Font", font)
        self._add(form, "Font size", self._spin("font_size", 8, 60, " pt"))
        self._add(form, "", self._check("bold", "Bold"))
        self._add(form, "Text colour", self._color("text_color"))
        self._add(form, "Accent colour", self._color("accent_color"))
        self._add(form, "Background darkness", self._spin("bg_opacity", 0, 100, " %", 5))
        self._add(form, "", self._check("outline", "Black outline around text (easier to read over the game)"))
        self._add(form, "Messages stack from", self._combo("anchor", [("Bottom (newest at bottom)", "bottom"),
                                                                      ("Top", "top")]))
        test = QPushButton(tr("Show a test message"))
        test.clicked.connect(self.test_message)
        form.addRow(test)
        form.addRow(self._note("The game must be in Borderless or Windowed mode for the overlay "
                               "to appear on top. Exclusive fullscreen hides every desktop window."))
        return page

    def _messages_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        self._add(form, "Message stays for", self._dspin("decay_seconds", 0, 600, " s"))
        self._add(form, "", self._note("0 = never disappears (only pushed out by newer messages)."))
        self._add(form, "Fade-out time", self._dspin("fade_seconds", 0, 30, " s"))
        self._add(form, "Max messages shown", self._spin("max_messages", 1, 30))
        self._add(form, "", self._check("show_same_language",
                                        "Show speech in my language too (untick = only show translated speech)"))
        self._add(form, "", self._check("show_original", "Show the original-language text under the translation"))
        self._add(form, "", self._check("show_tag", "Show language tag (e.g. ZH→EN)"))
        self._add(form, "", self._check("show_delay", "Show how late each subtitle is (seconds after the "
                                                      "sentence ended)"))
        self._add(form, "", self._check("speaker_labels", "Mark who is speaking with a coloured letter"))
        self._add(form, "", self._note("Works best on sentences of a few seconds. Very short remarks may get no "
                                       "letter. “Clear messages” starts the letters again from A."))
        self._add(form, "", self._check("show_status", "Show status notices in the overlay"))
        self._add(form, "", self._check("log_to_file", "Save a transcript to the “transcripts” folder"))
        self._add(form, "", self._note("Transcripts record what other people said. Only turn this on if "
                                       "the people you talk to are fine with it."))
        return page

    def _speech_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        self._add(form, "My language", self._combo(
            "my_language", [(lang_label(code), code) for code in LANGUAGES], translate=False))
        self._add(form, "", self._note("Everything else is translated into this language. The app's "
                                       "menus switch to it after a restart, where a translation exists."))
        self._add(form, "Other languages I hear", self._languages_button())
        self._add(form, "", self._note("Optional. Ticking them stops short phrases being mistaken for "
                                       "another language."))
        self._add(form, "", self._check("translate", "Translate other languages into my language"))
        presets = QHBoxLayout()
        card = bool(hardware.this_pc_card())
        for name in offered(card, current_tier(self.cfg)):
            btn = QPushButton(tr(TIER_LABELS[name]))
            btn.clicked.connect(lambda _c=False, v=TIERS[name]: self._apply_preset(v))
            presets.addWidget(btn)
        self._add(form, "Performance", presets)
        self._add(form, "", self._note(TIER_NOTE))
        if card or current_tier(self.cfg) == "card":
            self._add(form, "", self._note(CARD_NOTE))
        self._add(form, "Speech model", self._combo("model", [
            ("large-v3 – most accurate", "large-v3"),
            ("large-v3-turbo – fast, nearly as accurate", "large-v3-turbo"),
            ("medium", "medium"),
            ("small – lightest", "small")]))
        self._add(form, "Run on", self._combo("device", [("Auto (GPU if available)", "auto"),
                                                         ("GPU", "cuda"), ("CPU", "cpu"),
                                                         ("AMD / Intel card (experimental)", "dml")]))
        self._add(form, "CPU threads", self._spin("cpu_threads", 1, 16))
        self._add(form, "", self._check(
            "mt_big", "Bigger translation model: more accurate, about 1 GB more video memory"))
        self._add(form, "", self._note("Only with an NVIDIA graphics card; Quality mode already uses it. Worth "
                                       "trying when translations are poor. Switch it off again if your game "
                                       "stutters."))
        self._add(form, "", self._check("live_preview", "Live preview while someone is still talking"))
        self._add(form, "Preview refresh every", self._dspin("preview_interval", 0.5, 10, " s"))
        self._add(form, "When this PC cannot keep up", self._check(
            "rush_when_behind", "Work faster and a little less carefully until it has caught up"))
        self._add(form, "", self._check("drop_short_when_behind",
                                        "Leave out very short sounds first (single words, noises)"))
        self._add(form, "Skip a sentence older than", self._spin("max_late_s", 0, 120, " s"))
        self._add(form, "", self._note("0 = never skip: every sentence is shown, however late. These three only "
                                       "act while the PC is behind the conversation, for example when a game "
                                       "uses every processor core."))
        game, words = self._vocab_controls()
        self._add(form, "Game vocabulary", game)
        self._add(form, "Vocabulary words", words)
        self._add(form, "", self._note("English names and game terms that help the model spell things "
                                       "correctly (about 150 words at most)."))
        return page

    def _vocab_controls(self):
        """A game to pick, and the words themselves: typing your own words makes it "Custom"."""
        game = QComboBox()
        words = QLineEdit()

        def paint(_value=None):
            current = vocab.preset_of(self.cfg["hints"])
            game.blockSignals(True)
            game.clear()
            game.addItem(tr("None"), "")
            for name in vocab.PRESETS:
                game.addItem(name, name)
            game.addItem(tr("Custom"), "custom")
            game.setCurrentIndex(max(0, game.findData(current)))
            game.blockSignals(False)
            words.setText(str(self.cfg["hints"]))
            words.setCursorPosition(0)

        def pick(index):
            name = game.itemData(index)
            if name != "custom":
                self._set("hints", vocab.PRESETS.get(name, ""))
            paint()

        def typed():
            self._set("hints", words.text().strip())
            paint()

        paint()
        game.activated.connect(pick)
        words.editingFinished.connect(typed)
        self._register("hints", words, paint)
        return game, words

    def _audio_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        self._add(form, "Listen to app", self._line("source_exe"))
        self._add(form, "", self._note("The program's file name, for example Discord.exe. The main window "
                                       "has a list to pick from."))
        self._add(form, "", self._check("capture_all", "Listen to ALL system audio instead (includes game sound)"))
        self.meter = QProgressBar()
        self.meter.setRange(-80, 0)
        self.meter.setValue(-80)
        self.meter.setFormat("%v dB")
        self._add(form, "Input level", self.meter)
        self._add(form, "Ignore audio quieter than", self._spin("gate_db", -90, -10, " dB"))
        self._add(form, "", self._note("Speech is detected by how it sounds, not how loud it is, so this "
                                       "rarely needs changing. Raise it only to ignore faint background sound."))
        self._add(form, "Pause that ends a sentence", self._spin("pause_ms", 200, 3000, " ms", 50))
        self._add(form, "Longest single message", self._spin("max_segment_s", 4, 28, " s"))
        return page

    def _hotkeys_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        self._add(form, "Show / hide overlay", self._hotkey("hotkey_toggle"))
        self._add(form, "Move / resize mode", self._hotkey("hotkey_edit"))
        self._add(form, "Clear messages", self._hotkey("hotkey_clear"))
        self._add(form, "Pause / resume listening", self._hotkey("hotkey_pause"))
        self.hotkey_note = self._note("")
        form.addRow(self.hotkey_note)
        return page

    def _about_tab(self):
        page = QWidget()
        form = QFormLayout(page)
        name = QLabel(f"<b>{APP_NAME}</b> {version_label()}")
        form.addRow(name)
        if IS_BETA:
            form.addRow(self._note("This is an early test version: expect rough edges, and please "
                                   "report what goes wrong."))
        form.addRow(self._note("Everything runs on this PC. Nothing you or anyone else says is sent anywhere."))
        form.addRow(self._note("Free software under the GNU General Public License, version 3. "
                               "It comes with no warranty."))
        self._add(form, "", self._check("check_updates", "Look for a newer version when the app starts"))
        self._add(form, "Appearance", self._combo("theme", [("Same as Windows", "system"),
                                                            ("Light mode", "light"), ("Dark mode", "dark")]))
        # Where the gigabytes are: shown in a box that scrolls, so a long path never widens the window.
        self.storage_path = QLineEdit(storage.folder())
        self.storage_path.setReadOnly(True)
        self._register("storage_dir", self.storage_path, lambda _v: self.storage_path.setText(storage.folder()))
        change = QPushButton(tr("Change…"))
        change.clicked.connect(self._choose_storage)
        where = QHBoxLayout()
        where.addWidget(self.storage_path, 1)
        where.addWidget(change)
        self._add(form, "Downloaded files", where)
        form.addRow(self._note("The speech and translation models take several GB. If this drive is short "
                               "of space, keep them on another one: what is already downloaded is moved there."))
        report = QPushButton(tr("Report a glitch…"))
        report.clicked.connect(self.report_requested)
        idea = QPushButton(tr("Send feedback…"))
        idea.clicked.connect(self.idea_requested)
        releases = QPushButton(tr("Open the download page"))
        releases.clicked.connect(lambda: self.open_url.emit(RELEASES_URL))
        licences = QPushButton(tr("Licences and credits"))
        licences.clicked.connect(self._open_notices)
        row = QHBoxLayout()
        row.addWidget(report)
        row.addWidget(idea)
        row.addWidget(releases)
        row.addWidget(licences)
        row.addStretch(1)
        form.addRow(row)
        return page

    def _choose_storage(self):
        value = pick_storage(self)
        if value is not None:
            self._set("storage_dir", value)

    def _open_notices(self):
        """Show the licences of everything the app is built on (a text file shipped with it)."""
        path = os.path.join(APP_DIR, "THIRD_PARTY_NOTICES.txt")
        if os.path.exists(path):
            os.startfile(path)
        else:
            self.open_url.emit(f"https://github.com/{REPO}/blob/main/THIRD_PARTY_NOTICES.txt")

    # ---- updates from the app -------------------------------------------
    def refresh_all(self):
        for refresh in self._refreshers:
            refresh()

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
        if failed:
            self.hotkey_note.setText(tr("Could not register: {} (already used by another app, or "
                                        "unsupported key).").format(", ".join(failed)))
        else:
            self.hotkey_note.setText(tr("Hotkeys work while the game is focused."))
