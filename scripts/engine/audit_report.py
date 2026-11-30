# 共用庫（audit_report.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 卡位審計報告：讀 _audit/<tag>/shot_N.json，搵出
#   ① mascot 喺鏡（featured）而「幾乎冇郁」連續 > 0.5 秒（關節每格移動 < 門檻）
#   ② 線性機械式移動（速度唔變、冇 ease，連續 ≥ 1 秒）：mascot 成個人、鏡頭、主要物件
#   ③ 鏡頭幾乎完全靜止 > 2 秒（畫面內容每格移動 < 畫面 0.12%）
# 用法：python3 audit_report.py before [after]   → 印表；兩個 tag 就出前後比較 md（--md 路徑）
import json
import math
import os
import sys

HERE = os.getcwd()  # 喺集嘅 shots/ 夾跑
TH_MASCOT = 0.006      # 米／格（約 0.14 米／秒）：低過呢個當冇郁（生命層呼吸、輕搖唔計）
MIN_IDLE = 13          # 格（> 0.5 秒）
TH_VIEW = 0.0012       # 畫面內容每格移動（畫面高度嘅比例）
MIN_STATIC = 49        # 格（> 2 秒）
MIN_LINEAR = 24        # 格（1 秒）


def sub(a, b):
    return [x - y for x, y in zip(a, b)]


def norm(v):
    return math.sqrt(sum(x * x for x in v))


def spans(flags, min_len):
    out, s = [], None
    for i, v in enumerate(flags + [False]):
        if v and s is None:
            s = i
        if not v and s is not None:
            if i - s >= min_len:
                out.append((s, i - 1))
            s = None
    return out


def analyse(d):
    rows, fps = d["rows"], d["fps"]
    n = len(rows)
    # ① mascot idle
    mv = [0.0] * n
    for i in range(1, n):
        mv[i] = max(norm(sub(rows[i]["m"][k], rows[i - 1]["m"][k])) for k in rows[i]["m"])
    mv[0] = mv[1] if n > 1 else 0
    # 3 格平滑（避免一格嘅雜訊切斷）
    sm = [sum(mv[max(0, i - 1):i + 2]) / len(mv[max(0, i - 1):i + 2]) for i in range(n)]
    idle = spans([rows[i]["feat"] and sm[i] < TH_MASCOT for i in range(n)], MIN_IDLE)
    # ③ 鏡頭靜止：轉動角度＋橫移／距離＋推近比例，換算做畫面高度比例
    view = [0.0] * n
    for i in range(1, n):
        a, b = rows[i - 1], rows[i]
        fov = 2 * math.atan(18.0 / b["lens"])
        cosang = max(-1, min(1, sum(x * y for x, y in zip(a["fwd"], b["fwd"]))))
        rot = math.acos(cosang) / fov
        dist = max(0.3, norm(sub(b["tgt"], b["cam"])))
        tr = sub(b["cam"], a["cam"])
        f = b["fwd"]
        along = sum(x * y for x, y in zip(tr, f))
        lat = norm([t - along * ff for t, ff in zip(tr, f)])
        zoom = abs(along) / dist + abs(b["lens"] - a["lens"]) / b["lens"]
        view[i] = rot + lat / dist / fov + zoom * 0.5
    view[0] = view[1] if n > 1 else 0
    static = spans([view[i] < TH_VIEW for i in range(n)], MIN_STATIC)
    # 硬切唔算郁：view 一格好大就係切鏡
    cuts = [i for i in range(1, n) if view[i] > 0.25]
    # ② 線性移動
    lin = []

    def linear_check(name, P):
        if len(P) < MIN_LINEAR + 2:
            return
        flags = [False] * len(P)
        for i in range(2, len(P)):
            v1, v0 = sub(P[i], P[i - 1]), sub(P[i - 1], P[i - 2])
            sp = norm(v1)
            acc = norm(sub(v1, v0))
            flags[i] = sp > 0.004 and acc < sp * 0.004
        for a, b in spans(flags, MIN_LINEAR):
            if not any(a <= c <= b for c in cuts) or name != "鏡頭":
                lin.append((name, a, b))
    linear_check("鏡頭", [r["cam"] for r in rows])
    linear_check("mascot 成個人", [r["root"] for r in rows])
    names = rows[0]["p"].keys()
    for nm in names:
        linear_check(nm, [r["p"].get(nm, [0, 0, 0]) for r in rows])
    return dict(n=n, fps=fps, idle=idle, static=static, linear=lin, cuts=cuts,
                feat=sum(1 for r in rows if r["feat"]))


def load(tag):
    out = {}
    d = os.path.join(HERE, "_audit", tag)
    for s in range(8):
        p = os.path.join(d, f"shot_{s}.json")
        if os.path.exists(p):
            out[s] = analyse(json.load(open(p)))
    return out


def summary(res):
    tot_idle = sum((b - a + 1) for r in res.values() for a, b in r["idle"])
    n_idle = sum(len(r["idle"]) for r in res.values())
    n_static = sum(len(r["static"]) for r in res.values())
    t_static = sum((b - a + 1) for r in res.values() for a, b in r["static"])
    n_lin = sum(len(r["linear"]) for r in res.values())
    t_lin = sum((b - a + 1) for r in res.values() for _, a, b in r["linear"])
    frames = sum(r["n"] for r in res.values())
    return dict(n_idle=n_idle, t_idle=tot_idle / 24, n_static=n_static, t_static=t_static / 24, n_lin=n_lin,
                t_lin=t_lin / 24, total=frames / 24)


def table(res, title):
    L = [f"### {title}", "", "| 鏡頭 | 長度 | mascot 呆等（>0.5 秒） | 鏡頭靜止（>2 秒） | 線性機械移動（≥1 秒） |", "|---|---|---|---|---|"]
    for s, r in sorted(res.items()):
        f = lambda a, b: f"{a / 24:.1f}–{(b + 1) / 24:.1f}s"  # noqa: E731
        idle = "、".join(f(a, b) for a, b in r["idle"]) or "冇"
        st = "、".join(f(a, b) for a, b in r["static"]) or "冇"
        ln = "、".join(f"{nm} {f(a, b)}" for nm, a, b in r["linear"]) or "冇"
        L.append(f"| {s} | {r['n'] / 24:.1f}s | {idle} | {st} | {ln} |")
    sm = summary(res)
    L += ["", f"合計：呆等 {sm['n_idle']} 段共 {sm['t_idle']:.1f} 秒；鏡頭靜止 {sm['n_static']} 段共 {sm['t_static']:.1f} 秒；"
          f"線性移動 {sm['n_lin']} 段共 {sm['t_lin']:.1f} 秒（全片 {sm['total']:.1f} 秒）", ""]
    return "\n".join(L), sm


if __name__ == "__main__":
    tags = [a for a in sys.argv[1:] if not a.startswith("--")]
    md = sys.argv[sys.argv.index("--md") + 1] if "--md" in sys.argv else None
    outs, sums = [], []
    for t in tags:
        if md and t == md:
            continue
        txt, sm = table(load(t), t)
        outs.append(txt)
        sums.append((t, sm))
    print("\n".join(outs))
    if md:
        head = ["# 卡位審計：前後比較", "",
                f"門檻：mascot 喺鏡而關節每格移動 < {TH_MASCOT} 米（約每秒 {TH_MASCOT * 24:.2f} 米）連續 > 0.5 秒＝呆等；"
                f"畫面內容每格移動 < 畫面高度 {TH_VIEW * 100:.2f}% 連續 > 2 秒＝鏡頭靜止；速度唔變（加速度 < 速度 0.4%）連續 ≥ 1 秒＝線性機械移動。"
                "工具：`shots/audit_hook.py`（Blender 逐格讀世界座標）＋ `shots/audit_report.py`。", "",
                "| 指標 | " + " | ".join(t for t, _ in sums) + " |", "|---|" + "---|" * len(sums)]
        for k, lab in (("n_idle", "呆等段數"), ("t_idle", "呆等總秒數"), ("n_static", "靜止機位段數"),
                       ("t_static", "靜止機位總秒數"), ("n_lin", "線性移動段數"), ("t_lin", "線性移動總秒數"),
                       ("total", "全片秒數")):
            head.append(f"| {lab} | " + " | ".join(f"{sm[k]:.1f}" if isinstance(sm[k], float) else str(sm[k])
                                                    for _, sm in sums) + " |")
        open(md, "w").write("\n".join(head) + "\n\n" + "\n".join(outs) + "\n")
        print("→", md)
