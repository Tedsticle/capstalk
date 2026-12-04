"""Look for interface text that does not fit its button, label or tick box, in every language.

  python tools/check_clipping.py

Builds each window in each language, in the light and in the dark look (they use
different widget styles, so text fits differently), and reports any control whose
text needs more width or more height than it was given. The windows are laid out
with the real fonts but never put on the screen, so this is safe to run while the
PC is in use.

At the end it checks a few things the windows must do (a long list of languages
is shortened; the mouse wheel does not change a setting it only passes over).

The main window is checked the way it is really used: opened first, then given the
download bar, the notices and the one-click fixes. It has to grow for them (rows
squeezed flat was a real fault, 2026-12-02), shrink again, and scroll on a screen
too small to show all of it.
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QWheelEvent  # noqa: E402
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QCheckBox, QComboBox, QLabel,  # noqa: E402
                               QLineEdit, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

import urllib.error  # noqa: E402

from dtx import downloads, i18n, theme  # noqa: E402
from dtx.config import DEFAULTS, Config  # noqa: E402
from dtx.home_window import HomeWindow, LanguagePicker, show_heard  # noqa: E402
from dtx.languages import LANGUAGES  # noqa: E402
from dtx.report_dialog import ReportDialog  # noqa: E402
from dtx.settings_window import SettingsWindow  # noqa: E402
from dtx.setup_dialog import SetupDialog  # noqa: E402
from dtx.whatsnew import WhatsNewDialog  # noqa: E402
from dtx.widgets import ScrollPage, WheelGuard  # noqa: E402


def clipped(window, screen):
    problems = []
    for w in window.findChildren(QWidget):
        if not w.isVisible():
            continue
        # A row squeezed flat cuts its text off at the bottom.
        if (isinstance(w, (QPushButton, QCheckBox, QComboBox, QAbstractSpinBox, QLineEdit))
                and w.height() < w.minimumSizeHint().height()
                and not isinstance(w.parent(), (QAbstractSpinBox, QComboBox))):
            problems.append((screen, (getattr(w, "text", None) or type(w).__name__.format)()[:40] or type(w).__name__,
                             f"squeezed: needs {w.minimumSizeHint().height()} px of height, has {w.height()}"))
        if not isinstance(w, (QPushButton, QCheckBox, QLabel, QComboBox)):
            continue
        if isinstance(w, QLabel) and w.wordWrap():
            # Wrapped text is cut only if it needs more height than it has.
            if w.heightForWidth(w.width()) > w.height() + 2:
                problems.append((screen, w.text()[:40], "too tall"))
            continue
        text = w.currentText() if isinstance(w, QComboBox) else w.text()
        if text and w.sizeHint().width() > w.width() + 2:
            problems.append((screen, text[:40], f"needs {w.sizeHint().width()} px, has {w.width()}"))
    return problems


def settle(app, turns=6):
    for _ in range(turns):
        app.processEvents()


def unseen(window):
    """Lay the window out as if shown, without putting it on the screen or taking the keyboard."""
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.setAttribute(Qt.WA_ShowWithoutActivating)
    return window


def fitted(home, screen):
    """The main window is exactly as tall as what it shows, with nothing to scroll."""
    need = home.page.layout().totalHeightForWidth(home.scroller.viewport().width())
    if home.height() != need or home.scroller.verticalScrollBar().isVisible():
        return [(screen, "window height", f"needs {need} px, has {home.height()}")]
    return []


def main():
    sys.stdout.reconfigure(errors="replace")  # a console that cannot print Korean must not stop the check
    app = QApplication([])
    total = 0
    languages = ["en"] + sorted(c for c in i18n.available() if c != "en") + ["zh-TW"]
    for look, lang in [(look, lang) for look in ("light", "dark") for lang in languages]:
        theme.apply(app, look)
        i18n.set_language(lang)
        cfg = Config()
        cfg.save = lambda: None
        cfg.data = dict(DEFAULTS)  # a new user's settings, not this PC's
        cfg.data.update({"my_language": lang, "languages": "ja, ko, fr, de", "x": 100, "y": 100})
        found = []
        setup = SetupDialog(cfg)
        setup._on_language(lang)
        # The main window as a new user meets it: it opens, and only then do things appear in it.
        home = unseen(HomeWindow(cfg))
        home.show()
        settle(app)
        plain = home.height()
        found += clipped(home, "main, just opened") + fitted(home, "main, just opened")
        home.set_progress(i18n.tr("speech model"), 512, 1547)
        settle(app)
        found += clipped(home, "main, downloading") + fitted(home, "main, downloading")
        home.set_progress("", 0, 0)
        home.set_state("waiting", i18n.tr("Waiting for {} to start…").format("Discord"))
        settle(app)
        found += clipped(home, "main, waiting") + fitted(home, "main, waiting")
        home.set_state("listening", i18n.tr("Listening to {}").format("Discord"))
        settle(app)
        if home.height() != plain:
            found.append(("main, listening", "window height", f"did not go back to {plain} px, is {home.height()}"))
        # The same on a small laptop screen: the window stops at the screen and the page scrolls.
        small = unseen(HomeWindow(cfg))
        small.room = lambda: 560
        small.show()
        small.set_progress(i18n.tr("speech model"), 512, 1547)
        settle(app)
        found += clipped(small, "main, small screen")
        if small.height() != 560 or not small.scroller.verticalScrollBar().isVisible():
            found.append(("main, small screen", "window height", f"should be 560 px with a scroll bar, is {small.height()}"))
        small.hide()
        home.hide()
        # Every language ticked: the button that lists them must shorten the list, not widen the window.
        crowd = Config()
        crowd.save = lambda: None
        crowd.data = dict(cfg.data, languages=", ".join(c for c in LANGUAGES if "-" not in c))
        for name, make in (("main", HomeWindow), ("advanced", SettingsWindow)):
            usual, w = unseen(make(cfg)), unseen(make(crowd))
            usual.show()
            w.show()
            settle(app)
            found += clipped(w, f"{name}, every language ticked")
            if w.width() > usual.width():
                found.append((f"{name}, every language ticked", "window width",
                              f"{w.width()} px, {usual.width()} with four languages"))
            usual.hide()
            w.hide()
        home.set_edit_checked(True)
        home.set_progress(i18n.tr("speech model"), 512, 1547)
        # Everything that can appear at once: all the one-click fixes, the three notices, the checklist.
        home.set_state("error", i18n.tr("Could not load the speech model: {}").format(
            downloads.explain(urllib.error.URLError("offline"))), gpu_failed=True)
        home.switch_btn.show()
        home.show_fullscreen_warning()
        home.show_behind()
        home.show_update("9.9.9-beta.9", "")
        home.show_language_notice(always=True)
        picker = LanguagePicker(cfg)
        report = ReportDialog(cfg, i18n.tr("Listening to {}").format("Discord"))
        idea = ReportDialog(cfg, "", None, "idea")
        settings = SettingsWindow(cfg)
        settings.set_hotkey_failures([])
        for name, w in (("setup", setup), ("main", home), ("picker", picker), ("report", report), ("idea", idea),
                        ("what is new", WhatsNewDialog()), ("advanced", settings)):
            unseen(w).show()
            settle(app, 4)
            if name == "main":
                found += fitted(w, "main")
            if name == "advanced":
                tabs = w.findChild(QTabWidget)
                if tabs.tabBar().usesScrollButtons() and tabs.tabBar().sizeHint().width() > tabs.width():
                    found.append(("advanced", "tab bar", "tabs do not all fit"))
                for i in range(tabs.count()):
                    tabs.setCurrentIndex(i)
                    for _ in range(3):
                        app.processEvents()
                    found += clipped(w, f"advanced tab {i + 1}")
                # On a laptop the window is shorter than its tallest tab: the tab scrolls, no row is squeezed.
                w.resize(w.width(), 480)
                for i in range(tabs.count()):
                    tabs.setCurrentIndex(i)
                    settle(app, 3)
                    found += clipped(w, f"advanced tab {i + 1}, short window")
            else:
                found += clipped(w, name)
            w.hide()
        print(f"{look} {lang}: {len(found)} clipped")
        for screen, text, why in found:
            print(f"   {screen}: {text!r} ({why})")
        total += len(found)
    wrong = behaviour(app)
    print(f"behaviour: {len(wrong)} wrong")
    for line in wrong:
        print("   " + line)
    return 1 if total or wrong else 0


def behaviour(app):
    """Things the windows must do that are not about text fitting."""
    wrong = []
    i18n.set_language("en")
    theme.apply(app, "light")
    cfg = Config()
    cfg.save = lambda: None
    cfg.data = dict(DEFAULTS)

    # A long list of languages is shortened on its button and kept whole in the tooltip.
    button = QPushButton()
    every = [c for c in LANGUAGES if "-" not in c and c != "en"]
    cfg.data["languages"] = ", ".join(every)
    show_heard(button, cfg)
    if not button.text().endswith(f"+{len(every) - button.text().count(',') - 1}") or button.toolTip().count(",") != len(every) - 1:
        wrong.append(f"every language ticked: button says {button.text()!r}, tooltip has {button.toolTip().count(',') + 1} names")
    cfg.data["languages"] = "ja, ko"
    show_heard(button, cfg)
    if button.text() != "Japanese, Korean" or button.toolTip():
        wrong.append(f"two languages ticked: button says {button.text()!r}")

    # The mouse wheel does not change a list or a number it only passes over. (That the page then
    # scrolls instead cannot be shown here: Qt only hands a real wheel turn on to the page, not one
    # made by a test. It was tried with a real one on 2026-12-02.)
    def wheel(target):
        at = QPointF(target.rect().center())
        event = QWheelEvent(at, target.mapToGlobal(at), QPoint(0, 0), QPoint(0, -120), Qt.NoButton,
                            Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(target, event)

    inside = QWidget()
    rows = QVBoxLayout(inside)
    combo, spin = QComboBox(), QSpinBox()
    combo.addItems(["one", "two", "three"])
    spin.setRange(0, 9)
    spin.setValue(5)
    for row in [combo, spin] + [QLabel(f"row {i}") for i in range(40)]:
        rows.addWidget(row)
    page = unseen(ScrollPage(inside))
    page.resize(300, 200)
    page.show()
    settle(app)
    wheel(combo)
    wheel(spin)
    if combo.currentIndex() != 1 or spin.value() != 4:
        wrong.append("the wheel test itself: without the guard the wheel should change the boxes")
    combo.setCurrentIndex(0)
    spin.setValue(5)
    guard = WheelGuard(app)
    app.installEventFilter(guard)
    wheel(combo)
    wheel(spin)
    if combo.currentIndex() != 0 or spin.value() != 5:
        wrong.append(f"the wheel changed a setting it only passed over (list {combo.currentIndex()}, number {spin.value()})")
    app.removeEventFilter(guard)
    page.hide()

    # "Show how late each subtitle is": the seconds stand after the language tag, only when asked for.
    from dtx.overlay import OverlayWindow
    overlay = OverlayWindow(cfg)  # never shown
    line = {"text": "Behind you.", "original": "", "tag": "FR→EN", "speaker": 0, "late_s": 2.44}

    def written(**settings):
        cfg.data.update({"show_tag": True, "show_delay": False, "speaker_labels": False})
        cfg.data.update(settings)
        overlay.messages = []
        overlay.show_final(1, dict(line))
        return overlay._layout(overlay.messages[0], 600)[1].text()

    for settings, expected in (({}, "FR→EN  Behind you."),
                               ({"show_delay": True}, "FR→EN · 2.4 s  Behind you."),
                               ({"show_delay": True, "show_tag": False}, "2.4 s  Behind you.")):
        if written(**settings) != expected:
            wrong.append(f"subtitle with {settings}: {written(**settings)!r}, expected {expected!r}")
    line["late_s"] = 14.6
    if written(show_delay=True) != "FR→EN · 15 s  Behind you.":
        wrong.append(f"a long delay is written as {written(show_delay=True)!r}")
    return wrong


if __name__ == "__main__":
    sys.exit(main())
