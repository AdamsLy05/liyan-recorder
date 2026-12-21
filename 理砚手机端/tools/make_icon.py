"""用圆形掩膜重建图标：源图已含渐变背景，切出圆角方形后直接作为 app icon。

背景本身就有从左上暖橙到右下冷蓝的渐变，所以不要用纯色填充 ——
直接把切出来的方形贴进圆角遮罩里，保留原图的色彩与光影。
"""
from PIL import Image, ImageDraw, ImageFilter

SRC = r"C:\Users\DongYD\Desktop\LiYan\build-tools\icon\source.jpg"
im = Image.open(SRC).convert("RGB")

# 源图中圆角方形主体的精确边界
L, T, R, B = 64, 0, 1117, 1108
# 取成正方形：以较短边为准，居中裁剪
side = min(R - L, B - T)
cx = (L + R) // 2
cy = (T + B) // 2
half = side // 2
box = (cx - half, cy - half, cx + half, cy + half)
# 注意源图 top=0 已经贴边，向上会越界 —— 用 0 兜底
box = (max(0, box[0]), max(0, box[1]), min(im.width, box[2]), min(im.height, box[3]))
print("裁剪框:", box, "尺寸:", box[2] - box[0], box[3] - box[1])

square = im.crop(box)

# --- 生成圆角方形（用于普通 mipmap 图标）---
ROUND_RATIO = 0.235          # 圆角半径 / 边长，接近 iOS 与 Android 的观感
SS = 4                       # 4 倍超采样，消除锯齿


def rounded_square(src, size, radius_ratio=ROUND_RATIO):
    s = src.resize((size * SS, size * SS), Image.LANCZOS)
    mask = Image.new("L", (size * SS, size * SS), 0)
    d = ImageDraw.Draw(mask)
    r = int(size * SS * radius_ratio)
    d.rounded_rectangle([0, 0, size * SS - 1, size * SS - 1], radius=r, fill=255)
    out = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
    out.paste(s, (0, 0), mask)
    return out.resize((size, size), Image.LANCZOS)


def circle(src, size):
    s = src.resize((size * SS, size * SS), Image.LANCZOS)
    mask = Image.new("L", (size * SS, size * SS), 0)
    d = ImageDraw.Draw(mask)
    d.ellipse([0, 0, size * SS - 1, size * SS - 1], fill=255)
    out = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
    out.paste(s, (0, 0), mask)
    return out.resize((size, size), Image.LANCZOS)


# --- 自适应图标前景：需要留安全边距 ---
# Android 自适应图标里，前景实际可见范围只有中间 ~66%。
# 所以把完整图标缩到 66% 居中放置，四周透明 —— 这样在圆形/方形/水滴形
# 各种厂商遮罩下都不会被切到。
def adaptive_foreground(src, size, content_ratio=0.66):
    canvas = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
    inner = int(size * SS * content_ratio)
    art = rounded_square(src, inner)
    off = (size * SS - inner) // 2
    canvas.paste(art, (off, off), art)
    return canvas.resize((size, size), Image.LANCZOS)


DENSITIES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}
OUT = r"C:\Users\DongYD\Desktop\LiYan\build-tools\icon\out"

import os
os.makedirs(OUT, exist_ok=True)

for name, size in DENSITIES.items():
    rounded_square(square, size).save(f"{OUT}/ic_launcher_{name}.png")
    circle(square, size).save(f"{OUT}/ic_launcher_round_{name}.png")
    # 自适应图标前景官方推荐尺寸是图标尺寸的 1.5 倍
    adaptive_foreground(square, int(size * 1.5)).save(f"{OUT}/ic_launcher_foreground_{name}.png")
    print(f"{name:8s} 图标 {size}px  前景 {int(size*1.5)}px")

# 额外导出一张高分预览，方便肉眼检查
rounded_square(square, 512).save(f"{OUT}/preview_512.png")
print("预览已生成")
