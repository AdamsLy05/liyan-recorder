# 从 uiautomator dump 里按文字找控件中心坐标。
# 用法：findtext.py <ui.xml 路径> <要匹配的文字片段>
# 输出 "x y"（找不到则不输出）。
# 说明：只匹配 <node ...> 单个标签，避免像 grep 那样被父节点的整段内容误命中。
import re
import sys

path, target = sys.argv[1], sys.argv[2]
s = open(path, encoding="utf-8", errors="replace").read()
for n in re.findall(r"<node[^>]*>", s):
    t = re.search(r'text="([^"]*)"', n)
    if t and target in t.group(1):
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n)
        if b:
            x1, y1, x2, y2 = map(int, b.groups())
            print((x1 + x2) // 2, (y1 + y2) // 2)
            break
