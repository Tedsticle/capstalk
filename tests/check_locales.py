"""Check the interface translations in dtx/locales.

  python tests/check_locales.py            report problems
  python tests/check_locales.py --template rewrite dtx/locales/_template.json from the code

Finds every piece of interface text in the code, then for each language file
reports text that is missing, text that is no longer used, and translations
whose {} placeholders do not match the English.
"""
import ast
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALES = os.path.join(ROOT, "dtx", "locales")
sys.path.insert(0, ROOT)

# Calls whose string arguments end up on screen.
TEXT_CALLS = {"tr", "_add", "_check", "_note", "heading", "N_"}


def strings_in_code():
    found = set()

    def add(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value.strip():
            found.add(node.value)

    for path in glob.glob(os.path.join(ROOT, "dtx", "*.py")) + glob.glob(os.path.join(ROOT, "installer", "*.py")):
        tree = ast.parse(open(path, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
                if name in TEXT_CALLS:
                    for arg in node.args:
                        add(arg)
                elif name == "_combo" and len(node.args) > 1 and isinstance(node.args[1], ast.List):
                    for item in node.args[1].elts:
                        if isinstance(item, ast.Tuple) and item.elts:
                            add(item.elts[0])
            elif isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "TIER_LABELS":
                for value in node.value.values:
                    add(value)
            elif isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("TIER_NOTE", "CARD_NOTE"):
                add(node.value)
            elif isinstance(node, ast.Tuple) and len(node.elts) == 2 and isinstance(node.elts[0], ast.Attribute) \
                    and node.elts[0].attr.endswith("_tab"):
                add(node.elts[1])  # settings tab titles
    # Config keys and other non-text arguments passed to the same helpers.
    from dtx.config import DEFAULTS
    return {s for s in found if s not in DEFAULTS and not s.isascii() or (s not in DEFAULTS and len(s) > 1)}


def main():
    from dtx.languages import LANGUAGES
    code_strings = strings_in_code()
    template_path = os.path.join(LOCALES, "_template.json")
    if "--template" in sys.argv:
        template = {"strings": {s: "" for s in sorted(code_strings)},
                    "languages": {c: LANGUAGES[c][0] for c in LANGUAGES if "-" not in c}}
        with open(template_path, "w", encoding="utf-8") as f:
            json.dump(template, f, ensure_ascii=False, indent=1)
        print(f"template written: {len(template['strings'])} strings")
        return 0
    problems = 0
    for path in sorted(glob.glob(os.path.join(LOCALES, "*.json"))):
        name = os.path.basename(path)
        if name.startswith("_"):
            continue
        data = json.load(open(path, encoding="utf-8"))
        strings, names = data.get("strings", {}), data.get("languages", {})
        missing = sorted(s for s in code_strings if not strings.get(s))
        unused = sorted(s for s in strings if s not in code_strings)
        bad = sorted(s for s, t in strings.items() if t and s.count("{}") != t.count("{}"))
        no_name = sorted(c for c in LANGUAGES if "-" not in c and not names.get(c))
        print(f"{name}: {len(strings)} strings, missing {len(missing)}, unused {len(unused)}, "
              f"placeholder mismatches {len(bad)}, language names missing {len(no_name)}")
        for label, items in (("missing", missing), ("unused", unused), ("placeholders", bad)):
            for s in items[:40]:
                print(f"   {label}: {s[:90]!r}")
        problems += len(missing) + len(bad) + len(no_name)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
