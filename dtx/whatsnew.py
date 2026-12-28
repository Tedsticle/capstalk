"""What changed in this version, shown once: the first time the app starts after an update.

Not after a new install (that person has nothing to compare with), and not for a version that
has no entry in NOTES. The setting `seen_version` remembers which version's notes were shown.

For a new release: add an entry to NOTES, then the new strings to every file in dtx/locales
(tests/check_locales.py finds them through N_). Keep it to a handful of short lines about what
the person will notice; the full list belongs in the release notes on GitHub.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .appinfo import APP_NAME, VERSION, version_label
from .i18n import tr
from .tiers import TIER_LABELS
from .widgets import natural_size


def N_(text):
    """Marks text that is translated later, when it is shown."""
    return text


# version -> lines of (text, what its {} names, the name). "tab": a tab of Advanced settings;
# "button": a button, written as it is in the window; "mode": a performance mode, by its key in
# tiers.TIER_LABELS. All are translated where they are used, so a line can never name a place
# differently from the window itself.
NOTES = {
    "0.4.0-beta.5": (
        (N_("Updating takes one click from now on: when a new version is out, the notice at the top "
            "of the main window has the button “{}”."), "button", "Update now"),
        (N_("Windows drive nearly full? The downloaded models can be kept on another drive ({})."),
         "tab", "About"),
        (N_("“{}” and the update notice now work on PCs where they wrongly said there was no internet "
            "connection."), "button", "Report a glitch…"),
        (N_("A word the speech model got stuck on is written once, not three times."), None, None),
    ),
    "0.4.0-beta.4": (
        (N_("New for AMD and Intel graphics cards with 4 GB or more: the mode “{}”, under Performance "
            "in the main window. It is more accurate than Processor and Light, because the heavy half "
            "of the big speech model runs on the card. If subtitles come late or your game stutters, "
            "switch back to Light."), "mode", "card"),
        (N_("The small moon and sun at the top right of the main window is now a sharp drawing "
            "instead of a blurry character."), None, None),
    ),
    "0.4.0-beta.3": (
        (N_("A PC that cannot keep up no longer falls further and further behind: the app hurries, "
            "leaves out very short sounds and only then skips old sentences. To change this: {}."),
         "tab", "Translation"),
        (N_("New option: show how late each subtitle is ({})."), "tab", "Messages"),
        (N_("New option for NVIDIA cards: a bigger translation model, more accurate for about 1 GB "
            "more video memory ({})."), "tab", "Translation"),
        (N_("New button “{}”: for anything you want to tell us, for example when a translation is "
            "poor."), "button", "Send feedback…"),
        (N_("Dark or light with one click: the small moon or sun at the top right of the main "
            "window."), None, None),
    ),
}


def due(cfg, first_run=False, version=VERSION):
    """True when this is the first start after an update to a version that has notes."""
    return not first_run and cfg["seen_version"] != version and version in NOTES


def lines(version=VERSION):
    """The notes of a version as sentences in the interface language."""
    found = []
    for text, kind, name in NOTES.get(version, ()):
        if kind == "tab":
            place = tr("Advanced settings…").rstrip("…") + " → " + tr(name)
        elif kind == "button":
            place = tr(name).rstrip("…")
        elif kind == "mode":
            place = tr(TIER_LABELS[name])
        else:
            place = ""
        found.append(tr(text).format(place) if kind else tr(text))
    return found


class WhatsNewDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        title = tr("What is new in {}").format(f"{APP_NAME} {version_label()}")
        self.setWindowTitle(title)
        self.setMinimumWidth(460)
        box = QVBoxLayout(self)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 15px; font-weight: 600;")
        box.addWidget(heading)
        for line in lines():
            row = QHBoxLayout()
            dot = QLabel("•")
            row.addWidget(dot, 0, Qt.AlignTop)
            text = QLabel(line)
            text.setWordWrap(True)
            text.setAlignment(Qt.AlignTop | Qt.AlignLeft)  # level with its dot, whatever room Qt gives it
            row.addWidget(text, 1)
            box.addLayout(row)
        box.addStretch(1)  # room to spare goes here, not between the lines
        box.addSpacing(6)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close = QPushButton(tr("Close"))
        close.setDefault(True)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        box.addLayout(buttons)
        # Wrapped text: open at the height the lines need at this width, and no taller than the
        # screen allows (natural_size alone leaves room for lines wrapped far narrower).
        most = natural_size(self)
        width = max(self.minimumWidth(), min(most.width(), 520))
        self.resize(width, min(self.layout().totalHeightForWidth(width), most.height()))
