# 共用庫（post/sfx_real.py）：真聲效（Mixkit）＋背景音樂。
# 改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
#
# 三樣嘢分開擺：
#   聲效庫定義（邊類聲用邊粒 Mixkit、剪位、點截點循環、封頂、音樂曲目、每個檔嘅 sha256）
#       → repo 嘅 assets/sfx-real/catalog.json；來源同授權 → 同夾 SOURCES.md
#   聲檔本身（處理好嘅 wav＋原始 Mixkit mp3）
#       → 每部機 $WHATIF_HOME/sfx-real/（唔入 Git；Mixkit 授權唔准單獨再分發聲檔，所以每個用家用 --fetch 自己下載）
#   每集用法（開唔開、揀邊首音樂、靜場收音樂、逐類微調、fx_dips 某段時間某類聲另外收細）
#       → 集夾 post/config.json 嘅 "sfx_real"
#
# 聲效表入面嘅合成聲（synth／bed）有對應類就換真聲，冇對應（海鷗叫 squawk、船笛 ship_horn、拋嘢 whoosh）或者
# 本機缺檔就自動用返合成。一個掣切返全合成：config sfx_real.enabled＝false，或者 build.py --synth。
#
# 指令（用後製 Python，$PY）：
#   $PY sfx_real.py --verify          # 本機聲檔齊唔齊、sha256 啱唔啱（缺嘅會講邊粒、會跌返合成）
#   $PY sfx_real.py --fetch           # 由 Mixkit 官網下載原檔（只補缺），剪好，再 verify
#   $PY sfx_real.py --list            # 每粒處理後長度、峰值、最大瞬時響度
#   $PY sfx_real.py --prep --out 夾   # 由 original/ 原檔重新剪（改咗 catalog 剪位先要）；寫去 --out，唔會覆蓋庫
#   $PY sfx_real.py --manifest        # 重計 catalog.json 嘅 files（換咗聲檔之後）
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import whatif_env  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
CATALOG = os.environ.get("WHATIF_SFX_CATALOG") or os.path.join(SKILL, "assets", "sfx-real", "catalog.json")
SR = 48000


def _exp(o):
    if isinstance(o, dict): return {k: _exp(v) for k, v in o.items()}
    if isinstance(o, list): return [_exp(v) for v in o]
    if isinstance(o, str) and o.startswith("~"): return os.path.expanduser(o)
    return o


def catalog():
    return _exp(json.load(open(CATALOG, encoding="utf-8")))


def lib_dir(cat, ep=None):
    """本機聲檔夾：每集 sfx_real.dir ＞ 環境變數 WHATIF_SFX_REAL ＞ $WHATIF_HOME/sfx-real。"""
    return os.path.expanduser((ep or {}).get("dir") or os.environ.get("WHATIF_SFX_REAL")
                              or cat.get("dir") or os.path.join(whatif_env.HOME, "sfx-real"))


def load(cfg, force_off=False):
    """cfg＝每集 post/config.json（已展開 ~）。返回 Real；冇開／--synth／冇 catalog 就返回 None（全合成）。"""
    ep = cfg.get("sfx_real") or {}
    if force_off or not ep.get("enabled", False):
        return None
    if not os.path.exists(CATALOG):
        print(f"⚠ 搵唔到真聲效庫定義 {CATALOG}：全部用合成聲")
        return None
    return Real(catalog(), ep)


def _read(path, ch=1):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", str(ch), "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).copy()
    return x.reshape(-1, ch) if ch > 1 else x


def _write(path, x):
    from scipy.io import wavfile
    wavfile.write(path, SR, x.astype(np.float32))


# ---------------------------------------------------------------- 響度（ITU BS.1770 K 加權）

_K1 = ([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
_K2 = ([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])


def kpow(x):
    """K 加權後嘅平方（單聲道；立體聲就兩聲道相加）。"""
    if x.ndim == 2:
        return sum(kpow(x[:, c]) for c in range(x.shape[1]))
    y = signal.lfilter(*_K1, x)
    y = signal.lfilter(*_K2, y)
    return y * y


def lm_max(x):
    """最大瞬時響度（400ms 窗）LUFS。短過 400ms 嘅聲當補零。"""
    p = kpow(x)
    w = int(0.4 * SR)
    if len(p) < w:
        p = np.concatenate([p, np.zeros(w - len(p))])
    c = np.convolve(p, np.ones(w) / w, mode="valid")
    return -0.691 + 10 * np.log10(np.max(c) + 1e-12)


def l_mean(x):
    """成段平均響度（唔 gate）LUFS：底聲用。"""
    return -0.691 + 10 * np.log10(np.mean(kpow(x)) + 1e-12)


def peak_db(x):
    return 20 * np.log10(np.max(np.abs(x)) + 1e-12)


def momentary(x, hop=0.1):
    """每 hop 秒一個 400ms 瞬時響度（LUFS），返回 (時間中點, 值)。"""
    p = kpow(x)
    w, h = int(0.4 * SR), int(hop * SR)
    cs = np.concatenate([[0], np.cumsum(p)])
    st = np.arange(0, max(1, len(p) - w), h)
    v = (cs[st + w] - cs[st]) / w
    return (st + w / 2) / SR, -0.691 + 10 * np.log10(v + 1e-12)


def gated_lufs(p_blocks):
    """BS.1770 integrated：輸入每個 400ms block 嘅平均 K 加權功率。"""
    p = np.asarray(p_blocks)
    l = -0.691 + 10 * np.log10(p + 1e-12)
    p = p[l > -70]
    if len(p) == 0:
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(p)) - 10
    p2 = p[(-0.691 + 10 * np.log10(p)) > rel]
    return -0.691 + 10 * np.log10(np.mean(p2))


# ---------------------------------------------------------------- 處理

def _fades(x, fin, fout):
    n = len(x)
    g = np.ones(n)
    a, b = int(fin * SR), int(fout * SR)
    if a > 0:
        g[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    if b > 0:
        b = min(b, n)
        g[n - b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    return x * g


def _loop(x, n, ls, le, xf=0.3):
    """由 x 開頭播，播到 le 就跳返 ls（等功率交叉淡化 xf 秒），直至夠 n 個取樣。"""
    a, b, f = int(ls * SR), int(le * SR), int(xf * SR)
    b = min(b, len(x))
    if n <= b:
        return x[:n].copy()
    out = list(x[:b - f])
    tail = x[b - f:b]
    seg = x[a:b]
    up = np.sin(np.linspace(0, np.pi / 2, f)) ** 2
    while len(out) < n:
        head = seg[:f]
        out.extend(tail * (1 - up) + head * up)       # 駁口：舊尾淡出、新頭淡入
        out.extend(seg[f:len(seg) - f])
        tail = seg[len(seg) - f:]
    return np.asarray(out[:n], dtype=np.float32)


def _ramp_mask(tt, a, b, r):
    return np.clip(np.minimum((tt - (a - r)) / r, ((b + r) - tt) / r), 0, 1)


def _beat_fn(shots):
    """[鏡頭, beat 名（_start／_end 都得）, 秒數微調] → 全片秒數。shots＝build.py 嘅鏡頭表（i、start、dur、beats）。"""
    S = {s["i"]: s for s in shots}

    def beat_t(i, b, off=0.0):
        return S[i]["start"] + {"_end": S[i]["dur"], "_start": 0.0}.get(b, S[i]["beats"].get(b)) + off
    return beat_t


class Real:
    def __init__(self, cat, ep=None):
        ep = ep or {}
        self.cat = cat
        self.dir = lib_dir(cat, ep)
        ov = ep.get("override", {})
        merge = lambda d: {k: {**v, **ov.get(k, {})} for k, v in d.items()}   # noqa: E731
        self.kinds = merge(cat.get("kinds", {}))
        self.extra = merge(cat.get("extra", {}))
        self.peaks = cat.get("peaks_dbfs", {"short": -2.5, "big": -1.0, "bed": -6.0})
        self.music_cfg = self._music_cfg(ep.get("music", {}))
        self.dips_cfg = ep.get("fx_dips", [])     # 2026-11-27 示範集：指定聲效喺某段時間另外收細（預設冇）
        self.cache = {}
        # 缺檔：嗰類自動用返合成（has() 答 False）
        self.missing = [k for k in list(self.kinds) + list(self.extra) if not os.path.exists(self.path(k))]
        if self.missing:
            print(f"⚠ 真聲效缺 {len(self.missing)} 粒（{', '.join(self.missing)}），呢幾類自動用返合成聲。"
                  f"補檔：scripts/sfx_fetch.sh（本機夾 {self.dir}）")
        m = self.music_cfg
        if m.get("enabled") and not os.path.exists(m["path"]):
            print(f"⚠ 背景音樂檔唔見咗（{m['path']}）：今次冇音樂。補檔：scripts/sfx_fetch.sh")
            m["enabled"] = False

    def _music_cfg(self, em):
        lib = self.cat.get("music", {})
        m = dict(lib.get("mix_defaults", {}))
        m.pop("_說明", None)
        m.update({k: v for k, v in em.items() if not k.startswith("_")})
        m.setdefault("enabled", True)
        m.setdefault("quiet", [])
        m.setdefault("dips", [])
        if m.get("file"):
            m["path"] = os.path.expanduser(m["file"])
            m["label"] = os.path.basename(m["path"])
        else:
            tr = m.get("track") or lib.get("default")
            t = lib.get("tracks", {}).get(tr)
            if not t:
                raise SystemExit(f"sfx_real.music.track「{tr}」唔喺聲效庫（有：{', '.join(lib.get('tracks', {}))}）")
            m["path"] = os.path.join(self.dir, t["file"])
            m["label"] = f"Mixkit music {t['mixkit_music']} {t['title']}"
        return m

    def has(self, name):
        return (name in self.kinds or name in self.extra) and name not in self.missing

    def spec(self, name):
        return self.kinds.get(name) or self.extra.get(name)

    def path(self, name):
        return os.path.join(self.dir, f"{name}.wav")

    def raw(self, name):
        if name not in self.cache:
            self.cache[name] = _read(self.path(name))
        return self.cache[name]

    def label(self, name):
        return f"Mixkit {self.spec(name)['mixkit']}"

    # ---- 一粒事件
    def shape(self, name, kw):
        s, x = self.spec(name), self.raw(name)
        fit = s.get("fit", "natural")
        if fit == "cut_to_d":
            d = kw.get("d", s.get("d_default", len(x) / SR)) + s.get("extra", 0.0)
            x = _fades(x[:int(d * SR)], 0, s.get("fade", 0.1))
        elif fit == "window":
            d = kw.get("d", s.get("d_default", 0.5))
            c = int(s.get("center", len(x) / SR / 2) * SR)
            a = max(0, c - int(d * SR / 2))
            x = _fades(x[a:a + int(d * SR)], 0.012, s.get("fade", 0.06))
            if kw.get("up") and s.get("up") == "reverse":
                x = _fades(x[::-1].copy(), 0.012, 0.06)
        elif fit == "scatter":
            rng = np.random.default_rng(kw.get("seed", 17))
            d, n = kw.get("d", 1.6), kw.get("n", 6)
            out = np.zeros(int((d + 0.5) * SR))
            for k in range(n):
                rate = rng.uniform(0.85, 1.2)                     # 每滴音高大細少少唔同
                idx = np.arange(0, len(x) - 1, rate)
                y = np.interp(idx, np.arange(len(x)), x) * 10 ** (rng.uniform(-8, 0) / 20)
                p = int(rng.uniform(0, max(0.05, d - 0.36)) * SR) if k else 0
                out[p:p + len(y)] += y[:len(out) - p]
            x = out[:int(np.max(np.nonzero(np.abs(out) > 1e-5)) + 1)]
        return x.astype(np.float64)

    def bed(self, name, d, kw):
        s = self.spec(name)
        x = self.raw(name)
        # 大聲版（intensity ≥ 1.5，例如「嘶一大聲」）由原檔 loud_start 秒開始；處理後檔案已經由 start 開始 → 換算
        # 普通版有 calm_start 就由平穩段開始（2833 頭 1.5 秒有幾下大聲爆，唔好喺旁白底下突然大聲）
        loud = kw.get("intensity", 1.0) >= 1.5 and "loud_start" in s
        st = max(0.0, s["loud_start"] - s.get("start", 0.0)) if loud else 0.0
        calm = (not loud) and "calm_start" in s
        if calm:
            st = max(0.0, s["calm_start"] - s.get("start", 0.0))
        ls, le = [v - s.get("start", 0.0) for v in s.get("loop", [0.0, len(x) / SR])]
        if st:
            x = x[int(st * SR):]
            ls, le = max(0.0, ls - st), le - st
        n = int(d * SR)
        y = _loop(x, n, max(0.0, ls), le)
        fin = 0.03 if loud else min(0.25, d / 3)
        return _fades(y.astype(np.float64), fin, min(0.25, d / 3))

    def render(self, e, ref):
        """e＝聲效表事件；ref＝同一位嘅合成版（已校好音量，冇就 None，用 spec 嘅 lm）。返回 (聲, 說明)。
        校音：真聲響度＝同位合成聲響度（短促聲用最大瞬時響度、底聲用成段平均）＋trim_db，再按 cat 封頂。"""
        name, kw = e["name"], e.get("kw", {})
        s = self.spec(name)
        cat = s.get("cat", "short")
        if cat == "bed":
            x = self.bed(name, e["t1"] - e["t"], kw)
            tgt = l_mean(ref) if ref is not None else s.get("lm", -45.0)
            g = tgt + s.get("trim_db", 0.0) - l_mean(x)
            over = peak_db(x) + g - self.peaks["bed"]
            if over > 0:
                g -= over
        else:
            x = self.shape(name, kw)
            tgt = lm_max(ref) if ref is not None else s["lm"]
            g = tgt + s.get("trim_db", 0.0) - lm_max(x)
            cap = self.peaks["big"] if cat == "big" else self.peaks["short"]
            over = peak_db(x) + g - cap
            if over > 0:
                g -= over
        x = x * 10 ** (g / 20)
        cap = self.peaks.get(cat, self.peaks["short"])
        info = dict(file=self.label(name), gain=g, peak=peak_db(x), lm=(l_mean(x) if cat == "bed" else lm_max(x)),
                    capped=abs(peak_db(x) - cap) < 0.05)
        return x, info

    # ---- 指定聲效喺某段時間另外收細
    def fx_dips(self, shots, cues):
        """將 config sfx_real.fx_dips 轉做 [(名集合, 開始秒, 完秒, dB, ramp)]，build.py mix_audio 用。
        每項：names＝聲效表類名（品牌庫、真聲、合成、底聲都得）；db＝再收幾多；ramp＝窗外淡入淡出秒（預設 0.1）。
        時間兩種寫法：cue＝[級, 頭一句字幕包含嘅字, 尾一句字幕包含嘅字]（頭句出字到尾句收字，再加 pre／post 秒）；
        或者 from_beat／to_beat＝[鏡頭, beat 名, 秒數微調]（同 music quiet 一樣）。搵唔到字幕就停低報錯；冇旁白模式冇字幕就跳過 cue 嗰幾項。"""
        beat_t = _beat_fn(shots)
        out = []
        for d in self.dips_cfg:
            if "cue" in d:
                if not cues:      # 冇旁白模式（--novoice）冇字幕：跟字幕定時間嘅收細跳過
                    print(f"（冇字幕，跳過 fx_dips {d['cue']}）")
                    continue
                lv, a_txt, b_txt = d["cue"]
                ca = [c for c in cues if c["level"] == lv and a_txt in c["text"]]
                cb = [c for c in cues if c["level"] == lv and b_txt in c["text"]]
                if not ca or not cb:
                    raise SystemExit(f"fx_dips：第 {lv} 級搵唔到字幕「{a_txt}」或者「{b_txt}」")
                a, b = ca[0]["t0"] - d.get("pre", 0.0), cb[0]["t1"] + d.get("post", 0.0)
            else:
                a, b = beat_t(*d["from_beat"]), beat_t(*d["to_beat"])
            out.append((set(d["names"]), a, b, float(d["db"]), d.get("ramp", 0.1)))
        return out

    # ---- 背景音樂
    def music(self, voice, total, shots):
        """由頭鋪到尾：講嘢時自動壓低（並逐 0.05 秒保證細過旁白 min_gap_db）、停嘅位升返、quiet 靜場收、dips 短暫收細、
        尾段淡出。shots＝build.py 嘅鏡頭表（i、start、dur、beats），用嚟將 [鏡頭, beat, 秒] 換做全片秒數。"""
        m = self.music_cfg
        if not m.get("enabled"):
            return None, None
        beat_t = _beat_fn(shots)
        x = _read(m["path"], ch=2).astype(np.float64)
        n = int((total + 0.5) * SR)
        if len(x) / SR < total - m.get("fade_out", 3.0):
            print(f"⚠ 背景音樂得 {len(x) / SR:.1f} 秒，未到尾段淡出（{total - m.get('fade_out', 3.0):.1f} 秒）就完：中間會突然冇音樂")
        if len(x) < n:
            x = np.concatenate([x, np.zeros((n - len(x), 2))])
        x = x[:n]
        # 基準：音樂本身成首嘅 integrated 響度 → 搬到「旁白 + under_voice_db」
        # （旁白混音前校到 −16 LUFS 單聲道；喺立體聲成片入面 L=R，所以同立體聲音樂比要 +3 dB）
        hop = int(0.1 * SR)
        p = kpow(x)
        cs = np.concatenate([[0], np.cumsum(p)])
        w = int(0.4 * SR)
        st = np.arange(0, len(p) - w, hop)
        base_l = gated_lufs((cs[st + w] - cs[st]) / w)
        g0 = (-16.0 + 3.01 + m["under_voice_db"]) - base_l
        # 旁白有冇講緊：包絡 > −38 dBFS，前後延長（講之前 0.25 秒開始收、講完 0.75 秒先升）
        from scipy.ndimage import maximum_filter1d, uniform_filter1d
        env = np.convolve(np.abs(voice[:n]), np.ones(int(0.03 * SR)) / int(0.03 * SR), mode="same")
        on = (env > 10 ** (-38 / 20)).astype(np.float64)
        on = maximum_filter1d(on, int(1.0 * SR))                       # 前後各延 0.5 秒
        sh = int(0.25 * SR)
        on = np.concatenate([np.full(sh, on[0]), on[:-sh]])            # 推後 0.25 秒
        on = uniform_filter1d(on, int(0.3 * SR))
        gdb = g0 + m["gap_boost_db"] * (1 - on)
        tt = np.arange(n) / SR

        def span(q, a_key, b_key):
            a = q[a_key + "_t"] if a_key + "_t" in q else beat_t(*q[a_key + "_beat"])
            b = q[b_key + "_t"] if b_key + "_t" in q else beat_t(*q[b_key + "_beat"])
            return a, b

        for q in m.get("quiet", []):
            a, b = span(q, "from", "to")
            gdb = gdb + q["db"] * _ramp_mask(tt, a, b, q.get("ramp", 0.3))
        for dpp in m.get("dips", []):
            a = dpp["t"] if "t" in dpp else beat_t(*dpp["beat"])
            gdb = gdb + dpp["db"] * _ramp_mask(tt, a, a + dpp["len"], dpp.get("ramp", 0.12))
        # 講嘢時保證音樂比旁白細最少 min_gap_db：逐 0.05 秒量 400ms 瞬時響度，唔夠就收細嗰段（最多改 4 輪）
        mg = m.get("min_gap_db")
        n_fix = 0
        if mg:
            vpow = kpow(voice[:n].astype(np.float64)) * 2
            h2 = int(0.05 * SR)
            cv = np.concatenate([[0], np.cumsum(vpow)])
            st2 = np.arange(0, n - w, h2)
            vb = (cv[st2 + w] - cv[st2]) / w
            vl = -0.691 + 10 * np.log10(vb + 1e-12)
            sp = vl > gated_lufs(vb) - 15
            centers = st2 + w // 2
            for _ in range(4):
                cm = np.concatenate([[0], np.cumsum(kpow(x * (10 ** (gdb / 20))[:, None]))])
                ml = -0.691 + 10 * np.log10((cm[st2 + w] - cm[st2]) / w + 1e-12)
                deficit = np.where(sp, np.maximum(0, mg + 0.5 - (vl - ml)), 0)
                if deficit.max() < 0.05:
                    break
                n_fix += int((deficit > 0).sum())
                dd = np.interp(np.arange(n), centers, deficit)
                dd = maximum_filter1d(dd, int(0.45 * SR))
                gdb = gdb - uniform_filter1d(dd, int(0.1 * SR))
        g = 10 ** (gdb / 20)
        fi, fo = int(m.get("fade_in", 0.5) * SR), int(m.get("fade_out", 3.0) * SR)
        g[:fi] *= np.linspace(0, 1, fi)
        end = int(total * SR)
        g[end - fo:end] *= np.cos(np.linspace(0, np.pi / 2, fo)) ** 2
        g[end:] = 0
        return x * g[:, None], dict(base_lufs=base_l, g0=g0, n_fix=n_fix, label=m["label"])


# ---------------------------------------------------------------- 庫檔：驗、抄、剪、重計

def _sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _orig_url(rel):
    """original/sfx/mixkit_N.mp3 → Mixkit 官方下載位；original/music/mixkit_music_N.mp3 → 音樂。"""
    name = os.path.basename(rel)
    if rel.startswith("original/music/"):
        n = name[len("mixkit_music_"):-4]
        return f"https://assets.mixkit.co/music/{n}/{n}.mp3"
    n = name[len("mixkit_"):-4]
    return f"https://assets.mixkit.co/active_storage/sfx/{n}/{n}-preview.mp3"


def verify(cat=None, quiet=False):
    """返回 (缺嘅出片用檔, 缺或者唔同嘅 Mixkit 原檔)。出片用檔＝剪好嘅 wav；原檔＝original/（下載落嚟、用 sha256 對）。
    剪好嘅 wav 唔對 sha256：唔同版本 ffmpeg 解碼會有極細差異，聽落一樣。"""
    cat = cat or catalog()
    d = lib_dir(cat)
    bad_need, bad_orig = [], []
    for rel, meta in cat["files"].items():
        p = os.path.join(d, rel)
        if rel.startswith("original/"):
            if not (os.path.exists(p) and _sha(p) == meta["sha256"]):
                bad_orig.append(rel + ("（缺）" if not os.path.exists(p) else "（同原作者下載嗰版唔同）"))
        elif not os.path.exists(p):
            bad_need.append(rel + "（缺）")
    if not quiet:
        n_need = sum(1 for r in cat["files"] if not r.startswith("original/"))
        n_orig = len(cat["files"]) - n_need
        print(f"本機聲效庫 {d}")
        short = lambda xs: ", ".join(xs[:8]) + (f" 等 {len(xs)} 個" if len(xs) > 8 else "")   # noqa: E731
        print(f"  出片用 {n_need - len(bad_need)}/{n_need} 個有" + (f"；有問題：{short(bad_need)}" if bad_need else ""))
        print(f"  Mixkit 原檔 {n_orig - len(bad_orig)}/{n_orig} 個啱" + (f"；有問題：{short(bad_orig)}" if bad_orig else ""))
        if bad_need:
            print("  → 缺嘅類出片會自動用返程式合成聲；補檔跑 scripts/sfx_fetch.sh")
    return bad_need, bad_orig


def fetch(cat=None):
    """由 Mixkit 官網下載原檔（只補缺嘅），對 sha256，再剪成出片用 wav。每個用家自己下載，唔經 repo 轉發。"""
    import urllib.request
    cat = cat or catalog()
    d = lib_dir(cat)
    n, warn = 0, []
    for rel, meta in cat["files"].items():
        if not rel.startswith("original/"):
            continue
        dst = os.path.join(d, rel)
        if os.path.exists(dst) and _sha(dst) == meta["sha256"]:
            continue
        url = _orig_url(rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (whatif-chem-animation)"})
            with urllib.request.urlopen(req, timeout=60) as r, open(dst + ".part", "wb") as f:
                shutil.copyfileobj(r, f)
            os.replace(dst + ".part", dst)
            n += 1
        except Exception as e:  # noqa: BLE001
            print(f"  ❌ 下載唔到 {url}：{e}")
            continue
        if _sha(dst) != meta["sha256"]:
            warn.append(rel)
    print(f"由 Mixkit 下載咗 {n} 個原檔 → {os.path.join(d, 'original')}")
    if warn:
        print(f"  ⚠ {len(warn)} 個同原作者下載嗰版唔同（Mixkit 可能換咗檔；剪位可能要重校）：{', '.join(warn[:6])}")
    prep(cat, d)
    bad_need, _ = verify(cat)
    return 1 if bad_need else 0


def prep(cat, out):
    """由原檔重新剪：轉 48kHz 單聲道、剪頭尾、淡出、峰值統一 −1 dBFS（真音量喺 build 按事件校）；音樂轉 48kHz 立體聲。"""
    os.makedirs(out, exist_ok=True)
    src = os.path.join(lib_dir(cat), "original")
    rows = []
    for name, s in list(cat["kinds"].items()) + list(cat["extra"].items()):
        x = _read(os.path.join(src, "sfx", f"mixkit_{s['mixkit']}.mp3"))
        a = int(s.get("start", 0.0) * SR)
        b = int(s["end"] * SR) if "end" in s else len(x)
        y = x[a:b].astype(np.float64)
        if s.get("cat") != "bed":
            y = _fades(y, 0.004 if a > 0 else 0.0, s.get("fade", 0.1))
        y = y / (np.max(np.abs(y)) + 1e-12) * 0.89          # 存檔統一峰值 −1 dBFS
        _write(os.path.join(out, f"{name}.wav"), y)
        rows.append((name, s["mixkit"], len(y) / SR))
    for t in cat["music"]["tracks"].values():
        x = _read(os.path.join(src, "music", f"mixkit_music_{t['mixkit_music']}.mp3"), ch=2)
        _write(os.path.join(out, t["file"]), x)
        rows.append((t["file"], f"music_{t['mixkit_music']}", len(x) / SR))
    for r in rows:
        print(f"{r[0]:18s} Mixkit {r[1]!s:9s} {r[2]:6.2f}s")
    print("→", out)


def manifest():
    raw = json.load(open(CATALOG, encoding="utf-8"))
    d = lib_dir(_exp(raw))
    for rel in raw["files"]:
        p = os.path.join(d, rel)
        raw["files"][rel] = {"bytes": os.path.getsize(p), "sha256": _sha(p)}
    json.dump(raw, open(CATALOG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("重計咗", len(raw["files"]), "個檔 →", CATALOG)


if __name__ == "__main__":
    a = sys.argv[1:]
    c = catalog()
    if "--verify" in a:
        bn, _ = verify(c, quiet="--quiet" in a)
        sys.exit(1 if bn else 0)
    if "--fetch" in a:
        sys.exit(fetch(c))
    if "--prep" in a:
        if "--out" not in a:
            raise SystemExit("--prep 要寫 --out <夾>（唔會直接覆蓋庫；核對過先自己搬入，再 --manifest）")
        prep(c, os.path.expanduser(a[a.index("--out") + 1]))
    if "--manifest" in a:
        manifest()
    if "--list" in a:
        r = Real(c, {})
        for name in list(c["kinds"]) + list(c["extra"]):
            if r.has(name):
                x = r.raw(name)
                print(f"{name:14s} {len(x) / SR:6.2f}s  peak {peak_db(x):6.1f}  LMmax {lm_max(x):6.1f}")
            else:
                print(f"{name:14s} 缺檔")
