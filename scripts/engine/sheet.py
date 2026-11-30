# 共用庫（sheet.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 砌 contact sheet：python sheet.py <夾> <輸出.jpg> [每行幾格] [每格闊]  —— 夾入面 *.png 按名排，左上角寫格數同秒數，畫留空線
import glob, os, re, sys
from PIL import Image, ImageDraw, ImageFont
d, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 8
w = int(sys.argv[4]) if len(sys.argv) > 4 else 180
fs = sorted(glob.glob(os.path.join(d, "*.png")))
if len(sys.argv) > 5:
    step = int(sys.argv[5]); fs = fs[::step]
im0 = Image.open(fs[0]); h = int(w * im0.height / im0.width)
rows = (len(fs) + cols - 1) // cols
S = Image.new("RGB", (cols * w, rows * h), (0, 0, 0))
try:
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 13)
except Exception:
    font = None
for i, f in enumerate(fs):
    im = Image.open(f).convert("RGB").resize((w, h))
    dr = ImageDraw.Draw(im)
    for y in (h / 8, h * 3 / 4):
        dr.line([(0, y), (w, y)], fill=(255, 60, 60), width=1)
    n = int(re.findall(r"(\d+)\.png$", f)[0])
    dr.rectangle([0, 0, 64, 15], fill=(0, 0, 0))
    dr.text((2, 1), f"{n} {(n - 1) / 24:.2f}s", fill=(255, 255, 255), font=font)
    S.paste(im, ((i % cols) * w, (i // cols) * h))
S.save(out, quality=82)
print(out, S.size)
