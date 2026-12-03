CapsTalk graphics-card test
===========================
(Français plus bas)

WHAT THIS IS
  Ted is building a faster mode of CapsTalk for PCs without an NVIDIA graphics card (AMD, Intel).
  This test finds out whether your graphics card can run it, how accurate it is, and how heavy
  it is on your PC, next to the "Light" mode CapsTalk uses on such a PC today. It runs by itself.

WHAT IT DOES, AND DOES NOT DO
  - It turns its own test recordings (included in this folder) into subtitles and times it.
  - It plays no sound, shows nothing over your game, and does not listen to your microphone,
    Discord or anything else.
  - It does not touch your game or any other program. It only reads the load figures that
    Windows' Task Manager also shows (processor, graphics card).
  - The first time, it downloads the speech models from huggingface.co: up to 4 GB, into
    %APPDATA%\CapsTalk\models. The ones your CapsTalk already has are reused.
  - It sends nothing to anyone. The result is a text file in this folder, which you send to Ted
    yourself. It holds your PC's parts (processor, graphics card, driver, Windows version) and
    the timings. No name, no folder names, nothing anyone said.

HOW TO RUN IT
  0. Extract the whole zip into a folder first (right-click the zip > Extract All).
     If CapsTalk is running, quit it (tray icon > Quit).

  1. Close your games, then double-click  "1 - Test (close your games first)".
     If Windows says "Windows protected your PC": click "More info", then "Run anyway"
     (the program is not signed).
     Leave the black window open until it says DONE. About 15 minutes, plus the download.
     You can use the PC for light things meanwhile, but no games.

  2. When you next play: double-click  "2 - Test while playing", then start your game.
     You have 3 minutes before it begins; then just play for about 10 minutes.
     The game may run a little worse during the test, so pick a match that does not matter.

  3. Send Ted the two files called  "CapsTalk test results ... .txt"  from this folder.

AFTERWARDS
  Delete this folder. The downloaded models stay in %APPDATA%\CapsTalk\models for CapsTalk;
  if you do not use CapsTalk, delete that folder too.

  This test is free software (GPL-3.0-or-later, see LICENSE.txt; source code at
  https://github.com/Tedsticle/capstalk). The test recordings are from Google's FLEURS
  collection (CC BY 4.0). Details: THIRD_PARTY_NOTICES.txt.


------------------------------------------------------------------------------------------

Test de carte graphique pour CapsTalk
=====================================

CE QUE C'EST
  Ted prépare un mode plus rapide de CapsTalk pour les PC sans carte graphique NVIDIA (AMD,
  Intel). Ce test vérifie si votre carte graphique peut le faire tourner, s'il est précis et
  combien il charge votre PC, à côté du mode « Léger » que CapsTalk utilise aujourd'hui sur un
  tel PC. Il se déroule tout seul.

CE QU'IL FAIT, ET NE FAIT PAS
  - Il transforme ses propres enregistrements de test (fournis dans ce dossier) en sous-titres
    et mesure le temps que cela prend.
  - Il ne joue aucun son, n'affiche rien par-dessus votre jeu et n'écoute ni votre micro, ni
    Discord, ni quoi que ce soit d'autre.
  - Il ne touche ni à votre jeu ni à aucun autre programme. Il lit seulement les chiffres de
    charge que montre aussi le Gestionnaire des tâches de Windows (processeur, carte graphique).
  - La première fois, il télécharge les modèles de reconnaissance vocale depuis huggingface.co :
    jusqu'à 4 Go, dans %APPDATA%\CapsTalk\models. Ceux que votre CapsTalk possède déjà sont
    réutilisés.
  - Il n'envoie rien à personne. Le résultat est un fichier texte dans ce dossier, que vous
    envoyez vous-même à Ted. Il contient les composants de votre PC (processeur, carte
    graphique, pilote, version de Windows) et les temps mesurés. Aucun nom, aucun nom de
    dossier, rien de ce que quiconque a dit.

COMMENT LE LANCER
  0. Extrayez d'abord tout le zip dans un dossier (clic droit sur le zip > Extraire tout).
     Si CapsTalk est ouvert, quittez-le (icône près de l'horloge > Quitter).

  1. Fermez vos jeux, puis double-cliquez sur  « 1 - Test (close your games first) ».
     Si Windows affiche « Windows a protégé votre ordinateur » : cliquez sur « Informations
     complémentaires », puis « Exécuter quand même » (le programme n'est pas signé).
     Laissez la fenêtre noire ouverte jusqu'à ce qu'elle affiche DONE. Environ 15 minutes, plus
     le téléchargement. Vous pouvez utiliser le PC pour des choses légères, mais pas de jeu.

  2. La prochaine fois que vous jouez : double-cliquez sur  « 2 - Test while playing », puis
     lancez votre jeu. Vous avez 3 minutes avant que le test commence ; ensuite, jouez
     simplement pendant environ 10 minutes. Le jeu peut tourner un peu moins bien pendant le
     test : choisissez une partie sans enjeu.

  3. Envoyez à Ted les deux fichiers nommés  « CapsTalk test results ... .txt »  de ce dossier.

ENSUITE
  Supprimez ce dossier. Les modèles téléchargés restent dans %APPDATA%\CapsTalk\models pour
  CapsTalk ; si vous n'utilisez pas CapsTalk, supprimez aussi ce dossier-là.

  Ce test est un logiciel libre (GPL-3.0-or-later, voir LICENSE.txt ; code source :
  https://github.com/Tedsticle/capstalk). Les enregistrements de test viennent de la collection
  FLEURS de Google (CC BY 4.0). Détails : THIRD_PARTY_NOTICES.txt.
