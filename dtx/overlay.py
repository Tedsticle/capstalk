"""Transparent, click-through, always-on-top subtitle window.

It is an ordinary desktop window owned by this app. It does not hook, inject
into, or draw inside the game, so the game must run in Borderless/Windowed mode
for it to be visible on top.
"""
import ctypes
import time
from ctypes import wintypes

from PySide6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QFont, QGuiApplication, QPainter, QPen, QTextCharFormat,
                           QTextLayout, QTextOption)
from PySide6.QtWidgets import QWidget

from .appinfo import APP_NAME
from .i18n import tr

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x20
WS_EX_TOOLWINDOW = 0x80
WS_EX_LAYERED = 0x80000
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = -1
SWP_FLAGS = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
_user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
_user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
_user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
_user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_int, ctypes.c_int, ctypes.c_uint]

EDGE = 12
MIN_W, MIN_H = 220, 80
LINE_SEP = " "
# Distinct on a dark background and still tellable apart with common colour blindness.
SPEAKER_COLORS = ["#FFC107", "#7EE081", "#FF6FA8", "#C792EA", "#FF7A45", "#E6EE6B", "#3FD0B6", "#C9D1D9"]


class Message:
    __slots__ = ("id", "text", "original", "tag", "kind", "final", "born", "cache", "speaker", "late")

    def __init__(self, id_, text, tag="", kind="speech", final=True, original=""):
        self.id, self.text, self.tag, self.kind = id_, text, tag, kind
        self.original, self.final = original, final
        self.born = time.monotonic()
        self.cache = None
        self.speaker = 0
        self.late = None


SAMPLES = [
    Message(-1, "This is where subtitles will appear.", "EN"),
    Message(-2, "Two of them are coming from the north side, watch the window.", "ZH→EN",
            original="他们两个从北边过来了，注意窗户。"),
    Message(-3, "Drag to move, drag an edge to resize.", kind="status"),
]


class OverlayWindow(QWidget):
    geometry_edited = Signal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.messages = []
        self.edit_mode = False
        self._drag = None
        self.setWindowTitle(APP_NAME + " Overlay")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                            | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setMinimumSize(MIN_W, MIN_H)

        if cfg["x"] is None or cfg["y"] is None:
            area = QGuiApplication.primaryScreen().availableGeometry()
            cfg["x"] = area.left() + 40
            cfg["y"] = area.top() + int(area.height() * 0.55)
        self.apply_config()

        self._tick = QTimer(self)
        self._tick.timeout.connect(self._on_tick)
        self._tick.start(50)
        self._topmost = QTimer(self)
        self._topmost.timeout.connect(self._raise_topmost)
        self._topmost.start(2000)

    # ---- window plumbing -------------------------------------------------
    def showEvent(self, event):
        super().showEvent(event)
        self._apply_styles()

    def _apply_styles(self):
        hwnd = int(self.winId())
        ex = _user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        ex |= WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
        if self.edit_mode:
            ex &= ~WS_EX_TRANSPARENT
        else:
            ex |= WS_EX_TRANSPARENT  # mouse clicks pass straight through to the game
        _user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
        self._raise_topmost()

    def _raise_topmost(self):
        if self.isVisible():
            _user32.SetWindowPos(int(self.winId()), HWND_TOPMOST, 0, 0, 0, 0, SWP_FLAGS)

    def apply_config(self):
        c = self.cfg
        self.setGeometry(QRect(int(c["x"]), int(c["y"]), int(c["w"]), int(c["h"])))
        self._font = QFont(c["font_family"], int(c["font_size"]))
        self._font.setBold(bool(c["bold"]))
        for m in self.messages + self._samples():
            m.cache = None
        self.update()

    def set_edit_mode(self, on):
        self.edit_mode = on
        if not on:
            self.unsetCursor()
        if self.isVisible():
            self._apply_styles()
        self.update()

    # ---- messages --------------------------------------------------------
    def _find(self, id_):
        for m in self.messages:
            if m.id == id_:
                return m
        return None

    def show_partial(self, id_, text, tag):
        m = self._find(id_)
        if m is None:
            m = Message(id_, text, tag, final=False)
            self.messages.append(m)
        else:
            m.text, m.tag, m.cache = text, tag, None
        self._trim()

    def show_final(self, id_, payload):
        m = self._find(id_)
        if m is None:
            m = Message(id_, payload["text"], payload["tag"])
            self.messages.append(m)
        m.text, m.tag, m.original = payload["text"], payload["tag"], payload["original"]
        m.speaker = payload.get("speaker", 0)
        m.late = payload.get("late_s")  # seconds between the end of the sentence and this subtitle
        m.final, m.born, m.cache = True, time.monotonic(), None
        self._trim()

    def drop(self, id_):
        self.messages = [m for m in self.messages if m.id != id_]
        self.update()

    def show_status(self, text):
        if not self.cfg["show_status"]:
            return
        self.messages = [m for m in self.messages if m.kind != "status"]
        self.messages.append(Message(0, text, kind="status"))
        self._trim()

    def clear(self):
        self.messages = []
        self.update()

    def _trim(self):
        extra = len(self.messages) - int(self.cfg["max_messages"])
        if extra > 0:
            self.messages = self.messages[extra:]
        self.update()

    def _opacity(self, m, now):
        if not m.final:
            return 1.0
        decay = float(self.cfg["decay_seconds"])
        if m.kind == "status":
            decay = 5.0
        elif decay <= 0:
            return 1.0
        age = now - m.born - decay
        if age <= 0:
            return 1.0
        fade = float(self.cfg["fade_seconds"])
        return 0.0 if fade <= 0 else max(0.0, 1.0 - age / fade)

    def _on_tick(self):
        if not self.messages:
            return
        now = time.monotonic()
        ops = [self._opacity(m, now) for m in self.messages]
        if any(o <= 0 for o in ops):
            self.messages = [m for m, o in zip(self.messages, ops) if o > 0]
            self.update()
        elif any(o < 1 for o in ops):
            self.update()

    def _samples(self):
        if not getattr(self, "_sample_cache", None):
            self._sample_cache = [
                Message(-1, tr("This is where subtitles will appear."), "EN"),
                SAMPLES[1],
                Message(-3, tr("Drag to move, drag an edge to resize."), kind="status"),
            ]
        return self._sample_cache

    # ---- painting --------------------------------------------------------
    def _layout(self, m, width):
        if m.cache and m.cache[0] == width:
            return m.cache
        c = self.cfg
        show_tag = bool(m.tag) and c["show_tag"] and m.kind == "speech"
        show_speaker = bool(m.speaker) and c["speaker_labels"] and m.kind == "speech"
        ranges = []
        text = ""
        if show_speaker:
            # Speaker letter in that speaker's own colour: A, B, C…
            name = chr(ord("A") + (m.speaker - 1) % 26) + "  "
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(SPEAKER_COLORS[(m.speaker - 1) % len(SPEAKER_COLORS)]))
            r = QTextLayout.FormatRange()
            r.start, r.length, r.format = 0, len(name), fmt
            ranges.append(r)
            text += name
        # "Show how late each subtitle is": the seconds go after the language tag (FR→EN · 2.4 s)
        delay = ""
        if c["show_delay"] and m.kind == "speech" and m.final and m.late is not None:
            delay = f"{m.late:.1f} s" if m.late < 10 else f"{m.late:.0f} s"
        if show_tag or delay:
            prefix = " · ".join(part for part in (m.tag if show_tag else "", delay) if part) + "  "
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(c["accent_color"]))
            r = QTextLayout.FormatRange()
            r.start, r.length, r.format = len(text), len(prefix), fmt
            ranges.append(r)
            text += prefix
        text += m.text
        if m.original and c["show_original"]:
            start = len(text) + 1
            text += LINE_SEP + m.original
            fmt = QTextCharFormat()
            dim = QColor(c["text_color"])
            dim.setAlpha(170)
            fmt.setForeground(dim)
            r = QTextLayout.FormatRange()
            r.start, r.length, r.format = start, len(m.original), fmt
            ranges.append(r)
        font = QFont(self._font)
        if m.kind == "status":
            font.setItalic(True)
            font.setBold(False)
            font.setPointSizeF(max(8.0, font.pointSizeF() * 0.85))
        layout = QTextLayout(text, font)
        opt = QTextOption()
        opt.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(opt)
        layout.beginLayout()
        y, natural = 0.0, 0.0
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            line.setPosition(QPointF(0, y))
            y += line.height()
            natural = max(natural, line.naturalTextWidth())
        layout.endLayout()
        m.cache = (width, layout, ranges, y, min(natural, width))
        return m.cache

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        c = self.cfg
        W, H = self.width(), self.height()
        if self.edit_mode:
            p.fillRect(self.rect(), QColor(20, 30, 45, 150))
            pen = QPen(QColor(c["accent_color"]), 2, Qt.DashLine)
            p.setPen(pen)
            p.drawRect(QRectF(1, 1, W - 2, H - 2))

        msgs = self._samples() if self.edit_mode else self.messages
        if not msgs:
            return
        now = time.monotonic()
        pad_x, pad_y, gap, margin = 10, 5, 6, 8
        text_w = max(50, W - 2 * margin - 2 * pad_x)

        # Newest messages win when space runs out.
        blocks, used = [], margin
        for m in reversed(msgs):
            _, layout, ranges, h, natural = self._layout(m, text_w)
            block_h = h + 2 * pad_y
            if used + block_h > H - margin and blocks:
                break
            blocks.append((m, layout, ranges, block_h, natural))
            used += block_h + gap
        blocks.reverse()

        total = sum(b[3] for b in blocks) + gap * (len(blocks) - 1)
        y = H - margin - total if c["anchor"] == "bottom" else margin
        text_color = QColor(c["text_color"])
        status_color = QColor(c["accent_color"])
        size = self._font.pointSizeF()
        off = max(1.0, size / 12.0)
        offsets = [(-off, 0), (off, 0), (0, -off), (0, off),
                   (-off, -off), (off, -off), (-off, off), (off, off)]
        for m, layout, ranges, block_h, natural in blocks:
            opacity = 1.0 if self.edit_mode else self._opacity(m, now)
            p.setOpacity(opacity)
            rect = QRectF(margin, y, natural + 2 * pad_x, block_h)
            if c["bg_opacity"] > 0:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, int(255 * c["bg_opacity"] / 100)))
                p.drawRoundedRect(rect, 6, 6)
            origin = QPointF(rect.left() + pad_x, rect.top() + pad_y)
            if c["outline"]:
                p.setPen(QColor(0, 0, 0))
                for dx, dy in offsets:
                    layout.draw(p, origin + QPointF(dx, dy))
            p.setPen(status_color if m.kind == "status" else text_color)
            layout.draw(p, origin, ranges if m.kind == "speech" else [])
            y += block_h + gap
        p.setOpacity(1.0)

    # ---- edit-mode dragging ----------------------------------------------
    def _zone(self, pos):
        x, y, w, h = pos.x(), pos.y(), self.width(), self.height()
        return (x < EDGE, y < EDGE, x > w - EDGE, y > h - EDGE)

    def _cursor_for(self, zone):
        left, top, right, bottom = zone
        if (left and top) or (right and bottom):
            return Qt.SizeFDiagCursor
        if (right and top) or (left and bottom):
            return Qt.SizeBDiagCursor
        if left or right:
            return Qt.SizeHorCursor
        if top or bottom:
            return Qt.SizeVerCursor
        return Qt.SizeAllCursor

    def mousePressEvent(self, e):
        if self.edit_mode and e.button() == Qt.LeftButton:
            self._drag = (self._zone(e.position()), e.globalPosition().toPoint(), self.geometry())

    def mouseMoveEvent(self, e):
        if not self.edit_mode:
            return
        if self._drag is None:
            self.setCursor(self._cursor_for(self._zone(e.position())))
            return
        (left, top, right, bottom), start, g = self._drag
        d = e.globalPosition().toPoint() - start
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        if not any((left, top, right, bottom)):
            x, y = x + d.x(), y + d.y()
        if left:
            nw = max(MIN_W, w - d.x())
            x, w = x + (w - nw), nw
        if right:
            w = max(MIN_W, w + d.x())
        if top:
            nh = max(MIN_H, h - d.y())
            y, h = y + (h - nh), nh
        if bottom:
            h = max(MIN_H, h + d.y())
        self.setGeometry(x, y, w, h)

    def mouseReleaseEvent(self, _e):
        if self._drag is not None:
            self._drag = None
            g = self.geometry()
            c = self.cfg
            c["x"], c["y"], c["w"], c["h"] = g.x(), g.y(), g.width(), g.height()
            for m in self.messages + self._samples():
                m.cache = None
            self.geometry_edited.emit()
