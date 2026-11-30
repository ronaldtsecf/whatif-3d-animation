# 共用庫（dryice.py）：ep06「呼氣變乾冰」加，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 乾冰同「凍」嘅嘢：乾冰（米粒、方粒、一堆、山、一層）、貼地白霧、白霜、凍紫手、繃帶手、凍紅鼻、褲腳霜、
# 頸巾毛氈、打冷震、乞嚏、「…」氣泡、放大鏡、木乃伊包紮、鬆咗嘅繃帶、Zzz。
# 全部 keyframe，冇物理模擬。乾冰一律唔准近口面（離嘴 ≥ 0.45 米），夾嘢用 comedy.make_tongs。
import bpy
import bmesh
import math
import random
from mathutils import Vector

import harbour as H
import mascot as M
import fx as FX
import comedy as C

R = math.radians
key = M.key


# ================================================================ 材質

def m_dry_ice():
    """乾冰：白中帶淺藍、少少自發光（喺陰影位都似凍）。"""
    return H.mat("dryice", "#EEF5FF", rough=0.42, emit="#DCE9FF", strength=0.18, spec=0.5)


def m_frost():
    return H.mat("frost", "#FFFFFF", rough=0.3, emit="#E8F4FF", strength=0.6)


def m_fog():
    """貼地白霧：同 fx 蒸氣一樣柔邊半透明，淡少少。"""
    # v2（ep06 審片）：淡少少、灰少少，底 1/4 字幕區唔好成片白
    return H.fade_mat("fx_fog", "#E4E9EE", emit="#FFFFFF", strength=0.18, alpha=0.6, rough=1.0, soft=True)


# ================================================================ 乾冰本身

def _lumpy(bm, amp, seed):
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.28) for _ in range(6)]
    for v in bm.verts:
        n = v.co.normalized() if v.co.length > 1e-6 else Vector((0, 0, 1))
        d = amp * (math.sin(n.x * 5 + ph[0]) * math.sin(n.y * 4 + ph[1]) + 0.6 * math.sin(n.z * 6 + ph[2]))
        v.co += n * d


def make_dry_ice(name, size=0.1, kind="cube", seed=1, parent=None):
    """kind：'pellet'（米粒咁細，長形圓角）／'cube'（方粒，圓角、面凹凸少少）／'chunk'（一舊唔規則）。
    size＝最長邊（米）。原點喺中心。"""
    m = m_dry_ice()
    bm = bmesh.new()
    if kind == "pellet":
        M._capsule(bm, size * 0.32, size * 0.55, seg=10)
        for v in bm.verts:
            v.co = Vector((v.co.x, v.co.y, v.co.z - size * 0.0))
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=M.Matrix.Rotation(R(90), 3, "Y"))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(size * 0.27, 0, 0))
    elif kind == "chunk":
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=size * 0.5)
        for v in bm.verts:
            v.co = Vector((v.co.x * 1.1, v.co.y * 0.95, v.co.z * 0.8))
        _lumpy(bm, size * 0.06, seed)
    else:
        bmesh.ops.create_cube(bm, size=size)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=size * 0.12, segments=2, affect="EDGES")
        _lumpy(bm, size * 0.015, seed)
    o = C._obj(name, bm, m, parent, smooth=kind != "cube")
    M.mark_hazard(o, "dry_ice")            # 安全檢查：乾冰唔准近口面（make_mountain 嘅山上舊舊會撕走）
    return o


def make_pile(name, center, n=30, radius=0.25, size=0.05, seed=3, height=1.0, f_grow=None, kind="cube"):
    """一堆乾冰粒（中間高、邊位疏）。f_grow＝(f0, f1)：粒粒由中間開始逐粒彈出（堆大）。return [物件]。"""
    rnd = random.Random(seed)
    c = Vector(center)
    out = []
    for k in range(n):
        a = rnd.uniform(0, math.tau)
        r = radius * math.sqrt(rnd.uniform(0, 1))
        h = height * size * 2.2 * (1 - (r / radius) ** 1.5) * rnd.uniform(0.3, 1.0)
        p = c + Vector((math.cos(a) * r, math.sin(a) * r, size * 0.45 + max(0.0, h)))
        s = size * rnd.uniform(0.7, 1.25)
        o = make_dry_ice(f"{name}_{k}", s, kind, seed=seed * 100 + k)
        o.location = p
        o.rotation_euler = (rnd.uniform(-0.4, 0.4), rnd.uniform(-0.4, 0.4), rnd.uniform(0, 3))
        if f_grow:
            f0, f1 = f_grow
            fk = int(f0 + (f1 - f0) * (r / radius * 0.6 + 0.4 * k / max(1, n - 1)))
            C.show_at(o, max(2, fk), 1.0)
        out.append(o)
    return out


def make_mountain(name, loc, height=6.0, radius=7.0, seed=5, chunks=60):
    """乾冰山：凹凸唔平嘅白色圓錐（格網＋雜訊），表面撒一舊舊乾冰。原點喺山腳中心。"""
    root = H.empty(name, loc=loc)
    m = m_dry_ice()
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.28) for _ in range(6)]
    bm = bmesh.new()
    N = 48
    vs = {}
    for i in range(N + 1):
        for j in range(N + 1):
            x = -radius + 2 * radius * i / N
            y = -radius + 2 * radius * j / N
            d = math.hypot(x, y) / radius
            z = height * max(0.0, 1 - d ** 1.25) ** 1.1
            if d < 1.0:
                z += height * 0.05 * (math.sin(x * 1.7 + ph[0]) * math.sin(y * 1.3 + ph[1]) +
                                      0.5 * math.sin(x * 3.1 + y * 2.3 + ph[2])) * (1 - d)
            vs[i, j] = bm.verts.new((x, y, max(-0.05, z - 0.05)))
    for i in range(N):
        for j in range(N):
            bm.faces.new((vs[i, j], vs[i + 1, j], vs[i + 1, j + 1], vs[i, j + 1]))
    C._obj(name + "_body", bm, m, root, smooth=True)
    for k in range(chunks):
        a = rnd.uniform(0, math.tau)
        d = math.sqrt(rnd.uniform(0.02, 0.92))
        x, y = math.cos(a) * d * radius, math.sin(a) * d * radius
        z = height * max(0.0, 1 - d ** 1.25) ** 1.1
        o = make_dry_ice(f"{name}_c{k}", rnd.uniform(0.25, 0.6) * radius / 7.0, "chunk", seed=seed * 50 + k,
                         parent=root)
        o.location = (x, y, z)
        o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))
        del o["whatif_hazard"]             # 乾冰山係遠景佈景，唔入安全檢查
    return root


def make_slab(name, center, size_xy, depth, seed=7, parent=None, mat=None):
    """一層乾冰（例如鋪滿足球場）：頂面凹凸嘅白色厚板。原點喺底面中心。mat＝另一隻材質（例如暗少少，免得字幕位成片白）。"""
    m = mat or m_dry_ice()
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.28) for _ in range(4)]
    bm = bmesh.new()
    nx, ny = 60, 40
    sx, sy = size_xy
    top, bot = {}, {}
    for i in range(nx + 1):
        for j in range(ny + 1):
            x = -sx / 2 + sx * i / nx
            y = -sy / 2 + sy * j / ny
            z = depth * (1 + 0.12 * math.sin(x * 2.3 + ph[0]) * math.sin(y * 1.9 + ph[1]) +
                         0.06 * math.sin(x * 7.1 + y * 5.3 + ph[2]))
            top[i, j] = bm.verts.new((x, y, z))
            bot[i, j] = bm.verts.new((x, y, 0.0))
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((top[i, j], top[i + 1, j], top[i + 1, j + 1], top[i, j + 1]))
    for i in range(nx):
        bm.faces.new((bot[i, 0], bot[i + 1, 0], top[i + 1, 0], top[i, 0]))
        bm.faces.new((top[i, ny], top[i + 1, ny], bot[i + 1, ny], bot[i, ny]))
    for j in range(ny):
        bm.faces.new((top[0, j], top[0, j + 1], bot[0, j + 1], bot[0, j]))
        bm.faces.new((bot[nx, j], bot[nx, j + 1], top[nx, j + 1], top[nx, j]))
    o = C._obj(name, bm, m, parent, loc=center, smooth=True)
    if max(sx, sy) <= 1.0:                 # 細塊先入安全檢查；大面積乾冰層（鋪滿球場）係佈景
        M.mark_hazard(o, "dry_ice")
    return o


# ================================================================ 白霧（貼地流）

def fog_floor(src, f0, f1, every=3, life=60, spread=0.7, size=0.16, z=None, seed=1, peak=0.65, flow=(0.0, 0.0),
              grow=2.2, flat=0.32, f_fadeout=None, mat=None, rise=0.04):
    """乾冰白霧：由 src（Vector 或者 path(f)）冒出，貼住地面向四面慢慢流開、攤大、淡走。
    z＝地面高度（唔畀就用 src 嘅 z）。flat＝高度比例（貼地扁）。每次 2 嚿，大細唔一（唔似棉花球）。"""
    rnd = random.Random(seed)
    m = mat or m_fog()
    out = []
    f = f0
    i = 0
    stop = f1 if f_fadeout is None else min(f1, f_fadeout)
    while f < stop:
        c0 = src(f) if callable(src) else Vector(src)
        for sub in range(2):
            a = rnd.uniform(0, math.tau)
            c = Vector((c0.x + rnd.uniform(-1, 1) * size * 0.5, c0.y + rnd.uniform(-1, 1) * size * 0.5,
                        (c0.z if z is None else z) + size * flat * 0.6))
            o = FX._obj(f"fog_{seed}_{i}", FX.mesh_puff(i % 5), m)
            s0 = size * rnd.uniform(0.55, 1.1)
            L = int(life * rnd.uniform(0.8, 1.25))
            pk = peak * rnd.uniform(0.5, 0.85)
            d = spread * rnd.uniform(0.5, 1.1)
            for k in range(0, L + 1, 4):
                t = k / L
                r = d * t ** 0.6
                p = c + Vector((math.cos(a) * r + flow[0] * t, math.sin(a) * r + flow[1] * t, rise * t))
                FX.loc_key(o, f + k, p)
                sc = s0 * (0.5 + grow * t ** 0.6)
                FX.scale_key(o, f + k, (sc, sc * rnd.uniform(0.8, 1.2), sc * flat))
                al = pk * min(1.0, t / 0.2) * (1 - max(0.0, (t - 0.35) / 0.65)) ** 1.3
                FX.alpha_key(o, f + k, al)
            FX.scale_key(o, f - 1, 0, "CONSTANT")
            FX.scale_key(o, f + L + 1, 0, "CONSTANT")
            o.rotation_euler = (0, 0, rnd.uniform(0, 3))
            out.append(o)
            i += 1
        f += every
    return out


def fog_carpet(name, center, size_xy, f_in, f_full, f_end, z=0.0, h0=0.05, h1=0.25, n=60, seed=4, peak=0.7,
               puff=None, f_out=None, mat=None):
    """一張貼地白霧地氈（車廂、球場）：好多嚿扁霧排滿 size_xy，f_in 至 f_full 淡入同由 h0 厚到 h1，
    每嚿慢慢飄同起伏（唔會靜止）；f_out＝(f0, f1) 淡走（例如開門流走）。"""
    rnd = random.Random(seed)
    m = mat or m_fog()
    c = Vector((center[0], center[1], 0.0))
    sx, sy = size_xy
    ps = puff or max(sx, sy) / math.sqrt(n) * 1.1
    out = []
    for k in range(n):
        p0 = c + Vector((rnd.uniform(-0.5, 0.5) * sx, rnd.uniform(-0.5, 0.5) * sy, z))
        o = FX._obj(f"{name}_{k}", FX.mesh_puff(k % 5), m)
        o.rotation_euler = (0, 0, rnd.uniform(0, 3))
        s = ps * rnd.uniform(0.7, 1.3)
        ph = rnd.uniform(0, 6.28)
        pk = peak * rnd.uniform(0.6, 1.0)
        fi = f_in + int(rnd.uniform(0, 0.35) * max(1, f_full - f_in))
        FX.scale_key(o, 0, 0, "CONSTANT")
        FX.scale_key(o, fi - 1, 0, "CONSTANT")
        for f in range(fi, f_end + 1, 6):
            t = min(1.0, (f - fi) / max(1, f_full - fi))
            h = h0 + (h1 - h0) * t
            q = p0 + Vector((0.15 * ps * math.sin(f * 0.03 + ph), 0.12 * ps * math.cos(f * 0.025 + ph), h * 0.45))
            FX.loc_key(o, f, q)
            FX.scale_key(o, f, (s * (1 + 0.08 * math.sin(f * 0.05 + ph)), s, max(0.02, h) * (1 + 0.1 * math.sin(f * 0.07 + ph))))
            a = pk * min(1.0, (f - fi) / 18.0)
            if f_out and f >= f_out[0]:
                a *= max(0.0, 1 - (f - f_out[0]) / max(1, f_out[1] - f_out[0]))
            FX.alpha_key(o, f, a)
        out.append(o)
    return out


# ================================================================ 凍傷、白霜、凍紅鼻（連戲）

def frost_specks(parent, f, n=10, r=0.06, seed=2, loc=(0, 0, 0), size=0.012, name="frost"):
    """白霜點：一粒粒白色細晶粒貼住 parent 周圍（例如手指頭、褲腳），f 開始逐粒彈出。"""
    rnd = random.Random(seed)
    m = m_frost()
    out = []
    for k in range(n):
        a = rnd.uniform(0, math.tau)
        b = rnd.uniform(-0.9, 0.9)
        p = Vector(loc) + Vector((math.cos(a) * r * math.sqrt(1 - b * b), math.sin(a) * r * math.sqrt(1 - b * b), b * r))
        o = C.ell(f"{name}_{seed}_{k}", (size * rnd.uniform(0.7, 1.3),) * 3, m, parent, tuple(p), seg=8, rings=5)
        C.show_at(o, f + k % 6, 1.0)
        out.append(o)
    return out


def frozen_hand(ch, side, f, blend=10, frost=True):
    """凍到發紫：手套上一層紫色（由 f 開始 blend 格脹出嚟），手指頭結白霜。return [物件]。"""
    hd = ch.L["hand" + side]
    m = H.mat("frozen_purple", "#8C6CCB", rough=0.5)
    o = C.ell(f"{ch.name}_frozen{side}", (0.07, 0.066, 0.078), m, hd, (0, 0, -0.062), coll=ch.coll)
    key(o, "scale", 0, [0, 0, 0], "CONSTANT")
    key(o, "scale", f - 1, [0, 0, 0], "CONSTANT")
    key(o, "scale", f, [0.6, 0.6, 0.35])
    key(o, "scale", f + blend, [1, 1, 1], "BACK", "EASE_OUT")
    out = [o]
    # 手腕都凍紫（手揸住嘢、手套位俾遮住時都睇得出）
    w = C.cyl(f"{ch.name}_frozenw{side}", 0.074, 0.07, m, ch.L["fore" + side], (0, 0, -0.17), coll=ch.coll)
    key(w, "scale", 0, [0, 0, 0], "CONSTANT")
    key(w, "scale", f - 1, [0, 0, 0], "CONSTANT")
    key(w, "scale", f, [1, 1, 0.2])
    key(w, "scale", f + blend, [1, 1, 1], "BACK", "EASE_OUT")
    out.append(w)
    if frost:
        out += frost_specks(ch.L["fore" + side], f + blend // 2, n=8, r=0.08, seed=13 if side == "L" else 14,
                            loc=(0, 0, -0.16), name=f"{ch.name}_wfrost{side}")
        out += frost_specks(hd, f + blend // 2, n=12, r=0.072, seed=11 if side == "L" else 12, loc=(0, -0.01, -0.07),
                            name=f"{ch.name}_hfrost{side}")
    return out


def hand_bandage(ch, side, f, name=None):
    """包咗繃帶嘅手：白色大手套（蓋住原本隻手）＋手腕一圈＋一條尾。由 f 起出（唔彈）。"""
    nm = name or f"{ch.name}_hband{side}"
    hd = ch.L["hand" + side]
    m = H.mat("bandage", "#F7F4EC", rough=0.9)
    root = C.empty(nm, hd)
    C.ell(nm + "_mit", (0.074, 0.07, 0.084), m, root, (0, 0, -0.064), coll=ch.coll)
    for k, z in enumerate((-0.03, -0.075, -0.115)):
        C.cyl(f"{nm}_ring{k}", 0.077 - 0.008 * k, 0.012, H.mat("bandage_line", "#E3DED2", rough=0.9), root,
              (0, 0, z), rot=(R(8 * (k - 1)), 0, 0), coll=ch.coll)
    C.cyl(nm + "_wrist", 0.078, 0.05, m, ch.L["fore" + side], (0, 0, -0.19), coll=ch.coll)
    C.show_at(root, f, pop=False)
    return root


def loose_bandage(ch, side, f, length=0.32, name=None):
    """繃帶鬆咗：由手腕跌落一條長布（f 開始由短變長、搖兩搖）。"""
    nm = name or f"{ch.name}_loose{side}"
    m = H.mat("bandage", "#F7F4EC", rough=0.9)
    piv = C.empty(nm, ch.L["fore" + side], (0.03, 0, -0.2))
    strip = C.box(nm + "_strip", (0.03, 0.006, length / 2), m, piv, (0, 0, -length / 2), coll=ch.coll)
    key(piv, "scale", 0, [0, 0, 0], "CONSTANT")
    key(piv, "scale", f - 1, [0, 0, 0], "CONSTANT")
    key(piv, "scale", f, [1, 1, 0.1])
    key(piv, "scale", f + 8, [1, 1, 1], "BACK", "EASE_OUT")
    for k, t in enumerate(range(f, f + 60, 6)):
        key(piv, "rotation_euler", t, [R(20 * math.sin(k * 1.1) * (0.85 ** k)), 0, R(12 * math.cos(k * 0.9) * (0.85 ** k))])
    return piv


def red_nose(ch, f, name=None):
    """凍紅鼻：面中間一粒紅波波（凍到）。"""
    nm = name or f"{ch.name}_rednose"
    p, n = C.head_surf(0.0, -0.06, 0.02)
    o = C.ell(nm, (0.05, 0.035, 0.042), H.mat("cold_nose", "#E0525A", rough=0.4, emit="#E0525A", strength=0.15),
              ch.N["head_c"], tuple(p), coll=ch.coll)
    C.show_at(o, f, 1.0)
    return o


def pant_frost(ch, f):
    """褲腳結霜：兩隻腳褲腳一圈白霜＋霜點。"""
    out = []
    for side in ("L", "R"):
        sh = ch.L["shin" + side]
        o = C.cyl(f"{ch.name}_pfrost{side}", 0.092, 0.05, m_frost(), sh, (0, 0, -0.18), coll=ch.coll)
        C.show_at(o, f, 1.0)
        out.append(o)
        out += frost_specks(sh, f + 2, n=8, r=0.09, seed=21 if side == "L" else 22, loc=(0, 0, -0.14), size=0.014,
                            name=f"{ch.name}_pfs{side}")
    return out


def neck_blanket(ch, f, name=None, col="#E07A2E", col2="#24407A"):
    """頸巾毛氈：圍住頸（一圈厚布）＋披喺膊頭後面（一塊布），格仔色。由 f 起出。"""
    nm = name or f"{ch.name}_blanket"
    m = H.mat("blanket", col, rough=0.95)
    m2 = H.mat("blanket2", col2, rough=0.95)
    root = C.empty(nm, ch.L["chest"], (0, 0, 0.33))
    bpy.ops.mesh.primitive_torus_add(major_radius=0.25, minor_radius=0.075, major_segments=28, minor_segments=10)
    t = bpy.context.active_object
    t.name = nm + "_ring"
    H.link(t, m, smooth=True, parent=root)
    t.scale = (1.0, 0.9, 1.0)
    for k in range(3):
        C.cyl(f"{nm}_stripe{k}", 0.33, 0.02, m2, root, (0, 0, -0.03 + 0.03 * k), seg=24).scale = (1.0, 0.92, 1.0)
    cape = C.box(nm + "_cape", (0.3, 0.02, 0.24), m, root, (0, 0.2, -0.24), rot=(R(-8), 0, 0))
    C.box(nm + "_capes", (0.3, 0.022, 0.025), m2, root, (0, 0.2, -0.16), rot=(R(-8), 0, 0))
    tail = C.box(nm + "_tail", (0.06, 0.02, 0.14), m, root, (0.12, -0.2, -0.12), rot=(R(10), 0, R(-8)))
    C.show_at(root, f, pop=False)
    return root


def mummy_wrap(ch, f):
    """木乃伊：頭（額頭一圈＋下巴兜）、兩隻手、身同腳都纏住繃帶，眼同嘴露出。"""
    C.bandage_head(ch, f, name="mband")
    C.chin_wrap(ch, f, name="mchin")
    m = H.mat("bandage", "#F7F4EC", rough=0.9)
    ml = H.mat("bandage_line", "#E3DED2", rough=0.9)
    out = []
    for side in ("L", "R"):
        for node, z, r in (("arm" + side, -0.08, 0.086), ("arm" + side, -0.17, 0.082), ("fore" + side, -0.05, 0.078),
                           ("fore" + side, -0.13, 0.075), ("shin" + side, -0.06, 0.09), ("thigh" + side, -0.12, 0.094)):
            o = C.cyl(f"{ch.name}_mw_{node}_{int(abs(z) * 100)}", r, 0.07, m if z > -0.1 else ml, ch.L[node], (0, 0, z),
                      rot=(R(10), 0, 0), coll=ch.coll)
            C.show_at(o, f, pop=False)
            out.append(o)
        out.append(hand_bandage(ch, side, f))
    for k, z in enumerate((0.02, 0.14, 0.26)):
        o = C.cyl(f"{ch.name}_mw_chest{k}", 0.265, 0.05, m if k % 2 == 0 else ml, ch.L["chest"], (0, 0, z),
                  rot=(R(6 * (k - 1)), R(4), 0), coll=ch.coll)
        o.scale = (1.0, 0.88, 1.0)
        C.show_at(o, f, (1.0, 0.88, 1.0), pop=False)
        out.append(o)
    return out


# ================================================================ 動作

def shiver(ch, f0, f1, amp=0.012, every=2, seed=3):
    """打冷震：成個人細細幅左右震（key 喺 squash 節點位置，唔撞其他動作 key）。"""
    rnd = random.Random(seed)
    n = ch.N["squash"]
    key(n, "location", f0 - 1, [0, 0, 0])
    k = 0
    for f in range(f0, f1, every):
        a = amp * (0.7 + 0.3 * rnd.random())
        key(n, "location", f, [a if k % 2 == 0 else -a, 0, 0.004 * (k % 2)], "LINEAR")
        k += 1
    key(n, "location", f1, [0, 0, 0])


def sneeze(ch, s, big=True):
    """乞嚏：「乞…乞…」頭仰後兩下（鼻郁、眼瞇）→「嗤！」成個人向前縮、閉眼、壓扁 → 彈返。return 嗤嗰格。"""
    M.set_expression(ch, s, "worried", blend=3, eyes="half", mouth="O", mouth_size=0.6)
    pose(ch, s)
    for k in range(2):
        t = s + 5 + k * 8
        pose(ch, t, head=(-14 - 6 * k, 0, 0), neck=(-6, 0, 0), spine=(-6 - 3 * k, 0, 0), squash=1.03 + 0.02 * k,
             shL=(0, 0, 0.03), shR=(0, 0, 0.03))
        pose(ch, t + 4, head=(-8, 0, 0), spine=(-3, 0, 0), squash=1.0)
        M.set_expression(ch, t, "worried", blend=2, eyes="closed" if k else "half", mouth="O", mouth_size=0.7 + 0.2 * k)
    f = s + 22
    pose(ch, f - 2, head=(-22, 0, 0), neck=(-8, 0, 0), spine=(-10, 0, 0), squash=1.07, shL=(0, 0, 0.05),
         shR=(0, 0, 0.05))
    pose(ch, f + 1, head=(24, 0, 0), neck=(8, 0, 0), spine=(22, 0, 0), squash=0.82, hips_loc=(0, -0.03, -0.05),
         armL=(30, 20, 0), armR=(30, 20, 0), foreL=(60, 0), foreR=(60, 0))
    M.set_expression(ch, f, "deadpan", blend=0, eyes="closed", mouth="O", mouth_size=1.2, blush=0.6)
    pose(ch, f + 7, head=(6, 0, 0), spine=(4, 0, 0), squash=1.04)
    pose(ch, f + 12)
    return f


pose = M.pose


def stretch_yawn(ch, s):
    """訓醒伸懶腰：兩手舉高、身拉長、打個呵欠（O 嘴、閉眼），再攤返。return 完結格。"""
    M.set_expression(ch, s, "deadpan", blend=3, eyes="closed", mouth="O", mouth_size=1.0)
    pose(ch, s)
    up = dict(reachL=(0.18, -0.05, 0.85), reachR=(-0.18, -0.05, 0.85), poleL=(0.9, 0.2, -0.3), poleR=(-0.9, 0.2, -0.3),
              max_stretch=1.5, spine=(-10, 0, 0), head=(-14, 0, 0), squash=1.08)
    pose(ch, s + 10, interp="BEZIER", easing="EASE_OUT", **up)
    M.set_hand(ch, s + 8, "both", "open", blend=2)
    up2 = dict(up)
    up2.update(spine=(-12, 0, 6), head=(-12, 0, 8), squash=1.1)
    pose(ch, s + 18, **up2)
    pose(ch, s + 24, **up)
    M.set_expression(ch, s + 22, "content", blend=3)
    M.set_hand(ch, s + 26, "both", "mitten", blend=2)
    pose(ch, s + 32)
    return s + 32


# ================================================================ 道具、符號

def make_magnifier(name="magnifier", r=0.11):
    """放大鏡：深藍手柄＋橙色框＋淺藍半透明鏡。握位喺原點，鏡沿本地 -Z 方向（同鉗一樣跟手指方向）。"""
    root = C.empty(name)
    mh = H.mat("mag_handle", "#24407A", rough=0.5)
    mf = H.mat("mag_frame", "#F28900", rough=0.4)
    ml = H.mat("mag_lens", "#CDE8FF", rough=0.05, alpha=0.32, spec=0.9)
    C.cyl(name + "_hd", 0.02, 0.16, mh, root, (0, 0, -0.06))
    lens = C.empty(name + "_lens", root, (0, 0, -0.14 - r))
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.014, major_segments=32, minor_segments=8)
    t = bpy.context.active_object
    t.name = name + "_ring"
    H.link(t, mf, smooth=True, parent=lens)
    t.rotation_euler = (R(90), 0, 0)
    C.cyl(name + "_glass", r, 0.006, ml, lens, rot=(R(90), 0, 0), seg=32)
    return dict(root=root, lens=lens)


def dots_bubble(ch, f0, f1, name=None):
    """「…」：頭頂右邊三粒深藍點逐粒彈出（失望／無言）。"""
    nm = name or f"{ch.name}_dots"
    m = H.mat("dots", "#24407A", rough=0.5)
    root = C.empty(nm, ch.N["head_c"], (0.15, -0.1, 0.62))
    out = []
    for k in range(3):
        o = C.ell(f"{nm}{k}", (0.045, 0.03, 0.045), m, root, (0.12 * k, 0, 0), coll=ch.coll)
        C.show_at(o, f0 + 5 * k, 1.0)
        key(o, "scale", f1 - 3, [1, 1, 1])
        key(o, "scale", f1, [0, 0, 0])
        out.append(o)
    return root


def zzz(ch, f0, f1, every=14, name=None):
    """訓覺 Zzz：頭邊飄出深藍「Z」字（3D 字），一個個升高淡走。"""
    nm = name or f"{ch.name}_z"
    m = H.mat("zzz", "#24407A", rough=0.5, emit="#24407A", strength=0.2)
    out = []
    k = 0
    for f in range(f0, f1 - 12, every):
        cu = bpy.data.curves.new(f"{nm}{k}", "FONT")
        cu.body = "Z"
        cu.align_x = "CENTER"
        cu.extrude = 0.02
        cu.size = 0.22 + 0.06 * (k % 3)
        o = bpy.data.objects.new(f"{nm}{k}", cu)
        bpy.context.scene.collection.objects.link(o)
        o.data.materials.append(m)
        o.parent = ch.N["head_c"]
        o.rotation_euler = (R(90), 0, R(-12))
        x0 = 0.42
        key(o, "location", f, [x0, -0.2, 0.25])
        key(o, "location", f + 24, [x0 + 0.25, -0.25, 0.75])
        key(o, "scale", f - 1, [0, 0, 0], "CONSTANT")
        key(o, "scale", f, [0.3] * 3, "BACK", "EASE_OUT")
        key(o, "scale", f + 5, [1] * 3)
        key(o, "scale", f + 18, [1] * 3)
        key(o, "scale", f + 24, [0, 0, 0])
        out.append(o)
        k += 1
    return out
