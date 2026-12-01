# CapsTalk

Live translated subtitles for anything you hear on your PC, shown in a click-through overlay on
top of your game. It listens to Discord by default, and can listen to any other program (a game,
a browser, a video player) or to everything at once.

Someone speaks Mandarin, French, Spanish, Japanese… and you read it in your language a moment later.
Pick any of 30+ languages as your own. Everything runs on your PC: no account, no subscription,
and nothing anyone says is sent to a server.

CapsTalk is an independent project. It is not made by, affiliated with or endorsed by Discord.
(Versions up to 0.3.1 were called "Discord Translator".)

## Download and install (Windows 10/11)

1. Download **`CapsTalkSetup.exe`** from the [Releases](../../releases) page and run it.
   Windows shows "Windows protected your PC" because the app is not code-signed:
   click **More info**, then **Run anyway**.
2. Click OK to install. It takes a few seconds, needs no administrator rights, and adds a Start menu
   entry and a desktop shortcut.
3. Answer the three setup questions: your language, the languages you hear, and a performance mode
   (it recommends one for your hardware).
4. Wait for the one-time downloads, shown with a progress bar: the speech model (1–3 GB) and, with
   an NVIDIA card, the GPU libraries (about 1.2 GB).
5. Drag the dashed box to where you want subtitles and click **Lock subtitles in place**.
6. Join a voice channel (or pick another program under **Listen to**). The light in the main
   window turns green when it is listening.

Put the game in **Borderless** or **Windowed** mode. Exclusive fullscreen hides every desktop
window, including this one.

Prefer not to install? `CapsTalk.zip` on the same page is a portable copy: unzip it
completely first, then run `CapsTalk.exe` inside. To remove the installed version, use
Windows Settings → Apps → Installed apps → CapsTalk → Uninstall (this also deletes the
downloaded models).

Upgrading from "Discord Translator"? Just run the new installer: it replaces the old program and
keeps your settings and downloaded models.

| Hotkey | Action |
|---|---|
| Ctrl+Alt+E | Move/resize the overlay (press again to lock) |
| Ctrl+Alt+T | Show/hide the overlay |
| Ctrl+Alt+C | Clear messages |
| Ctrl+Alt+P | Pause/resume listening |

The main window has the everyday settings; **Advanced settings** has the rest (fonts, colours,
hotkeys, model choice). Closing the window keeps the app running next to the clock.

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

Into **French**, the same test (124 clips, 11 languages) gave:

| Mode | Right language detected | English → French (chrF) | All languages → French (chrF) | Work per minute of speech | Video memory |
|---|---|---|---|---|---|
| Quality | 99% | 73.3 | 53.1 | about 6 s of GPU time | about 3.8 GB |
| Balanced | 99% | 67.2 | 50.5 | about 2.5 s of GPU time | about 1.8 GB |
| Light | 99% | 67.3 | 48.2 | about 67 s of CPU time (2.3 s per sentence) | none |

English into French is the strongest pair measured so far; Chinese, Korean and Hindi into French
are the weakest (40–45). The same kind of detail slips appear ("Javanese" became "Japanese" here too).

Real voice chat is harder than these clips: compressed audio, cheap microphones, people talking
over each other, slang and game callouts. Expect real-world results to be below these numbers.
Treat the subtitles as a strong hint, not a certified translation.

## Limits

- Light mode takes about 2 seconds per sentence and is clearly weaker on Chinese, Japanese and
  Arabic (Mandarin into English scored 35 against 45 in Quality mode).
- No speaker names: it hears one mixed stream of everyone's voices. Speakers are told apart by voice and marked
  A, B, C… in different colours. In testing, sentences of 4 seconds matched their speaker 98% of
  the time and 1.5-second ones about 75%, so very short remarks are left unmarked instead of guessed.
- Windows only. GPU mode needs an NVIDIA card.
- Languages the speech model does not know well (for example Taiwanese Hokkien) come out garbled.
- The interface is translated into Chinese (Simplified/Traditional), Spanish, French, German,
  Portuguese, Russian, Japanese, Korean, Italian, Turkish and Polish. Other languages get English menus.
  The translations were written by an AI model and have not all been checked by native speakers.

## Privacy

- Audio is processed in memory on your PC and never leaves it.
- The app uses the internet for three things only: the one-time model and library downloads
  (Hugging Face and PyPI); a check for a newer version when it starts (one request to GitHub,
  which can be turned off under Advanced settings → About); and a glitch report, only when you
  click **Send report**.
- A glitch report holds the app version, your Windows version and graphics card, the settings that
  affect behaviour, and the last lines of the app's status log. It never holds subtitles or
  anything anyone said, your Windows user name is removed, and the window shows you the exact text
  before anything is sent. Reports are posted as issues on this project's GitHub page.
- Saving transcripts to a file is **off** by default. They record what other people said, so only
  turn it on if the people you talk to are fine with it.

## Anti-cheat

The app never opens, reads, hooks or injects into any game process. Audio comes from Windows'
per-application capture (the API OBS uses for "Application Audio Capture"), which is also how it
listens when you pick the game itself under **Listen to**: Windows' audio engine hands over a copy
of the sound. The list of running programs comes from Windows' own process and window lists. The
overlay is an ordinary always-on-top desktop window, and hotkeys use the standard `RegisterHotKey` call.
That is the same footprint as common streaming tools, but no one can promise how a particular
anti-cheat system will treat any program. Use it at your own risk.

## Running from source

Requires [Python 3.12](https://www.python.org/downloads/).

```
git clone https://github.com/Tedsticle/capstalk.git
```

Then double-click `setup.bat` (creates the environment, installs dependencies, adds a Start menu
shortcut) and start it with `Start Translator.bat`. `build.bat` produces the installer and the portable zip in `dist`.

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
| `dtx/home_window.py` | Main window: status, test button, everyday settings |
| `dtx/settings_window.py`, `dtx/setup_dialog.py` | Advanced settings and first-run setup |
| `dtx/downloads.py` | Model downloads with progress and resume, and plain-language failure messages |
| `dtx/appinfo.py` | The app's name, version and GitHub address, in one place |
| `dtx/winsys.py` | Which programs are running, fullscreen detection, graphics card names |
| `dtx/vocab.py` | Game vocabulary lists |
| `dtx/report.py`, `dtx/report_dialog.py` | "Report a glitch": what is sent, and the window that shows it |
| `dtx/updates.py` | The new-version notice |
| `installer/setup_main.py` | The per-user installer |
| `dtx/i18n.py`, `dtx/languages.py` | Interface translations and the language list |
| `dtx/hotkeys.py`, `dtx/app.py` | Global hotkeys, tray icon, wiring |

### Fixing or adding an interface translation

Each language is one file in `dtx/locales` (`es.json`, `fr.json`…): English text on the left, the
translation on the right. Edit the right-hand side and restart the app. To add a language, copy
`_template.json` to `<code>.json` and fill it in. `python tests/check_locales.py` lists anything
missing or mismatched.

### Testing changes

```
.venv\Scripts\python tests\fetch_samples.py        # about 100 MB of sample speech, once
.venv\Scripts\python tests\run_eval.py             # everything into English
.venv\Scripts\python tests\run_eval.py --my zh --only en,fr,ja
.venv\Scripts\python tests\bench_mt.py jncraton/m2m100_418M-ct2-int8 cpu
```

`run_eval.py` reports language detection, accuracy, missed sentences, and GPU/CPU cost, and saves
every output next to its reference in `tests/results/`. `tests\check_logic.py` checks the parts that
need no speech model (update notice, glitch reports, error messages) in a few seconds.

### The key for "Report a glitch"

Sending a report needs a GitHub key, which is never stored in this repository. To build a copy
that can send reports, create a fine-grained personal access token limited to this one repository
with only **Issues: Read and write**, and save it as `report_key.txt` next to `build.bat` before
building. Without that file the build works and the button offers **Copy report** instead.
Anyone determined can extract the key from a build, which is why it must not be able to do
anything except create issues here.

## Credits and licences

MIT licence for this code. It builds on
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) and OpenAI's Whisper models (MIT),
[M2M-100](https://github.com/facebookresearch/fairseq/tree/main/examples/m2m_100) (MIT),
[Silero VAD](https://github.com/snakers4/silero-vad) (MIT),
[WeSpeaker](https://github.com/wenet-e2e/wespeaker) (model CC BY 4.0),
[OpenCC](https://github.com/BYVoid/OpenCC) (Apache 2.0) and Qt for Python (LGPL).
Test audio: FLEURS, CC BY 4.0.
