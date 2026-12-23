# -*- coding: utf-8 -*-
"""音乐转MP3 安装/卸载器（单文件 exe）。"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import tkinter as tk
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image

PLUGIN_NAME = "音乐转MP3"
APP_VERSION = "1.1.2"
APP_ID = "音乐转MP3"
CREATE_NO_WINDOW = 0x08000000

TEST_MODE = os.environ.get("MUSIC_INSTALLER_TEST") == "1"
if os.environ.get("MUSIC_INSTALLER_META"):
    META_FILE = Path(os.environ["MUSIC_INSTALLER_META"])
else:
    META_FILE = Path(os.environ.get("APPDATA", os.path.expanduser("~"))) / APP_ID / "install.json"

DEFAULT_DIR = Path(os.environ.get("MUSIC_INSTALLER_DIR")
                   or r"D:\新建文件夹\程序猿\音乐转MP3\音乐转MP3_源码")
DESKTOP_LNK = Path(os.path.expanduser("~")) / "Desktop" / "音乐转MP3.lnk"

APP_EXE = "音乐转MP3.exe"
README = "使用说明.txt"
PROGRAM_FILES = [APP_EXE]  # 卸载保留 使用说明.txt（安装目录可能同时是源码目录）

BG = "#F3F5F9"
CARD = "#FFFFFF"
BORDER = "#E5E9F0"
TEXT = "#1F2937"
SUB = "#6B7280"
MUTED = "#9CA3AF"
ACCENT = "#2A9D8F"
ACCENT_HOVER = "#23887C"
CHIP_BG = "#E9F5F3"
CHIP_BORDER = "#BFE3DD"
ROW_BG = "#F8FAFC"
RED = "#DC2626"
RED_HOVER = "#B91C1C"
FONT = "Microsoft YaHei UI"


def resource_dir():
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def payload_dir():
    env = os.environ.get("MUSIC_INSTALLER_PAYLOAD")
    if env and Path(env).is_dir():
        return Path(env)
    return resource_dir() / "payload"


def _ps(script):
    cmd = ["powershell", "-NoProfile", "-Command", script]
    flags = CREATE_NO_WINDOW
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          creationflags=flags)


def _esc(text):
    return str(text).replace("'", "''")


def _shortcut(lnk, target, args, workdir, icon):
    script = f"""
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut('{_esc(lnk)}')
$s.TargetPath = '{_esc(target)}'
$s.Arguments = '{_esc(args)}'
$s.WorkingDirectory = '{_esc(workdir)}'
$s.IconLocation = '{_esc(icon)},0'
$s.Save()
"""
    r = _ps(script)
    if r.returncode != 0:
        raise RuntimeError("创建快捷方式失败: " + (r.stderr or r.stdout).strip()[:200])


def _load_meta():
    try:
        if not META_FILE.is_file():
            return None
        data = json.loads(META_FILE.read_text(encoding="utf-8"))
        d = Path(data.get("install_dir", ""))
        if str(d) and d.exists():
            return d
    except Exception:
        pass
    return None


def is_installed():
    d = _load_meta()
    return bool(d is not None and (d / APP_EXE).is_file())


def _copy_payload(dest):
    src = payload_dir()
    if not src.is_dir() or not (src / APP_EXE).is_file():
        raise FileNotFoundError("安装包内缺少程序文件: " + str(src))
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.is_file():
            shutil.copy2(item, dest / item.name)


def install_to(dest):
    dest = Path(dest)
    _copy_payload(dest)
    if not TEST_MODE:
        _shortcut(DESKTOP_LNK, dest / APP_EXE, "", dest, dest / APP_EXE)
    META_FILE.parent.mkdir(parents=True, exist_ok=True)
    META_FILE.write_text(json.dumps({"install_dir": str(dest)}, ensure_ascii=False, indent=2),
                         encoding="utf-8")
    return dest


def _remove_file(path):
    try:
        if Path(path).exists():
            Path(path).unlink()
    except Exception:
        pass


def uninstall():
    dest = _load_meta()
    if dest is not None and not TEST_MODE:
        _remove_file(DESKTOP_LNK)
    if dest is not None and dest.exists():
        for name in PROGRAM_FILES:
            _remove_file(dest / name)
        try:
            if not any(dest.iterdir()):
                dest.rmdir()
        except OSError:
            pass
    try:
        if META_FILE.exists():
            META_FILE.unlink()
    except Exception:
        pass
    return dest


def run_selftest():
    global META_FILE, TEST_MODE
    report = []
    ok = True
    tmp = Path(tempfile.mkdtemp(prefix="music_installer_selftest_"))
    old_meta, old_test = META_FILE, TEST_MODE
    try:
        dest = tmp / "Programs" / APP_ID
        meta = tmp / "meta" / "install.json"
        META_FILE, TEST_MODE = meta, True
        report.append("payload=" + str(payload_dir()))
        report.append("installed_before=%s" % is_installed())
        install_to(dest)
        readme_ok = False
        if (dest / README).is_file():
            readme_ok = ("版本：%s" % APP_VERSION) in (dest / README).read_text(encoding="utf-8-sig")
        checks = [
            ("installed_after", is_installed()),
            ("has_exe", (dest / APP_EXE).is_file()),
            ("has_readme", (dest / README).is_file()),
            ("readme_version", readme_ok),
        ]
        uninstall()
        checks += [
            ("uninstalled", not is_installed()),
            ("exe_gone", not (dest / APP_EXE).exists()),
            ("meta_gone", not meta.exists()),
        ]
        for name, value in checks:
            report.append("%s=%s" % (name, value))
            if not value:
                ok = False
    except Exception as exc:
        ok = False
        report.append("selftest_error=%s" % exc)
    finally:
        META_FILE, TEST_MODE = old_meta, old_test
        shutil.rmtree(tmp, ignore_errors=True)
    report.append("result=%s" % ("OK" if ok else "FAIL"))
    text = "\n".join(report) + "\n"
    out = Path(tempfile.gettempdir()) / "music_installer_selftest.txt"
    try:
        out.write_text(text, encoding="utf-8")
    except OSError:
        pass
    try:
        sys.stdout.write(text)
    except Exception:
        pass
    return ok


def enable_dpi_awareness():
    try:
        import ctypes
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
            return
        except Exception:
            pass
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
            return
        except Exception:
            pass
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    except Exception:
        pass


class InstallerApp:
    def __init__(self, root):
        self.root = root
        self.installed_dir = _load_meta()
        self.installed = bool(self.installed_dir and (self.installed_dir / APP_EXE).is_file())
        root.title(f"{PLUGIN_NAME} 安装器")
        root.geometry("760x600")
        root.minsize(720, 580)
        root.configure(fg_color=BG)
        try:
            root.iconbitmap(str(resource_dir() / "app_icon.ico"))
        except Exception:
            pass
        self.card = ctk.CTkFrame(root, fg_color=CARD, corner_radius=18,
                                 border_width=1, border_color=BORDER)
        self.card.pack(fill="both", expand=True, padx=28, pady=28)
        self.frame = ctk.CTkFrame(self.card, fg_color="transparent")
        self.frame.pack(fill="both", expand=True, padx=30, pady=24)
        self.show_main()

    def clear(self):
        for w in self.frame.winfo_children():
            w.destroy()

    def label(self, text, size=12, color=None, weight="normal", wrap=0):
        lbl = ctk.CTkLabel(self.frame, text=text, font=(FONT, size, weight),
                           text_color=color or TEXT, anchor="w", justify="left")
        if wrap:
            lbl.configure(wraplength=wrap)
        return lbl

    def header(self):
        head = ctk.CTkFrame(self.frame, fg_color="transparent")
        head.pack(fill="x")
        try:
            img = Image.open(resource_dir() / "app_icon.png")
            self._icon = ctk.CTkImage(light_image=img, dark_image=img, size=(56, 56))
            ctk.CTkLabel(head, text="", image=self._icon).pack(side="left")
        except Exception:
            pass
        ctk.CTkLabel(head, text="v" + APP_VERSION, font=(FONT, 11, "bold"),
                     text_color=ACCENT, fg_color=CHIP_BG, corner_radius=13,
                     width=72, height=26).pack(side="right", padx=(0, 4))
        titles = ctk.CTkFrame(head, fg_color="transparent")
        titles.pack(side="left", padx=(12, 0), fill="x", expand=True)
        ctk.CTkLabel(titles, text=PLUGIN_NAME, font=(FONT, 23, "bold"),
                     text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(titles, text="在线音乐转本地 MP3 · 安装 / 卸载", font=(FONT, 12),
                     text_color=SUB).pack(anchor="w")

    def action_row(self, specs):
        row = ctk.CTkFrame(self.frame, fg_color="transparent")
        row.pack(side="bottom", fill="x")
        for i, (text, command, color, hover, width) in enumerate(specs):
            ghost = color is None
            ctk.CTkButton(
                row, text=text, command=command, font=(FONT, 14 if i == 0 else 13, "bold" if i == 0 else "normal"),
                fg_color=BG if ghost else color, hover_color="#E5E9F0" if ghost else hover,
                text_color="#4B5563" if ghost else "#ffffff",
                border_width=1 if ghost else 0, border_color=BORDER,
                corner_radius=10, height=52, width=width).pack(side="left", padx=(18 if i else 0, 0))
        return row

    def browse(self):
        try:
            initial = str(Path(self.path_var.get().strip()).parent)
        except Exception:
            initial = str(Path.home())
        d = filedialog.askdirectory(initialdir=initial, title="选择安装位置")
        if d:
            self.path_var.set(d)

    def show_main(self):
        self.clear()
        self.header()
        if self.installed:
            self.label("已安装", 16, ACCENT, "bold").pack(anchor="w", pady=(26, 0))
            self.label(f"安装位置：{self.installed_dir}", 12, TEXT).pack(anchor="w", pady=(6, 14))
            self.label("再次运行本安装器将执行卸载。\n卸载会移除程序文件和桌面快捷方式；转换出的 MP3 与登录缓存会保留。",
                       12, SUB, wrap=620).pack(anchor="w")
            self.action_row([
                ("卸载 " + PLUGIN_NAME, self.show_confirm1, RED, RED_HOVER, 340),
                ("退出", self.root.destroy, None, None, 120),
            ])
            return
        self.label("安装位置", 12, SUB, "bold").pack(anchor="w", pady=(28, 8))
        row = ctk.CTkFrame(self.frame, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure(0, weight=1)
        self.path_var = tk.StringVar(value=str(DEFAULT_DIR))
        ctk.CTkEntry(row, textvariable=self.path_var, height=44, corner_radius=8,
                     fg_color=ROW_BG, border_color=BORDER, border_width=1,
                     text_color=TEXT, font=(FONT, 13)).grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(row, text="浏览…", width=96, height=44, corner_radius=8,
                      fg_color=CHIP_BG, hover_color="#D5EFEA", text_color=ACCENT,
                      border_width=1, border_color=CHIP_BORDER, font=(FONT, 13),
                      command=self.browse).grid(row=0, column=1, padx=(12, 0))
        self.label("安装后创建桌面快捷方式；再次运行安装器可卸载。", 12, SUB).pack(anchor="w", pady=(16, 2))
        self.label("转换出的 MP3 默认保存在「音乐\\音乐转MP3」，卸载不会删除。", 12, SUB).pack(anchor="w")
        steps = ctk.CTkFrame(self.frame, fg_color="transparent")
        steps.pack(anchor="w", pady=(32, 0))
        for i, s in enumerate(("1  选择位置", "2  安装", "3  开始使用")):
            if i:
                ctk.CTkLabel(steps, text="›", font=(FONT, 13, "bold"),
                             text_color=MUTED).pack(side="left", padx=14)
            ctk.CTkLabel(steps, text=s, font=(FONT, 12, "bold"),
                         text_color=ACCENT).pack(side="left")
        self.action_row([
            ("安装 " + PLUGIN_NAME, self.show_confirm1, ACCENT, ACCENT_HOVER, 360),
            ("退出", self.root.destroy, None, None, 120),
        ])

    def show_confirm1(self):
        self.clear()
        self.header()
        name = "卸载" if self.installed else "安装"
        self.label(f"确认{name}（第 1 次）", 19, TEXT, "bold").pack(anchor="w", pady=(26, 4))
        self.label("请点击下方按钮确认。", 12, SUB).pack(anchor="w", pady=(0, 18))
        if self.installed:
            text = (f"即将卸载「{PLUGIN_NAME}」。\n安装位置：{self.installed_dir}\n"
                    "将移除程序文件和桌面快捷方式；转换出的 MP3 不会删除。")
        else:
            text = (f"即将安装「{PLUGIN_NAME}」。\n安装位置：{self.path_var.get()}\n"
                    "将创建桌面快捷方式，转换出的 MP3 默认保存在「音乐\\音乐转MP3」。")
        self.label(text, 12, TEXT, wrap=620).pack(anchor="w")
        color, hover = (RED, RED_HOVER) if self.installed else (ACCENT, ACCENT_HOVER)
        self.action_row([
            (f"确认{name}（第 1 次）", self.show_confirm2, color, hover, 340),
            ("取消", self.root.destroy, None, None, 120),
        ])

    def show_confirm2(self):
        self.clear()
        self.header()
        name = "卸载" if self.installed else "安装"
        self.label(f"确认{name}（第 2 次）", 19, TEXT, "bold").pack(anchor="w", pady=(26, 4))
        self.label("这是最后一步确认，点击后立即执行且不能撤销。", 12, SUB).pack(anchor="w", pady=(0, 18))
        if self.installed:
            text = f"再确认一次：确定要卸载「{PLUGIN_NAME}」吗？转换出的 MP3 会保留。"
        else:
            text = f"再确认一次：现在开始安装「{PLUGIN_NAME}」吗？"
        self.label(text, 12, TEXT, wrap=620).pack(anchor="w")
        color, hover = (RED, RED_HOVER) if self.installed else (ACCENT, ACCENT_HOVER)
        self.action_row([
            (f"确认{name}（第 2 次）", self.perform, color, hover, 340),
            ("取消", self.root.destroy, None, None, 120),
        ])

    def perform(self):
        try:
            if self.installed:
                uninstall()
                self.show_result(True, f"已卸载「{PLUGIN_NAME}」。\n\n转换出的 MP3 没有被删除。")
            else:
                raw = self.path_var.get().strip()
                if not raw:
                    raise RuntimeError("请选择安装位置。")
                dest = install_to(Path(raw))
                self.show_result(True, f"已安装到：{dest}\n\n桌面快捷方式「音乐转MP3」已创建。")
        except Exception as exc:
            self.show_result(False, f"操作失败：{exc}\n\n" +
                             ("" if self.installed else "如果安装失败，请检查安装目录是否有写入权限。"))

    def show_result(self, ok, text):
        self.clear()
        self.header()
        self.label("完成" if ok else "失败", 19, "#15803D" if ok else RED, "bold").pack(anchor="w", pady=(26, 4))
        self.label(text, 12, TEXT, wrap=620).pack(anchor="w", pady=(8, 0))
        self.action_row([("关闭", self.root.destroy, None, None, 140)])


def main():
    if "--selftest" in sys.argv:
        sys.exit(0 if run_selftest() else 1)
    enable_dpi_awareness()
    ctk.set_appearance_mode("light")
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kaelthr.MusicToMP3.Installer")
    except Exception:
        pass
    root = ctk.CTk()
    InstallerApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        try:
            r = tk.Tk()
            r.withdraw()
            from tkinter import messagebox
            messagebox.showerror(PLUGIN_NAME, f"程序出错：{exc}", parent=r)
        except Exception:
            pass
        sys.exit(1)
