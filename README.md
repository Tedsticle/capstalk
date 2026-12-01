# Discord Translator

Live subtitles for Discord voice chat, shown in a click-through overlay on top of your game.
English speech is transcribed; any other language (e.g. Mandarin) is translated to English.
Everything runs locally with Whisper — no account, nothing sent to the cloud.

## Setup on a new PC

Requirements: Windows 10 (2004 or newer) or Windows 11, and [Python 3.12](https://www.python.org/downloads/).
An NVIDIA GPU is recommended; without one it falls back to the CPU.

1. Clone the repo:
   ```
   git clone https://github.com/Tedsticle/discord-translator.git
   ```
2. Double-click `setup.bat`. It creates the Python environment, installs the dependencies
   (a few GB with the NVIDIA libraries) and adds a Start menu shortcut.
3. Start it with `Start Translator.bat` or from the Start menu.
   The first start downloads the speech model (about 3 GB for large-v3).

Settings (`config.json`) and transcripts are per-machine and are not in the repo. A new PC
starts with the defaults; use the GPU/CPU preset buttons in the Translation tab.

## Using it

| Hotkey | Action |
|---|---|
| Ctrl+Alt+E | Move/resize the overlay (press again to lock) |
| Ctrl+Alt+T | Show/hide the overlay |
| Ctrl+Alt+C | Clear messages |
| Ctrl+Alt+P | Pause/resume listening |

The tray icon opens the settings window. The game must run in Borderless or Windowed mode
for the overlay to be visible.

## How it works

| File | Role |
|---|---|
| `dtx/audio_capture.py` | Captures only Discord's audio using Windows process loopback (the API OBS uses for application audio capture) |
| `dtx/engine.py` | Splits audio into sentences and runs faster-whisper (transcribe or translate) |
| `dtx/overlay.py` | Transparent, click-through, always-on-top subtitle window |
| `dtx/settings_window.py` | Settings UI, GPU/CPU presets |
| `dtx/hotkeys.py` | Global hotkeys via `RegisterHotKey` |
| `dtx/app.py` | Tray icon and wiring |

The app never opens, reads, hooks or injects into the game process. The overlay is an
ordinary desktop window.

## Known limits

- No speaker names: it hears Discord's mixed audio.
- Translation is into English only.
- Taiwanese Hokkien and other languages Whisper doesn't support will come out garbled.
