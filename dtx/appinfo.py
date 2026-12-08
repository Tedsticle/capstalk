"""The app's name, version and home on GitHub, in one place.

Nothing else in the code spells these out, so a rename or a new version is a change here only
(the installer and build.bat read this file too).
"""
APP_NAME = "CapsTalk"             # shown to people
APP_ID = "CapsTalk"               # folder, exe and registry names: no spaces
VERSION = "0.4.0-beta.4"      # "1.2.3" for a full release, "1.2.3-beta.4" for a test version
PUBLISHER = "Tedsticle"
REPO = "Tedsticle/capstalk"

# Versions up to 0.3.1 were called "Discord Translator". These are only used to carry an
# existing install and its downloaded models over to the new name.
OLD_APP_NAME = "Discord Translator"
OLD_APP_ID = "DiscordTranslator"

IS_BETA = "-" in VERSION
RELEASES_URL = f"https://github.com/{REPO}/releases"


def version_label(version=VERSION):
    """A version as shown in the window, e.g. '0.4.0 beta 1' (this copy's own unless one is given)."""
    return version.replace("-beta.", " beta ").replace("-rc.", " rc ")
