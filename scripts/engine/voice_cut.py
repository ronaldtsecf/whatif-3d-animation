#!/usr/bin/env python3
"""切原作者錄音：剪走重講、每級出一個聲檔，可選收緊停頓同加速。

由示範集 ep01 嘅 voice/cut.py 改成通用版（2026-11-27）。

用法（喺集夾 voice/ 入面跑）：
  python3 voice_cut.py ranges.json                         # raw.m4a → seg_N.wav（原速）
  python3 voice_cut.py ranges.json --tight                 # 再出 tight/seg_N.wav：句中停頓（低過 -30 dB）收到最多 0.2 秒、1.1 倍速
  python3 voice_cut.py ranges.json --tight --tempo 1.05 --max-pause 0.3 --thresh -35

校準（2026-11-27，示範集 ep01 錄音）：原速切段同示範集逐級一樣（共 122.7 秒）；--tight 預設出 105.7 秒，
示範集人手收緊版 104.5 秒。--thresh -25 會剪到講嘢（第 0 級由 8.1 跌到 5.7 秒），唔好用。收緊完一定要聽一次。

ranges.json：每級要保留嘅秒數段（喺 raw 入面），重講嗰段唔好包：
  {"src": "raw.m4a", "levels": {"0": [[2.95, 12.95]], "1": [[13.38, 25.6], [29.65, 34.5]]}}
秒數點搵：先 whisper-cli 出 raw.srt，睇邊句重講，再用耳核切位（每個切位前後聽一次）。

輸出：seg_N.wav、durations.json（每級秒數）、clean_full.mp3（成條試聽）；--tight 另出 tight/ 同一套。
"""
import json
import os
import subprocess
import sys


def dur(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return round(float(out), 2)


def cut(src, levels, gap, outdir):
    os.makedirs(outdir, exist_ok=True)
    res = []
    for key in sorted(levels, key=int):
        rs = levels[key]
        parts = []
        for j, (a, b) in enumerate(rs):
            d = b - a
            pad = gap if j < len(rs) - 1 else 0
            parts.append(f"[0:a]atrim={a}:{b},asetpts=PTS-STARTPTS,afade=t=in:d=0.015,"
                         f"afade=t=out:st={d - 0.03:.3f}:d=0.03,apad=pad_dur={pad}[p{j}]")
        fc = ";".join(parts) + ";" + "".join(f"[p{j}]" for j in range(len(rs))) + \
            f"concat=n={len(rs)}:v=0:a=1,highpass=f=70,aresample=48000[a]"
        out = os.path.join(outdir, f"seg_{key}.wav")
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", src, "-filter_complex", fc,
                        "-map", "[a]", "-ac", "1", out], check=True)
        res.append(dur(out))
    return res


def tighten(indir, outdir, n, tempo, max_pause, thresh):
    """句中停頓長過 max_pause 就剪到 max_pause；再 atempo 加速（音高唔變）。"""
    os.makedirs(outdir, exist_ok=True)
    res = []
    for i in range(n):
        src = os.path.join(indir, f"seg_{i}.wav")
        out = os.path.join(outdir, f"seg_{i}.wav")
        af = (f"silenceremove=stop_periods=-1:stop_duration={max_pause}:stop_threshold={thresh}dB:"
              f"stop_silence={max_pause},atempo={tempo}")
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-i", src, "-af", af, out], check=True)
        res.append(dur(out))
    return res


def full_mp3(d, n):
    lst = os.path.join(d, "list.txt")
    with open(lst, "w") as f:
        f.write("".join(f"file 'seg_{i}.wav'\n" for i in range(n)))
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-c:a", "libmp3lame", "-b:a", "160k", os.path.join(d, "clean_full.mp3")], check=True)


def opt(name, default, cast=float):
    if name in sys.argv:
        return cast(sys.argv[sys.argv.index(name) + 1])
    return default


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("-"):
        print(__doc__)
        sys.exit(1)
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    base = os.path.dirname(os.path.abspath(sys.argv[1]))
    src = os.path.join(base, cfg.get("src", "raw.m4a"))
    outdir = opt("--out", base, str)
    gap = opt("--gap", 0.14)
    levels = cfg["levels"]
    res = cut(src, levels, gap, outdir)
    json.dump(res, open(os.path.join(outdir, "durations.json"), "w"))
    full_mp3(outdir, len(res))
    print("原速每級秒數", res, "共", round(sum(res), 1))
    if "--tight" in sys.argv:
        td = os.path.join(outdir, "tight")
        t = tighten(outdir, td, len(res), opt("--tempo", 1.1), opt("--max-pause", 0.2), opt("--thresh", -30))
        json.dump(t, open(os.path.join(td, "durations.json"), "w"))
        full_mp3(td, len(t))
        print("收緊每級秒數", t, "共", round(sum(t), 1))


if __name__ == "__main__":
    main()
