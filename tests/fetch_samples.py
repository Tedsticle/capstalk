"""Download a small multilingual speech sample set for the evaluation harness.

Source: FLEURS (Google, CC BY 4.0) on Hugging Face. Every sentence exists in
every language, so each clip has a reference transcript in its own language
and reference translations in all the others.

Only the first few clips of each language's archive are streamed, so this
fetches tens of MB, not the full dataset.

Usage:  python tests/fetch_samples.py [clips_per_language]
        python tests/fetch_samples.py --add cs,pl     add languages to the set already fetched
"""
import json
import os
import sys
import tarfile
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "samples")

# FLEURS config name -> Whisper language code
LANGS = {
    "en_us": "en", "cmn_hans_cn": "zh", "fr_fr": "fr", "es_419": "es", "de_de": "de",
    "ja_jp": "ja", "ko_kr": "ko", "ru_ru": "ru", "pt_br": "pt", "hi_in": "hi", "ar_eg": "ar",
}
# Languages a tester asked about, fetched on request with --add (not part of the standard runs,
# so the published figures stay comparable).
EXTRA = {"cs_cz": "cs", "pl_pl": "pl", "it_it": "it", "tr_tr": "tr", "uk_ua": "uk", "nl_nl": "nl"}
BASE = "https://huggingface.co/datasets/google/fleurs/resolve/main/data/{cfg}/"


def open_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": "speech-eval-harness"})
    return urllib.request.urlopen(req, timeout=120)


def main():
    args = sys.argv[1:]
    langs, per_lang = LANGS, 12
    os.makedirs(OUT, exist_ok=True)
    manifest, refs = [], {}
    if args[:1] == ["--add"]:
        wanted = [c.strip() for c in args[1].split(",")]
        langs = {cfg: code for cfg, code in {**LANGS, **EXTRA}.items() if code in wanted}
        unknown = set(wanted) - set(langs.values())
        if unknown:
            sys.exit("no FLEURS name known for: " + ", ".join(sorted(unknown)))
        with open(os.path.join(OUT, "manifest.json"), encoding="utf-8") as f:
            manifest = [m for m in json.load(f) if m["lang"] not in wanted]
        with open(os.path.join(OUT, "references.json"), encoding="utf-8") as f:
            refs = json.load(f)
    elif args:
        per_lang = int(args[0])
    for cfg, code in langs.items():
        base = BASE.format(cfg=cfg)
        refs[code], by_file = {}, {}
        for split in ("dev", "test", "train"):
            with open_url(base + split + ".tsv") as r:
                for line in r.read().decode("utf-8").splitlines():
                    parts = line.split("\t")
                    if len(parts) >= 3:
                        refs[code].setdefault(parts[0], parts[2])
                        if split == "dev":
                            by_file[parts[1]] = (parts[0], parts[2])
        seen, count = set(), 0
        with open_url(base + "audio/dev.tar.gz") as r, tarfile.open(fileobj=r, mode="r|gz") as tar:
            for member in tar:
                name = os.path.basename(member.name)
                if not member.isfile() or name not in by_file:
                    continue
                sid, text = by_file[name]
                if sid in seen:
                    continue
                seen.add(sid)
                out_name = f"{code}_{sid}.wav"
                with open(os.path.join(OUT, out_name), "wb") as f:
                    f.write(tar.extractfile(member).read())
                manifest.append({"lang": code, "id": sid, "file": out_name, "text": text})
                if cfg in EXTRA:
                    manifest[-1]["extra"] = True  # run_eval only uses these when asked by --only
                count += 1
                if count >= per_lang:
                    break
        print(code, count, "clips", flush=True)
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "references.json"), "w", encoding="utf-8") as f:
        json.dump(refs, f, ensure_ascii=False)
    size = sum(os.path.getsize(os.path.join(OUT, n)) for n in os.listdir(OUT))
    print(f"done: {len(manifest)} clips, {size / 1e6:.0f} MB in {OUT}")


if __name__ == "__main__":
    main()
