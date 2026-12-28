"""The main window: is it working, and the few settings most people need."""
import re
import time

from PySide6.QtCore import QEvent, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
                               QFormLayout, QFrame, QGridLayout, QHBoxLayout, QLabel, QMessageBox,
                               QProgressBar, QPushButton, QScrollArea, QSpinBox, QStyle, QToolButton,
                               QVBoxLayout, QWidget)

from . import hardware, theme, vocab, winsys
from .appinfo import APP_NAME, IS_BETA, version_label
from .i18n import interface_for, tr, tr_in
from .languages import LANGUAGES, base, label as lang_label, name_for
from .tiers import TIER_LABELS, TIERS, current_tier, offered, processor_tier
from .widgets import TITLE_BAR, pick_storage

MIN_WIDTH = 480
STATE_COLORS = {"listening": "good", "loading": "warn", "waiting": "warn",
                "paused": "idle", "error": "bad"}  # roles of dtx/theme.py


def N_(text):
    """Marks text for translation (tests/check_locales.py finds it); translated where it is shown."""
    return text


# The getting-started steps. Each ticks itself when the app sees it happen.
CHECKLIST = (("model", N_("Speech model downloaded and ready")),
             ("placed", N_("Subtitle box moved to where you want it, then locked")),
             ("sound", N_("A voice was heard from the app you listen to")),
             ("subtitle", N_("First subtitle shown")))


def heard_codes(cfg):
    return [s.strip().lower() for s in str(cfg["languages"]).split(",") if s.strip()]


def show_heard(button, cfg, room=240):
    """Write the languages the user ticked on the button that opens their list.

    A long list is cut to the names that fit in `room` pixels, followed by how many more there
    are ("Japanese, Korean, French  +9"); the tooltip then has all of them. Written out in full,
    a long list made the window wider than the screen (there are 31 languages to tick)."""
    mine = base(cfg["my_language"])
    names = [name_for(c, cfg["my_language"]) for c in heard_codes(cfg) if c != mine]
    if not names:
        button.setText(tr("Any language (click to choose)"))
        button.setToolTip("")
        return
    width = button.fontMetrics().horizontalAdvance
    text, kept = ", ".join(names), len(names)
    while kept > 1 and width(text) > room:
        kept -= 1
        text = ", ".join(names[:kept]) + f"  +{len(names) - kept}"
    button.setText(text)
    button.setToolTip(", ".join(names) if kept < len(names) else "")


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


class Banner(QFrame):
    """A coloured notice with an optional action button and a button to put it away."""
    closed = Signal()

    def __init__(self, kind="warn"):
        super().__init__()
        theme.mark(self, kind)  # "warn" or "info"
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 6, 6, 6)
        self.label = QLabel("")
        self.label.setWordWrap(True)
        row.addWidget(self.label, 1)
        self.action = QPushButton("")
        self.action.hide()
        row.addWidget(self.action)
        close = QToolButton()
        close.setText("✕")
        close.setAutoRaise(True)
        close.setToolTip(tr("Hide this notice"))
        close.clicked.connect(self._close)
        row.addWidget(close)
        self._on_action = None
        self.action.clicked.connect(lambda: self._on_action and self._on_action())
        self.hide()

    def show_text(self, text, action="", on_action=None):
        self.label.setText(text)
        self._on_action = on_action
        self.action.setText(action)
        self.action.setVisible(bool(action))
        self.show()

    def _close(self):
        self.hide()
        self.closed.emit()


class SourceCombo(QComboBox):
    """The "Listen to" list. It looks up the running programs each time it is opened."""
    opening = Signal()

    def showPopup(self):
        self.opening.emit()
        super().showPopup()


class Page(QWidget):
    """What the main window shows. Says when its rows changed, once it has laid them out again."""
    laid_out = Signal()

    def event(self, event):
        done = super().event(event)
        if event.type() == QEvent.LayoutRequest:
            self.laid_out.emit()
        return done


class HomeWindow(QWidget):
    changed = Signal(str)            # config key
    preset_applied = Signal()        # several settings changed at once
    edit_toggled = Signal(bool)
    pause_toggled = Signal(bool)
    test_message = Signal()
    advanced_requested = Signal()
    report_requested = Signal()
    idea_requested = Signal()
    retry_requested = Signal()
    open_url = Signal(str)
    restart_requested = Signal()
    quit_requested = Signal()
    hidden_to_tray = Signal()
    update_requested = Signal()      # "Update now": fetch the new version
    update_cancelled = Signal()      # stop fetching it
    install_requested = Signal()     # it is downloaded and checked: install it

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self._shown_in = interface_for(cfg["my_language"])  # the language this window was built in
        self._asking_restart = False
        self._fitted = 0  # the height fit() last gave the window
        self._state_text, self._state_rest = "", ""
        self.setWindowTitle(APP_NAME)
        self.setMinimumWidth(MIN_WIDTH)
        # Everything sits in a page that the window keeps exactly as tall as it needs (see fit()).
        # The page only ever scrolls on a screen too small to show all of it.
        self.page = Page()
        root = QVBoxLayout(self.page)
        # the margins of a window (a page inside one would get slightly narrower ones)
        root.setContentsMargins(*(self.style().pixelMetric(side, None, self) for side in (
            QStyle.PM_LayoutLeftMargin, QStyle.PM_LayoutTopMargin, QStyle.PM_LayoutRightMargin,
            QStyle.PM_LayoutBottomMargin)))

        # ---- status ----------------------------------------------------------
        row = QHBoxLayout()
        self.dot = QLabel("●")
        self._state_kind = "loading"
        self._paint_dot()
        self.state_label = QLabel(tr("Starting…"))
        self.state_label.setStyleSheet("font-size: 17px; font-weight: 600;")
        self.state_label.setWordWrap(True)
        row.addWidget(self.dot)
        row.addWidget(self.state_label, 1)
        # Dark or light with one click: a small moon or sun in the corner, no row of its own.
        # (The third choice, "Same as Windows", stays in Advanced settings > About.)
        self.look_btn = QToolButton()
        self.look_btn.setAutoRaise(True)
        self.look_btn.setCursor(Qt.PointingHandCursor)
        self.look_btn.setIconSize(QSize(20, 20))
        self.look_btn.clicked.connect(lambda: self._set("theme", "light" if theme.is_dark() else "dark"))
        self._paint_look()
        row.addWidget(self.look_btn, 0, Qt.AlignTop)
        root.addLayout(row)
        self.detail = QLabel("")
        self.detail.setWordWrap(True)
        theme.mark(self.detail, "muted")
        root.addWidget(self.detail)
        # What to do about the current state, offered as one click.
        fix_row = QHBoxLayout()
        self.retry_btn = QPushButton(tr("Try again"))
        self.retry_btn.clicked.connect(self.retry_requested)
        self.switch_btn = QPushButton(tr("Listen to all sound on this PC instead"))
        self.switch_btn.clicked.connect(lambda: self._choose_source(True, self.cfg["source_exe"]))
        self.cpu_btn = QPushButton(tr("Use the processor instead"))
        self.cpu_btn.clicked.connect(self._use_processor)
        # The drive is full: keep the models on another one (also in Advanced settings > About).
        self.drive_btn = QPushButton(tr("Use another drive…"))
        self.drive_btn.clicked.connect(self._choose_storage)
        fix_row.addWidget(self.retry_btn)
        fix_row.addWidget(self.switch_btn)
        fix_row.addWidget(self.cpu_btn)
        fix_row.addWidget(self.drive_btn)
        fix_row.addStretch(1)
        root.addLayout(fix_row)
        self.retry_btn.hide()
        self.switch_btn.hide()
        self.cpu_btn.hide()
        self.drive_btn.hide()
        self.progress = QProgressBar()
        self.progress.hide()
        root.addWidget(self.progress)

        self.fullscreen_banner = Banner("warn")
        root.addWidget(self.fullscreen_banner)
        self.behind_banner = Banner("warn")
        root.addWidget(self.behind_banner)
        self.update_banner = Banner("info")
        self.update_banner.closed.connect(self._update_dismissed)
        root.addWidget(self.update_banner)
        self._update = ("", "", False)  # version, its page, can this copy fetch it itself
        self._update_state = ""         # "offered", "downloading", "ready" or "failed"
        self.language_banner = Banner("info")
        root.addWidget(self.language_banner)

        self.checklist = QLabel()
        self.checklist.setTextFormat(Qt.RichText)
        self.checklist.setWordWrap(True)
        theme.mark(self.checklist, "card")
        self.checklist.setVisible(not cfg["checklist_hidden"])
        root.addWidget(self.checklist)

        meter_row = QHBoxLayout()
        meter_row.addWidget(QLabel(tr("Sound level")))
        self.meter = QProgressBar()
        self.meter.setRange(-80, 0)
        self.meter.setValue(-80)
        self.meter.setTextVisible(False)
        self.meter.setFixedHeight(10)
        theme.mark(self.meter, "meter")
        meter_row.addWidget(self.meter, 1)
        root.addLayout(meter_row)
        self.last = QLabel(tr("No speech heard yet. When someone talks, it shows up here."))
        self.last.setWordWrap(True)
        theme.mark(self.last, "muted")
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
        theme.mark(self.place_hint, "hint")
        self.place_hint.hide()
        root.addWidget(self.place_hint)

        root.addWidget(self._line())

        # ---- everyday settings -----------------------------------------------
        form = QFormLayout()
        self.source = SourceCombo()
        self.source.opening.connect(self._fill_sources)
        self.source.activated.connect(self._on_source)
        form.addRow(tr("Listen to"), self.source)
        self.lang = QComboBox()
        for code in LANGUAGES:
            self.lang.addItem(lang_label(code), code)
        self.lang.currentIndexChanged.connect(self._on_language)
        form.addRow(tr("My language"), self.lang)
        self.heard_btn = QPushButton()
        self.heard_btn.clicked.connect(self._pick_languages)
        form.addRow(tr("Other languages I hear"), self.heard_btn)
        self.tier = QComboBox()
        self.tier.currentIndexChanged.connect(self._on_tier)
        form.addRow(tr("Performance"), self.tier)
        self.vocab = QComboBox()
        self.vocab.setToolTip(tr("Names and terms from a game, so the subtitles spell them correctly."))
        self.vocab.activated.connect(self._on_vocab)
        form.addRow(tr("Game vocabulary"), self.vocab)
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
        self.unclear = QCheckBox(tr("Hide unclear sounds"))
        self.unclear.setToolTip(tr("Hides a sound when the app cannot tell what language it is: mostly gunfire, "
                                   "music and mumbling, sometimes a very short remark."))
        self.unclear.toggled.connect(lambda v: self._set("hide_unclear", v))
        form.addRow("", self.unclear)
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
        report_btn = QPushButton(tr("Report a glitch…"))
        report_btn.clicked.connect(self.report_requested)
        idea_btn = QPushButton(tr("Send feedback…"))
        idea_btn.clicked.connect(self.idea_requested)
        quit_btn = QPushButton(tr("Quit"))
        quit_btn.clicked.connect(self.quit_requested)
        bottom.addWidget(advanced)
        bottom.addWidget(report_btn)
        bottom.addWidget(idea_btn)
        bottom.addStretch(1)
        bottom.addWidget(quit_btn)
        root.addLayout(bottom)
        version = f"{APP_NAME} {version_label()}"
        if IS_BETA:
            version += "  ·  " + tr("early test version")
        self.version = QLabel(version)
        self.version.setAlignment(Qt.AlignCenter)
        self.version.setStyleSheet("font-size: 11px;")
        theme.mark(self.version, "muted")
        root.addWidget(self.version)
        self.scroller = QScrollArea()
        self.scroller.setFrameShape(QFrame.NoFrame)
        self.scroller.setWidgetResizable(True)
        self.scroller.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroller.setWidget(self.page)
        frame = QVBoxLayout(self)
        frame.setContentsMargins(0, 0, 0, 0)
        frame.addWidget(self.scroller)
        self.refresh()
        # Fits after the first one wait until Qt has finished what it is doing.
        self._fit_soon = QTimer(self)
        self._fit_soon.setSingleShot(True)
        self._fit_soon.setInterval(0)
        self._fit_soon.timeout.connect(self.fit)
        self.resize(max(MIN_WIDTH, root.totalSizeHint().width()), 1)  # fit() gives it its height
        self.fit()
        self.page.laid_out.connect(self._fit_soon.start)

    # ---- the window's height -----------------------------------------------------
    def fit(self):
        """Make the window as tall as what it shows needs, now.

        Rows come and go while it is open (the download bar, a notice, a one-click fix) and Qt
        does not grow a window for them when it holds wrapped text: it squeezed the settings rows
        instead, and cut the text of their buttons. A window the user has not made taller
        themselves also gets shorter again when a row leaves. On a screen that cannot show all
        of it the window takes the screen's height and the page scrolls."""
        layout = self.page.layout()
        bar = self.scroller.verticalScrollBar().sizeHint().width()
        need = layout.totalHeightForWidth(self.width())
        room = self.room()
        fits = need <= room
        self.scroller.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff if fits else Qt.ScrollBarAsNeeded)
        self.setMinimumWidth(max(MIN_WIDTH, layout.totalMinimumSize().width() + (0 if fits else bar)))
        height = need if fits else room
        followed = self.height() == self._fitted and not self.isMaximized()
        self._fitted = height
        self.setMinimumHeight(height)  # grows the window when it is shorter
        if followed and self.height() > height:
            self.resize(self.width(), height)
        self._keep_on_screen()
        # While a window is being shown, Qt's scrolling area can make the page taller without
        # telling the page's layout, which then keeps the rows squeezed into the old height.
        if layout.geometry() != self.page.contentsRect():
            layout.setGeometry(self.page.contentsRect())

    def _keep_on_screen(self):
        """A window that grew past the bottom of the screen moves up, so its last row stays in reach."""
        if not self.isVisible() or self.isMaximized() or self.isMinimized():
            return
        frame, screen = self.frameGeometry(), self.screen().availableGeometry()
        if frame.bottom() > screen.bottom() and frame.top() > screen.top():
            self.move(frame.left(), max(screen.top(), screen.bottom() - frame.height() + 1))

    def room(self):
        """The tallest the window can be on this screen."""
        outside = self.frameGeometry().height() - self.height() or TITLE_BAR  # a guess until it is shown
        return max(300, self.screen().availableGeometry().height() - outside)

    def sizeHint(self):
        return QSize(self.width(), self._fitted)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_soon.start()  # wrapped text needs another height at another width

    def showEvent(self, event):
        super().showEvent(event)
        self._fit_soon.start()

    @staticmethod
    def _line():
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        return theme.mark(line, "line")

    def _paint_dot(self):
        self.dot.setStyleSheet(f"font-size: 26px; color: {theme.color(STATE_COLORS.get(self._state_kind, 'idle'))};")

    def _paint_look(self):
        """The corner button shows the look a click would give: a moon in light, a sun in dark."""
        # in the colour of the window's own text, so it is as crisp and as dark as the words
        self.look_btn.setIcon(theme.look_icon("sun" if theme.is_dark() else "moon",
                                              self.palette().color(QPalette.WindowText)))
        name =tr("Light mode") if theme.is_dark() else tr("Dark mode")
        self.look_btn.setToolTip(name)
        self.look_btn.setAccessibleName(name)

    def restyle(self):
        """The look changed (light / dark): redraw what is coloured by hand."""
        self._paint_dot()
        self._paint_look()
        self._draw_checklist()

    # ---- settings --------------------------------------------------------------
    def _set(self, key, value):
        if self.cfg[key] != value:
            self.cfg[key] = value
            self.changed.emit(key)

    def refresh(self):
        """Show the current settings (they may have been changed in the advanced window)."""
        cfg = self.cfg
        for w in (self.lang, self.tier, self.decay, self.size, self.same, self.speakers, self.unclear):
            w.blockSignals(True)
        self.lang.setCurrentIndex(max(0, self.lang.findData(cfg["my_language"])))
        self.tier.clear()
        current = current_tier(cfg)
        for name in offered(bool(hardware.this_pc_card()), current):
            self.tier.addItem(tr(TIER_LABELS[name]), name)
        if current == "custom":
            self.tier.addItem(tr("Custom (set in Advanced)"), "custom")
        self.tier.setCurrentIndex(self.tier.findData(current))
        self.decay.setValue(float(cfg["decay_seconds"]))
        self.size.setValue(int(cfg["font_size"]))
        self.same.setChecked(bool(cfg["show_same_language"]))
        self.speakers.setChecked(bool(cfg["speaker_labels"]))
        self.unclear.setChecked(bool(cfg["hide_unclear"]))
        for w in (self.lang, self.tier, self.decay, self.size, self.same, self.speakers, self.unclear):
            w.blockSignals(False)
        show_heard(self.heard_btn, cfg)
        self.show_language_notice()
        self._fill_sources(running=False)
        self._fill_vocab()
        self._draw_checklist()
        self.tips.setText(
            "<b>" + tr("Good to know") + "</b><br>"
            + tr("• Set your game to Borderless or Windowed mode, or the subtitles stay hidden behind it.") + "<br>"
            + tr("• {} moves the subtitles, {} hides them, {} clears them, {} pauses.").format(
                *(f"<b>{cfg[k] or '—'}</b>" for k in ("hotkey_edit", "hotkey_toggle", "hotkey_clear", "hotkey_pause")))
            + "<br>" + tr("• Closing this window keeps the app running. Find it again by the icon next to the clock."))

    def _on_language(self, _index):
        self._set("my_language", self.lang.currentData())
        self.refresh()  # the names of the other languages, and the restart notice
        if interface_for(self.cfg["my_language"]) != self._shown_in:
            QTimer.singleShot(0, self.ask_restart)  # once the list of languages has closed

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

    # ---- what to listen to -------------------------------------------------------
    def _fill_sources(self, running=True):
        """The current choice, Discord, everything, then whatever else has a window open."""
        cfg = self.cfg
        chosen = "" if cfg["capture_all"] else winsys.app_label(cfg["source_exe"])
        open_apps = winsys.apps_with_windows() if running else []
        open_names = {winsys.app_label(exe).lower() for exe, _title in open_apps}
        self.source.blockSignals(True)
        self.source.clear()
        seen = set()

        def add(text, exe):
            key = winsys.app_label(exe).lower() if exe else ""
            if key in seen:
                return
            seen.add(key)
            self.source.addItem(text, exe)

        if chosen:
            missing = running and chosen.lower() not in open_names and winsys.root_pid(chosen) is None
            add(tr("{} (not running)").format(chosen) if missing else chosen, cfg["source_exe"])
        add("Discord", "Discord.exe")
        add(tr("All sound on this PC"), "")
        for exe, title in open_apps:
            name = winsys.app_label(exe)
            short = title if len(title) <= 34 else title[:33] + "…"
            add(name if short.lower() == name.lower() else f"{name}  –  {short}", exe)
        self.source.setCurrentIndex(max(0, self.source.findData("" if cfg["capture_all"] else cfg["source_exe"])))
        self.source.blockSignals(False)

    def _on_source(self, index):
        exe = self.source.itemData(index)
        self._choose_source(not exe, exe or self.cfg["source_exe"])

    def _choose_source(self, everything, exe):
        if self.cfg["capture_all"] == everything and self.cfg["source_exe"] == exe:
            return
        self.cfg["capture_all"] = everything
        self.cfg["source_exe"] = exe
        self.switch_btn.hide()
        self._fill_sources(running=False)
        self.changed.emit("source_exe")

    # ---- game vocabulary -----------------------------------------------------------
    def _fill_vocab(self):
        current = vocab.preset_of(self.cfg["hints"])
        self.vocab.blockSignals(True)
        self.vocab.clear()
        self.vocab.addItem(tr("None"), "")
        for name in vocab.PRESETS:
            self.vocab.addItem(name, name)
        if current == "custom":
            self.vocab.addItem(tr("Custom (set in Advanced)"), "custom")
        self.vocab.setCurrentIndex(max(0, self.vocab.findData(current)))
        self.vocab.blockSignals(False)

    def _on_vocab(self, index):
        name = self.vocab.itemData(index)
        if name != "custom":
            self._set("hints", vocab.PRESETS.get(name, ""))
            self._fill_vocab()

    # ---- getting started -----------------------------------------------------------
    def tick(self, step):
        """Mark a getting-started step as done (called when the app sees it happen)."""
        done = list(self.cfg["checklist"])
        if self.cfg["checklist_hidden"] or step in done:
            return
        self.cfg["checklist"] = done + [step]
        if all(name in self.cfg["checklist"] for name, _text in CHECKLIST):
            self.cfg["checklist_hidden"] = True  # stays on screen for now; gone from the next start
        self._draw_checklist()
        self.changed.emit("checklist")

    def _draw_checklist(self):
        done = self.cfg["checklist"]
        if all(name in done for name, _text in CHECKLIST):
            self.checklist.setText("<b>" + tr("Getting started") + "</b><br>"
                                   f"<span style='color:{theme.color('good')};'>✔</span> "
                                   + tr("Everything works. You are all set."))
            return
        rows = ["<b>" + tr("Getting started") + "</b>"]
        for name, text in CHECKLIST:
            if name in done:
                rows.append(f"<span style='color:{theme.color('good')};'>✔</span> "
                            f"<span style='color:{theme.color('done')};'>{tr(text)}</span>")
            else:
                rows.append(f"<span style='color:{theme.color('faint')};'>○</span> {tr(text)}")
        self.checklist.setText("<br>".join(rows))

    # ---- notices -------------------------------------------------------------------
    def show_fullscreen_warning(self):
        self.fullscreen_banner.show_text(
            tr("A game was running in exclusive fullscreen at {}. Subtitles cannot appear over a game in "
               "that mode: set the game to Borderless or Windowed in its video settings.").format(
                time.strftime("%H:%M")))

    def show_behind(self):
        self.behind_banner.show_text(
            tr("This PC could not keep up at {}: some speech was skipped so that the subtitles stay "
               "current. A lighter performance mode helps, and so does closing other programs.").format(
                time.strftime("%H:%M")))

    def show_update(self, version, url, in_app=False):
        """A newer version exists. `in_app`: this copy can fetch and install it itself, so the
        button does that; otherwise it opens the version's page."""
        if version == self.cfg["update_dismissed"]:
            return
        self._update = (version, url, in_app)
        self._update_state = "offered"
        if in_app:
            self.update_banner.show_text(tr("Version {} is available.").format(version_label(version)),
                                         tr("Update now"), self.update_requested.emit)
        else:
            self.update_banner.show_text(tr("Version {} is available.").format(version_label(version)),
                                         tr("Download"), self._open_update_page)

    def show_update_progress(self, done, total):
        self._update_state = "downloading"
        self.update_banner.show_text(
            tr("Downloading version {}: {} of {} MB").format(version_label(self._update[0]), done >> 20, total >> 20),
            tr("Cancel"), self._cancel_update)

    def show_update_ready(self, at_once=None):
        """The new version is downloaded and checked. Installing closes this app, shows the
        installer's window and opens the new version, so it happens by itself only while the
        user is looking at this window. Someone who went back to their game meanwhile gets a
        button for when it suits them."""
        self._update_state = "ready"
        self.update_banner.show_text(
            tr("Version {} is ready to install. The app will close and open again.").format(version_label(self._update[0])),
            tr("Install now"), self.install_requested.emit)
        if at_once is None:
            # Windows' word for it, not Qt's "active": that one stays true behind a game.
            at_once = self.isVisible() and not self.isMinimized() \
                and winsys.foreground_window() == int(self.winId())
        if at_once:
            self.install_requested.emit()

    def show_update_failed(self):
        self._update_state = "failed"
        self.update_banner.show_text(
            tr("The update could not be downloaded. You can get it from the download page instead."),
            tr("Download"), self._open_update_page)

    def _open_update_page(self):
        self.open_url.emit(self._update[1])

    def _cancel_update(self):
        self.update_cancelled.emit()
        self.show_update(*self._update)

    def _update_dismissed(self):
        """The cross. On the offer it means "not this version". Later it only puts the notice
        away (and stops a download): the next start offers the version again."""
        if self._update_state == "downloading":
            self.update_cancelled.emit()
        elif self._update_state == "offered":
            self._set("update_dismissed", self._update[0])

    def show_language_notice(self, always=False):
        """Subtitles follow a new "My language" at once; the windows were built in the old one and
        only change with a restart. Say so in the language just chosen, and offer the restart."""
        code = self.cfg["my_language"]
        if not always and interface_for(code) == self._shown_in:
            self.language_banner.hide()
            return
        self.language_banner.show_text(
            tr_in(code, N_("Restart {} to see the menus in this language.")).format(APP_NAME),
            tr_in(code, N_("Restart now")), self.restart_requested.emit)

    def ask_restart(self):
        """The pop-up after "My language" changed: restart now, or later? Written in the language
        just chosen. "Later" leaves the notice in the window as a reminder."""
        code = self.cfg["my_language"]
        if self._asking_restart or interface_for(code) == self._shown_in:
            return
        self._asking_restart = True
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setIcon(QMessageBox.Information)
        box.setText(tr_in(code, N_("Restart {} to see the menus in this language.")).format(APP_NAME))
        now = box.addButton(tr_in(code, N_("Restart now")), QMessageBox.AcceptRole)
        box.addButton(tr_in(code, N_("Later")), QMessageBox.RejectRole)
        box.setDefaultButton(now)
        box.exec()
        self._asking_restart = False
        if box.clickedButton() is now:
            self.restart_requested.emit()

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

    def _use_processor(self):
        """The graphics card could not be used: switch to the mode that needs none."""
        self.cfg.data.update(TIERS[processor_tier()])
        self.cpu_btn.hide()
        self.preset_applied.emit()
        self.refresh()

    def _choose_storage(self):
        value = pick_storage(self)
        if value is not None:
            self._set("storage_dir", value)

    def set_state(self, kind, text, gpu_failed=False, no_room=False):
        self._state_kind = kind
        self._paint_dot()
        # An error reads "what failed: why and what to do". The headline takes the first part,
        # the smaller line under it the rest.
        cut = re.search(r"\s*(?::\s+|：\s*)", text) if kind == "error" else None
        head, rest = (text[:cut.start()], text[cut.end():]) if cut else (text, "")
        self._state_text, self._state_rest = text, rest
        self.state_label.setText(head)
        if rest or self.detail.text() == text:
            self.detail.setText(rest)  # the same sentence twice helps nobody
        self.retry_btn.setVisible(kind == "error")
        self.cpu_btn.setVisible(kind == "error" and gpu_failed)
        self.drive_btn.setVisible(kind == "error" and no_room)
        # The chosen app is not open: offer the one thing that works without it.
        self.switch_btn.setVisible(kind == "waiting" and not self.cfg["capture_all"])

    def set_detail(self, text):
        self.detail.setText(self._state_rest if text == self._state_text else text)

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
