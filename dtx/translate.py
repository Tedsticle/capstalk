"""Text-to-text translation, used when the user's language is not English.

Whisper itself can only translate speech into English. For any other target we
transcribe in the spoken language and translate the text with a multilingual
model running on CTranslate2 (the same runtime Whisper uses here).
"""
import os

from .i18n import tr

# Languages each model family can handle (Whisper codes).
M2M_LANGS = set(
    "af am ar ast az ba be bg bn br bs ca ceb cs cy da de el en es et fa ff fi fr fy ga gd gl gu "
    "ha he hi hr ht hu hy id ig ilo is it ja jv ka kk km kn ko lb lg ln lo lt lv mg mk ml mn mr ms "
    "my ne nl no ns oc or pa pl ps pt ro ru sd si sk sl so sq sr ss su sv sw ta th tl tn tr uk ur "
    "uz vi wo xh yi yo zh zu".split())


def family_of(repo):
    name = repo.lower()
    if "madlad" in name:
        return "madlad"
    if "nllb" in name:
        return "nllb"
    return "m2m"


NLLB_CODES = {"en": "eng_Latn", "zh": "zho_Hans", "fr": "fra_Latn", "es": "spa_Latn",
              "de": "deu_Latn", "ja": "jpn_Jpan", "ko": "kor_Hang", "ru": "rus_Cyrl",
              "pt": "por_Latn", "hi": "hin_Deva", "ar": "arb_Arab"}


class TextTranslator:
    def __init__(self, cfg, on_status=lambda text, kind=None: None, on_progress=None):
        self.cfg = cfg
        self.on_status = on_status
        self.on_progress = on_progress
        self._translator = None
        self._sp = None
        self._key = None
        self._family = None

    def _load(self):
        cfg = self.cfg
        key = (cfg["mt_model"], cfg["mt_device"], cfg["cpu_threads"])
        if self._translator is not None and key == self._key:
            return
        import ctranslate2
        import sentencepiece
        from . import downloads

        self.on_status(tr("Loading translation model… (the first run downloads it)"), "loading")
        path = downloads.model_dir(cfg["mt_model"], ["*.bin", "*.json", "*.model", "*.txt"],
                                   ["model.bin"], tr("translation model"), self.on_progress)
        device = cfg["mt_device"]
        if device == "cuda":
            from .engine import _add_cuda_dll_dirs
            _add_cuda_dll_dirs()
        self._translator = ctranslate2.Translator(
            path, device=device, compute_type="int8_float16" if device == "cuda" else "int8",
            intra_threads=int(cfg["cpu_threads"]))
        sp_name = "spiece.model" if os.path.exists(os.path.join(path, "spiece.model")) \
            else "sentencepiece.bpe.model"
        self._sp = sentencepiece.SentencePieceProcessor(model_file=os.path.join(path, sp_name))
        self._family = family_of(cfg["mt_model"])
        self._key = key
        self.on_status(tr("Translation model ready"))

    def supports(self, lang):
        family = family_of(self.cfg["mt_model"])
        if family == "m2m":
            return lang in M2M_LANGS
        if family == "nllb":
            return lang in NLLB_CODES
        return True

    def translate(self, text, source, target, beam=None):
        """Returns translated text, or '' if this language pair is not supported.
        `beam`: how many candidate translations are followed (fewer is faster and a little worse)."""
        if not text.strip() or not (self.supports(source) and self.supports(target)):
            return ""
        self._load()
        pieces = self._sp.encode(text, out_type=str)
        prefix = None
        if self._family == "m2m":
            tokens = [f"__{source}__"] + pieces + ["</s>"]
            prefix = [[f"__{target}__"]]
        elif self._family == "nllb":
            tokens = [NLLB_CODES[source]] + pieces + ["</s>"]
            prefix = [[NLLB_CODES[target]]]
        else:
            tokens = [f"<2{target}>"] + pieces + ["</s>"]
        result = self._translator.translate_batch(
            [tokens], target_prefix=prefix, max_decoding_length=256,
            beam_size=int(beam or os.environ.get("DTX_MT_BEAM", 4)),
            repetition_penalty=float(os.environ.get("DTX_MT_REP", 1.1)),
            no_repeat_ngram_size=int(os.environ.get("DTX_MT_NGRAM", 4)))
        out = result[0].hypotheses[0]
        if prefix:
            out = out[1:]
        return self._sp.decode(out).strip()
