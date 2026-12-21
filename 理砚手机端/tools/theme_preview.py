"""把两套配色渲染成并排预览图，用于肉眼校验颜色搭配是否成立。

思路是把关键 UI 元素（背景、卡片、各级文字、品牌渐变、语义色）
按真实比例画出来，再拼在一张图上对比。
"""
from PIL import Image, ImageDraw, ImageFont

# ---- 从 Color.kt 抄下来的两套色板（保持一致，改色时记得同步） ----
NIGHT = dict(
    Bg="#0B0D12", Bg2="#10131A", Surface="#151922", Surface2="#1B2029", Surface3="#222833",
    Line="#12FFFFFF", Line2="#1FFFFFFF",
    Text="#EDEFF4", TextStrong="#F7F9FC", Text2="#9BA3B4", Text3="#616B7E",
    Brand="#7C8CFF", Brand2="#A78BFA", Brand3="#F0A6CA", BrandSoft="#247C8CFF",
    Mint="#3ED9A3", Amber="#FFB258", Rose="#FF6B8A", Sky="#5BC8F5",
    CodeBg="#0A0C11", CodeText="#DCE4F2", Highlight="#0CFFFFFF",
)
DAY = dict(
    Bg="#F7F5F2", Bg2="#FDFCFB", Surface="#FFFFFF", Surface2="#F4F2EF", Surface3="#EAE7E2",
    Line="#14000000", Line2="#22000000",
    Text="#1E222B", TextStrong="#0E1117", Text2="#5C6577", Text3="#8A93A5",
    Brand="#4F5FE0", Brand2="#7C5CE0", Brand3="#C85A94", BrandSoft="#1F4F5FE0",
    Mint="#149D74", Amber="#D97B1F", Rose="#D93F63", Sky="#1E8DBF",
    CodeBg="#F2F0ED", CodeText="#2B3240", Highlight="#0A4F5FE0",
)


def parse(c):
    """#AARRGGBB 或 #RRGGBB → (r,g,b,a)"""
    c = c.lstrip("#")
    if len(c) == 8:
        return (int(c[2:4], 16), int(c[4:6], 16), int(c[6:8], 16), int(c[0:2], 16))
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255)


def over(fg, bg):
    """把半透明 fg 叠到不透明 bg 上"""
    r1, g1, b1, a1 = parse(fg)
    r2, g2, b2, _ = parse(bg) if isinstance(bg, str) else bg
    a = a1 / 255
    return (int(r1 * a + r2 * (1 - a)), int(g1 * a + g2 * (1 - a)), int(b1 * a + b2 * (1 - a)), 255)


def font(sz, bold=False):
    for p in [
        "C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ]:
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            continue
    return ImageFont.load_default()


def render(t, title):
    W, H = 620, 900
    im = Image.new("RGB", (W, H), parse(t["Bg"])[:3])
    d = ImageDraw.Draw(im, "RGBA")

    # 顶部光晕
    for i in range(180, 0, -6):
        a = int(26 * (i / 180) ** 2)
        d.ellipse([W // 2 - i * 3, -200, W // 2 + i * 3, 40 + i], fill=parse(t["Brand"])[:3] + (a,))

    y = 20
    d.text((24, y), title, font=font(22, True), fill=parse(t["Text"])[:3])
    y += 40
    d.text((24, y), "记录数据完全存在本机", font=font(13), fill=parse(t["Text2"])[:3])
    y += 34

    # 卡片
    def card(yy, h, lines):
        for i in range(0, h, 4):  # 顶部高光渐变
            a = int(255 * (1 - i / h) ** 3 * (parse(t["Highlight"])[3] / 255))
            d.rectangle([24, yy + i, W - 24, yy + i + 4],
                        fill=parse(t["Highlight"])[:3] + (a,))
        d.rounded_rectangle([24, yy, W - 24, yy + h], radius=20,
                            fill=parse(t["Surface"])[:3])
        d.rounded_rectangle([24, yy, W - 24, yy + h], radius=20,
                            outline=parse(t["Line"])[:3] + (parse(t["Line"])[3],), width=1)
        for j, (txt, col, sz, bd) in enumerate(lines):
            d.text((46, yy + 16 + j * 26), txt, font=font(sz, bd), fill=parse(t[col])[:3])

    card(y, 110, [
        ("今天的心情怎么样？", "Text", 15, True),
        ("正文色 Text · 用于主要阅读内容", "Text2", 12, False),
        ("辅助色 Text3 · 更淡的说明文字", "Text3", 12, False),
    ])
    y += 128

    card(y, 96, [
        ("AI 回复正文（TextStrong）", "TextStrong", 14, False),
        ("必须一眼看清 —— 这是上次的问题所在", "Text2", 12, False),
    ])
    y += 114

    # 品牌渐变按钮
    grad = Image.new("RGB", (W - 48, 52))
    gd = ImageDraw.Draw(grad)
    c1, c2, c3 = parse(t["Brand"])[:3], parse(t["Brand2"])[:3], parse(t["Brand3"])[:3]
    for x in range(W - 48):
        r = x / (W - 49)
        if r < .5:
            k = r * 2
            col = tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))
        else:
            k = (r - .5) * 2
            col = tuple(int(c2[i] + (c3[i] - c2[i]) * k) for i in range(3))
        gd.line([(x, 0), (x, 52)], fill=col)
    mask = Image.new("L", (W - 48, 52), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 49, 51], radius=14, fill=255)
    im.paste(grad, (24, y), mask)
    d.text((W // 2 - 42, y + 17), "保存今天", font=font(14, True), fill=(255, 255, 255))
    y += 72

    # 语义色胶囊
    x = 24
    for name, key in [("完成", "Mint"), ("注意", "Amber"), ("警告", "Rose"), ("信息", "Sky")]:
        w = 76
        d.rounded_rectangle([x, y, x + w, y + 30], radius=15,
                            fill=parse(t[key])[:3] + (38,))
        d.text((x + 16, y + 8), name, font=font(12, True), fill=parse(t[key])[:3])
        x += w + 10
    y += 48

    # 代码块
    d.rounded_rectangle([24, y, W - 24, y + 74], radius=10, fill=parse(t["CodeBg"])[:3])
    d.text((38, y + 12), "fun main() {", font=font(11), fill=parse(t["CodeText"])[:3])
    d.text((38, y + 30), "    println(\"Hello 理砚\")", font=font(11), fill=parse(t["CodeText"])[:3])
    d.text((38, y + 48), "}", font=font(11), fill=parse(t["CodeText"])[:3])
    y += 90

    d.text((24, y), "输入框：聚焦时的边框用 Brand 色", font=font(12), fill=parse(t["Text3"])[:3])
    y += 22
    d.rounded_rectangle([24, y, W - 24, y + 46], radius=14,
                        fill=parse(t["Surface2"])[:3],
                        outline=parse(t["Brand"])[:3] + (200,), width=2)
    d.text((40, y + 14), "在这里输入…", font=font(13), fill=parse(t["Text3"])[:3])

    return im


a = render(NIGHT, "夜晚模式 Night")
b = render(DAY, "白天模式 Day")

out = Image.new("RGB", (a.width + b.width + 24, max(a.height, b.height)), (128, 128, 128))
out.paste(a, (0, 0))
out.paste(b, (a.width + 24, 0))
out.save(r"C:\Users\DongYD\Desktop\LiYan\build-tools\icon\theme_compare.png")
print("已生成 theme_compare.png", out.size)
