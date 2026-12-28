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

from dtx import downloads, hardware, i18n, theme  # noqa: E402
from dtx.config import DEFAULTS, Config  # noqa: E402
from dtx.home_window import HomeWindow, LanguagePicker, show_heard  # noqa: E402
from dtx.languages import LANGUAGES  # noqa: E402
from dtx.report_dialog import ReportDialog  # noqa: E402
from dtx.settings_window import SettingsWindow  # noqa: E402
from dtx.setup_dialog import SetupDialog  # noqa: E402
from dtx.whatsnew import WhatsNewDialog  # noqa: E402
from dtx.widgets import ScrollPage, WheelGuard  # noqa: E402


def leave_the_screen():
    """Moves this program to a Windows desktop of its own, which is never displayed.

    The windows are also told not to show themselves (see `unseen`), but on 2026-12-06 a change
    to this check put a hundred of them on the owner's screen in the middle of a game. On a
    desktop of its own nothing this program opens can reach the real screen, whatever a later
    change gets wrong. Same fonts, same style, same screen size. Must run before Qt starts;
    raises instead of carrying on when the move did not work."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.CreateDesktopW.restype = wintypes.HANDLE
    user32.CreateDesktopW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPVOID, wintypes.DWORD,
                                      wintypes.DWORD, wintypes.LPVOID]
    user32.SetThreadDesktop.argtypes = [wintypes.HANDLE]
    user32.GetThreadDesktop.restype = wintypes.HANDLE
    user32.GetThreadDesktop.argtypes = [wintypes.DWORD]
    user32.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
                                                 ctypes.POINTER(wintypes.DWORD)]
    name = f"CapsTalk check {os.getpid()}"
    desktop = user32.CreateDesktopW(name, None, None, 0, 0x10000000, None)  # all rights; gone when this program ends
    if desktop:
        user32.SetThreadDesktop(desktop)
    now, needed = ctypes.create_unicode_buffer(256), wintypes.DWORD()
    user32.GetUserObjectInformationW(user32.GetThreadDesktop(kernel32.GetCurrentThreadId()), 2, now,
                                     ctypes.sizeof(now), ctypes.byref(needed))
    if now.value != name:
        raise OSError(f"could not move to a hidden desktop (still on {now.value!r}): not opening any window")


def on_screen(app):
    """Windows of this program that Windows itself counts as shown: there must be none. (They would
    be on the hidden desktop, so nobody sees them, but it means `unseen` was forgotten somewhere.)"""
    import ctypes
    shown = []
    for w in app.topLevelWidgets():
        handle = w.internalWinId()
        if handle and ctypes.windll.user32.IsWindowVisible(ctypes.c_void_p(int(handle))):
            shown.append(f"{type(w).__name__} {w.windowTitle()[:30]!r}")
    return shown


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


def gaps(window, screen):
    """Wrapped text whose row is taller than the text: bands of blank between the rows of a page.
    (A page that has room to spare must leave it at the bottom, not spread it under every note.)"""
    problems = []
    for w in window.findChildren(QLabel):
        if w.isVisible() and w.wordWrap() and w.text():
            spare = w.height() - w.heightForWidth(w.width())
            if spare > 6:
                problems.append((screen, w.text()[:40], f"{spare} px of blank under it"))
    return problems


def settle(app, turns=6):
    for _ in range(turns):
        app.processEvents()


def unseen(window):
    """Lay the window out as if shown, without putting it on the screen or taking the keyboard."""
    window.setAttribute(Qt.WA_DontShowOnScreen)
    window.setAttribute(Qt.WA_ShowWithoutActivating)
    return window


RADEON = {"index": 0, "name": "AMD Radeon RX 6700 XT", "vendor": "AMD", "memory_mb": 12272, "luid": "",
          "software": False}


def on_amd_pc(make):
    """Builds a window the way a PC with an AMD card gets it: one more performance mode to pick,
    and more text about it. This PC's own card decides what the other windows of the check show."""
    real = hardware.this_pc_card, hardware.detect
    hardware.this_pc_card = lambda: RADEON
    hardware.detect = lambda: {"name": RADEON["name"], "maker": "amd", "memory_mb": RADEON["memory_mb"],
                               "cuda": False}
    try:
        return make()
    finally:
        hardware.this_pc_card, hardware.detect = real


def fitted(home, screen):
    """The main window is exactly as tall as what it shows, with nothing to scroll."""
    need = home.page.layout().totalHeightForWidth(home.scroller.viewport().width())
    if home.height() != need or home.scroller.verticalScrollBar().isVisible():
        return [(screen, "window height", f"needs {need} px, has {home.height()}")]
    return []


def main():
    sys.stdout.reconfigure(errors="replace")  # a console that cannot print Korean must not stop the check
    leave_the_screen()
    app = QApplication([])
    total = 0
    shown = set()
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
        shown.update(f"main: {what}" for what in on_screen(app))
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
        # The update notice in each of its states (an installed copy that updates itself).
        installs = []
        home.install_requested.connect(lambda: installs.append(1))
        for state, change in (("offered", lambda: home.show_update("9.9.9-beta.9", "", True)),
                              ("downloading", lambda: home.show_update_progress(87 << 20, 150 << 20)),
                              ("downloaded", home.show_update_ready),
                              ("failed", home.show_update_failed)):
            change()
            settle(app)
            found += clipped(home, f"main, update {state}") + fitted(home, f"main, update {state}")
        # This window is open, and Qt calls it active, but it is on a desktop nobody looks at: it
        # is not the window in front, so the update must wait for the click.
        if installs:
            found.append(("main, update downloaded", "install", "started by itself in a window that is not in front"))
        home.update_banner.hide()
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
            downloads.explain(urllib.error.URLError("offline"))), gpu_failed=True, no_room=True)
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
        # The same three windows on a PC whose AMD card can run the experimental mode.
        amd_setup = on_amd_pc(lambda: SetupDialog(cfg))
        on_amd_pc(lambda: amd_setup._on_language(lang))
        amd_home = on_amd_pc(lambda: HomeWindow(cfg))
        amd_settings = on_amd_pc(lambda: SettingsWindow(cfg))
        if amd_home.tier.findData("card") < 0 or len(amd_settings.findChildren(QPushButton)) <= len(
                settings.findChildren(QPushButton)):
            found.append(("AMD card", "performance modes", "the mode for AMD and Intel cards is not offered"))
        for name, w in (("setup", setup), ("main", home), ("picker", picker), ("report", report), ("idea", idea),
                        ("what is new", WhatsNewDialog()), ("advanced", settings),
                        ("setup, AMD card", amd_setup), ("main, AMD card", amd_home),
                        ("advanced, AMD card", amd_settings)):
            unseen(w).show()
            settle(app, 4)
            if name.startswith("main"):
                found += fitted(w, name)
            if name.startswith("advanced"):
                tabs = w.findChild(QTabWidget)
                if tabs.tabBar().usesScrollButtons() and tabs.tabBar().sizeHint().width() > tabs.width():
                    found.append((name, "tab bar", "tabs do not all fit"))
                spare = []
                for i in range(tabs.count()):
                    tabs.setCurrentIndex(i)
                    for _ in range(3):
                        app.processEvents()
                    found += clipped(w, f"{name} tab {i + 1}") + gaps(w, f"{name} tab {i + 1}")
                    page = tabs.widget(i)
                    spare.append(page.viewport().height()
                                 - page.widget().layout().totalHeightForWidth(page.viewport().width()))
                # The window is as tall as its tallest tab needs. One line to spare at the bottom is
                # fine: the height is worked out before the window's exact width is known.
                if min(spare) > 24:
                    found.append((name, "window height", f"{min(spare)} px taller than its tallest tab needs"))
                # On a laptop the window is shorter than its tallest tab: the tab scrolls, no row is squeezed.
                w.resize(w.width(), 480)
                for i in range(tabs.count()):
                    tabs.setCurrentIndex(i)
                    settle(app, 3)
                    found += clipped(w, f"{name} tab {i + 1}, short window")
            else:
                found += clipped(w, name)
            shown.update(f"{name}: {what}" for what in on_screen(app))
            w.hide()
        shown.update(f"after the windows were hidden: {what}" for what in on_screen(app))
        print(f"{look} {lang}: {len(found)} clipped", flush=True)
        for screen, text, why in found:
            print(f"   {screen}: {text!r} ({why})")
        total += len(found)
    wrong = behaviour(app)
    wrong += [f"a window was really shown ({what})" for what in sorted(shown)]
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

    # The update notice. An installed copy fetches the new version at one click; the download
    # page is what is left when it cannot.
    cfg.data["update_dismissed"] = ""
    home = HomeWindow(cfg)  # never shown
    asked = []
    home.update_requested.connect(lambda: asked.append("update"))
    home.update_cancelled.connect(lambda: asked.append("cancel"))
    home.install_requested.connect(lambda: asked.append("install"))
    home.open_url.connect(asked.append)
    banner = home.update_banner

    def press(expected_button, expected_result, what):
        asked.clear()
        if banner.action.text() != expected_button or banner.isHidden():
            wrong.append(f"update notice, {what}: the button says {banner.action.text()!r}, not {expected_button!r}")
        banner.action.click()
        if asked != [expected_result]:
            wrong.append(f"update notice, {what}: pressing the button gave {asked}, not {expected_result!r}")

    home.show_update("9.9.9-beta.2", "the page", True)
    if "9.9.9 beta 2" not in banner.label.text():
        wrong.append(f"update notice writes the version as in {banner.label.text()!r}, not as the window's last line does")
    home.show_update("9.9.9", "the page", True)
    press("Update now", "update", "installed copy")
    home.show_update_progress(50 << 20, 150 << 20)
    if "50" not in banner.label.text() or "150" not in banner.label.text() or "9.9.9" not in banner.label.text():
        wrong.append(f"update notice while downloading says {banner.label.text()!r}")
    press("Cancel", "cancel", "downloading")
    if banner.action.text() != "Update now":
        wrong.append("update notice: after Cancel the offer is not back")
    home.show_update_progress(150 << 20, 150 << 20)
    asked.clear()
    home.show_update_ready()  # this window is not the one in front: it waits for a click
    if asked:
        wrong.append(f"update notice: installed by itself while the window was not in front ({asked})")
    press("Install now", "install", "downloaded")
    # "In front" is Windows' word, not Qt's: a window Qt calls active can sit behind a game (seen in
    # the installed copy on 2026-12-07: it installed at once with another window in front).
    home.isActiveWindow = lambda: True
    asked.clear()
    home.show_update_ready()
    if asked:
        wrong.append("update notice: installed by itself in a window Qt calls active but Windows has not in front")
    from dtx import winsys
    real_front = winsys.foreground_window
    winsys.foreground_window = lambda: int(home.winId())
    home.isVisible = lambda: True  # (it is never really shown here)
    try:
        home.show_update_ready()
    finally:
        winsys.foreground_window = real_front
        del home.isVisible
    if asked != ["install"]:
        wrong.append(f"update notice: with the window in front the update should install at once, got {asked}")
    home.show_update_failed()
    press("Download", "the page", "download failed")
    home.show_update("9.9.9", "the page", False)
    press("Download", "the page", "copy that cannot update itself")
    # The cross: during a download it stops the download and the offer comes back next time;
    # on the offer itself it means "not this version".
    home.show_update("9.9.9", "the page", True)
    home.show_update_progress(1 << 20, 150 << 20)
    asked.clear()
    banner._close()
    if asked != ["cancel"] or cfg["update_dismissed"]:
        wrong.append(f"update notice closed while downloading: {asked}, dismissed {cfg['update_dismissed']!r}")
    home.show_update("9.9.9", "the page", True)
    banner._close()
    home.show_update("9.9.9", "the page", True)
    if cfg["update_dismissed"] != "9.9.9" or not banner.isHidden():
        wrong.append("update notice closed on the offer: the version is offered again")

    # A full drive: the main window offers another one for the downloads, only then, and the
    # folder the person picks becomes the setting (a tester's C: was full and nothing could be changed).
    from dtx import home_window as home_module, storage
    failed = "Could not load the speech model: Not enough free disk space on drive C"
    home.set_state("error", failed, no_room=True)
    if home.drive_btn.isHidden() or home.retry_btn.isHidden():
        wrong.append("full drive: the main window does not offer another drive next to Try again")
    home.set_state("error", failed)
    if not home.drive_btn.isHidden():
        wrong.append("another drive is offered for a failure that is not about room")
    home.set_state("listening", "Listening to Discord", no_room=True)
    if not home.drive_btn.isHidden():
        wrong.append("another drive is offered while everything works")
    told = []
    home.changed.connect(told.append)
    real_pick, before = home_module.pick_storage, cfg["storage_dir"]
    try:
        home_module.pick_storage = lambda _parent: None  # the person closed the question
        home.drive_btn.click()
        if told or cfg["storage_dir"] != before:
            wrong.append(f"closing the folder question changed the setting ({told})")
        home_module.pick_storage = lambda _parent: "X:\\Elsewhere\\CapsTalk"
        home.drive_btn.click()
        if told != ["storage_dir"] or cfg["storage_dir"] != "X:\\Elsewhere\\CapsTalk":
            wrong.append(f"picking a folder gave {told} and {cfg['storage_dir']!r}")
    finally:
        home_module.pick_storage = real_pick
        cfg.data["storage_dir"] = before
    from dtx.settings_window import SettingsWindow
    shown = SettingsWindow(cfg).storage_path  # never shown
    if shown.text() != storage.folder() or not shown.isReadOnly():
        wrong.append(f"Advanced settings shows the downloads in {shown.text()!r}, they are in {storage.folder()!r}")
    return wrong


if __name__ == "__main__":
    sys.exit(main())
