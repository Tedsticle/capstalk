# CapsTalk 0.4.0 beta 5

Text for the GitHub release (tag `v0.4.0-beta.5`, marked "Pre-release"). Attach
`CapsTalkSetup.exe` and `CapsTalk.zip` from `dist\release 0.4.0-beta.5`.

---

CapsTalk shows live translated subtitles for voice chat over your game. It runs entirely on your
PC, and nothing anyone says is sent anywhere.

Beta 5 lets you choose the drive it is installed on, fixes two things that could stop the app
from working at all on some PCs, and makes updating a single click from here on. If you have an earlier beta, run this installer over it:
your settings and the downloaded models are kept, and the app tells you once what is new.

This is an early test version. Expect rough edges, and please use **Report a glitch…** or
**Send feedback…** in the app: both show exactly what they send, and never what anyone said.

## What is new since beta 4

- **You choose the drive.** Until now the program and everything it downloads (2 to 6 GB) went
  to the Windows drive, and nothing could be changed: with a nearly full C: the app could never
  load its models.
  - **The installer asks where to install.** It shows the folder and how much room that drive
    has. Click **Change…** to pick another drive or folder: CapsTalk makes a `CapsTalk` folder
    of its own there for the program and its models. Updates go where the app is, without
    asking again. Run the installer again to move it.
  - **The models can also be moved from inside the app.** When a download does not fit, the
    main window offers **Use another drive…** under the message, and the same choice is in
    **Advanced settings… → About → Downloaded files** at any time. What was already
    downloaded is moved over. The program keeps working with its models on another drive
    than itself.
  - Uninstalling removes the program and the models wherever they are, and nothing else on
    that drive.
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
- **Translation with an accent in the user name or the folder.** The translation model could not
  be loaded when the folder it is in had a letter outside plain English in its name, which
  includes a Windows user name such as José, Zoë or 山田: the app then showed "Could not load the
  translation model" and did not translate (only into English, in some modes, it still did).
  Fixed.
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
3. The installer shows where CapsTalk will go and how much room that drive has. Click
   **Install**, or **Change…** first to put it on another drive.
4. Pick your language and the languages you hear, then click **Start**.
5. Wait for the one-time download (a few GB, with a progress bar). If the app says there is not
   enough free disk space, click **Use another drive…** and pick a drive with room.
6. Drag the dashed box to where you want subtitles and click **Lock subtitles in place**.
7. Set your game to **Borderless** or **Windowed**. In exclusive fullscreen the subtitles stay hidden.

The full guide is in the [README](https://github.com/Tedsticle/capstalk#readme)
([français](https://github.com/Tedsticle/capstalk/blob/main/README.fr.md)).

## Known limits

- Installed on another drive, CapsTalk still needs about 0.3 GB free on the Windows drive while
  it installs or updates (the installer unpacks itself there), and its settings (a few MB) stay
  there.
- An NVIDIA graphics card still gives the best results. The mode for AMD and Intel cards is
  experimental; built-in graphics are not used, and on those PCs the app runs on the processor.
- On an older processor in a demanding game the subtitles can still be many seconds late.
- Very short sounds (a grunt, a single word, gunfire) are sometimes turned into the wrong words.
- Translation into Chinese is noticeably weaker than into English or French.
- It has been measured on clean recordings and on gameplay videos, not yet in long live sessions.

## Checking your download

SHA-256, to compare with `Get-FileHash .\CapsTalkSetup.exe -Algorithm SHA256`:

```
75a025030a378f94d266141adf179f774f590525fedb48cd5e19946eb9f7b290  CapsTalkSetup.exe
5262c4ddefdad9486d5776fd0765f5c7d4849a3d9bb0ecf90a1474cc6918b247  CapsTalk.zip
```
