# 共用庫（post/sfx_synth.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 頂位聲效：原作者品牌聲效庫全部係剪接／介面聲（pop、whoosh、ping…），
# 冇落水、嘶嘶、火、爆炸、水柱、船笛呢類「畫面入面發生嘅聲」，所以用 numpy 合成簡單版頂住。
# 全部係頂位：之後有正式聲效素材就換。冇下載任何外面嘅聲。
import numpy as np
from scipy import signal

SR = 48000


def _t(d):
    return np.arange(int(d * SR)) / SR


def _noise(d, seed):
    return np.random.default_rng(seed).standard_normal(int(d * SR))


def _filt(x, kind, f, order=4):
    if kind == "band":
        sos = signal.butter(order, [f[0] / (SR / 2), f[1] / (SR / 2)], "bandpass", output="sos")
    else:
        sos = signal.butter(order, f / (SR / 2), kind, output="sos")
    return signal.sosfilt(sos, x)


def _env(n, a, d, shape=4.0):
    """attack a 秒、指數衰減 d 秒。"""
    t = np.arange(n) / SR
    e = np.minimum(1.0, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) * shape / max(d, 1e-3))
    return e


def _norm(x, peak=0.9):
    m = np.max(np.abs(x)) + 1e-9
    return x / m * peak


def splash_small(seed=1):
    """細粒落水：一下『plip』（短促水聲＋細 plop）。"""
    d = 0.35
    n = _filt(_noise(d, seed), "band", (900, 5000)) * _env(int(d * SR), 0.003, 0.12)
    t = _t(0.08)
    plop = np.sin(2 * np.pi * (700 - 3000 * t) * t) * np.exp(-t * 40)
    x = n.copy()
    x[:len(plop)] += plop * 0.6
    return _norm(x, 0.7)


def splash_big(seed=2, d=1.4):
    """大舊落水：低沉『嘭』＋水花沙沙聲。"""
    n = _filt(_noise(d, seed), "low", 3500) * _env(int(d * SR), 0.01, d * 0.6, 3.5)
    t = _t(d)
    thump = np.sin(2 * np.pi * (110 - 40 * t) * t) * np.exp(-t * 7)
    spray = _filt(_noise(d, seed + 9), "band", (2000, 7000)) * _env(int(d * SR), 0.05, d * 0.8, 3) * 0.35
    return _norm(n + thump * 0.8 + spray, 0.85)


def hiss(d, seed=3, intensity=1.0):
    """嘶嘶聲（鈉喺水面冒泡）：高頻雜聲＋隨機啪啪細聲，頭尾淡入淡出。"""
    rng = np.random.default_rng(seed)
    x = _filt(_noise(d, seed), "band", (2500, 9000)) * 0.5
    am = _filt(rng.standard_normal(int(d * SR)), "low", 12) * 6 + 1.0
    x = x * np.clip(am, 0.2, 2.0)
    k = int(d * 30 * intensity)
    for _ in range(k):
        p = rng.integers(0, max(1, len(x) - 600))
        x[p:p + 400] += _filt(rng.standard_normal(400), "high", 3000) * np.exp(-np.arange(400) / 60) * 0.8
    fade = np.ones_like(x)
    fl = min(len(x) // 3, int(0.25 * SR))
    fade[:fl] = np.linspace(0, 1, fl)
    fade[-fl:] = np.linspace(1, 0, fl)
    return _norm(x * fade, 0.6)


def fire_ignite(seed=4):
    """點著火：『呼』一聲（低頻掃上去）。"""
    d = 0.9
    x = _noise(d, seed)
    sos_parts = []
    out = np.zeros_like(x)
    seg = int(0.05 * SR)
    for i in range(0, len(x), seg):
        f = 250 + 1600 * min(1.0, i / (0.35 * SR))
        out[i:i + seg] = _filt(x[i:i + seg + 2000], "low", f)[:len(x[i:i + seg])]
    return _norm(out * _env(len(out), 0.08, 0.6, 3.0), 0.8)


def crackle(d, seed=5):
    """火嘅噼啪聲底。"""
    rng = np.random.default_rng(seed)
    x = _filt(_noise(d, seed), "low", 1200) * 0.25
    for _ in range(int(d * 18)):
        p = rng.integers(0, max(1, len(x) - 300))
        x[p:p + 250] += rng.standard_normal(250) * np.exp(-np.arange(250) / 40) * rng.uniform(0.4, 1.0)
    fade = np.ones_like(x)
    fl = min(len(x) // 3, int(0.2 * SR))
    fade[:fl] = np.linspace(0, 1, fl)
    fade[-fl:] = np.linspace(1, 0, fl)
    return _norm(x * fade, 0.6)


def pok(seed=6):
    """『卜』一聲細爆。"""
    d = 0.4
    t = _t(d)
    body = np.sin(2 * np.pi * (220 * np.exp(-t * 9) + 60) * t) * np.exp(-t * 14)
    click = _filt(_noise(d, seed), "band", (800, 6000)) * np.exp(-t * 60)
    return _norm(body + click * 0.6, 0.9)


def boom(seed=7, d=2.6, size=1.0):
    """大爆炸：低頻衝擊＋雜聲爆＋長尾隆隆聲，輕微失真。"""
    t = _t(d)
    sub = np.sin(2 * np.pi * (70 * np.exp(-t * 2.5) + 28) * t) * np.exp(-t * 1.6)
    burst = _filt(_noise(d, seed), "low", 2500) * np.exp(-t * 5)
    rumble = _filt(_noise(d, seed + 1), "low", 220) * np.exp(-t * 1.1) * 2.5
    crack = _filt(_noise(d, seed + 2), "high", 2000) * np.exp(-t * 30) * 0.8
    x = sub * 1.2 + burst + rumble * size + crack
    x = np.tanh(x * 1.6)
    return _norm(x, 0.95)


def muffled_boom(seed=8):
    """遠處／舊片入面嘅爆炸（悶聲）。"""
    x = boom(seed, d=1.4, size=0.7)
    return _norm(_filt(x, "low", 700), 0.8)


def column_roar(seed=9, d=3.6):
    """水柱衝上天：轟一聲之後水聲沖上去再落返嚟。"""
    t = _t(d)
    env = np.minimum(1, t / 0.15) * np.exp(-np.maximum(0, t - 0.6) * 1.0)
    rush = _filt(_noise(d, seed), "band", (300, 4000)) * env
    low = _filt(_noise(d, seed + 3), "low", 160) * env * 2.0
    rain = _filt(_noise(d, seed + 5), "band", (3000, 9000)) * np.clip((t - 1.2) / 0.5, 0, 1) * np.exp(-np.maximum(0, t - 1.7) * 1.2) * 0.5
    return _norm(np.tanh((rush + low + rain) * 1.2), 0.9)


def whoosh(seed=10, d=0.6, up=True):
    """『咻』一聲（身飛出去／鏡頭快郁）：雜聲帶通由低掃高（或高掃低）。"""
    x = _noise(d, seed)
    out = np.zeros_like(x)
    seg = int(0.02 * SR)
    for i in range(0, len(x), seg):
        w = i / len(x)
        f = 400 + 3000 * (w if up else 1 - w)
        out[i:i + seg] = _filt(x[i:i + seg + 1500], "band", (f * 0.6, f * 1.4), 2)[:len(x[i:i + seg])]
    t = _t(d)
    env = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 1.5
    return _norm(out * env, 0.7)


def air_rise(seed=11, d=2.6):
    """鏡頭升高：慢慢嘅風聲。"""
    return whoosh(seed, d=d, up=True) * 0.8


def thud(seed=12):
    """跌落地『咚』。"""
    d = 0.35
    t = _t(d)
    x = np.sin(2 * np.pi * (95 - 30 * t) * t) * np.exp(-t * 18) + _filt(_noise(d, seed), "low", 900) * np.exp(-t * 30) * 0.5
    return _norm(x, 0.85)


def hydraulic(seed=13, d=1.2):
    """泥頭車車斗升起：油壓機『嗚——』。"""
    t = _t(d)
    f = 95 + 25 * t / d
    saw = signal.sawtooth(2 * np.pi * np.cumsum(f) / SR) * 0.4
    whine = np.sin(2 * np.pi * np.cumsum(380 + 160 * t / d) / SR) * 0.15
    x = _filt(saw, "low", 900) + whine + _filt(_noise(d, seed), "band", (200, 1500)) * 0.08
    env = np.minimum(1, t / 0.12) * np.minimum(1, (d - t) / 0.2)
    return _norm(x * env, 0.6)


def scrape(seed=14, d=0.8):
    """金屬磨擦（鈉塊由車斗滑落）。"""
    t = _t(d)
    x = _filt(_noise(d, seed), "band", (1500, 4500)) * (0.6 + 0.4 * np.sin(2 * np.pi * 23 * t))
    return _norm(x * np.minimum(1, t / 0.05) * np.minimum(1, (d - t) / 0.15), 0.5)


def ship_horn(seed=15, d=2.2):
    """貨船笛：兩個低音（五度）＋淡入淡出。"""
    t = _t(d)
    x = signal.sawtooth(2 * np.pi * 98 * t) + 0.7 * signal.sawtooth(2 * np.pi * 147 * t + 0.4)
    x = _filt(x, "low", 700)
    env = np.minimum(1, t / 0.18) * np.minimum(1, np.maximum(0, d - t) / 0.5)
    vib = 1 + 0.01 * np.sin(2 * np.pi * 5 * t)
    return _norm(x * env * vib, 0.8)


def harbour_amb(d, seed=16):
    """海旁環境底聲（好細聲）：低頻海浪起伏。"""
    rng = np.random.default_rng(seed)
    x = _filt(_noise(d, seed), "low", 500)
    swell = _filt(rng.standard_normal(int(d * SR)), "low", 0.3)
    swell = 0.6 + 0.4 * swell / (np.max(np.abs(swell)) + 1e-9)
    return _norm(x * swell, 0.5)


def drops(seed=17, n=6, d=1.6):
    """碎片同水滴跌返落水：幾粒細 plip 散開。"""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(d * SR))
    for k in range(n):
        s = splash_small(seed + k) * rng.uniform(0.3, 0.8)
        p = int(rng.uniform(0, d - 0.36) * SR)
        out[p:p + len(s)] += s
    return _norm(out, 0.6)


BANK = {
    "splash_small": splash_small, "splash_big": splash_big, "fire_ignite": fire_ignite, "pok": pok, "boom": boom,
    "muffled_boom": muffled_boom, "column_roar": column_roar, "whoosh": whoosh, "air_rise": air_rise, "thud": thud,
    "hydraulic": hydraulic, "scrape": scrape, "ship_horn": ship_horn, "drops": drops,
}
BEDS = {"hiss": hiss, "crackle": crackle, "harbour_amb": harbour_amb}


# ---------------------------------------------------------------- 2026-11-26 搞笑版加嘅頂位聲（全部程式合成，冇下載）

def whistle_tune(seed=20, d=1.4):
    """扮冇事吹口哨：幾粒音（帶少少氣聲同顫音）。"""
    rng = np.random.default_rng(seed)
    notes = [1568, 1760, 1976, 1760, 1568, 1319, 1568, 1760]
    out = np.zeros(int(d * SR))
    n = max(3, int(d / 0.19))
    p = 0
    for k in range(n):
        L = int(0.19 * SR * rng.uniform(0.8, 1.3))
        t = np.arange(L) / SR
        f = notes[k % len(notes)] * (1 + 0.012 * np.sin(2 * np.pi * 6 * t))
        tone = np.sin(2 * np.pi * np.cumsum(f) / SR)
        env = np.minimum(1, t / 0.02) * np.minimum(1, (L / SR - t) / 0.04)
        seg = tone * env + 0.08 * _filt(rng.standard_normal(L), "band", (1200, 3500)) * env
        seg = seg[:max(0, len(out) - p)]
        out[p:p + len(seg)] += seg
        p += L
        if p >= len(out):
            break
    return _norm(out, 0.6)


def slide_whistle(seed=21, d=0.55, up=True):
    t = _t(d)
    f0, f1 = (500, 1700) if up else (1700, 420)
    f = f0 + (f1 - f0) * (t / d) ** 0.8
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 + 0.15 * np.sin(2 * np.pi * 7 * t))
    return _norm(x * np.minimum(1, t / 0.02) * np.minimum(1, (d - t) / 0.06), 0.6)


def boing(seed=22, d=0.6):
    t = _t(d)
    f = 180 + 120 * np.sin(2 * np.pi * 9 * t) * np.exp(-t * 4)
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.5)
    return _norm(x, 0.7)


def clang(seed=23, d=0.9):
    """撞頭盔：金屬「噹」（不和諧泛音）。"""
    t = _t(d)
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, a, k in
            ((520, 1.0, 5), (1370, 0.6, 7), (2210, 0.4, 9), (3150, 0.25, 12)))
    x += _filt(_noise(d, seed), "band", (2000, 6000)) * np.exp(-t * 40) * 0.5
    return _norm(x, 0.8)


def cough(seed=24):
    rng = np.random.default_rng(seed)
    out = np.zeros(int(0.6 * SR))
    for k, p in enumerate((0.0, 0.22)):
        L = int(0.16 * SR)
        n = _filt(rng.standard_normal(L), "band", (250, 2200)) * _env(L, 0.005, 0.12, 3.0)
        out[int(p * SR):int(p * SR) + L] += n * (1.0 if k == 0 else 0.7)
    return _norm(out, 0.7)


def squawk(seed=25, n=2):
    """海鷗叫：兩聲沙啞嘅『啊——』。"""
    out = np.zeros(int(0.32 * n * SR + 0.1 * SR))
    for k in range(n):
        L = int(0.26 * SR)
        t = np.arange(L) / SR
        f = 1300 - 600 * t / 0.26
        x = signal.sawtooth(2 * np.pi * np.cumsum(f) / SR) * (0.6 + 0.4 * np.sin(2 * np.pi * 38 * t))
        x = _filt(x, "band", (700, 4000)) * np.minimum(1, t / 0.02) * np.minimum(1, (0.26 - t) / 0.08)
        p = int(k * 0.32 * SR)
        out[p:p + L] += x
    return _norm(out, 0.6)


def flutter(seed=26, d=0.8):
    """拍翼：一下下軟雜聲。"""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(d * SR))
    k = 0
    while k * 0.075 < d - 0.06:
        L = int(0.05 * SR)
        n = _filt(rng.standard_normal(L), "band", (300, 2500)) * _env(L, 0.004, 0.04, 3)
        p = int(k * 0.075 * SR)
        out[p:p + L] += n * (1 - k * 0.075 / d * 0.6)
        k += 1
    return _norm(out, 0.5)


def flop(seed=27):
    """魚／濕嘢撻落：短促濕拍聲。"""
    d = 0.25
    t = _t(d)
    n = _filt(_noise(d, seed), "low", 1800) * np.exp(-t * 30)
    plop = np.sin(2 * np.pi * (300 - 500 * t) * t) * np.exp(-t * 25)
    return _norm(n + plop * 0.7, 0.8)


def pfft(seed=28):
    """噴水：『噗——』。"""
    d = 0.45
    t = _t(d)
    x = _filt(_noise(d, seed), "band", (900, 5000)) * np.minimum(1, t / 0.01) * np.exp(-t * 6)
    return _norm(x, 0.6)


BANK.update({"whistle_tune": whistle_tune, "slide_whistle": slide_whistle, "boing": boing, "clang": clang,
             "cough": cough, "squawk": squawk, "flutter": flutter, "flop": flop, "pfft": pfft})


# ---------------------------------------------------------------- 2026-11-26 v4：第 5 級「維港當佢冇到過」笑位用

def cricket(d, seed=30):
    """蟋蟀聲（「乜都冇發生」嘅經典笑位聲）：高音短促 3 下一組，每組相隔約 0.45 秒，兩隻蟋蟀錯開。"""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(d * SR))
    for which, (fc, gap, off) in enumerate(((4500, 0.46, 0.0), (4150, 0.53, 0.21))):
        t0 = off
        while t0 < d - 0.15:
            for k in range(3):
                L = int(0.022 * SR)
                t = np.arange(L) / SR
                x = np.sin(2 * np.pi * (fc + rng.uniform(-40, 40)) * t) * np.sin(np.pi * t / 0.022) ** 2
                p = int((t0 + k * 0.034) * SR)
                if p + L < len(out):
                    out[p:p + L] += x * (0.8 if which == 0 else 0.55)
            t0 += gap * rng.uniform(0.92, 1.08)
    n = len(out)
    fade = np.minimum(1, np.arange(n) / (0.08 * SR)) * np.minimum(1, (n - np.arange(n)) / (0.15 * SR))
    return _norm(out * fade, 0.5)


def quack(seed=31, n=2):
    """鴨仔「呱呱」：鼻音鋸齒波、音高向下。"""
    out = np.zeros(int((0.2 * n + 0.15) * SR))
    for k in range(n):
        L = int(0.14 * SR)
        t = np.arange(L) / SR
        f = 520 - 260 * t / 0.14
        x = signal.sawtooth(2 * np.pi * np.cumsum(f) / SR)
        x = _filt(x, "band", (500, 2600)) * np.minimum(1, t / 0.01) * np.minimum(1, (0.14 - t) / 0.04)
        p = int(k * 0.2 * SR)
        out[p:p + L] += x * (1.0 if k == 0 else 0.8)
    return _norm(out, 0.6)


BANK.update({"quack": quack})
BEDS.update({"cricket": cricket})
