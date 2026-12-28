# CapsTalk 0.4.0 beta 5

Text for the GitHub release (tag `v0.4.0-beta.5`, marked "Pre-release"). Attach
`CapsTalkSetup.exe` and `CapsTalk.zip` from `dist\release 0.4.0-beta.5`.

---

CapsTalk shows live translated subtitles for voice chat over your game. It runs entirely on your
PC, and nothing anyone says is sent anywhere.

Beta 5 fixes two things that could stop the app from working at all on some PCs, and makes
updating a single click from here on. If you have an earlier beta, run this installer over it:
your settings and the downloaded models are kept, and the app tells you once what is new.

This is an early test version. Expect rough edges, and please use **Report a glitch…** or
**Send feedback…** in the app: both show exactly what they send, and never what anyone said.

## What is new since beta 4

- **The downloaded models can be kept on another drive.** Until now everything the app downloads
  (2 to 6 GB) went to the Windows drive, and nothing could be changed: with a nearly full C: the
  app could never load its models. Now, when there is not enough room, the main window offers
  **Use another drive…** under the message. Pick a drive or a folder: the app makes a `CapsTalk`
  folder of its own there, downloads into it, and moves over what it had already downloaded.
  The same choice is in **Advanced settings… → About → Downloaded files** at any time.
  Uninstalling removes that folder too, and nothing else on that drive. The program itself
  (about 0.4 GB) is still installed on the Windows drive.
- **"No internet connection" while the internet works.** On some PCs **Report a glitch…** and
  **Send feedback…** refused to send with "no internet connection", and the notice about a new
  version never came. The cause: the app checked a site's security certificate against the list
  kept by Windows, and Windows only fetches a certificate authority's entry the first time one
  of its own programs needs it. A PC that had never needed the authority behind GitHub could
  not reach GitHub from the app. The app now brings the list itself (the one Firefox uses) and
  uses Windows' list on top of it. When something still cannot be sent, the message says what
  really happened instead of blaming the internet.
  **If you have beta 4 or older and were never told about an update, this is why: install this
  version by hand once.**
- **Update with one click.** When a newer version is out, the notice at the top of the main
  window now has an **Update now** button: the app downloads the new installer from this
  project's releases, checks that it is exactly the file GitHub lists (size and SHA-256) and
  installs it. Settings and models stay. It never updates by itself. (This starts working with
  the version after this one: beta 4 and older cannot do it.)
- **A word written three times.** When the speech model got stuck on a word or a short phrase
  (it then writes it dozens of times), the app used to cut that down to three, which read as if
  the word had been said three times. It now writes it once. A word really said several times
  ("behind, behind, behind") is still kept up to three times.
- The message about too little disk space wrote the drive as "C::". It is "C:" now.

## Install

1. Download **CapsTalkSetup.exe** below and run it.
2. Windows shows a blue "Windows protected your PC" box, because the app is not signed with a paid
   certificate. Click **More info**, then **Run anyway**.
3. Pick your language and the languages you hear, then click **Start**.
4. Wait for the one-time download (a few GB, with a progress bar). If the app says there is not
   enough free disk space, click **Use another drive…** and pick a drive with room.
5. Drag the dashed box to where you want subtitles and click **Lock subtitles in place**.
6. Set your game to **Borderless** or **Windowed**. In exclusive fullscreen the subtitles stay hidden.

The full guide is in the [README](https://github.com/Tedsticle/capstalk#readme)
([français](https://github.com/Tedsticle/capstalk/blob/main/README.fr.md)).

## Known limits

- The program itself cannot be installed on another drive yet; only its downloads can be moved.
  It needs about 0.4 GB on the Windows drive, and about 0.6 GB free while installing.
- An NVIDIA graphics card still gives the best results. The mode for AMD and Intel cards is
  experimental; built-in graphics are not used, and on those PCs the app runs on the processor.
- On an older processor in a demanding game the subtitles can still be many seconds late.
- Very short sounds (a grunt, a single word, gunfire) are sometimes turned into the wrong words.
- Translation into Chinese is noticeably weaker than into English or French.
- It has been measured on clean recordings and on gameplay videos, not yet in long live sessions.

## Checking your download

SHA-256, to compare with `Get-FileHash .\CapsTalkSetup.exe -Algorithm SHA256`:

```
31f5b93c0eeece5da2a55f505a364fcac8ac6a8ff3bb2e4250271c94d37f9cd4  CapsTalkSetup.exe
3dd6e6c6fcfd8f22fe70274b7204fec383a4ae08d8b3d3235278717fb19ca37c  CapsTalk.zip
```
