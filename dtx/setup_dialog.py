"""First-run setup: pick your language, the languages you hear, and a performance mode."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGridLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from . import i18n
from .i18n import tr
from .languages import LANGUAGES, base, label as lang_label, name_for, system_language
from .tiers import TIER_LABELS, TIERS, gpu_memory_mb, has_nvidia_gpu, recommended_tier

COMMON = ["en", "zh", "es", "fr", "de", "pt", "ru", "ja", "ko", "it", "tr", "pl", "ar", "hi", "vi", "th"]


class SetupDialog(QDialog):
    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self.setMinimumWidth(520)
        self._has_gpu = has_nvidia_gpu()
        self._gpu_mb = gpu_memory_mb() if self._has_gpu else 0
        self._recommended = recommended_tier()
        self._root = QVBoxLayout(self)
        self._body = None
        self._language = system_language()
        self._heard = set()
        self._tier = self._recommended
        self._log = False
        self._build()

    def _build(self):
        """(Re)build every widget so the whole dialog follows the chosen language."""
        i18n.set_language(self._language)
        if self._body is not None:
            self._root.removeWidget(self._body)
            self._body.setParent(None)
            self._body.deleteLater()
        self._body = QWidget()
        self._root.addWidget(self._body)
        box = QVBoxLayout(self._body)
        box.setContentsMargins(0, 0, 0, 0)
        self.setWindowTitle(tr("Discord Translator – Setup"))

        def heading(text):
            h = QLabel(f"<b>{tr(text)}</b>")
            h.setTextFormat(Qt.RichText)
            box.addSpacing(8)
            box.addWidget(h)

        def note(text):
            n = QLabel(text)
            n.setWordWrap(True)
            n.setStyleSheet("color: gray;")
            box.addWidget(n)

        note(tr("Live translated subtitles for Discord voice chat."))

        heading("What is your language?")
        lang = QComboBox()
        for code in LANGUAGES:
            lang.addItem(lang_label(code), code)
        lang.setCurrentIndex(lang.findData(self._language))
        lang.currentIndexChanged.connect(lambda _i: self._on_language(lang.currentData()))
        box.addWidget(lang)
        note(tr("Everything people say in other languages is translated into it."))

        heading("Which other languages will you hear? (optional)")
        grid = QGridLayout()
        mine = base(self._language)
        shown = [c for c in COMMON if c != mine]
        for i, code in enumerate(shown):
            cb = QCheckBox(name_for(code, self._language))
            cb.setToolTip(LANGUAGES[code][1])
            cb.setChecked(code in self._heard)
            cb.toggled.connect(lambda on, c=code: self._heard.add(c) if on else self._heard.discard(c))
            grid.addWidget(cb, i // 4, i % 4)
        box.addLayout(grid)
        note(tr("Leave everything unticked to allow any language."))

        heading("Performance mode")
        tier = QComboBox()
        for name in TIERS:
            if name != "light" and not self._has_gpu:
                continue
            text = tr(TIER_LABELS[name])
            if name == self._recommended:
                text += f"  ({tr('recommended')})"
            tier.addItem(text, name)
        tier.setCurrentIndex(max(0, tier.findData(self._tier)))
        tier.currentIndexChanged.connect(lambda _i: setattr(self, "_tier", tier.currentData()))
        box.addWidget(tier)
        if self._has_gpu:
            note(tr("NVIDIA graphics card found: {}").format(f"{self._gpu_mb / 1024:.0f} GB"))
        else:
            note(tr("No NVIDIA graphics card found. The app will use the processor."))
        note(tr("Quality: most accurate, for strong NVIDIA cards. Balanced: about a third of the GPU work, "
                "slightly less accurate. Light: runs on the processor only, least accurate."))

        box.addSpacing(8)
        log = QCheckBox(tr("Save transcripts of conversations to a file"))
        log.setChecked(self._log)
        log.toggled.connect(lambda on: setattr(self, "_log", on))
        box.addWidget(log)
        note(tr("Transcripts record what other people said. Only turn this on if the people you talk "
                "to are fine with it."))

        box.addSpacing(8)
        note(tr("The first start downloads the speech models (1–4 GB). This happens once."))
        start = QPushButton(tr("Start"))
        start.setDefault(True)
        start.clicked.connect(self._finish)
        box.addWidget(start)
        self.adjustSize()

    def _on_language(self, code):
        self._language = code
        self._heard.discard(base(code))
        self._build()

    def _finish(self):
        cfg = self.cfg
        cfg["my_language"] = self._language
        mine = base(self._language)
        cfg["languages"] = ", ".join(c for c in COMMON if c in self._heard and c != mine)
        cfg.data.update(TIERS[self._tier])
        cfg["log_to_file"] = self._log
        if mine != "en":
            cfg["hints"] = ""  # the built-in hints are English game terms
        cfg["setup_done"] = True
        cfg.save()
        self.accept()
