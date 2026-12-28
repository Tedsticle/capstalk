"""Wires the engine, overlay, settings window, tray icon and hotkeys together."""
import ctypes
import os
import sys
import threading
import time
import traceback
from collections import deque

from PySide6.QtCore import QObject, QPoint, QProcess, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import downloads, i18n, storage, theme, updates, whatsnew, winsys
from .appinfo import APP_ID, APP_NAME, PUBLISHER, VERSION
from .config import DATA_DIR, LOG_DIR, Config
from .i18n import tr
from .engine import Engine, describe_error
from .home_window import HomeWindow
from .hotkeys import Hotkeys
from .languages import base
from .overlay import OverlayWindow
from .report_dialog import ReportDialog
from .settings_window import SettingsWindow
from .setup_dialog import SetupDialog
from .widgets import WheelGuard

ENGINE_KEYS = {"model", "device", "cpu_threads", "mt_model", "mt_device", "mt_big", "source_exe", "capture_all"}
FULLSCREEN_CHECK_MS = 5000
RESTART_FLAG = "--restarted"
RESTART_WAIT_S = 30  # how long a restarted copy waits for the old one to finish closing


def _log(text):
    """Append a line to app.log in the data folder (kept small)."""
    try:
        path = os.path.join(DATA_DIR, "app.log")
        if os.path.exists(path) and os.path.getsize(path) > 500_000:
            os.replace(path, path + ".old")
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(text) + "\n")
    except OSError:
        pass


def _make_icon():
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#2B6CB0"))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 8, 56, 42, 10, 10)
    p.drawPolygon([QPoint(16, 48), QPoint(16, 62), QPoint(30, 48)])
    p.setPen(QColor("white"))
    p.setFont(QFont("Segoe UI", 20, QFont.Bold))
    p.drawText(pix.rect().adjusted(4, 8, -4, -14), Qt.AlignCenter, "文A")
    p.end()
    return QIcon(pix)


class _Background(QObject):
    """Carries results from worker threads back to the window thread."""
    update_found = Signal(str, str, object)  # version, page address, installer (see updates.installer_of)
    update_progress = Signal(object, int, int)  # which download, bytes done, bytes in all
    update_ready = Signal(object, str)          # which download, the installer's path
    update_failed = Signal(object)              # which download


class App:
    def __init__(self, qt_app, cfg, first_run=False):
        self.qt = qt_app
        self.cfg = cfg
        self.overlay = OverlayWindow(self.cfg)
        self.home = HomeWindow(self.cfg)
        self.settings = SettingsWindow(self.cfg)
        self.engine = Engine(self.cfg)
        self.hotkeys = Hotkeys()
        qt_app.installNativeEventFilter(self.hotkeys)
        icon = _make_icon()
        qt_app.setWindowIcon(icon)
        self._state = ("loading", tr("Starting…"))
        self._status_text = ""
        self._logged = deque(maxlen=4)
        self._tray_tip_shown = False
        self._fullscreen = False
        self._background = _Background()
        self._background.update_found.connect(self._on_update_found)
        self._background.update_progress.connect(self._on_update_progress)
        self._background.update_ready.connect(self._on_update_ready)
        self._background.update_failed.connect(self._on_update_failed)
        self._update = None          # the newer release found: (version, page, installer)
        self._update_stop = None     # set to stop the download of it that is running
        self._update_thread = None
        self._update_file = ""       # the downloaded and checked installer

        # Saving is debounced so dragging a spin box doesn't hammer the disk.
        self._save_timer = QTimer()
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self.cfg.save)
        self._restart_timer = QTimer()
        self._restart_timer.setSingleShot(True)
        self._restart_timer.timeout.connect(self.engine.restart)
        self._fullscreen_timer = QTimer()
        self._fullscreen_timer.timeout.connect(self._check_fullscreen)
        self._fullscreen_timer.start(FULLSCREEN_CHECK_MS)

        e, o, s, h = self.engine, self.overlay, self.settings, self.home
        e.partial.connect(o.show_partial)
        e.final.connect(self._on_final)
        e.dropped.connect(o.drop)
        e.status.connect(self._on_status)
        e.state.connect(self._on_state)
        e.progress.connect(h.set_progress)
        e.heard.connect(self._on_heard)
        e.behind.connect(self._on_behind)
        e.hurried.connect(self._on_hurried)
        e.level.connect(s.set_level)
        e.level.connect(h.set_level)
        s.changed.connect(lambda key: (self._on_changed(key), h.refresh()))
        s.edit_toggled.connect(self.set_edit_mode)
        s.test_message.connect(self._test_message)
        s.report_requested.connect(self.report_glitch)
        s.idea_requested.connect(self.suggest_idea)
        s.open_url.connect(self._open_url)
        h.changed.connect(lambda key: (self._on_changed(key), s.refresh_all()))
        h.preset_applied.connect(lambda: (self._on_changed("device"), s.refresh_all()))
        h.edit_toggled.connect(self.set_edit_mode)
        h.pause_toggled.connect(self.set_paused)
        h.test_message.connect(self._test_message)
        h.advanced_requested.connect(self.show_settings)
        h.report_requested.connect(self.report_glitch)
        h.idea_requested.connect(self.suggest_idea)
        h.retry_requested.connect(self.engine.restart)
        h.open_url.connect(self._open_url)
        h.restart_requested.connect(self.restart)
        h.update_requested.connect(self._download_update)
        h.update_cancelled.connect(self._cancel_update)
        h.install_requested.connect(self._install_update)
        h.quit_requested.connect(self.quit)
        h.hidden_to_tray.connect(self._on_hidden)
        o.geometry_edited.connect(self._on_geometry_edited)

        self.tray = QSystemTrayIcon(icon)
        self.tray.setToolTip(APP_NAME)
        menu = QMenu()
        act_open = QAction(tr("Open {}").format(APP_NAME), menu)
        act_open.triggered.connect(self.show_home)
        self.act_visible = QAction(tr("Show overlay"), checkable=True, checked=True)
        self.act_visible.toggled.connect(self.set_overlay_visible)
        self.act_edit = QAction(tr("Move / resize overlay"), checkable=True)
        self.act_edit.toggled.connect(self.set_edit_mode)
        self.act_pause = QAction(tr("Pause listening"), checkable=True)
        self.act_pause.toggled.connect(self.set_paused)
        act_clear = QAction(tr("Clear messages"), menu)
        act_clear.triggered.connect(self.clear)
        act_logs = QAction(tr("Open transcripts folder"), menu)
        act_logs.triggered.connect(lambda: (os.makedirs(LOG_DIR, exist_ok=True), os.startfile(LOG_DIR)))
        act_report = QAction(tr("Report a glitch…"), menu)
        act_report.triggered.connect(self.report_glitch)
        act_quit = QAction(tr("Quit"), menu)
        act_quit.triggered.connect(self.quit)
        menu.addAction(act_open)
        menu.addSeparator()
        for a in (self.act_visible, self.act_edit, self.act_pause, act_clear):
            menu.addAction(a)
        menu.addSeparator()
        menu.addAction(act_logs)
        menu.addAction(act_report)
        menu.addSeparator()
        menu.addAction(act_quit)
        self.menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda reason: self.show_home() if reason in (QSystemTrayIcon.Trigger,
                                                          QSystemTrayIcon.DoubleClick) else None)
        self.tray.show()

        self._register_hotkeys()
        o.show()
        self.show_home()
        if first_run:
            # Let a new user see and place the subtitle box straight away.
            self.set_edit_mode(True)
        e.start()
        if cfg["check_updates"]:
            QTimer.singleShot(8000, self._check_updates)
        # The first start after an update: say once what is new. (A new install has seen it all.)
        if whatsnew.due(cfg, first_run):
            QTimer.singleShot(700, self._show_whats_new)
        elif cfg["seen_version"] != VERSION:
            cfg["seen_version"] = VERSION
            self._save_timer.start(400)

    # ---- actions ---------------------------------------------------------
    def show_home(self):
        self.home.show()
        self.home.raise_()
        self.home.activateWindow()

    def show_settings(self):
        self.settings.show()
        self.settings.raise_()
        self.settings.activateWindow()

    def _show_whats_new(self):
        # open(), not exec(): the app goes on working behind it and nothing waits for the click.
        self._whats_new = whatsnew.WhatsNewDialog(self.home if self.home.isVisible() else None)
        self._whats_new.open()
        self.cfg["seen_version"] = VERSION
        self._save_timer.start(400)

    def report_glitch(self):
        ReportDialog(self.cfg, self._status_text, self.home if self.home.isVisible() else None, log=_log).exec()

    def suggest_idea(self):
        ReportDialog(self.cfg, self._status_text, self.home if self.home.isVisible() else None, "idea",
                     log=_log).exec()

    def set_overlay_visible(self, on):
        self.overlay.setVisible(on)
        if self.act_visible.isChecked() != on:
            self.act_visible.setChecked(on)

    def set_edit_mode(self, on):
        if on:
            self.set_overlay_visible(True)
        elif self.overlay.edit_mode:
            self.home.tick("placed")  # the box was open for moving and has now been locked
        self.overlay.set_edit_mode(on)
        self.settings.set_edit_checked(on)
        self.home.set_edit_checked(on)
        if self.act_edit.isChecked() != on:
            self.act_edit.setChecked(on)

    def set_paused(self, on):
        self.engine.paused = on
        if self.act_pause.isChecked() != on:
            self.act_pause.setChecked(on)
        self.home.set_pause_checked(on)
        self._on_status(tr("Paused") if on else tr("Listening resumed"))
        if on:
            self.home.set_state("paused", tr("Paused"))
        else:
            self.home.set_state(*self._state, gpu_failed=self.engine.transcriber.gpu_failed,
                                no_room=self._no_room())

    def clear(self):
        """Clear the overlay and forget the voices heard so far (speaker letters start again at A)."""
        self.overlay.clear()
        self.engine.reset_speakers()

    def quit(self):
        self.hotkeys.unregister_all()
        self.tray.hide()
        self.cfg.save()
        self.engine.stop()
        # Not qt.quit(): that first asks every window to close, and the main window answers "no,
        # just hide me" (closing it keeps the app in the tray). Depending on the order Qt happened
        # to ask in, the app then stayed alive with nothing on screen and blocked the next start.
        for window in (self.home, self.settings, self.overlay):
            window.hide()
        self.qt.exit(0)

    def restart(self):
        """Start a fresh copy of this app, then close this one. The new copy waits for this one
        to be gone (see main), so there are never two at work."""
        self.cfg.save()
        started = QProcess.startDetached(*restart_command(), os.getcwd())
        if started[0] if isinstance(started, tuple) else started:
            self.quit()
        else:
            _log("Could not start a new copy; still running the old one")

    # ---- events ----------------------------------------------------------
    def _register_hotkeys(self):
        c = self.cfg
        failed = self.hotkeys.register([
            (c["hotkey_toggle"], lambda: self.set_overlay_visible(not self.overlay.isVisible())),
            (c["hotkey_edit"], lambda: self.set_edit_mode(not self.overlay.edit_mode)),
            (c["hotkey_clear"], self.clear),
            (c["hotkey_pause"], lambda: self.set_paused(not self.engine.paused)),
        ])
        self.settings.set_hotkey_failures(failed)

    def _on_changed(self, key):
        self._save_timer.start(400)
        if key == "theme":
            theme.apply(self.qt, self.cfg["theme"])
            self.home.restyle()
        elif key.startswith("hotkey_"):
            self._register_hotkeys()
        elif key == "storage_dir":
            # Another folder for the downloads: remember the one before it until its files have
            # been moved (the engine does that when it starts again, see Engine._settle).
            new = self.cfg["storage_dir"] or storage.HOME
            left = []
            for place in [*self.cfg["storage_left"], storage.folder()]:
                same = [os.path.normcase(p) for p in (new, storage.HOME, *left)]
                if os.path.normcase(place) not in same:
                    left.append(place)
            self.cfg["storage_left"] = left
            storage.use(self.cfg["storage_dir"], left)
            self.settings.refresh_all()
            self._restart_timer.start(600)
        elif key in ENGINE_KEYS:
            self._restart_timer.start(600)
        else:
            self.overlay.apply_config()

    def _on_geometry_edited(self):
        self.settings.refresh_geometry()
        self._save_timer.start(400)

    def _on_hidden(self):
        if not self._tray_tip_shown:
            self._tray_tip_shown = True
            self.tray.showMessage(
                APP_NAME,
                tr("Still running. Click this icon to open it again, or right-click it to quit."),
                QSystemTrayIcon.Information, 6000)

    def _on_status(self, text):
        self._status_text = text
        if text not in self._logged:  # a retry every few seconds should not fill the log
            self._logged.append(text)
            _log(text)
        self.settings.set_status(text)
        self.home.set_detail(text)
        self.overlay.show_status(text)

    def _on_state(self, kind, text):
        self._state = (kind, text)
        if kind in ("listening", "waiting"):
            self.home.tick("model")  # the engine only gets this far once the models are loaded
        if not self.engine.paused:
            self.home.set_state(kind, text, gpu_failed=self.engine.transcriber.gpu_failed,
                                no_room=self._no_room())

    def _no_room(self):
        """The models could not be fetched because their drive is full, or is not there (an
        unplugged drive): the main window then offers to keep them somewhere else."""
        return self.engine.transcriber.problem == "space" or not os.path.isdir(storage.folder())

    def _on_behind(self, skipped):
        # Log the first one and then every tenth: the log says how often, never what was said.
        if skipped == 1 or skipped % 10 == 0:
            _log(f"Not keeping up: {skipped} sentence(s) skipped so far (more than "
                 f"{self.cfg['max_late_s']} s late)")
        self.home.show_behind()

    def _on_hurried(self, rushed, left_out):
        # The first time and then every 25th: how often, never what was said.
        total = rushed + left_out
        if total == 1 or total % 25 == 0:
            _log(f"Behind the conversation: {rushed} sentence(s) done the fast way, "
                 f"{left_out} very short sound(s) left out so far")

    def _on_heard(self):
        self.home.speech_heard()
        self.home.tick("sound")

    def _on_final(self, id_, payload):
        self.overlay.show_final(id_, payload)
        self.home.show_last(payload["text"])
        self.home.tick("subtitle")
        if self.cfg["log_to_file"]:
            try:
                os.makedirs(LOG_DIR, exist_ok=True)
                path = os.path.join(LOG_DIR, time.strftime("%Y-%m-%d") + ".txt")
                with open(path, "a", encoding="utf-8") as f:
                    who = chr(64 + payload["speaker"]) + " " if payload.get("speaker") else ""
                    f.write(f"[{time.strftime('%H:%M:%S')}] {who}[{payload['tag']}] {payload['text']}\n")
                    if payload["original"]:
                        f.write(f"           ({payload['original']})\n")
            except OSError:
                pass

    def _test_message(self):
        mine = base(self.cfg["my_language"]).upper()
        self.overlay.show_final(-int(time.time() * 1000) % 1_000_000 - 10, {
            "text": tr("This is a test subtitle. Real ones appear here when someone speaks."),
            "original": "", "tag": mine, "speaker": 1})

    def _check_fullscreen(self):
        """Warn once each time a game takes the screen in exclusive fullscreen: subtitles cannot show there."""
        now = winsys.exclusive_fullscreen_running()
        if now and not self._fullscreen:
            _log("Exclusive fullscreen detected: subtitles cannot appear over the game")
            self.home.show_fullscreen_warning()
        self._fullscreen = now

    def _check_updates(self):
        def work():
            found = updates.newer_release()
            if found:
                self._background.update_found.emit(*found)
            if updates.can_install() and not (found and found[2]):
                updates.tidy()  # the installer of the update that has just been made

        threading.Thread(target=work, name="update-check", daemon=True).start()

    # ---- updating from inside the app ------------------------------------
    # Only ever on the user's click, never by itself: they may be in a game.
    def _on_update_found(self, version, page, installer):
        self._update = (version, page, installer)
        self.home.show_update(version, page, bool(installer) and updates.can_install())

    def _download_update(self):
        if not self._update or not self._update[2]:
            return
        self._cancel_update()
        installer = self._update[2]
        stop = self._update_stop = threading.Event()
        previous, background = self._update_thread, self._background
        self.home.show_update_progress(0, installer["size"])

        def work():
            if previous:
                previous.join()  # two downloads must never write into one file
            downloads.stop_when(stop.is_set)
            try:
                path = updates.fetch_installer(
                    installer, lambda done, total: background.update_progress.emit(stop, done, total))
            except downloads.Cancelled:
                return
            except Exception as e:  # noqa: BLE001
                # An UpdateProblem's own words are fixed text; what caused it goes through describe_error.
                what = str(e) if isinstance(e, updates.UpdateProblem) else describe_error(e)
                why = f" ({describe_error(e.__cause__)})" if e.__cause__ else ""
                _log(f"Update to {self._update[0]} not downloaded: {what}{why}")
                background.update_failed.emit(stop)
            else:
                background.update_ready.emit(stop, path)

        self._update_thread = threading.Thread(target=work, name="update-download", daemon=True)
        self._update_thread.start()

    def _cancel_update(self):
        if self._update_stop:
            self._update_stop.set()
        self._update_file = ""

    def _current(self, download):
        """Is this news from the download that is wanted now (not from one that was cancelled)?"""
        return download is self._update_stop and not download.is_set()

    def _on_update_progress(self, download, done, total):
        if self._current(download):
            self.home.show_update_progress(done, total)

    def _on_update_ready(self, download, path):
        if self._current(download):
            self._update_file = path
            _log(f"Update to {self._update[0]} downloaded and checked")
            self.home.show_update_ready()

    def _on_update_failed(self, download):
        if self._current(download):
            self.home.show_update_failed()

    def _install_update(self):
        """Run the downloaded installer and close: it replaces this copy, keeps the settings and
        the downloaded models, and starts the new version."""
        path, installer = self._update_file, self._update[2] if self._update else None
        if not path or not installer:
            return
        # It may have waited a while for the click: it must still be the file that was checked.
        if not updates.intact(path, installer):
            _log("The downloaded update is no longer the published file; not installed")
            self._update_file = ""
            self.home.show_update_failed()
            return
        self.cfg.save()
        started = QProcess.startDetached(path, ["/silent"], os.path.dirname(path))
        if started[0] if isinstance(started, tuple) else started:
            _log(f"Installing version {self._update[0]}")
            self.quit()
        else:
            _log("The update's installer could not be started")
            self.home.show_update_failed()

    @staticmethod
    def _open_url(url):
        QDesktopServices.openUrl(QUrl(url))


def restart_command():
    """(program, arguments) that start this app again, marked as a restart."""
    if getattr(sys, "frozen", False):
        return sys.executable, [RESTART_FLAG]
    return sys.executable, [os.path.abspath(sys.argv[0]), RESTART_FLAG]


def only_copy(name, wait_s=0.0):
    """True when this is the only running copy. A named Windows mutex marks the running one; after
    "Restart now" the old copy is still closing, so the new one waits up to `wait_s` for it."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    deadline = time.monotonic() + wait_s
    while True:
        ctypes.set_last_error(0)
        handle = kernel32.CreateMutexW(None, False, name)
        if ctypes.get_last_error() != 183:  # 183: it already exists, so another copy is running
            return True  # the mutex stays ours until this copy ends
        kernel32.CloseHandle(handle)
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.25)


def main():
    # Only one copy at a time.
    if not only_copy(APP_ID + "OverlaySingleton", RESTART_WAIT_S if RESTART_FLAG in sys.argv else 0):
        return 0
    sys.excepthook = lambda kind, value, tb: _log("ERROR " + "".join(traceback.format_exception(kind, value, tb)))
    threading.excepthook = lambda a: _log("ERROR " + "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    _log(f"--- started {VERSION}")
    # Give the app its own taskbar identity, so Windows shows our icon instead of Python's
    # when running from source.
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{PUBLISHER}.{APP_ID}")
    except Exception:  # noqa: BLE001
        pass
    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)
    qt_app.setWindowIcon(_make_icon())
    wheel_guard = WheelGuard(qt_app)
    qt_app.installEventFilter(wheel_guard)
    cfg = Config()
    theme.apply(qt_app, cfg["theme"])
    first_run = not cfg["setup_done"]
    if first_run and not SetupDialog(cfg).exec():
        return 0
    i18n.set_language(cfg["my_language"])
    app = App(qt_app, cfg, first_run)  # noqa: F841 - keep alive
    return qt_app.exec()
