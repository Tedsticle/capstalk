# CapsTalk 0.4.0 beta 3

Text for the GitHub release (tag `v0.4.0-beta.3`, marked "Pre-release"). Attach
`CapsTalkSetup.exe` and `CapsTalk.zip` from `dist\release 0.4.0-beta.3`.

---

CapsTalk shows live translated subtitles for voice chat over your game. It runs entirely on your
PC, and nothing anyone says is sent anywhere.

Beta 3 answers what the first testers reported. If you have beta 2, run this installer over it:
your settings and the downloaded models are kept, and the app tells you once what is new.

This is an early test version. Expect rough edges, and please use **Report a glitch…** or
**Send feedback…** in the app: both show exactly what they send, and never what anyone said.

## What is new since beta 2

- **A PC that cannot keep up no longer falls further and further behind.** Before, a busy
  processor (a game using every core) could leave the subtitles a minute late. Now the app
  hurries, leaves out very short sounds and, as a last resort, skips sentences that are more
  than 20 seconds old. Each of the three can be changed or switched off in
  **Advanced settings… → Translation → When this PC cannot keep up**.
- **Show how late each subtitle is** (optional, **Advanced settings… → Messages**): the seconds
  appear after the language tag, like `FR→EN · 2.4 s`.
- **A bigger translation model** (optional, NVIDIA cards, **Advanced settings… → Translation**):
  with Balanced mode it translates nearly as well as Quality mode, for about 1 GB more video
  memory. Worth trying when translations are poor; switch it off again if your game stutters.
- **Send feedback…** replaces "Suggest an idea…": use it for anything you want to say, for
  example a language pair that translates badly. It sends your text, the app version, your
  languages and your performance mode, nothing about your PC.
- **Dark or light with one click**: the small moon or sun at the top right of the main window.
- **A "What is new" window** the first time the app starts after an update.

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

## Known limits

- An NVIDIA graphics card gives the best results. AMD and Intel cards are not used yet: on those
  PCs the app runs on the processor, which is slower and a little less accurate.
- On an older processor in a demanding game the subtitles can still be many seconds late: the
  new options keep the delay from growing, they cannot make the PC faster.
- Very short sounds (a grunt, a single word, gunfire) are sometimes turned into the wrong words.
- Translation into Chinese is noticeably weaker than into English or French.
- It has been measured on clean recordings and on gameplay videos, not yet in long live sessions.

## Checking your download

SHA-256, to compare with `Get-FileHash .\CapsTalkSetup.exe -Algorithm SHA256`:

```
7955e65a3863c31ed0275b4252f3b1e7309128acb58b4a3cd95f9d39e8c6261d  CapsTalkSetup.exe
fc431b82c82bc783752f0ceffbaf325d3f99dd4ca6d92f0dbc4b8a3b3acaede6  CapsTalk.zip
```
