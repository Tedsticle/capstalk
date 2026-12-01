"""Languages offered in the UI: Whisper code -> (English name, native name)."""
import locale

LANGUAGES = {
    "en": ("English", "English"),
    "zh": ("Chinese (Simplified)", "简体中文"),
    "zh-TW": ("Chinese (Traditional)", "繁體中文"),
    "es": ("Spanish", "Español"),
    "fr": ("French", "Français"),
    "de": ("German", "Deutsch"),
    "pt": ("Portuguese", "Português"),
    "ru": ("Russian", "Русский"),
    "ja": ("Japanese", "日本語"),
    "ko": ("Korean", "한국어"),
    "it": ("Italian", "Italiano"),
    "tr": ("Turkish", "Türkçe"),
    "pl": ("Polish", "Polski"),
    "nl": ("Dutch", "Nederlands"),
    "sv": ("Swedish", "Svenska"),
    "ar": ("Arabic", "العربية"),
    "hi": ("Hindi", "हिन्दी"),
    "id": ("Indonesian", "Bahasa Indonesia"),
    "vi": ("Vietnamese", "Tiếng Việt"),
    "th": ("Thai", "ไทย"),
    "uk": ("Ukrainian", "Українська"),
    "cs": ("Czech", "Čeština"),
    "ro": ("Romanian", "Română"),
    "el": ("Greek", "Ελληνικά"),
    "hu": ("Hungarian", "Magyar"),
    "fi": ("Finnish", "Suomi"),
    "da": ("Danish", "Dansk"),
    "no": ("Norwegian", "Norsk"),
    "he": ("Hebrew", "עברית"),
    "fa": ("Persian", "فارسی"),
    "tl": ("Filipino", "Filipino"),
    "ms": ("Malay", "Bahasa Melayu"),
}


def name_for(code, reader):
    """Name of language `code` as someone whose language is `reader` would recognise it.

    An English speaker sees "Korean", not "한국어". The names come from the reader's
    locale file; readers without one get the English name.
    """
    if code not in LANGUAGES:
        return code
    from .i18n import language_name
    translated = language_name(base(code), reader)
    if translated:
        return translated
    # As a spoken language it is simply "Chinese"; the script only matters for reading.
    return "Chinese" if code == "zh" else LANGUAGES[code][0]

def label(code):
    english, native = LANGUAGES.get(code, (code, code))
    return english if english == native else f"{native} – {english}"


def base(code):
    """Whisper/translation language for a UI language ('zh-TW' -> 'zh')."""
    return code.split("-")[0]


def system_language():
    """Best guess at the user's language from Windows, as one of LANGUAGES."""
    try:
        import ctypes
        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "en_US")
    except Exception:  # noqa: BLE001
        name = "en_US"
    lang, _, region = name.partition("_")
    if lang == "zh":
        return "zh-TW" if region in ("TW", "HK", "MO") else "zh"
    return lang if lang in LANGUAGES else "en"
