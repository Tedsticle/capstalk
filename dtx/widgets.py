"""Small pieces the windows share: sizes that suit the screen, pages that scroll, a calmer wheel."""
import os

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtWidgets import (QAbstractSpinBox, QComboBox, QFileDialog, QFrame, QLabel, QMessageBox,
                               QScrollArea, QVBoxLayout, QWidget)

from . import storage
from .appinfo import APP_NAME
from .i18n import tr

TITLE_BAR = 40  # room kept for a window's title bar and borders, before Windows has drawn them


def pick_storage(parent):
    """Ask in which folder the big downloads (models, NVIDIA libraries) should be kept.

    Returns the new value of the setting `storage_dir` ("" = with the settings, the default), or
    None when the person closed the question. The app takes a folder of its own inside the one
    that was picked (storage.chosen), so a whole drive can be pointed at."""
    while True:
        picked = QFileDialog.getExistingDirectory(parent, tr("Where to keep the downloaded files"))
        if not picked:
            return None
        path = storage.chosen(picked)
        if not storage.refusal(path):
            return "" if os.path.normcase(path) == os.path.normcase(storage.HOME) else path
        QMessageBox.warning(parent, APP_NAME, tr("{} cannot keep its files in that folder. Please choose "
                                                 "another one.").format(APP_NAME))


def natural_size(window):
    """The size a window wants, or as much of it as the screen has room for.

    Left to itself Qt opens a window no taller than two thirds of the screen. On a laptop
    (1080p at 125 % or 150 %) that is less than some of our windows need, and Qt then squeezes
    their rows flat rather than open the window a little taller."""
    window.ensurePolished()
    for child in window.findChildren(QWidget):
        child.ensurePolished()  # the look decides paddings, and so heights
    layout = window.layout()
    size = layout.totalSizeHint().expandedTo(window.minimumSize())
    if layout.hasHeightForWidth():
        size.setHeight(max(size.height(), layout.totalHeightForWidth(size.width())))
    room = window.screen().availableGeometry()
    return QSize(min(size.width(), room.width() - 16), min(size.height(), room.height() - TITLE_BAR))


class ScrollPage(QScrollArea):
    """A page that scrolls when its window is too short for it, instead of squeezing its rows.
    It asks for all the room its content wants, so a window that has the room shows everything."""

    def __init__(self, content):
        super().__init__()
        self.setFrameShape(QFrame.NoFrame)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        # Room to spare goes below the content. Left to itself a form spreads it under every
        # wrapped note it has, as bands of blank between its rows.
        holder = QWidget()
        rows = QVBoxLayout(holder)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)
        rows.addWidget(content)
        rows.addStretch(1)
        self.setWidget(holder)
        self.fit_width = 0  # see share_width
        # see-through, so the page keeps the background of whatever it sits in (a tab, a window)
        for part in (content, holder, self.viewport()):
            part.setAutoFillBackground(False)

    def _bar(self):
        return self.verticalScrollBar().sizeHint().width()

    def sizeHint(self):
        # The height the content needs at the width it will really have. Its own guess assumes
        # every wrapped note is as narrow as that note would like, and so far too many lines.
        size = self.widget().sizeHint()
        width = max(size.width(), self.fit_width) + self._bar()  # no bar shown: the content has its room too
        layout = self.widget().layout()
        height = layout.totalHeightForWidth(width) if layout.hasHeightForWidth() else size.height()
        return QSize(width, height)

    def minimumSizeHint(self):
        least = self.widget().minimumSizeHint()
        return QSize(least.width() + self._bar(), min(least.height(), 160))


class Note(QLabel):
    """Small print that wraps, for a row of a form.

    Qt's form layout makes a row as tall as its field asks to be by itself, and a wrapped label
    asks for the lines it would need if it were narrow. In a wide form that left bands of blank
    under every note. This one asks for a single line; the lines it really needs at the width it
    gets come from heightForWidth, which the layouts consult as well."""

    def __init__(self, text):
        super().__init__(text)
        self.setWordWrap(True)

    def sizeHint(self):
        return QSize(super().sizeHint().width(), self.minimumSizeHint().height())


def share_width(pages):
    """Tell pages that take turns in one place (tabs) that all are as wide as the widest of them,
    so that each asks for the height its text needs at that width."""
    widest = max(page.widget().sizeHint().width() for page in pages)
    for page in pages:
        page.fit_width = widest


class WheelGuard(QObject):
    """Keeps the mouse wheel from changing a setting it only passes over.

    Qt lets the wheel change whatever list or number box is under the pointer. Scrolling a page
    could that way switch the speech model (a download of gigabytes) or the language without
    the user meaning to. With this installed on the application, the wheel only changes a box
    that was clicked first; anywhere else it scrolls the page."""

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.Wheel and isinstance(watched, (QComboBox, QAbstractSpinBox))
                and not watched.hasFocus()):
            event.ignore()
            return True
        return False
