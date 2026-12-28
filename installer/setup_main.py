"""The installer (built into <AppId>Setup.exe by build.bat).

Installs for the current user only, so it never asks for administrator rights:
  program   -> %LOCALAPPDATA%\\Programs\\<AppId>
  shortcuts -> Start menu and desktop
  uninstall -> listed in Windows "Installed apps"
The name and version come from dtx/appinfo.py.
"""
import ctypes
import locale
import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
import winreg
import zipfile
from tkinter import messagebox, ttk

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


def texts():
    try:
        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "en_US")
    except Exception:  # noqa: BLE001
        name = "en_US"
    chosen = TEXT.get(name.split("_")[0], TEXT["en"])
    return {key: text.replace("{app}", APP) for key, text in chosen.items()}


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


def uninstall_script():
    """What the uninstaller runs. It names the folders through Windows' own variables instead of
    spelling them out, so it also works when the user name has letters this plain-text script
    could not hold (é, ü, 山)."""
    tools = "%SystemRoot%\\System32"
    return ("@echo off\r\n"
            f"\"{tools}\\taskkill.exe\" /IM {EXE} /F >nul 2>&1\r\n"
            f"rmdir /s /q \"%LOCALAPPDATA%\\Programs\\{FOLDER}\"\r\n"
            f"{remove_downloads_line()} >nul 2>&1\r\n"
            f"rmdir /s /q \"%APPDATA%\\{FOLDER}\"\r\n"
            f"del \"%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\{APP}.lnk\" >nul 2>&1\r\n"
            f"\"{tools}\\WindowsPowerShell\\v1.0\\powershell.exe\" -NoProfile -Command "
            f"\"Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) "
            f"'{APP}.lnk') -ErrorAction SilentlyContinue\"\r\n"
            f"\"{tools}\\reg.exe\" delete \"HKCU\\{UNINSTALL_KEY}\" /f >nul 2>&1\r\n"
            "(goto) 2>nul & del \"%~f0\"\r\n")


def install(target, on_progress):
    remove_old_name()
    # Close a running copy so its files can be replaced.
    stop_running(EXE)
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
    uninstaller = os.path.join(os.path.dirname(target), FOLDER + "-uninstall.cmd")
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


def main():
    t = texts()
    silent = "/silent" in sys.argv
    target = os.path.join(os.environ["LOCALAPPDATA"], "Programs", FOLDER)
    root = tk.Tk()
    root.withdraw()
    if not silent and not messagebox.askokcancel(APP, t["ask"]):
        return 0
    root.deiconify()
    root.title(APP)
    root.resizable(False, False)
    ttk.Label(root, text=t["installing"], padding=(24, 18, 24, 8)).pack()
    bar = ttk.Progressbar(root, length=360, maximum=100)
    bar.pack(padx=24, pady=(0, 22))
    root.update_idletasks()
    root.geometry(f"+{(root.winfo_screenwidth() - root.winfo_width()) // 2}+"
                  f"{(root.winfo_screenheight() - root.winfo_height()) // 2}")
    result = {}

    def work():
        try:
            result["exe"] = install(target, lambda pct: bar.after(0, bar.configure, {"value": pct}))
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
