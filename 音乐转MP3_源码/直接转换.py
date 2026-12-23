# -*- coding: utf-8 -*-
"""拖文件到桌面图标：直接转换，成功后弹个小提示。"""
import os
import sys
import ctypes

import tkinter as tk
from tkinter import messagebox

DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, DIR)
from ncm2mp3 import convert, OUT_DIR

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass


def main():
    files = [p for p in sys.argv[1:] if os.path.isfile(p)]
    if not files:
        r = tk.Tk()
        r.withdraw()
        r.attributes("-topmost", True)
        messagebox.showinfo("音乐转 MP3", "把 ncm / mflac / flac / wav / m4a 文件拖到这个图标上。")
        return
    ok = 0
    fails = []
    for p in files:
        success, _, err = convert(p)
        ok += 1 if success else 0
        if not success:
            fails.append(os.path.basename(p) + (("（" + err + "）") if err else ""))
    r = tk.Tk()
    r.withdraw()
    r.attributes("-topmost", True)
    msg = "成功 %d / 共 %d\n保存在 %s" % (ok, len(files), OUT_DIR)
    if fails:
        msg += "\n失败：" + "、".join(fails)
    messagebox.showinfo("音乐转 MP3", msg)


if __name__ == "__main__":
    main()


