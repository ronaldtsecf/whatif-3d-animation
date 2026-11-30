# 共用庫（contact.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 抽格砌 contact sheet（每格標格數，畫埋頂 1/8、底 1/4 留空線）
# 用法：python3 contact.py <png 夾> <輸出.jpg> [每行幾格=8] [抽幾格=全部] [闊=270]
import os
import subprocess
import sys
import tempfile

d, outp = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 8
n = int(sys.argv[4]) if len(sys.argv) > 4 else 0
W = int(sys.argv[5]) if len(sys.argv) > 5 else 270
files = sorted(f for f in os.listdir(d) if f.endswith(".png"))
if n and len(files) > n:
    files = [files[round(i * (len(files) - 1) / (n - 1))] for i in range(n)]
H = int(W * 854 / 480)
font = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
tmp = tempfile.mkdtemp()
for i, f in enumerate(files):
    num = "".join(ch for ch in f if ch.isdigit())
    vf = (f"scale={W}:{H},drawbox=x=0:y={H // 8}:w={W}:h=1:color=red@0.8:t=1,"
          f"drawbox=x=0:y={H * 3 // 4}:w={W}:h=1:color=red@0.8:t=1,"
          f"drawtext=fontfile='{font}':text='{num}':x=4:y=4:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.6")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", os.path.join(d, f), "-vf", vf,
                    os.path.join(tmp, f"c_{i:04d}.png")], check=True)
rows = (len(files) + cols - 1) // cols
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-framerate", "1", "-i", os.path.join(tmp, "c_%04d.png"),
                "-vf", f"tile={cols}x{rows}:padding=4:color=white", "-frames:v", "1", "-q:v", "3", outp], check=True)
print("OK", outp, len(files))
