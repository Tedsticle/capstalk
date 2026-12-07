# CapsTalk 0.4.0 beta 4

Text for the GitHub release (tag `v0.4.0-beta.4`, marked "Pre-release"). Attach
`CapsTalkSetup.exe` and `CapsTalk.zip` from `dist\release 0.4.0-beta.4`.

---

CapsTalk shows live translated subtitles for voice chat over your game. It runs entirely on your
PC, and nothing anyone says is sent anywhere.

Beta 4 adds a first, experimental mode for AMD and Intel graphics cards. If you have an earlier
beta, run this installer over it: your settings and the downloaded models are kept, and the app
tells you once what is new.

This is an early test version. Expect rough edges, and please use **Report a glitch…** or
**Send feedback…** in the app: both show exactly what they send, and never what anyone said.

## What is new since beta 3

- **A mode for AMD and Intel graphics cards (experimental).** On a PC whose AMD or Intel card has
  4 GB or more, the **Performance** list in the main window now offers
  **AMD / Intel card (experimental)**. It uses the big speech model of the NVIDIA "Balanced" mode
  and runs its heavy half on your card, so it understands speech clearly better than the
  processor modes. It is offered, never chosen for you: the app still starts in a processor mode.
  - What one tester's PC showed (Radeon RX 6700 XT, four-core Core i7-7700K, into English, 24
    test clips): accuracy 53 → 59 against Light, with Czech, German and French gaining most; each
    subtitle about half a second later (nearly a second with a game running); a quarter **more**
    work for the processor, not less, because writing the sentence and translating it stay there.
  - So: pick it when the translations of Light or Processor are not good enough. If subtitles
    come late or your game stutters, switch back to **Light**.
  - It needs a one-time download of about 3 GB, and about 1.7 GB of the card's memory.
  - Tried on that one AMD card only. Nothing is known yet about Intel cards or small AMD cards:
    if you try it, **Send feedback…** with how it went is very welcome.
- **The small moon and sun button** at the top right of the main window is now a sharp drawing
  instead of a blurry character.
- **Advanced settings** no longer shows bands of empty space under its small-print notes, and
  its window is shorter for it.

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

- An NVIDIA graphics card still gives the best results. The mode for AMD and Intel cards is
  experimental; built-in graphics are not used, and on those PCs the app runs on the processor.
- On an older processor in a demanding game the subtitles can still be many seconds late, in the
  AMD / Intel mode too: it does not take work off the processor.
- Very short sounds (a grunt, a single word, gunfire) are sometimes turned into the wrong words.
- Translation into Chinese is noticeably weaker than into English or French.
- It has been measured on clean recordings and on gameplay videos, not yet in long live sessions.
- The program now includes Microsoft's DirectML library (for the new mode), which is not open
  source; the licence notes in the README and in **Advanced settings… → About** say so.

## Checking your download

SHA-256, to compare with `Get-FileHash .\CapsTalkSetup.exe -Algorithm SHA256`:

```
bbbba4e2734a86be0c4896ed2143687d7fae8bbd6d15dae24595db8152142a7a  CapsTalkSetup.exe
7b12afd3310c85750d62ae56e8770259a153ca1dcd1f7802a93422aacc4acfef  CapsTalk.zip
```
