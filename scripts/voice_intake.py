#!/usr/bin/env python3
"""第 6→7 站錄音收件：搵最新嘅語音備忘錄，認係稿包邊一條，查有冇錄完。

錄音通常喺 Mac「語音備忘錄」（唔喺 iCloud Drive），標題多數係地點名，要轉字先認到係邊集，又要查有冇錄完。呢個程式一次過做：列出 → 抄出嚟 → 轉頭尾 → 對稿包 → 標「可能未錄完」。
唔開集、唔改任何稿；開唔開集由主線按報告決定。

用法：
  python3 voice_intake.py <稿包.md> [--days 2] [--limit 6] [--out $WHATIF_HOME/_inbox-YYYY-MM-DD]
  python3 voice_intake.py <稿包.md> --file 某錄音.m4a      # 唔經語音備忘錄，直接認一個檔

稿包格式：每條「## 第 N 條｜題目」，下面「旁白約 X 秒」，正文到「（停三秒）」為止（例如 `錄音稿包.md`）。

判斷：
- 認集：頭 40 秒轉字，同每條稿開頭 300 字比「兩字詞」重疊，最高分嗰條＝認到；最高同第二高差唔遠就標「要人睇」。
- 錄完未：尾 35 秒轉字同嗰條稿最後 200 字比重疊，或者聽到「留言」（收尾句）＝有講到尾；冇就標「可能未錄完」（例如一條 62 秒停喺第二級嘅錄音）。
  有講到尾但原錄（連重講）< 稿旁白 × 1.2 → 提示「可能跳咗段」（例如原錄 81 秒、稿 83 秒；正常大約係稿嘅 1.5 至 2 倍）。
- 稿包以外嘅錄音（例如示範集 ep01）都會硬配一條，用 --days 限住只睇錄稿之後嘅錄音，報告要人眼睇頭段轉字。
- Whisper 一律 -mc 0（唔加會重複同一句、變簡體）。
"""
import glob
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import datetime as dt

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "engine"))
import whatif_env  # noqa: E402
WHISPER = whatif_env.WHISPER
MODEL = whatif_env.MODEL
VM_DIR = os.path.expanduser("~/Library/Group Containers/group.com.apple.VoiceMemos.shared/Recordings")
APPLE_EPOCH = dt.datetime(2001, 1, 1)
# 簡繁常見字對照（Whisper 有時出簡體；只做比對用）
S2T = str.maketrans("么为乐会个们来时这说点发样里后过还没变成冰气么钟头罗级碳谁对觉应开问题实验长车铁门风热温体镜让给带写记学吗呢嘛话该认员钱买卖东车电视脑书读听见观间问", "麼為樂會個們來時這說點發樣裏後過還沒變成冰氣麼鐘頭羅級碳誰對覺應開問題實驗長車鐵門風熱溫體鏡讓給帶寫記學嗎呢嘛話該認員錢買賣東車電視腦書讀聽見觀間問")


def opt(name, default):
    if name in sys.argv:
        return sys.argv[sys.argv.index(name) + 1]
    return default


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def dur(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout
    return float(out.strip() or 0)


def transcribe(src, start, length, tmp):
    run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(max(0, start)), "-t", str(length), "-i", src,
         "-ar", "16000", "-ac", "1", tmp])
    out = run([WHISPER, "-m", MODEL, "-l", "yue", "-mc", "0", "-nt", "-f", tmp]).stdout
    return re.sub(r"\s+", "", out)


def norm(s):
    s = s.translate(S2T)
    return re.sub(r"[^\w]", "", s).lower()


def bigrams(s):
    s = norm(s)
    return {s[i:i + 2] for i in range(len(s) - 1)}


def overlap(a, b):
    A, B = bigrams(a), bigrams(b)
    return len(A & B) / max(1, len(A))


def load_pack(path):
    md = open(os.path.expanduser(path), encoding="utf-8").read()
    items = []
    for m in re.finditer(r"^## 第 (\d+) 條｜(.+?)$(.*?)(?=^## |\Z)", md, re.S | re.M):
        n, title, body = int(m.group(1)), m.group(2).strip(), m.group(3)
        sec = re.search(r"旁白約\s*(\d+)\s*秒", body)
        body = body.split("（停三秒）")[0]
        lines = [ln for ln in body.splitlines()
                 if ln.strip() and not ln.startswith(">") and not ln.startswith("**") and ln.strip() != "---"]
        text = "".join(lines)
        items.append(dict(n=n, title=title, secs=int(sec.group(1)) if sec else None, head=text[:300], tail=text[-200:]))
    if not items:
        raise SystemExit(f"稿包搵唔到「## 第 N 條｜題目」：{path}")
    return items


def voice_memos(days, limit):
    db = os.path.join(VM_DIR, "CloudRecordings.db")
    if not os.path.exists(db):
        raise SystemExit(f"搵唔到語音備忘錄資料庫 {db}（呢部機冇開語音備忘錄同步？）")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = con.execute("select ZDATE, ZDURATION, ZPATH, ZENCRYPTEDTITLE from ZCLOUDRECORDING "
                       "where ZPATH is not null order by ZDATE desc limit ?", (limit,)).fetchall()
    since = dt.datetime.now() - dt.timedelta(days=days)
    out = []
    for d, du, p, t in rows:
        when = (dt.datetime(2001, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(seconds=d or 0)).astimezone().replace(tzinfo=None)
        if when < since:
            continue
        f = os.path.join(VM_DIR, p)
        out.append(dict(when=when, title=t or "", path=f, ok=os.path.exists(f)))
    return out


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("--"):
        print(__doc__)
        sys.exit(1)
    pack = load_pack(sys.argv[1])
    today = dt.date.today().isoformat()
    outdir = os.path.expanduser(opt("--out", os.path.join(whatif_env.HOME, f"_inbox-{today}")))
    os.makedirs(outdir, exist_ok=True)
    tmp = os.path.join(outdir, "_tmp16k.wav")
    if "--file" in sys.argv:
        f = os.path.expanduser(opt("--file", ""))
        recs = [dict(when=dt.datetime.fromtimestamp(os.path.getmtime(f)), title=os.path.basename(f), path=f, ok=os.path.exists(f))]
    else:
        recs = voice_memos(float(opt("--days", 2)), int(opt("--limit", 6)))
    if not recs:
        print("呢幾日冇新語音備忘錄。")
        return
    report = []
    for r in recs:
        if not r["ok"]:
            print(f"⚠️ {r['when']:%m-%d %H:%M}「{r['title']}」檔未同步落本機（{r['path']}），跳過")
            continue
        base = os.path.splitext(os.path.basename(r["path"]))[0]
        local = os.path.join(outdir, base + os.path.splitext(r["path"])[1])
        if not os.path.exists(local):
            shutil.copy2(r["path"], local)
        d = dur(local)
        head = transcribe(local, 0, 40, tmp)
        tail = transcribe(local, d - 35, 35, tmp)
        scores = sorted(((overlap(head, it["head"]), it) for it in pack), key=lambda x: -x[0])
        best, it = scores[0]
        second = scores[1][0] if len(scores) > 1 else 0
        tail_sc = overlap(tail, it["tail"])
        ratio = d / it["secs"] if it["secs"] else None
        flags = []
        if best < 0.15 or best - second < 0.05:
            flags.append("認集唔肯定，要人睇頭段轉字")
        ended = tail_sc >= 0.12 or "留言" in norm(tail)
        if not ended:
            flags.append(f"可能未錄完：尾段對唔到稿收尾、冇「留言」句（原錄 {d:.0f} 秒，稿旁白約 {it['secs']} 秒）")
        elif ratio is not None and ratio < 1.2:
            flags.append(f"有講收尾，但原錄 {d:.0f} 秒連重講都唔夠稿旁白 {it['secs']} 秒 1.2 倍，可能跳咗段：開集後逐級對稿")
        row = dict(錄音時間=f"{r['when']:%Y-%m-%d %H:%M}", 備忘錄標題=r["title"], 本機副本=local, 秒數=round(d, 1),
                   認到=f"第 {it['n']} 條｜{it['title']}", 頭段分=round(best, 2), 第二高=round(second, 2),
                   尾段分=round(tail_sc, 2), 長度比=round(ratio, 2) if ratio else None,
                   頭段轉字=head[:80], 尾段轉字=tail[-80:], 警告=flags)
        report.append(row)
    if os.path.exists(tmp):
        os.remove(tmp)
    json.dump(report, open(os.path.join(outdir, "收件報告.json"), "w"), ensure_ascii=False, indent=1)
    for row in report:
        mark = "⚠️" if row["警告"] else "✅"
        print(f"{mark} {row['錄音時間']}「{row['備忘錄標題']}」{row['秒數']} 秒 → {row['認到']}"
              f"（頭 {row['頭段分']}／第二 {row['第二高']}；尾 {row['尾段分']}；長度比 {row['長度比']}）")
        for w in row["警告"]:
            print(f"     ・{w}")
        print(f"     頭：{row['頭段轉字']}")
        print(f"     尾：{row['尾段轉字']}")
    print(f"抄咗去 {outdir}；報告 收件報告.json")


if __name__ == "__main__":
    main()
