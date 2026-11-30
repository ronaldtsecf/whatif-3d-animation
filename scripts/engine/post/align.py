# 共用庫（post/align.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 用 Whisper 攞旁白每個字嘅時間（只攞時間，唔用佢聽出嚟嘅字）。
# 做法：Whisper（DTW 逐 token 時間）聽一次 → 同稿逐字對（difflib）→ 對唔到嘅字（例如稿寫「五百」、Whisper 寫「500」）
# 用前後對到嘅字插值。結果 cache 喺 post/_align/，聲檔或者稿一改就自動重聽。
import difflib
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import whatif_env  # noqa: E402

_LIB = os.path.dirname(os.path.abspath(__file__))
HERE = os.environ.get("WHATIF_POST") or os.getcwd()  # 集嘅 post/ 夾（config.json、_align、_voice 喺度）
CACHE = os.path.join(HERE, "_align")
WHISPER = whatif_env.WHISPER
MODEL = whatif_env.MODEL
PUNCT = set("，。？！、,.?!；;：:「」（）() ")


def norm_chars(s):
    """稿 → [(字, index)]，去標點空格，英文轉細楷。"""
    return [(c.lower(), i) for i, c in enumerate(s) if c not in PUNCT and not c.isspace()]


def _sha(*parts):
    h = hashlib.sha256()
    for p in parts:
        if os.path.exists(p):
            with open(p, "rb") as f:
                h.update(f.read())
        else:
            h.update(p.encode())
    return h.hexdigest()[:16]


def whisper_tokens(wav, prompt):
    """return [(text, onset_s)], speech_end_s；有 cache。"""
    os.makedirs(CACHE, exist_ok=True)
    key = _sha(wav, prompt or "-", "v2")
    base = os.path.join(CACHE, f"w_{key}")
    if not os.path.exists(base + ".json"):
        tmp = base + "_16k.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-ar", "16000", "-ac", "1", tmp], check=True)
        cmd = ["nice", "-n", "10", WHISPER, "-m", MODEL, "-l", "yue", "-ojf", "-nfa", "-dtw", "large.v3", "-t", "6",
               "-of", base, tmp]
        if prompt:
            cmd[-3:-3] = ["--prompt", prompt]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.remove(tmp)
    d = json.load(open(base + ".json"))
    toks = []
    end = 0.0
    for seg in d["transcription"]:
        for t in seg["tokens"]:
            tx = t["text"]
            if tx.startswith("[_") or t.get("t_dtw", -1) < 0:
                continue
            toks.append((tx, t["t_dtw"] / 100.0))
            end = max(end, t["offsets"]["to"] / 1000.0)
    return toks, end


def silences(wav, thresh_db=-35, min_d=0.12):
    out = subprocess.run(["ffmpeg", "-i", wav, "-af", f"silencedetect=n={thresh_db}dB:d={min_d}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", out)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", out)]
    return list(zip(st, en + [None] * (len(st) - len(en))))


PROMPTS = (None, "以下係廣東話，用繁體字。", "{text}")


def char_times(text, wav):
    """text（一級嘅稿，原樣）→ list，長度 = len(text)，每個字嘅開始秒數（標點跟前一個字）。
    Whisper 有時會漏句或者亂作（尤其俾咗成段稿做 prompt），所以試三種 prompt，揀對到最多字嗰次。"""
    best = None
    for pr in PROMPTS:
        r = _char_times(text, wav, pr.format(text=text) if pr else None)
        if best is None or r[1]["matched"] > best[1]["matched"]:
            best = r
        if r[1]["matched"] >= 0.9 * r[1]["total"]:
            break
    return best


def _char_times(text, wav, prompt):
    toks, end = whisper_tokens(wav, prompt)
    wchars, wtimes = [], []
    for i, (tx, t0) in enumerate(toks):
        t1 = toks[i + 1][1] if i + 1 < len(toks) else max(end, t0 + 0.2)
        cs = [c.lower() for c in tx if c not in PUNCT and not c.isspace()]
        for k, c in enumerate(cs):
            wchars.append(c)
            wtimes.append(t0 + (t1 - t0) * k / max(1, len(cs)))
    sc = norm_chars(text)
    a = [c for c, _ in sc]
    sm = difflib.SequenceMatcher(None, a, wchars, autojunk=False)
    t = [None] * len(sc)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            t[blk.a + k] = wtimes[blk.b + k]
    # 單調化（後面嘅字唔可以早過前面）
    last = -1
    for i in range(len(t)):
        if t[i] is not None:
            if t[i] < last:
                t[i] = None
            else:
                last = t[i]
    hit0 = [v is not None for v in t]          # 邊啲字係 Whisper 真係對到（其餘係插值），俾字幕對時表計信心
    # 插值
    sil = silences(wav)
    start = sil[0][1] if sil and sil[0][0] < 0.05 and sil[0][1] else 0.0
    known = [(i, v) for i, v in enumerate(t) if v is not None]
    if not known:
        known = [(0, start)]
    if known[0][0] != 0:
        known.insert(0, (0, min(start, known[0][1])))
    if known[-1][0] != len(t) - 1:
        known.append((len(t) - 1, max(known[-1][1], end - 0.25)))
    for (i0, v0), (i1, v1) in zip(known, known[1:]):
        for i in range(i0, i1 + 1):
            t[i] = v0 + (v1 - v0) * (i - i0) / max(1, i1 - i0)
    matched = sum(b.size for b in sm.get_matching_blocks())
    out = [None] * len(text)
    for (c, idx), v in zip(sc, t):
        out[idx] = v
    prev = t[0] if t else 0.0
    for i in range(len(out)):
        if out[i] is None:
            out[i] = prev
        prev = out[i]
    hit = [False] * len(text)
    for (c, idx), h in zip(sc, hit0):
        hit[idx] = h
    return out, dict(matched=matched, total=len(sc), speech_end=end, silences=sil, prompt=prompt, hit=hit)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, _LIB)
    import script_text
    levels = script_text.load(sys.argv[1])
    vdir = sys.argv[2]
    for i, lv in enumerate(levels):
        text = "".join(lv)
        ts, info = char_times(text, os.path.join(vdir, f"seg_{i}.wav"))
        print(i, f"對到 {info['matched']}/{info['total']} 字，講完 {info['speech_end']:.2f}s")
        pos = 0
        for ln in lv:
            print(f"   {ts[pos]:6.2f}  {ln}")
            pos += len(ln)
