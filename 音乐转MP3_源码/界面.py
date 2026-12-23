# -*- coding: utf-8 -*-
"""音乐转 MP3 界面。"""
import ctypes
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)

from ncm2mp3 import convert, OUT_DIR

ACCENT = "#2A9D8F"
ACCENT_HOVER = "#23887C"
BG = "#F3F5F9"
CARD = "#FFFFFF"
TEXT = "#1F2937"
SUB = "#6B7280"
MUTED = "#9CA3AF"
BORDER = "#E5E9F0"
CHIP_BG = "#E9F5F3"
ROW_BG = "#F8FAFC"

FILE_TYPES = [("音乐文件", "*.ncm *.mflac *.flac *.wav *.m4a *.mp3 *.ape *.ogg"),
              ("所有文件", "*.*")]


class DnDCTk(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self, *args, **kwargs):
        ctk.CTk.__init__(self, *args, **kwargs)
        self.TkdndVersion = TkinterDnD._require(self)


class Tooltip:
    def __init__(self, widget, text_fn):
        self.widget = widget
        self.text_fn = text_fn
        self.tip = None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")

    def show(self, event=None):
        if self.tip is not None:
            return
        text = self.text_fn()
        if not text:
            return
        x = self.widget.winfo_rootx() + 8
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry("+%d+%d" % (x, y))
        tk.Label(self.tip, text=text, bg="#333333", fg="#ffffff",
                 padx=8, pady=4, font=("Microsoft YaHei UI", 9),
                 wraplength=420, justify="left").pack()

    def hide(self, event=None):
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None


class App:
    def __init__(self, root):
        self.root = root
        self.files = []
        self.busy = False
        self.out_dir = OUT_DIR

        root.title("音乐转 MP3")
        root.geometry("560x625")
        root.configure(fg_color=BG)
        root.minsize(500, 600)

        ctk.set_appearance_mode("light")

        # 顶部：图标 + 标题
        header = ctk.CTkFrame(root, fg_color="transparent")
        header.pack(fill="x", padx=22, pady=(16, 2))

        icon_path = os.path.join(DIR, "app_icon.png")
        if os.path.exists(icon_path):
            try:
                from PIL import Image
                img = Image.open(icon_path)
                self._icon = ctk.CTkImage(light_image=img, dark_image=img, size=(40, 40))
                ctk.CTkLabel(header, text="", image=self._icon).pack(side="left")
            except Exception:
                pass

        titles = ctk.CTkFrame(header, fg_color="transparent")
        titles.pack(side="left", padx=(12, 0), fill="x", expand=True)
        ctk.CTkLabel(titles, text="音乐转 MP3", font=("Microsoft YaHei UI", 20, "bold"),
                     text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(titles, text="在线音乐转本地 MP3 · 320 kbps", font=("Microsoft YaHei UI", 11),
                     text_color=SUB).pack(anchor="w")

        # 主卡片：拖放区和文件列表合一
        self.card = ctk.CTkFrame(root, fg_color=CARD, corner_radius=16,
                                 border_width=1, border_color=BORDER, height=250)
        self.card.pack(fill="x", padx=22, pady=(12, 0))
        self.card.pack_propagate(False)

        top = ctk.CTkFrame(self.card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(8, 0))
        self.count_label = ctk.CTkLabel(top, text="待转换文件", font=("Microsoft YaHei UI", 11, "bold"),
                                        text_color=SUB)
        self.count_label.pack(side="left")
        ctk.CTkButton(top, text="清空", width=54, height=24, corner_radius=8,
                      fg_color="transparent", hover_color="#E9EDF3", text_color=SUB,
                      border_width=0, font=("Microsoft YaHei UI", 10),
                      command=self.clear).pack(side="right")

        self.listframe = ctk.CTkScrollableFrame(self.card, fg_color="transparent",
                                                scrollbar_fg_color=CARD,
                                                scrollbar_button_color="#DDE3EA",
                                                scrollbar_button_hover_color="#C4CED9")
        self.listframe.pack(fill="both", expand=True, padx=6, pady=(2, 6))

        # 输出目录
        out_row = ctk.CTkFrame(root, fg_color=CARD, corner_radius=12, height=42,
                               border_width=1, border_color=BORDER)
        out_row.pack(fill="x", padx=22, pady=(0, 10))
        out_row.pack_propagate(False)
        ctk.CTkLabel(out_row, text="保存到", font=("Microsoft YaHei UI", 10),
                     text_color=MUTED).pack(side="left", padx=(14, 8))
        self.dirlabel = ctk.CTkLabel(out_row, text="", font=("Microsoft YaHei UI", 10),
                                     text_color=TEXT, anchor="w")
        self.dirlabel.pack(side="left", padx=(0, 8))
        ctk.CTkButton(out_row, text="更改", width=56, height=26, corner_radius=8,
                      fg_color=CHIP_BG, hover_color="#D6ECE8", text_color=ACCENT,
                      border_width=0, font=("Microsoft YaHei UI", 10),
                      command=self.change_dir).pack(side="right", padx=8)
        self._dir_tooltip = Tooltip(self.dirlabel, lambda: self.out_dir)
        self._set_dir(self.out_dir)

        # 开始按钮
        self.btn = ctk.CTkButton(root, text="开始转换", height=42, corner_radius=12,
                                 fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                 font=("Microsoft YaHei UI", 14, "bold"),
                                 command=self.start)
        self.btn.pack(fill="x", padx=22, pady=(0, 10))

        # 进度条 + 状态
        self.progress = ctk.CTkProgressBar(root, height=8, corner_radius=4,
                                           fg_color="#E5E9F0", progress_color=ACCENT)
        self.progress.pack(fill="x", padx=22)
        self.progress.set(0)
        self.status = ctk.CTkLabel(root, text="就绪", font=("Microsoft YaHei UI", 10),
                                   text_color=SUB)
        self.status.pack(anchor="w", padx=24, pady=(4, 0))

        # 日志
        self.log = ctk.CTkTextbox(root, height=96, corner_radius=12,
                                  fg_color=CARD, border_width=1, border_color=BORDER,
                                  text_color="#374151", font=("Microsoft YaHei UI", 9))
        self.log.pack(fill="x", padx=22, pady=(4, 12))
        self.log.configure(state="disabled")

        self._refresh_files()

    # ---------- 文件列表 ----------
    def _register_dnd(self, widget):
        try:
            widget.drop_target_register(DND_FILES)
            widget.dnd_bind("<<Drop>>", self.on_drop)
        except Exception:
            pass
        for c in widget.winfo_children():
            self._register_dnd(c)

    def _refresh_files(self):
        for w in self.listframe.winfo_children():
            w.destroy()

        if not self.files:
            box = ctk.CTkFrame(self.listframe, fg_color="transparent")
            box.pack(expand=True, fill="both")
            ctk.CTkLabel(box, text="＋", font=("Microsoft YaHei UI", 26, "bold"),
                         text_color=ACCENT).pack(pady=(14, 0))
            ctk.CTkLabel(box, text="把音乐文件拖到这里", font=("Microsoft YaHei UI", 13, "bold"),
                         text_color=TEXT).pack(pady=(2, 2))
            ctk.CTkLabel(box, text="或点击这里选择文件", font=("Microsoft YaHei UI", 10),
                         text_color=SUB).pack()
            chips = ctk.CTkFrame(box, fg_color="transparent")
            chips.pack(pady=(10, 0))
            for t in ("NCM", "MFLAC", "FLAC", "WAV", "M4A"):
                ctk.CTkLabel(chips, text=t, font=("Microsoft YaHei UI", 9, "bold"),
                             fg_color=CHIP_BG, text_color=ACCENT, corner_radius=6,
                             padx=8, height=22).pack(side="left", padx=3)
            for c in [box, *box.winfo_children(), *chips.winfo_children()]:
                c.bind("<Button-1>", lambda e: self.choose())
            self.count_label.configure(text="待转换文件")
            try:
                self.listframe._scrollbar.grid_remove()
            except Exception:
                pass
            self._register_dnd(self.card)
            return
        try:
            self.listframe._scrollbar.grid()
        except Exception:
            pass

        self.count_label.configure(text="待转换文件 · %d" % len(self.files))
        for i, p in enumerate(self.files):
            row = ctk.CTkFrame(self.listframe, fg_color=ROW_BG, corner_radius=8, height=36)
            row.pack(fill="x", padx=6, pady=3)
            row.pack_propagate(False)
            ext = os.path.splitext(p)[1].lstrip(".").upper() or "?"
            ctk.CTkLabel(row, text=ext, width=52, height=22, corner_radius=6,
                         fg_color=CHIP_BG, text_color=ACCENT,
                         font=("Microsoft YaHei UI", 9, "bold")).pack(side="left", padx=(8, 10))
            ctk.CTkLabel(row, text=os.path.basename(p), font=("Microsoft YaHei UI", 10),
                         text_color=TEXT, anchor="w").pack(side="left", fill="x", expand=True)
            ctk.CTkButton(row, text="×", width=26, height=26, corner_radius=13,
                          fg_color="transparent", hover_color="#FEE2E2", text_color="#EF4444",
                          border_width=0, font=("Microsoft YaHei UI", 13),
                          command=lambda idx=i: self.remove_file(idx)).pack(side="right", padx=4)
        hint = ctk.CTkLabel(self.listframe, text="＋ 继续把文件拖到这里", font=("Microsoft YaHei UI", 10),
                            text_color=MUTED, cursor="hand2")
        hint.pack(pady=6)
        hint.bind("<Button-1>", lambda e: self.choose())
        self._register_dnd(self.card)
        self.root.update_idletasks()
        try:
            canvas = self.listframe._parent_canvas
            content_h = canvas.bbox("all")[3] if canvas.bbox("all") else 0
            if content_h <= canvas.winfo_height():
                self.listframe._scrollbar.grid_remove()
            else:
                self.listframe._scrollbar.grid()
        except Exception:
            pass

    def remove_file(self, idx):
        if self.busy or idx >= len(self.files):
            return
        self.files.pop(idx)
        self._refresh_files()

    def clear(self):
        if self.busy:
            return
        self.files = []
        self._refresh_files()
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        self.status.configure(text="就绪")
        self.progress.set(0)

    # ---------- 输入 ----------
    def on_drop(self, event):
        paths = self.root.tk.splitlist(event.data)
        self.add(paths)

    def choose(self):
        paths = filedialog.askopenfilenames(title="选择音乐文件", filetypes=FILE_TYPES)
        self.add(paths)

    def add(self, paths):
        if self.busy:
            return
        for p in paths:
            p = os.path.normpath(p)
            if os.path.isfile(p) and p not in self.files:
                self.files.append(p)
        if self.files:
            self._refresh_files()

    # ---------- 输出目录 ----------
    def _set_dir(self, d):
        shown = d if len(d) <= 34 else d[:16] + "…" + d[-15:]
        self.dirlabel.configure(text=shown)

    def change_dir(self):
        if self.busy:
            return
        d = filedialog.askdirectory(title="选择输出目录", initialdir=self.out_dir)
        if d:
            self.out_dir = d
            self._set_dir(d)

    # ---------- 日志 ----------
    def log_line(self, s):
        self.log.configure(state="normal")
        self.log.insert("end", s + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ---------- 转换 ----------
    def start(self):
        if self.busy:
            return
        if not self.files:
            messagebox.showinfo("提示", "先拖几个文件进来，或者点上面的框选文件。")
            return
        self.busy = True
        self.btn.configure(text="转换中…", state="disabled")
        self.progress.set(0)
        self.status.configure(text="正在转换…")
        files = list(self.files)
        out_dir = self.out_dir
        threading.Thread(target=self.worker, args=(files, out_dir), daemon=True).start()

    def worker(self, files, out_dir):
        ok = 0
        total = len(files)
        for i, p in enumerate(files):
            name = os.path.basename(p)
            self.root.after(0, self.log_line, "正在 " + name)
            success, _, err = convert(p, out_dir)
            if success:
                msg = "  ✓ " + name
            else:
                msg = "  ✗ 失败：" + name + ((" — " + err) if err else "")
            self.root.after(0, self.log_line, msg)
            ok += 1 if success else 0
            frac = (i + 1) / total
            self.root.after(0, lambda f=frac, c=i + 1: (
                self.progress.set(f),
                self.status.configure(text="正在转换… %d / %d" % (c, total)),
            ))
        self.root.after(0, self.finish, ok, total, out_dir)

    def finish(self, ok, total, out_dir):
        self.busy = False
        self.btn.configure(text="开始转换", state="normal")
        self.progress.set(1 if total else 0)
        self.status.configure(text="完成：成功 %d / 共 %d · 保存在 %s" % (ok, total, out_dir))
        self.log_line("")
        self.log_line("完成：成功 %d / 共 %d，保存在 %s" % (ok, total, out_dir))

def _apply_win_icons(root, ico_path):
    """按系统实际小图标/大图标尺寸各自加载，避免任务栏拉伸发糊。"""
    try:
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                 ctypes.c_int, ctypes.c_int, wintypes.UINT]
        u.LoadImageW.restype = wintypes.HANDLE
        u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.SendMessageW.restype = wintypes.LPARAM
        u.SetClassLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        u.SetClassLongPtrW.restype = ctypes.c_size_t

        root.update_idletasks()
        try:
            hwnd = int(root.wm_frame(), 16)
        except Exception:
            hwnd = root.winfo_id()
        sm_cx, sm_cy = u.GetSystemMetrics(49), u.GetSystemMetrics(50)
        bg_cx, bg_cy = u.GetSystemMetrics(11), u.GetSystemMetrics(12)
        hsmall = u.LoadImageW(None, ico_path, 1, sm_cx, sm_cy, 0x10)
        hbig = u.LoadImageW(None, ico_path, 1, bg_cx, bg_cy, 0x10)
        if hsmall:
            u.SendMessageW(hwnd, 0x0080, 0, hsmall)
            u.SetClassLongPtrW(hwnd, -34, hsmall)
        if hbig:
            u.SendMessageW(hwnd, 0x0080, 1, hbig)
            u.SetClassLongPtrW(hwnd, -14, hbig)
    except Exception:
        pass

def _selftest():
    """--selftest：生成测试音，验证 320k 转换和 mp3 直拷，结果写临时目录。"""
    import hashlib
    import math
    import shutil
    import struct
    import subprocess
    import tempfile
    import wave
    import ncm2mp3

    tmp = tempfile.mkdtemp(prefix="music_mp3_selftest_")
    lines = []
    ok = True
    try:
        src = os.path.join(tmp, "tone.wav")
        with wave.open(src, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(44100)
            frames = bytearray()
            for i in range(22050):
                v = int(12000 * math.sin(2 * math.pi * 440 * i / 44100))
                frames += struct.pack("<hh", v, v)
            w.writeframes(bytes(frames))
        out_dir = os.path.join(tmp, "out")
        good, mp3, err = convert(src, out_dir)
        lines.append("wav->mp3: %s %s" % (good, err))
        if not good or not os.path.exists(mp3) or os.path.getsize(mp3) < 1000:
            ok = False
        else:
            probe = subprocess.run(
                [ncm2mp3.FFMPEG, "-hide_banner", "-i", mp3],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                creationflags=ncm2mp3.CREATE_NO_WINDOW)
            bit = "320 kb/s" in probe.stderr
            lines.append("320 kb/s: %s" % bit)
            if not bit:
                ok = False
            good2, mp3_copy, err2 = convert(mp3, out_dir)
            same = False
            if good2 and os.path.exists(mp3_copy):
                with open(mp3, "rb") as f1, open(mp3_copy, "rb") as f2:
                    same = hashlib.sha256(f1.read()).digest() == hashlib.sha256(f2.read()).digest()
            lines.append("mp3 direct copy identical: %s %s" % (same, err2))
            if not same:
                ok = False
    except Exception as exc:
        ok = False
        lines.append("exception: %r" % (exc,))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    report = ("OK" if ok else "FAIL") + "\n" + "\n".join(lines) + "\n"
    path = os.path.join(tempfile.gettempdir(), "音乐转MP3_selftest.txt")
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(report)
    except OSError:
        pass
    try:
        sys.stdout.write(report)
    except Exception:
        pass
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(_selftest())
    files = [p for p in sys.argv[1:] if os.path.isfile(p)]
    if files:
        # 文件被拖到图标上：直接转，弹提示，不开界面
        try:
            import 直接转换
            直接转换.main()
        except Exception:
            pass
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kaelthr.MusicToMP3")
    except Exception:
        pass

    root = DnDCTk()
    try:
        root.iconbitmap(os.path.join(DIR, "app_icon.ico"))
    except Exception:
        pass
    App(root)
    root.after(30, lambda: _apply_win_icons(root, os.path.join(DIR, "app_icon.ico")))
    root.mainloop()


if __name__ == "__main__":
    main()








