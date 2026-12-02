"""Interface translations.

English text in the code is the key. Each language has a file in dtx/locales
(for example es.json) with two parts:

  "strings":   English text -> translated text
  "languages": language code -> that language's name, as a reader of this file knows it

Anything missing falls back to English. Traditional Chinese (zh-TW) is produced
from zh.json with OpenCC, then corrected with the "zh-TW_terms" list in zh.json:
automatic wording -> the wording a Taiwanese reader expects (proofread by a native
speaker). New Taiwan corrections go in that list, in Traditional characters.
To add or fix a language, edit its file; run `python tests/check_locales.py`
to see what is missing.
"""
import json
import os

LOCALES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")

_current = "en"
_tables = {}
_opencc = None


def _table(code):
    """Loaded locale file for a language code ('zh-TW' uses 'zh'), or empty tables."""
    key = code.split("-")[0]
    if key not in _tables:
        try:
            with open(os.path.join(LOCALES_DIR, key + ".json"), encoding="utf-8") as f:
                data = json.load(f)
            # Longest first, so a whole phrase is corrected before a word inside it.
            terms = sorted(data.get("zh-TW_terms", {}).items(), key=lambda kv: -len(kv[0]))
            _tables[key] = (data.get("strings", {}), data.get("languages", {}), terms)
        except (OSError, ValueError, AttributeError):
            _tables[key] = ({}, {}, [])
    return _tables[key]


def _traditional(text):
    global _opencc
    try:
        if _opencc is None:
            import opencc
            _opencc = opencc.OpenCC("s2twp")
        out = _opencc.convert(text)
    except Exception:  # noqa: BLE001
        return text
    for automatic, taiwanese in _table("zh")[2]:
        out = out.replace(automatic, taiwanese)
    return out


def available():
    """Language codes that have an interface translation."""
    codes = {"en"}
    try:
        codes.update(n[:-5] for n in os.listdir(LOCALES_DIR) if n.endswith(".json") and not n.startswith("_"))
    except OSError:
        pass
    return codes


def set_language(code):
    global _current
    _current = code or "en"


def interface_for(code):
    """The language the interface is shown in when `code` is the chosen language: that language
    where a translation exists, otherwise English."""
    code = code or "en"
    key = code.split("-")[0]
    if key not in available():
        return "en"
    return code if code == "zh-TW" else key


def tr_in(code, text):
    """`text` in the given language, whatever language the interface is in right now."""
    if code == "en" or not code or not text:
        return text
    out = _table(code)[0].get(text) or text
    if code == "zh-TW" and out is not text:
        out = _traditional(out)
    return out


def tr(text):
    return tr_in(_current, text)


def language_name(code, reader):
    """Name of language `code` in the reader's language, or None if we have no translation."""
    if reader.split("-")[0] == "en":
        return None
    name = _table(reader)[1].get(code)
    if name and reader == "zh-TW":
        name = _traditional(name)
    return name or None
