"""Render every screen of the app in English and another language, side by side, for proofreading.

  python tools/proof_screens.py zh-TW

Writes PNGs to proofreading/<language>/. If tools/proof_flags_<language>.json exists,
the terms listed there are highlighted and numbered, and a legend image is added:
red = probably wrong, yellow = unsure. Nothing is shown on screen while it runs.
"""
import html
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QPoint, QRect, QRectF, Qt  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QTextDocument  # noqa: E402
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QLabel, QPushButton,  # noqa: E402
                               QTabBar, QTabWidget, QWidget)

from dtx import i18n  # noqa: E402
from dtx.appinfo import APP_NAME  # noqa: E402
from dtx.config import Config  # noqa: E402
from dtx.home_window import HomeWindow, LanguagePicker  # noqa: E402
from dtx.overlay import OverlayWindow  # noqa: E402
from dtx.settings_window import SettingsWindow  # noqa: E402
from dtx.setup_dialog import SetupDialog  # noqa: E402

COLORS = {"wrong": "#FF6B6B", "unsure": "#FFD84D"}


def pump(app):
    for _ in range(4):
        app.processEvents()


class Marker:
    """Finds flagged terms in a window's widgets and highlights them."""

    def __init__(self, flags):
        self.flags = flags  # list of {n, term, level, ...}
        self.used = set()

    def _hits(self, text):
        return [f for f in self.flags if f["term"] in text]

    def mark_labels(self, window):
        """Labels can show rich text, so the exact words get a coloured background."""
        for label in window.findChildren(QLabel):
            text = label.text()
            hits = self._hits(text)
            if not hits or label.property("proof_marked"):
                continue
            label.setProperty("proof_marked", True)
            rich = "<" in text and ">" in text and label.textFormat() != Qt.PlainText
            out = text if rich else html.escape(text)
            for f in sorted(hits, key=lambda f: -len(f["term"])):
                term = f["term"] if rich else html.escape(f["term"])
                out = out.replace(term, f'<span style="background:{COLORS[f["level"]]}; color:#000;">{term}</span>'
                                        f'<sup style="color:#C00000;"><b>{f["n"]}</b></sup>')
                self.used.add(f["n"])
            label.setTextFormat(Qt.RichText)
            label.setText(out)

    def boxes(self, window):
        """Buttons, tick boxes, drop-downs and tabs cannot show rich text: outline them instead."""
        found = []

        def add(widget, rect, text):
            hits = self._hits(text)
            if hits and widget.isVisible():
                top_left = widget.mapTo(window, rect.topLeft())
                found.append((QRect(top_left, rect.size()), hits))
                self.used.update(f["n"] for f in hits)

        for w in window.findChildren(QWidget):
            if isinstance(w, (QCheckBox, QPushButton)):
                add(w, w.rect(), w.text())
            elif isinstance(w, QComboBox):
                add(w, w.rect(), w.currentText())
            elif isinstance(w, QTabBar):
                for i in range(w.count()):
                    add(w, w.tabRect(i), w.tabText(i))
        return found


def grab(window, marker, app):
    if marker:
        marker.mark_labels(window)
        pump(app)
        window.adjustSize()
        pump(app)
    pix = window.grab()
    if marker:
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        font = QFont("Segoe UI", 8)
        font.setBold(True)
        p.setFont(font)
        for rect, hits in marker.boxes(window):
            level = "wrong" if any(f["level"] == "wrong" for f in hits) else "unsure"
            p.setPen(QPen(QColor(COLORS[level]), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(rect).adjusted(1, 1, -1, -1), 4, 4)
            x = rect.right() - 2
            for f in reversed(hits):
                badge = QRectF(x - 18, rect.top() - 2, 18, 14)
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(COLORS[f["level"]]))
                p.drawRoundedRect(badge, 4, 4)
                p.setPen(QColor("#000000"))
                p.drawText(badge, Qt.AlignCenter, str(f["n"]))
                x -= 20
        p.end()
    return pix


def screens(lang, flags, app):
    """Returns [(name, pixmap)] for one language."""
    i18n.set_language(lang)
    marker = Marker(flags) if flags else None
    out = []

    def cfg_for():
        cfg = Config()
        cfg.save = lambda: None
        cfg.data.update({"my_language": lang, "languages": "ja, ko" if lang != "en" else "zh, fr",
                         "model": "large-v3", "device": "cuda", "show_original": False})
        return cfg

    setup = SetupDialog(cfg_for())
    setup._on_language(lang)
    setup.show()
    pump(app)
    out.append(("1-setup", grab(setup, marker, app)))
    setup.hide()

    home = HomeWindow(cfg_for())
    home.show()
    home.set_state("listening", i18n.tr("Listening to {}").format("Discord"))
    home.set_detail(i18n.tr("Speech model ready on GPU"))
    home.set_level(-28)
    pump(app)
    out.append(("2-main-window", grab(home, marker, app)))
    home.hide()

    home2 = HomeWindow(cfg_for())
    home2.show()
    home2.set_state("loading", i18n.tr("Loading speech model “{}”… (the first run downloads it)").format("large-v3"))
    home2.set_progress(i18n.tr("speech model"), 512, 1547)
    home2.set_edit_checked(True)
    home2.set_pause_checked(False)
    home2.show_last(i18n.tr("This is a test subtitle. Real ones appear here when someone speaks."))
    pump(app)
    out.append(("3-main-window-first-run", grab(home2, marker, app)))
    home2.hide()

    picker = LanguagePicker(cfg_for())
    picker.show()
    pump(app)
    out.append(("4-language-picker", grab(picker, marker, app)))
    picker.hide()

    settings = SettingsWindow(cfg_for())
    settings.set_hotkey_failures([])
    settings.set_status(i18n.tr("Listening to {}").format("Discord"))
    settings.show()
    tabs = settings.findChild(QTabWidget)
    names = ["overlay", "messages", "translation", "audio", "hotkeys"]
    if marker:
        marker.mark_labels(settings)
    for i in range(tabs.count()):
        tabs.setCurrentIndex(i)
        pump(app)
        out.append((f"{5 + i}-advanced-{names[i]}", grab(settings, marker, app)))
    settings.hide()

    overlay = OverlayWindow(cfg_for())
    overlay.resize(640, 220)
    overlay.set_edit_mode(True)
    pix = QPixmap(overlay.size())
    pix.fill(QColor("#4b5a44"))
    p = QPainter(pix)
    overlay.render(p, QPoint(0, 0), renderFlags=QWidget.RenderFlag.DrawChildren)
    p.end()
    out.append(("10-subtitle-box", pix))
    return out, (marker.used if marker else set())


def side_by_side(left, right, left_title, right_title, name):
    pad, head = 16, 34
    w = left.width() + right.width() + 3 * pad
    h = max(left.height(), right.height()) + head + pad
    pix = QPixmap(w, h)
    pix.fill(QColor("#F2F2F2"))
    p = QPainter(pix)
    font = QFont("Segoe UI", 11)
    font.setBold(True)
    p.setFont(font)
    p.setPen(QColor("#222222"))
    p.drawText(pad, 23, f"{left_title}   ({name})")
    p.drawText(2 * pad + left.width(), 23, right_title)
    p.drawPixmap(pad, head, left)
    p.drawPixmap(2 * pad + left.width(), head, right)
    p.end()
    return pix


def legend(flags, used, lang, path, standalone=False):
    rows = "".join(
        f'<tr><td align="center"><b>{f["n"]}</b></td>'
        f'<td style="background:{COLORS[f["level"]]};"><b>{html.escape(f["term"])}</b></td>'
        f'<td>{html.escape(f["english"])}</td><td>{html.escape(f["suggest"])}</td>'
        f'<td>{html.escape(f["note"] if (standalone or f["n"] in used) else (f["note"] + " （只出現在狀態或錯誤訊息，截圖中沒有）").strip())}</td></tr>'
        for f in flags)
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Microsoft JhengHei UI", 11))
    doc.setHtml(
        f'<h2>{APP_NAME}　{lang} 校對清單</h2>'
        f'<p><span style="background:{COLORS["wrong"]};">&nbsp;紅色&nbsp;</span> 我認為很可能不對（像是中國大陸用語，或自動轉換出錯）　'
        f'<span style="background:{COLORS["unsure"]};">&nbsp;黃色&nbsp;</span> 不確定是否自然</p>'
        + ('<p>這些是程式介面裡我不確定的中文用詞。請告訴我每一個正確或更自然的說法，直接回覆編號就可以。</p>' if standalone else
           '<p>請看截圖裡同樣編號的地方，告訴我正確或更自然的說法。沒有標記的地方如果讀起來奇怪，也請指出。</p>') +
        '<table border="1" cellspacing="0" cellpadding="6" width="100%">'
        '<tr style="background:#DDDDDD;"><th>編號</th><th>目前的用詞</th><th>英文原文</th>'
        f'<th>可能更好的說法？</th><th>說明</th></tr>{rows}</table>')
    doc.setTextWidth(1100)
    size = doc.size().toSize()
    pix = QPixmap(size.width() + 40, size.height() + 40)
    pix.fill(QColor("white"))
    p = QPainter(pix)
    p.translate(20, 20)
    doc.drawContents(p)
    p.end()
    pix.save(path)


def main():
    lang = sys.argv[1] if len(sys.argv) > 1 else "zh-TW"
    out_dir = os.path.join(ROOT, "proofreading", lang)
    os.makedirs(out_dir, exist_ok=True)
    flags_path = os.path.join(ROOT, "tools", f"proof_flags_{lang}.json")
    flags = json.load(open(flags_path, encoding="utf-8")) if os.path.exists(flags_path) else []
    for n, f in enumerate(flags, 1):
        f["n"] = n
    app = QApplication([])
    english, _ = screens("en", [], app)
    other, used = screens(lang, flags, app)
    from dtx.languages import LANGUAGES
    title = LANGUAGES.get(lang, (lang, lang))[1]
    for (name, left), (_name, right) in zip(english, other):
        side_by_side(left, right, "English", title, name).save(os.path.join(out_dir, f"{name}.png"))
        left.save(os.path.join(out_dir, f"english-only-{name}.png"))
    if flags:
        legend(flags, used, lang, os.path.join(out_dir, "0-legend.png"))
        legend(flags, used, lang, os.path.join(out_dir, "0-legend-standalone.png"), standalone=True)
        print("flags never seen on any screen:", [f["term"] for f in flags if f["n"] not in used])
    print("wrote", len(english), "screens to", out_dir)


if __name__ == "__main__":
    main()
