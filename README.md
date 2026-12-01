# Discord Translator

Live translated subtitles for Discord voice chat, shown in a click-through overlay on top of your game.

Someone speaks Mandarin, French, Spanish, Japanese… and you read it in your language a moment later.
Pick any of 30+ languages as your own. Everything runs on your PC: no account, no subscription,
nothing sent to a server.

## Download and run (Windows 10/11)

1. Download `DiscordTranslator.zip` from the [Releases](../../releases) page and unzip it anywhere.
2. Run `DiscordTranslator.exe`.
   Windows may show "Windows protected your PC" because the app is not code-signed:
   click **More info → Run anyway**.
3. Answer the three setup questions (your language, languages you hear, performance mode).
4. Wait for the one-time downloads: the speech model (1–3 GB) and, with an NVIDIA card, the GPU
   libraries (about 1.2 GB). The status line in the settings window shows progress.
5. Join a Discord voice channel. Subtitles appear in the overlay.

Put the game in **Borderless** or **Windowed** mode. Exclusive fullscreen hides every desktop
window, including this one.

| Hotkey | Action |
|---|---|
| Ctrl+Alt+E | Move/resize the overlay (press again to lock) |
| Ctrl+Alt+T | Show/hide the overlay |
| Ctrl+Alt+C | Clear messages |
| Ctrl+Alt+P | Pause/resume listening |

The tray icon opens the settings: position, size, how long messages stay, fonts, colours, hotkeys.

## Performance modes

| Mode | For | Speech model | Work per minute of speech | Video memory |
|---|---|---|---|---|
| Quality | NVIDIA card with 10 GB+ | large-v3 | about 3 s of GPU time | about 2.2 GB (3.8 GB if your language is not English) |
| Balanced | any NVIDIA card | large-v3-turbo | about 2.5 s of GPU time | about 1.8 GB |
| Light | no NVIDIA card | small | about 48 s of CPU time, spread over 4 low-priority threads | none |

Silence costs nothing: the models only run when someone is actually talking.

## How accurate is it?

Measured with the test harness in `tests/` on 132 read-speech clips in 11 languages
([FLEURS](https://huggingface.co/datasets/google/fleurs)), stitched into one long mixed-language
conversation. chrF is a 0–100 translation score against a human reference; 50–60 is typical of
good machine translation on this data, and a perfect paraphrase still scores well below 100.

| Mode | Right language detected | English word errors | Translation into English (chrF) |
|---|---|---|---|
| Quality | 100% | 4.2% | 56.0 |
| Balanced | 100% | 7.8% | 54.1 |
| Light | 99% | 8.6% | 48.6 |

Translation **into languages other than English** takes two steps (write down what was said, then
translate the text with [M2M-100](https://huggingface.co/facebook/m2m100_418M)) and is weaker:
good for European languages, rougher for Chinese, Japanese and Korean. In the same test, speech
translated into Chinese scored 28 (Quality) and 24 (Balanced) where Chinese transcribed directly
scored 95. Reading the outputs, everyday sentences come through, but details go wrong often enough
to matter: in one clip "Javanese" became "Japanese" and "peanuts and chillies" became "corn and
carrots". Improving this step is the top item on the to-do list.

Real voice chat is harder than these clips: compressed audio, cheap microphones, people talking
over each other, slang and game callouts. Expect real-world results to be below these numbers.
Treat the subtitles as a strong hint, not a certified translation.

## Limits

- Light mode takes about 2 seconds per sentence and is clearly weaker on Chinese, Japanese and
  Arabic (Mandarin into English scored 35 against 45 in Quality mode).
- No speaker names: it hears Discord's mixed audio. Speakers are told apart by voice and marked
  A, B, C… in different colours. In testing, sentences of 4 seconds matched their speaker 98% of
  the time and 1.5-second ones about 75%, so very short remarks are left unmarked instead of guessed.
- Windows only. GPU mode needs an NVIDIA card.
- Languages the speech model does not know well (for example Taiwanese Hokkien) come out garbled.
- The interface is available in English and Chinese (Simplified/Traditional) so far.

## Privacy

- Audio is processed in memory on your PC and never leaves it. The only network use is the
  one-time model and library downloads from Hugging Face and PyPI.
- Saving transcripts to a file is **off** by default. They record what other people said, so only
  turn it on if the people you talk to are fine with it.

## Anti-cheat

The app never opens, reads, hooks or injects into any game process. Audio comes from Windows'
per-application capture (the API OBS uses for "Application Audio Capture"), the overlay is an
ordinary always-on-top desktop window, and hotkeys use the standard `RegisterHotKey` call.
That is the same footprint as common streaming tools, but no one can promise how a particular
anti-cheat system will treat any program. Use it at your own risk.

## Running from source

Requires [Python 3.12](https://www.python.org/downloads/).

```
git clone https://github.com/Tedsticle/discord-translator.git
```

Then double-click `setup.bat` (creates the environment, installs dependencies, adds a Start menu
shortcut) and start it with `Start Translator.bat`. `build.bat` produces the downloadable app in
`dist\DiscordTranslator`.

### Code map

| File | Role |
|---|---|
| `dtx/audio_capture.py` | Captures one application's audio through Windows process loopback |
| `dtx/engine.py` | Voice-activity detection, sentence splitting, Whisper, translate decision |
| `dtx/translate.py` | Text translation for non-English targets (M2M-100 on CTranslate2) |
| `dtx/tiers.py` | Performance modes and hardware detection |
| `dtx/gpu_runtime.py` | One-time download of the NVIDIA runtime libraries |
| `dtx/speakers.py` | Groups sentences by voice (WeSpeaker ResNet34) |
| `dtx/overlay.py` | Transparent click-through subtitle window |
| `dtx/settings_window.py`, `dtx/setup_dialog.py` | Settings and first-run setup |
| `dtx/i18n.py`, `dtx/languages.py` | Interface translations and the language list |
| `dtx/hotkeys.py`, `dtx/app.py` | Global hotkeys, tray icon, wiring |

### Testing changes

```
.venv\Scripts\python tests\fetch_samples.py        # about 100 MB of sample speech, once
.venv\Scripts\python tests\run_eval.py             # everything into English
.venv\Scripts\python tests\run_eval.py --my zh --only en,fr,ja
.venv\Scripts\python tests\bench_mt.py jncraton/m2m100_418M-ct2-int8 cpu
```

`run_eval.py` reports language detection, accuracy, missed sentences, and GPU/CPU cost, and saves
every output next to its reference in `tests/results/`.

## Credits and licences

MIT licence for this code. It builds on
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) and OpenAI's Whisper models (MIT),
[M2M-100](https://github.com/facebookresearch/fairseq/tree/main/examples/m2m_100) (MIT),
[Silero VAD](https://github.com/snakers4/silero-vad) (MIT),
[WeSpeaker](https://github.com/wenet-e2e/wespeaker) (model CC BY 4.0),
[OpenCC](https://github.com/BYVoid/OpenCC) (Apache 2.0) and Qt for Python (LGPL).
Test audio: FLEURS, CC BY 4.0.
