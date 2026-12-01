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


# Language names as a Chinese reader knows them (Simplified; converted for zh-TW).
ZH_NAMES = {
    "en": "英语", "zh": "中文", "es": "西班牙语", "fr": "法语", "de": "德语", "pt": "葡萄牙语",
    "ru": "俄语", "ja": "日语", "ko": "韩语", "it": "意大利语", "tr": "土耳其语", "pl": "波兰语",
    "nl": "荷兰语", "sv": "瑞典语", "ar": "阿拉伯语", "hi": "印地语", "id": "印尼语", "vi": "越南语",
    "th": "泰语", "uk": "乌克兰语", "cs": "捷克语", "ro": "罗马尼亚语", "el": "希腊语", "hu": "匈牙利语",
    "fi": "芬兰语", "da": "丹麦语", "no": "挪威语", "he": "希伯来语", "fa": "波斯语", "tl": "菲律宾语",
    "ms": "马来语",
}


def name_for(code, reader):
    """Name of language `code` as someone whose language is `reader` would recognise it.

    An English speaker sees "Korean", not "한국어". Readers we have no name table
    for get the English name.
    """
    if code not in LANGUAGES:
        return code
    if base(reader) == "zh" and code in ZH_NAMES:
        name = ZH_NAMES[code]
        if reader == "zh-TW":
            try:
                import opencc
                name = opencc.OpenCC("s2twp").convert(name)
            except Exception:  # noqa: BLE001
                pass
        return name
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
