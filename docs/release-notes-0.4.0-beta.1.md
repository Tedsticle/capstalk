# CapsTalk 0.4.0 beta 1

Text for the GitHub release (tag `v0.4.0-beta.1`, marked "Pre-release"). Attach
`CapsTalkSetup.exe` and `CapsTalk.zip` from `dist\release 0.4.0-beta.1`.

---

The first test version of CapsTalk (called "Discord Translator" until now): live translated
subtitles for voice chat, shown over your game. It runs entirely on your PC, and nothing anyone
says is sent anywhere.

This is an early test version. Expect rough edges, and please use **Report a glitch…** in the app
when you meet one: it shows exactly what it sends, and never what anyone said.

## Install

1. Download **CapsTalkSetup.exe** below and run it.
2. Windows shows a blue "Windows protected your PC" box, because the app is not signed with a paid
   certificate. Click **More info**, then **Run anyway**.
3. Pick your language and the languages you hear, then click **Start**.
4. Wait for the one-time download (a few GB, with a progress bar).
5. Drag the dashed box to where you want subtitles and click **Lock subtitles in place**.
6. Set your game to **Borderless** or **Windowed**. In exclusive fullscreen the subtitles stay hidden.

The full guide is in the [README](https://github.com/Tedsticle/capstalk#readme)
([français](https://github.com/Tedsticle/capstalk/blob/main/README.fr.md)).

## What is new since Discord Translator 0.3.1

- New name, and it now listens to any program or to all sound on the PC, not only Discord.
- It looks at your graphics card and suggests a performance mode. Two modes need no graphics card,
  and they do less than half the processor work they did before.
- A getting-started checklist, a warning when a game runs in exclusive fullscreen, and clear
  messages when the first download cannot start (no internet, not enough disk space).
- **Report a glitch…** sends a report in two clicks.
- A "Game vocabulary" list (Hunt: Showdown included) and a "Hide unclear sounds" switch.
- The interface is available in English and 12 other languages (most of them machine-translated;
  corrections are welcome). Changing your language offers a one-click restart.
- An installed "Discord Translator" is replaced by this installer; settings and models are kept.

## Known limits

- An NVIDIA graphics card gives the best results. AMD and Intel cards are not used yet: on those
  PCs the app runs on the processor, which is slower and a little less accurate.
- Very short sounds (a grunt, a single word, gunfire) are sometimes turned into the wrong words.
- Translation into Chinese is noticeably weaker than into English or French.
- It has been measured on clean recordings and on gameplay videos, not yet in long live sessions.

## Checking your download

SHA-256, to compare with `Get-FileHash .\CapsTalkSetup.exe -Algorithm SHA256`:

```
0c62e1df2bbae567e9a79ea987ca15679053fe81a2b90b2bc010f609fe1b250e  CapsTalkSetup.exe
7c018f705618f8f14aa79919310ba3bff5c8938ddc35f61764249f2b27a8313f  CapsTalk.zip
```
