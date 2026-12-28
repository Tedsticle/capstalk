"""The installer (built into <AppId>Setup.exe by build.bat).

Installs for the current user only, so it never asks for administrator rights:
  program   -> %LOCALAPPDATA%\\Programs\\<AppId>, or a folder of the app's own in a place the
               person picks (see "where to install" below)
  shortcuts -> Start menu and desktop
  uninstall -> listed in Windows "Installed apps"
The name and version come from dtx/appinfo.py.

  <AppId>Setup.exe                 asks, installs, opens the app
  <AppId>Setup.exe /silent         no question: where the app is installed now, else the usual place
  <AppId>Setup.exe /dir=D:\\Games    install there (with or without /silent)
  <AppId>Setup.exe /nolaunch       do not open the app afterwards
"""
import ctypes
import json
import locale
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import winreg
import zipfile
from tkinter import filedialog, messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dtx.appinfo import APP_ID, APP_NAME, OLD_APP_ID, OLD_APP_NAME, PUBLISHER, VERSION  # noqa: E402

APP = APP_NAME
FOLDER = APP_ID
EXE = APP_ID + ".exe"
UNINSTALL_KEY = "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + APP_ID
NO_WINDOW = 0x08000000

TEXT = {
    "en": {
        "ask": "Install {app} on this computer?\n\nIt adds a Start menu entry and a desktop "
               "shortcut. No administrator rights are needed.",
        "installing": "Installing {app}…",
        "done": "{app} is installed.\n\nIt will open now. The first start downloads the speech "
                "models (1–4 GB), which can take a few minutes.",
        "failed": "Installation failed:\n\n{}",
    },
    "zh": {
        "ask": "要在这台电脑上安装 {app}吗？\n\n会添加开始菜单项和桌面快捷方式，不需要管理员权限。",
        "installing": "正在安装 {app}…",
        "done": "{app}已安装。\n\n现在将打开程序。首次启动会下载语音模型（1–4 GB），可能需要几分钟。",
        "failed": "安装失败：\n\n{}",
    },
    "es": {
        "ask": "¿Instalar {app} en este equipo?\n\nSe añadirá un acceso en el menú Inicio y otro en "
               "el escritorio. No hacen falta permisos de administrador.",
        "installing": "Instalando {app}…",
        "done": "{app} está instalado.\n\nSe abrirá ahora. El primer inicio descarga los modelos de "
                "voz (1–4 GB), lo que puede tardar unos minutos.",
        "failed": "La instalación ha fallado:\n\n{}",
    },
    "fr": {
        "ask": "Installer {app} sur cet ordinateur ?\n\nUn raccourci sera ajouté au menu Démarrer et "
               "sur le bureau. Aucun droit d'administrateur n'est nécessaire.",
        "installing": "Installation de {app}…",
        "done": "{app} est installé.\n\nIl va s'ouvrir. Le premier démarrage télécharge les modèles "
                "vocaux (1 à 4 Go), ce qui peut prendre quelques minutes.",
        "failed": "L'installation a échoué :\n\n{}",
    },
    "de": {
        "ask": "{app} auf diesem Computer installieren?\n\nEs werden Verknüpfungen im Startmenü und "
               "auf dem Desktop angelegt. Administratorrechte sind nicht nötig.",
        "installing": "{app} wird installiert…",
        "done": "{app} ist installiert.\n\nDas Programm wird jetzt geöffnet. Beim ersten Start werden "
                "die Sprachmodelle heruntergeladen (1–4 GB); das kann einige Minuten dauern.",
        "failed": "Die Installation ist fehlgeschlagen:\n\n{}",
    },
    "pt": {
        "ask": "Instalar o {app} neste computador?\n\nSerão criados atalhos no menu Iniciar e na área "
               "de trabalho. Não é preciso ter direitos de administrador.",
        "installing": "Instalando o {app}…",
        "done": "O {app} foi instalado.\n\nEle será aberto agora. Na primeira vez, os modelos de voz "
                "(1–4 GB) são baixados, o que pode levar alguns minutos.",
        "failed": "A instalação falhou:\n\n{}",
    },
    "ru": {
        "ask": "Установить {app} на этот компьютер?\n\nБудут добавлены ярлыки в меню «Пуск» и на "
               "рабочий стол. Права администратора не нужны.",
        "installing": "Установка {app}…",
        "done": "{app} установлен.\n\nСейчас программа откроется. При первом запуске скачиваются "
                "речевые модели (1–4 ГБ), это может занять несколько минут.",
        "failed": "Не удалось установить программу:\n\n{}",
    },
    "ja": {
        "ask": "このパソコンに {app} をインストールしますか？\n\nスタートメニューとデスクトップに"
               "ショートカットが追加されます。管理者権限は必要ありません。",
        "installing": "{app} をインストールしています…",
        "done": "{app} をインストールしました。\n\nこのあとアプリが開きます。初回起動時に音声モデル"
                "（1～4 GB）をダウンロードするため、数分かかることがあります。",
        "failed": "インストールに失敗しました：\n\n{}",
    },
    "ko": {
        "ask": "이 컴퓨터에 {app}를 설치할까요?\n\n시작 메뉴와 바탕 화면에 바로 가기가 추가됩니다. "
               "관리자 권한은 필요하지 않습니다.",
        "installing": "{app} 설치 중…",
        "done": "{app}가 설치되었습니다.\n\n이제 프로그램이 열립니다. 처음 실행할 때 음성 모델"
                "(1~4 GB)을 내려받으므로 몇 분 정도 걸릴 수 있습니다.",
        "failed": "설치하지 못했습니다:\n\n{}",
    },
    "it": {
        "ask": "Installare {app} su questo computer?\n\nVerranno aggiunti un collegamento nel menu "
               "Start e uno sul desktop. Non servono diritti di amministratore.",
        "installing": "Installazione di {app}…",
        "done": "{app} è installato.\n\nOra si aprirà. Al primo avvio vengono scaricati i modelli "
                "vocali (1–4 GB): possono volerci alcuni minuti.",
        "failed": "Installazione non riuscita:\n\n{}",
    },
    "tr": {
        "ask": "{app} bu bilgisayara kurulsun mu?\n\nBaşlat menüsüne ve masaüstüne kısayol eklenir. "
               "Yönetici izni gerekmez.",
        "installing": "{app} kuruluyor…",
        "done": "{app} kuruldu.\n\nŞimdi açılacak. İlk açılışta konuşma modelleri (1–4 GB) indirilir; "
                "bu birkaç dakika sürebilir.",
        "failed": "Kurulum başarısız oldu:\n\n{}",
    },
    "pl": {
        "ask": "Zainstalować {app} na tym komputerze?\n\nZostaną dodane skróty w menu Start i na "
               "pulpicie. Uprawnienia administratora nie są potrzebne.",
        "installing": "Instalowanie {app}…",
        "done": "{app} został zainstalowany.\n\nProgram zaraz się otworzy. Przy pierwszym uruchomieniu "
                "pobierane są modele mowy (1–4 GB), co może potrwać kilka minut.",
        "failed": "Instalacja nie powiodła się:\n\n{}",
    },
}


# The question where to install (since 0.4.0 beta 5). {drive} is a drive letter, {free} and
# {need} are numbers of GB.
WHERE = {
    "en": {
        "where": "Install in:",
        "change": "Change…",
        "note": "The program and the models it downloads at the first start (up to 6 GB) go on this "
                "drive.\nFree space on drive {drive}: {free} GB.",
        "no_room": "That is not enough for the program ({need} GB). Please choose another folder.",
        "cannot": "{app} cannot be installed in that folder. Please choose another one.",
        "install": "Install",
        "cancel": "Cancel",
        "pick": "Where to install {app}",
    },
    "zh": {
        "where": "安装位置：",
        "change": "更改…",
        "note": "程序以及首次启动时下载的模型（最多 6 GB）都会放在这个磁盘上。\n磁盘 {drive} 的可用空间：{free} GB。",
        "no_room": "空间不足以安装程序（需要 {need} GB）。请选择其他文件夹。",
        "cannot": "{app} 无法安装到该文件夹。请选择其他文件夹。",
        "install": "安装",
        "cancel": "取消",
        "pick": "选择 {app} 的安装位置",
    },
    "es": {
        "where": "Instalar en:",
        "change": "Cambiar…",
        "note": "El programa y los modelos que descarga en el primer inicio (hasta 6 GB) se guardan en "
                "esta unidad.\nEspacio libre en la unidad {drive}: {free} GB.",
        "no_room": "No es suficiente para el programa ({need} GB). Elige otra carpeta.",
        "cannot": "{app} no se puede instalar en esa carpeta. Elige otra.",
        "install": "Instalar",
        "cancel": "Cancelar",
        "pick": "Dónde instalar {app}",
    },
    "fr": {
        "where": "Installer dans :",
        "change": "Modifier…",
        "note": "Le programme et les modèles téléchargés au premier démarrage (jusqu'à 6 Go) sont placés "
                "sur ce disque.\nEspace libre sur le disque {drive} : {free} Go.",
        "no_room": "C'est insuffisant pour le programme ({need} Go). Choisissez un autre dossier.",
        "cannot": "{app} ne peut pas être installé dans ce dossier. Choisissez-en un autre.",
        "install": "Installer",
        "cancel": "Annuler",
        "pick": "Où installer {app}",
    },
    "de": {
        "where": "Installieren in:",
        "change": "Ändern…",
        "note": "Das Programm und die Modelle, die es beim ersten Start herunterlädt (bis zu 6 GB), "
                "liegen auf diesem Laufwerk.\nFreier Speicher auf Laufwerk {drive}: {free} GB.",
        "no_room": "Das reicht nicht für das Programm ({need} GB). Bitte einen anderen Ordner wählen.",
        "cannot": "{app} kann in diesem Ordner nicht installiert werden. Bitte einen anderen wählen.",
        "install": "Installieren",
        "cancel": "Abbrechen",
        "pick": "Wo soll {app} installiert werden?",
    },
    "pt": {
        "where": "Instalar em:",
        "change": "Alterar…",
        "note": "O programa e os modelos baixados na primeira vez (até 6 GB) ficam nesta unidade.\n"
                "Espaço livre na unidade {drive}: {free} GB.",
        "no_room": "Não é suficiente para o programa ({need} GB). Escolha outra pasta.",
        "cannot": "O {app} não pode ser instalado nessa pasta. Escolha outra.",
        "install": "Instalar",
        "cancel": "Cancelar",
        "pick": "Onde instalar o {app}",
    },
    "ru": {
        "where": "Установить в:",
        "change": "Изменить…",
        "note": "Программа и модели, которые она скачивает при первом запуске (до 6 ГБ), хранятся на "
                "этом диске.\nСвободно на диске {drive}: {free} ГБ.",
        "no_room": "Этого не хватит для программы ({need} ГБ). Выберите другую папку.",
        "cannot": "{app} нельзя установить в эту папку. Выберите другую.",
        "install": "Установить",
        "cancel": "Отмена",
        "pick": "Куда установить {app}",
    },
    "ja": {
        "where": "インストール先：",
        "change": "変更…",
        "note": "プログラムと、初回起動時にダウンロードされるモデル（最大 6 GB）はこのドライブに"
                "保存されます。\nドライブ {drive} の空き容量：{free} GB",
        "no_room": "プログラム（{need} GB）には足りません。別のフォルダーを選んでください。",
        "cannot": "このフォルダーには {app} をインストールできません。別のフォルダーを選んでください。",
        "install": "インストール",
        "cancel": "キャンセル",
        "pick": "{app} のインストール先",
    },
    "ko": {
        "where": "설치 위치:",
        "change": "변경…",
        "note": "프로그램과 처음 실행할 때 내려받는 모델(최대 6 GB)이 이 드라이브에 저장됩니다.\n"
                "{drive} 드라이브의 남은 공간: {free} GB",
        "no_room": "프로그램({need} GB)을 설치하기에 부족합니다. 다른 폴더를 선택하세요.",
        "cannot": "이 폴더에는 {app}를 설치할 수 없습니다. 다른 폴더를 선택하세요.",
        "install": "설치",
        "cancel": "취소",
        "pick": "{app} 설치 위치",
    },
    "it": {
        "where": "Installa in:",
        "change": "Cambia…",
        "note": "Il programma e i modelli scaricati al primo avvio (fino a 6 GB) vengono salvati su "
                "questa unità.\nSpazio libero sull'unità {drive}: {free} GB.",
        "no_room": "Non basta per il programma ({need} GB). Scegli un'altra cartella.",
        "cannot": "{app} non può essere installato in questa cartella. Scegline un'altra.",
        "install": "Installa",
        "cancel": "Annulla",
        "pick": "Dove installare {app}",
    },
    "tr": {
        "where": "Kurulum yeri:",
        "change": "Değiştir…",
        "note": "Program ve ilk açılışta indirdiği modeller (en fazla 6 GB) bu sürücüde tutulur.\n"
                "{drive} sürücüsündeki boş alan: {free} GB.",
        "no_room": "Bu, program için yeterli değil ({need} GB). Lütfen başka bir klasör seçin.",
        "cannot": "{app} bu klasöre kurulamıyor. Lütfen başka bir klasör seçin.",
        "install": "Kur",
        "cancel": "İptal",
        "pick": "{app} nereye kurulsun?",
    },
    "pl": {
        "where": "Zainstaluj w:",
        "change": "Zmień…",
        "note": "Program i modele pobierane przy pierwszym uruchomieniu (do 6 GB) są przechowywane na "
                "tym dysku.\nWolne miejsce na dysku {drive}: {free} GB.",
        "no_room": "To za mało na program ({need} GB). Wybierz inny folder.",
        "cannot": "{app} nie można zainstalować w tym folderze. Wybierz inny.",
        "install": "Zainstaluj",
        "cancel": "Anuluj",
        "pick": "Gdzie zainstalować {app}",
    },
}
for _code, _more in WHERE.items():
    TEXT[_code].update(_more)


def texts(code=None):
    """The installer's texts in Windows' display language (or in `code`, for the checks)."""
    if code is None:
        try:
            name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "en_US")
        except Exception:  # noqa: BLE001
            name = "en_US"
        code = name.split("_")[0]
    chosen = TEXT.get(code, TEXT["en"])
    return {key: text.replace("{app}", APP) for key, text in chosen.items()}


# ---- where to install ----------------------------------------------------------------------
# Without a choice: the program in %LOCALAPPDATA%\Programs\<AppId>, as always, and the app keeps
# its downloads with its settings. With one, the app gets a folder of its own in the picked
# place (the "base"), holding the program in "program" and, next to it, the downloads: so a
# person whose Windows drive is full answers one question, once. An update finds the program
# through Windows' "Installed apps" entry and goes where it is.
PROGRAM = "program"
SETTINGS_VERSION = 2   # config.DEFAULTS["config_version"]; check_logic.py compares the two


def _norm(path):
    return os.path.abspath(os.path.normpath(path))


def _same(a, b):
    return os.path.normcase(_norm(a)) == os.path.normcase(_norm(b))


def default_target():
    return os.path.join(os.environ["LOCALAPPDATA"], "Programs", FOLDER)


def base_for(picked):
    """The app's folder for a drive or folder the person picked ("" = the usual place)."""
    usual = default_target()
    if not picked:
        return usual
    picked = _norm(picked)
    if _same(picked, usual) or _same(picked, os.path.dirname(usual)):
        return usual
    return picked if os.path.basename(picked).lower() == FOLDER.lower() else os.path.join(picked, FOLDER)


def target_of(base):
    """Where the program itself goes."""
    return base if _same(base, default_target()) else os.path.join(base, PROGRAM)


def downloads_of(base):
    """The app's `storage_dir` setting that goes with an install: "" = with the settings."""
    return "" if _same(base, default_target()) else base


def base_of(target):
    """The app's folder of a program folder, None when it is not laid out as this installer does."""
    if _same(target, default_target()):
        return default_target()
    parent = os.path.dirname(_norm(target))
    if os.path.basename(_norm(target)).lower() == PROGRAM and os.path.basename(parent).lower() == FOLDER.lower():
        return parent
    return None


def installed_base(key=UNINSTALL_KEY):
    """Where a copy is installed now, from Windows' "Installed apps" entry; None when there is
    none or the program is no longer there."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as entry:
            target = winreg.QueryValueEx(entry, "InstallLocation")[0]
    except OSError:
        return None
    if not target or not os.path.isfile(os.path.join(target, EXE)):
        return None
    return base_of(target)


def _existing(path):
    """The nearest folder above `path` that exists (None when a file is in the way)."""
    path = _norm(path)
    while not os.path.exists(path):
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent
    return path if os.path.isdir(path) else None


def drive_free(base):
    """Free bytes on the drive of `base`."""
    return shutil.disk_usage(_existing(base)).free


def free_for(base):
    """Room there is for the program: what is free, plus what an earlier copy there takes up
    (it is replaced)."""
    target = target_of(base)
    earlier = 0
    if os.path.isfile(os.path.join(target, EXE)):
        earlier = sum(os.path.getsize(os.path.join(folder, name))
                      for folder, _dirs, names in os.walk(target) for name in names)
    return drive_free(base) + earlier


def refusal(base, need=0):
    """"" when the program can be installed in `base`, else why not: "cannot" (no folder can be
    made there, or the program's folder holds something that is not this program) or "room"
    (fewer than `need` bytes). Leaves nothing behind."""
    target = target_of(base)
    try:
        if (not _same(base, default_target()) and os.path.isdir(target) and os.listdir(target)
                and not os.path.isfile(os.path.join(target, EXE))):
            return "cannot"
        above = _existing(target)
        if above is None:
            return "cannot"
        os.rmdir(tempfile.mkdtemp(prefix=FOLDER + "-", dir=above))
        if need and free_for(base) < need:
            return "room"
    except (OSError, ValueError):
        return "cannot"
    return ""


def settings_file():
    """The app's settings file. As the app itself does at its first start, the settings folder
    of the app's old name is taken over first when there is no new one."""
    roaming = os.environ["APPDATA"]
    new, old = os.path.join(roaming, FOLDER), os.path.join(roaming, OLD_APP_ID)
    if not os.path.exists(new) and os.path.isdir(old):
        try:
            os.rename(old, new)
        except OSError:
            pass
    return os.path.join(new, "config.json")


def place_downloads(settings, old_base, new_base):
    """Tell the app where its downloads belong after the program moved from `old_base` to
    `new_base`: they follow the program (the old place stays one the app looks in and empties).
    A place the person chose for them inside the app is never changed, and neither are
    settings that cannot be read."""
    old, new = downloads_of(old_base), downloads_of(new_base)
    if (not old and not new) or (old and new and _same(old, new)):
        return
    try:
        with open(settings, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return
    except FileNotFoundError:
        data = {"config_version": SETTINGS_VERSION}   # without it the app takes them for very old ones
    except (OSError, ValueError):
        return
    current = data.get("storage_dir") or ""
    if (current and not old) or (old and not current) or (current and old and not _same(current, old)):
        return   # the person's own choice
    data["storage_dir"] = new
    if old:
        left = [p for p in data.get("storage_left") or [] if isinstance(p, str)]
        data["storage_left"] = left + [old] if not any(_same(old, p) for p in left) else left
    os.makedirs(os.path.dirname(settings), exist_ok=True)
    with open(settings + ".new", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
    os.replace(settings + ".new", settings)


def resource(name):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name)


# Windows' own tools, by full path: a file of the same name sitting next to the downloaded
# installer (in Downloads, say) must never be run instead.
SYSTEM32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
TASKKILL = os.path.join(SYSTEM32, "taskkill.exe")
POWERSHELL = os.path.join(SYSTEM32, "WindowsPowerShell", "v1.0", "powershell.exe")


def powershell(script):
    # A plain command, no script file, so no execution-policy switch is needed (and asking to
    # bypass that policy is exactly what antivirus programs look for in an installer).
    subprocess.run([POWERSHELL, "-NoProfile", "-NonInteractive", "-Command", script],
                   creationflags=NO_WINDOW, check=False)


def quoted(text):
    """A PowerShell single-quoted string, safe for any path (a user name such as O'Brien included)."""
    return "'" + str(text).replace("'", "''") + "'"


def stop_running(exe_name):
    subprocess.run([TASKKILL, "/IM", exe_name, "/F"], creationflags=NO_WINDOW, capture_output=True, check=False)


def remove_old_name():
    """Take away a copy installed under the app's previous name (up to 0.3.1).

    Only the program, its shortcuts and its "Installed apps" entry go. The settings and
    downloaded models stay: the app moves them to the new name the first time it starts.
    A shortcut that points anywhere other than the old installed program is left alone.
    """
    programs = os.path.join(os.environ["LOCALAPPDATA"], "Programs")
    old_folder = os.path.join(programs, OLD_APP_ID)
    stop_running(OLD_APP_ID + ".exe")
    start_menu = os.path.join(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs", OLD_APP_NAME + ".lnk")
    powershell(
        "$s = New-Object -ComObject WScript.Shell; "
        f"$old = {quoted(old_folder + os.sep)}; "
        f"foreach ($p in @({quoted(start_menu)}, "
        f"(Join-Path ([Environment]::GetFolderPath('Desktop')) {quoted(OLD_APP_NAME + '.lnk')}))) "
        "{ if ((Test-Path -LiteralPath $p) -and $s.CreateShortcut($p).TargetPath.StartsWith($old, "
        "[StringComparison]::OrdinalIgnoreCase)) { Remove-Item -LiteralPath $p } }")
    if os.path.isdir(old_folder):
        shutil.rmtree(old_folder, ignore_errors=True)
    try:
        os.remove(os.path.join(programs, OLD_APP_ID + "-uninstall.cmd"))
    except OSError:
        pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER,
                         "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + OLD_APP_ID)
    except OSError:
        pass


def remove_downloads_line():
    """The uninstaller's line for models kept on another drive (setting `storage_dir`, and
    `storage_left` for a folder they were still being moved out of).

    The folders are read from the settings when the uninstaller runs. Only a folder named after
    the app is touched, in it only the two folders that are downloads, and the folder itself
    goes only when nothing else is in it: whatever the settings file says, nothing of the
    person's own can be removed. It must run before the settings are deleted."""
    script = (
        f"try {{ $c = Get-Content -LiteralPath (Join-Path $env:APPDATA '{FOLDER}\\config.json') -Raw "
        "-Encoding UTF8 | ConvertFrom-Json; "
        "foreach ($d in @($c.storage_dir) + @($c.storage_left)) { "
        f"if ($d -and (Split-Path $d -Leaf) -eq '{FOLDER}') {{ "
        "foreach ($n in 'models', 'nvidia') { Remove-Item -LiteralPath (Join-Path $d $n) -Recurse -Force "
        "-ErrorAction SilentlyContinue }; "
        "if (-not (Get-ChildItem -LiteralPath $d -Force -ErrorAction SilentlyContinue)) { "
        "Remove-Item -LiteralPath $d -Force -ErrorAction SilentlyContinue } } } } catch {}; exit 0")
    return ("\"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\" -NoProfile "
            f"-NonInteractive -Command \"{script}\"")


def remove_program_line(key=UNINSTALL_KEY):
    """The uninstaller's line for a program installed somewhere else than the usual place.

    Where it is, is read from Windows' "Installed apps" entry when the uninstaller runs (a path
    on another drive may hold letters this plain-text script could not). Only a folder with the
    program in it is removed, and the app's folder around it only when it is then empty."""
    script = (
        f"try {{ $p = (Get-ItemProperty -LiteralPath 'HKCU:\\{key}').InstallLocation; "
        f"if ($p -and (Test-Path -LiteralPath (Join-Path $p '{EXE}'))) {{ "
        "Remove-Item -LiteralPath $p -Recurse -Force -ErrorAction SilentlyContinue; "
        "$b = Split-Path $p -Parent; "
        f"if ((Split-Path $p -Leaf) -eq '{PROGRAM}' -and (Split-Path $b -Leaf) -eq '{FOLDER}' -and "
        "-not (Test-Path -LiteralPath $p) -and "
        "-not (Get-ChildItem -LiteralPath $b -Force -ErrorAction SilentlyContinue)) { "
        "Remove-Item -LiteralPath $b -Force -ErrorAction SilentlyContinue } } } catch {}; exit 0")
    return ("\"%SystemRoot%\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\" -NoProfile "
            f"-NonInteractive -Command \"{script}\"")


def uninstall_script():
    """What the uninstaller runs. It names the folders through Windows' own variables instead of
    spelling them out, so it also works when the user name has letters this plain-text script
    could not hold (é, ü, 山)."""
    tools = "%SystemRoot%\\System32"
    return ("@echo off\r\n"
            f"\"{tools}\\taskkill.exe\" /IM {EXE} /F >nul 2>&1\r\n"
            f"{remove_program_line()} >nul 2>&1\r\n"
            f"rmdir /s /q \"%LOCALAPPDATA%\\Programs\\{FOLDER}\" >nul 2>&1\r\n"
            f"{remove_downloads_line()} >nul 2>&1\r\n"
            f"rmdir /s /q \"%APPDATA%\\{FOLDER}\"\r\n"
            f"del \"%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\{APP}.lnk\" >nul 2>&1\r\n"
            f"\"{tools}\\WindowsPowerShell\\v1.0\\powershell.exe\" -NoProfile -Command "
            f"\"Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) "
            f"'{APP}.lnk') -ErrorAction SilentlyContinue\"\r\n"
            f"\"{tools}\\reg.exe\" delete \"HKCU\\{UNINSTALL_KEY}\" /f >nul 2>&1\r\n"
            "(goto) 2>nul & del \"%~f0\"\r\n")


def unpacked_size():
    """Bytes the program takes up once installed."""
    with zipfile.ZipFile(resource(FOLDER + ".zip")) as z:
        return sum(m.file_size for m in z.infolist())


def remove_program(base):
    """Take away a copy installed in another place than the one being installed to: the folder
    with the program in it, and the app's folder around it when nothing else is in there (the
    downloads stay until the app has moved them)."""
    target = target_of(base)
    if os.path.isfile(os.path.join(target, EXE)):
        shutil.rmtree(target, ignore_errors=True)
    if not _same(base, default_target()):
        try:
            os.rmdir(base)
        except OSError:
            pass


def install(target, on_progress, earlier=None):
    """Install into `target`. `earlier` is the app's folder of a copy installed somewhere else."""
    remove_old_name()
    # Close a running copy so its files can be replaced.
    stop_running(EXE)
    if earlier:
        remove_program(earlier)
    if os.path.isdir(target):
        shutil.rmtree(target, ignore_errors=True)
    os.makedirs(target, exist_ok=True)
    root = os.path.abspath(target)
    with zipfile.ZipFile(resource(FOLDER + ".zip")) as z:
        members = z.infolist()
        total = sum(m.file_size for m in members) or 1
        done = 0
        for m in members:
            # The archive holds one top-level folder named after the app: strip it.
            rel = m.filename.replace("\\", "/").split("/", 1)[1] if "/" in m.filename.replace("\\", "/") else ""
            if not rel:
                continue
            dest = os.path.abspath(os.path.join(root, *rel.split("/")))
            if not dest.startswith(root + os.sep):
                raise ValueError(f"unexpected file name in the installer: {m.filename!r}")
            if m.is_dir():
                os.makedirs(dest, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(m) as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
            done += m.file_size
            on_progress(100 * done / total)

    exe = os.path.join(target, EXE)
    start_menu = os.path.join(os.environ["APPDATA"], r"Microsoft\Windows\Start Menu\Programs", APP + ".lnk")
    powershell(
        "$s = New-Object -ComObject WScript.Shell; "
        f"foreach ($p in @({quoted(start_menu)}, "
        f"(Join-Path ([Environment]::GetFolderPath('Desktop')) {quoted(APP + '.lnk')}))) "
        f"{{ $l = $s.CreateShortcut($p); $l.TargetPath = {quoted(exe)}; "
        f"$l.WorkingDirectory = {quoted(target)}; $l.Save() }}")

    # Uninstaller: a small script outside the program folder, so it can delete that folder.
    # Always in the same place, wherever the program is.
    uninstaller = os.path.join(os.path.dirname(default_target()), FOLDER + "-uninstall.cmd")
    os.makedirs(os.path.dirname(uninstaller), exist_ok=True)
    with open(uninstaller, "w", encoding="ascii") as f:
        f.write(uninstall_script())
    size_kb = sum(os.path.getsize(os.path.join(root, name))
                  for root, _dirs, names in os.walk(target) for name in names) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in (("DisplayName", APP), ("DisplayVersion", VERSION), ("Publisher", PUBLISHER),
                            ("DisplayIcon", exe), ("InstallLocation", target),
                            ("UninstallString", f'cmd /c "{uninstaller}"')):
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name, value in (("EstimatedSize", int(size_kb)), ("NoModify", 1), ("NoRepair", 1)):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)
    return exe


def gb(size):
    return f"{size / (1 << 30):.1f}"


def why_not(t, base, need):
    """The sentence for a folder the program cannot go in, "" when it can."""
    why = refusal(base, need)
    return t["no_room"].format(need=gb(need)) if why == "room" else t["cannot"] if why else ""


class Ask:
    """The installer's one question: install, and where? `result` is the app's folder that was
    agreed to, None when the person said no. `pick(start)` asks for a folder (Windows' own
    window; the checks put their own in)."""
    WIDTH = 430

    def __init__(self, root, t, base, need, pick=None):
        self.root, self.t, self.need, self.result = root, t, need, None
        self.pick = pick or (lambda start: filedialog.askdirectory(parent=root, title=t["pick"],
                                                                 initialdir=start, mustexist=True))
        self.frame = frame = ttk.Frame(root, padding=(22, 18, 22, 16))
        frame.pack()
        ttk.Label(frame, text=t["ask"], wraplength=self.WIDTH, justify="left").pack(anchor="w")
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=(16, 2))
        ttk.Label(row, text=t["where"]).pack(side="left")
        self.change = ttk.Button(row, text=t["change"], command=self.choose)
        self.change.pack(side="right")
        self.path = ttk.Label(frame, wraplength=self.WIDTH, justify="left")
        self.path.pack(anchor="w")
        self.note = ttk.Label(frame, wraplength=self.WIDTH, justify="left", foreground="#5a5a5a")
        self.note.pack(anchor="w", pady=(8, 0))
        self.warning = ttk.Label(frame, wraplength=self.WIDTH, justify="left", foreground="#b3261e")
        self.buttons = buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(12, 0))
        self.cancel = ttk.Button(buttons, text=t["cancel"], command=self.no)
        self.cancel.pack(side="right")
        self.install = ttk.Button(buttons, text=t["install"], command=self.yes, default="active")
        self.install.pack(side="right", padx=(0, 8))
        root.protocol("WM_DELETE_WINDOW", self.no)
        root.bind("<Return>", lambda _event: self.yes())
        root.bind("<Escape>", lambda _event: self.no())
        self.show(base)

    def show(self, base):
        self.base = base
        self.path.configure(text=base)
        try:
            free = gb(drive_free(base))
        except (OSError, TypeError):
            free = "?"
        drive = os.path.splitdrive(_norm(base))[0].rstrip(":")
        self.note.configure(text=self.t["note"].format(drive=drive, free=free))
        problem = why_not(self.t, base, self.need)
        self.warning.configure(text=problem)
        if problem:   # the line takes no room while there is nothing to say
            self.warning.pack(anchor="w", pady=(6, 0), before=self.buttons)
        else:
            self.warning.pack_forget()
        self.install.configure(state="disabled" if problem else "normal")

    def choose(self):
        start = _existing(self.base) or os.path.dirname(default_target())
        picked = self.pick(start)
        if picked:
            self.show(base_for(picked))

    def yes(self):
        if str(self.install.cget("state")) != "disabled":
            self.result = self.base
            self.root.quit()

    def no(self):
        self.result = None
        self.root.quit()


def centre(root):
    root.update_idletasks()
    root.geometry(f"+{(root.winfo_screenwidth() - root.winfo_reqwidth()) // 2}+"
                  f"{(root.winfo_screenheight() - root.winfo_reqheight()) // 2}")


def main():
    t = texts()
    silent = "/silent" in sys.argv
    asked_for = next((arg[5:].strip('"') for arg in sys.argv[1:] if arg.lower().startswith("/dir=")), "")
    earlier = installed_base()
    # An update goes where the app is; a first install to the usual place unless told otherwise.
    base = base_for(asked_for) if asked_for else earlier or default_target()
    need = unpacked_size() + (50 << 20)
    root = tk.Tk()
    root.withdraw()
    root.title(APP)
    root.resizable(False, False)
    if not silent:
        ask = Ask(root, t, base, need)
        centre(root)
        root.deiconify()
        root.mainloop()
        if ask.result is None:
            return 0
        base = ask.result
        ask.frame.destroy()
        root.unbind("<Return>")
        root.unbind("<Escape>")
    else:
        problem = why_not(t, base, need)
        if problem:
            messagebox.showerror(APP, t["failed"].format(problem))
            return 1
    target = target_of(base)
    root.protocol("WM_DELETE_WINDOW", lambda: None)   # no closing half-way through
    ttk.Label(root, text=t["installing"], padding=(24, 18, 24, 8)).pack()
    bar = ttk.Progressbar(root, length=360, maximum=100)
    bar.pack(padx=24, pady=(0, 22))
    centre(root)
    root.deiconify()
    result = {}

    def work():
        try:
            was = earlier or default_target()
            moved = not _same(was, base)
            result["exe"] = install(target, lambda pct: bar.after(0, bar.configure, {"value": pct}),
                                    earlier if moved else None)
            if moved:   # otherwise nothing of the settings is looked at, as before
                place_downloads(settings_file(), was, base)
        except Exception as e:  # noqa: BLE001
            result["error"] = e
        root.after(0, root.quit)

    threading.Thread(target=work, daemon=True).start()
    root.mainloop()
    root.withdraw()
    if "error" in result:
        messagebox.showerror(APP, t["failed"].format(result["error"]))
        return 1
    if not silent:
        messagebox.showinfo(APP, t["done"])
    if "/nolaunch" not in sys.argv:
        subprocess.Popen([result["exe"]], cwd=target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
