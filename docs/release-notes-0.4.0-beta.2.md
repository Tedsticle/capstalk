# CapsTalk 0.4.0 beta 2

Text for the GitHub release (tag `v0.4.0-beta.2`, marked "Pre-release"). Attach
`CapsTalkSetup.exe` and `CapsTalk.zip` from `dist\release 0.4.0-beta.2`.

---

The first test version of CapsTalk (called "Discord Translator" until now): live translated
subtitles for voice chat, shown over your game. It runs entirely on your PC, and nothing anyone
says is sent anywhere.

Beta 2 replaces beta 1, which was withdrawn a few hours after it went up: its licence file
(`THIRD_PARTY_NOTICES.txt`) contained a block of unreadable data that did not belong there. The
program itself is unchanged. If you installed beta 1, run this installer over it: your settings
and the downloaded models are kept.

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
- **Report a glitch…** sends a report in two clicks, and **Suggest an idea…** does the same for wishes.
- A dark mode (**Advanced settings… → About → Appearance**). By default the app follows Windows.
- A "Game vocabulary" list (Hunt: Showdown included) and a "Hide unclear sounds" switch.
- The interface is available in English and 12 other languages (most of them machine-translated;
  corrections are welcome). Changing your language asks whether to restart now.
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
be5fef4c9f2a9b415d093f1bf34d48b667d6c2208943b627a3d7bf5503f4024b  CapsTalkSetup.exe
1c549d6b2841ec7f0a1ab1a39d3f627248314bebce12a9b1052688fc6d8a8bb6  CapsTalk.zip
```
