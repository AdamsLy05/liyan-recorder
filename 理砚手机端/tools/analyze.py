"""分析图标：找出圆角方形主体的边界（去掉外围纯黑背景）。"""
from PIL import Image

SRC = r"C:\Users\DongYD\Desktop\LiYan\build-tools\icon\source.jpg"
im = Image.open(SRC).convert("RGB")
W, H = im.size
px = im.load()

# 逐列 / 逐行计算"非黑"像素数。圆角方形的四条边之外的区域接近纯黑（<18）。
def bright_count_col(x):
    return sum(1 for y in range(H) if max(px[x, y]) > 22)

def bright_count_row(y):
    return sum(1 for x in range(W) if max(px[x, y]) > 22)

# 用一个较小的阈值来找"主体"边界，避免噪点
THRESH_COL = H * 0.08
THRESH_ROW = W * 0.08

left = next((x for x in range(W) if bright_count_col(x) > THRESH_COL), 0)
right = next((x for x in range(W - 1, -1, -1) if bright_count_col(x) > THRESH_COL), W - 1)
top = next((y for y in range(H) if bright_count_row(y) > THRESH_ROW), 0)
bottom = next((y for y in range(H - 1, -1, -1) if bright_count_row(y) > THRESH_ROW), H - 1)

print(f"图片尺寸: {W}x{H}")
print(f"主体边界: left={left} top={top} right={right} bottom={bottom}")
print(f"主体尺寸: {right-left+1}x{bottom-top+1}")
print(f"四边留白: 左{left} 上{top} 右{W-1-right} 下{H-1-bottom}")
print(f"中心: ({(left+right)/2:.1f}, {(top+bottom)/2:.1f})  画布中心: ({W/2:.1f}, {H/2:.1f})")

# 检查四角是否真的是黑（确认圆角）
corners = {
    "左上": px[left + 8, top + 8], "右上": px[right - 8, top + 8],
    "左下": px[left + 8, bottom - 8], "右下": px[right - 8, bottom - 8],
}
print("四角内侧取样:", corners)

# 中线取样：检查是否已经包含渐变
print("水平中线左端:", px[left + 4, (top + bottom) // 2])
print("垂直中线上端:", px[(left + right) // 2, top + 4])
