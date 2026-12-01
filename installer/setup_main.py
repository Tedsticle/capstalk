"""Installer for Discord Translator (built into DiscordTranslatorSetup.exe by build.bat).

Installs for the current user only, so it never asks for administrator rights:
  program   -> %LOCALAPPDATA%\\Programs\\DiscordTranslator
  shortcuts -> Start menu and desktop
  uninstall -> listed in Windows "Installed apps"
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

APP = "Discord Translator"
VERSION = "0.3.1"
FOLDER = "DiscordTranslator"
EXE = "DiscordTranslator.exe"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\DiscordTranslator"
NO_WINDOW = 0x08000000

TEXT = {
    "en": {
        "ask": "Install Discord Translator on this computer?\n\nIt adds a Start menu entry and a desktop "
               "shortcut. No administrator rights are needed.",
        "installing": "Installing Discord Translator…",
        "done": "Discord Translator is installed.\n\nIt will open now. The first start downloads the speech "
                "models (1–4 GB), which can take a few minutes.",
        "failed": "Installation failed:\n\n{}",
    },
    "zh": {
        "ask": "要在这台电脑上安装 Discord 翻译器吗？\n\n会添加开始菜单项和桌面快捷方式，不需要管理员权限。",
        "installing": "正在安装 Discord 翻译器…",
        "done": "Discord 翻译器已安装。\n\n现在将打开程序。首次启动会下载语音模型（1–4 GB），可能需要几分钟。",
        "failed": "安装失败：\n\n{}",
    },
    "es": {
        "ask": "¿Instalar Discord Translator en este equipo?\n\nSe añadirá un acceso en el menú Inicio y otro en "
               "el escritorio. No hacen falta permisos de administrador.",
        "installing": "Instalando Discord Translator…",
        "done": "Discord Translator está instalado.\n\nSe abrirá ahora. El primer inicio descarga los modelos de "
                "voz (1–4 GB), lo que puede tardar unos minutos.",
        "failed": "La instalación ha fallado:\n\n{}",
    },
    "fr": {
        "ask": "Installer Discord Translator sur cet ordinateur ?\n\nUn raccourci sera ajouté au menu Démarrer et "
               "sur le bureau. Aucun droit d'administrateur n'est nécessaire.",
        "installing": "Installation de Discord Translator…",
        "done": "Discord Translator est installé.\n\nIl va s'ouvrir. Le premier démarrage télécharge les modèles "
                "vocaux (1 à 4 Go), ce qui peut prendre quelques minutes.",
        "failed": "L'installation a échoué :\n\n{}",
    },
    "de": {
        "ask": "Discord Translator auf diesem Computer installieren?\n\nEs werden Verknüpfungen im Startmenü und "
               "auf dem Desktop angelegt. Administratorrechte sind nicht nötig.",
        "installing": "Discord Translator wird installiert…",
        "done": "Discord Translator ist installiert.\n\nDas Programm wird jetzt geöffnet. Beim ersten Start werden "
                "die Sprachmodelle heruntergeladen (1–4 GB); das kann einige Minuten dauern.",
        "failed": "Die Installation ist fehlgeschlagen:\n\n{}",
    },
    "pt": {
        "ask": "Instalar o Discord Translator neste computador?\n\nSerão criados atalhos no menu Iniciar e na área "
               "de trabalho. Não é preciso ter direitos de administrador.",
        "installing": "Instalando o Discord Translator…",
        "done": "O Discord Translator foi instalado.\n\nEle será aberto agora. Na primeira vez, os modelos de voz "
                "(1–4 GB) são baixados, o que pode levar alguns minutos.",
        "failed": "A instalação falhou:\n\n{}",
    },
    "ru": {
        "ask": "Установить Discord Translator на этот компьютер?\n\nБудут добавлены ярлыки в меню «Пуск» и на "
               "рабочий стол. Права администратора не нужны.",
        "installing": "Установка Discord Translator…",
        "done": "Discord Translator установлен.\n\nСейчас программа откроется. При первом запуске скачиваются "
                "речевые модели (1–4 ГБ), это может занять несколько минут.",
        "failed": "Не удалось установить программу:\n\n{}",
    },
    "ja": {
        "ask": "このパソコンに Discord Translator をインストールしますか？\n\nスタートメニューとデスクトップに"
               "ショートカットが追加されます。管理者権限は必要ありません。",
        "installing": "Discord Translator をインストールしています…",
        "done": "Discord Translator をインストールしました。\n\nこのあとアプリが開きます。初回起動時に音声モデル"
                "（1～4 GB）をダウンロードするため、数分かかることがあります。",
        "failed": "インストールに失敗しました：\n\n{}",
    },
    "ko": {
        "ask": "이 컴퓨터에 Discord Translator를 설치할까요?\n\n시작 메뉴와 바탕 화면에 바로 가기가 추가됩니다. "
               "관리자 권한은 필요하지 않습니다.",
        "installing": "Discord Translator 설치 중…",
        "done": "Discord Translator가 설치되었습니다.\n\n이제 프로그램이 열립니다. 처음 실행할 때 음성 모델"
                "(1~4 GB)을 내려받으므로 몇 분 정도 걸릴 수 있습니다.",
        "failed": "설치하지 못했습니다:\n\n{}",
    },
    "it": {
        "ask": "Installare Discord Translator su questo computer?\n\nVerranno aggiunti un collegamento nel menu "
               "Start e uno sul desktop. Non servono diritti di amministratore.",
        "installing": "Installazione di Discord Translator…",
        "done": "Discord Translator è installato.\n\nOra si aprirà. Al primo avvio vengono scaricati i modelli "
                "vocali (1–4 GB): possono volerci alcuni minuti.",
        "failed": "Installazione non riuscita:\n\n{}",
    },
    "tr": {
        "ask": "Discord Translator bu bilgisayara kurulsun mu?\n\nBaşlat menüsüne ve masaüstüne kısayol eklenir. "
               "Yönetici izni gerekmez.",
        "installing": "Discord Translator kuruluyor…",
        "done": "Discord Translator kuruldu.\n\nŞimdi açılacak. İlk açılışta konuşma modelleri (1–4 GB) indirilir; "
                "bu birkaç dakika sürebilir.",
        "failed": "Kurulum başarısız oldu:\n\n{}",
    },
    "pl": {
        "ask": "Zainstalować Discord Translator na tym komputerze?\n\nZostaną dodane skróty w menu Start i na "
               "pulpicie. Uprawnienia administratora nie są potrzebne.",
        "installing": "Instalowanie Discord Translator…",
        "done": "Discord Translator został zainstalowany.\n\nProgram zaraz się otworzy. Przy pierwszym uruchomieniu "
                "pobierane są modele mowy (1–4 GB), co może potrwać kilka minut.",
        "failed": "Instalacja nie powiodła się:\n\n{}",
    },
}


def texts():
    try:
        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "en_US")
    except Exception:  # noqa: BLE001
        name = "en_US"
    return TEXT.get(name.split("_")[0], TEXT["en"])


def resource(name):
    return os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name)


def powershell(script):
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                   creationflags=NO_WINDOW, check=False)


def install(target, on_progress):
    # Close a running copy so its files can be replaced.
    subprocess.run(["taskkill", "/IM", EXE, "/F"], creationflags=NO_WINDOW, capture_output=True, check=False)
    if os.path.isdir(target):
        shutil.rmtree(target, ignore_errors=True)
    os.makedirs(target, exist_ok=True)
    with zipfile.ZipFile(resource("DiscordTranslator.zip")) as z:
        members = z.infolist()
        total = sum(m.file_size for m in members) or 1
        done = 0
        for m in members:
            # The archive holds one top-level "DiscordTranslator" folder: strip it.
            rel = m.filename.replace("\\", "/").split("/", 1)[1] if "/" in m.filename.replace("\\", "/") else ""
            if not rel:
                continue
            dest = os.path.join(target, *rel.split("/"))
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
        f"foreach ($p in @('{start_menu}', (Join-Path ([Environment]::GetFolderPath('Desktop')) '{APP}.lnk'))) "
        f"{{ $l = $s.CreateShortcut($p); $l.TargetPath = '{exe}'; $l.WorkingDirectory = '{target}'; $l.Save() }}")

    # Uninstaller: a small script outside the program folder, so it can delete that folder.
    uninstaller = os.path.join(os.path.dirname(target), "DiscordTranslator-uninstall.cmd")
    data = os.path.join(os.environ["APPDATA"], FOLDER)
    with open(uninstaller, "w", encoding="ascii", errors="replace") as f:
        f.write("@echo off\r\n"
                f"taskkill /IM {EXE} /F >nul 2>&1\r\n"
                f"rmdir /s /q \"{target}\"\r\n"
                f"rmdir /s /q \"{data}\"\r\n"
                f"del \"{start_menu}\" >nul 2>&1\r\n"
                f"powershell -NoProfile -Command \"Remove-Item (Join-Path ([Environment]::GetFolderPath('Desktop')) "
                f"'{APP}.lnk') -ErrorAction SilentlyContinue\"\r\n"
                f"reg delete \"HKCU\\{UNINSTALL_KEY}\" /f >nul 2>&1\r\n"
                "(goto) 2>nul & del \"%~f0\"\r\n")
    size_kb = sum(os.path.getsize(os.path.join(root, name))
                  for root, _dirs, names in os.walk(target) for name in names) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
        for name, value in (("DisplayName", APP), ("DisplayVersion", VERSION), ("Publisher", "Tedsticle"),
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
