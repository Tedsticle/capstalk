"""Light and dark looks for the app's windows (the subtitles have their own colours).

The setting `theme` is "system" (follow Windows), "light" or "dark". Light is Windows' own look,
as the app always had. Dark uses Qt's Fusion style with a palette and a style sheet; its colours
are the owner's (the same set as their AirBridge app).

Widgets do not carry colours of their own. They are given a role (`mark(widget, "muted")`) and
the style sheet for the current look colours every role, so changing the look repaints them
all. Text that is drawn as HTML or by hand asks `color("good")` when it is drawn.
"""
import math
import winreg

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QProxyStyle, QStyle

LIGHT = {
    "muted": "#808080", "faint": "#999999", "done": "#777777", "line": "#CCCCCC",
    "good": "#2E9E4F", "warn": "#D08A00", "bad": "#C62828", "idle": "#808080",
    "card": "#F3F6F9", "card_text": "#222222", "card_border": "#F3F6F9",
    "hint": "#FFF4CC", "hint_text": "#4A3B00",
    "warn_back": "#FDE7E7", "warn_text": "#7A1010",
    "info_back": "#E3F1FF", "info_text": "#0B3C6E",
}
DARK = {
    "bg": "#0E1014", "surface": "#181C24", "surface2": "#202531", "surface3": "#2A3040",
    "border": "#262B37", "text": "#ECEEF2", "accent": "#6E8BFF", "box_edge": "#4A5266",
    "muted": "#9098A8", "faint": "#5E6676", "done": "#9098A8", "line": "#262B37",
    "good": "#3DD68C", "warn": "#F5B83D", "bad": "#F16B6B", "idle": "#5E6676",
    "card": "#181C24", "card_text": "#ECEEF2", "card_border": "#262B37",
    "hint": "#2D2718", "hint_text": "#F5D48A",
    "warn_back": "#2E1C20", "warn_text": "#F7B4B4",
    "info_back": "#1B2238", "info_text": "#C9D5FF",
}
CHOICES = ("system", "light", "dark")

_now = {"dark": False, "native_style": None, "restyled": False}


class DarkStyle(QProxyStyle):
    """Fusion with tick boxes that can be seen: Fusion draws their frame darker than the window,
    which on a dark window leaves an empty box invisible."""

    def __init__(self):
        super().__init__("Fusion")

    def drawPrimitive(self, element, option, painter, widget=None):
        if element != QStyle.PE_IndicatorCheckBox:
            super().drawPrimitive(element, option, painter, widget)
            return
        ticked = bool(option.state & QStyle.State_On)
        fill = QColor(DARK["accent"] if ticked else DARK["surface2"])
        edge = QColor(DARK["accent"] if ticked else DARK["box_edge"])
        mark = QColor("#FFFFFF")
        if not option.state & QStyle.State_Enabled:
            for shade in (fill, edge, mark):
                shade.setAlpha(110)
        box = QRectF(option.rect).adjusted(1.5, 1.5, -1.5, -1.5)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(edge, 1))
        painter.setBrush(fill)
        painter.drawRoundedRect(box, 4, 4)
        if ticked:
            tick = QPainterPath()
            tick.moveTo(box.left() + box.width() * 0.24, box.top() + box.height() * 0.52)
            tick.lineTo(box.left() + box.width() * 0.43, box.top() + box.height() * 0.70)
            tick.lineTo(box.left() + box.width() * 0.76, box.top() + box.height() * 0.32)
            painter.setPen(QPen(mark, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(tick)
        painter.restore()


def windows_is_dark():
    """Windows' own "app mode" setting (Settings > Personalisation > Colours)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as key:
            return winreg.QueryValueEx(key, "AppsUseLightTheme")[0] == 0
    except OSError:
        return False


def wants_dark(choice, system_dark=None):
    if choice == "dark":
        return True
    if choice == "light":
        return False
    return windows_is_dark() if system_dark is None else system_dark


def is_dark():
    return _now["dark"]


def color(role):
    """The colour of a role in the look that is showing now, as #RRGGBB."""
    return (DARK if _now["dark"] else LIGHT)[role]


def look_icon(shape, colour, size=20):
    """A "moon" or a "sun" in one colour, drawn by hand for every screen sharpness.

    The font's own ☾ and ☀ came out thin, small and blurred next to the rest of the window
    (the owner, 2026-12-03: "low qual vs everything else"). Drawn on a 24 x 24 grid and
    rendered once per scale factor, so a 150 % or 200 % screen gets its own sharp picture."""
    colour = QColor(colour)
    icon = QIcon()
    for ratio in (1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4):
        side = round(size * ratio)
        picture = QPixmap(side, side)
        picture.fill(Qt.transparent)
        painter = QPainter(picture)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.scale(side / 24, side / 24)
        painter.setPen(Qt.NoPen)
        painter.setBrush(colour)
        if shape == "moon":
            disc, bite = QPainterPath(), QPainterPath()
            disc.addEllipse(QPointF(11.5, 12.5), 8.6, 8.6)
            bite.addEllipse(QPointF(15.9, 8.9), 7.3, 7.3)
            painter.drawPath(disc.subtracted(bite))
        else:
            painter.drawEllipse(QPointF(12, 12), 4.3, 4.3)
            # rays long enough to read as lines, not dots, at the smallest size
            painter.setPen(QPen(colour, 1.9, Qt.SolidLine, Qt.RoundCap))
            for ray in range(8):
                x, y = math.cos(math.radians(45 * ray)), math.sin(math.radians(45 * ray))
                painter.drawLine(QPointF(12 + 7.3 * x, 12 + 7.3 * y), QPointF(12 + 10.6 * x, 12 + 10.6 * y))
        painter.end()
        picture.setDevicePixelRatio(ratio)
        icon.addPixmap(picture)
    return icon


def mark(widget, role):
    """Give a widget a role the style sheet colours: muted, card, hint, line, warn, info, primary."""
    widget.setProperty("look", role)
    return widget


def _roles(c):
    """Rules both looks share: they only touch widgets that were given a role."""
    return f"""
QLabel[look="muted"] {{ color: {c['muted']}; }}
QLabel[look="card"] {{ background: {c['card']}; color: {c['card_text']}; border: 1px solid {c['card_border']};
                      padding: 8px; border-radius: 6px; }}
QLabel[look="hint"] {{ background: {c['hint']}; color: {c['hint_text']}; padding: 6px; border-radius: 6px; }}
QFrame[look="line"] {{ color: {c['line']}; }}
QFrame[look="warn"] {{ background: {c['warn_back']}; border-radius: 6px; }}
QFrame[look="warn"] QLabel {{ color: {c['warn_text']}; }}
QFrame[look="info"] {{ background: {c['info_back']}; border-radius: 6px; }}
QFrame[look="info"] QLabel {{ color: {c['info_text']}; }}
"""


def _dark_sheet(c):
    return _roles(c) + f"""
QToolTip {{ background: {c['surface3']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px; }}
QPushButton {{ background: {c['surface2']}; color: {c['text']}; border: 1px solid {c['border']};
              border-radius: 8px; padding: 6px 14px; }}
QPushButton:hover {{ background: {c['surface3']}; }}
QPushButton:pressed {{ background: {c['surface']}; }}
QPushButton:checked {{ background: #263056; border-color: {c['accent']}; }}
QPushButton:default, QPushButton[look="primary"] {{ border-color: {c['accent']}; }}
QPushButton:disabled {{ color: {c['faint']}; background: {c['surface']}; }}
QToolButton {{ background: transparent; border: none; color: {c['muted']}; padding: 2px 6px; }}
QToolButton:hover {{ color: {c['text']}; }}
QLineEdit, QPlainTextEdit, QTextEdit, QKeySequenceEdit {{ background: {c['surface']}; color: {c['text']};
              border: 1px solid {c['border']}; border-radius: 8px; padding: 4px 6px;
              selection-background-color: {c['accent']}; selection-color: #FFFFFF; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{ border-color: {c['accent']}; }}
QProgressBar {{ background: {c['surface2']}; color: {c['text']}; border: none; border-radius: 5px;
               text-align: center; min-height: 20px; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 5px; }}
QProgressBar[look="meter"] {{ min-height: 10px; }}
QProgressBar[look="meter"]::chunk {{ background: {c['good']}; }}
QTabWidget::pane {{ background: {c['surface']}; border: 1px solid {c['border']}; border-radius: 10px; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {c['muted']}; padding: 7px 14px; margin: 2px;
               border-radius: 7px; }}
QTabBar::tab:hover {{ color: {c['text']}; }}
QTabBar::tab:selected {{ background: {c['surface3']}; color: {c['text']}; }}
"""


def _dark_palette(c):
    p = QPalette()
    for role, name in ((QPalette.Window, "bg"), (QPalette.WindowText, "text"), (QPalette.Base, "surface"),
                       (QPalette.AlternateBase, "surface2"), (QPalette.Text, "text"),
                       (QPalette.Button, "surface2"), (QPalette.ButtonText, "text"),
                       (QPalette.Highlight, "accent"), (QPalette.ToolTipBase, "surface3"),
                       (QPalette.ToolTipText, "text"), (QPalette.PlaceholderText, "faint"),
                       (QPalette.Link, "accent"), (QPalette.BrightText, "bad"),
                       (QPalette.Light, "surface3"), (QPalette.Midlight, "surface2"),
                       (QPalette.Mid, "border"), (QPalette.Dark, "bg")):
        p.setColor(role, QColor(c[name]))
    p.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    p.setColor(QPalette.Shadow, QColor("#000000"))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor(c["faint"]))
    return p


def apply(qt_app, choice):
    """Put the chosen look on every window of the app, now. Returns True when it is the dark one."""
    if _now["native_style"] is None:
        _now["native_style"] = qt_app.style().objectName()
    dark = wants_dark(choice)
    _now["dark"] = dark
    # Windows draws the title bars: tell it which kind, or leave it to follow its own setting.
    scheme = {"dark": Qt.ColorScheme.Dark, "light": Qt.ColorScheme.Light}.get(choice, Qt.ColorScheme.Unknown)
    try:
        qt_app.styleHints().setColorScheme(scheme)
    except AttributeError:  # a Qt before 6.8: the title bar keeps Windows' own colour
        pass
    if dark:
        qt_app.setStyle(DarkStyle())
        qt_app.setPalette(_dark_palette(DARK))
        qt_app.setStyleSheet(_dark_sheet(DARK))
        _now["restyled"] = True
    else:
        if _now["restyled"]:  # coming back from dark: put Windows' own style and colours back
            qt_app.setStyle(_now["native_style"])
            qt_app.setPalette(QPalette())  # an empty palette hands the colours back to Windows
            _now["restyled"] = False
        qt_app.setStyleSheet(_roles(LIGHT))
    return dark
