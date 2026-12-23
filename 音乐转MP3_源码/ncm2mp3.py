# -*- coding: utf-8 -*-
import os
import shutil
import subprocess
import sys
import tempfile

CREATE_NO_WINDOW = 0x08000000


def _default_out_dir():
    return os.path.join(os.path.expanduser("~"), "Music", "音乐转MP3")


OUT_DIR = _default_out_dir()


def _resource(name, fallback):
    if getattr(sys, "frozen", False):
        cand = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)), name)
        if os.path.exists(cand):
            return cand
    return fallback


FFMPEG = _resource("ffmpeg.exe", "ffmpeg")


def _unique_output(out_dir, base_name):
    out = os.path.join(out_dir, base_name + ".mp3")
    if not os.path.exists(out):
        return out
    i = 2
    while True:
        cand = os.path.join(out_dir, "%s (%d).mp3" % (base_name, i))
        if not os.path.exists(cand):
            return cand
        i += 1


def _to_mp3(src, out):
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    tmp = out + ".part.mp3"
    if os.path.exists(tmp):
        try:
            os.remove(tmp)
        except OSError:
            pass
    try:
        if os.path.splitext(src)[1].lower() == ".mp3":
            # 本来就是 mp3 就直接复制，避免有损源二次编码掉音质
            shutil.copyfile(src, tmp)
        else:
            r = subprocess.run(
                [FFMPEG, "-v", "error", "-y", "-i", src,
                 "-c:a", "libmp3lame", "-b:a", "320k",
                 "-map_metadata", "0", "-id3v2_version", "3", tmp],
                creationflags=CREATE_NO_WINDOW, capture_output=True, text=True,
                encoding="utf-8", errors="replace",
            )
            if r.returncode != 0:
                raise RuntimeError((r.stderr or r.stdout or ("ffmpeg 退出码 %d" % r.returncode)).strip()[-300:])
        if not os.path.exists(tmp) or os.path.getsize(tmp) == 0:
            raise RuntimeError("ffmpeg 没有生成输出文件")
        os.replace(tmp, out)
    except Exception:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise


def convert(path, out_dir=None):
    """把一个文件转成 mp3，返回 (成功, 输出路径, 错误信息)。"""
    if out_dir is None:
        out_dir = OUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    name = os.path.splitext(os.path.basename(path))[0]
    out = _unique_output(out_dir, name)
    ext = os.path.splitext(path)[1].lower()

    try:
        if ext == ".ncm":
            tmp = tempfile.mkdtemp(prefix="ncm_")
            try:
                import ncmdump
                tmp_in = os.path.join(tmp, os.path.basename(path))
                shutil.copyfile(path, tmp_in)
                src = ncmdump.dump(tmp_in)
                if not src or not os.path.exists(src):
                    raise RuntimeError("ncmdump 没有返回解密后的文件")
                _to_mp3(src, out)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        elif ext in (".mflac", ".mflac0", ".mflac2", ".mflac4"):
            tmp = tempfile.mkdtemp(prefix="mflac_")
            try:
                import mflac2mp3
                src = mflac2mp3.decrypt(path, tmp)
                if not src or not os.path.exists(src):
                    raise RuntimeError("QQ 音乐解密没有输出文件")
                _to_mp3(src, out)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        else:
            _to_mp3(path, out)
        return True, out, ""
    except Exception as exc:
        return False, out, ("%s: %s" % (type(exc).__name__, exc))[:400]


def main():
    if len(sys.argv) < 2:
        print("把 ncm / mflac / flac / wav / m4a 文件拖到程序上。")
        return
    for p in sys.argv[1:]:
        if os.path.isfile(p):
            ok, out, err = convert(p)
            if ok:
                print("[OK]", os.path.basename(out))
            else:
                print("[失败]", os.path.basename(p), err)
    print()
    print("全部处理完了，保存在", OUT_DIR)


if __name__ == "__main__":
    main()
