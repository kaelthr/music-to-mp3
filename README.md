# 音乐转MP3

Windows 桌面小工具：把网易云/QQ 音乐的加密音频（ncm/mflac）以及本地 flac/wav/m4a 等转成 MP3，输出统一 320 kbps；源文件本身是 MP3 的直接复制，不二次压缩。

## 功能

- 格式：ncm、mflac、flac、wav、m4a（mp3、ape、ogg 也支持）
- 输出 320 kbps MP3（MP3 最高码率），采样率/声道跟随源文件
- 源文件本身是 mp3 时直接复制，不做有损再编码
- 图形界面（CustomTkinter）+ 拖放；文件拖到 exe 图标上也能直接转换
- 自带安装器，卸载保留已转换的 MP3 和 QQ 音乐登录缓存
- 支持 mflac 解密（需要本机 QQ 音乐客户端已登录且会员有效）

## 使用

1. 从 Releases 下载 `install-music-to-mp3.exe`，双击安装（默认装到 D 盘项目源码目录，可改）。
2. 打开程序，把文件拖进窗口，点「开始转换」。
3. 默认输出到 `C:\Users\<用户名>\Music\音乐转MP3`，界面里可更改目录。

详细说明见 [`音乐转MP3_源码/使用说明.txt`](音乐转MP3_源码/使用说明.txt)。

## 源码与构建

- 源码：`音乐转MP3_源码/`（`界面.py`、`ncm2mp3.py`、`mflac2mp3.py`、`qmc.js`、`安装器/installer.py` 等）
- 运行环境：Python 3.12，依赖 customtkinter、tkinterdnd2、Pillow、ncmdump、PyInstaller
- 构建：PyInstaller `--onefile --windowed`，打包时需带上 `ffmpeg.exe`、`node.exe`、`qmc.js` 和图标（这些大文件不进仓库，构建前自备）
- 程序与安装器 exe 的文件属性都写版本号（当前 v1.1.2）

## 目录

| 目录 | 说明 |
| --- | --- |
| `音乐转MP3_源码/` | 主程序、解密模块、安装器源码 |
| `音乐转MP3_安装包/` | 安装包（构建产物，见 Releases，不进仓库） |

## 已知限制

- 输出固定 320 kbps，不提供低码率选项
- mflac 解密依赖本机 QQ 音乐登录状态与会员
- 单文件打包启动时会解压几秒

## 许可

MIT，见 [LICENSE](LICENSE)。
