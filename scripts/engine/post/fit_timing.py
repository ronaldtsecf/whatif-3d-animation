# 共用庫（post/fit_timing.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 按旁白重新計鏡頭長度同鏡頭內時刻（beats），寫返 shots/timing.json。
# 用法（喺 post 夾）：
#   python fit_timing.py                 # 讀 config.json 嘅旁白，改 timing.json（舊版自動備份去 shots/_exp/）
#   python fit_timing.py --dry-run       # 只印出嚟，唔寫
#   python fit_timing.py --suggest-cuts  # 一條長錄音時：估每級喺第幾秒開始，抄入 config.json 嘅 voice.cuts
# 之後要重出鏡頭（shots/render_all.sh），再跑 build.py。
import json
import os
import shutil
import subprocess
import sys
import time

_LIB = os.path.dirname(os.path.abspath(__file__))
HERE = os.environ.get("WHATIF_POST") or os.getcwd()  # 集嘅 post/ 夾（config.json、_align、_voice 喺度）

def _expand_home(o):
    # 設定檔路徑用 ~ 寫，換機都用得；讀入時展開
    if isinstance(o, dict): return {k: _expand_home(v) for k, v in o.items()}
    if isinstance(o, list): return [_expand_home(v) for v in o]
    if isinstance(o, str) and o.startswith("~"): return os.path.expanduser(o)
    return o

sys.path.insert(0, _LIB)
import align         # noqa: E402
import script_text   # noqa: E402

PY_NOTE = "用後製 Python（$PY）跑（要 numpy、scipy、PIL）"


def P(cfg, k):
    v = cfg[k]
    return v if os.path.isabs(v) else os.path.normpath(os.path.join(HERE, v))


def load_cfg():
    return _expand_home(json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8")))


def dur_of(wav):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav],
                         capture_output=True, text=True).stdout
    return float(out.strip())


def voice_segments(cfg, n_levels):
    """return 每級一個 wav 路徑。single 模式會按 cuts 切出嚟放 post/_voice/。"""
    v = cfg["voice"]
    if v["mode"] == "segments":
        d = v["dir"] if os.path.isabs(v["dir"]) else os.path.join(HERE, v["dir"])
        segs = [os.path.join(d, v["pattern"].format(i=i)) for i in range(n_levels)]
    elif v["mode"] == "single":
        src = v["file"] if os.path.isabs(v["file"]) else os.path.join(HERE, v["file"])
        cuts = v["cuts"]
        if len(cuts) != n_levels:
            raise SystemExit(f"voice.cuts 要有 {n_levels} 個數（每級開始秒數），而家有 {len(cuts)} 個；"
                             f"可以先跑 python fit_timing.py --suggest-cuts")
        total = dur_of(src)
        od = os.path.join(HERE, "_voice")
        os.makedirs(od, exist_ok=True)
        segs = []
        for i in range(n_levels):
            a, b = cuts[i], (cuts[i + 1] if i + 1 < n_levels else total)
            p = os.path.join(od, f"seg_{i}.wav")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", src,
                            "-ac", "1", "-ar", "48000", p], check=True)
            # 剪走頭尾靜音（留 0.05 秒）
            p2 = os.path.join(od, f"seg_{i}_t.wav")
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", p, "-af",
                            "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
                            "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse",
                            p2], check=True)
            os.replace(p2, p)
            segs.append(p)
    else:
        raise SystemExit("voice.mode 只可以係 segments 或 single")
    for s in segs:
        if not os.path.exists(s):
            raise SystemExit(f"搵唔到旁白檔：{s}")
    return segs


def level_voice_info(cfg):
    levels = script_text.load(cfg["script"])
    segs = voice_segments(cfg, len(levels))
    info = []
    for i, (lv, wav) in enumerate(zip(levels, segs)):
        text = "".join(lv)
        ts, meta = align.char_times(text, wav)
        info.append(dict(text=text, lines=lv, wav=wav, dur=dur_of(wav), t=ts, meta=meta))
    return levels, info


def find_t(li, needle, off):
    k = li["text"].find(needle)
    if k < 0:
        raise SystemExit(f"anchor「{needle}」喺呢級稿搵唔到：{li['text']}")
    return li["t"][k] + off


def piecewise(points, x):
    pts = sorted(points)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / max(1e-6, x1 - x0)
    return pts[-1][1] if x > pts[-1][0] else pts[0][1]


def fit(cfg, dry=False):
    fcfg = cfg["fit"]
    tpath = P(cfg, "timing")
    tim = json.load(open(tpath, encoding="utf-8"))
    levels, info = level_voice_info(cfg)
    report = []
    for key, sh in sorted(tim["shots"].items(), key=lambda kv: int(kv[0])):
        i = int(key)
        li = info[i]
        sc = fcfg["shots"].get(key, {})
        # 設計時刻（第一次跑會由舊 beats 抄落 design_beats，之後一直由佢計，唔會越改越歪）
        if "design_beats" not in sh:
            sh["design_beats"] = dict(sh["beats"])
            sh["design_dur"] = sh.get("design_dur", sh["dur"])
        for bk, bv in sc.get("extra_beats", {}).items():
            sh["design_beats"].setdefault(bk, bv)
        sh["design_beats"].update(sc.get("design_override", {}))
        for bk in sc.get("drop_beats", []):          # 新版唔再用嘅 beat
            sh["design_beats"].pop(bk, None)
        dd = sh["design_dur"]
        lead = sc.get("lead", fcfg["lead"])
        tail = sc.get("tail", fcfg["tail"])
        if "beats" in sc:                              # 固定時刻（鏡頭 3）
            beats = dict(sc["beats"])
            dur = sc.get("dur", lead + li["dur"] + tail)
            if "voice_at_beat" in sc:
                bk, needle, off = sc["voice_at_beat"]
                voice_at = beats[bk] - find_t(li, needle, 0.0) - off
            else:
                voice_at = lead
            voice_at = max(0.05, voice_at)
            dur = max(dur, voice_at + li["dur"] + 0.15)
        else:
            voice_at = lead
            dur = sc.get("dur", max(fcfg["min_dur"], lead + li["dur"] + tail))
            pts = [(0.0, 0.0), (dd, dur)]
            fixed = {}
            # anchor 三種寫法（2026-11-26 真聲版）：
            #   [字, 秒]             → 旁白講到嗰幾個字（鏡頭秒數）＋微調
            #   數字                  → 鏡頭第幾秒（固定）
            #   {"beat": 名, "off": 秒} → 另一個（之前已計）beat 再加減
            for bk, a in sc.get("anchors", {}).items():
                if bk not in sh["design_beats"]:
                    raise SystemExit(f"鏡頭 {key} 冇 beat「{bk}」（新 beat 要喺 extra_beats 登記）")
                if isinstance(a, (int, float)):
                    y = float(a)
                elif isinstance(a, dict):
                    if a["beat"] not in fixed:
                        raise SystemExit(f"鏡頭 {key}：anchor「{bk}」指去未計嘅 beat「{a['beat']}」")
                    y = fixed[a["beat"]] + a.get("off", 0.0)
                else:
                    needle, off = a
                    y = voice_at + find_t(li, needle, off)
                fixed[bk] = y
                pts.append((sh["design_beats"][bk], y))
            pts.sort()
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                if y1 < y0:
                    print(f"  ⚠ 鏡頭 {key}：anchor 次序打交叉（設計 {x0}→{x1}s，對旁白 {y0:.2f}→{y1:.2f}s），請檢查")
            beats = {bk: round(min(dur - 0.05, max(0.0, fixed[bk] if bk in fixed else piecewise(pts, bv))), 3)
                     for bk, bv in sh["design_beats"].items()}
        sh["dur"] = round(dur, 3)
        sh["beats"] = beats
        sh["follow_dur"] = False
        sh["voice_at"] = round(voice_at, 3)
        sh["voice_dur"] = round(li["dur"], 3)
        home = os.path.expanduser("~")
        sh["voice_file"] = ("~" + li["wav"][len(home):]) if li["wav"].startswith(home) else li["wav"]   # 唔寫死用戶名
        report.append((key, dur, voice_at, li["dur"], beats, li["meta"]["matched"], li["meta"]["total"]))
    tim["scale"] = 1.0
    tim["_fit"] = dict(at=time.strftime("%Y-%m-%d %H:%M"), voice=cfg["voice"].get("label", ""))
    tot = 0.0
    for key, dur, va, vd, beats, m, n in report:
        F = int(round(dur * tim["fps"]))
        tot += F / tim["fps"]
        print(f"鏡頭 {key}: {dur:5.2f}s（旁白 {va:.2f}s 起、長 {vd:.2f}s；Whisper 對到 {m}/{n} 字）  "
              + "  ".join(f"{k}={v:.2f}" for k, v in sorted(beats.items(), key=lambda kv: kv[1])))
    print(f"全片 {tot:.2f}s")
    if dry:
        return tim
    bdir = os.path.join(os.path.dirname(tpath), "_exp")
    os.makedirs(bdir, exist_ok=True)
    shutil.copy(tpath, os.path.join(bdir, f"timing_backup_{time.strftime('%Y%m%d_%H%M%S')}.json"))
    json.dump(tim, open(tpath, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("已寫", tpath)
    return tim


def suggest_cuts(cfg):
    v = cfg["voice"]
    src = v["file"] if os.path.isabs(v["file"]) else os.path.join(HERE, v["file"])
    levels = script_text.load(cfg["script"])
    text = "".join("".join(lv) for lv in levels)
    ts, meta = align.char_times(text, src)
    pos, cuts = 0, []
    for lv in levels:
        cuts.append(round(max(0.0, ts[pos] - 0.15), 2))
        pos += len("".join(lv))
    print(f"Whisper 對到 {meta['matched']}/{meta['total']} 字。建議 voice.cuts：")
    print(json.dumps(cuts))
    print("（要人手聽一次每個切位啱唔啱；唔啱就改數再跑 fit_timing.py）")


if __name__ == "__main__":
    c = load_cfg()
    if "--suggest-cuts" in sys.argv:
        suggest_cuts(c)
    else:
        fit(c, dry="--dry-run" in sys.argv)
