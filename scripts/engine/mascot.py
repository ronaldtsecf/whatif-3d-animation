# 共用庫（mascot.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# What-if 角色（mascot）動作庫（Blender 5.x bpy，全程式生成，唔用外部模型）
# 想換顏色：喺 _body.py 開頭 M.COL.update(navy="#xxxxxx", coat="#xxxxxx") 就得（褲／恤衫用 navy 呢個名）。
"""
用法（喺其他場景 script）：

    import sys; sys.path.insert(0, "<mascot.py 所在夾>")
    import mascot as M
    ch = M.make_mascot("kid", loc=(0, 0, 0), yaw=0, goggles="neck")   # goggles: "neck"／"eyes"／None
    f = M.action_walk(ch, 1, distance=1.2, direction=1)
    f = M.action_jump_scare(ch, f + 4)
    M.set_expression(ch, f, "smug", blend=3)
    M.add_life(ch, 1, f + 24)      # 最後先叫：佢會讀晒前面動作，計頭髮／袍襬延遲擺動

結構：每個關節有兩粒 empty —— <關節>_act（動作層 key）→ <關節>_life（常駐生命層 key）→ 網格。
兩層各自 key，所以動作、表情、生命層可以疊加，唔會互相覆蓋。
座標：原點喺兩腳中間地面，角色預設面向 -Y（向鏡頭）；角色左手喺 +X（即畫面右邊）。
"""
import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler, Quaternion
from bpy_extras import anim_utils

FPS = 24
R = math.radians

# ---------------------------------------------------------------- 顏色／材質

def _lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


COL = dict(
    skin="#F6D2B5", skin_dark="#E8B595", hair="#17171C", coat="#F4F1EA", navy="#2B6E66", shoe="#1F4A45",
    eye="#2E1A0E", iris="#7A4826", white="#FFFFFF", blush="#F49C92", flush="#E2574C", mouth="#7A2630",
    tongue="#E2707A", pen="#F28900", pen_tip="#3A3A3A", lens="#A9D4F0", frame="#3C8D80", strap="#2B6E66",
    sweat="#8FD3FF", star="#FFC83A", question="#F28900", exclaim="#E53935", anger="#E53935", smoke="#8E8E8E",
)

_MATS = {}


def _mat(key, hexcol, rough=0.6, emit=0.0, alpha=1.0, metallic=0.0, spec=0.35):
    name = "msc_" + key
    if name in _MATS and _MATS[name].name in bpy.data.materials:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    col = _lin(hexcol)
    p.inputs["Base Color"].default_value = col
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metallic
    for k in ("Specular IOR Level", "Specular"):
        if k in p.inputs:
            p.inputs[k].default_value = spec
            break
    if emit > 0:
        ek = "Emission Color" if "Emission Color" in p.inputs else "Emission"
        p.inputs[ek].default_value = col
        p.inputs["Emission Strength"].default_value = emit
    if alpha < 1.0:
        p.inputs["Alpha"].default_value = alpha
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            if hasattr(m, attr):
                try:
                    setattr(m, attr, val)
                except Exception:
                    pass
    m.diffuse_color = col
    _MATS[name] = m
    return m


# ---------------------------------------------------------------- keyframe 工具（Blender 5 channelbag）

_FC = {}


def _fcurve(obj, path, i, create=True):
    k = (obj.as_pointer(), path, i)
    fc = _FC.get(k)
    if fc is not None:
        return fc
    ad = obj.animation_data
    if ad is not None and ad.action is not None:
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(ad)
        if cb is not None:
            fc = cb.fcurves.find(path, index=i)
    if fc is None and create:
        obj.keyframe_insert(path, index=i, frame=-9999)
        cb = anim_utils.animdata_get_channelbag_for_assigned_slot(obj.animation_data)
        fc = cb.fcurves.find(path, index=i)
        # 刪返嗰粒臨時 key
        for kp in list(fc.keyframe_points):
            if kp.co[0] == -9999:
                fc.keyframe_points.remove(kp)
    if fc is not None:
        _FC[k] = fc
    return fc


def key(obj, path, f, vals, interp=None, easing=None):
    """喺第 f 格 key obj.path（vals 係 list）。interp 影響由呢粒 key 去下一粒 key 嗰段。"""
    for i, v in enumerate(vals):
        if v is None:
            continue
        fc = _fcurve(obj, path, i)
        kp = fc.keyframe_points.insert(f, float(v))
        if interp:
            kp.interpolation = interp
            if interp == "BACK":
                kp.back = 1.6
        if easing:
            kp.easing = easing


def get(obj, path, i, f):
    fc = _fcurve(obj, path, i, create=False)
    if fc is not None and len(fc.keyframe_points):
        return fc.evaluate(f)
    return getattr(obj, path)[i]


def get_vec(obj, path, f, n=3):
    return [get(obj, path, i, f) for i in range(n)]


def _update_all():
    for fc in list(_FC.values()):
        try:
            fc.update()
        except Exception:
            pass


def _cycles(obj, path, i, offset=False):
    fc = _fcurve(obj, path, i)
    m = fc.modifiers.new("CYCLES")
    if offset:
        m.mode_before = "REPEAT_OFFSET"
        m.mode_after = "REPEAT_OFFSET"


# ---------------------------------------------------------------- 網格工具（全部用 bmesh，唔靠 bpy.ops）

def _ellipsoid(bm, r, c=(0, 0, 0), rot=(0, 0, 0), seg=24, rings=12):
    ret = bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=1.0)
    M = Matrix.Translation(Vector(c)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((r[0], r[1], r[2], 1.0))
    bmesh.ops.transform(bm, matrix=M, verts=ret["verts"])
    return ret["verts"]


def _lathe(bm, prof, seg=24, sy=1.0, open_fn=None, c=(0, 0, 0)):
    """繞 Z 軸車出嚟嘅形（prof = [(半徑, z)...]）。open_fn(z) 畀前面開口半角（弧度）。"""
    rows, verts = [], []
    for (r, z) in prof:
        if r < 1e-6 and open_fn is None:
            v = bm.verts.new((c[0], c[1], c[2] + z))
            rows.append([v])
            verts.append(v)
            continue
        if open_fn is None:
            angs = [2 * math.pi * i / seg for i in range(seg)]
        else:
            a0 = open_fn(z)
            angs = [a0 + (2 * math.pi - 2 * a0) * i / seg for i in range(seg + 1)]
        row = [bm.verts.new((c[0] + r * math.sin(a), c[1] - r * math.cos(a) * sy, c[2] + z)) for a in angs]
        rows.append(row)
        verts += row
    closed = open_fn is None
    for A, B in zip(rows, rows[1:]):
        if len(A) == 1 and len(B) == 1:
            continue
        if len(A) == 1 or len(B) == 1:
            P, ring = (A[0], B) if len(A) == 1 else (B[0], A)
            n = len(ring)
            for i in range(n if closed else n - 1):
                bm.faces.new((P, ring[i], ring[(i + 1) % n]))
        else:
            n = len(A)
            for i in range(n if closed else n - 1):
                bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    return verts


def _capsule(bm, r, length, c=(0, 0, 0), seg=16, r2=None):
    """由 c 向 -Z 伸 length 嘅膠囊（兩頭半球）。r2 = 尾端半徑。"""
    r2 = r if r2 is None else r2
    prof = []
    n = 5
    for i in range(n + 1):
        a = math.pi / 2 * (1 - i / n)
        prof.append((r * math.cos(a), r * math.sin(a)))
    for i in range(n + 1):
        a = math.pi / 2 * i / n
        prof.append((r2 * math.cos(a), -length - r2 * math.sin(a)))
    prof[0] = (0.0, prof[0][1])
    prof[-1] = (0.0, prof[-1][1])
    return _lathe(bm, prof, seg=seg, c=c)


def _tube(bm, pts, r, seg=8, taper=0.0):
    """沿 3D 點線掃一條圓管（兩頭圓角）。用嚟砌眉、線形嘴、問號、螺旋眼。"""
    pts = [Vector(p) for p in pts]
    n = len(pts)

    def rad(i):
        if taper <= 0:
            return r
        u = i / max(n - 1, 1)
        return r * (1 - taper * (2 * abs(u - 0.5)) ** 2)

    def frame(i):
        t = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = Vector((0, 1, 0)) if abs(t.y) < 0.9 else Vector((1, 0, 0))
        u = t.cross(ref).normalized()
        v = t.cross(u).normalized()
        return t, u, v

    def ring(p, u, v, rr):
        return [bm.verts.new(p + (u * math.cos(2 * math.pi * k / seg) + v * math.sin(2 * math.pi * k / seg)) * rr)
                for k in range(seg)]

    rings = []
    verts = []
    t0, u0, v0 = frame(0)
    for (off, sc) in ((1.0, 0.0), (0.85, 0.5), (0.5, 0.85)):
        rr = rad(0) * sc
        if sc == 0.0:
            rings.append([bm.verts.new(pts[0] - t0 * rad(0) * off)])
        else:
            rings.append(ring(pts[0] - t0 * rad(0) * off, u0, v0, rr))
    for i in range(n):
        t, u, v = frame(i)
        rings.append(ring(pts[i], u, v, rad(i)))
    t1, u1, v1 = frame(n - 1)
    for (off, sc) in ((0.5, 0.85), (0.85, 0.5), (1.0, 0.0)):
        if sc == 0.0:
            rings.append([bm.verts.new(pts[-1] + t1 * rad(n - 1) * off)])
        else:
            rings.append(ring(pts[-1] + t1 * rad(n - 1) * off, u1, v1, rad(n - 1) * sc))
    for A, B in zip(rings, rings[1:]):
        if len(A) == 1:
            for k in range(seg):
                bm.faces.new((A[0], B[(k + 1) % seg], B[k]))
        elif len(B) == 1:
            for k in range(seg):
                bm.faces.new((A[k], A[(k + 1) % seg], B[0]))
        else:
            for k in range(seg):
                bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
    for rg in rings:
        verts += rg
    return verts


def _badge(bm, pts2d, depth, y0=0.0):
    """平面 2D 形（XZ 平面）向 Y 擠出厚度。用嚟砌星星眼、大笑嘴、汗滴、感嘆號。"""
    front = [bm.verts.new((x, y0 - depth / 2, z)) for x, z in pts2d]
    back = [bm.verts.new((x, y0 + depth / 2, z)) for x, z in pts2d]
    bm.faces.new(front[::-1])
    bm.faces.new(back)
    n = len(pts2d)
    for i in range(n):
        bm.faces.new((front[i], front[(i + 1) % n], back[(i + 1) % n], back[i]))
    return front + back


def _ellipse2d(ax, az, n=24, cx=0.0, cz=0.0, a0=0.0, a1=2 * math.pi):
    return [(cx + ax * math.cos(a0 + (a1 - a0) * i / n), cz + az * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n)]


def _star2d(ro, ri, n=5, rot=0.0):
    pts = []
    for i in range(n * 2):
        a = rot + math.pi / 2 + math.pi * i / n
        rr = ro if i % 2 == 0 else ri
        pts.append((rr * math.cos(a), rr * math.sin(a)))
    return pts


def _conform(verts, Rc=0.37):
    """令貼面部件跟塊面弧度向後彎（唔會兩邊浮離塊面）。"""
    for v in verts:
        d2 = v.co.x ** 2 + v.co.z ** 2
        v.co.y += Rc - math.sqrt(max(Rc * Rc - d2, 1e-6))


def _mk(name, bm, parent, mats, coll, smooth=True, loc=(0, 0, 0), mods=None):
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    for m in mats:
        me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    ob.parent = parent
    ob.location = loc
    for (kind, kw) in (mods or []):
        md = ob.modifiers.new(kind.lower(), kind)
        for a, v in kw.items():
            setattr(md, a, v)
    return ob


def _paint(verts, idx):
    for v in verts:
        for f in v.link_faces:
            f.material_index = idx


# ---------------------------------------------------------------- 頭部座標（橢球面）

HEAD_R = (0.40, 0.37, 0.37)


def _surf(x, z):
    a, b, c = HEAD_R
    t = 1 - (x / a) ** 2 - (z / c) ** 2
    y = -b * math.sqrt(max(t, 1e-4))
    n = Vector((x / a ** 2, y / b ** 2, z / c ** 2)).normalized()
    return Vector((x, y, z)), n


# ---------------------------------------------------------------- 安全檢查標記（frame/_check.py 嘅 SAFETY 用）
# 慣例：危險道具（乾冰細件、鈉、試管 limewater、針筒…）建出嚟嘅物件加 obj["whatif_hazard"] = "<類別>"
#（標喺 mesh 或者 empty 都得，empty 就連埋佢下面所有 mesh 一齊量）；遠景佈景（乾冰山、大面積乾冰層、鈉山）唔標。
# 角色頭部節點用 mark_head 標：whatif_char（名）、whatif_head（頭橢球半徑，節點本地）、whatif_head_off（橢球中心）、
# whatif_face（口面參考點，節點本地，攤平 x,y,z,x,y,z…）。淨係加 custom property，唔郁幾何。


def mark_head(node, char, radii, off, face_pts):
    node["whatif_char"] = char
    node["whatif_head"] = [float(v) for v in radii]
    node["whatif_head_off"] = [float(v) for v in off]
    node["whatif_face"] = [float(c) for p in face_pts for c in p]


def mark_hazard(obj, kind):
    obj["whatif_hazard"] = kind
    return obj


# ---------------------------------------------------------------- 角色

class Mascot:
    def __init__(self, name):
        self.name = name
        self.N = {}      # 動作層節點
        self.L = {}      # 生命層節點
        self.rest = {}   # 動作層節點嘅靜止位置
        self.V = {}      # 變體組：{組名: {變體名: obj}}
        self.acc = {}    # 配件：{名: [obj...]}
        self.state = {"variant": {}, "last_e": {}, "props": [], "expr_log": []}
        self.coll = None
        self.root = None


ARM_L1, ARM_L2 = 0.24, 0.21 + 0.065    # 上臂；前臂＋手中心
LEG_L1, LEG_L2 = 0.235, 0.235
SHOULDER = Vector((0.25, 0.0, 0.27))    # 喺 chest 空間
HIP_J = Vector((0.105, 0.0, -0.03))     # 喺 hips 空間
HIPS_Z = 0.62
ANKLE_Z = 0.12


def make_mascot(name="tc_kid", loc=(0, 0, 0), yaw=0.0, goggles="neck", collection=None):
    """砌一隻有關節嘅 mascot，return Mascot。goggles: 'neck'（掛頸）／'eyes'（戴眼）／None。"""
    ch = Mascot(name)
    coll = bpy.data.collections.new(name)
    (collection or bpy.context.scene.collection).children.link(coll)
    ch.coll = coll

    def empty(nm, parent, loc=(0, 0, 0)):
        o = bpy.data.objects.new(f"{name}_{nm}", None)
        o.empty_display_size = 0.04
        coll.objects.link(o)
        o.parent = parent
        o.location = loc
        return o

    def joint(nm, parent, loc=(0, 0, 0), base_q=None):
        if base_q is not None:
            base = empty(nm + "_base", parent, loc)
            base.rotation_mode = "QUATERNION"
            base.rotation_quaternion = base_q
            parent, loc = base, (0, 0, 0)
        a = empty(nm + "_act", parent, loc)
        l = empty(nm + "_life", a)
        ch.N[nm], ch.L[nm], ch.rest[nm] = a, l, Vector(loc)
        return l

    M_skin = _mat("skin", COL["skin"], 0.75, spec=0.25)
    M_skin2 = _mat("skin_dark", COL["skin_dark"], 0.8, spec=0.2)
    M_hair = _mat("hair", COL["hair"], 0.55, spec=0.35)
    M_coat = _mat("coat", COL["coat"], 0.75)
    M_navy = _mat("navy", COL["navy"], 0.7)
    M_shoe = _mat("shoe", COL["shoe"], 0.45, spec=0.5)
    M_eye = _mat("eye", COL["eye"], 0.25, spec=0.6)
    M_iris = _mat("iris", COL["iris"], 0.35)
    M_white = _mat("white", COL["white"], 0.3, emit=0.4)
    M_blush = _mat("blush", COL["blush"], 0.9, alpha=0.75)
    M_flush = _mat("flush", COL["flush"], 0.8)
    M_mouth = _mat("mouth", COL["mouth"], 0.5)
    M_tongue = _mat("tongue", COL["tongue"], 0.6)
    M_pen = _mat("pen", COL["pen"], 0.4)
    M_pentip = _mat("pen_tip", COL["pen_tip"], 0.4)
    M_lens = _mat("lens", COL["lens"], 0.05, alpha=0.3, spec=0.9)
    M_frame = _mat("frame", COL["frame"], 0.35)
    M_strap = _mat("strap", COL["strap"], 0.6)
    M_sweat = _mat("sweat", COL["sweat"], 0.15, emit=0.25)
    M_star = _mat("star", COL["star"], 0.3, emit=1.6)
    M_q = _mat("question", COL["question"], 0.4, emit=0.5)
    M_ex = _mat("exclaim", COL["exclaim"], 0.4, emit=0.5)
    M_smoke = _mat("smoke", COL["smoke"], 1.0, emit=0.15)

    # ---------- 節點骨架 ----------
    root = empty("root", None, loc)
    root.rotation_euler = (0, 0, R(yaw))
    ch.root = root
    ch.N["root"] = root
    ch.rest["root"] = Vector(loc)
    sq = joint("squash", root, (0, 0, 0))
    hips = joint("hips", sq, (0, 0, HIPS_Z))
    spine = joint("spine", hips, (0, 0, 0))
    chest = joint("chest", spine, (0, 0, 0.23))
    neck = joint("neck", chest, (0, 0, 0.37))
    head = joint("head", neck, (0, 0, 0.05))
    hc = empty("head_c", head, (0, 0, 0.34))          # 頭中心（面部件全部掛呢度）
    ch.N["head_c"] = hc
    mark_head(hc, name, HEAD_R, (0, 0, 0),
              [_surf(0.0, 0.06)[0], _surf(0.0, -0.085)[0], _surf(0.0, -0.175)[0], _surf(0.0, -0.3)[0],
               _surf(0.2, -0.12)[0], _surf(-0.2, -0.12)[0]])
    skirt = joint("skirt", hips, (0, 0, 0.06))

    # ---------- 腳 ----------
    for side, sx in (("L", 1), ("R", -1)):
        th = joint("thigh" + side, hips, (sx * HIP_J.x, 0, HIP_J.z))
        bm = bmesh.new()
        _capsule(bm, 0.085, LEG_L1, seg=16)
        _mk(f"{name}_thigh{side}", bm, th, [M_navy], coll)
        sh = joint("shin" + side, th, (0, 0, -LEG_L1))
        bm = bmesh.new()
        _capsule(bm, 0.079, LEG_L2 - 0.03, seg=16, r2=0.084)
        _mk(f"{name}_shin{side}", bm, sh, [M_navy], coll)
        ft = joint("foot" + side, sh, (0, 0, -LEG_L2))
        bm = bmesh.new()
        vs = _ellipsoid(bm, (0.088, 0.145, 0.07), (0, -0.045, -0.055), seg=24, rings=12)
        for v in vs:   # 鞋底整平
            if v.co.z < -0.112:
                v.co.z = -0.112 - (v.co.z + 0.112) * 0.08
        _mk(f"{name}_shoe{side}", bm, ft, [M_shoe], coll)

    # 盆骨（深藍褲頭）
    bm = bmesh.new()
    _ellipsoid(bm, (0.205, 0.15, 0.13), (0, 0, -0.02), seg=24, rings=12)
    _mk(f"{name}_pelvis", bm, hips, [M_navy], coll)

    # ---------- 身：內衫＋實驗袍上半 ----------
    bm = bmesh.new()
    _lathe(bm, [(0.0, 0.375), (0.12, 0.365), (0.2, 0.33), (0.232, 0.26), (0.24, 0.1), (0.236, -0.1),
                (0.228, -0.28), (0.0, -0.31)], seg=28, sy=0.82)
    _mk(f"{name}_shirt", bm, chest, [M_navy], coll)

    def coat_open(z):
        return 0.30 + max(0.0, z - 0.02) / 0.35 * 0.62

    bm = bmesh.new()
    _lathe(bm, [(0.13, 0.372), (0.205, 0.345), (0.255, 0.28), (0.262, 0.12), (0.262, -0.08), (0.27, -0.27)],
           seg=30, sy=0.86, open_fn=coat_open)
    _mk(f"{name}_coat", bm, chest, [M_coat], coll,
        mods=[("SOLIDIFY", dict(thickness=0.018, offset=0.0))])
    # 翻領（兩塊三角）
    for sx in (1, -1):
        bm = bmesh.new()
        pts = []
        for (z, extra, rr) in ((0.33, 0.0, 0.215), (0.04, 0.0, 0.265), (0.22, 0.42, 0.262)):
            a = coat_open(z) + extra
            pts.append(Vector((sx * (rr + 0.014) * math.sin(a), -(rr + 0.014) * math.cos(a) * 0.86, z)))
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new(vs)
        _mk(f"{name}_lapel{'L' if sx > 0 else 'R'}", bm, chest, [M_coat], coll, smooth=False,
            mods=[("SOLIDIFY", dict(thickness=0.012, offset=0.0))])
    # 心口橙色筆（角色左胸 = 畫面右）
    bm = bmesh.new()
    _paint(_capsule(bm, 0.017, 0.12, c=(0.155, -0.205, 0.17), seg=10), 0)
    _paint(_ellipsoid(bm, (0.019, 0.019, 0.02), (0.155, -0.205, 0.175), seg=10, rings=6), 1)
    _mk(f"{name}_pen", bm, chest, [M_pen, M_pentip], coll)
    # 袋口線
    bm = bmesh.new()
    _tube(bm, [(0.125, -0.214, 0.07), (0.215, -0.188, 0.07)], 0.006, seg=6)
    _mk(f"{name}_pocket", bm, chest, [_mat("pocket", "#D6D1C6", 0.8)], coll)

    # 實驗袍下襬（獨立部件，可以擺）
    def skirt_open(z):
        return 0.30 + max(0.0, -z - 0.05) * 0.35

    bm = bmesh.new()
    _lathe(bm, [(0.268, 0.02), (0.29, -0.08), (0.315, -0.2), (0.345, -0.33)], seg=30, sy=0.88, open_fn=skirt_open)
    _mk(f"{name}_skirt", bm, skirt, [M_coat], coll, mods=[("SOLIDIFY", dict(thickness=0.016, offset=0.0))])

    # ---------- 手臂 ----------
    for side, sx in (("L", 1), ("R", -1)):
        ua = joint("arm" + side, chest, (sx * SHOULDER.x, SHOULDER.y, SHOULDER.z))
        bm = bmesh.new()
        _capsule(bm, 0.078, ARM_L1 - 0.02, seg=16, r2=0.072)
        ch.__dict__.setdefault("limb", {})["upper" + side] = _mk(f"{name}_upper{side}", bm, ua, [M_coat], coll)
        fa = joint("fore" + side, ua, (0, 0, -ARM_L1))
        bm = bmesh.new()
        _paint(_capsule(bm, 0.07, 0.17, seg=16, r2=0.066), 0)
        _paint(_lathe(bm, [(0.0, -0.165), (0.071, -0.165), (0.073, -0.18), (0.071, -0.205), (0.0, -0.205)], seg=16), 1)
        ch.limb["fore" + side] = _mk(f"{name}_fore{side}", bm, fa, [M_coat, M_navy], coll)
        hd = joint("hand" + side, fa, (0, 0, -0.21))
        hv = {}
        # 拳／手套（預設）
        bm = bmesh.new()
        _ellipsoid(bm, (0.062, 0.058, 0.07), (0, 0, -0.062), seg=16, rings=10)
        _ellipsoid(bm, (0.024, 0.026, 0.04), (0, -0.05, -0.04), rot=(R(-30), 0, 0), seg=12, rings=8)
        hv["mitten"] = _mk(f"{name}_hand{side}_mitten", bm, hd, [M_skin], coll)
        # 指住
        bm = bmesh.new()
        _ellipsoid(bm, (0.058, 0.054, 0.058), (0, 0.005, -0.055), seg=16, rings=10)
        _capsule(bm, 0.021, 0.085, c=(0, -0.022, -0.085), seg=10)
        _ellipsoid(bm, (0.022, 0.024, 0.034), (0, -0.05, -0.05), rot=(R(-20), 0, 0), seg=12, rings=8)
        hv["point"] = _mk(f"{name}_hand{side}_point", bm, hd, [M_skin], coll)
        # 開掌
        bm = bmesh.new()
        _ellipsoid(bm, (0.03, 0.06, 0.058), (0, 0, -0.058), seg=16, rings=10)
        for k, ang in enumerate((-30, -10, 10, 30)):
            a = R(ang)
            base = Vector((0, 0.04 * math.sin(a) * 1.2, -0.095))
            d = Vector((0, math.sin(a), -math.cos(a)))
            p0 = base
            p1 = base + d * 0.055
            _tube(bm, [p0, p1], 0.016, seg=8)
        _ellipsoid(bm, (0.02, 0.024, 0.038), (0, -0.06, -0.035), rot=(R(-55), 0, 0), seg=12, rings=8)
        hv["open"] = _mk(f"{name}_hand{side}_open", bm, hd, [M_skin], coll)
        for k, o in hv.items():
            if k != "mitten":
                o.scale = (0, 0, 0)
        ch.V["hand" + side] = hv
        ch.state["variant"]["hand" + side] = "mitten"
        # 膊頭波（遮住關節位）
        bm = bmesh.new()
        _ellipsoid(bm, (0.083, 0.083, 0.083), (0, 0, 0), seg=16, rings=10)
        _mk(f"{name}_shoulderball{side}", bm, ua, [M_coat], coll)

    # ---------- 頸 ----------
    bm = bmesh.new()
    _lathe(bm, [(0.0, 0.12), (0.072, 0.12), (0.074, 0.0), (0.08, -0.07), (0.0, -0.07)], seg=16)
    _mk(f"{name}_neck", bm, neck, [M_skin], coll)

    # ---------- 頭 ----------
    bm = bmesh.new()
    vs = _ellipsoid(bm, HEAD_R, (0, 0, 0), seg=40, rings=24)
    for v in vs:   # 下巴微收
        if v.co.z < 0:
            k = 1 - 0.09 * (-v.co.z / HEAD_R[2]) ** 1.6
            v.co.x *= k
    _mk(f"{name}_head", bm, hc, [M_skin], coll)
    for sx in (1, -1):
        bm = bmesh.new()
        _paint(_ellipsoid(bm, (0.045, 0.032, 0.072), (sx * 0.392, 0.03, -0.035), seg=14, rings=8), 0)
        _paint(_ellipsoid(bm, (0.02, 0.02, 0.04), (sx * 0.41, 0.012, -0.035), seg=10, rings=6), 1)
        _mk(f"{name}_ear{'L' if sx > 0 else 'R'}", bm, hc, [M_skin, M_skin2], coll)
    # 鼻
    p, n = _surf(0.0, -0.085)
    bm = bmesh.new()
    _ellipsoid(bm, (0.026, 0.02, 0.02), p + n * -0.006, seg=12, rings=8)
    _mk(f"{name}_nose", bm, hc, [M_skin2], coll)

    # ---------- 頭髮：參數化外殼（邊緣乾淨，後面唔會凹凸） ----------
    a, b, c = HEAD_R

    def zline(phi):
        cph = math.cos(phi)
        z = 0.215 * cph - 0.025 * cph * cph
        d = abs(((phi + math.pi) % (2 * math.pi)) - math.pi)
        z -= 0.085 * math.exp(-((d - 1.28) / 0.16) ** 2)     # 鬢角
        if d < 1.1:                                           # 分界：角色右邊低、角色左邊（掃起嗰邊）高
            z += 0.03 * math.sin(phi) * (1 - d / 1.1)
        return z

    NU, NV = 64, 16
    bm = bmesh.new()
    top = bm.verts.new((0, 0.01, c + 0.075))
    rows = []
    for j in range(1, NV + 1):
        row = []
        for i in range(NU):
            phi = 2 * math.pi * i / NU
            zl = zline(phi)
            thmax = math.acos(max(-0.95, min(0.95, zl / c)))
            th = thmax * (j / NV) ** 0.9
            x = a * math.sin(th) * math.sin(phi)
            y = -b * math.sin(th) * math.cos(phi)
            z = c * math.cos(th)
            nn = Vector((x / a ** 2, y / b ** 2, z / c ** 2)).normalized()
            w = 1 - j / NV
            fr = max(0.0, math.cos(phi))
            lip = 0.032 * fr ** 2 * (j / NV) ** 3 * (1.0 + 0.7 * math.sin(phi))
            off = 0.02 + 0.095 * w ** 0.9 * (0.78 + 0.22 * math.cos(phi)) + lip
            row.append(bm.verts.new(Vector((x, y, z)) + nn * off))
        rows.append(row)
    for i in range(NU):
        bm.faces.new((top, rows[0][(i + 1) % NU], rows[0][i]))
    for A, B in zip(rows, rows[1:]):
        for i in range(NU):
            bm.faces.new((A[i], A[(i + 1) % NU], B[(i + 1) % NU], B[i]))
    _mk(f"{name}_hairshell", bm, hc, [M_hair], coll,
        mods=[("SOLIDIFY", dict(thickness=0.03, offset=-1.0))])

    # 前面向上掃嘅 quiff（獨立部件，掛喺 hair 節點，做次級擺動）
    hp = Vector((0, -0.02, 0.30))
    hair = joint("hair", hc, tuple(hp))
    bm = bmesh.new()
    # 由分界（角色右）斜斜掃向角色左上嘅一撮前裝，同埋分界位一條細縫
    lock = []
    for i in range(12):
        u = i / 11
        x = -0.2 + 0.44 * u
        z = 0.245 + 0.1 * u + 0.03 * math.sin(math.pi * u)
        pnt, nn = _surf(max(-0.39, min(0.39, x)), min(z, 0.36))
        lock.append(pnt + nn * (0.075 + 0.02 * math.sin(math.pi * u)) - hp)
    _tube(bm, lock, 0.055, seg=14, taper=0.8)
    # 頂部向右上掃嘅髮束：貼住頭殼、沿表面掃，只係尾端翹離（似一撮撮梳起嘅頭髮，唔似黐上去嘅粒）
    for (x0, z0, dx, dz, ln, wd) in ((-0.12, 0.27, 0.55, 0.85, 0.34, 0.1), (0.06, 0.3, 0.6, 0.8, 0.34, 0.1),
                                    (0.2, 0.24, 0.8, 0.6, 0.28, 0.085)):
        pnt, nn = _surf(x0, z0)
        dd = Vector((dx, 0.0, dz))
        tan = (dd - nn * dd.dot(nn)).normalized()
        d = (tan + nn * 0.16).normalized()
        X = nn.cross(d).normalized()
        Y = d.cross(X).normalized()
        rot = Matrix((X, Y, d)).transposed().to_euler()
        cen = pnt + nn * 0.065 + d * ln * 0.38
        _ellipsoid(bm, (wd, wd * 0.5, ln * 0.55), cen - hp, rot=rot, seg=18, rings=10)
    _mk(f"{name}_quiff", bm, hair, [M_hair], coll)

    # ---------- 眼 ----------
    for side, sx in (("L", 1), ("R", -1)):
        p, n = _surf(sx * 0.145, -0.02)
        q = n.to_track_quat("-Y", "Z")
        el = joint("eye" + side, hc, tuple(p), base_q=q)
        ev = {}
        bm = bmesh.new()   # 開（深啡橢圓＋淺啡下半＋反光）
        _paint(_ellipsoid(bm, (0.058, 0.022, 0.08), (0, 0.008, 0), seg=20, rings=10), 0)
        _paint(_ellipsoid(bm, (0.044, 0.012, 0.042), (0, -0.006, -0.028), seg=16, rings=8), 1)
        _paint(_ellipsoid(bm, (0.019, 0.01, 0.022), (-0.018, -0.012, 0.032), seg=10, rings=6), 2)
        _paint(_ellipsoid(bm, (0.009, 0.008, 0.009), (0.02, -0.012, -0.03), seg=8, rings=5), 2)
        _conform(bm.verts)
        ev["open"] = _mk(f"{name}_eye{side}_open", bm, el, [M_eye, M_iris, M_white], coll)
        bm = bmesh.new()   # 瞪大（白眼＋細瞳孔）
        _paint(_ellipsoid(bm, (0.076, 0.014, 0.098), (0, 0.012, 0), seg=24, rings=10), 0)
        _paint(_ellipsoid(bm, (0.067, 0.018, 0.09), (0, 0.004, 0), seg=24, rings=10), 1)
        _paint(_ellipsoid(bm, (0.026, 0.012, 0.031), (0, -0.012, -0.004), seg=14, rings=8), 0)
        _paint(_ellipsoid(bm, (0.01, 0.006, 0.01), (-0.01, -0.022, 0.012), seg=8, rings=5), 1)
        _conform(bm.verts)
        ev["wide"] = _mk(f"{name}_eye{side}_wide", bm, el, [M_eye, M_white], coll)
        bm = bmesh.new()   # 笑瞇（^）
        _tube(bm, [(x, -0.004, -0.022 + 0.05 * (1 - (x / 0.055) ** 2)) for x in [-0.055 + 0.011 * i for i in range(11)]],
              0.013, seg=8, taper=0.3)
        _conform(bm.verts)
        ev["happy"] = _mk(f"{name}_eye{side}_happy", bm, el, [M_eye], coll)
        bm = bmesh.new()   # 合（∪）
        _tube(bm, [(x, -0.004, 0.0 - 0.022 * (1 - (x / 0.052) ** 2)) for x in [-0.052 + 0.0104 * i for i in range(11)]],
              0.011, seg=8, taper=0.3)
        _conform(bm.verts)
        ev["closed"] = _mk(f"{name}_eye{side}_closed", bm, el, [M_eye], coll)
        bm = bmesh.new()   # 半眼（死魚眼／奸笑）
        pts = [(0.058 * math.cos(t), 0.01 - 0.06 * math.sin(t)) for t in [math.pi * i / 16 for i in range(17)]]
        _paint(_badge(bm, pts, 0.02, y0=0.002), 0)
        _paint(_tube(bm, [(-0.066, -0.006, 0.014), (0, -0.008, 0.016), (0.066, -0.006, 0.014)], 0.009, seg=6), 0)
        _paint(_ellipsoid(bm, (0.012, 0.006, 0.012), (-0.02, -0.01, -0.01), seg=8, rings=5), 1)
        _conform(bm.verts)
        ev["half"] = _mk(f"{name}_eye{side}_half", bm, el, [M_eye, M_white], coll, smooth=False)
        bm = bmesh.new()   # 星星眼
        _paint(_badge(bm, _star2d(0.08, 0.036, 5), 0.022, y0=0.0), 0)
        _paint(_ellipsoid(bm, (0.012, 0.008, 0.012), (-0.012, -0.014, 0.02), seg=8, rings=5), 1)
        _conform(bm.verts)
        ev["star"] = _mk(f"{name}_eye{side}_star", bm, el, [M_star, M_white], coll, smooth=False)
        bm = bmesh.new()   # 蚊香暈眼
        _paint(_ellipsoid(bm, (0.07, 0.01, 0.078), (0, 0.006, 0), seg=24, rings=10), 1)
        spts = []
        turns = 2.6
        for i in range(70):
            t = i / 69
            ang = t * turns * 2 * math.pi
            rr = 0.006 + 0.056 * t
            spts.append((rr * math.cos(ang), -0.006, rr * math.sin(ang)))
        _paint(_tube(bm, spts, 0.0075, seg=6), 0)
        _conform(bm.verts)
        ev["spiral"] = _mk(f"{name}_eye{side}_spiral", bm, el, [M_eye, M_white], coll)
        for k, o in ev.items():
            if k != "open":
                o.scale = (0, 0, 0)
        ch.V["eye" + side] = ev
        ch.state["variant"]["eye" + side] = "open"
        # 螺旋眼不停轉（循環）
        sp = ev["spiral"]
        key(sp, "rotation_euler", 0, [None, 0.0, None], interp="LINEAR")
        key(sp, "rotation_euler", 24, [None, -sx * 2 * math.pi, None], interp="LINEAR")
        _cycles(sp, "rotation_euler", 1, offset=True)

        # 眉
        p, n = _surf(sx * 0.15, 0.135)
        bl = joint("brow" + side, hc, tuple(p), base_q=n.to_track_quat("-Y", "Z"))
        bm = bmesh.new()
        _tube(bm, [(x, -0.004, 0.014 * (1 - (x / 0.062) ** 2)) for x in [-0.062 + 0.0124 * i for i in range(11)]],
              0.017, seg=8, taper=0.45)
        _conform(bm.verts)
        _mk(f"{name}_brow{side}", bm, bl, [M_hair], coll)

    # ---------- 嘴 ----------
    p, n = _surf(0.0, -0.175)
    ml = joint("mouth", hc, tuple(p), base_q=n.to_track_quat("-Y", "Z"))
    mv = {}

    def arc(x0, x1, fz, nseg=12, y=-0.004):
        return [(x, y, fz(x)) for x in [x0 + (x1 - x0) * i / nseg for i in range(nseg + 1)]]

    bm = bmesh.new()
    _tube(bm, arc(-0.055, 0.055, lambda x: -0.022 * (1 - (x / 0.055) ** 2)), 0.011, taper=0.3)
    _conform(bm.verts)
    mv["smile"] = _mk(f"{name}_mouth_smile", bm, ml, [M_mouth], coll)
    bm = bmesh.new()   # 大笑（D 形＋舌＋上排牙）
    dpts = [(0.075, 0.03)] + [(0.075 * math.cos(math.pi * i / 16), 0.03 - 0.088 * math.sin(math.pi * i / 16))
                              for i in range(1, 16)] + [(-0.075, 0.03)]
    dpts = dpts[::-1]
    _paint(_badge(bm, dpts, 0.016, y0=0.004), 0)
    _paint(_badge(bm, _ellipse2d(0.042, 0.022, 16, cz=-0.035), 0.012, y0=-0.003), 1)
    _paint(_badge(bm, [(-0.058, 0.026), (0.058, 0.026), (0.052, 0.008), (-0.052, 0.008)], 0.01, y0=-0.004), 2)
    _conform(bm.verts)
    mv["laugh"] = _mk(f"{name}_mouth_laugh", bm, ml, [M_mouth, M_tongue, M_white], coll, smooth=False)
    bm = bmesh.new()   # O 嘴
    _ellipsoid(bm, (0.034, 0.014, 0.044), (0, 0.004, -0.005), seg=20, rings=10)
    _conform(bm.verts)
    mv["O"] = _mk(f"{name}_mouth_O", bm, ml, [M_mouth], coll)
    bm = bmesh.new()   # 扁嘴（∩）
    _tube(bm, arc(-0.042, 0.042, lambda x: -0.012 + 0.022 * (1 - (x / 0.042) ** 2)), 0.011, taper=0.3)
    _conform(bm.verts)
    mv["pout"] = _mk(f"{name}_mouth_pout", bm, ml, [M_mouth], coll)
    bm = bmesh.new()   # 咬牙
    rr_out = [(-0.078, 0.032), (0.078, 0.032), (0.078, -0.032), (-0.078, -0.032)]
    _paint(_badge(bm, rr_out, 0.012, y0=0.004), 0)
    _paint(_badge(bm, [(-0.07, 0.025), (0.07, 0.025), (0.07, -0.025), (-0.07, -0.025)], 0.01, y0=-0.002), 1)
    _paint(_tube(bm, [(-0.068, -0.008, 0.0), (0.068, -0.008, 0.0)], 0.0045, seg=6), 0)
    for xx in (-0.035, 0.0, 0.035):
        _paint(_tube(bm, [(xx, -0.008, 0.022), (xx, -0.008, -0.022)], 0.004, seg=6), 0)
    _conform(bm.verts)
    mv["grit"] = _mk(f"{name}_mouth_grit", bm, ml, [M_mouth, M_white], coll, smooth=False)
    bm = bmesh.new()   # 一字
    _tube(bm, [(-0.045, -0.004, 0.0), (0.045, -0.004, 0.0)], 0.0105)
    _conform(bm.verts)
    mv["flat"] = _mk(f"{name}_mouth_flat", bm, ml, [M_mouth], coll)
    bm = bmesh.new()   # 歪嘴（奸笑）
    _tube(bm, arc(-0.045, 0.06, lambda x: (0.0 if x < 0 else 0.034 * (x / 0.06) ** 2) - 0.004 * (1 - (x / 0.06) ** 2)),
          0.011, taper=0.3)
    _conform(bm.verts)
    mv["smirk"] = _mk(f"{name}_mouth_smirk", bm, ml, [M_mouth], coll)
    bm = bmesh.new()   # 波浪（緊張）
    _tube(bm, arc(-0.055, 0.055, lambda x: 0.009 * math.sin((x + 0.055) / 0.11 * 3 * math.pi), nseg=24), 0.0095)
    _conform(bm.verts)
    mv["wavy"] = _mk(f"{name}_mouth_wavy", bm, ml, [M_mouth], coll)
    for k, o in mv.items():
        if k != "smile":
            o.scale = (0, 0, 0)
    ch.V["mouth"] = mv
    ch.state["variant"]["mouth"] = "smile"

    # ---------- 配件 ----------
    def on_face(nm, x, z, bmfill, mats, smooth=True, forward=False):
        p, n = _surf(x, z)
        if forward:
            n = (n + Vector((0, -1.2, 0))).normalized()
        base = empty(nm + "_base", hc, tuple(p))
        base.rotation_mode = "QUATERNION"
        base.rotation_quaternion = n.to_track_quat("-Y", "Z")
        bm = bmesh.new()
        bmfill(bm)
        return _mk(f"{name}_{nm}", bm, base, mats, coll, smooth=smooth)

    blush = []
    flush = []
    for sx in (1, -1):
        blush.append(on_face("blush" + str(sx), sx * 0.245, -0.105,
                             lambda bm: _conform(_badge(bm, _ellipse2d(0.055, 0.03, 20), 0.008, y0=0.0)), [M_blush],
                             smooth=False))

        def fl(bm):
            vs = []
            for k in (-1, 0, 1):
                vs += _tube(bm, [(k * 0.028 - 0.01, -0.006, -0.012), (k * 0.028 + 0.012, -0.006, 0.014)], 0.006, seg=6)
            _conform(vs)
        flush.append(on_face("flush" + str(sx), sx * 0.245, -0.1, fl, [M_flush]))
    for o in flush:
        o.scale = (0, 0, 0)
    for o in blush:
        o.scale = (0.7, 0.7, 0.7)
    ch.acc["blush"] = blush
    ch.acc["flush"] = flush

    def drop(bm):
        pts = []
        for i in range(28):
            a = 2 * math.pi * i / 28
            pts.append((0.046 * math.sin(a) * math.sin(a / 2), 0.016 + 0.068 * math.cos(a)))
        _paint(_badge(bm, pts, 0.03, y0=0.0), 0)
        _paint(_ellipsoid(bm, (0.008, 0.006, 0.012), (-0.01, -0.016, -0.012), seg=8, rings=5), 1)
    sw = on_face("sweat", -0.29, 0.13, drop, [M_sweat, M_white], smooth=False, forward=True)
    sw.parent.location = sw.parent.location + Vector((-0.02, -0.03, 0.0))
    sw.scale = (0, 0, 0)
    ch.acc["sweat"] = [sw]
    key(sw, "location", 0, [None, None, 0.0], interp="QUAD", easing="EASE_IN")
    key(sw, "location", 20, [None, None, -0.05])
    key(sw, "location", 21, [None, None, 0.0])
    _cycles(sw, "location", 2)

    # 頭頂符號（問號、感嘆號、火氣、冒煙、閃光）
    icon = empty("icons", hc, (0, 0, 0))
    ch.N["icons"] = icon

    def mk_icon(nm, loc, fill, mats, smooth=True):
        bm = bmesh.new()
        fill(bm)
        o = _mk(f"{name}_{nm}", bm, icon, mats, coll, smooth=smooth, loc=loc)
        o.scale = (0, 0, 0)
        ch.acc[nm] = [o]
        return o

    def qfill(bm):
        pts = []
        for i in range(14):
            t = R(165) - R(250) * i / 13
            pts.append((0.06 * math.cos(t), 0.0, 0.075 + 0.06 * math.sin(t)))
        pts += [(0.004, 0.0, -0.0), (0.0, 0.0, -0.03)]
        _tube(bm, pts, 0.024, seg=10)
        _ellipsoid(bm, (0.028, 0.028, 0.028), (0, 0, -0.095), seg=12, rings=8)
    qm = mk_icon("question", (0.43, -0.12, 0.6), qfill, [M_q])

    def exfill(bm):
        _tube(bm, [(0, 0, 0.13), (0, 0, -0.02)], 0.03, seg=10, taper=0.0)
        _ellipsoid(bm, (0.03, 0.03, 0.03), (0, 0, -0.095), seg=12, rings=8)
    exm = mk_icon("exclaim", (0.45, -0.12, 0.6), exfill, [M_ex])
    for o in (qm, exm):   # 輕微搖
        key(o, "rotation_euler", 0, [None, R(-8), None])
        key(o, "rotation_euler", 18, [None, R(8), None])
        key(o, "rotation_euler", 36, [None, R(-8), None])
        _cycles(o, "rotation_euler", 1)

    def angerfill(bm):
        for k in range(4):
            a0 = R(45 + 90 * k)
            cx, cz = 0.05 * math.cos(a0), 0.05 * math.sin(a0)
            pts = []
            for i in range(7):
                t = a0 + math.pi + R(-55 + 110 * i / 6)
                pts.append((cx + 0.035 * math.cos(t), -0.0, cz + 0.035 * math.sin(t)))
            _tube(bm, pts, 0.011, seg=6)
    am = mk_icon("anger", (0.42, -0.14, 0.4), angerfill, [M_ex])
    am.rotation_euler = (0, 0, R(-10))

    smoke = empty("smoke", icon, (0.0, 0.05, 0.42))
    smoke.scale = (0, 0, 0)
    ch.acc["smoke"] = [smoke]
    for k in range(3):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        pf = _mk(f"{name}_smoke{k}", bm, smoke, [M_smoke], coll)
        ph = k * 10
        xo = (k - 1) * 0.12
        for (t, z, s, x) in ((0, 0.0, 0.04, xo), (10, 0.15, 0.1, xo * 1.3 + 0.03), (20, 0.3, 0.12, xo * 1.5 - 0.02),
                             (30, 0.42, 0.0, xo * 1.6)):
            key(pf, "location", ph + t, [x, 0.0, z])
            key(pf, "scale", ph + t, [s, s, s])
        for i in range(3):
            _cycles(pf, "location", i)
            _cycles(pf, "scale", i)

    spk = empty("sparkles", icon, (0, 0, 0))
    spk.scale = (0, 0, 0)
    ch.acc["sparkles"] = [spk]
    for k, (pp, s) in enumerate((((-0.5, -0.15, 0.3), 1.0), ((0.52, -0.15, 0.38), 0.8), ((0.46, -0.2, -0.1), 0.6),
                                 ((-0.42, -0.2, -0.15), 0.7))):
        bm = bmesh.new()
        _badge(bm, _star2d(0.07, 0.018, 4), 0.012)
        st = _mk(f"{name}_spark{k}", bm, spk, [M_star], coll, smooth=False, loc=pp)
        ph = k * 5
        for (t, v) in ((0, 0.4), (8, 1.0), (16, 0.4)):
            key(st, "scale", ph + t, [s * v] * 3)
        for i in range(3):
            _cycles(st, "scale", i)

    # ---------- 護目鏡 ----------
    if goggles:
        if goggles == "eyes":
            gl = joint("goggles", hc, (0, 0, -0.012))
            rad_, hh, ang, sy, tilt = 0.418, 0.092, 1.08, 0.93, 0.0
            strap_back_dz = 0.0
        else:   # 掛頸：吊喺心口，鏡面向上斜，帶繞去後頸
            gl = joint("goggles", chest, (0, -0.035, 0.2))
            rad_, hh, ang, sy, tilt = 0.205, 0.045, 0.95, 0.9, R(-22)
            strap_back_dz = 0.17
        NA = 24

        def outline(scale_r=1.0, shrink=0.0):
            pts = []
            for i in range(NA + 1):
                u = -1 + 2 * i / NA
                a_ = u * ang
                h_ = (hh - shrink) * (1 - abs(u) ** 6) ** 0.35
                pts.append((a_, h_))
            return pts
        bm = bmesh.new()
        top, bot = [], []
        for (a_, h_) in outline():
            x = rad_ * math.sin(a_)
            y = -rad_ * math.cos(a_) * sy
            top.append(bm.verts.new((x, y, h_ + (0.012 if abs(a_) < 0.12 else 0))))
            bot.append(bm.verts.new((x, y, -h_ + (0.02 if abs(a_) < 0.1 else 0))))
        for i in range(NA):
            bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
        _mk(f"{name}_goggle_lens", bm, gl, [M_lens], coll, mods=[("SOLIDIFY", dict(thickness=0.01, offset=0.0))])
        bm = bmesh.new()
        loop = []
        ol = outline()
        for (a_, h_) in ol:
            loop.append((a_, h_))
        for (a_, h_) in ol[::-1]:
            loop.append((a_, -h_))
        pts3 = [(rad_ * 1.025 * math.sin(a_), -rad_ * 1.025 * math.cos(a_) * sy, z_) for (a_, z_) in loop]
        pts3.append(pts3[0])
        _tube(bm, pts3, 0.012, seg=6)
        _mk(f"{name}_goggle_frame", bm, gl, [M_frame], coll)
        bm = bmesh.new()
        pts = []
        for i in range(41):
            t = ang + (2 * math.pi - 2 * ang) * i / 40
            back = (math.cos(t - math.pi) + 1) / 2   # 0＝前面、1＝後頸
            rr = rad_ * (1.0 if goggles == "eyes" else 0.95 - 0.3 * back)
            pts.append((rr * math.sin(t), -rr * math.cos(t) * sy, strap_back_dz * back))
        _tube(bm, pts, 0.014, seg=6)
        _mk(f"{name}_goggle_strap", bm, gl, [M_strap], coll)
        if goggles != "eyes":
            ch.N["goggles"].rotation_euler = (tilt, 0, 0)

    return ch


# ---------------------------------------------------------------- 兩節骨 IK

def _two_bone(S, T, L1, L2, pole, plus_y):
    d = T - S
    D = d.length
    D = min(max(D, abs(L1 - L2) + 1e-3), L1 + L2 - 1e-4)
    u = d.normalized() if d.length > 1e-6 else Vector((0, 0, -1))
    a = (L1 * L1 - L2 * L2 + D * D) / (2 * D)
    h = math.sqrt(max(L1 * L1 - a * a, 0.0))
    pv = Vector(pole) - u * Vector(pole).dot(u)
    if pv.length < 1e-6:
        pv = u.orthogonal()
    pv.normalize()
    E = S + u * a + pv * h
    d1 = (E - S).normalized()
    d2 = ((S + u * D) - E).normalized()
    perp = d2 - d1 * d2.dot(d1)
    if perp.length < 1e-5:
        perp = -pv
    perp.normalize()
    Z = -d1
    Y = perp if plus_y else -perp
    X = Y.cross(Z).normalized()
    Y = Z.cross(X).normalized()
    Rm = Matrix((X, Y, Z)).transposed()
    bend = math.acos(max(-1.0, min(1.0, d1.dot(d2))))
    return Rm, bend


def _eul(ch, nm, m3):
    prev = ch.state["last_e"].get(nm)
    e = m3.to_euler("XYZ", prev) if prev is not None else m3.to_euler("XYZ")
    ch.state["last_e"][nm] = e.copy()
    return e


# ---------------------------------------------------------------- 姿勢（動作層）

NEUTRAL = dict(
    hips_loc=(0, 0, 0), hips_rot=(0, 0, 0), squash=1.0,
    spine=(0, 0, 0), neck=(0, 0, 0), head=(0, 0, 0),
    armL=(0, 7, 0), armR=(0, 7, 0), foreL=(14, 0), foreR=(14, 0), handL=(0, 0, 0), handR=(0, 0, 0),
    shL=(0, 0, 0), shR=(0, 0, 0),
    footL=None, footR=None, toeL=0.0, toeR=0.0,
    skirt=(0, 0, 0), skirt_s=(1, 1, 1), hair=(0, 0, 0), hair_s=(1, 1, 1),
)
REST_FOOT = {"L": Vector((HIP_J.x, 0.0, ANKLE_Z)), "R": Vector((-HIP_J.x, 0.0, ANKLE_Z))}


def pose(ch, f, interp=None, easing=None, **kw):
    """喺第 f 格 key 成個身嘅動作層姿勢（冇講嘅關節＝自然企）。角度用度。
    armX=(向前舉, 向外張, 水平轉)；foreX=(屈肘, 側擺)；reachX=(x,y,z) 用 IK 伸手去 chest 空間嗰點；
    footX=(x,y,z) 腳踝喺 root 空間嘅目標（預設原位踩實地，hips 郁腳都唔會滑）；legX=(大腿前舉, 外張, 屈膝) 用 FK。"""
    p = dict(NEUTRAL)
    p.update(kw)
    N = ch.N
    # 身
    hl = Vector(p["hips_loc"])
    key(N["hips"], "location", f, list(ch.rest["hips"] + hl), interp, easing)
    hr = Euler([R(v) for v in p["hips_rot"]])
    key(N["hips"], "rotation_euler", f, list(hr), interp, easing)
    s = p["squash"]
    sc = (1 / math.sqrt(s), 1 / math.sqrt(s), s) if not isinstance(s, (tuple, list)) else s
    key(N["squash"], "scale", f, list(sc), interp, easing)
    for nm in ("spine", "neck", "head"):
        key(N[nm], "rotation_euler", f, [R(v) for v in p[nm]], interp, easing)
    key(N["skirt"], "rotation_euler", f, [R(v) for v in p["skirt"]], interp, easing)
    key(N["skirt"], "scale", f, list(p["skirt_s"]), interp, easing)
    key(N["hair"], "rotation_euler", f, [R(v) for v in p["hair"]], interp, easing)
    key(N["hair"], "scale", f, list(p["hair_s"]), interp, easing)
    # 手
    for side, sg in (("L", 1), ("R", -1)):
        sh = Vector(p["sh" + side])
        S = Vector((sg * SHOULDER.x, SHOULDER.y, SHOULDER.z)) + Vector((sg * sh.x, sh.y, sh.z))
        key(N["arm" + side], "location", f, list(S), interp, easing)
        stretch = float(p.get("stretch" + side, 1.0))
        if p.get("reach" + side) is not None:
            T = Vector(p["reach" + side])
            pole = Vector(p.get("pole" + side) or (sg * 0.35, 0.6, -0.35))
            D = (T - S).length
            if D > (ARM_L1 + ARM_L2) * 0.995:   # 夠唔到就卡通式拉長手臂
                stretch = min(D / ((ARM_L1 + ARM_L2) * 0.995), p.get("max_stretch", 1.45))
            Rm, bend = _two_bone(S, T, ARM_L1 * stretch, ARM_L2 * stretch, pole, plus_y=False)
            e = _eul(ch, "arm" + side, Rm)
            key(N["arm" + side], "rotation_euler", f, list(e), interp, easing)
            fs = p.get("fore" + side + "_side", 0.0)
            key(N["fore" + side], "rotation_euler", f, [-bend, R(-sg * fs), 0.0], interp, easing)
        else:
            fw, out, yw = p["arm" + side]
            e = Euler((R(-fw), R(-sg * out), R(sg * yw)))
            ch.state["last_e"]["arm" + side] = e.copy()
            key(N["arm" + side], "rotation_euler", f, list(e), interp, easing)
            fv = p["fore" + side]
            fv = (fv, 0) if not isinstance(fv, (tuple, list)) else fv
            key(N["fore" + side], "rotation_euler", f, [R(-fv[0]), R(-sg * fv[1]), 0.0], interp, easing)
        key(ch.limb["upper" + side], "scale", f, [1, 1, stretch], interp, easing)
        key(ch.limb["fore" + side], "scale", f, [1, 1, stretch], interp, easing)
        key(N["fore" + side], "location", f, [0, 0, -ARM_L1 * stretch], interp, easing)
        key(N["hand" + side], "location", f, [0, 0, -0.21 * stretch], interp, easing)
        hx, hy, hz = p["hand" + side]
        key(N["hand" + side], "rotation_euler", f, [R(hx), R(sg * hy), R(sg * hz)], interp, easing)
    # 腳（預設 IK 踩實地）
    Rh = hr.to_matrix()
    hips_pos = ch.rest["hips"] + hl
    for side, sg in (("L", 1), ("R", -1)):
        if p.get("leg" + side) is not None:
            fw, out, kn = p["leg" + side]
            e = Euler((R(-fw), R(-sg * out), 0))
            ch.state["last_e"]["thigh" + side] = e.copy()
            key(N["thigh" + side], "rotation_euler", f, list(e), interp, easing)
            key(N["shin" + side], "rotation_euler", f, [R(kn), 0, 0], interp, easing)
            key(N["foot" + side], "rotation_euler", f, [R(p["toe" + side]), 0, 0], interp, easing)
            continue
        T = Vector(p["foot" + side]) if p["foot" + side] is not None else REST_FOOT[side]
        hipj = Vector((sg * HIP_J.x, 0, HIP_J.z))
        t_local = Rh.transposed() @ (T - hips_pos)
        pole = Vector((sg * 0.12, -1.0, 0.0))
        Rm, bend = _two_bone(hipj, t_local, LEG_L1, LEG_L2, pole, plus_y=True)
        e = _eul(ch, "thigh" + side, Rm)
        key(N["thigh" + side], "rotation_euler", f, list(e), interp, easing)
        key(N["shin" + side], "rotation_euler", f, [bend, 0, 0], interp, easing)
        Rs = Matrix.Rotation(bend, 3, "X")
        Rd = Matrix.Rotation(R(p["toe" + side]), 3, "X")
        Rf = (Rh @ Rm @ Rs).transposed() @ Rd
        ef = _eul(ch, "foot" + side, Rf)
        key(N["foot" + side], "rotation_euler", f, list(ef), interp, easing)


def root_key(ch, f, x=None, y=None, z=None, yaw=None, interp=None, easing=None):
    if any(v is not None for v in (x, y, z)):
        key(ch.root, "location", f, [x, y, z], interp, easing)
    if yaw is not None:
        key(ch.root, "rotation_euler", f, [None, None, R(yaw)], interp, easing)


def root_pos(ch, f):
    return Vector(get_vec(ch.root, "location", f))


def root_yaw(ch, f):
    return math.degrees(get(ch.root, "rotation_euler", 2, f))


# ---------------------------------------------------------------- 變體切換（眼、嘴、手形）

def _switch(ch, group, new, f, blend=3):
    cur = ch.state["variant"].get(group)
    if cur == new or new is None:
        return
    V = ch.V[group]
    if new not in V:
        raise ValueError(f"{group} 冇 {new}，可選：{list(V)}")
    o_old, o_new = V[cur], V[new]
    if blend <= 0:
        key(o_old, "scale", f - 1, [1, 1, 1], "CONSTANT")
        key(o_old, "scale", f, [0, 0, 0], "CONSTANT")
        key(o_new, "scale", f - 1, [0, 0, 0], "CONSTANT")
        key(o_new, "scale", f, [1, 1, 1], "CONSTANT")
    else:
        b1 = max(1, blend - 1)
        key(o_old, "scale", f, [1, 1, 1])
        key(o_old, "scale", f + b1, [0, 0, 0])
        key(o_new, "scale", f, [0, 0, 0], "BACK", "EASE_OUT")
        key(o_new, "scale", f + max(blend, 1), [1, 1, 1])
    ch.state["variant"][group] = new


def set_hand(ch, f, side, shape, blend=2):
    """手形：'mitten'（拳）／'point'（指）／'open'（開掌）。side='L'/'R'/'both'。"""
    for s in (("L", "R") if side == "both" else (side,)):
        _switch(ch, "hand" + s, shape, f, blend)


# ---------------------------------------------------------------- 表情

EXPR_BASE = dict(eyes="open", eye_open=1.0, eye_size=1.0, look=(0.0, 0.0), browL=(0.0, 0.0), browR=(0.0, 0.0),
                 mouth="smile", mouth_size=0.85, blush=0.7, flush=0.0, sweat=0.0, question=0.0, exclaim=0.0,
                 anger=0.0, smoke=0.0, sparkles=0.0)

EXPRESSIONS = {
    "neutral": dict(),
    "surprised": dict(eyes="wide", eye_size=1.05, browL=(0.035, 6), browR=(0.035, 6), mouth="O", mouth_size=0.95,
                      exclaim=1.0),
    "happy": dict(eyes="happy", browL=(0.022, 4), browR=(0.022, 4), mouth="laugh", mouth_size=0.95, blush=1.1),
    "smug": dict(eyes="half", look=(0.012, 0.0), browL=(0.032, -8), browR=(-0.008, -6), mouth="smirk",
                 mouth_size=1.1, blush=0.6),
    "thinking": dict(eyes="open", look=(0.016, 0.02), browL=(0.035, 4), browR=(-0.012, -7), mouth="pout",
                     mouth_size=0.75, question=1.0),
    "sweat": dict(eyes="open", eye_open=0.88, browL=(0.016, 14), browR=(0.016, 14), mouth="wavy", sweat=1.0,
                  blush=0.5),
    "deadpan": dict(eyes="half", browL=(-0.012, 0), browR=(-0.012, 0), mouth="flat", mouth_size=0.9, blush=0.3),
    "angry": dict(eyes="open", eye_open=0.72, browL=(-0.03, -20), browR=(-0.03, -20), mouth="grit", mouth_size=1.2,
                  anger=1.0, blush=0.3),
    "shock_O": dict(eyes="wide", eye_size=1.22, browL=(0.055, 10), browR=(0.055, 10), mouth="O", mouth_size=1.45,
                    sweat=1.0, blush=0.3),
    "sparkle": dict(eyes="star", eye_size=1.08, browL=(0.03, 3), browR=(0.03, 3), mouth="laugh", sparkles=1.0,
                    blush=1.1),
    "dizzy": dict(eyes="spiral", eye_size=1.05, browL=(0.03, 14), browR=(0.0, 6), mouth="wavy", blush=0.4),
    # 額外
    "worried": dict(eyes="open", eye_open=0.95, browL=(0.02, 18), browR=(0.02, 18), mouth="pout", mouth_size=0.8),
    "embarrassed": dict(eyes="closed", browL=(0.012, 12), browR=(0.012, 12), mouth="wavy", flush=1.0, blush=1.4,
                        sweat=1.0),
    "confused": dict(eyes="open", browL=(0.04, 6), browR=(-0.016, -10), mouth="smirk", mouth_size=0.8, question=1.0),
    "mischievous": dict(eyes="half", look=(0.015, 0.0), browL=(-0.01, -12), browR=(-0.01, -12), mouth="smirk",
                        mouth_size=1.2, blush=0.8),
    "meh": dict(eyes="half", browL=(0.03, 12), browR=(0.03, 12), mouth="flat", mouth_size=0.9),
    "furious": dict(eyes="open", eye_open=0.7, browL=(-0.035, -22), browR=(-0.035, -22), mouth="grit", mouth_size=1.2,
                    anger=1.0,
                    smoke=1.0, flush=0.7, blush=0.9),
    "content": dict(eyes="closed", browL=(0.01, 2), browR=(0.01, 2), mouth="smile", mouth_size=1.0, blush=1.0),
}
PRESETS_REQUIRED = ["surprised", "happy", "smug", "thinking", "sweat", "deadpan", "angry", "shock_O", "sparkle",
                    "dizzy"]


def set_expression(ch, f, preset="neutral", blend=3, **override):
    """由第 f 格開始，用 blend 格過渡去另一個表情。preset 係名或者 dict；override 可以單獨改某部件。
    部件：eyes(open/wide/happy/closed/half/star/spiral)、eye_open、eye_size、look=(x,z)、
    browL/browR=(升高, 內端上揚度)、mouth(smile/laugh/O/pout/grit/flat/smirk/wavy)、mouth_size、
    blush、flush、sweat、question、exclaim、anger、smoke、sparkles（0~1）。"""
    st = dict(EXPR_BASE)
    st.update(EXPRESSIONS[preset] if isinstance(preset, str) else preset)
    st.update(override)
    b = max(blend, 0)
    f1 = f + max(b, 1)
    ch.state["expr_log"].append((f, preset if isinstance(preset, str) else "custom"))
    for side, sg in (("L", 1), ("R", -1)):
        _switch(ch, "eye" + side, st["eyes"], f, b)
        a = ch.N["eye" + side]
        sz = st["eye_size"]
        op = st.get("eye_open" + side, st["eye_open"])
        key(a, "scale", f, get_vec(a, "scale", f))
        key(a, "scale", f1, [sz, sz, sz * op], "BEZIER")
        lx, lz = st["look"]
        key(a, "location", f, get_vec(a, "location", f))
        key(a, "location", f1, [lx, 0.0, lz])
        bw = ch.N["brow" + side]
        dz, inner = st["brow" + side]
        key(bw, "location", f, get_vec(bw, "location", f))
        key(bw, "location", f1, [0.0, 0.0, dz])
        key(bw, "rotation_euler", f, get_vec(bw, "rotation_euler", f))
        key(bw, "rotation_euler", f1, [0.0, R(sg * inner), 0.0])
    _switch(ch, "mouth", st["mouth"], f, b)
    m = ch.N["mouth"]
    ms = st["mouth_size"]
    key(m, "scale", f, get_vec(m, "scale", f))
    key(m, "scale", f1, [ms, ms, ms])
    for acc in ("blush", "flush", "sweat", "question", "exclaim", "anger", "smoke", "sparkles"):
        v = st[acc]
        for o in ch.acc[acc]:
            cur = get_vec(o, "scale", f)
            if abs(cur[0] - v) < 1e-4:
                continue
            key(o, "scale", f, cur, "BACK" if v > cur[0] else None, "EASE_OUT" if v > cur[0] else None)
            key(o, "scale", f1 + (1 if v > cur[0] else 0), [v, v, v])
    return f1


# ---------------------------------------------------------------- 步行引擎（腳印固定，唔滑腳）

def _gait(ch, s, distance, direction, step_frames, stride, lift, crouch, lean, arm_amp, fore_bend, sh_lift=0.0,
          arm_fwd_bias=0.0, arm_out=7.0, bounce=0.0, toe_stance=0.0, ankle_raise=0.0, head_fn=None, every=2,
          extra=None, turn_frames=6, cheat=26.0):
    p0 = root_pos(ch, s)
    yaw0 = root_yaw(ch, s)
    yaw = 90.0 * direction
    pose(ch, s, **(extra or {}))
    root_key(ch, s, *p0, yaw=yaw0)
    # 轉身：細細彈一下
    tf = turn_frames
    pose(ch, s + tf // 2, hips_loc=(0, 0, -0.03), squash=0.97, **(extra or {}))
    root_key(ch, s + tf, yaw=yaw)
    g0 = s + tf
    m = max(1, int(round(distance / stride)))
    st = distance / m
    # 腳印：每步一隻腳由舊位去新位
    steps = []
    feet = {"L": 0.0, "R": 0.0}
    order = ["L", "R"]
    for i in range(m):
        mv = order[i % 2]
        steps.append((mv, feet[mv], (i + 1) * st))
        feet[mv] = (i + 1) * st
    last = order[m % 2]
    steps.append((last, feet[last], distance))
    T = len(steps) * step_frames
    fwd_vec = Euler((0, 0, R(yaw))).to_matrix() @ Vector((0, -1, 0))   # 本地 -Y 轉 yaw 之後嘅世界方向

    def state(t):
        k = min(int(t // step_frames), len(steps) - 1)
        w = (t - k * step_frames) / step_frames
        w = max(0.0, min(1.0, w))
        # 推算每隻腳喺第 k 步之前嘅位置
        pos = {"L": 0.0, "R": 0.0}
        for j in range(k):
            pos[steps[j][0]] = steps[j][2]
        mv, a, b = steps[k]
        ws = w * w * (3 - 2 * w)
        pos_mv = a + (b - a) * ws
        z_mv = lift * math.sin(math.pi * w) * (1.0 if b - a > 1e-6 else 0.0)
        pitch_mv = 22 * math.sin(math.pi * w) * (1 - 2 * w) if b - a > 1e-6 else 0.0
        other = "R" if mv == "L" else "L"
        up = {mv: pos_mv, other: pos[other]}
        uz = {mv: z_mv, other: 0.0}
        upitch = {mv: pitch_mv, other: 0.0}
        before = (a + pos[other]) / 2
        after = (b + pos[other]) / 2
        u_p = before + (after - before) * (0.5 - 0.5 * math.cos(math.pi * w))
        return up, uz, upitch, u_p, mv, w

    t = 0
    while True:
        tt = min(t, T)
        up, uz, upitch, u_p, mv, w = state(tt)
        f = g0 + tt
        amp = 1.0
        if tt < step_frames * 0.5:
            amp = tt / (step_frames * 0.5)
        if tt > T - step_frames * 0.5:
            amp = max(0.0, (T - tt) / (step_frames * 0.5))
        amp = amp * amp * (3 - 2 * amp)
        # 髖高：要令踩地嗰隻腳仲夠到地
        other = "R" if mv == "L" else "L"
        d_st = up[other] - u_p
        Ltot = LEG_L1 + LEG_L2 - 0.004
        H = math.sqrt(max(Ltot ** 2 - d_st ** 2, 0.01))
        drop = (Ltot - H) + crouch * amp - bounce * math.sin(math.pi * w) * amp
        sway = 0.022 * (1 if other == "L" else -1) * math.sin(math.pi * w) * amp
        feetT = {}
        toes = {}
        for sd, sg in (("L", 1), ("R", -1)):
            rel = up[sd] - u_p
            zf = ANKLE_Z + uz[sd] + ankle_raise * amp
            feetT[sd] = (sg * HIP_J.x, -rel, zf)
            toes[sd] = upitch[sd] + (toe_stance * amp if uz[sd] == 0 else toe_stance * amp * 0.5)
        relLR = (up["L"] - up["R"]) / max(st, 1e-3)
        kw = dict(extra or {})
        kw.update(dict(
            hips_loc=(sway, 0, -drop), hips_rot=(0, 0, -5 * relLR * amp),
            spine=(lean * amp, -sway * 120, 8 * relLR * amp - direction * cheat),
            armL=(arm_fwd_bias * amp - arm_amp * relLR * amp, arm_out, 0),
            armR=(arm_fwd_bias * amp + arm_amp * relLR * amp, arm_out, 0),
            foreL=(14 + (fore_bend - 14) * amp, 0), foreR=(14 + (fore_bend - 14) * amp, 0),
            shL=(0, 0, sh_lift * amp), shR=(0, 0, sh_lift * amp),
            footL=feetT["L"], footR=feetT["R"], toeL=toes["L"], toeR=toes["R"],
        ))
        hd = head_fn(tt, amp) if head_fn else (-lean * 0.4 * amp, 0, 0)
        kw["head"] = (hd[0], hd[1], hd[2] - direction * cheat * 0.8)
        pose(ch, f, **kw)
        rp = p0 + fwd_vec * u_p
        root_key(ch, f, rp.x, rp.y, rp.z)
        if t >= T:
            break
        t += every
    e = g0 + T
    root_key(ch, e, yaw=yaw)
    # 停低：轉返向鏡頭
    pose(ch, e + 3, hips_loc=(0, 0, -0.02), squash=0.98, spine=(0, 0, -direction * cheat * 0.5), **(extra or {}))
    root_key(ch, e + tf, yaw=0.0 if yaw0 == 0 else yaw0)
    pose(ch, e + tf + 2)
    return e + tf + 2


# ---------------------------------------------------------------- 動作庫（每個 return 結束格）

def action_idle(ch, s, dur=48, expr=True):
    """企喺度：重心左右轉移、望吓左右。"""
    if expr:
        set_expression(ch, s, "neutral")
    pose(ch, s)
    q = dur / 4
    pose(ch, int(s + q), hips_loc=(0.025, 0, -0.006), hips_rot=(0, -3, 2), spine=(0, 5, 0), head=(2, -4, 8),
         armL=(4, 9, 0), armR=(-3, 6, 0))
    pose(ch, int(s + 2 * q), hips_loc=(0.0, 0, 0), spine=(-2, 0, 0), head=(-3, 0, 0))
    pose(ch, int(s + 3 * q), hips_loc=(-0.025, 0, -0.006), hips_rot=(0, 3, -2), spine=(0, -5, 0), head=(3, 5, -10),
         armL=(-3, 6, 0), armR=(4, 9, 0))
    pose(ch, s + dur)
    return s + dur


def action_walk(ch, s, distance=1.0, direction=1, expr=True):
    """行路：轉身向 direction（+1 畫面右／-1 畫面左），行 distance，再轉返向鏡頭。"""
    if expr:
        set_expression(ch, s, "neutral", blend=4, mouth_size=1.05, browL=(0.012, 0), browR=(0.012, 0))
    e = _gait(ch, s, distance, direction, step_frames=10, stride=0.3, lift=0.07, crouch=0.012, lean=5,
              arm_amp=26, fore_bend=24, bounce=0.0)
    if expr:
        set_expression(ch, e - 4, "neutral")
    return e


def action_run(ch, s, distance=1.6, direction=1, expr=True):
    """跑：大步、前傾、手屈 90 度大力擺。"""
    if expr:
        set_expression(ch, s, "shock_O", blend=3, exclaim=0.0)
    e = _gait(ch, s, distance, direction, step_frames=6, stride=0.42, lift=0.13, crouch=0.03, lean=16,
              arm_amp=48, fore_bend=95, bounce=0.05, every=1, turn_frames=5,
              head_fn=lambda t, a: (-8 * a, 0, 0))
    if expr:
        set_expression(ch, e - 3, "neutral")
    return e


def action_tiptoe(ch, s, distance=0.8, direction=1, expr=True):
    """鬼鬼祟祟踮腳行：縮膊、屈膝、手縮喺胸前、頭左右望。"""
    if expr:
        set_expression(ch, s, "mischievous", blend=4)
    sneaky = dict(handL=(35, 0, 0), handR=(35, 0, 0))
    e = _gait(ch, s, distance, direction, step_frames=14, stride=0.17, lift=0.11, crouch=0.07, lean=18,
              arm_amp=6, fore_bend=110, sh_lift=0.035, arm_fwd_bias=38, arm_out=14, toe_stance=26,
              ankle_raise=0.03, every=2, extra=sneaky,
              head_fn=lambda t, a: (-14 * a, 0, 22 * math.sin(2 * math.pi * t / 44) * a))
    if expr:
        set_expression(ch, e - 4, "neutral")
    return e


def action_point(ch, s, side="L", expr=True):
    """指住（預設用左手指去畫面右）：先收手做預備，再「啪」一聲指出去、過衝回彈，指兩下。"""
    sg = 1 if side == "L" else -1
    other = "R" if side == "L" else "L"
    if expr:
        set_expression(ch, s + 4, "surprised", blend=3, exclaim=0.0)
    pose(ch, s)
    # 預備：手收埋胸前、身轉開
    kw = {f"reach{side}": (sg * 0.02, -0.25, 0.08), "spine": (-4, -sg * 4, -sg * 10), "head": (-4, 0, -sg * 6),
          "squash": 0.97, "hips_loc": (0, 0, -0.02)}
    pose(ch, s + 5, **kw)
    set_hand(ch, s + 6, side, "point")
    kw = {f"arm{side}": (35, 78, 10), f"fore{side}": (4, 0), "spine": (2, sg * 6, sg * 12),
          "head": (-2, sg * 6, sg * 24), "squash": 1.03, f"arm{other}": (-6, 12, 0), f"fore{other}": (30, 0)}
    pose(ch, s + 9, interp=None, **kw)
    # 過衝
    kw2 = dict(kw)
    kw2.update({f"arm{side}": (42, 86, 14), "squash": 1.0, "spine": (3, sg * 7, sg * 15)})
    pose(ch, s + 11, **kw2)
    pose(ch, s + 14, **kw)
    # 戳兩下
    for k, t in enumerate((20, 26)):
        kp = dict(kw)
        kp.update({f"arm{side}": (40, 80, 18), f"fore{side}": (0, 0)})
        pose(ch, s + t, **kp)
        pose(ch, s + t + 3, **kw)
    pose(ch, s + 38, **kw)
    set_hand(ch, s + 40, side, "mitten")
    pose(ch, s + 46)
    if expr:
        set_expression(ch, s + 40, "neutral")
    return s + 46


def action_wave(ch, s, side="L", waves=3, expr=True):
    """揮手：手舉高、前臂左右擺，身跟住輕微搖。"""
    sg = 1 if side == "L" else -1
    if expr:
        set_expression(ch, s + 2, "happy")
    pose(ch, s)
    pose(ch, s + 4, **{f"arm{side}": (-8, 20, 0), "squash": 0.97, "hips_loc": (0, 0, -0.015)})
    set_hand(ch, s + 5, side, "open")
    up = {f"arm{side}": (8, 112, 0), f"fore{side}": (12, 38), f"hand{side}": (0, 0, 0), "spine": (0, -sg * 4, 0),
          "head": (0, sg * 6, sg * 6), "squash": 1.02}
    pose(ch, s + 9, **up)
    t = s + 9
    for k in range(waves):
        for d in (1, -1):
            t += 5
            kw = dict(up)
            kw.update({f"fore{side}": (12, 38 + d * 26), "spine": (0, -sg * 4 + d * 2, 0), "head": (0, sg * 6 - d * 3, sg * 6),
                       "squash": 1.0})
            pose(ch, t, **kw)
    t += 5
    pose(ch, t, **up)
    set_hand(ch, t + 4, side, "mitten")
    pose(ch, t + 9)
    if expr:
        set_expression(ch, t + 4, "neutral")
    return t + 9


def action_jump_scare(ch, s, expr=True):
    """嚇到彈起：一縮、彈高、手腳張開、頭髮豎起，落地壓扁、震幾震。"""
    if expr:
        set_expression(ch, s + 1, "shock_O", blend=2, exclaim=1.0)
    pose(ch, s)
    pose(ch, s + 2, squash=0.88, hips_loc=(0, 0, -0.05), spine=(8, 0, 0), head=(6, 0, 0), shL=(0, 0, 0.04),
         shR=(0, 0, 0.04), armL=(10, 4, 0), armR=(10, 4, 0), foreL=(60, 0), foreR=(60, 0))
    set_hand(ch, s + 3, "both", "open", blend=1)
    air = 0.3
    up = dict(squash=1.1, hips_loc=(0, 0, air), spine=(-10, 0, 0), head=(-12, 0, 0), armL=(15, 150, 0),
              armR=(15, 150, 0), foreL=(25, 0), foreR=(25, 0), hair_s=(1.0, 1.0, 1.35), skirt=(-10, 0, 0),
              footL=(HIP_J.x + 0.06, -0.04, ANKLE_Z + air - 0.06), footR=(-HIP_J.x - 0.06, -0.04, ANKLE_Z + air - 0.06))
    pose(ch, s + 6, interp="BEZIER", **up)
    ap = dict(up)
    ap.update(squash=1.03, hips_loc=(0, 0, air + 0.05), armL=(20, 160, 0), armR=(20, 160, 0),
              footL=(HIP_J.x + 0.06, -0.06, ANKLE_Z + air + 0.06 - 0.14),
              footR=(-HIP_J.x - 0.06, -0.06, ANKLE_Z + air + 0.06 - 0.14))
    pose(ch, s + 11, **ap)
    pose(ch, s + 16, squash=0.84, hips_loc=(0, 0, -0.09), spine=(10, 0, 0), head=(8, 0, 0), armL=(5, 55, 0),
         armR=(5, 55, 0), foreL=(30, 0), foreR=(30, 0), hair_s=(1, 1, 0.85))
    pose(ch, s + 20, squash=1.04, hips_loc=(0, 0, 0.0), armL=(0, 30, 0), armR=(0, 30, 0), foreL=(40, 0),
         foreR=(40, 0), shL=(0, 0, 0.03), shR=(0, 0, 0.03))
    # 震
    for k in range(8):
        d = 1 if k % 2 == 0 else -1
        pose(ch, s + 22 + k, squash=1.0, hips_loc=(d * 0.012, 0, -0.01), spine=(4, d * 2, 0), armL=(0, 22, 0),
             armR=(0, 22, 0), foreL=(70, 0), foreR=(70, 0), shL=(0, 0, 0.035), shR=(0, 0, 0.035),
             head=(4, 0, d * 2), interp="LINEAR")
    set_hand(ch, s + 30, "both", "mitten")
    pose(ch, s + 38)
    if expr:
        set_expression(ch, s + 24, "sweat", blend=4)
        set_expression(ch, s + 40, "neutral", blend=4)
    return s + 44


def action_blown_back(ch, s, direction=1, distance=1.0, expr=True):
    """俾爆炸吹飛：前傾望一望 → 一炸飛去 direction 嗰邊、手腳甩後、頭髮爆起 → 跌坐彈兩彈、暈 → 爬返起身。"""
    sg = direction
    p0 = root_pos(ch, s)
    if expr:
        set_expression(ch, s, "thinking", blend=3, question=0.0)
    pose(ch, s)
    root_key(ch, s, *p0)
    pose(ch, s + 6, spine=(14, 0, 0), head=(10, 0, 0), hips_loc=(0, 0, -0.02), armL=(10, 10, 0), armR=(10, 10, 0),
         foreL=(40, 0), foreR=(40, 0))
    pose(ch, s + 9, spine=(16, 0, 0), head=(12, 0, 0), hips_loc=(0, 0, -0.025), armL=(12, 10, 0), armR=(12, 10, 0),
         foreL=(45, 0), foreR=(45, 0))
    root_key(ch, s + 9, *p0)
    if expr:
        set_expression(ch, s + 9, "shock_O", blend=1, exclaim=1.0, sweat=0.0)
    set_hand(ch, s + 9, "both", "open", blend=1)
    # 炸：一格壓扁
    pose(ch, s + 10, squash=0.8, spine=(-10, 0, 0), head=(-10, 0, 0), hips_loc=(0, 0, -0.02),
         armL=(30, 120, 0), armR=(30, 120, 0), foreL=(20, 0), foreR=(20, 0))
    # 飛（用 FK 腳，因為成個身打側）
    fly = dict(squash=1.12, hips_loc=(0, 0, 0.5), hips_rot=(0, sg * 35, 0), spine=(-14, -sg * 6, 0),
               head=(-16, -sg * 10, 0), armL=(-20, 140 if sg < 0 else 100, 0), armR=(-20, 100 if sg < 0 else 140, 0),
               foreL=(15, 0), foreR=(15, 0), legL=(25, 18, 35), legR=(-15, 18, 15), hair_s=(1.05, 1.05, 1.45),
               hair=(0, -sg * 14, 0), skirt=(25, -sg * 10, 0))
    fly["hips_loc"] = (0, 0, 0.72)
    pose(ch, s + 16, **fly)
    root_key(ch, s + 10, *p0, interp="LINEAR")
    # 側翻一圈：用 hips 生命層節點（生命層唔會 key 呢粒），轉完 2π＝冇轉
    hl_ = ch.L["hips"]
    r0 = get(hl_, "rotation_euler", 1, s + 10)
    key(hl_, "rotation_euler", s + 10, [None, r0, None])
    key(hl_, "rotation_euler", s + 25, [None, r0 + sg * 2 * math.pi, None])
    pm = p0 + Vector((sg * distance * 0.55, 0, 0))
    root_key(ch, s + 17, *pm)
    fly2 = dict(fly)
    fly2.update(hips_loc=(0, 0, 0.42), hips_rot=(0, sg * 18, 0), legL=(55, 15, 20), legR=(40, 18, 30),
                armL=(-10, 120, 0), armR=(-10, 120, 0), squash=1.04)
    pose(ch, s + 21, **fly2)
    pe = p0 + Vector((sg * distance, 0, 0))
    root_key(ch, s + 25, *pe)
    # 落地坐低
    sit_feet = dict(footL=(HIP_J.x + 0.03, -0.44, 0.1), footR=(-HIP_J.x - 0.03, -0.44, 0.1))
    sit = dict(hips_loc=(0, 0.04, -0.49), spine=(-8, 0, 0), head=(4, 0, 0), armL=(-40, 24, 0), armR=(-40, 24, 0),
               foreL=(10, 0), foreR=(10, 0), skirt=(-10, 0, 0), skirt_s=(1.12, 1.12, 0.55), **sit_feet)
    land = dict(sit)
    land.update(squash=0.8, hips_rot=(0, -sg * 6, 0), hair_s=(1.05, 1.05, 0.8), armL=(-10, 70, 0), armR=(-10, 70, 0))
    pose(ch, s + 25, **land)
    b1 = dict(sit)
    b1.update(hips_loc=(0, 0.04, -0.41), squash=1.06, hips_rot=(0, sg * 4, 0), hair_s=(1, 1, 1.2), armL=(-20, 50, 0),
              armR=(-20, 50, 0))
    pose(ch, s + 29, **b1)
    pose(ch, s + 33, squash=0.94, **sit)
    pose(ch, s + 36, squash=1.0, **sit)
    if expr:
        set_expression(ch, s + 26, "dizzy", blend=2, smoke=1.0)
    set_hand(ch, s + 30, "both", "mitten")
    # 坐喺度暈（頭打圈）
    for k, t in enumerate(range(40, 64, 6)):
        sw = dict(sit)
        sw.update(spine=(-8 + 5 * math.sin(k * 1.6), 7 * math.cos(k * 1.6), 0),
                  head=(4 + 6 * math.sin(k * 1.6 + 1), 9 * math.cos(k * 1.6 + 1), 0))
        pose(ch, s + t, **sw)
    # 起身：前傾、撐起
    up1 = dict(sit)
    up1.update(spine=(30, 0, 0), head=(10, 0, 0), armL=(30, 20, 0), armR=(30, 20, 0), foreL=(30, 0), foreR=(30, 0))
    pose(ch, s + 68, **up1)
    pose(ch, s + 74, hips_loc=(0, 0, -0.16), spine=(28, 0, 0), head=(8, 0, 0), armL=(10, 15, 0), armR=(10, 15, 0),
         foreL=(60, 0), foreR=(60, 0), skirt_s=(1.03, 1.03, 0.9))
    pose(ch, s + 79, squash=1.05, hips_loc=(0, 0, 0.0), spine=(-4, 0, 0))
    for k in range(3):
        d = 1 if k % 2 == 0 else -1
        pose(ch, s + 83 + 5 * k, spine=(0, d * 8, 0), head=(0, d * 6, d * 6), hips_loc=(d * 0.02, 0, -0.01))
    if expr:
        set_expression(ch, s + 80, "sweat", blend=4, smoke=0.0)
        set_expression(ch, s + 99, "neutral", blend=4)
    pose(ch, s + 100)
    return s + 100


def action_fall_sit(ch, s, stay=False, expr=True):
    """跌坐地：腳軟、手亂揮、成個人向後跌坐，壓扁彈一彈；stay=False 就爬返起身。"""
    if expr:
        set_expression(ch, s + 2, "surprised", blend=2, exclaim=0.0)
    pose(ch, s)
    pose(ch, s + 4, spine=(-12, 0, 0), head=(-8, 0, 0), armL=(50, 60, 0), armR=(-20, 70, 0), foreL=(30, 0),
         foreR=(30, 0), hips_loc=(0, 0.04, -0.03), footR=(-HIP_J.x, -0.08, ANKLE_Z + 0.05))
    set_hand(ch, s + 4, "both", "open", blend=1)
    pose(ch, s + 7, spine=(-18, 0, 0), head=(-12, 0, 0), armL=(-30, 75, 0), armR=(60, 60, 0), foreL=(20, 0),
         foreR=(20, 0), hips_loc=(0, 0.08, -0.22), footL=(HIP_J.x, -0.18, ANKLE_Z + 0.06),
         footR=(-HIP_J.x, -0.22, ANKLE_Z + 0.12), skirt_s=(1.05, 1.05, 0.8))
    sit = dict(hips_loc=(0, 0.04, -0.49), spine=(-6, 0, 0), head=(4, 0, 0), armL=(-42, 26, 0), armR=(-42, 26, 0),
               foreL=(8, 0), foreR=(8, 0), skirt=(-10, 0, 0), skirt_s=(1.12, 1.12, 0.55),
               footL=(HIP_J.x + 0.03, -0.44, 0.1), footR=(-HIP_J.x - 0.03, -0.44, 0.1))
    imp = dict(sit)
    imp.update(squash=0.8, head=(14, 0, 0), hair_s=(1.05, 1.05, 0.82), footL=(HIP_J.x + 0.03, -0.42, 0.18),
               footR=(-HIP_J.x - 0.03, -0.42, 0.2))
    pose(ch, s + 11, **imp)
    b = dict(sit)
    b.update(squash=1.06, hips_loc=(0, 0.04, -0.43))
    pose(ch, s + 15, **b)
    pose(ch, s + 18, squash=0.96, **sit)
    pose(ch, s + 21, squash=1.0, **sit)
    if expr:
        set_expression(ch, s + 11, "dizzy", blend=2)
    set_hand(ch, s + 14, "both", "mitten")
    pose(ch, s + 34, **sit)
    if stay:
        return s + 34
    if expr:
        set_expression(ch, s + 34, "sweat", blend=4)
    up1 = dict(sit)
    up1.update(spine=(30, 0, 0), head=(10, 0, 0), armL=(30, 20, 0), armR=(30, 20, 0), foreL=(30, 0), foreR=(30, 0))
    pose(ch, s + 40, **up1)
    pose(ch, s + 46, hips_loc=(0, 0, -0.16), spine=(28, 0, 0), head=(8, 0, 0), armL=(10, 15, 0), armR=(10, 15, 0),
         foreL=(60, 0), foreR=(60, 0), skirt_s=(1.03, 1.03, 0.9))
    pose(ch, s + 51, squash=1.05, hips_loc=(0, 0, 0.0), spine=(-4, 0, 0))
    pose(ch, s + 56)
    if expr:
        set_expression(ch, s + 54, "neutral", blend=4)
    return s + 58


def action_shrug(ch, s, expr=True):
    """聳膊：膊頭聳高、兩手攤開掌心向上、頭側一側。"""
    if expr:
        set_expression(ch, s + 2, "meh", blend=3)
    pose(ch, s)
    pose(ch, s + 3, squash=0.98, hips_loc=(0, 0, -0.015), shL=(0, 0, -0.01), shR=(0, 0, -0.01))
    set_hand(ch, s + 4, "both", "open")
    sh = dict(shL=(0, 0, 0.06), shR=(0, 0, 0.06), armL=(22, 38, 10), armR=(22, 38, 10), foreL=(78, 0), foreR=(78, 0),
              handL=(0, -10, 80), handR=(0, -10, 80), head=(0, 12, 6), spine=(-2, -3, 0), squash=1.03)
    pose(ch, s + 8, interp="BACK", easing="EASE_OUT", **sh)
    sh2 = dict(sh)
    sh2.update(squash=1.0, shL=(0, 0, 0.055), shR=(0, 0, 0.055))
    pose(ch, s + 13, **sh2)
    pose(ch, s + 24, **sh2)
    set_hand(ch, s + 26, "both", "mitten")
    pose(ch, s + 32)
    if expr:
        set_expression(ch, s + 28, "neutral")
    return s + 32


def action_think(ch, s, idea=True, expr=True):
    """托下巴諗嘢（右手托腮、左手托住右手踭、望上、手指篤篤下巴）；idea=True 尾段「叮」一聲諗到。"""
    if expr:
        set_expression(ch, s + 4, "thinking", blend=4)
    pose(ch, s)
    chin = (-0.03, -0.31, 0.43)
    base = dict(reachR=chin, reachL=(-0.07, -0.24, -0.02), head=(-10, -8, -6), neck=(-4, 0, 0), spine=(-3, 3, 0),
                hips_loc=(-0.015, 0, -0.005), hips_rot=(0, 2, 0))
    pose(ch, s + 8, **base)
    set_hand(ch, s + 6, "R", "point")
    t = s + 8
    for k in range(4):
        kw = dict(base)
        kw.update(handR=(-25 if k % 2 == 0 else 0, 0, 0), head=(-10 - (k % 2) * 2, -8 + k, -6))
        t += 5
        pose(ch, t, **kw)
    pose(ch, t + 6, **base)
    end = t + 6
    if idea:
        if expr:
            set_expression(ch, end, "surprised", blend=2)
        set_hand(ch, end, "R", "point")
        pose(ch, end + 3, squash=0.97, hips_loc=(0, 0, -0.02), armR=(10, 15, 0), foreR=(70, 0))
        pose(ch, end + 7, interp="BACK", easing="EASE_OUT", squash=1.04, armR=(20, 160, 0), foreR=(10, 0),
             head=(-8, 0, 0), spine=(-4, 0, 0))
        pose(ch, end + 18, armR=(20, 155, 0), foreR=(10, 0), head=(-6, 0, 0))
        set_hand(ch, end + 20, "R", "mitten")
        if expr:
            set_expression(ch, end + 7, "sparkle", blend=3)
            set_expression(ch, end + 22, "neutral", blend=4)
        pose(ch, end + 26)
        return end + 26
    set_hand(ch, end + 2, "R", "mitten")
    pose(ch, end + 10)
    if expr:
        set_expression(ch, end + 4, "neutral")
    return end + 10


def action_facepalm(ch, s, expr=True):
    """掩面：手舉起預備 → 「啪」一聲拍落塊面、頭向前垂，慢慢搖頭。"""
    if expr:
        set_expression(ch, s + 2, "deadpan", blend=3)
    pose(ch, s)
    pose(ch, s + 6, armR=(40, 30, 0), foreR=(100, 0), head=(-8, 0, 0), spine=(-4, 0, 0))
    set_hand(ch, s + 7, "R", "open", blend=1)
    face = dict(reachR=(-0.06, -0.56, 0.66), poleR=(-0.7, 0.2, -0.6), shR=(0.02, -0.05, 0.05), head=(16, 0, 0),
                neck=(8, 0, 0), spine=(8, 0, 0), handR=(0, 0, 90), squash=0.96, hips_loc=(0, 0, -0.02))
    pose(ch, s + 10, interp="BACK", easing="EASE_OUT", **face)
    if expr:
        set_expression(ch, s + 10, "deadpan", blend=1, eyes="closed", mouth="wavy", sweat=1.0)
    t = s + 10
    for k, d in enumerate((1, -1, 1, -1)):
        t += 7
        kw = dict(face)
        kw.update(head=(16, 0, d * 8), squash=1.0)
        pose(ch, t, **kw)
    t += 6
    kw = dict(face)
    kw.update(squash=1.0)
    pose(ch, t, **kw)
    set_hand(ch, t + 6, "R", "mitten")
    pose(ch, t + 10, head=(-4, 0, 0))
    pose(ch, t + 16)
    if expr:
        set_expression(ch, t + 6, "sweat", blend=3)
        set_expression(ch, t + 18, "neutral", blend=4)
    return t + 20


def action_cheer(ch, s, expr=True):
    """歡呼：蹲低預備 → 跳起雙拳舉高 → 落地再揮兩下。"""
    if expr:
        set_expression(ch, s + 3, "sparkle", blend=3)
    pose(ch, s)
    pose(ch, s + 5, squash=0.9, hips_loc=(0, 0, -0.08), spine=(12, 0, 0), armL=(-25, 15, 0), armR=(-25, 15, 0),
         foreL=(60, 0), foreR=(60, 0))
    air = 0.2
    up = dict(squash=1.12, hips_loc=(0, 0, air), spine=(-8, 0, 0), head=(-12, 0, 0), armL=(15, 160, 0),
              armR=(15, 160, 0), foreL=(12, 0), foreR=(12, 0), skirt=(-8, 0, 0),
              footL=(HIP_J.x, 0.0, ANKLE_Z + air - 0.04), footR=(-HIP_J.x, 0.02, ANKLE_Z + air - 0.02), toeL=20, toeR=25)
    pose(ch, s + 9, **up)
    ap = dict(up)
    ap.update(squash=1.02, hips_loc=(0, 0, air + 0.04), footL=(HIP_J.x, -0.02, ANKLE_Z + air - 0.06),
              footR=(-HIP_J.x, 0.0, ANKLE_Z + air - 0.04))
    pose(ch, s + 12, **ap)
    pose(ch, s + 16, squash=0.9, hips_loc=(0, 0, -0.07), spine=(6, 0, 0), armL=(10, 150, 0), armR=(10, 150, 0),
         foreL=(30, 0), foreR=(30, 0))
    t = s + 16
    for k in range(3):
        t += 5
        pose(ch, t, squash=1.03, hips_loc=(0, 0, 0), armL=(15, 168, 0), armR=(15, 168, 0), foreL=(8, 0),
             foreR=(8, 0), head=(-10, 0, (6 if k % 2 == 0 else -6)), spine=(-4, 0, (4 if k % 2 == 0 else -4)))
        t += 5
        pose(ch, t, squash=1.0, hips_loc=(0, 0, -0.02), armL=(18, 140, 0), armR=(18, 140, 0), foreL=(45, 0),
             foreR=(45, 0), head=(-6, 0, 0))
    pose(ch, t + 10)
    if expr:
        set_expression(ch, t + 6, "neutral", blend=4)
    return t + 12


def action_nod(ch, s, times=2, expr=True):
    """點頭（有預備：先微微抬頭）。"""
    if expr:
        set_expression(ch, s, "content", blend=3)
    pose(ch, s)
    pose(ch, s + 4, head=(-8, 0, 0), neck=(-3, 0, 0))
    t = s + 4
    for k in range(times):
        t += 5
        pose(ch, t, head=(20 - k * 4, 0, 0), neck=(6, 0, 0), spine=(3, 0, 0), squash=0.99)
        t += 5
        pose(ch, t, head=(-4, 0, 0), neck=(-2, 0, 0), squash=1.0)
    pose(ch, t + 6)
    if expr:
        set_expression(ch, t + 2, "neutral", blend=4)
    return t + 8


def action_shake_head(ch, s, times=3, expr=True):
    """搖頭（唔係唔係）：左右搖，越搖越細。"""
    if expr:
        set_expression(ch, s, "deadpan", blend=3, eyes="closed", mouth="pout", browL=(0.0, -8), browR=(0.0, -8))
    pose(ch, s)
    t = s
    amps = [26, -24, 20, -16, 10, -5][:times * 2]
    for a in amps:
        t += 4
        pose(ch, t, head=(4, 0, a), neck=(0, 0, a * 0.3), spine=(0, 0, -a * 0.12))
    pose(ch, t + 6)
    if expr:
        set_expression(ch, t + 2, "neutral", blend=4)
    return t + 8


def _make_default_prop(ch):
    bm = bmesh.new()
    vs = _ellipsoid(bm, (0.1, 0.08, 0.08), (0, 0, 0), seg=8, rings=4)   # 低多邊形「鈉塊」
    for v in vs:
        v.co *= 1.0 + 0.12 * math.sin(v.co.x * 40 + v.co.z * 30)
    o = _mk(f"{ch.name}_prop", bm, None, [_mat("prop", "#C3C9D1", 0.3, metallic=0.25)], ch.coll, smooth=False)
    return o


def action_hold_and_drop(ch, s, prop=None, side="L", throw_dir=1, expr=True):
    """攞住一件嘢望吓、搖吓，然後揈出去（prop=None 會自動整一舊灰色鈉塊）。件嘢會跟手，放手後拋物線落地。"""
    sg = 1 if side == "L" else -1
    other = "R" if side == "L" else "L"
    if prop is None:
        prop = _make_default_prop(ch)
    if expr:
        set_expression(ch, s, "mischievous", blend=4)
    pose(ch, s)
    hold = {f"reach{side}": (sg * 0.12, -0.36, 0.0), "head": (14, sg * 4, sg * 6), "spine": (5, 0, 0)}
    pose(ch, s + 8, **hold)
    for k, t in enumerate((13, 18, 23)):
        kw = dict(hold)
        kw.update({f"hand{side}": (0, 0, (25 if k % 2 == 0 else -25)), "head": (14, sg * (8 if k % 2 == 0 else 0), sg * 6)})
        pose(ch, s + t, **kw)
    pose(ch, s + 27, **hold)
    # 預備：手拉後
    wind = {f"arm{side}": (-40, 70, 0), f"fore{side}": (110, 0), "spine": (-6, -sg * 6, -sg * 22), "head": (-6, -sg * 4, -sg * 8),
            "hips_loc": (0, 0, -0.04), "squash": 0.95, f"arm{other}": (30, 30, 0), f"fore{other}": (40, 0)}
    pose(ch, s + 31, **wind)
    pose(ch, s + 33, interp="BACK", easing="EASE_OUT", **wind)
    # 揈
    throw = {f"arm{side}": (55, 118, 0), f"fore{side}": (0, 0), "spine": (4, sg * 10, sg * 18), "head": (-8, sg * 8, sg * 26),
             "squash": 1.05, f"arm{other}": (-20, 30, 0)}
    pose(ch, s + 37, **throw)
    set_hand(ch, s + 36, side, "open", blend=1)
    rel = s + 37
    t2 = dict(throw)
    t2.update(squash=1.0)
    pose(ch, s + 41, **t2)
    look = dict(throw)
    look.update({f"arm{side}": (45, 85, 0), "head": (-4, sg * 10, sg * 32), "squash": 1.0})
    pose(ch, s + 46, **look)
    pose(ch, s + 54, **look)
    if expr:
        set_expression(ch, s + 38, "smug", blend=3)
        set_expression(ch, s + 56, "neutral", blend=4)
    set_hand(ch, s + 56, side, "mitten")
    pose(ch, s + 62)
    ch.state["props"].append(dict(obj=prop, side=side, f0=s, rel=rel, f_end=s + 62, dir=throw_dir))
    _bake_prop(ch, ch.state["props"][-1])
    return s + 62


def _bake_prop(ch, pr):
    _update_all()
    sc = bpy.context.scene
    o = pr["obj"]
    hand = ch.L["hand" + pr["side"]]
    pts = []
    for f in range(pr["f0"], pr["rel"] + 1):
        sc.frame_set(f)
        m = hand.matrix_world @ Matrix.Translation((0, -0.02, -0.16))
        pts.append((f, m.to_translation(), m.to_euler()))
    for f, p, e in pts:
        key(o, "location", f, list(p))
        key(o, "rotation_euler", f, list(e))
    f_r, p_r, e_r = pts[-1]
    root_m = ch.root.matrix_world.to_3x3()
    v = root_m @ Vector((pr["dir"] * 2.6, -0.35, 1.7))
    g = -9.0
    pos = Vector(p_r)
    vel = Vector(v)
    spin = Vector((0.4, 0.25, 0.3))
    ground = 0.08
    e = Vector(e_r)
    bounced = 0
    for f in range(f_r + 1, pr["f_end"] + 40):
        dt = 1 / FPS
        vel.z += g * dt
        pos += vel * dt
        e += spin
        if pos.z < ground:
            pos.z = ground
            if bounced < 2:
                vel.z = -vel.z * 0.35
                vel.x *= 0.5
                vel.y *= 0.5
                spin *= 0.4
                bounced += 1
            else:
                vel = Vector((0, 0, 0))
                spin = Vector((0, 0, 0))
        key(o, "location", f, list(pos))
        key(o, "rotation_euler", f, list(e))


def action_peek(ch, s, side="L", expr=True):
    """探頭望：由（假想）牆後面側身探出、手扶住牆邊，望一望又縮返，再慢慢探多次。"""
    sg = 1 if side == "L" else -1
    if expr:
        set_expression(ch, s, "mischievous", blend=4)
    pose(ch, s)
    out = dict(hips_loc=(-sg * 0.06, 0, -0.06), hips_rot=(0, sg * 4, 0), spine=(6, sg * 20, 0), neck=(0, sg * 8, 0),
               head=(-4, sg * 12, sg * 10), **{f"reach{side}": (sg * 0.36, -0.2, 0.12), f"arm{'R' if side == 'L' else 'L'}": (15, 5, 0),
                                               f"fore{'R' if side == 'L' else 'L'}": (60, 0)})
    pose(ch, s + 12, **out)
    set_hand(ch, s + 10, side, "open")
    o2 = dict(out)
    o2.update(head=(-4, sg * 12, sg * 22))
    pose(ch, s + 20, **o2)
    if expr:
        set_expression(ch, s + 24, "shock_O", blend=2, sweat=0.0, exclaim=1.0)
    hide = dict(out)
    hide.update(spine=(2, -sg * 2, 0), head=(0, -sg * 4, 0), neck=(0, 0, 0), hips_loc=(-sg * 0.02, 0, -0.05),
                squash=0.95)
    pose(ch, s + 28, **hide)
    if expr:
        set_expression(ch, s + 34, "sweat", blend=4)
    pose(ch, s + 38, **hide)
    o3 = dict(out)
    o3.update(spine=(6, sg * 16, 0), head=(-2, sg * 10, sg * 14))
    pose(ch, s + 52, **o3)
    if expr:
        set_expression(ch, s + 52, "mischievous", blend=4)
    pose(ch, s + 62, **o3)
    set_hand(ch, s + 64, side, "mitten")
    pose(ch, s + 72)
    if expr:
        set_expression(ch, s + 66, "neutral", blend=4)
    return s + 72


ACTIONS = {
    "idle": action_idle, "walk": action_walk, "run": action_run, "tiptoe": action_tiptoe, "point": action_point,
    "wave": action_wave, "nod": action_nod, "shake_head": action_shake_head, "shrug": action_shrug,
    "think": action_think, "facepalm": action_facepalm, "cheer": action_cheer, "jump_scare": action_jump_scare,
    "peek": action_peek, "hold_and_drop": action_hold_and_drop, "fall_sit": action_fall_sit,
    "blown_back": action_blown_back,
}


# ---------------------------------------------------------------- 常駐生命層

def _noise(rnd, freqs):
    comps = [(f, rnd.uniform(0, 2 * math.pi), 1.0 / (1 + i * 0.6)) for i, f in enumerate(freqs)]
    norm = sum(c[2] for c in comps)
    return lambda t: sum(a * math.sin(2 * math.pi * f * t + ph) for f, ph, a in comps) / norm


def add_life(ch, start, end, seed=7, amount=1.0, blink=True, secondary=True):
    """常駐生命層：呼吸、隨機眨眼、身體重心輕搖、頭細微轉動、眼珠偶爾望開，
    加頭髮／實驗袍下襬／護目鏡延遲擺動（讀晒已 key 嘅動作計）。固定 seed → 每次結果一樣。
    要喺所有動作 key 完之後先叫。"""
    rnd = random.Random(seed * 1000 + sum(ord(c) for c in ch.name))
    A = amount
    L = ch.L
    br_period = 3.0 + rnd.uniform(-0.3, 0.3)
    sway_x = _noise(rnd, [0.11, 0.23, 0.37])
    sway_y = _noise(rnd, [0.09, 0.19, 0.31])
    sway_z = _noise(rnd, [0.13, 0.27])
    hx = _noise(rnd, [0.17, 0.41, 0.73])
    hy = _noise(rnd, [0.13, 0.33, 0.61])
    hz = _noise(rnd, [0.11, 0.29, 0.53])
    ax = _noise(rnd, [0.21, 0.47])
    # 望開（glance）事件
    glances = []
    t = start + rnd.randint(20, 50)
    while t < end - 10:
        dur = rnd.randint(14, 34)
        glances.append((t, dur, rnd.choice([-1, 1]) * rnd.uniform(6, 12), rnd.uniform(-4, 3)))
        t += dur + rnd.randint(40, 90)

    def glance(f):
        gz = gx = 0.0
        for (t0, dur, az, axx) in glances:
            if t0 - 4 <= f <= t0 + dur + 6:
                if f < t0:
                    w = (f - (t0 - 4)) / 4
                elif f <= t0 + dur:
                    w = 1.0
                else:
                    w = 1 - (f - t0 - dur) / 6
                w = w * w * (3 - 2 * w)
                gz += az * w
                gx += axx * w
        return gx, gz

    for f in range(start, end + 1, 2):
        tt = f / FPS
        br = math.sin(2 * math.pi * tt / br_period)
        key(L["chest"], "scale", f, [1 + 0.016 * br * A, 1 + 0.016 * br * A, 1 + 0.009 * br * A])
        key(L["spine"], "rotation_euler", f, [R(1.3 * sway_x(tt) * A), R(2.2 * sway_y(tt) * A), R(2.6 * sway_z(tt) * A)])
        gx, gz = glance(f)
        key(L["head"], "rotation_euler", f, [R((2.2 * hx(tt) - 0.8 * br + gx) * A), R(2.4 * hy(tt) * A),
                                            R((3.5 * hz(tt) + gz) * A)])
        for side, sg in (("L", 1), ("R", -1)):
            key(L["arm" + side], "rotation_euler", f, [R(1.8 * ax(tt + sg) * A), R(-sg * (0.8 * br + 0.6) * A), 0])
            key(L["fore" + side], "rotation_euler", f, [R(-2.0 * ax(tt * 1.3 + sg) * A), 0, 0])
            # 眼珠跟 glance 方向早兩格行
            g2x, g2z = glance(f + 2)
            key(L["eye" + side], "location", f, [0.0011 * g2z * A, 0, 0.0009 * g2x * A])
    # 眨眼
    if blink:
        f = start + rnd.randint(8, 30)
        while f < end - 6:
            el = [L["eyeL"], L["eyeR"]]
            for o in el:
                key(o, "scale", f - 1, [1, 1, 1])
                key(o, "scale", f + 1, [1, 1, 0.1])
                key(o, "scale", f + 2, [1, 1, 0.1])
                key(o, "scale", f + 4, [1, 1, 1])
            if rnd.random() < 0.18:   # 偶爾連眨兩下
                for o in el:
                    key(o, "scale", f + 6, [1, 1, 0.1])
                    key(o, "scale", f + 8, [1, 1, 1])
                f += 8
            f += rnd.randint(30, 72)
    if secondary:
        _secondary(ch, start, end)
    for pr in ch.state["props"]:
        _bake_prop(ch, pr)
    _update_all()


def _secondary(ch, start, end):
    """頭髮／袍襬／護目鏡：用彈簧跟住佢哋個「父節點」嘅加速度同轉動，自然延遲同過衝。"""
    _update_all()
    sc = bpy.context.scene
    drivers = [("hair", ch.N["head_c"], +1, 0.035, 0.07, 0.08, 2.4, 0.32, 10)]
    drivers.append(("skirt", ch.L["hips"], -1, 0.03, 0.06, 0.06, 2.0, 0.3, 16))
    if "goggles" in ch.L:
        par = ch.N["goggles"].parent
        drivers.append(("goggles", par, -1, 0.04, 0.05, 0.06, 1.8, 0.25, 22))
    frames = list(range(start - 2, end + 1))
    mats = {d[0]: [] for d in drivers}
    for f in frames:
        sc.frame_set(f)
        for d in drivers:
            mats[d[0]].append(d[1].matrix_world.copy())
    for (nm, _, sign, kA, kV, kW, f0, zeta, clamp) in drivers:
        ms = mats[nm]
        th = Vector((0, 0, 0))
        om = Vector((0, 0, 0))
        w0 = 2 * math.pi * f0
        cl = R(clamp)
        for i in range(2, len(ms)):
            p0, p1, p2 = ms[i - 2].to_translation(), ms[i - 1].to_translation(), ms[i].to_translation()
            v = (p2 - p1) * FPS
            a = (p2 - 2 * p1 + p0) * FPS * FPS
            Rm = ms[i].to_3x3().normalized()
            Ri = Rm.transposed()
            al = Ri @ a
            vl = Ri @ v
            q0 = ms[i - 1].to_quaternion()
            q1 = ms[i].to_quaternion()
            dq = q0.inverted() @ q1
            ang = dq.angle if dq.angle <= math.pi else dq.angle - 2 * math.pi
            wl = dq.axis * ang * FPS
            tgt = Vector((
                sign * (kA * al.y + kV * vl.y) - kW * wl.x,
                -sign * (kA * al.x + kV * vl.x) - kW * wl.y,
                -kW * wl.z * 0.6,
            ))
            for k in range(3):
                tgt[k] = max(-cl, min(cl, tgt[k]))
            for _ in range(4):
                dt = 1.0 / (FPS * 4)
                acc = (tgt - th) * (w0 * w0) - om * (2 * zeta * w0)
                om += acc * dt
                th += om * dt
            out = [max(-cl, min(cl, th[k])) for k in range(3)]
            key(ch.L[nm], "rotation_euler", frames[i], out)


# ---------------------------------------------------------------- 預覽舞台（俾測試／展示用）

def setup_stage(bg="#F6EBDC", floor=True, cam_loc=(0, -4.6, 1.3), cam_target=(0, 0, 1.0), lens=50,
                res=(480, 854), samples=16):
    sc = bpy.context.scene
    world = bpy.data.worlds.new("msc_world")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nodes, links = nt.nodes, nt.links
    bgn = nodes.get("Background")
    bgn.inputs["Color"].default_value = (1, 1, 1, 1)
    bgn.inputs["Strength"].default_value = 0.45
    bg2 = nodes.new("ShaderNodeBackground")
    bg2.inputs["Color"].default_value = _lin(bg)
    bg2.inputs["Strength"].default_value = 1.0
    lp = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    links.new(bgn.outputs[0], mix.inputs[1])
    links.new(bg2.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], nodes.get("World Output").inputs["Surface"])
    objs = {}
    if floor:
        me = bpy.data.meshes.new("msc_floor")
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=40)
        bm.to_mesh(me)
        bm.free()
        fl = bpy.data.objects.new("msc_floor", me)
        sc.collection.objects.link(fl)
        # 地板：亮位＝背景色，陰影位深啲（Shader to RGB → 色帶）
        m = bpy.data.materials.new("msc_floor_mat")
        m.use_nodes = True
        n2 = m.node_tree.nodes
        l2 = m.node_tree.links
        for nd in list(n2):
            if nd.type != "OUTPUT_MATERIAL":
                n2.remove(nd)
        dif = n2.new("ShaderNodeBsdfDiffuse")
        dif.inputs["Color"].default_value = (1, 1, 1, 1)
        s2r = n2.new("ShaderNodeShaderToRGB")
        bw = n2.new("ShaderNodeRGBToBW")
        ramp = n2.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.2
        dark = [c * 0.72 for c in _lin(bg)[:3]]
        ramp.color_ramp.elements[0].color = (dark[0], dark[1] * 0.98, dark[2] * 1.02, 1)
        ramp.color_ramp.elements[1].position = 0.8
        ramp.color_ramp.elements[1].color = _lin(bg)
        em = n2.new("ShaderNodeEmission")
        l2.new(dif.outputs[0], s2r.inputs[0])
        l2.new(s2r.outputs["Color"], bw.inputs[0])
        l2.new(bw.outputs[0], ramp.inputs["Fac"])
        l2.new(ramp.outputs["Color"], em.inputs["Color"])
        l2.new(em.outputs[0], n2.get("Material Output").inputs["Surface"])
        me.materials.append(m)
        objs["floor"] = fl
        objs["floor_ramp"] = ramp
    sun_d = bpy.data.lights.new("msc_sun", "SUN")
    sun_d.energy = 1.9
    sun_d.angle = R(6)
    sun_d.color = (1.0, 0.97, 0.92)
    sun = bpy.data.objects.new("msc_sun", sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (R(38), R(0), R(28))
    fill_d = bpy.data.lights.new("msc_fill", "AREA")
    fill_d.energy = 60
    fill_d.size = 5
    fill = bpy.data.objects.new("msc_fill", fill_d)
    sc.collection.objects.link(fill)
    fill.location = (-3, -5, 3)
    fill.rotation_euler = (R(60), 0, R(-35))
    cam_d = bpy.data.cameras.new("msc_cam")
    cam_d.lens = lens
    cam = bpy.data.objects.new("msc_cam", cam_d)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = cam_loc
    tgt = bpy.data.objects.new("msc_cam_target", None)
    sc.collection.objects.link(tgt)
    tgt.location = cam_target
    tr = cam.constraints.new("TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    objs.update(sun=sun, fill=fill, cam=cam, target=tgt)
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = samples
    except Exception:
        pass
    for attr, val in (("use_shadows", True), ("use_raytracing", False)):
        if hasattr(sc.eevee, attr):
            try:
                setattr(sc.eevee, attr, val)
            except Exception:
                pass
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.render.image_settings.file_format = "PNG"
    return objs
