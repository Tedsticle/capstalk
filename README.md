# CapsTalk

**[Français : installation et premiers pas](README.fr.md)**

Live translated subtitles for anything you hear on your PC, shown in a click-through overlay on
top of your game. It listens to Discord by default, and can listen to any other program (a game,
a browser, a video player) or to everything at once.

Someone speaks Mandarin, French, Spanish, Japanese… and you read it in your language a moment later.
Pick any of 30+ languages as your own. Everything runs on your PC: no account, no subscription,
and nothing anyone says is sent to a server.

> **Early test version.** CapsTalk is a side project made in spare time. It is free, it comes with
> no warranty and no promise of support, and things will go wrong. If something does, the
> **Report a glitch** button in the app is the best way to say so.

CapsTalk is an independent project. It is not made by, affiliated with or endorsed by Discord.
(Versions up to 0.3.1 were called "Discord Translator".)

## What you need

- **Windows 10 (version 2004 or newer) or Windows 11**, 64-bit.
- **An internet connection for the first start**, to download the speech models once.
- **Free disk space:** about 2.5 GB for the processor modes, up to 6 GB for a graphics card mode.
  From 0.4.0 beta 5 the installer asks where to put it, so all of it can go on another drive
  than the Windows one (which then only needs about 0.3 GB free while installing or updating).
  The downloaded models, nearly all of the space, can also be moved later: **Advanced
  settings… → About → Downloaded files**.
- **Graphics card:**
  - **NVIDIA:** the fast, most accurate modes (tested on recent RTX cards only so far).
  - **AMD or Intel card with 4 GB or more:** the app starts on the processor and offers one more
    mode, **AMD / Intel card (experimental)**, which runs the heavy half of the big speech model
    on the card. It is more accurate than the processor modes, but not lighter on the processor.
    Tried on one AMD card so far (a Radeon RX 6700 XT) and on no Intel card yet.
  - **Built-in graphics, or none:** it runs on the processor. **Processor** mode is
    about as accurate as the middle NVIDIA mode, with subtitles a couple of seconds after each
    sentence; **Light** mode is easier on the processor and less accurate.

  On first start the app looks at your graphics card and suggests a mode. You can change it later.

## Install (about 5 minutes, most of it downloading)

1. Go to the **[Releases](../../releases)** page and download **`CapsTalkSetup.exe`**.
2. Run it. Windows shows a blue **"Windows protected your PC"** box, because a hobby project like
   this one is not signed with a paid certificate. Click **More info**, then **Run anyway**.
3. The installer shows where CapsTalk will go and how much room that drive has. Click
   **Install**, or **Change…** first to put the program and its models on another drive. It
   takes a few seconds, needs no administrator rights, and adds CapsTalk to the Start menu and
   the desktop. (Up to 0.4.0 beta 4 there is only an **OK** button and everything goes on the
   Windows drive.)
4. Answer the setup questions: **your language**, the **languages you expect to hear**, and a
   **performance mode** (it recommends one for your PC). Click **Start**.
5. Wait for the one-time downloads, shown with a progress bar: the speech model (1–3 GB) and, with
   an NVIDIA card, the GPU files (about 1.2 GB). If the connection drops, it carries on by itself
   when it is back.
6. A dashed box appears: that is where subtitles will show. Drag it where you want it, then click
   **Lock subtitles in place**.
7. Join a voice channel and let someone talk. The light in the main window is green when it is
   listening, and the **Getting started** list ticks itself off as each step works.

**In your game, set the display mode to Borderless or Windowed.** In exclusive fullscreen Windows
cannot draw anything over the game, subtitles included; the app warns you if it notices this.

Not using Discord? Pick another program, or **All sound on this PC**, under **Listen to**.

### Is the download safe?

The Releases page lists a **SHA-256 checksum** for each file. To check that your download is the
file that was published, open PowerShell in your Downloads folder and run:

```powershell
Get-FileHash .\CapsTalkSetup.exe -Algorithm SHA256
```

The long code it prints should match the one on the Releases page. The source code is all here
to read, and the section [Privacy](#privacy) lists every time the app uses the internet.

### Other ways to run it, updating, removing

- **Without installing:** download `CapsTalk.zip` from the same page, unzip it completely, and run
  `CapsTalk.exe` inside.
- **Updating:** the app tells you when a newer version is out. Click **Update now** in that
  notice: the app downloads the new installer from this project's releases, checks that it is
  exactly the file GitHub lists (size and SHA-256), and installs it. Your settings and downloaded
  models stay, and a program installed on another drive is updated where it is. It never
  updates by itself. Up to 0.4.0 beta 4 the notice only opens the download
  page: download the new `CapsTalkSetup.exe` there and run it over the old one.
- **Upgrading from "Discord Translator":** the same. The new installer replaces the old program
  and keeps your settings and models.
- **Moving it to another drive:** run the installer again and pick the new place with
  **Change…**. The program moves, and the models follow at the next start (unless you chose a
  place for them yourself in the app).
- **Removing:** Windows Settings → Apps → Installed apps → CapsTalk → Uninstall. This removes the
  program and the downloaded models wherever they are; on another drive only the app's own
  `CapsTalk` folder is touched.

### If something goes wrong

| What you see | What to do |
|---|---|
| No subtitles over the game | Set the game to Borderless or Windowed mode. |
| "Waiting for Discord to start…" | Start Discord, or pick another program under **Listen to**. |
| "No internet connection…" on first start | Check the connection. The app retries by itself; **Try again** retries now. |
| "Not enough free disk space…" | Free up the amount it names, or click **Use another drive…** under the message and pick a drive with room: the models are kept there, and what is already downloaded is moved. It continues by itself. (Up to 0.4.0 beta 4 there is no such button: install the newest version over it.) |
| The app says "no internet connection" while your internet works (the update notice never comes, a report cannot be sent; up to 0.4.0 beta 4) | Download the newest `CapsTalkSetup.exe` from the [releases page](https://github.com/Tedsticle/capstalk/releases) and run it over the old one. From 0.4.0 beta 5 the app no longer depends on which security certificates Windows happens to have fetched. |
| Subtitles lag or the game stutters | Choose a lighter mode under **Performance**. |
| Words from your game are misspelt | Pick the game under **Game vocabulary** (Hunt: Showdown is included). |
| Anything else | Click **Report a glitch…**. It shows exactly what will be sent, and never includes what anyone said. |
| You have something to say: a wish, an idea, a translation that is poor | Click **Send feedback…** (called **Suggest an idea…** up to beta 2). It sends only your text, the app version, your languages and your performance mode. |
| The window is too bright | Click the small moon in the top right corner of the main window (up to beta 2: **Advanced settings… → About → Appearance**, choose **Dark mode**). |

## Everyday use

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
| Balanced | NVIDIA card with 6 GB+ | large-v3-turbo | about 2.5 s of GPU time | about 1.8 GB |
| Processor | no usable NVIDIA card, a processor with 12+ threads | medium | about 45 s of CPU time (75 s if your language is not English) | none |
| Light | any PC | small | about 18 s of CPU time (36 s if your language is not English) | none |
| AMD / Intel card (experimental) | AMD or Intel card with 4 GB+ | large-v3-turbo, its listening half on the card | about 20 s of CPU time, plus a little of the card | about 1.7 GB |

Silence costs nothing: the models only run when someone is actually talking. The two processor
modes and the AMD / Intel mode work on 4 low-priority threads, so a game gets the processor first.
Their figures were measured on a fast desktop processor (Ryzen 7 9800X3D); expect more on an older
one. An NVIDIA card with less than 6 GB is left to the game and the app suggests a processor mode,
though you can still pick Balanced yourself.

The AMD / Intel mode is offered, never chosen for you: the app still starts in a processor mode
on such a PC. It listens with the same model as Balanced, so it understands speech clearly better
than Light or Processor, but writing the sentence and translating it stay on the processor. On
the one tester's PC so far (Radeon RX 6700 XT, a four-core Core i7-7700K) it was more accurate
than Light (53 → 59 on the scale below, into English, 24 clips), needed a quarter more processor
work (about 40 s per minute of speech against 33 s), and showed each subtitle about half a second
later (nearly a second later with a game running). If subtitles come late or the game stutters,
go back to Light.

## How accurate is it?

Measured with the test harness in `tests/` on 132 read-speech clips in 11 languages
([FLEURS](https://huggingface.co/datasets/google/fleurs)), stitched into one long mixed-language
conversation. chrF is a 0–100 translation score against a human reference; 50–60 is typical of
good machine translation on this data, and a perfect paraphrase still scores well below 100.

| Mode | Right language detected | English word errors | Translation into English (chrF) |
|---|---|---|---|
| Quality | 100% | 4.2% | 56.0 |
| Balanced | 100% | 7.8% | 54.1 |
| Processor | 100% | 12.6% | 54.5 |
| Light | 99% | 12.8% | 49.7 |

The word-error column rests on only 12 English clips, so one bad clip moves it by four points;
the translation column rests on 120 clips and is the steadier guide.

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
| Processor | 100% | 68.8 | 50.2 | about 75 s of CPU time (3.0 s per sentence) | none |
| Light | 100% | 69.5 | 48.7 | about 36 s of CPU time (1.3 s per sentence) | none |

English into French is the strongest pair measured so far; Chinese, Korean and Hindi into French
are the weakest (40–45). The same kind of detail slips appear ("Javanese" became "Japanese" here too).

Real voice chat is harder than these clips: compressed audio, cheap microphones, people talking
over each other, slang and game callouts. Expect real-world results to be below these numbers.
A first check on real gameplay audio (public Hunt: Showdown videos in nine languages, game sound
mixed in, no reference text to score against) showed what the clean clips hide: speech of more
than a couple of seconds was taken for the right language 152 times out of 153, but about a
third of sounds shorter than that were read as English filler (“Yeah.”, “Thank you.”) and now and
then a gunshot or a snatch of music came out as words.
Treat the subtitles as a strong hint, not a certified translation.

## Limits

- The processor modes show a subtitle later than the NVIDIA ones: about 1 second after a sentence
  in Light and 2 in Processor on a fast processor, more on an older one, and now and then several
  seconds for a long sentence. Light is clearly weaker on Chinese, Japanese and Arabic (Mandarin
  into English scored 38, against 42 in Processor and 45 in Quality).
- No speaker names: it hears one mixed stream of everyone's voices. Speakers are told apart by voice and marked
  A, B, C… in different colours. In testing, sentences of 4 seconds matched their speaker 98% of
  the time and 1.5-second ones about 75%, so very short remarks are left unmarked instead of guessed.
- Windows only. The fast GPU modes need an NVIDIA card; the mode for AMD and Intel cards is
  experimental and has run on one AMD card only.
- Languages the speech model does not know well (for example Taiwanese Hokkien) come out garbled.
- The interface is translated into Chinese (Simplified/Traditional), Spanish, French, German,
  Portuguese, Russian, Japanese, Korean, Italian, Turkish and Polish. Other languages get English menus.
  The translations were written by an AI model and have not all been checked by native speakers.

## Privacy

- Audio is processed in memory on your PC and never leaves it.
- The app uses the internet for three things only: the one-time model and library downloads
  (Hugging Face and PyPI); a check for a newer version when it starts (one request to GitHub,
  which can be turned off under Advanced settings → About), and the download of that version
  when you click **Update now**; and a glitch report, only when you click **Send report**.
- A glitch report holds the app version, your Windows version and graphics card, the settings that
  affect behaviour, and the last lines of the app's status log. It never holds subtitles or
  anything anyone said, your Windows user name is removed, and the window shows you the exact text
  before anything is sent. Reports are posted as issues on this project's GitHub page.
- Saving transcripts to a file is **off** by default. They record what other people said, so only
  turn it on if the people you talk to are fine with it.

## Security

What the app does to keep an install safe, and where the limits are:

- **Downloads are fingerprint-checked.** Every model, and the NVIDIA files for GPU mode, is fetched
  at one exact published version and compared with a SHA-256 fingerprint built into the app
  (`dtx/pins.py`). A file that was changed, swapped or damaged on the way is deleted, not loaded.
- **Nothing downloaded is run as a program**, except those NVIDIA libraries, which is why they get
  the strictest check. The models are plain data files.
- **No administrator rights, no background service, no start with Windows.** It installs into your
  own user folder, or a folder you pick, and only runs when you start it.
- **Updating happens only when you click.** The new-version notice never downloads or installs
  anything by itself. **Update now** fetches the installer only from this project's releases on
  GitHub and runs it only when its size and SHA-256 are the ones GitHub lists.
- **The libraries it is built on** are checked against the public vulnerability database
  ([pip-audit](https://pypi.org/project/pip-audit/)); none had a known vulnerability at the time
  of the last release.
- **Limits.** The installer is not code-signed, so Windows cannot vouch for who made it: compare
  the checksum as described above, and only download it from this page. The app was reviewed by
  its author with AI assistance, not by a professional security firm.

Found a security problem? Please report it privately through the repository's **Security** tab
rather than in a public issue.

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
| `dtx/tiers.py`, `dtx/hardware.py` | Performance modes; graphics card detection and the mode it suggests |
| `dtx/dml.py` | The speech model's listening half on AMD and Intel cards (ONNX Runtime with DirectML) |
| `dtx/gpu_runtime.py` | One-time download of the NVIDIA runtime libraries |
| `dtx/speakers.py` | Groups sentences by voice (WeSpeaker ResNet34) |
| `dtx/overlay.py` | Transparent click-through subtitle window |
| `dtx/home_window.py` | Main window: status, test button, everyday settings |
| `dtx/settings_window.py`, `dtx/setup_dialog.py` | Advanced settings and first-run setup |
| `dtx/downloads.py` | Model downloads with progress and resume, and plain-language failure messages |
| `dtx/appinfo.py` | The app's name, version and GitHub address, in one place |
| `dtx/pins.py` | Exact versions and fingerprints of everything the app downloads (written by `tools/update_pins.py`) |
| `dtx/winsys.py` | Which programs are running, fullscreen detection, graphics card names |
| `dtx/vocab.py` | Game vocabulary lists |
| `dtx/report.py`, `dtx/report_dialog.py` | "Report a glitch" and "Send feedback": what is sent, and the window that shows it |
| `dtx/theme.py` | The light and dark looks of the windows |
| `dtx/updates.py` | The new-version notice, and fetching and checking the new installer for "Update now" |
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

Sending a report needs a GitHub key, which is never stored in this repository. Save it as
`report_key.txt` next to `build.bat` before building; without that file the build works and the
button offers **Copy report** instead.

Anyone determined can extract the key from a build, and whoever has it can post and edit issues
in this project as the account it belongs to. So the key must be able to do nothing else: a
**fine-grained token limited to this one repository with only "Issues: Read and write"**. GitHub
only lets such a token write to repositories its own account owns, so it has to come from the
maintainer's account. Give it an expiry date, replace it with each release, and revoke it at
once if it is misused.

## Credits and licences

CapsTalk is free software: Copyright (C) 2026 Tedsticle, released under the
[GNU General Public License, version 3](LICENSE) or (at your option) any later version. In short:
you may use, study, share and change it, and if you pass on a changed version you must pass on
its source code under the same licence. It comes with no warranty.

Additional permission under GNU GPL version 3 section 7: you may combine and run this program
with NVIDIA's cuBLAS and cuDNN libraries (which the app downloads to the user's PC for GPU mode,
under NVIDIA's own terms) without those libraries being covered by this licence. Likewise, you
may combine this program with Microsoft's DirectML library (`DirectML.dll`, which is part of the
installed program and is used by the mode for AMD and Intel cards) and convey the result, with
that library staying under Microsoft's own terms: it is not covered by this licence, and the
Corresponding Source need not include its source code.

It builds on
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) and OpenAI's Whisper models (MIT),
[CTranslate2](https://github.com/OpenNMT/CTranslate2) (MIT),
[M2M-100](https://github.com/facebookresearch/fairseq/tree/main/examples/m2m_100) (MIT),
[Silero VAD](https://github.com/snakers4/silero-vad) (MIT),
[WeSpeaker](https://github.com/wenet-e2e/wespeaker) (model CC BY 4.0),
[ONNX Runtime](https://github.com/microsoft/onnxruntime) (MIT),
[OpenCC](https://github.com/BYVoid/OpenCC) (Apache 2.0) and Qt for Python (LGPL).
The full list, with each licence text, is in [THIRD_PARTY_NOTICES.txt](THIRD_PARTY_NOTICES.txt),
which also ships with the app (Advanced settings → About → Licences and credits). It is
regenerated by `tools/make_notices.py` on every build.
Test audio: FLEURS, CC BY 4.0 (downloaded by the test scripts, not distributed).
