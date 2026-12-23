# -*- coding: utf-8 -*-
"""新版 QQ 音乐 .mflac (musicex) 解密：从本机登录的 QQ 音乐取 authst，调接口取 ekey，再解密。
需要：QQ 音乐 PC 客户端已登录并运行；Node.js 可用；本目录有 qmc.js（解密实现）。
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import re
import struct
import subprocess
import sys
import time
import urllib.request

if getattr(sys, "frozen", False):
    HERE = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "MusicToMP3")
os.makedirs(DATA_DIR, exist_ok=True)

QMC_JS = os.path.join(HERE, "qmc.js")
NODE = os.path.join(HERE, "node.exe")
if not os.path.exists(NODE):
    NODE = r"D:\Program Files\nodejs\node.exe"
if not os.path.exists(NODE):
    NODE = "node"


def _find_qqmusic():
    cands = [
        r"D:\QQMusic\QQMusic.exe",
        r"C:\Program Files\Tencent\QQMusic\QQMusic.exe",
        r"C:\Program Files (x86)\Tencent\QQMusic\QQMusic.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Tencent", "QQMusic", "QQMusic.exe"),
    ]
    for c in cands:
        if c and os.path.exists(c):
            return c
    try:
        import winreg
        for root, path in (
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\QQMusic.exe"),
                (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\QQMusic.exe"),
                (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\QQMusic.exe")):
            try:
                with winreg.OpenKey(root, path) as k:
                    v = winreg.QueryValue(k, None)
                    if v and os.path.exists(v):
                        return v
            except Exception:
                pass
    except Exception:
        pass
    return r"D:\QQMusic\QQMusic.exe"


QQMUSIC_EXE = _find_qqmusic()
AUTHST_CACHE = os.path.join(DATA_DIR, "authst_cache.json")
CREATE_NO_WINDOW = 0x08000000


# ---------- 取 QQ 音乐登录凭据 ----------
class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD),
                ("RegionSize", ctypes.c_size_t), ("State", wt.DWORD),
                ("Protect", wt.DWORD), ("Type", wt.DWORD)]


k32 = ctypes.windll.kernel32
k32.OpenProcess.restype = wt.HANDLE


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD),
                ("pcPriClassBase", ctypes.c_long), ("dwFlags", wt.DWORD),
                ("szExeFile", wt.WCHAR * 260)]


def qqmusic_pids():
    pids = []
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    e = PROCESSENTRY32W()
    e.dwSize = ctypes.sizeof(e)
    if k32.Process32FirstW(snap, ctypes.byref(e)):
        while True:
            if e.szExeFile.lower() == "qqmusic.exe":
                pids.append(e.th32ProcessID)
            if not k32.Process32NextW(snap, ctypes.byref(e)):
                break
    k32.CloseHandle(snap)
    return pids


def read_uin():
    cfg = os.path.join(os.environ["APPDATA"], "Tencent", "QQMusic", "QQMusicServiceConfig.ini")
    txt = open(cfg, encoding="utf-8", errors="ignore").read()
    m = re.search(r"(?im)^Uin\s*=\s*([0-9]+)\s*$", txt)
    return m.group(1) if m else None


def find_authst():
    pattern = re.compile(rb'"authst"\s*:\s*"([A-Za-z0-9_\-+=/]{20,400})"')
    for pid in qqmusic_pids():
        h = k32.OpenProcess(0x0400 | 0x0010, False, pid)
        if not h:
            continue
        try:
            addr = 0
            mbi = MBI()
            while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
                if (mbi.State == 0x1000 and not (mbi.Protect & 0x100)
                        and (mbi.Protect & (0x02 | 0x04 | 0x08 | 0x20 | 0x40))
                        and mbi.RegionSize > 0):
                    size = min(mbi.RegionSize, 64 * 1024 * 1024)
                    buf = ctypes.create_string_buffer(size)
                    rd = ctypes.c_size_t()
                    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(rd)):
                        m = pattern.search(buf.raw[:rd.value])
                        if m:
                            return m.group(1).decode()
                addr += mbi.RegionSize
                if addr <= 0:
                    break
        finally:
            k32.CloseHandle(h)
    return None


def load_authst_cache():
    try:
        with open(AUTHST_CACHE, encoding="utf-8") as f:
            return json.load(f).get("authst")
    except Exception:
        return None


def save_authst_cache(authst):
    try:
        with open(AUTHST_CACHE, "w", encoding="utf-8") as f:
            json.dump({"authst": authst}, f)
    except Exception:
        pass


def get_authst(use_cache=True):
    """先看缓存的登录凭据；不行再读 QQ 音乐进程；没开就自动启动一个等它登录。"""
    if use_cache:
        a = load_authst_cache()
        if a:
            return a
    a = find_authst()
    if a:
        save_authst_cache(a)
        return a
    if os.path.exists(QQMUSIC_EXE):
        if not qqmusic_pids():
            subprocess.Popen([QQMUSIC_EXE])
        for _ in range(15):
            time.sleep(2)
            a = find_authst()
            if a:
                save_authst_cache(a)
                return a
    return None


# ---------- 解析 musicex 尾部 ----------
def musicex_info(path):
    with open(path, "rb") as f:
        f.seek(-8, 2)
        if f.read(8) != b"musicex\x00":
            return None
        f.seek(-16, 2)
        tail_size = struct.unpack("<I", f.read(4))[0]
        f.seek(-16 - tail_size, 2)
        tail = f.read(tail_size)
        if len(tail) < 184:
            return None
        songmid = tail[28:88].decode("utf-16le", "ignore").rstrip("\x00")
        filename = tail[88:184].decode("utf-16le", "ignore").rstrip("\x00")
        filemid = re.sub(r"\.(mflac\d*|mgg\d*|mggl)$", "", filename, flags=re.I)
        return {"songmid": songmid, "filename": filename, "filemid": filemid,
                "tail_size": tail_size, "audio_len": os.path.getsize(path) - 16 - tail_size}


def fetch_ekey(uin, authst, songmid, filename):
    body = {
        "comm": {"authst": authst, "ct": "19", "cv": "1859", "uin": uin, "tmeLoginType": "3"},
        "req_1": {"module": "music.vkey.GetEVkey", "method": "CgiGetEVkey",
                  "param": {"filename": [filename], "guid": "10000", "songmid": [songmid],
                            "songtype": [1], "uin": uin, "loginflag": 1, "platform": "27", "ctx": 1}},
    }
    req = urllib.request.Request(
        "https://u.y.qq.com/cgi-bin/musicu.fcg",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Referer": "https://y.qq.com/",
                 "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                               "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.load(r)
    data = j.get("req_1", {}).get("data", {})
    infos = data.get("midurlinfo") or []
    if infos and infos[0].get("ekey"):
        return infos[0]["ekey"]
    raise RuntimeError("取 ekey 失败: " + json.dumps(j, ensure_ascii=False)[:400])


# ---------- 解密 ----------
def decrypt(path, out_dir):
    info = musicex_info(path)
    if not info:
        raise RuntimeError("不是 musicex 版 mflac")
    cache = os.path.join(DATA_DIR, "ekey_cache.json")
    cache_obj = {}
    if os.path.exists(cache):
        try:
            with open(cache, encoding="utf-8") as f:
                cache_obj = json.load(f)
        except Exception:
            cache_obj = {}
    ekey = cache_obj.get(info["filemid"])
    if not ekey:
        uin = read_uin()
        if not uin:
            raise RuntimeError("QQ 音乐配置里没找到 UIN")
        err = None
        for use_cache in (True, False):
            authst = get_authst(use_cache=use_cache)
            if not authst:
                err = "QQ 音乐进程里没找到登录凭据（客户端没登录？）"
                continue
            try:
                ekey = fetch_ekey(uin, authst, info["songmid"], info["filename"])
                break
            except Exception as e:
                err = str(e)
                ekey = None
        if not ekey:
            raise RuntimeError("取 ekey 失败: " + str(err))
        cache_obj[info["filemid"]] = ekey
        with open(cache, "w", encoding="utf-8") as f:
            json.dump(cache_obj, f, ensure_ascii=False, indent=1)
    os.makedirs(out_dir, exist_ok=True)
    js = (
        "const q=require(process.argv[1]);"
        "(async()=>{const r=await q.decodeFile(process.argv[2], process.argv[3], {ekeyCachePath: process.argv[4]});"
        "console.log(JSON.stringify(r));})().catch(e=>{console.error(e.message);process.exit(1)});"
    )
    r = subprocess.run([NODE, "-e", js, QMC_JS, path, out_dir, cache], creationflags=CREATE_NO_WINDOW,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("解密失败: " + (r.stderr or r.stdout)[-300:])
    res = json.loads(r.stdout.strip().splitlines()[-1])
    return res["outputPath"]


if __name__ == "__main__":
    print(decrypt(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(sys.argv[1])))


