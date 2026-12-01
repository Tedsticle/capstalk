"""The app's name, version and home on GitHub, in one place.

Nothing else in the code spells these out, so a rename or a new version is a change here only
(the installer and build.bat read this file too).
"""
APP_NAME = "Discord Translator"   # shown to people
APP_ID = "DiscordTranslator"      # folder, exe and registry names: no spaces
VERSION = "0.4.0-beta.1"          # "1.2.3" for a full release, "1.2.3-beta.4" for a test version
PUBLISHER = "Tedsticle"
REPO = "Tedsticle/discord-translator"

IS_BETA = "-" in VERSION
RELEASES_URL = f"https://github.com/{REPO}/releases"


def version_label():
    """Version as shown in the window, e.g. '0.4.0 beta 1'."""
    return VERSION.replace("-beta.", " beta ").replace("-rc.", " rc ")
