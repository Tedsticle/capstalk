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


# The bigger of the two translation models. Quality mode has it anyway; the setting `mt_big`
# gives it to any other mode that translates on an NVIDIA card. With the turbo speech model it
# translates nearly as well as Quality for 1.1 GB more video memory than Balanced
# (tests/results/balanced_bigmt_*.json).
BIG_MODEL = "jncraton/m2m100_1.2B-ct2-int8"


def model_of(cfg):
    """The translation model these settings ask for: the mode's own, or the big one when the
    person ticked it. Only on a graphics card: on the processor it would be far too slow."""
    if cfg["mt_big"] and cfg["mt_device"] == "cuda":
        return BIG_MODEL
    return cfg["mt_model"]


def load_pieces(path):
    """The splitter of text into word pieces that belongs to a translation model.

    It is handed the file's content, not its name: on Windows SentencePiece cannot open a file
    whose folder has a letter outside plain ASCII in its name ("NOT_FOUND"), and the models sit
    below the user's name (José, 山田) or in a folder the person picked. Every other library the
    app loads models with takes such names."""
    import sentencepiece
    with open(path, "rb") as f:
        return sentencepiece.SentencePieceProcessor(model_proto=f.read())


class TextTranslator:
    def __init__(self, cfg, on_status=lambda text, kind=None: None, on_progress=None):
        self.cfg = cfg
        self.on_status = on_status
        self.on_progress = on_progress
        self._translator = None
        self._sp = None
        self._key = None
        self._family = None
        self.big_refused = False  # the card would not take the big model: the mode's own is in use

    def _wanted(self):
        """The model to use now. After the card refused the big one, the mode's own, until the
        person switches the option off and on again."""
        cfg = self.cfg
        if not cfg["mt_big"]:
            self.big_refused = False
        return cfg["mt_model"] if self.big_refused else model_of(cfg)

    def _load(self):
        cfg = self.cfg
        key = (self._wanted(), cfg["mt_device"], cfg["cpu_threads"])
        if self._translator is not None and key == self._key:
            return
        from . import downloads

        self.on_status(tr("Loading translation model… (the first run downloads it)"), "loading")
        self._translator = None
        try:
            self._open(key[0])
        except Exception as e:  # noqa: BLE001
            # No internet or a full disk are for the engine to retry. Anything else while the big
            # model was only an extra the person asked for (usually: the game has left too little
            # video memory) must not stop the subtitles: carry on with the mode's own model.
            if key[0] == cfg["mt_model"] or downloads.kind_of(e):
                raise
            self.big_refused = True
            self._translator = None
            self.on_status(tr("The bigger translation model could not be loaded (usually too little free "
                              "video memory): using the standard one."), "loading")
            key = (cfg["mt_model"], cfg["mt_device"], cfg["cpu_threads"])
            self._open(key[0])
        self._key = key
        self.on_status(tr("Translation model ready"))

    def _open(self, name):
        import ctranslate2
        from . import downloads

        cfg = self.cfg
        path = downloads.model_dir(name, ["*.bin", "*.json", "*.model", "*.txt"],
                                   ["model.bin"], tr("translation model"), self.on_progress)
        device = cfg["mt_device"]
        if device == "cuda":
            from .engine import _add_cuda_dll_dirs
            _add_cuda_dll_dirs()
        translator = ctranslate2.Translator(
            path, device=device, compute_type="int8_float16" if device == "cuda" else "int8",
            intra_threads=int(cfg["cpu_threads"]))
        sp_name = "spiece.model" if os.path.exists(os.path.join(path, "spiece.model")) \
            else "sentencepiece.bpe.model"
        self._sp = load_pieces(os.path.join(path, sp_name))
        self._family = family_of(name)
        self._translator = translator

    def supports(self, lang):
        family = family_of(self._wanted())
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
