"""The "Report a glitch" window: describe the problem, see exactly what is sent, send it.
The same window, with other words, is "Send feedback" (kind="idea"; called "Suggest an idea"
up to 0.4.0-beta.2, when testers wrote to the owner privately because what they had to say,
"the translation is bad", was neither a glitch nor an idea)."""
import threading
import time

from PySide6.QtCore import Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from . import report, theme
from .i18n import tr

_last_sent = [0.0]
MIN_GAP_S = 60  # one report a minute is plenty; this also stops a stuck button flooding the page


class ReportDialog(QDialog):
    _finished = Signal(bool, str)

    def __init__(self, cfg, status="", parent=None, kind="glitch", log=None):
        super().__init__(parent)
        self.cfg = cfg
        self._log = log  # app.log's writer: a report that fails says why there, for the next one
        self._status = status
        self._kind = kind
        idea = kind == "idea"
        self.setWindowTitle(tr("Send feedback") if idea else tr("Report a glitch"))
        self.setMinimumWidth(560)
        box = QVBoxLayout(self)

        ask = QLabel(tr("Tell us what you think: what works badly, what you would like added or changed. "
                        "A sentence or two is enough.") if idea
                     else tr("What went wrong? A sentence or two helps a lot."))
        ask.setWordWrap(True)
        box.addWidget(ask)
        self.description = QPlainTextEdit()
        self.description.setFixedHeight(80)
        self.description.textChanged.connect(self._refresh)
        box.addWidget(self.description)
        box.addWidget(self._note(tr("Please leave out names and private details: reports are posted on "
                                    "the project's public page.")))

        box.addSpacing(6)
        box.addWidget(QLabel(tr("Exactly this will be sent. Nothing anyone said is included.")))
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(120 if idea else 240)
        self.preview.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        box.addWidget(self.preview)

        self.result = QLabel("")
        self.result.setWordWrap(True)
        box.addWidget(self.result)

        row = QHBoxLayout()
        self.send_btn = QPushButton(tr("Send report"))
        self.send_btn.setDefault(True)
        self.send_btn.clicked.connect(self._send)
        copy = QPushButton(tr("Copy report"))
        copy.clicked.connect(self._copy)
        close = QPushButton(tr("Close"))
        close.clicked.connect(self.reject)
        row.addWidget(self.send_btn)
        row.addWidget(copy)
        row.addStretch(1)
        row.addWidget(close)
        box.addLayout(row)

        self._finished.connect(self._on_finished)
        if not report.can_send():
            self.send_btn.setEnabled(False)
            self.result.setText(tr("This copy cannot send reports by itself. Click “Copy report” and "
                                   "paste it in a message to the person who gave you the app."))
        self._refresh()

    @staticmethod
    def _note(text):
        note = QLabel(text)
        note.setWordWrap(True)
        return theme.mark(note, "muted")

    def _compose(self):
        return report.compose(self.cfg, self.description.toPlainText(), self._status, self._kind)

    def _refresh(self):
        title, body = self._compose()
        self.preview.setPlainText(title + "\n\n" + body)

    def _copy(self):
        QGuiApplication.clipboard().setText(self.preview.toPlainText())
        self.result.setText(tr("Copied. Paste it in a message to the person who gave you the app."))

    def _send(self):
        if time.monotonic() - _last_sent[0] < MIN_GAP_S:
            self.result.setText(tr("A report was sent a moment ago. Please wait a minute before sending another."))
            return
        title, body = self._compose()
        self.send_btn.setEnabled(False)
        self.result.setText(tr("Sending…"))

        def work():
            try:
                report.send(title, body, self._kind)
                self._finished.emit(True, "")
            except Exception as e:  # noqa: BLE001
                why = report.why_not_sent(e)
                if self._log:
                    self._log("Report not sent: " + why)
                self._finished.emit(False, why)

        threading.Thread(target=work, name="report", daemon=True).start()

    def _on_finished(self, ok, error):
        if ok:
            _last_sent[0] = time.monotonic()
            self.result.setText(tr("Sent. Thank you!"))
            self.description.setReadOnly(True)
        else:
            self.send_btn.setEnabled(True)
            self.result.setText(tr("Could not send the report: {}").format(error) + " "
                                + tr("You can also click “Copy report” and paste it in a message to the "
                                     "person who gave you the app."))
