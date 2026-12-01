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
VERSION = "0.3.0"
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
}


def texts():
    try:
        name = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), "en_US")
    except Exception:  # noqa: BLE001
        name = "en_US"
    return TEXT["zh" if name.startswith("zh") else "en"]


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
