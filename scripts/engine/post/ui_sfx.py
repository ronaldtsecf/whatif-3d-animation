# 介面／剪接聲（pop、click、whoosh、chime…）嘅程式合成版。
# 原作者用自己品牌聲效庫（唔可以公開）；呢度用 numpy 合成簡單版頂住，build.py 嘅 lib("名", ...) 會用呢度。
# 想換做你自己嘅聲：喺集 post/config.json 寫 "sfx_lib": "<夾>"（入面放 <名>.wav），
# 同 "sfx_catalog": "<catalog.json>"（{"sounds": {"pop": {"gain_db": -1.5}, ...}}），build.py 就會讀你嘅檔。
import numpy as np

from sfx_synth import SR, _env, _filt, _noise, _norm, _t

GAIN_DB = {"pop": -1.5, "click": -6.0, "chime": -7.0, "ping": -6.5, "impact": -2.5, "key-press": -6.0,
           "riser": -7.5, "sparkle": -7.5, "typing-long": -6.0, "whoosh-cinematic": -7.0, "whoosh-short": -1.5}


def _sine(f, d, a=0.002, dec=0.3):
    t = _t(d)
    return np.sin(2 * np.pi * f * t) * _env(len(t), a, dec)


def pop():
    t = _t(0.12)
    f = 900 * np.exp(-t * 25) + 250
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(len(t), 0.002, 0.08)


def click():
    return _filt(_noise(0.03, 41), "high", 2500) * _env(int(0.03 * SR), 0.0005, 0.01)


def key_press():
    return _filt(_noise(0.05, 42), "band", (1500, 5000)) * _env(int(0.05 * SR), 0.001, 0.02)


def typing_long(d=1.6):
    x = np.zeros(int(d * SR))
    rng = np.random.default_rng(43)
    t = 0.0
    while t < d - 0.06:
        k = key_press() * rng.uniform(0.5, 1.0)
        p = int(t * SR)
        x[p:p + len(k)] += k[:len(x) - p]
        t += rng.uniform(0.07, 0.14)
    return x


def chime():
    return _sine(1318, 1.0, dec=0.6) + 0.6 * _sine(1976, 1.0, dec=0.4) + 0.3 * _sine(2637, 1.0, dec=0.3)


def ping():
    return _sine(1760, 0.5, dec=0.25)


def sparkle():
    x = np.zeros(int(0.8 * SR))
    for i, f in enumerate((2093, 2637, 3136, 3951)):
        s = _sine(f, 0.4, dec=0.15) * 0.6
        p = int(i * 0.07 * SR)
        x[p:p + len(s)] += s
    return x


def impact():
    t = _t(0.6)
    body = np.sin(2 * np.pi * np.cumsum(120 * np.exp(-t * 6) + 40) / SR) * _env(len(t), 0.002, 0.35)
    return body + 0.4 * _filt(_noise(0.6, 44), "low", 1500) * _env(len(t), 0.001, 0.08)


def _whoosh(d, lo, hi, seed):
    n = int(d * SR)
    x = _noise(d, seed)
    out = np.zeros(n)
    steps = 12
    for i in range(steps):
        a, b = i * n // steps, (i + 1) * n // steps
        f = lo + (hi - lo) * i / (steps - 1)
        out[a:b] = _filt(x, "band", (f * 0.7, f * 1.3), order=2)[a:b]
    env = np.sin(np.pi * np.arange(n) / n) ** 2
    return out * env


def whoosh_short():
    return _whoosh(0.35, 600, 2400, 45)


def whoosh_cinematic():
    return _whoosh(1.2, 300, 1800, 46)


def riser():
    t = _t(1.5)
    f = 200 * (8 ** (t / 1.5))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * (t / 1.5) ** 2
    return tone + 0.3 * _filt(_noise(1.5, 47), "high", 3000) * (t / 1.5) ** 2


BANK = {"pop": pop, "click": click, "key-press": key_press, "typing-long": typing_long, "chime": chime,
        "ping": ping, "sparkle": sparkle, "impact": impact, "whoosh-short": whoosh_short,
        "whoosh-cinematic": whoosh_cinematic, "riser": riser}


def make(name):
    """返回 −20 dBFS 左右（活躍段 RMS）嘅單聲道 float32；未識嘅名返回 None。"""
    f = BANK.get(name)
    if f is None:
        return None
    x = _norm(f(), 0.9)
    a = np.abs(x)
    act = x[a > a.max() * 0.03]
    rms = 20 * np.log10(np.sqrt(np.mean(act ** 2)) + 1e-9)
    return (x * 10 ** ((-20 - rms) / 20)).astype(np.float32)
