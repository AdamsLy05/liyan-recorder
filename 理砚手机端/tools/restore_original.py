"""从旧 APK 中还原被替换掉的原图标。

背景：用户明确表示「图标改回原来的，我发给你的那个图标我现在很不满意」。
所以我需要把新图标的资源全部回退成 v1.0/v1.7 时期用的原始图标。

做法：直接从旧 APK（Desktop/理砚.apk，versionCode=1）里按 aapt 打包后的
资源文件名反查回来。每个密度下：
  - RGB PNG（正方形无透明）= ic_launcher / ic_launcher_round
    （两者内容相同，aapt 会去重成同一份文件，表现为两个文件名指向同样字节）
  - RGBA PNG（1.5 倍尺寸）= ic_launcher_foreground（自适应图标前景，需透明边距）
"""
import shutil
import os
from PIL import Image

SRC = r"C:\Users\DongYD\AppData\Local\Temp\oldicon\ext\res"
DST = r"C:\Users\DongYD\Desktop\LiYan\MyAI\app\src\main\res"

# 按 (密度, 角色) → 旧 APK 里的文件名
MAP = {
    "mdpi":    {"launcher": "9w.png",  "foreground": "QZ.png"},
    "hdpi":    {"launcher": "8c.png",  "foreground": "zr.png"},
    "xhdpi":   {"launcher": "FS.png",  "foreground": "Em.png"},
    "xxhdpi":  {"launcher": "Gc.png",  "foreground": "Lf.png"},
    "xxxhdpi": {"launcher": "as.png",  "foreground": "as.png"},
}

# xxxhdpi 的 launcher 是 192x192，而 as.png 是 432 的 foreground。
# 旧包里 launcher 的最大尺寸其实就是 192（Gc.png），xxxhdpi 的 launcher
# 复用了它；这里补一条显式映射避免用错。
MAP["xxxhdpi"]["launcher"] = "Gc.png"

for density, roles in MAP.items():
    outdir = os.path.join(DST, f"mipmap-{density}")
    for role, fname in roles.items():
        src = os.path.join(SRC, fname)
        if role == "launcher":
            # 正方形图标：同时写 ic_launcher 和 ic_launcher_round
            shutil.copyfile(src, os.path.join(outdir, "ic_launcher.png"))
            shutil.copyfile(src, os.path.join(outdir, "ic_launcher_round.png"))
            im = Image.open(src)
            print(f"{density:8s} launcher+round  {fname:8s} {im.size[0]}x{im.size[1]} {im.mode}")
        else:
            shutil.copyfile(src, os.path.join(outdir, "ic_launcher_foreground.png"))
            im = Image.open(src)
            print(f"{density:8s} foreground      {fname:8s} {im.size[0]}x{im.size[1]} {im.mode}")

print("\n已还原原始图标")
