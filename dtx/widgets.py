"""Small pieces the windows share: sizes that suit the screen, pages that scroll, a calmer wheel."""
from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtWidgets import QAbstractSpinBox, QComboBox, QFrame, QScrollArea, QWidget

TITLE_BAR = 40  # room kept for a window's title bar and borders, before Windows has drawn them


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
        self.setWidget(content)
        # see-through, so the page keeps the background of whatever it sits in (a tab, a window)
        content.setAutoFillBackground(False)
        self.viewport().setAutoFillBackground(False)

    def _bar(self):
        return self.verticalScrollBar().sizeHint().width()

    def sizeHint(self):
        return self.widget().sizeHint() + QSize(self._bar(), 0)

    def minimumSizeHint(self):
        least = self.widget().minimumSizeHint()
        return QSize(least.width() + self._bar(), min(least.height(), 160))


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
