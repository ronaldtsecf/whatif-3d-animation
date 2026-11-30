# 每集後製（由 scripts/template 抄嚟，呢個檔係呢集獨有）
# 每集要改：KW_YELLOW／KW_ORANGE／PROTECT（字幕重點字）、TRUE_CARD／WARN／LAB（牌字）、Overlay 入面份量牌同卡、
#           sfx_plan()（每個鏡頭嘅聲效表）。其餘（字幕排法、響度、混音）照用，唔好改大細（已定）。
#           字層開關喺 config.json "layers"：lab_until_level（實驗室示範牌顯示到第幾級，預設 1）、
#           hot5_max_right（右邊說明牌右緣上限，預設 930，避 IG 右邊掣）。
# 示範集 ep01 後製產線：八個鏡頭 mp4 ＋ 每級旁白 ＋ 稿 → 一條直度成片（字幕、份量牌、開場題目、安全提示、真事牌、
# 收尾留言問題、聲效、響度正常化）。
# 用法（喺 post 夾，用後製 Python（$PY））：
#   python build.py                # 出片 → out/樣片.mp4（解像度跟鏡頭 mp4，而家 480x854）
#   python build.py --stills       # 另外出 config.json「stills」講嘅 1080x1920 樣板圖（會叫 Blender 出嗰格）
#   python build.py --check        # 唔出片，只列字幕同聲效時間表、做檢查
#   python build.py --synth        # 全合成對照版（唔用真聲效、冇音樂）→ out/<out_name>_全合成對照.mp4
#   python build.py --audio-only   # 只出聲軌 out/_mix.wav、_mix_norm.wav，唔出片（可以同 --synth 一齊用）
# 真聲效＋背景音樂：共用庫 engine/post/sfx_real.py，設定喺 config.json 嘅 "sfx_real"（2026-11-27 起）。
# 字幕文字只由稿嚟（script_text.py）；Whisper 只用嚟攞時間（align.py）。
# 外觀數字（顏色、字幕大細、郁法）沿用原作者頻道嘅設定，想改就改下面「品牌數值」一段。
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))

def _expand_home(o):
    # 設定檔路徑用 ~ 寫，換機都用得；讀入時展開
    if isinstance(o, dict): return {k: _expand_home(v) for k, v in o.items()}
    if isinstance(o, list): return [_expand_home(v) for v in o]
    if isinstance(o, str) and o.startswith("~"): return os.path.expanduser(o)
    return o

ENGINE_POST = os.path.join(os.environ.get("WHATIF_ENGINE") or "__ENGINE__", "post")   # __ENGINE__：new_episode.sh 開集時換成真路徑
os.environ.setdefault("WHATIF_POST", HERE)
sys.path.insert(0, ENGINE_POST)
sys.path.insert(0, HERE)
import align         # noqa: E402
import fit_timing    # noqa: E402
import script_text   # noqa: E402
import sfx_synth     # noqa: E402
import sfx_real      # noqa: E402  真聲效（Mixkit）＋背景音樂；設定 config.json "sfx_real"
import ui_sfx        # noqa: E402  介面／剪接聲（pop、whoosh…）：冇 sfx_lib 就用程式合成


def _ui_catalog(cfg):
    """你自己嘅介面聲庫（config.json sfx_catalog）；冇就用 ui_sfx 嘅預設增益。"""
    p = cfg.get("sfx_catalog")
    if p and os.path.exists(p):
        return json.load(open(p, encoding="utf-8")).get("sounds", {})
    return {}

SR = sfx_synth.SR
OUT = os.path.join(HERE, "out")
NOVOICE = "--novoice" in sys.argv     # 冇旁白模式：唔讀聲、唔出字幕；其他字層同聲效照出（2026-11-26 搞笑版預覽用）
SYNTH = "--synth" in sys.argv         # 全合成對照（唔用真聲效、冇音樂）
AUDIO_ONLY = "--audio-only" in sys.argv   # 只出聲軌 out/_mix_norm.wav，唔出片
REAL = None                           # 主程式讀完 config 先設：sfx_real.load(cfg)；None＝全合成

# ---------------------------------------------------------------- 品牌數值（顏色、字幕；改做你自己頻道嘅色）
NAVY = (14, 31, 61)            # navy-ink #0E1F3D
ORANGE = (242, 137, 0)         # orange #F28900
CREAM = (251, 238, 218)        # cream #FBEEDA
YELLOW = (255, 232, 115)       # yellow-hl #FFE873
WHITE = (255, 255, 255)
# 字幕樣式
SUB_PX, SUB_W, SUB_OUTLINE, SUB_BOTTOM = 80, 700, 2, 480      # 80px 粗 700、2px 深藍描邊、距底 480px
SUB_MAX_UNITS, SUB_SOFT_UNITS, ASCII_W = 12.0, 11.0, 0.55     # 一行最多 12 格（中文 1、英數 0.55）；>11 格先拆
SHADOW = (0, 4, 10, 0.55)                                     # 0 4px 10px rgba(0,0,0,.55)
# 郁法（FRAME.md motion）：入場 0.45–0.65 秒 power3.out；出場 0.15–0.3 秒 power2.in
ENTER_S, EXIT_S = 0.5, 0.2

# 重點字（library.json text.keyword：一句最多一個、只變色唔放大；橙做主，數字同轉折用黃）
KW_YELLOW = ["一百三四十萬噸", "五百幾立方米", "五百幾公升", "五億立方米", "九至十噸", "一九四七年", "過百萬噸",
             "九十八度", "pH 十二", "三、二、一", "半公升", "一公斤", "一克", "一噸", "講真", "十二"]
KW_ORANGE = ["hydroxide ion", "flame colour", "Group one", "Group 1", "potassium", "paraffin oil", "density",
             "hydrogen", "sodium", "鎂離子", "pH", "鈉"]
PROTECT = KW_YELLOW + KW_ORANGE + ["石蠟油", "私家車", "立方米", "銀色波", "方糖", "水溫", "維港", "沉澱", "潮汐",
                                   "新聞片", "周圍走", "又鹼又熱", "防護罩", "實驗室", "金黃色", "down the group",
                                   "第一組", "一桶一桶", "嘶嘶聲", "老師", "示範", "reactive", "大概", "成個",
                                   "會唔會", "仲未", "大約"]
FORBID_END = ["如果", "因為", "所以", "但係", "而且", "或者", "即係", "例如", "包括", "只要", "雖然", "除非", "同"]
# 收尾留言問題（顯示做卡，同一句字幕唔再重複出）
CTA_Q, CTA_PILL = "下一集想我掉咩落維港？", "留言話我知"
# 2026-11-26 真聲版：原作者 實錄講法同卡字唔同（「下一集，你想我掉啲咩落維港呢？」「留言話我知啦」）→ 用開頭認句；卡字唔變
CTA_Q_LINE, CTA_PILL_LINE = "下一集", "留言話我知"
TRUE_CARD = "1947，美國，約 9 至 10 噸"
WARN = "危險，唔好試"
LAB = "只限老師喺實驗室示範"            # 2026-11-26 獨立審稿：舊句會誤導成學生有老師喺場就做得
NOTE5 = "網上常見數字"                  # 第 5 級「五億立方米」：冇官方來源，唔好畀人以為係官方數字
HOT5 = "呢度：又鹼又熱"                 # 第 5 級：整體幾乎冇變，但落鈉嗰個位局部又鹼又熱（錄音冇講，用標籤交代）
HOT5_TIP = (885, 950)                   # 落鈉位（蒸氣、水圈、紅魚）喺第 5 級近鏡畫面嘅位置（1080x1920，由 render 出嚟嘅格量；三角尖指住水圈下緣）


def P(cfg, k):
    v = cfg[k]
    return v if os.path.isabs(v) else os.path.normpath(os.path.join(HERE, v))


def units(s):
    return sum(ASCII_W if ord(c) < 128 else 1.0 for c in s)


# ================================================================ 時間線


def timeline(cfg):
    tim = json.load(open(P(cfg, "timing"), encoding="utf-8"))
    fps = tim["fps"]
    shots, t = [], 0.0
    for key in sorted(tim["shots"], key=int):
        sh = tim["shots"][key]
        dur = sh["dur"] * tim.get("scale", 1.0)
        F = int(round(dur * fps))
        k = dur / sh.get("design_dur", dur) if sh.get("follow_dur", True) else 1.0
        # 同 shots.py Shot.b() 一樣嘅計法：beat 落喺第幾格，再轉返秒
        beats = {b: (max(1, min(F, int(round(v * k * fps)) + 1)) - 1) / fps for b, v in sh["beats"].items()}
        shots.append(dict(i=int(key), start=t, F=F, dur=F / fps, beats=beats,
                          voice_at=sh.get("voice_at", cfg["fit"]["lead"]), voice_dur=sh.get("voice_dur")))
        t += F / fps
    return fps, shots, t


# ================================================================ 字幕


def clean_line(ln, base):
    """一句稿 → [(字, 稿入面 index)]：去句尾標點（問號保留），句中逗號變空格。"""
    s = ln.strip()
    chars = [(c, base + i) for i, c in enumerate(s)]
    while chars and chars[-1][0] in "，。、；：！,.":
        chars.pop()
    out = []
    for c, i in chars:
        if c == "，":
            out.append((" ", i))
        else:
            out.append((c, i))
    return out


def _inside_protected(s, k):
    for p in PROTECT:
        st = s.find(p)
        while st >= 0:
            if st < k < st + len(p):
                return True
            st = s.find(p, st + 1)
    return False


def split_chars(chars, limit=SUB_SOFT_UNITS):
    """長過 limit 格就拆兩半（揀最平均、唔拆英文字同重點詞、唔留「因為／同」喺句尾）；
    拆完每半只要唔超過硬上限 12 格就停。本身唔超過 12 格而拆出嚟會剩一截好短（<4.5 格）就唔拆。"""
    s = "".join(c for c, _ in chars)
    if units(s) <= limit:
        return [chars]
    best = None
    for k in range(1, len(chars)):
        a, b = s[k - 1], s[k]
        if ord(a) < 128 and ord(b) < 128 and a != " " and b != " ":
            continue                                   # 唔拆英文字中間
        if _inside_protected(s, k):
            continue
        A, B = s[:k].rstrip(" "), s[k:].lstrip(" ")
        ua, ub = units(A), units(B)
        sc = max(ua, ub) + (4 if min(ua, ub) < 3 else 0) + (1 if min(ua, ub) < 5.5 else 0)
        sc += 5 if any(A.endswith(t) for t in FORBID_END) else 0
        sc += 3 if B.startswith(("嘅", "啲")) else 0        # 2026-11-26：唔好下半句由「嘅」開頭
        sc -= 0.6 if (a == " " or b == " ") else 0
        if best is None or sc < best[0]:
            best = (sc, k)
    if best is None:
        return [chars]
    k = best[1]
    if units(s) <= SUB_MAX_UNITS and min(units(s[:k].rstrip(" ")), units(s[k:].lstrip(" "))) < 4.5:
        return [chars]
    A = chars[:k]
    B = chars[k:]
    while A and A[-1][0] == " ":
        A = A[:-1]
    while B and B[0][0] == " ":
        B = B[1:]
    return split_chars(A, SUB_MAX_UNITS) + split_chars(B, SUB_MAX_UNITS)


def keyword(text):
    for kw in KW_YELLOW:
        if kw in text:
            return (kw, YELLOW)
    for kw in KW_ORANGE:
        if kw in text:
            return (kw, ORANGE)
    return None


def build_cues(cfg, shots, levels, segs):
    cues = []
    for lv_i, (lines, wav) in enumerate(zip(levels, segs)):
        text = "".join(lines)
        ts, meta = align.char_times(text, wav)
        sh = shots[lv_i]
        T0 = sh["start"] + sh["voice_at"]
        vdur = fit_timing.dur_of(wav)
        parts, base = [], 0
        for ln in lines:
            for p in split_chars(clean_line(ln, base)):
                parts.append((p, ln.strip().rstrip("。，")))
            base += len(ln)
        lvl = []
        for j, (p, line) in enumerate(parts):
            txt = "".join(c for c, _ in p)
            idx = [i for c, i in p if c != " "]
            st, last = ts[idx[0]], ts[idx[-1]]
            conf = sum(1 for i in idx if meta["hit"][i]) / max(1, len(idx))   # Whisper 真係對到嘅字佔幾多（其餘插值）
            lvl.append(dict(level=lv_i, text=txt, st=st, last=last, line=line, conf=conf, v_st=st, v_last=last))
        # 2026-11-26 真聲版：原作者 講得快，好短嘅句（講唔夠 0.6 秒，例如「放心」）同下一句合埋一行（唔超過 12 格先合）
        j = 0
        while j + 1 < len(lvl):
            c, d = lvl[j], lvl[j + 1]
            mt = c["text"] + " " + d["text"]
            if d["st"] - c["st"] < 0.6 and units(mt) <= SUB_MAX_UNITS and not c["line"].startswith((CTA_Q_LINE, CTA_PILL_LINE)):
                n1, n2 = len(c["text"].replace(" ", "")), len(d["text"].replace(" ", ""))
                lvl[j] = dict(c, text=mt, last=d["last"], v_last=d["last"], conf=(c["conf"] * n1 + d["conf"] * n2) / (n1 + n2))
                del lvl[j + 1]
                continue
            j += 1
        for j, c in enumerate(lvl):
            if j + 1 < len(lvl):
                nst = lvl[j + 1]["st"]
                end = nst - 0.07 if nst - c["last"] < 0.9 else c["last"] + 0.55
            else:
                end = min(c["last"] + 0.6, vdur + 0.2)
            start = c["st"] - 0.05
            if end - start < 0.9:
                lim = lvl[j + 1]["st"] - 0.07 if j + 1 < len(lvl) else start + 0.9
                end = max(end, min(start + 0.9, lim))
            c["t0"], c["t1"] = T0 + start, T0 + end
            c["kw"] = keyword(c["text"])
            c["units"] = units(c["text"])
            c["card"] = lv_i == 7 and c["line"].startswith((CTA_Q_LINE, CTA_PILL_LINE))   # 收尾留言問題做卡，唔再出字幕
        cues += lvl
    return cues


def write_srt(cues, path):
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, "w", encoding="utf-8") as f:
        for n, c in enumerate(cues, 1):
            f.write(f"{n}\n{ts(c['t0'])} --> {ts(c['t1'])}\n{c['text']}\n\n")


# ================================================================ 疊字層


def ease_out3(x):
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def ease_in2(x):
    x = min(1.0, max(0.0, x))
    return x * x


class Fonts:
    def __init__(self, path):
        self.path = path
        self.cache = {}
        from fontTools.ttLib import TTFont
        self.cmap = set(TTFont(path).getBestCmap().keys())

    def get(self, px, weight):
        k = (int(round(px)), weight)
        if k not in self.cache:
            f = ImageFont.truetype(self.path, max(6, k[0]), layout_engine=ImageFont.Layout.RAQM)
            f.set_variation_by_axes([weight])
            self.cache[k] = f
        return self.cache[k]

    def missing(self, s):
        return sorted({c for c in s if not c.isspace() and ord(c) not in self.cmap})


def text_layer(fonts, segs, px, weight, s, stroke=0.0, stroke_col=NAVY, shadow=None, pad=None):
    """segs=[(字, 顏色)] → RGBA 圖（已縮放）＋ baseline 喺圖入面嘅 y。"""
    f = fonts.get(px * s, weight)
    sw = int(round(stroke * s))
    asc, desc = f.getmetrics()
    total = sum(f.getlength(t) for t, _ in segs)
    pad = int(round((pad if pad is not None else 16) * s)) + sw
    W, H = int(total) + 2 * pad + 2, asc + desc + 2 * pad
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = pad
    for t, col in segs:
        d.text((x, pad + asc), t, font=f, fill=col + (255,), anchor="ls", stroke_width=sw,
               stroke_fill=(stroke_col + (255,)) if sw else None)
        x += f.getlength(t)
    if shadow:
        dx, dy, blur, a = shadow
        m = img.split()[3].filter(ImageFilter.GaussianBlur(blur * s / 2))
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sh.putalpha(m.point(lambda v: int(v * a)))
        base = Image.new("RGBA", img.size, (0, 0, 0, 0))
        base.alpha_composite(sh, (int(dx * s), int(dy * s)))
        base.alpha_composite(img)
        img = base
    return img, pad + asc


def rounded(w, h, r, fill, s, outline=None, ow=0):
    img = Image.new("RGBA", (int(w * s), int(h * s)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, int(w * s) - 1, int(h * s) - 1), radius=int(r * s), fill=fill,
                        outline=outline, width=int(round(ow * s)) if outline else 0)
    return img


def drop_shadow(img, s, dy=6, blur=18, a=0.22):
    pad = int(blur * s)
    base = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad + int(dy * s)), (0, 0, 0, 0))
    m = Image.new("L", base.size, 0)
    m.paste(img.split()[3], (pad, pad + int(dy * s)))
    m = m.filter(ImageFilter.GaussianBlur(blur * s / 2)).point(lambda v: int(v * a))
    sh = Image.new("RGBA", base.size, NAVY + (0,))
    sh.putalpha(m)
    base.alpha_composite(sh)
    base.alpha_composite(img, (pad, pad))
    return base, pad


class Overlay:
    """全部疊字層。座標用 1080x1920 設計，按 s＝實際闊÷1080 縮放。"""

    def __init__(self, W, H, fonts, shots, cues, cards, total, layers=None):
        self.W, self.H, self.s = W, H, W / 1080.0
        self.fonts, self.shots, self.cues, self.cards, self.total = fonts, shots, cues, cards, total
        self.layers = layers or {}          # config.json "layers"：lab 牌顯示到第幾級、右邊說明牌右緣上限（2026-11-27 示範集）
        self.sprites = {}
        self.items = []
        self._plan()

    # ---------- 精靈圖
    def spr(self, key, fn):
        if key not in self.sprites:
            self.sprites[key] = fn()
        return self.sprites[key]

    def pill(self, n, text):
        """份量牌：沿用原作者頻道嘅膠囊牌樣（白色膠囊＋橙方章寫號碼＋深藍標題），尺寸按 9:16 放大少少。"""
        s = self.s

        def mk():
            # 2026-11-26 原作者：字太細睇唔到 → 放大；長標題自動縮到唔出界
            px = 104   # 2026-11-26 原作者：標籤仍然睇唔到（字幕冇問題）→ 只放大標籤
            while True:
                tl, base = text_layer(self.fonts, [(text, NAVY)], px, 800, s, pad=0)
                if 15 + 120 + 22 + tl.width / s + 38 <= 1020 or px <= 64:
                    break
                px -= 4
            nl, nbase = text_layer(self.fonts, [(str(n), WHITE)], 80, 900, s, pad=0)
            h, badge = 164, 120
            w = 15 + badge + 22 + tl.width / s + 38
            body = rounded(w, h, h / 2, WHITE + (255,), s)
            b = rounded(badge, badge, 14, ORANGE + (255,), s)
            b.alpha_composite(nl, (int((b.width - nl.width) / 2), int((b.height - nl.height) / 2)))
            body.alpha_composite(b, (int(15 * s), int((h - badge) / 2 * s)))
            body.alpha_composite(tl, (int((15 + badge + 22) * s), int((h * s - tl.height) / 2)))
            return drop_shadow(body, s)
        return self.spr(("pill", n, text), mk)

    def title(self, text, n_chars):
        s = self.s

        def mk():
            segs = [(c, ORANGE if c == "鈉" else WHITE) for c in text[:n_chars]]
            return text_layer(self.fonts, segs, 106, 900, s, stroke=3, shadow=SHADOW)
        return self.spr(("title", n_chars), mk)

    def chip(self, text, px, key):
        s = self.s

        def mk():
            tl, _ = text_layer(self.fonts, [(text, WHITE)], px, 700, s, pad=0)
            ic = int(px * 0.95)
            h = px + 18
            w = 14 + ic + 10 + tl.width / s + 18
            body = rounded(w, h, 12, NAVY + (int(255 * 0.86),), s)
            d = ImageDraw.Draw(body)
            cx, cy, r = (14 + ic / 2) * s, h / 2 * s, ic / 2 * s
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=ORANGE + (255,))
            ex, _ = text_layer(self.fonts, [("!", WHITE)], px * 0.8, 900, s, pad=0)
            body.alpha_composite(ex, (int(cx - ex.width / 2), int(cy - ex.height / 2)))
            body.alpha_composite(tl, (int((14 + ic + 10) * s), int((h * s - tl.height) / 2)))
            return body
        return self.spr(("chip", key), mk)

    def chip_tip(self, text, px, key, tip_x):
        """指住某個位嘅 chip（同 chip 一樣樣，頂部加一個細三角指去 tip_x，tip_x＝喺 chip 入面嘅 x，設計 px）。"""
        s = self.s

        def mk():
            body = self.chip(text, px, key + "_body")
            th, tw = 24, 34
            img = Image.new("RGBA", (body.width, body.height + int(th * s)), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            cx = min(max(tip_x, 30), body.width / s - 30) * s
            d.polygon([(cx, 0), (cx - tw / 2 * s, th * s + 1), (cx + tw / 2 * s, th * s + 1)], fill=NAVY + (int(255 * 0.86),))
            img.alpha_composite(body, (0, int(th * s)))
            return img
        return self.spr(("chiptip", key), mk)

    def chip_w(self, text, px):
        """chip 闊度（設計 px）。"""
        f = self.fonts.get(px, 700)
        return 14 + int(px * 0.95) + 10 + f.getlength(text) + 18

    def ig_right_report(self, y_band=(900, 1800)):
        """IG 右邊掣（大約 x≥950、y 900–1800，1080 寬設計座標）範圍入面嘅牌，右緣超過 layers.hot5_max_right（預設 930）
        就列出嚟（只提醒，唔改位、唔當失敗；牌大細已定，要郁先問 原作者）。返回 [(kind, 入場秒, 右緣)]。"""
        limit = float(self.layers.get("hot5_max_right", 930))
        out = []
        for it in self.items:
            if not it["fn"]:
                continue
            res = it["fn"]()
            sp, pad = res if isinstance(res, tuple) else (res, 0)
            a = np.asarray(sp.split()[3])
            cols, rows = np.where(a.max(axis=0) > 8)[0], np.where(a.max(axis=1) > 8)[0]
            if not len(cols):
                continue
            x = {"tr": it["x"] * self.s - sp.width + pad, "tl": it["x"] * self.s - pad}.get(
                it["anchor"], it["x"] * self.s - sp.width / 2)
            right = (x + cols[-1] + 1) / self.s
            y0, y1 = it["y"] - pad / self.s + rows[0] / self.s, it["y"] - pad / self.s + (rows[-1] + 1) / self.s
            if right > limit + 0.5 and y1 > y_band[0] and y0 < y_band[1]:
                out.append((it["kind"], it["t_in"], right))
        return out

    def sub(self, c):
        s = self.s

        def mk():
            t = c["text"]
            segs = [(t, WHITE)]
            if c["kw"]:
                kw, col = c["kw"]
                k = t.find(kw)
                segs = [x for x in ((t[:k], WHITE), (kw, col), (t[k + len(kw):], WHITE)) if x[0]]
            return text_layer(self.fonts, segs, SUB_PX, SUB_W, s, stroke=SUB_OUTLINE, shadow=SHADOW)
        return self.spr(("sub", c["text"], c["t0"]), mk)

    def true_card(self):
        """真事牌：沿用原作者頻道嘅證據牌樣（米色底、深藍框、名字條第二行用黃底標）——同想像畫面分得清。"""
        s = self.s

        def mk():
            tag, _ = text_layer(self.fonts, [("真事", WHITE)], 52, 900, s, pad=0)
            tl, _ = text_layer(self.fonts, [(TRUE_CARD, NAVY)], 62, 800, s, pad=0)
            tw = 22 + tag.width / s + 22
            h = 124
            w = 20 + tw + 22 + tl.width / s + 30
            body = rounded(w, h, 18, CREAM + (255,), s, outline=NAVY + (255,), ow=4)
            tg = rounded(tw, 80, 12, ORANGE + (255,), s)
            tg.alpha_composite(tag, (int((tg.width - tag.width) / 2), int((tg.height - tag.height) / 2)))
            body.alpha_composite(tg, (int(20 * s), int((h - 80) / 2 * s)))
            body.alpha_composite(tl, (int((20 + tw + 22) * s), int((h * s - tl.height) / 2)))
            return drop_shadow(body, s, a=0.3)
        return self.spr(("true",), mk)

    def cta_card(self):
        s = self.s

        def mk():
            tl, _ = text_layer(self.fonts, [(CTA_Q, WHITE)], 66, 900, s, pad=0)
            w = tl.width / s + 80
            h = 66 + 70
            body = rounded(w, h, 28, NAVY + (int(255 * 0.86),), s)
            body.alpha_composite(tl, (int((body.width - tl.width) / 2), int((body.height - tl.height) / 2)))
            return drop_shadow(body, s, a=0.3)
        return self.spr(("cta",), mk)

    def cta_pill(self):
        s = self.s

        def mk():
            tl, _ = text_layer(self.fonts, [(CTA_PILL, WHITE)], 60, 900, s, pad=0)
            h = 104
            w = tl.width / s + 84
            body = rounded(w, h, h / 2, ORANGE + (255,), s)
            body.alpha_composite(tl, (int((body.width - tl.width) / 2), int((body.height - tl.height) / 2)))
            return drop_shadow(body, s, a=0.3)
        return self.spr(("ctapill",), mk)

    # ---------- 時間表
    def add(self, kind, t_in, t_out, x, y, sprite_fn, anchor="tc", enter=True, exit_=True, dy=-24):
        self.items.append(dict(kind=kind, t_in=t_in, t_out=t_out, x=x, y=y, fn=sprite_fn, anchor=anchor,
                               enter=enter, exit=exit_, dy=dy))

    def _plan(self):
        sh = self.shots
        # 開場題目牌（第 0 級份量牌位置；打字機逐個字出，Black、白字、重點詞橙）
        title = self.cards[0]
        t_type = 0.2
        per = 0.11
        s0_end = sh[0]["start"] + sh[0]["dur"]
        self.title_text, self.t_type, self.per = title, t_type, per
        self.add("title", 0.15, s0_end, 540, 96, None, enter=False)
        # 份量牌
        # 2026-11-27 v2：換級唔好有空檔——舊牌喺切鏡後 0.15 秒先淡走、新牌喺切鏡前 0.05 秒開始落位（兩個重疊淡入淡出）；
        #   第 4 級「真事」插畫段收起份量牌（同真事牌數字打架），切返主場景先再出
        story4 = None
        if len(sh) > 4 and "story_in" in sh[4]["beats"]:
            story4 = (sh[4]["start"] + sh[4]["beats"]["story_in"], sh[4]["start"] + sh[4]["beats"]["story_out"])
        for i in range(1, len(sh)):
            if i < len(self.cards) and self.cards[i]:
                a = sh[i]["start"] - 0.05
                b = sh[i]["start"] + sh[i]["dur"] + (0.15 if i + 1 < len(sh) else 0)
                fn = (lambda n=i, tx=self.cards[i]: self.pill(n, tx))
                if i == 4 and story4:
                    self.add("pill", a, story4[0] + 0.02, 540, 92, fn)
                    self.add("pill", story4[1], b, 540, 92, fn)
                else:
                    self.add("pill", a, b, 540, 92, fn)
        # 安全提示（全片長期，唔好郁）＋ 實驗室提示（只喺老師示範份量嗰級）
        self.add("warn", 0.0, self.total + 1, 1044, 276, lambda: self.chip(WARN, 64, "warn"), anchor="tr",
                 enter=False, exit_=False)
        if len(sh) > 1:
            # 2026-11-27 示範集：事實階梯只係第 1 級（真係老師實驗室示範份量）先有呢個牌；之後收走，唔好令人以為
            #   大份量都喺實驗室做得。顯示到 layers.lab_until_level 級完（預設 1），下一級一切鏡就用牌本身 0.2 秒退場收走。
            k = min(int(self.layers.get("lab_until_level", 1)), len(sh) - 1)
            l_end = sh[k]["start"] + sh[k]["dur"]
            self.add("lab", sh[1]["start"] + 0.3, l_end, 1044, 372, lambda: self.chip(LAB, 50, "lab"), anchor="tr")
        # 2026-11-26 真聲版 第 5 級兩個新標籤（樣式沿用 chip）
        if len(sh) > 5 and self.cues:
            n5 = [c for c in self.cues if c["level"] == 5 and "五億" in c["text"]]
            if n5:
                # 擺喺左上（份量牌下面、安全提示左邊）：航拍嗰陣畫面中下係落鈉位粉紅，唔好遮住
                # 2026-11-27 v2：同嗰句字幕一齊出（入場淡入 0.5 秒，所以提早 0.2 秒開始），講完再留 1.5 秒
                self.add("note5", n5[0]["t0"] - 0.2, n5[-1]["t1"] + 1.5, 36, 284, lambda: self.chip(NOTE5, 50, "note5"),
                         anchor="tl")
        if len(sh) > 5 and "cut_back" in sh[5]["beats"]:
            b5 = sh[5]["beats"]
            # 2026-11-27 示範集：右緣唔超過 layers.hot5_max_right（預設 930；舊版去到 1060，會俾 IG 右邊掣遮），
            #   亦唔遮 mascot（佢喺畫面左邊）；三角尖 tx 跟住重計，仍然指住 HOT5_TIP。尖位出咗牌身就停低報錯。
            #   闊度用真係出到嘅牌身（chip_w 用字型估，會細過實際 2px 左右；示範集 用 chip_w，實際右緣係 932）
            w = self.chip(HOT5, 64, "hot5_body").width / self.s
            right = float(self.layers.get("hot5_max_right", 930))
            left = min(right - w, HOT5_TIP[0] - 60)
            tx = HOT5_TIP[0] - left
            if not (30 <= tx <= w - 30):
                raise SystemExit(f"右邊說明牌「{HOT5}」：三角尖 tx={tx:.0f} 超出牌身（闊 {w:.0f}），指唔到 HOT5_TIP，"
                                 f"改 config.json layers.hot5_max_right 或者縮短牌字")
            a = sh[5]["start"] + b5["cut_back"] + 0.3
            # 2026-11-27 v2：延長到 2.5 秒（鏡頭喺呢段近乎唔郁，_body.py shot5 嘅 ce；推鏡喺之後先開始）
            z = min(a + 2.5, sh[5]["start"] + sh[5]["dur"] - 0.6)
            self.add("hot5", a, z, left, HOT5_TIP[1] + 14, lambda tx=tx: self.chip_tip(HOT5, 64, "hot5", tx),
                     anchor="tl", dy=-16)
        # 真事牌：鏡頭 4 插畫段，由旁白講「一九四七年」起
        if len(sh) > 4:
            b = sh[4]["beats"]
            t47 = [c["t0"] for c in self.cues if c["level"] == 4 and "一九四七" in c["text"]]
            # 2026-11-27 v2：插畫一切入就有真事牌（舊版遲 0.5 秒）
            a = sh[4]["start"] + b.get("story_in", 0)
            z = sh[4]["start"] + b.get("story_out", sh[4]["dur"]) - 0.02
            self.add("true", a, z, 540, 380, self.true_card)
            self.true_in = a
        # 收尾留言問題（鏡頭 7 下半）
        q = [c for c in self.cues if c["card"] and c["line"].startswith(CTA_Q_LINE)]
        p = [c for c in self.cues if c["card"] and c["line"].startswith(CTA_PILL_LINE)]
        if q:
            self.add("cta", q[0]["t0"] - 0.1, self.total + 1, 540, 1060, self.cta_card, exit_=False, dy=30)
            self.cta_in = q[0]["t0"] - 0.1
        if p:
            self.add("ctapill", p[0]["t0"] - 0.05, self.total + 1, 540, 1236, self.cta_pill, exit_=False, dy=30)
            self.ctapill_in = p[0]["t0"] - 0.05
        if not q and len(sh) > 7 and "cta" in sh[7]["beats"]:
            # 冇旁白：留言卡跟鏡頭 7 嘅 cta beat 出
            a = sh[7]["start"] + sh[7]["beats"]["cta"]
            self.add("cta", a, self.total + 1, 540, 1060, self.cta_card, exit_=False, dy=30)
            self.add("ctapill", a + 0.6, self.total + 1, 540, 1236, self.cta_pill, exit_=False, dy=30)
            self.cta_in, self.ctapill_in = a, a + 0.6

    # ---------- 每格
    def state(self, t):
        out = []
        for it in self.items:
            if not (it["t_in"] <= t < it["t_out"]):
                continue
            a, dy = 1.0, 0.0
            if it["enter"]:
                e = ease_out3((t - it["t_in"]) / ENTER_S)
                a, dy = e, it["dy"] * (1 - e)
            if it["exit"] and t > it["t_out"] - EXIT_S:
                e = ease_in2((t - (it["t_out"] - EXIT_S)) / EXIT_S)
                a, dy = a * (1 - e), dy - 12 * e
            extra = None
            if it["kind"] == "title":
                n = int((t - self.t_type) / self.per) + 1
                n = max(0, min(len(self.title_text), n))
                if n == 0:
                    continue
                extra = n
                if t > it["t_out"] - EXIT_S:
                    e = ease_in2((t - (it["t_out"] - EXIT_S)) / EXIT_S)
                    a, dy = 1 - e, -12 * e
            out.append((id(it), round(a, 2), round(dy, 1), extra))
        for c in self.cues:
            if c["t0"] <= t < c["t1"] and not c["card"]:
                out.append(("sub", c["t0"]))
        return tuple(out)

    def render(self, t):
        W, H, s = self.W, self.H, self.s
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        byid = {id(it): it for it in self.items}
        for st in self.state(t):
            if st[0] == "sub":
                c = next(c for c in self.cues if c["t0"] == st[1])
                sp, base = self.sub(c)
                x = int(540 * s - sp.width / 2)
                y = int((1920 - SUB_BOTTOM) * s - base)      # 字嘅 baseline 擺喺距底 480px
                img.alpha_composite(sp, (max(0, x), y))
                continue
            it = byid[st[0]]
            a, dy, extra = st[1], st[2], st[3]
            if it["kind"] == "title":
                full, _ = self.title(self.title_text, len(self.title_text))
                sp, base = self.title(self.title_text, extra)
                x = int(540 * s - full.width / 2)
                y = int((it["y"] + dy) * s)
            else:
                res = it["fn"]()
                sp, pad = res if isinstance(res, tuple) else (res, 0)
                if it["anchor"] == "tr":
                    x = int(it["x"] * s - sp.width + pad)
                elif it["anchor"] == "tl":
                    x = int(it["x"] * s - pad)
                else:
                    x = int(it["x"] * s - sp.width / 2)
                y = int((it["y"] + dy) * s - pad)
            if a < 0.999:
                sp = sp.copy()
                al = np.asarray(sp.split()[3], dtype=np.float32) * a
                sp.putalpha(Image.fromarray(al.astype(np.uint8)))
            img.alpha_composite(sp, (x, y)) if x >= 0 and y >= 0 else img.paste(sp, (x, y), sp)
        return img


# ================================================================ 聲


def read_audio(path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def write_wav(path, x):
    from scipy.io import wavfile
    wavfile.write(path, SR, x.astype(np.float32))


def lufs(x):
    tmp = os.path.join(OUT, "_lufs.wav")
    write_wav(tmp, x)
    out = subprocess.run(["ffmpeg", "-i", tmp, "-af", "ebur128", "-f", "null", "-"], capture_output=True,
                         text=True).stderr
    os.remove(tmp)
    import re
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", out)
    return float(m[-1]) if m else -70.0


def rms_db(x):
    a = np.abs(x)
    act = x[a > np.max(a) * 0.03] if np.max(a) > 0 else x
    return 20 * np.log10(np.sqrt(np.mean(act ** 2)) + 1e-9)


def sfx_plan(cfg, shots, cues, ov):
    """聲效時間表：每粒對返鏡頭 beats。lib＝介面聲（ui_sfx 合成，或者你自己 sfx_lib）；synth＝畫面聲合成（有真聲就換）。"""
    cat = _ui_catalog(cfg)
    ev = []

    def lib(name, t, why, gain=None):
        g = cat.get(name, {}).get("gain_db", ui_sfx.GAIN_DB.get(name, -6.0))
        ev.append(dict(src="lib", name=name, t=t, gain=g if gain is None else gain, why=why))

    def syn(name, t, level, why, **kw):
        ev.append(dict(src="synth", name=name, t=t, level=level, why=why, kw=kw))

    def bed(name, t0, t1, level, why, **kw):
        if t1 - t0 > 0.2:
            ev.append(dict(src="bed", name=name, t=t0, t1=t1, level=level, why=why, kw=kw))

    def xtra(name, t, why, **kw):
        # 合成版冇嘅真聲（聲效庫 catalog 嘅 extra，例如 stars、sad_trombone）；全合成或者缺檔就唔加
        if REAL and REAL.has(name):
            ev.append(dict(src="file", name=name, t=t, why=why, kw=kw))

    S = {s["i"]: s for s in shots}
    B = lambda i, b: S[i]["start"] + S[i]["beats"][b]                          # noqa: E731
    end = lambda i: S[i]["start"] + S[i]["dur"]                               # noqa: E731
    total = shots[-1]["start"] + shots[-1]["dur"]
    bed("harbour_amb", 0.0, total, -44, "海旁環境底聲（全片，插畫段收細）")
    lib("typing-long", ov.t_type, "開場題目牌打字機（配聲）")
    for i in range(1, len(shots)):
        if i < len(ov.cards) and ov.cards[i]:
            lib("pop", S[i]["start"] + 0.05, f"份量牌 {i} 彈出（卡彈出）")
    # ---- 2026-11-26 搞笑版：每個笑位配聲（beats 跟 shots/timing.json；合成聲係頂位，見 sfx_synth.py）
    F = lambda i, b, fr: B(i, b) + fr / 24.0                                 # noqa: E731
    if 0 in S:
        for k in range(5):
            lib("click", S[0]["start"] + 0.25 + 0.38 * k, "鏡頭 0 踮腳行（腳步）", gain=-14)
        for k in range(3):
            lib("whoosh-short", F(0, "snap", 2 + 8 * k), "鏡頭 0 頭快速擰左擰右", gain=-12)
        syn("slide_whistle", B(0, "freeze"), -20, "鏡頭 0 俾阿伯望到，定格（freeze）", up=True, d=0.35)
        syn("whistle_tune", F(0, "freeze", 8), -22, "鏡頭 0 扮冇事吹口哨（freeze → uncle_back）",
            d=max(0.6, B(0, "uncle_back") - B(0, "freeze") - 0.3))
        lib("sparkle", F(0, "reveal", 16), "鏡頭 0 攞返粒鈉出嚟奸笑（星星）")
    if 1 in S:
        syn("splash_small", B(1, "land"), -22, "鏡頭 1 米粒落水（land）")
        bed("hiss", B(1, "land") + 0.1, end(1) - 0.1, -31, "鏡頭 1 嘶嘶聲（land → 尾）", intensity=0.7)
        syn("splash_small", F(1, "melt", 24), -27, "鏡頭 1 魚彈出水面", seed=5)
        bed("hiss", B(1, "hiss") - 0.1, B(1, "hiss") + 0.5, -22, "鏡頭 1 嘶一大聲（嚇親）", intensity=2.0, seed=9)
        syn("slide_whistle", F(1, "hiss", 2), -19, "鏡頭 1 mascot 嚇到彈起", up=True)
        syn("boing", F(1, "hiss", 16), -24, "鏡頭 1 落地震")
        syn("slide_whistle", B(1, "dizzy"), -22, "鏡頭 1 頭轉到暈", up=False, d=0.8)
        xtra("stars", B(1, "dizzy"), "鏡頭 1 頭頂星星（暈）")
        syn("flutter", F(1, "gull", -14), -27, "鏡頭 1 海鷗飛落欄杆", d=0.7)
        syn("squawk", F(1, "gull", 14), -24, "鏡頭 1 海鷗 judge 佢", n=1)
        b1 = S[1]["beats"]
        if "cut_peer" in b1:
            # 2026-11-26 真聲版新笑位
            for fr in (4, 11):
                lib("click", F(1, "cut_peer", fr), "鏡頭 1 伏低研究、揚眉", gain=-17)
            lib("pop", B(1, "hiss") + 1.25, "鏡頭 1 頭頂彈出問號（點解呢？）", gain=-15)
            bed("hiss", B(1, "cut_hot"), B(1, "cut_face"), -27, "鏡頭 1 貼近水面：放熱、冒熱氣", intensity=1.3, seed=21)
            for k, b in enumerate(("scold1", "scold2", "promise")):
                syn("squawk", F(1, b, 2), -21, f"鏡頭 1 海鷗啄佢教訓（{b}）", n=2, seed=31 + k)
                syn("flutter", F(1, b, 1), -28, "鏡頭 1 海鷗拍翼", d=0.4, seed=41 + k)
            syn("slide_whistle", F(1, "scold1", 2), -25, "鏡頭 1 俾人教訓、縮膊", up=False, d=0.35)
            for k in range(4):
                lib("click", F(1, "promise", 9 + 10 * k), "鏡頭 1 拼命點頭", gain=-19)
    if 2 in S:
        syn("whoosh", F(2, "toss", 10), -28, "鏡頭 2 拋方糖粒", d=0.4)
        if "cut_point" in S[2]["beats"]:
            lib("whoosh-short", F(2, "cut_point", 1), "鏡頭 2 企直扮老師篤起手指", gain=-13)
            for k in range(3):
                lib("key-press", B(2, "wag") + 0.21 * k * 2, "鏡頭 2 搖手指（唔係 hydrogen）", gain=-16)
            lib("sparkle", F(2, "cut_flame2", 4), "鏡頭 2 返去伏低、星星眼", gain=-15)
        syn("splash_small", B(2, "land"), -21, "鏡頭 2 方糖粒落水（land）")
        bed("hiss", B(2, "land") + 0.1, B(2, "pop"), -29, "鏡頭 2 嘶嘶聲（land → pop）")
        syn("fire_ignite", B(2, "ignite"), -20, "鏡頭 2 著火（ignite）")
        bed("crackle", B(2, "ignite") + 0.2, B(2, "pop"), -31, "鏡頭 2 火噼啪（ignite → pop）")
        syn("pok", B(2, "pop"), -11, "鏡頭 2「卜」（pop，定格＋閃白）")
        syn("flutter", F(2, "pop", 2), -24, "鏡頭 2 海鷗嚇到甩毛飛走", d=0.9)
        syn("squawk", F(2, "pop", 4), -22, "鏡頭 2 海鷗驚叫", n=2)
        for k, fr in enumerate((14, 24)):
            lib("click", F(2, "pop", fr), "鏡頭 2 呆住眨眼", gain=-16)
        for k in range(3):
            lib("click", F(2, "clap", 6 + 6 * k), "鏡頭 2 拍手扮冇事", gain=-9)
        syn("cough", B(2, "cough"), -20, "鏡頭 2 咳出一啖黑煙")
    if 3 in S:
        syn("whoosh", B(3, "land") - 0.5, -27, "鏡頭 3 一舊鈉掟出去（land 前）", d=0.5)
        syn("splash_big", B(3, "land"), -22, "鏡頭 3 一公斤落水（land）", d=1.0)
        bed("hiss", B(3, "land") + 0.1, B(3, "boom"), -27, "鏡頭 3 大舊嘶嘶（land → boom）", intensity=1.6)
        bed("crackle", B(3, "land") + 0.4, B(3, "boom"), -31, "鏡頭 3 火（land → boom）")
        syn("whistle_tune", B(3, "whistle"), -21, "鏡頭 3 轉身吹口哨扮冇事", d=max(0.6, B(3, "boom") - B(3, "whistle") - 0.05))
        syn("boom", B(3, "boom"), -12, "鏡頭 3 大爆炸（boom，定格＋閃白）")
        syn("slide_whistle", F(3, "boom", 3), -21, "鏡頭 3 mascot 吹飛", up=True, d=0.5)
        syn("thud", F(3, "boom", 15), -18, "鏡頭 3 跌坐地")
        syn("drops", F(3, "boom", 12), -25, "鏡頭 3 碎片水花跌返落嚟", n=9, d=2.2)
        syn("slide_whistle", F(3, "boom", 17), -24, "鏡頭 3 暈（頭頂星星）", up=False, d=0.7)
        xtra("stars", F(3, "boom", 17), "鏡頭 3 頭頂星星（暈）")
        lib("click", F(3, "blink", 4), "鏡頭 3 白眼眨（一）", gain=-14)
        lib("click", F(3, "blink", 13), "鏡頭 3 白眼眨（二）", gain=-14)
        syn("cough", F(3, "cough", 3), -19, "鏡頭 3 咳出一啖黑煙")
        syn("flop", B(3, "hat"), -22, "鏡頭 3 阿伯草帽跌落佢個頭")
    if 4 in S:
        lib("click", F(4, "press", 17), "鏡頭 4 撳大紅掣", gain=-4)
        syn("hydraulic", B(4, "tip"), -27, "鏡頭 4 泥頭車升斗（tip）", d=1.2)
        syn("scrape", B(4, "land") - 0.5, -30, "鏡頭 4 鈉塊滑落（land 前）")
        syn("splash_big", B(4, "land"), -18, "鏡頭 4 一噸落水（land）")
        syn("column_roar", B(4, "column"), -17, "鏡頭 4 水柱衝上天（column，定格＋閃白；真聲版收細，唔好蓋過『水柱衝上天』）")
        syn("slide_whistle", B(4, "cut_back") + 0.1, -23, "鏡頭 4 望上（有嘢跌落嚟）", up=False, d=0.5)
        syn("splash_big", B(4, "splash"), -17, "鏡頭 4 一大嚿水淋落佢度", d=0.9, seed=5)
        syn("clang", B(4, "fish"), -16, "鏡頭 4 條魚撞中頭盔")
        syn("flop", B(4, "fish") + 0.15, -22, "鏡頭 4 條魚喺頭盔頂撻吓撻吓", seed=3)
        syn("clang", B(4, "shoe"), -18, "鏡頭 4 舊鞋撻中頭盔", seed=4)
        syn("thud", F(4, "shoe", 12), -24, "鏡頭 4 舊鞋彈落地")
        if "story_in" in S[4]["beats"]:
            si, so = B(4, "story_in"), B(4, "story_out")
            lib("whoosh-cinematic", si - 0.25, "轉去「真事」插畫（章節級轉場，全片只用一次）")
            lib("ping", ov.true_in, "真事牌出（數字資料卡）")
            fi, fo = int(round(S[4]["beats"]["story_in"] * 24)) + 1, int(round(S[4]["beats"]["story_out"] * 24)) + 1
            for k, f0 in enumerate(barrel_starts(fi, fo)):
                t = S[4]["start"] + (f0 + 29 + 2 * k - 1) / 24.0
                if t < so:
                    syn("muffled_boom", t, -27, f"插畫：第 {k + 1} 個桶爆（vignette.py 計法）", seed=k)
            lib("whoosh-short", so - 0.1, "由插畫切返維港")
        syn("pfft", F(4, "spit", 3), -20, "鏡頭 4 噴返啖水出嚟")
        if "wring" in S[4]["beats"] and B(4, "story_in") - B(4, "wring") > 0.7:
            syn("drops", F(4, "wring", 6), -26, "鏡頭 4 甩頭甩走啲水（水滴）", n=10, d=max(0.5, B(4, "story_in") - B(4, "wring") - 0.3))
    if 5 in S:
        syn("air_rise", B(5, "rise"), -30, "鏡頭 5 鏡頭升高（rise → aerial）",
            d=max(1.0, B(5, "aerial") - B(5, "rise")))
        b5 = S[5]["beats"]
        if "cut_back" in b5:
            # 2026-11-26 v4：第 5 級笑位重做——期待 → 維港當佢冇到過（蟋蟀聲）→ 熱水魚 → 攤手
            lib("sparkle", F(5, "lean", 2), "鏡頭 5 星星眼等大事發生", gain=-14)
            bed("cricket", B(5, "pink_gone"), B(5, "fish") - 0.05, -29, "鏡頭 5 蟋蟀聲：粉紅散晒、乜都冇發生（笑位）")
            if REAL and REAL.has("sad_trombone"):     # 真聲版：洩氣用長號代替滑音笛（唔疊）；缺檔就跌返合成
                xtra("sad_trombone", B(5, "deflate"), "鏡頭 5 洩氣（期待 → 呆滯）：維港冇反應")
            else:
                syn("slide_whistle", B(5, "deflate"), -24, "鏡頭 5 洩氣（期待 → 呆滯）", up=False, d=0.7)
            syn("splash_small", B(5, "fish"), -23, "鏡頭 5 熱水魚彈出水面")
            syn("boing", F(5, "fish", 3), -27, "鏡頭 5 佢彈一彈、擰頭望")
            syn("splash_small", F(5, "fish_dive", 9), -27, "鏡頭 5 魚翻身插返落水游走", seed=7)
            syn("quack", F(5, "fish_dive", 14), -26, "鏡頭 5 鴨仔呱呱（悠閒飄過）")
            bed("cricket", B(5, "shrug") + 0.1, end(5) - 0.05, -30, "鏡頭 5 攤手望鏡頭：蟋蟀聲再嚟", seed=33)
            lib("click", B(5, "blink"), "鏡頭 5 眨眼", gain=-16)
            syn("flop", F(5, "blink", 3), -27, "鏡頭 5 頭盔頂條魚撻尾（補刀）", seed=9)
        elif "flash" in b5:
            for fr in (0, 6, 30, 70):
                if F(5, "flash", fr) < end(5):
                    lib("click", F(5, "flash", fr), "鏡頭 5 遠處路人影相（閃光燈）", gain=-15)
    if 6 in S:
        t = S[6]["start"] + 0.25
        while t < B(6, "look_up") - 0.1:
            lib("key-press", t, "鏡頭 6 撳計數機", gain=-12)
            t += max(0.15, 0.22 - 0.03 * (t - S[6]["start"]))
        cw = B(6, "cut_wide")
        for k in range(3):
            lib("key-press", F(6, "cut_low", 4) + 0.36 * k, f"鏡頭 6 數「{'三二一'[k]}」點頭", gain=-11)
        lib("riser", cw - 1.4, "鏡頭 6 抬頭望（揭曉前鋪排）")
        syn("ship_horn", cw + 0.05, -19, "鏡頭 6 貨船笛（揭曉大貨船，cut_wide）")
        syn("slide_whistle", B(6, "jaw"), -20, "鏡頭 6 下巴跌", up=False, d=0.7)
        syn("thud", F(6, "jaw", 13), -24, "鏡頭 6 計數機跌落地")
        lib("impact", F(6, "recalc", 10), "鏡頭 6 掩面（啪）", gain=-10)
    if 7 in S:
        lib("whoosh-short", B(7, "turn"), "鏡頭 7 轉身望鏡頭", gain=-10)
        if "think" in S[7]["beats"]:
            lib("sparkle", F(7, "think", 41), "鏡頭 7 托下巴諗 → 叮！諗到", gain=-12)
        lib("sparkle", B(7, "reveal"), "鏡頭 7 由袋攞出更大嚿（星星眼）")
        syn("boing", B(7, "raise") + 0.3, -24, "鏡頭 7 舉高（過衝回彈）")
        syn("flutter", F(7, "raise", 6), -26, "鏡頭 7 海鷗見到即刻飛走", d=0.8)
        syn("squawk", F(7, "raise", 8), -24, "鏡頭 7 海鷗驚叫", n=1)
    if hasattr(ov, "cta_in"):
        lib("chime", ov.cta_in, "收尾留言問題卡（正面收尾）")
    if hasattr(ov, "ctapill_in"):
        lib("pop", ov.ctapill_in, "「留言話我知」膠囊彈出")
    # 字幕重點字：數字（黃）先落輕手 pop（−13 dB）；同其他聲相隔 ≥0.6 秒、重點字之間相隔 ≥2.5 秒，免得太密
    last = -99
    for c in cues:
        if not c["kw"] or c["kw"][1] != YELLOW or c["card"]:
            continue
        t = c["t0"]
        near = any(abs(e["t"] - t) < 0.6 for e in ev if e["src"] != "bed")
        if near or t - last < 4.0:
            continue
        lib("pop", t, f"重點字「{c['kw'][0]}」", gain=cat["pop"]["gain_db_by_event"]["caption:keyword"])
        last = t
    ev.sort(key=lambda e: e["t"])
    return ev


def prep_voice(wav):
    """真人旁白基本處理（2026-11-26）：高通 80 Hz 去低頻隆隆聲、輕微壓縮令大細聲平均啲（唔去齒音）。"""
    d = os.path.join(OUT, "_voice_proc")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, os.path.basename(wav))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-af",
                    "highpass=f=80:poles=2,acompressor=threshold=-22dB:ratio=2.5:attack=8:release=140:knee=4:makeup=2",
                    "-ar", str(SR), "-ac", "1", out], check=True)
    return out


def barrel_starts(f_in, f_out, n=6):
    """同 shots/vignette.py barrel_starts 一樣：插畫段每個桶開始滾嘅格（第 k 個桶喺 f0+29+2k 格爆）。"""
    if f_out - f_in < 120:
        return [f_in + 4 + k * 9 for k in range(4)]
    first, last = f_in + 10, f_out - 46
    return [int(round(first + (last - first) * k / (n - 1))) for k in range(n)]


def _dip_gain(e, x, dips):
    """config sfx_real.fx_dips（2026-11-27 示範集）：呢粒聲名啱、又同時間窗重疊，就按全片時間逐個取樣收細
    （窗外 ramp 秒淡入淡出；唔移時間點、唔刪聲；喺旁白壓低之前做）。冇 fx_dips 就原封不動。"""
    if not dips:
        return x
    tt = e["t"] + np.arange(len(x)) / SR
    gdb = np.zeros(len(x))
    for names, a, b, db, r in dips:
        if e["name"] not in names or tt[-1] < a - r or tt[0] > b + r:
            continue
        gdb += db * np.clip(np.minimum((tt - (a - r)) / r, ((b + r) - tt) / r), 0, 1)
        e.setdefault("dip", []).append(f"{db:+.1f}dB {a:.2f}–{b:.2f}")
    return x * 10 ** (gdb / 20) if gdb.any() else x


def mix_audio(cfg, shots, segs, ev, total, story=None, dips=None):
    n = int((total + 0.5) * SR)
    voice = np.zeros(n, np.float32)
    for sh, wav in zip(shots, segs or []):
        x = read_audio(prep_voice(wav))
        p = int((sh["start"] + sh["voice_at"]) * SR)
        voice[p:p + len(x)] += x[:max(0, n - p)]
    if segs:
        lv = lufs(voice)
        voice *= 10 ** ((-16.0 - lv) / 20)
    fx = np.zeros(n, np.float32)
    beds = np.zeros(n, np.float32)
    libdir = cfg.get("sfx_lib") or ""
    for e in ev:
        p = int(e["t"] * SR)
        if p >= n:
            continue
        if e["src"] == "lib":
            p_lib = os.path.join(libdir, e["name"] + ".wav") if libdir else ""
            x = (read_audio(p_lib) if p_lib and os.path.exists(p_lib) else ui_sfx.make(e["name"])) * 10 ** (e["gain"] / 20)
            tgt = fx
        elif e["src"] == "file":                      # 合成版冇嘅真聲（xtra）
            x, e["real"] = REAL.render(e, None)
            tgt = fx
        elif e["src"] == "synth":
            x = sfx_synth.BANK[e["name"]](**e.get("kw", {}))
            x = x * 10 ** ((e["level"] - rms_db(x)) / 20)
            if REAL and REAL.has(e["name"]):          # 換真聲：響度對齊呢粒合成聲（保留合成版校好嘅相對大細）
                x, e["real"] = REAL.render(e, x)
            tgt = fx
        else:
            d = e["t1"] - e["t"]
            x = sfx_synth.BEDS[e["name"]](d, **e.get("kw", {}))
            x = x * 10 ** ((e["level"] - rms_db(x)) / 20)
            if REAL and REAL.has(e["name"]):
                x, e["real"] = REAL.render(e, x)
            tgt = beds
            if e["name"] == "harbour_amb" and story:
                g = np.ones_like(x)
                a, b = int((story[0] - e["t"]) * SR), int((story[1] - e["t"]) * SR)
                g[max(0, a):max(0, b)] = 0.15
                x = x * g
        x = _dip_gain(e, x, dips)
        x = x[:n - p]
        tgt[p:p + len(x)] += x.astype(np.float32)
    # 旁白時聲效壓低（ducking）：旁白包絡 > 門檻 → 聲效 −12 dB、底聲 −8 dB（起 30ms、收 300ms）
    # （2026-11-26 真聲版：由 −9／−6 加深——Whisper 聽成片時，水柱、蟋蟀位有幾句被聲效蓋到聽錯）
    env = np.abs(voice)
    win = int(0.03 * SR)
    env = np.convolve(env, np.ones(win) / win, mode="same")
    on = (env > 10 ** (-38 / 20)).astype(np.float32)
    g = np.zeros_like(on)
    att, rel = 1 - np.exp(-1 / (0.03 * SR)), 1 - np.exp(-1 / (0.3 * SR))
    # 向量化近似：先 max-filter 延長 0.15 秒，再平滑
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    on = maximum_filter1d(on, int(0.15 * SR))
    g = uniform_filter1d(on, int(0.12 * SR))
    duck_fx = 10 ** (-12 * g / 20)
    duck_bed = 10 ** (-8 * g / 20)
    mix = voice + fx * duck_fx + beds * duck_bed
    return mix, voice, fx * duck_fx + beds * duck_bed


def _measure_i(path):
    import re
    m = subprocess.run(["ffmpeg", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True,
                       text=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", m)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", m)[-1])


def loudnorm(src, dst, target, limit_db=-2.0):
    """響度正常化：量 → 加增益 → 限幅 → 再量再微調。
    （純 loudnorm linear 模式會因為爆炸嘅峰值而加唔夠，所以用限幅器頂住峰值。）
    2026-11-26：上一版峰值 −0.5 dBTP（限幅器只睇取樣點、AAC 編碼後又會衝高）→ 改喺 4 倍取樣率限幅（近似真峰值），
    限幅線 −2.0；出片後再量，超過 −1.5 dBTP 就降低限幅線重做（build() 入面）。"""
    gain = 0.0
    for _ in range(8):
        af = (f"aresample={SR * 4},volume={gain:.2f}dB,"
              f"alimiter=limit={10 ** (limit_db / 20):.4f}:attack=2:release=80:level=false,aresample={SR}")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-af", af, "-ar", str(SR), "-ac", "2",
                        "-c:a", "pcm_f32le", dst], check=True)
        i, pk = _measure_i(dst)
        if abs(i - target) < 0.3:
            break
        gain += (target - i) * 1.8          # 限幅器會食走部分增益，所以每次加多啲
    print(f"響度：{i:.1f} LUFS（目標 {target}），峰值 {pk:.1f} dBTP，加咗 {gain:.1f} dB（限幅線 {limit_db} dB）")


# ================================================================ 主程式


def prepare(cfg):
    levels = script_text.load(cfg["script"])
    cards = script_text.cards(cfg["script"])
    fps, shots, total = timeline(cfg)
    if NOVOICE:
        return levels, cards, None, fps, shots, total, []
    segs = fit_timing.voice_segments(cfg, len(levels))
    for sh, wav in zip(shots, segs):
        d = fit_timing.dur_of(wav)
        if sh["voice_dur"] is not None and abs(d - sh["voice_dur"]) > 0.05:
            raise SystemExit(f"鏡頭 {sh['i']} 嘅旁白長 {d:.2f}s，同 timing.json 記低嘅 {sh['voice_dur']}s 唔同："
                             f"換咗聲就先跑 python fit_timing.py，再重出鏡頭（shots/render_all.sh）")
        if sh["voice_at"] + d > sh["dur"] + 0.01:
            print(f"⚠ 鏡頭 {sh['i']}：旁白（{sh['voice_at']:.2f}+{d:.2f}s）長過鏡頭 {sh['dur']:.2f}s")
    cues = build_cues(cfg, shots, levels, segs)
    return levels, cards, segs, fps, shots, total, cues


def checks(cfg, levels, cards, cues, fonts, ev, shots):
    ok = True
    print("\n== 檢查 ==")
    # 1. 字幕同稿逐字對（去標點空格）
    strip = lambda s: "".join(c for c in s if c not in "，。？！、：,.?! ")    # noqa: E731
    for i, lv in enumerate(levels):
        a = strip("".join(lv))
        b = strip("".join(c["text"] for c in cues if c["level"] == i))
        if a != b:
            ok = False
            print(f"✗ 第 {i} 級字幕同稿唔一樣：\n   稿：{a}\n   字幕：{b}")
    print("✓ 字幕逐字對稿（去標點）" if ok else "")
    # 2. 每句闊度
    for c in cues:
        if c["units"] > SUB_MAX_UNITS:
            ok = False
            print(f"✗ 字幕太長 {c['units']:.1f} 格：{c['text']}")
        if c["t1"] - c["t0"] > 3.05 and not c["card"]:
            print(f"  （提示）字幕顯示 {c['t1'] - c['t0']:.1f}s 長過 3 秒：{c['text']}")
    # 3. 缺字
    alltext = "".join(c["text"] for c in cues) + "".join(x for x in cards if x) + TRUE_CARD + WARN + LAB + CTA_Q + CTA_PILL + NOTE5 + HOT5
    miss = fonts.missing(alltext)
    if miss:
        ok = False
        print("✗ 字體冇呢啲字（會變方格）：", miss)
    else:
        print("✓ 字體齊字（冇方格）")
    # 4. 字幕重疊
    for a, b in zip(cues, cues[1:]):
        if b["t0"] < a["t1"] - 0.01:
            print(f"✗ 字幕重疊：{a['text']} / {b['text']}")
            ok = False
    n_disc = sum(1 for e in ev if e["src"] != "bed")
    dur = shots[-1]["start"] + shots[-1]["dur"]
    print(f"聲效：{n_disc} 粒（每分鐘 {n_disc / dur * 60:.1f} 粒）＋ {sum(1 for e in ev if e['src'] == 'bed')} 條底聲")
    return ok


def print_tables(cues, ev, shots):
    print("\n== 字幕 ==")
    for c in cues:
        kw = f"  [{c['kw'][0]}]" if c["kw"] else ""
        tag = "（做卡，唔出字幕）" if c["card"] else ""
        print(f"{c['t0']:6.2f}–{c['t1']:6.2f}  L{c['level']}  {c['text']}{kw}{tag}")
    print("\n== 聲效時間表（t＝全片秒數） ==")
    for e in ev:
        src = {"lib": "介面聲", "synth": "頂位合成", "bed": "頂位合成底聲", "file": "真聲"}[e["src"]]
        if REAL and REAL.has(e["name"]):
            src = REAL.label(e["name"])
        span = f"–{e['t1']:.2f}" if e["src"] == "bed" else ""
        print(f"{e['t']:6.2f}{span:8s} {e['name']:16s} {src:8s} {e['why']}")


def build(cfg, do_video=True):
    os.makedirs(OUT, exist_ok=True)
    levels, cards, segs, fps, shots, total, cues = prepare(cfg)
    fonts = Fonts(cfg["font"])
    shots_dir = P(cfg, "shots_dir")
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", os.path.join(shots_dir, "out", "shot_0.mp4")],
                           capture_output=True, text=True).stdout.strip()
    W, H = [int(x) for x in probe.split(",")]
    ov = Overlay(W, H, fonts, shots, cues, cards, total, cfg.get("layers"))
    sh4 = shots[4] if len(shots) > 4 else None
    story = (sh4["start"] + sh4["beats"]["story_in"], sh4["start"] + sh4["beats"]["story_out"]) \
        if sh4 and "story_in" in sh4["beats"] else None
    ev = sfx_plan(cfg, shots, cues, ov)
    print_tables(cues, ev, shots)
    ok = checks(cfg, levels, cards, cues, fonts, ev, shots) if not NOVOICE else True
    for kind, t_in, right in ov.ig_right_report():      # 只提醒：IG 右邊掣範圍入面右緣出界嘅牌
        print(f"⚠ 牌「{kind}」（{t_in:.2f} 秒起）右緣 x={right:.0f}，超過 {ov.layers.get('hot5_max_right', 930)}，"
              f"可能俾 IG 右邊掣遮；牌大細已定，要郁先問 原作者")
    write_srt(cues, os.path.join(OUT, "字幕.srt"))
    write_sfx_table(ev, os.path.join(OUT, "聲效時間表.txt"))
    if not do_video:
        return ok
    t0 = time.time()
    # ---- 聲
    dips = REAL.fx_dips(shots, cues) if REAL else None      # config sfx_real.fx_dips（冇寫就空）
    for names, a, b, db, r in dips or []:
        print(f"fx_dips：{a:.2f}–{b:.2f} 秒 {db:+.1f} dB → {', '.join(sorted(names))}")
    mix, voice, fxb = mix_audio(cfg, shots, segs, ev, total, story, dips)
    write_sfx_table(ev, os.path.join(OUT, "聲效時間表.txt"))     # 再寫一次：今次有真聲嘅 Mixkit 編號同增益
    music = None
    if REAL:
        music, minfo = REAL.music(voice, total, shots)
        if music is not None:
            print(f"背景音樂（{minfo['label']}）：原曲 {minfo['base_lufs']:.1f} LUFS，基本增益 {minfo['g0']:.1f} dB，"
                  f"講嘢位再自動收細 {minfo['n_fix']} 格")
            np.save(os.path.join(OUT, "_music.npy"), music[:int(total * SR)].astype(np.float32))
    np.save(os.path.join(OUT, "_voice.npy"), voice[:int(total * SR)])
    if music is not None:                          # 有音樂 → 立體聲（旁白、聲效 L=R，音樂保留立體聲）
        st = np.stack([mix, mix], axis=1)[:len(music)] + music[:len(mix)]
        write_wav(os.path.join(OUT, "_mix.wav"), st[:int(total * SR)])
    else:
        write_wav(os.path.join(OUT, "_mix.wav"), mix[:int(total * SR)])
    loudnorm(os.path.join(OUT, "_mix.wav"), os.path.join(OUT, "_mix_norm.wav"), cfg["loudness_lufs"])
    if AUDIO_ONLY:
        return ok
    # ---- 畫
    lst = os.path.join(OUT, "_concat.txt")
    with open(lst, "w") as f:
        for sh in shots:
            f.write(f"file '{os.path.join(shots_dir, 'out', f'shot_{sh['i']}.mp4')}'\n")
    N = sum(sh["F"] for sh in shots)
    vid = os.path.join(OUT, "_video.mp4")
    cmd = ["nice", "-n", "10", "ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
           "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
           "-filter_complex", "[0:v]setpts=PTS-STARTPTS[b];[b][1:v]overlay=0:0:format=auto,format=yuv420p[v]",
           "-map", "[v]", "-frames:v", str(N), "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-r", str(fps),
           vid]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last_key, last_bytes = None, None
    for k in range(N):
        t = k / fps
        key = ov.state(t)
        if key != last_key:
            last_bytes = ov.render(t).tobytes()
            last_key = key
        pr.stdin.write(last_bytes)
    pr.stdin.close()
    pr.wait()
    final = os.path.join(OUT, out_name(cfg))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", vid, "-i", os.path.join(OUT, "_mix_norm.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    "-movflags", "+faststart", final], check=True)
    print(f"\n出咗 {final}（{N} 格，{N / fps:.2f} 秒，用咗 {time.time() - t0:.0f} 秒）")
    i, pk = _measure_i(final)
    lim = -2.0
    for _ in range(3):                       # AAC 之後真峰值超過 −1.5 dBTP → 降低限幅線重做聲軌
        if pk <= -1.5:
            break
        lim -= (pk + 1.5) + 0.2
        loudnorm(os.path.join(OUT, "_mix.wav"), os.path.join(OUT, "_mix_norm.wav"), cfg["loudness_lufs"], limit_db=lim)
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", vid, "-i", os.path.join(OUT, "_mix_norm.wav"),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                        "-movflags", "+faststart", final], check=True)
        i, pk = _measure_i(final)
    print(f"成片（AAC 之後）響度：{i:.1f} LUFS，峰值 {pk:.1f} dBTP")
    if not NOVOICE:
        write_align_md(cues, shots, voice, os.path.join(OUT, "字幕對時表.md"), (i, pk))
    return ok


def write_align_md(cues, shots, voice, path, loud):
    """字幕對時表：每句字幕出現／消失時間、Whisper 對到幾多字（信心）、出現同消失嗰刻有冇聲（粗查早過／遲過把聲）。"""
    env = np.abs(voice)
    win = int(0.02 * SR)
    env = np.convolve(env, np.ones(win) / win, mode="same")
    th = 10 ** (-40 / 20)

    def speech(a, b):
        a, b = max(0, int(a * SR)), max(0, int(b * SR))
        return bool(b > a and np.max(env[a:b]) > th)
    rows = []
    for c in cues:
        lv = c["level"]
        T0 = shots[lv]["start"] + shots[lv]["voice_at"]
        notes = []
        if c["conf"] < 0.5:
            notes.append("Whisper 對唔到大部分字，時間係用前後句插值")
        elif c["conf"] < 0.85:
            notes.append("部分字插值")
        if not speech(c["t0"], c["t0"] + 0.35):
            notes.append("⚠ 出字後 0.35 秒內冇聲（可能早過把聲）")
        if speech(c["t1"] + 0.05, c["t1"] + 0.25) and not any(d["t0"] <= c["t1"] + 0.25 and d is not c and d["t0"] > c["t0"]
                                                              for d in cues):
            notes.append("⚠ 收字後仲有聲（可能早收）")
        if c["card"]:
            notes.append("做留言卡，唔出字幕")
        rows.append((lv, c["text"], c["t0"], c["t1"], c["v_st"], c["conf"], "；".join(notes)))
    with open(path, "w", encoding="utf-8") as f:
        f.write("# 示範集 ep01 真聲版預覽 v1：字幕對時表\n\n")
        f.write("字幕字只用實錄稿；時間用 Whisper large-v3（-l yue）聽原作者收緊版錄音逐字對。"
                "「信心」＝呢句入面 Whisper 真係對到嘅字佔幾多（其餘按前後對到嘅字插值）。"
                "「段內」＝喺嗰級錄音入面第幾秒開始講。\n\n")
        f.write(f"成片響度 {loud[0]:.1f} LUFS，真峰值 {loud[1]:.1f} dBTP。\n\n")
        f.write("| # | 級 | 字幕 | 出現（全片秒） | 消失 | 段內 | 信心 | 備註 |\n|---|---|---|---|---|---|---|---|\n")
        for n, (lv, tx, a, b, v, cf, nt) in enumerate(rows, 1):
            f.write(f"| {n} | {lv} | {tx} | {a:.2f} | {b:.2f} | {v:.2f} | {cf * 100:.0f}% | {nt} |\n")
    print("字幕對時表 →", path)


def stills(cfg):
    """1080x1920 樣板圖：叫 Blender 出指定格，再疊同一套字層。"""
    levels, cards, segs, fps, shots, total, cues = prepare(cfg)
    fonts = Fonts(cfg["font"])
    ov = Overlay(1080, 1920, fonts, shots, cues, cards, total, cfg.get("layers"))
    shots_dir = P(cfg, "shots_dir")
    sd = os.path.join(OUT, "stills")
    os.makedirs(sd, exist_ok=True)
    for st in cfg.get("stills", []):
        sh = shots[st["shot"]]
        if st["at"][0] == "cue":
            c = [c for c in cues if c["level"] == st["shot"] and st["at"][1] in c["text"]][0]
            t = c["t0"] + st["at"][2]
        elif st["at"][0] == "beat":
            t = sh["start"] + sh["beats"][st["at"][1]] + st["at"][2]
        else:
            t = sh["start"] + sh["dur"] + st["at"][1]
        f = int(round((t - sh["start"]) * fps)) + 1
        t = sh["start"] + (f - 1) / fps
        raw = os.path.join(sd, f"{st['name']}_raw.png")
        print(f"樣板圖 {st['name']}：鏡頭 {st['shot']} 第 {f} 格（全片 {t:.2f}s）")
        subprocess.run(["nice", "-n", "10", os.environ.get("BLENDER") or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender", "-b", "-t", "6", "-P",
                        os.path.join(shots_dir, "shots.py"), "--", "--shot", str(st["shot"]), "--still", "--frame",
                        str(f), "--out", raw], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        bg = Image.open(raw).convert("RGBA")
        bg.alpha_composite(ov.render(t))
        jpg = os.path.join(sd, f"{st['name']}.jpg")
        for q in (90, 85, 80, 75, 70, 60):
            bg.convert("RGB").save(jpg, quality=q)
            if os.path.getsize(jpg) < 500 * 1024:
                break
        print("  →", jpg, os.path.getsize(jpg) // 1024, "KB")


def out_name(cfg):
    n = cfg.get("out_name_novoice" if NOVOICE else "out_name", "樣片.mp4")
    return n.replace(".mp4", "_全合成對照.mp4") if SYNTH else n


def write_sfx_table(ev, path):
    """聲效時間表：時間、完結（底聲）、事件類、來源（介面聲／合成／Mixkit 編號）、增益、峰值、響度、用途。"""
    with open(path, "w", encoding="utf-8") as f:
        f.write("時間\t完結\t類\t來源\t增益dB\t峰值dBFS\t響度LUFS\t用途\n")
        for e in ev:
            src = {"lib": "介面聲", "synth": "頂位合成", "bed": "頂位合成底聲", "file": "真聲"}[e["src"]]
            g = pk = lm = ""
            if "real" in e:
                r = e["real"]
                src = r["file"] + ("（底聲）" if e["src"] == "bed" else "") + ("（封頂）" if r["capped"] else "")
                g, pk, lm = f"{r['gain']:.1f}", f"{r['peak']:.1f}", f"{r['lm']:.1f}"
            elif e["src"] == "lib":
                g = f"{e['gain']:.1f}"
            else:
                g = f"rms {e.get('level', '')}"
            t1 = f"{e['t1']:.2f}" if "t1" in e else ""
            why = e["why"] + (f"（另收細 {'、'.join(e['dip'])}）" if e.get("dip") else "")
            f.write(f"{e['t']:.2f}\t{t1}\t{e['name']}\t{src}\t{g}\t{pk}\t{lm}\t{why}\n")


def contact_sheet(cfg, every=1.0, cols=12):
    """全片 contact sheet：每 every 秒抽一格、左上角寫秒數。"""
    final = os.path.join(OUT, out_name(cfg))
    jpg = os.path.join(OUT, "contact_sheet.jpg")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", final],
                               capture_output=True, text=True).stdout)
    n = int(dur / every) + 1
    rows = (n + cols - 1) // cols
    font = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
    vf = (f"fps=1/{every},scale=180:-1,drawtext=fontfile='{font}':text='%{{pts\\:hms}}':x=4:y=4:fontsize=13:"
          f"fontcolor=white:box=1:boxcolor=black@0.6,tile={cols}x{rows}")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", final, "-vf", vf, "-frames:v", "1", "-q:v", "4", jpg],
                   check=True)
    print("contact sheet →", jpg)


if __name__ == "__main__":
    c = _expand_home(json.load(open(os.path.join(HERE, "config.json"), encoding="utf-8")))
    REAL = sfx_real.load(c, force_off=SYNTH)      # 冇開、--synth → None（全合成）；缺檔嘅類自動用返合成
    print("聲效：" + ("全合成（--synth 或者 sfx_real.enabled＝false）" if REAL is None else
                     f"真聲效庫 {REAL.dir}" + (f"；缺 {len(REAL.missing)} 粒用返合成" if REAL.missing else "")))
    if "--stills" in sys.argv:
        stills(c)
    elif "--check" in sys.argv:
        build(c, do_video=False)
    elif "--sheet" in sys.argv:
        contact_sheet(c)
    else:
        build(c)
        if not AUDIO_ONLY:
            contact_sheet(c)
