# 共用庫（assemble.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 串 animatic：每個鏡頭頂部疊英文臨時標籤（只係對位用，正式片唔會有），再接埋一條；
# 靜態圖轉 jpg（每張 < 400KB）；全片 contact sheet（每鏡頭一行、抽 8 格）。
# 用法：python3 assemble.py   （喺 shots 夾，render_all.sh 最尾會自動叫）
import json
import os
import subprocess
import tempfile

HERE = os.getcwd()  # 喺集嘅 shots/ 夾跑
OUT = os.path.join(HERE, "out")
TIM = json.load(open(os.path.join(HERE, "timing.json")))
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"


def run(*a):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)


shots = sorted(TIM["shots"], key=int)
tmp = tempfile.mkdtemp()
lst = []
for s in shots:
    src = os.path.join(OUT, f"shot_{s}.mp4")
    if not os.path.exists(src):
        print("冇", src)
        continue
    lab = TIM["shots"][s]["label"]
    dst = os.path.join(tmp, f"l_{s}.mp4")
    run("-i", src, "-vf", f"drawtext=fontfile='{FONT}':text='{lab}':x=12:y=10:fontsize=22:fontcolor=white:"
        f"box=1:boxcolor=0x1F3566@0.85:boxborderw=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", dst)
    lst.append(dst)
with open(os.path.join(tmp, "list.txt"), "w") as f:
    for p in lst:
        f.write(f"file '{p}'\n")
run("-f", "concat", "-safe", "0", "-i", os.path.join(tmp, "list.txt"), "-c", "copy", os.path.join(OUT, "animatic.mp4"))
print("animatic OK", len(lst), "shots")

# 靜態圖 → jpg（< 400KB）
for s in shots:
    png = os.path.join(OUT, f"still_{s}.png")
    if not os.path.exists(png):
        continue
    jpg = os.path.join(OUT, f"still_{s}.jpg")
    for q in (3, 5, 7, 9, 12):
        run("-i", png, "-q:v", str(q), jpg)
        if os.path.getsize(jpg) < 400 * 1024:
            break
    print("still", s, os.path.getsize(jpg) // 1024, "KB")

# 全片 contact sheet
rows = []
W, H = 216, 384
for s in shots:
    d = os.path.join(OUT, f"shot_{s}")
    if not os.path.isdir(d):
        continue
    fs = sorted(x for x in os.listdir(d) if x.endswith(".png"))
    pick = [fs[round(i * (len(fs) - 1) / 7)] for i in range(8)]
    ins, fl = [], []
    for i, p in enumerate(pick):
        ins += ["-i", os.path.join(d, p)]
        n = int(p[2:6])
        fl.append(f"[{i}]scale={W}:{H},drawtext=fontfile='{FONT}':text='{s} f{n}':x=4:y=4:fontsize=13:"
                  f"fontcolor=white:box=1:boxcolor=black@0.6[v{i}]")
    fl.append("".join(f"[v{i}]" for i in range(8)) + "hstack=8")
    rf = os.path.join(tmp, f"row_{s}.png")
    run(*ins, "-filter_complex", ";".join(fl), rf)
    rows.append(rf)
ins = []
for r in rows:
    ins += ["-i", r]
if len(rows) > 1:
    run(*ins, "-filter_complex", "".join(f"[{i}]" for i in range(len(rows))) + f"vstack={len(rows)}", "-q:v", "4",
        os.path.join(OUT, "contact_sheet.jpg"))
else:
    run(*ins, "-q:v", "4", os.path.join(OUT, "contact_sheet.jpg"))
print("contact OK", os.path.getsize(os.path.join(OUT, "contact_sheet.jpg")) // 1024, "KB")
