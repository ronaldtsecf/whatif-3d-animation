# 共用庫（comedy.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 搞笑版加嘅嘢（2026-11-26 搞笑同流暢度大執）：
#   ① mascot 傷勢／裝備（燒眉、面黑、頭髮豎、袍邊爛、繃帶、膠布、頭盔、濕身）—— 連戲用，一級比一級慘
#   ② 道具（遙控掣、沙包、計數機、魚、舊鞋、鉀塊、音符、頭頂星星）
#   ③ 路人／環境（釣魚阿伯、海鷗、跳魚、影相路人、搖晃小輪）—— 簡單幾何公仔，唔似 mascot、唔似波波頭
#   ④ 新動作（吹口哨扮冇事、四圍望、拍手扮冇事、咳煙、頭跟住轉到暈、撳掣、匿埋、擰乾件袍、撳計數機、下巴跌、由袋攞嘢舉高）
# 全部 keyframe，唔用物理模擬；所有移動有 ease（BEZIER／BACK），循環動作用相位錯開，唔會見到重複跳格。
import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

import mascot as M
import mascot_extra as X
import harbour as H
import fx as FX

R = math.radians
key = M.key
pose = M.pose
expr = M.set_expression
HIP_J, ANKLE_Z = M.HIP_J, M.ANKLE_Z


# ================================================================ 小工具

def _obj(name, bm, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True, coll=None, solid=0.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(o)
    me.materials.append(mat)
    o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    if solid:
        md = o.modifiers.new("sol", "SOLIDIFY")
        md.thickness = solid
        md.offset = 0.0
    return o


def ell(name, r, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=16, rings=10, coll=None):
    bm = bmesh.new()
    M._ellipsoid(bm, r, (0, 0, 0), seg=seg, rings=rings)
    return _obj(name, bm, mat, parent, loc, rot, coll=coll)


def cyl(name, r, h, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), seg=14, r2=None, coll=None, smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2,
                          depth=h)
    return _obj(name, bm, mat, parent, loc, rot, coll=coll, smooth=smooth)


def box(name, s, mat, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), coll=None, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * s[0] * 2, v.co.y * s[1] * 2, v.co.z * s[2] * 2))
    o = _obj(name, bm, mat, parent, loc, rot, smooth=False, coll=coll)
    if bevel:
        md = o.modifiers.new("bv", "BEVEL")
        md.width = bevel
        md.segments = 2
    return o


def tube(name, pts, r, mat, parent=None, loc=(0, 0, 0), taper=0.0, seg=8, coll=None):
    bm = bmesh.new()
    M._tube(bm, [Vector(p) for p in pts], r, seg=seg, taper=taper)
    return _obj(name, bm, mat, parent, loc, coll=coll)


def empty(name, parent=None, loc=(0, 0, 0)):
    return H.empty(name, loc=loc, parent=parent)


def show_at(o, f, s=1.0, pop=True):
    """f 之前收埋（scale 0），f 彈出（BACK 過衝）。"""
    s = (s, s, s) if not isinstance(s, (list, tuple)) else s
    key(o, "scale", 0, [0, 0, 0], "CONSTANT")
    key(o, "scale", f - 1, [0, 0, 0], "CONSTANT")
    if pop and f > 2:
        key(o, "scale", f, [v * 0.25 for v in s], "BACK", "EASE_OUT")
        key(o, "scale", f + 5, list(s))
    else:
        key(o, "scale", f, list(s))


def hide_at(o, f, s=1.0):
    s = (s, s, s) if not isinstance(s, (list, tuple)) else s
    key(o, "scale", f - 1, list(s), "CONSTANT")
    key(o, "scale", f, [0, 0, 0], "CONSTANT")


def mat(name, col, rough=0.7, metallic=0.0, emit=None, strength=0.0, alpha=1.0):
    return H.mat(name, col, rough=rough, metallic=metallic, emit=emit, strength=strength, alpha=alpha)


def key_color(m, f, hexcol, interp=None):
    """材質底色 keyframe（例如皮膚熏黑、袍濕）。"""
    p = m.node_tree.nodes.get("Principled BSDF")
    inp = p.inputs["Base Color"]
    inp.default_value = H.hex2rgb(hexcol)
    inp.keyframe_insert("default_value", frame=f)
    if interp:
        ad = m.node_tree.animation_data
        if ad and ad.action:
            for fc in getattr(ad.action, "fcurves", []):
                for kp in fc.keyframe_points:
                    if abs(kp.co[0] - f) < 0.5:
                        kp.interpolation = interp


def world_path(obj, f0, f1, step=1, offset=(0, 0, 0)):
    """逐格讀物件世界位置（動作 key 完之後先叫），return path(f)。"""
    sc = bpy.context.scene
    M._update_all()
    pts = {}
    for f in range(max(1, f0 - 2), f1 + 3, step):
        sc.frame_set(f)
        pts[f] = obj.matrix_world.to_translation() + Vector(offset)
    ks = sorted(pts)

    def path(f):
        f = max(ks[0], min(ks[-1], f))
        if f in pts:
            return pts[f].copy()
        lo = max(k for k in ks if k <= f)
        hi = min(k for k in ks if k >= f)
        if hi == lo:
            return pts[lo].copy()
        return pts[lo].lerp(pts[hi], (f - lo) / (hi - lo))
    return path


# ================================================================ ① mascot 傷勢／裝備

def _face_base(ch, nm, x, z, out=0.0):
    p, n = M._surf(x, z)
    b = empty(f"{ch.name}_{nm}_base", ch.N["head_c"], tuple(p + n * out))
    b.rotation_mode = "QUATERNION"
    b.rotation_quaternion = n.to_track_quat("-Y", "Z")
    return b


def head_surf(x, z, out=0.0):
    """頭面真正表面（同 mascot.py 一樣：橢球＋下巴微收）上 (x, z) 嗰點，向外推 out。return (點, 法線)。"""
    a, b, c = M.HEAD_R
    k = 1 - 0.09 * (-z / c) ** 1.6 if z < 0 else 1.0
    xe = x / k
    t = 1 - (xe / a) ** 2 - (z / c) ** 2
    y = -b * math.sqrt(max(t, 1e-4))
    n = Vector((xe / a ** 2 / k, y / b ** 2, z / c ** 2)).normalized()
    return Vector((x, y, z)) + n * out, n


def _soot_mat():
    """熏黑：炭灰色、中間實、邊位柔和收走（唔係硬邊泥巴），加雜訊令每忽唔係完美圓形。
    alpha＝物件 color 嘅 alpha × 徑向漸變 × 雜訊。"""
    nm = "msc_soot_soft"
    m = bpy.data.materials.get(nm)
    if m is not None:
        return m
    m = bpy.data.materials.new(nm)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Roughness"].default_value = 1.0
    for kk in ("Specular IOR Level", "Specular"):
        if kk in p.inputs:
            p.inputs[kk].default_value = 0.05
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ln = nt.nodes.new("ShaderNodeVectorMath")
    ln.operation = "LENGTH"
    nt.links.new(tc.outputs["Object"], ln.inputs[0])
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 2.6
    nz.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    # 半徑加雜訊（邊位唔規則）
    nadd = nt.nodes.new("ShaderNodeMath")
    nadd.operation = "MULTIPLY_ADD"
    nt.links.new(nz.outputs["Fac"], nadd.inputs[0])
    nadd.inputs[1].default_value = -0.7
    nadd.inputs[2].default_value = 0.35
    radd = nt.nodes.new("ShaderNodeMath")
    radd.operation = "ADD"
    nt.links.new(ln.outputs["Value"], radd.inputs[0])
    nt.links.new(nadd.outputs[0], radd.inputs[1])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.interpolation_type = "SMOOTHSTEP"
    mr.inputs["From Min"].default_value = 0.2
    mr.inputs["From Max"].default_value = 0.95
    mr.inputs["To Min"].default_value = 1.0
    mr.inputs["To Max"].default_value = 0.0
    nt.links.new(radd.outputs[0], mr.inputs["Value"])
    # 顏色：中間深炭、邊位灰啲
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = H.hex2rgb("#6A625D")
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = H.hex2rgb("#2F2C2B")
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(mr.outputs["Result"], mul.inputs[0])
    nt.links.new(oi.outputs["Alpha"], mul.inputs[1])
    nt.links.new(mul.outputs[0], p.inputs["Alpha"])
    H._blend(m)
    m.use_backface_culling = True
    if hasattr(m, "use_transparency_overlap"):
        m.use_transparency_overlap = False
    m.diffuse_color = H.hex2rgb("#3A3634")
    return m


# 熏黑位置 (x, z, 半徑, 橫向拉長, 直向拉長)：集中喺面頰、額頭邊、太陽穴，避開眼（±0.145, −0.02）、眉（±0.15, 0.135）、嘴（0, −0.175）
# 大塊、互相疊少少，似一抹抹煙灰；唔好一粒粒圓點
SOOT_LIGHT = [(-0.27, -0.11, 0.08, 1.3, 0.9), (0.27, -0.09, 0.07, 1.2, 0.9), (0.24, 0.19, 0.065, 1.3, 0.75),
              (-0.32, 0.08, 0.05, 0.8, 1.3), (-0.2, 0.2, 0.05, 1.3, 0.7), (0.12, -0.27, 0.045, 1.3, 0.8)]
SOOT_HEAVY = [(0.0, 0.2, 0.11, 2.2, 0.5), (-0.27, -0.13, 0.12, 1.25, 1.0), (0.28, -0.12, 0.12, 1.25, 1.0),
              (0.32, 0.12, 0.09, 0.8, 1.4), (-0.32, 0.12, 0.09, 0.8, 1.4), (-0.1, -0.29, 0.08, 1.6, 0.7),
              (0.14, -0.28, 0.06, 1.4, 0.7)]


def soot_patches(ch, f, seed=3, n=6, rmin=None, rmax=None, alpha=0.7, name="soot", heavy=False, size=1.0):
    """面上熏黑（燒過）：柔和邊、炭灰色嘅貼面薄片，貼住頭面真正弧度（唔會一半陷入塊面變硬邊裂紋）。
    heavy＝第 3 級大爆之後嗰套（大啲、多啲）；size 可以整體縮細（之後幾級褪咗啲）。"""
    m = _soot_mat()
    rnd = random.Random(seed)
    spots = SOOT_HEAVY if heavy else SOOT_LIGHT
    out = []
    for k in range(min(n, len(spots))):
        x0, z0, r, ax, az = spots[k]
        x0 += rnd.uniform(-0.012, 0.012)
        z0 += rnd.uniform(-0.012, 0.012)
        r *= size * rnd.uniform(0.9, 1.1)
        c, nc = head_surf(x0, z0, 0.006)
        # 貼面切面座標：X 橫、Y 法線、Z 直；物件 scale＝(r·ax, r, r·az)，mesh 存正規化座標
        # （shader 用 Object 座標長度做徑向漸變，所以橢圓邊位都係 ≈1）
        tx = Vector((1, 0, 0)) - nc * nc.x
        tx.normalize()
        tz = tx.cross(nc)
        tz.normalize()
        sx, sy, sz = r * ax, r, r * az
        bm = bmesh.new()
        rings, segs = 5, 20
        center = bm.verts.new(Vector((0, 0, 0)))
        grid = []
        for i in range(1, rings + 1):
            row = []
            for j in range(segs):
                a = 2 * math.pi * j / segs
                rr = r * i / rings * 1.15
                x, z = x0 + rr * ax * math.cos(a), z0 + rr * az * math.sin(a)
                q, _ = head_surf(x, z, 0.006 + 0.0006 * i)
                d = q - c
                row.append(bm.verts.new(Vector((d.dot(tx) / sx, d.dot(nc) / sy, d.dot(tz) / sz))))
            grid.append(row)
        for j in range(segs):
            bm.faces.new((center, grid[0][j], grid[0][(j + 1) % segs]))
        for i in range(rings - 1):
            for j in range(segs):
                bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][(j + 1) % segs], grid[i][(j + 1) % segs]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        o = _obj(f"{ch.name}_{name}{k}", bm, m, ch.N["head_c"], loc=tuple(c), smooth=True, coll=ch.coll)
        o.rotation_mode = "XYZ"
        o.rotation_euler = Matrix((tx, nc, tz)).transposed().to_euler()
        me = o.data
        nrm = sum((pp.normal for pp in me.polygons), Vector((0, 0, 0)))
        if nrm.y < 0:        # 本地 Y＝向外法線；面要向外
            for pp in me.polygons:
                pp.flip()
        o.color = (1, 1, 1, alpha * rnd.uniform(0.85, 1.0))
        o.visible_shadow = False
        show_at(o, f + rnd.randint(0, 2), s=(sx, sy, sz), pop=False)
        out.append(o)
    return out


def smoke_wisps(ch, f0, f1, spots=((0.22, 0.24), (-0.27, 0.1), (0.3, -0.06)), seed=41, heavy=False):
    """面上幾條細煙絲（燒焦後仲冒緊）：由面頰、額頭邊升起，好幼、半透明、慢慢彎。要喺 finish_mascot 之後叫。"""
    out = []
    for k, (x, z) in enumerate(spots):
        p, n = head_surf(x, z, 0.02)
        e = empty(f"{ch.name}_wisp{k}_{seed}", ch.N["head_c"], tuple(p))
        pth = world_path(e, f0, f1, step=2)
        # 密啲出、細粒、淡：一嚿嚿疊埋變成一條幼煙絲（唔係一粒粒波）
        out += FX.smoke_stream(pth, f0 + 3 * k, f1, every=2, life=30, rise=0.42 if heavy else 0.32,
                               size=0.011 if heavy else 0.009, grow=1.3, drift=(0.1 * (1 if x > 0 else -1), 0.0),
                               seed=seed + k, mat=FX.m_smoke(), peak=0.5 if heavy else 0.4, h0=0.0)
    return out


def singe_brows(ch, f):
    """眉毛燒焦：縮短、捲起，眉頭冒少少煙。"""
    for side in ("L", "R"):
        b = ch.L["brow" + side]
        key(b, "scale", f - 1, [1, 1, 1], "CONSTANT")
        key(b, "scale", f, [0.55, 1.0, 1.6], "BACK", "EASE_OUT")
        key(b, "scale", f + 4, [0.6, 1.0, 1.25])


def hair_spikes(ch, f, big=False, name="spike"):
    """頭髮豎起：頭頂一撮撮尖角彈出（big＝成頭豎晒）。"""
    m = M._mat("hair", M.COL["hair"], 0.55, spec=0.35)
    out = []
    n = 11 if big else 6
    a, b, c = M.HEAD_R
    for k in range(n):
        phi = 2 * math.pi * k / n + 0.3
        th = R(28 if k % 2 else 44) if big else R(22 + 10 * (k % 2))
        x, y, z = a * math.sin(th) * math.sin(phi), -b * math.sin(th) * math.cos(phi), c * math.cos(th)
        nn = Vector((x / a ** 2, y / b ** 2, z / c ** 2)).normalized()
        base = Vector((x, y, z)) + nn * 0.09
        L = (0.24 if big else 0.15) * (1.0 if k % 2 else 0.8)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.055 if big else 0.045, radius2=0.004, depth=L)
        for v in bm.verts:
            v.co.z += L / 2
        q = nn.to_track_quat("Z", "Y")
        o = _obj(f"{ch.name}_{name}{k}", bm, m, ch.N["head_c"], tuple(base), coll=ch.coll)
        o.rotation_mode = "QUATERNION"
        o.rotation_quaternion = q
        show_at(o, f + k % 3)
        # 之後輕微抖（相位錯開）
        for t in range(f + 8, f + 400, 9):
            s = 1.0 + 0.06 * math.sin(t * 0.7 + k)
            key(o, "scale", t, [1, 1, s])
        out.append(o)
    return out


def torn_hem(ch, f):
    """實驗袍下襬燒爛：一圈深灰鋸齒。"""
    m = mat("charred", "#3F3A36", rough=1.0)
    bm = bmesh.new()
    rr, z0, nseg = 0.352, -0.315, 40
    a0 = 0.5
    prev = None
    for i in range(nseg + 1):
        ph = a0 + (2 * math.pi - 2 * a0) * i / nseg
        x, y = rr * math.sin(ph), -rr * math.cos(ph) * 0.88
        drop = 0.075 if i % 2 else 0.01
        v_top = bm.verts.new((x, y, z0))
        v_bot = bm.verts.new((x * 1.03, y * 1.03, z0 - drop))
        if prev:
            bm.faces.new((prev[0], v_top, v_bot, prev[1]))
        prev = (v_top, v_bot)
    o = _obj(f"{ch.name}_torn", bm, m, ch.N["skirt"], smooth=False, coll=ch.coll, solid=0.01)
    show_at(o, f, pop=False)
    return o


def char_skin(f, dark=True, blend=2):
    """成個人熏黑：皮膚轉煙灰色（唔係全黑——保持認得出，深色交俾熏黑貼片做重點）。"""
    for nm, normal, black in (("msc_skin", M.COL["skin"], "#968B84"), ("msc_skin_dark", M.COL["skin_dark"], "#7E746E")):
        m = bpy.data.materials.get(nm)
        if m is None:
            continue
        key_color(m, f - blend, normal if dark else black)
        key_color(m, f, black if dark else normal)


def coat_dirty(f, col="#A9A196", blend=2, back=None):
    m = bpy.data.materials.get("msc_coat")
    key_color(m, f - blend, M.COL["coat"] if back is None else back)
    key_color(m, f, col)


def bandage_head(ch, f, name="band"):
    m = mat("bandage", "#F7F4EC", rough=0.9)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.1, major_segments=36, minor_segments=8)
    o = bpy.context.active_object
    o.name = f"{ch.name}_{name}"
    H.link(o, m, smooth=True)
    o.parent = ch.N["head_c"]
    o.location = (0, 0.02, 0.17)
    o.rotation_euler = (R(-12), R(8), 0)
    sc = (0.43, 0.405, 0.42)
    show_at(o, f, sc, pop=False)
    # 後面個結（兩條尾）
    k1 = ell(f"{ch.name}_{name}_knot", (0.05, 0.05, 0.05), m, o, (0.0, 0.98, 0.0), coll=ch.coll)
    k1.scale = (1 / 0.43 * 1.0, 1 / 0.405, 1 / 0.42)
    for s_ in (-1, 1):
        t = ell(f"{ch.name}_{name}_tail{s_}", (0.03, 0.025, 0.1), m, o, (s_ * 0.08, 1.05, -0.2), rot=(R(20), R(s_ * 25), 0),
                coll=ch.coll)
        t.scale = (1 / 0.43, 1 / 0.405, 1 / 0.42)
    return o


def plaster(ch, f, x=-0.24, z=-0.09, name="plaster"):
    """面上紗布墊＋交叉膠布（白色紗布，遠睇都知係受咗傷）。"""
    m = mat("plaster", "#EBC9A0", rough=0.8)
    mg = mat("gauze", "#FBFAF5", rough=0.95)
    p, n = head_surf(x, z, 0.006)
    b = empty(f"{ch.name}_{name}_base", ch.N["head_c"], tuple(p))
    b.rotation_mode = "QUATERNION"
    b.rotation_quaternion = n.to_track_quat("-Y", "Z")
    out = []
    pad = box(f"{ch.name}_{name}_pad", (0.05, 0.006, 0.042), mg, b, coll=ch.coll, bevel=0.008)
    show_at(pad, f, pop=False)
    out.append(pad)
    for k, a in enumerate((35, -35)):
        o = box(f"{ch.name}_{name}{k}", (0.08, 0.004, 0.016), m, b, (0, -0.004, 0), rot=(0, R(a), 0), coll=ch.coll)
        show_at(o, f, pop=False)
        out.append(o)
    return out


def chin_wrap(ch, f, name="chinwrap"):
    """牙痛式繃帶：由下巴兜上兩邊面頰（喺耳仔前面），頂部收入頭盔；一邊面頰打個蝴蝶結。
    戴住頭盔都一眼見到「上一級受過傷」。"""
    m = mat("bandage", "#F7F4EC", rough=0.9)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.12, major_segments=40, minor_segments=8)
    o = bpy.context.active_object
    o.name = f"{ch.name}_{name}"
    H.link(o, m, smooth=True)
    o.parent = ch.N["head_c"]
    o.location = (0, -0.12, 0.0)
    o.rotation_euler = (R(90), 0, 0)
    sc = (0.4, 0.37, 0.55)
    show_at(o, f, sc, pop=False)
    # 蝴蝶結（角色左面頰，兩隻耳＋兩條尾）
    k = empty(f"{ch.name}_{name}_bow", ch.N["head_c"], (0.415, -0.12, 0.03))
    ell(f"{ch.name}_{name}_knot", (0.03, 0.03, 0.032), m, k, coll=ch.coll)
    for s_ in (-1, 1):
        ell(f"{ch.name}_{name}_ear{s_}", (0.022, 0.02, 0.06), m, k, (0.02, -0.01, s_ * 0.05),
            rot=(0, R(s_ * 40), 0), coll=ch.coll)
        ell(f"{ch.name}_{name}_tail{s_}", (0.018, 0.014, 0.055), m, k, (0.03, -0.01 + 0.02 * s_, -0.07),
            rot=(R(s_ * 15), R(-20), 0), coll=ch.coll)
    show_at(k, f, pop=False)
    # 蝴蝶結輕輕擺
    for t in range(f + 4, f + 420, 10):
        key(k, "rotation_euler", t, [R(8 * math.sin(t * 0.21)), 0, R(6 * math.sin(t * 0.17 + 1))])
    return o


def limb_bandage(ch, f, node="foreR", z=-0.09, r=0.078, name="lband"):
    m = mat("bandage", "#F7F4EC", rough=0.9)
    o = cyl(f"{ch.name}_{name}", r, 0.11, m, ch.N[node], (0, 0, z), coll=ch.coll)
    show_at(o, f, pop=False)
    return o


def helmet(ch, f, name="helmet", lift=0.13, tilt=(-6, 7)):
    """黃色地盤頭盔（戴高少少、歪少少，似撞過；戴住時收細前額嗰撮頭髮，免得穿出嚟）。"""
    m = mat("helmet", "#FFC21A", rough=0.35)
    m2 = mat("helmet_rim", "#E5A200", rough=0.4)
    root = empty(f"{ch.name}_{name}", ch.N["head_c"], (0, 0.0, lift))
    root.rotation_euler = (R(tilt[0]), R(tilt[1]), 0)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    for v in [v for v in bm.verts if v.co.z < -0.02]:
        bm.verts.remove(v)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.47, v.co.y * 0.49, v.co.z * 0.44))
    dome = _obj(f"{ch.name}_{name}_dome", bm, m, root, coll=ch.coll, solid=0.02)
    brim = cyl(f"{ch.name}_{name}_brim", 0.5, 0.03, m2, root, (0, -0.04, 0.0), coll=ch.coll, seg=32)
    brim.scale = (1.0, 1.08, 1.0)
    show_at(root, f, pop=False)
    q = ch.L["hair"]
    key(q, "scale", f - 1, [1, 1, 1], "CONSTANT")
    key(q, "scale", f, [0.2, 0.2, 0.2], "CONSTANT")
    return root


def wet_drips(ch, f0, f1, seed=5, every=5):
    """濕身：衫腳、手、頭盔邊一滴滴水跌落地。"""
    rnd = random.Random(seed)
    m = FX.m_spray()
    me = FX.mesh_teardrop()
    srcs = ["handL", "handR", "skirt", "head_c"]
    paths = {s: world_path(ch.L.get(s) or ch.N[s], f0, f1, step=2) for s in srcs}
    out = []
    f = f0
    i = 0
    while f < f1 - 4:
        s = rnd.choice(srcs)
        off = {"handL": (0, 0, -0.08), "handR": (0, 0, -0.08), "skirt": (rnd.uniform(-0.3, 0.3), rnd.uniform(-0.2, 0.2), -0.33),
               "head_c": (rnd.uniform(-0.45, 0.45), rnd.uniform(-0.45, 0.1), 0.05)}[s]
        p0 = paths[s](f) + Vector(off)
        o = FX._obj(f"drip_{seed}_{i}", me, m)
        o.rotation_euler = (math.pi, 0, 0)
        fall = max(4, int(math.sqrt(max(0.05, p0.z - 1.0) / 4.9) * 24))
        FX.loc_key(o, f, p0)
        FX.loc_key(o, f + fall, (p0.x, p0.y, 1.01), "LINEAR")
        key(o, "location", f, [None, None, p0.z], "QUAD", "EASE_IN")
        FX.scale_key(o, f - 1, 0, "CONSTANT")
        FX.scale_key(o, f, (0.012, 0.012, 0.02))
        FX.scale_key(o, f + fall, (0.014, 0.014, 0.03), "CONSTANT")
        FX.scale_key(o, f + fall + 1, 0, "CONSTANT")
        out.append(o)
        i += 1
        f += rnd.randint(every - 2, every + 2)
    return out


def music_notes(ch, f0, f1, every=14):
    """吹口哨：頭邊飄出橙色音符（符號，唔係字）。"""
    m = mat("note", "#F28900", rough=0.4, emit="#F28900", strength=0.6)
    out = []
    k = 0
    for f in range(f0, f1 - 10, every):
        r = empty(f"{ch.name}_note{k}", ch.N["head_c"], (0.3, -0.25, -0.1))
        ell(f"{ch.name}_note{k}_h", (0.045, 0.02, 0.034), m, r, (0, 0, 0), rot=(0, R(-25), 0), coll=ch.coll)
        tube(f"{ch.name}_note{k}_s", [(0.04, 0, 0.0), (0.04, 0, 0.16)], 0.009, m, r, coll=ch.coll)
        tube(f"{ch.name}_note{k}_f", [(0.04, 0, 0.16), (0.09, 0, 0.11)], 0.009, m, r, coll=ch.coll)
        sd = 1 if k % 2 else -1
        x0 = 0.3 if k % 2 else -0.32
        key(r, "location", f, [x0, -0.25, -0.05])
        key(r, "location", f + 22, [x0 + sd * 0.12, -0.3, 0.32])
        key(r, "rotation_euler", f, [0, R(-15 * sd), 0])
        key(r, "rotation_euler", f + 22, [0, R(15 * sd), 0])
        key(r, "scale", f - 1, [0, 0, 0], "CONSTANT")
        key(r, "scale", f, [0.3] * 3, "BACK", "EASE_OUT")
        key(r, "scale", f + 5, [1] * 3)
        key(r, "scale", f + 17, [1] * 3)
        key(r, "scale", f + 22, [0, 0, 0])
        out.append(r)
        k += 1
    return out


def dizzy_stars(ch, f0, f1, n=3, z=0.62):
    """頭頂打圈嘅星星。"""
    m = M._mat("star", M.COL["star"], 0.3, emit=1.6)
    ring = empty(f"{ch.name}_starring", ch.N["head_c"], (0, 0, z))
    for k in range(n):
        a = 2 * math.pi * k / n
        bm = bmesh.new()
        M._badge(bm, M._star2d(0.075, 0.032, 5), 0.025)
        _obj(f"{ch.name}_dstar{k}", bm, m, ring, (0.36 * math.cos(a), 0.3 * math.sin(a), 0.04 * math.sin(2 * a)),
             rot=(R(90), 0, 0), smooth=False, coll=ch.coll)
    show_at(ring, f0)
    for f in range(f0, f1 + 1, 3):
        key(ring, "rotation_euler", f, [0, 0, (f - f0) * 0.26], "LINEAR")
    key(ring, "scale", f1 - 4, [1, 1, 1])
    key(ring, "scale", f1, [0, 0, 0])
    return ring


def puff_from(path, f, n=5, seed=1, size=0.08, rise=0.5, dark=True, drift=(0.0, -0.2)):
    """一啖煙（咳／爆／冒煙）。path 係 Vector 或者 path(f)。"""
    p = path(f) if callable(path) else Vector(path)
    return FX.smoke_stream(lambda ff: p, f, f + 2 * n, every=2, life=26, rise=rise, size=size, grow=2.2, drift=drift,
                           seed=seed, mat=FX.m_dark_smoke() if dark else FX.m_smoke(), peak=0.95, h0=0.0)


def mouth_stretch(ch, f, f_end, sz=(1.25, 1.0, 2.6)):
    """下巴跌：嘴拉長（生命層嘴巴 scale，唔撞表情 key）。"""
    m = ch.L["mouth"]
    key(m, "scale", f - 1, [1, 1, 1])
    key(m, "scale", f + 3, list(sz), "BACK", "EASE_OUT")
    key(m, "scale", f_end - 4, list(sz))
    key(m, "scale", f_end, [1, 1, 1])


def head_stretch(ch, f, f_end, s=(0.94, 0.94, 1.16)):
    h = ch.L["head"]
    key(h, "scale", f - 1, [1, 1, 1])
    key(h, "scale", f + 3, list(s), "BACK", "EASE_OUT")
    key(h, "scale", f_end - 4, list(s))
    key(h, "scale", f_end, [1, 1, 1])


# ================================================================ ② 道具

def make_remote(name="remote"):
    root = empty(name)
    box(name + "_body", (0.05, 0.03, 0.085), mat("remote", "#2B2F36", 0.5), root, bevel=0.01)
    btn = cyl(name + "_btn", 0.034, 0.03, mat("red_btn", "#E53935", 0.3, emit="#E53935", strength=0.5), root,
              (0, -0.035, 0.03), rot=(R(90), 0, 0))
    tube(name + "_ant", [(0.03, 0, 0.08), (0.05, 0, 0.22)], 0.006, mat("ant", "#9AA3AD", 0.4), root)
    ell(name + "_tip", (0.014, 0.014, 0.014), mat("red_btn", "#E53935"), root, (0.05, 0, 0.22))
    return root, btn


def make_sandbags(name, loc, n=5, rows=3, yaw=0):
    root = empty(name, loc=loc)
    root.rotation_euler = (0, 0, R(yaw))
    m = mat("sandbag", "#C9B27C", 0.95)
    m2 = mat("sandbag2", "#B59C68", 0.95)
    rnd = random.Random(4)
    for r_ in range(rows):
        for k in range(n - (r_ % 2)):
            x = (k - (n - 1 - r_ % 2) / 2) * 0.5
            ell(f"{name}_{r_}_{k}", (0.27, 0.17, 0.11), m if (k + r_) % 2 else m2, root,
                (x + rnd.uniform(-0.02, 0.02), rnd.uniform(-0.02, 0.02), 0.11 + r_ * 0.19),
                rot=(0, 0, R(rnd.uniform(-6, 6))))
    return root


def make_calculator(name="calc"):
    root = empty(name)
    box(name + "_body", (0.085, 0.018, 0.12), mat("calc", "#EDE6D6", 0.6), root, bevel=0.01)
    scr = box(name + "_scr", (0.065, 0.004, 0.028), mat("calc_scr", "#BFD8A8", 0.4, emit="#BFD8A8", strength=0.4),
              root, (0, -0.018, 0.075))
    mb = mat("calc_btn", "#3C4656", 0.5)
    mo = mat("calc_btn_o", "#F28900", 0.5)
    for i in range(4):
        for j in range(4):
            box(f"{name}_b{i}{j}", (0.013, 0.006, 0.011), mo if j == 3 else mb, root,
                (-0.048 + j * 0.032, -0.02, 0.025 - i * 0.03))
    return root, scr


def make_fish(name, scale=1.0, col="#8FB3C9"):
    root = empty(name)
    m = mat("fish_" + col, col, 0.35, metallic=0.3)
    body = ell(name + "_body", (0.15 * scale, 0.045 * scale, 0.075 * scale), m, root)
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((-0.13 * scale, 0, 0), (-0.25 * scale, 0, 0.08 * scale), (-0.25 * scale, 0, -0.08 * scale))]
    bm.faces.new(vs)
    _obj(name + "_tail", bm, m, root, smooth=False, solid=0.012 * scale)
    me = mat("fish_eye", "#111111", 0.3)
    for s_ in (-1, 1):
        ell(f"{name}_eye{s_}", (0.016 * scale,) * 3, mat("fish_eyew", "#FFFFFF", 0.3), root, (0.1 * scale, s_ * 0.035 * scale, 0.025 * scale))
        ell(f"{name}_pup{s_}", (0.009 * scale,) * 3, me, root, (0.112 * scale, s_ * 0.047 * scale, 0.027 * scale))
    return root


def make_shoe(name):
    root = empty(name)
    m = mat("oldshoe", "#6B4A2E", 0.8)
    ell(name + "_sole", (0.08, 0.15, 0.04), m, root, (0, -0.02, 0.03))
    cyl(name + "_shaft", 0.07, 0.16, m, root, (0, 0.06, 0.1))
    tube(name + "_lace", [(-0.04, -0.06, 0.08), (0.04, -0.03, 0.09)], 0.006, mat("lace", "#EDE6D6"), root)
    return root


def make_potassium(name="k_chunk", size=0.15):
    """更大嚿、顏色略帶紫嘅金屬（暗示 potassium；冇字）。"""
    o = FX.make_sodium(name, size=size, kind="chunk", seed=12)
    m = H.mat("potassium", "#B9AEDC", rough=0.22, metallic=0.8, emit="#8C7BC8", strength=0.08)
    o.data.materials.clear()
    o.data.materials.append(m)
    o["whatif_hazard"] = "potassium"
    return o


def glints(parent, f0, f1, n=3, r=0.2, name="glint"):
    m = M._mat("star", M.COL["star"], 0.3, emit=1.6)
    out = []
    for k in range(n):
        bm = bmesh.new()
        M._badge(bm, M._star2d(0.06, 0.012, 4), 0.006)
        a = 2 * math.pi * k / n + 0.5
        o = _obj(f"{name}{k}", bm, m, parent, (r * math.cos(a), -0.05, r * math.sin(a)), rot=(R(90), 0, 0),
                 smooth=False)
        ph = k * 7
        key(o, "scale", 0, [0, 0, 0], "CONSTANT")
        key(o, "scale", f0 - 1, [0, 0, 0])
        for t in range(f0 + ph, f1, 20):
            key(o, "scale", t, [0.1] * 3)
            key(o, "scale", t + 5, [1] * 3)
            key(o, "scale", t + 12, [0.1] * 3)
        out.append(o)
    return out


# ================================================================ ③ 路人／環境

def make_uncle(name, loc, yaw=180):
    """釣魚阿伯：細頭、瘦高身、草帽、鬚、坐矮櫈拎魚竿（大人比例，同 mascot 大頭公仔明顯唔同）。"""
    root = empty(name, loc=loc)
    root.rotation_euler = (0, 0, R(yaw))
    m_st = mat("stool", "#C0392B", 0.6)
    cyl(name + "_seat", 0.17, 0.05, m_st, root, (0, 0, 0.4))
    for k in range(3):
        a = 2 * math.pi * k / 3
        tube(f"{name}_leg{k}", [(0.12 * math.cos(a), 0.12 * math.sin(a), 0), (0.05 * math.cos(a), 0.05 * math.sin(a), 0.4)],
             0.016, m_st, root)
    body = empty(name + "_body", root, (0, 0, 0.43))
    m_v = mat("uncle_vest", "#6E7F4C", 0.85)
    m_sh = mat("uncle_shirt", "#E8E2D2", 0.85)
    m_pt = mat("uncle_pants", "#8A7A5C", 0.9)
    m_sk = mat("uncle_skin", "#C98E64", 0.8)
    ell(name + "_hip", (0.15, 0.13, 0.08), m_pt, body, (0, 0, 0.03))
    cyl(name + "_torso", 0.135, 0.46, m_v, body, (0, 0.02, 0.26), r2=0.15)
    for s_ in (-1, 1):
        tube(f"{name}_thigh{s_}", [(s_ * 0.075, 0.0, 0.03), (s_ * 0.085, -0.3, 0.06)], 0.055, m_pt, body)
        tube(f"{name}_shin{s_}", [(s_ * 0.085, -0.3, 0.06), (s_ * 0.09, -0.33, -0.36)], 0.04, m_sk, body)
        ell(f"{name}_foot{s_}", (0.05, 0.09, 0.035), mat("uncle_shoe", "#2B2B2B"), body, (s_ * 0.09, -0.37, -0.4))
        tube(f"{name}_arm{s_}", [(s_ * 0.15, 0.02, 0.44), (s_ * 0.13, -0.14, 0.28), (s_ * 0.03, -0.3, 0.3)], 0.04, m_sh, body)
        ell(f"{name}_hand{s_}", (0.035,) * 3, m_sk, body, (s_ * 0.03, -0.31, 0.3))
    head = empty(name + "_head", body, (0, 0.01, 0.52))
    M.mark_head(head, name, (0.11, 0.105, 0.125), (0, 0, 0.13),
                [(0, -0.1, 0.085), (0, -0.11, 0.12), (0, -0.1, 0.16), (0, -0.08, 0.03)])
    ell(name + "_neck", (0.05, 0.05, 0.06), m_sk, head, (0, 0, 0.0))
    ell(name + "_face", (0.11, 0.105, 0.125), m_sk, head, (0, 0, 0.13))
    ell(name + "_nose", (0.025, 0.03, 0.03), mat("uncle_nose", "#B77A52"), head, (0, -0.11, 0.12))
    ell(name + "_mous", (0.065, 0.025, 0.018), mat("uncle_hair", "#9A9590", 0.9), head, (0, -0.1, 0.085))
    for s_ in (-1, 1):
        ell(f"{name}_eye{s_}", (0.011, 0.008, 0.008), mat("uncle_eye", "#1A1A1A"), head, (s_ * 0.042, -0.1, 0.16))
    hat = empty(name + "_hat", head, (0, 0, 0.22))
    m_h = mat("straw", "#E3C46C", 0.9)
    cyl(name + "_brim", 0.27, 0.018, m_h, hat, (0, 0, 0), seg=28)
    cyl(name + "_crown", 0.12, 0.11, m_h, hat, (0, 0, 0.05), r2=0.1, seg=20)
    cyl(name + "_hband", 0.122, 0.03, mat("hatband", "#B03A2E"), hat, (0, 0, 0.015), seg=20)
    rod = empty(name + "_rod", body, (0, -0.31, 0.3))
    m_r = mat("rod", "#5B4636", 0.5)
    tube(name + "_rodm", [(0, 0.1, -0.05), (0, -1.6, 1.15)], 0.014, m_r, rod, taper=0.6)
    tube(name + "_line", [(0, -1.6, 1.15), (0, -1.62, -1.8)], 0.0035, mat("line", "#E8E8E8", 0.3), rod)
    return dict(root=root, body=body, head=head, hat=hat, rod=rod)


def uncle_idle(u, f0, f1, seed=1):
    """阿伯常駐小動作：呼吸、竿尖輕輕抖、頭偶爾轉。"""
    rnd = random.Random(seed)
    for f in range(f0, f1 + 1, 6):
        t = f / 24
        key(u["body"], "rotation_euler", f, [R(2 * math.sin(t * 1.3 + seed)), 0, R(1.5 * math.sin(t * 0.7))])
        key(u["rod"], "rotation_euler", f, [R(2.5 * math.sin(t * 2.1 + seed)), 0, 0])


def uncle_head_keys(u, ks):
    """ks＝[(格, 轉頭度數, 低頭度數)]。"""
    for f, yaw, pitch in ks:
        key(u["head"], "rotation_euler", f, [R(pitch), 0, R(yaw)])


def uncle_startle(u, f, hat_fly=None):
    """嚇到彈起（坐住彈）；hat_fly＝(終點本地座標, 飛幾多格) 草帽飛走。"""
    b = u["body"]
    z0 = 0.43
    key(b, "location", f - 1, [0, 0, z0])
    key(b, "location", f + 3, [0, 0.05, z0 + 0.22], "BEZIER", "EASE_OUT")
    key(b, "location", f + 9, [0, 0.02, z0 - 0.03])
    key(b, "location", f + 13, [0, 0, z0])
    key(u["head"], "scale", f - 1, [1, 1, 1])
    key(u["head"], "scale", f + 3, [0.9, 0.9, 1.2], "BACK", "EASE_OUT")
    key(u["head"], "scale", f + 10, [1, 1, 1])
    if hat_fly:
        tgt, n = hat_fly
        h = u["hat"]
        key(h, "location", f, [0, 0, 0.22])
        mid = Vector(tgt) * 0.5 + Vector((0, 0, 0.9))
        key(h, "location", f + n // 2, list(mid), "BEZIER", "EASE_OUT")
        key(h, "location", f + n, list(tgt), "BEZIER", "EASE_IN")
        for k in range(0, n + 1, 3):
            key(h, "rotation_euler", f + k, [R(25 * math.sin(k * 0.5)), R(15 * math.cos(k * 0.4)), R(k * 22)])


def uncle_scoot(u, f, dx, dur=20, hop=0.08):
    """阿伯抱住櫈縮遠啲（彈彈下）。"""
    r = u["root"]
    p0 = Vector(r.location)
    key(r, "location", f, list(p0))
    n = 3
    for k in range(1, n + 1):
        t = f + dur * k // n
        p = p0 + Vector((dx * k / n, 0, 0))
        key(r, "location", t - dur // (2 * n), list(p0 + Vector((dx * (k - 0.5) / n, 0, hop))))
        key(r, "location", t, list(p), "BEZIER", "EASE_OUT")


def make_gull(name, loc, yaw=0):
    """海鷗：白身灰翼黃嘴，前面向本地 +X。"""
    root = empty(name, loc=loc)
    root.rotation_euler = (0, 0, R(yaw))
    root.scale = (1.4, 1.4, 1.4)
    w = mat("gull_w", "#F7F7F4", 0.7)
    g = mat("gull_g", "#9AA3AD", 0.7)
    y = mat("gull_y", "#F2B233", 0.5)
    ell(name + "_body", (0.15, 0.065, 0.07), w, root, (0, 0, 0.13), rot=(0, R(-10), 0))
    ell(name + "_tail", (0.08, 0.05, 0.02), g, root, (-0.16, 0, 0.15), rot=(0, R(-15), 0))
    neck = empty(name + "_neck", root, (0.1, 0, 0.18))
    ell(name + "_head", (0.055, 0.05, 0.05), w, neck, (0.03, 0, 0.05))
    cyl(name + "_beak", 0.016, 0.07, y, neck, (0.1, 0, 0.045), rot=(0, R(90), 0), r2=0.004)
    for s_ in (-1, 1):
        ell(f"{name}_eye{s_}", (0.009,) * 3, mat("gull_eye", "#111111"), neck, (0.06, s_ * 0.04, 0.065))
        tube(f"{name}_leg{s_}", [(0, s_ * 0.03, 0.08), (0.01, s_ * 0.03, 0.0)], 0.007, y, root)
    wings = []
    for s_ in (-1, 1):
        wp = empty(f"{name}_wing{s_}", root, (0.0, s_ * 0.05, 0.17))
        ell(f"{name}_wingm{s_}", (0.11, 0.17, 0.012), g, wp, (-0.02, s_ * 0.15, 0), rot=(0, 0, R(s_ * 8)))
        wings.append((wp, s_))
    return dict(root=root, neck=neck, wings=wings)


def gull_fold(gl, f):
    for wp, s_ in gl["wings"]:
        key(wp, "rotation_euler", f, [R(s_ * 70), 0, R(s_ * -10)])


def gull_flap(gl, f0, f1, period=6, amp=55, seed=0):
    for wp, s_ in gl["wings"]:
        for f in range(f0, f1 + 1, max(1, period // 2)):
            up = ((f - f0) // max(1, period // 2)) % 2 == 0
            key(wp, "rotation_euler", f, [R(s_ * (-amp if up else amp * 0.6)), 0, 0])


def gull_fly(gl, keys, flap=True):
    """keys＝[(格, (x,y,z), yaw)]，每段 ease；飛緊就拍翼。"""
    r = gl["root"]
    for f, p, yaw in keys:
        key(r, "location", f, list(p), "BEZIER", "EASE_IN_OUT")
        if yaw is not None:
            key(r, "rotation_euler", f, [0, 0, R(yaw)])
    if flap:
        gull_flap(gl, keys[0][0], keys[-1][0])
        gull_fold(gl, keys[-1][0] + 2)


def gull_judge(gl, f0, f1):
    """側頭睇（judging）。"""
    n = gl["neck"]
    t = f0
    k = 0
    while t < f1:
        key(n, "rotation_euler", t, [R(25 if k % 2 == 0 else -18), 0, R(10 if k % 2 == 0 else -6)])
        t += 14 + (k % 3) * 4
        k += 1


def feathers(center, f, n=7, seed=3, spread=0.6):
    """嚇到甩毛：白毛四散、慢慢搖落。"""
    rnd = random.Random(seed)
    m = mat("feather", "#F4F4F0", 0.8)
    out = []
    c = Vector(center)
    for k in range(n):
        o = ell(f"feather_{seed}_{k}", (0.05, 0.016, 0.004), m, None, tuple(c))
        a = rnd.uniform(0, 2 * math.pi)
        v = Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(0.3, 1.0) * spread
        top = c + v * 0.6 + Vector((0, 0, rnd.uniform(0.3, 0.6)))
        key(o, "location", f, list(c))
        key(o, "location", f + 6, list(top), "BEZIER", "EASE_OUT")
        L = rnd.randint(40, 60)
        for t in range(10, L, 6):
            u = (t - 6) / (L - 6)
            p = top + v * 0.4 * u + Vector((0.12 * math.sin(t * 0.35 + k), 0, -1.0 * u))
            key(o, "location", f + t, list(p))
            key(o, "rotation_euler", f + t, [R(35 * math.sin(t * 0.3 + k)), R(20 * math.cos(t * 0.25)), R(t * 9)])
        show_at(o, f, pop=False)
        hide_at(o, f + L)
        out.append(o)
    return out


def jump_fish(name, p0, p1, f, h=0.8, n=18, scale=1.0, col="#8FB3C9"):
    """魚彈出水面再插返落水。"""
    fi = make_fish(name, scale, col)
    P0, P1 = Vector(p0), Vector(p1)
    yaw = math.atan2(P1.y - P0.y, P1.x - P0.x)
    for k in range(0, n + 1, 2):
        t = k / n
        p = P0.lerp(P1, t) + Vector((0, 0, 4 * h * t * (1 - t)))
        key(fi, "location", f + k, list(p))
        key(fi, "rotation_euler", f + k, [R(15 * math.sin(k)), R(-60 + 120 * t), yaw])
    show_at(fi, f, pop=False)
    hide_at(fi, f + n + 1)
    return fi


def make_photographer(name, loc, yaw=0, scale=1.0):
    """遠處影相路人（細細個、幾何、冇樣），閃光燈一閃一閃。"""
    root = empty(name, loc=loc)
    root.rotation_euler = (0, 0, R(yaw))
    root.scale = (scale,) * 3
    cyl(name + "_legs", 0.08, 0.8, mat("ph_pants", "#3B4A5E"), root, (0, 0, 0.4))
    cyl(name + "_body", 0.13, 0.6, mat("ph_shirt", "#D98C5F"), root, (0, 0, 1.1), r2=0.11)
    ell(name + "_head", (0.11, 0.11, 0.12), mat("ph_skin", "#D8A47F"), root, (0, 0, 1.55))
    ell(name + "_cap", (0.12, 0.12, 0.06), mat("ph_cap", "#2F6FB5"), root, (0, 0, 1.63))
    box(name + "_cam", (0.07, 0.05, 0.05), mat("ph_cam", "#1E1E1E"), root, (0, -0.15, 1.52))
    fl = ell(name + "_flash", (0.12,) * 3, mat("ph_flash", "#FFFFFF", emit="#FFFFFF", strength=25), root, (0, -0.22, 1.56))
    fl.scale = (0, 0, 0)
    return root, fl


def flash_at(fl, frames, s=1.0):
    key(fl, "scale", 0, [0, 0, 0], "CONSTANT")
    for f in frames:
        key(fl, "scale", f - 1, [0, 0, 0], "CONSTANT")
        key(fl, "scale", f, [s * 1.4] * 3, "CONSTANT")
        key(fl, "scale", f + 1, [s * 0.7] * 3, "CONSTANT")
        key(fl, "scale", f + 2, [0, 0, 0], "CONSTANT")


def rock(obj, f, amp=8.0, dur=60, axis=0, base=None):
    """船俾浪拋：阻尼搖擺（左搖右擺慢慢停）。"""
    b = list(base if base is not None else obj.rotation_euler)
    key(obj, "rotation_euler", f - 1, b)
    for k in range(2, dur + 1, 3):
        a = amp * math.exp(-k / (dur * 0.45)) * math.sin(k * 0.32)
        v = list(b)
        v[axis] = b[axis] + R(a)
        v[1 - axis] = b[1 - axis] + R(a * 0.35 * math.cos(k * 0.27))
        key(obj, "rotation_euler", f + k, v)
    key(obj, "rotation_euler", f + dur + 3, b)


def bob(obj, f0, f1, amp=0.06, per=60, seed=0):
    """浮喺水面上下輕輕浮（相位隨機、唔係完美循環）。"""
    z0 = obj.location.z
    for f in range(f0, f1 + 1, 6):
        t = f / per
        key(obj, "location", f, [None, None, z0 + amp * math.sin(2 * math.pi * t + seed) + amp * 0.3 * math.sin(5.1 * t + seed)])


# ================================================================ ④ 新動作（mascot）

def look_around(ch, s, n=3, step=7, expr_=True, crouch=0.03, left_low=False):
    """鬼祟四圍望：頭快速擰左擰右（snap），眼珠跟。left_low：左手（揸住鉗）擺低擺開，唔舉到塊面（2026-11-27）。"""
    aL, fL = ((10, 38, 0), (35, 0)) if left_low else ((30, 14, 0), (100, 0))
    if expr_:
        expr(ch, s, "mischievous", blend=2)
    t = s
    for k in range(n):
        d = 1 if k % 2 == 0 else -1
        pose(ch, t + 2, head=(-4, 0, d * 42), neck=(0, 0, d * 10), spine=(6, 0, d * 6), hips_loc=(0, 0, -crouch),
             shL=(0, 0, 0.03), shR=(0, 0, 0.03), armL=aL, armR=(30, 14, 0), foreL=fL, foreR=(100, 0))
        expr(ch, t, "mischievous", blend=1, look=(d * 0.02, 0.0))
        pose(ch, t + step, head=(-4, 0, d * 38), neck=(0, 0, d * 9), spine=(6, 0, d * 5), hips_loc=(0, 0, -crouch),
             shL=(0, 0, 0.03), shR=(0, 0, 0.03), armL=aL, armR=(30, 14, 0), foreL=fL, foreR=(100, 0))
        t += step + 2
    return t


WHISTLE = dict(eyes="closed", browL=(0.035, 8), browR=(0.035, 8), mouth="O", mouth_size=0.5, blush=0.8)


def whistle_innocent(ch, s, dur, hands_back=True, look_side=1):
    """扮冇事吹口哨：手放背後、眼瞇埋、嘴撅起、身左右擺（跟節拍）、頭側吓側吓、腳尖點地。"""
    expr(ch, s, WHISTLE, blend=3)
    base = dict(reachL=(0.11, 0.2, -0.24), reachR=(-0.11, 0.2, -0.24), poleL=(0.5, 0.6, -0.2), poleR=(-0.5, 0.6, -0.2),
                spine=(-4, 0, 0), head=(-8, 0, 0))
    pose(ch, s + 6, **base)
    t = s + 6
    k = 0
    while t + 10 < s + dur:
        d = 1 if k % 2 == 0 else -1
        kw = dict(base)
        kw.update(spine=(-4, d * 5, d * 3), head=(-10, d * 10, d * 6 + look_side * 4), hips_loc=(d * 0.02, 0, -0.01),
                  footL=(HIP_J.x, -0.02, ANKLE_Z + (0.05 if d > 0 else 0)), toeL=(25 if d > 0 else 0))
        pose(ch, t + 5, **kw)
        kw2 = dict(kw)
        kw2.update(hips_loc=(d * 0.01, 0, 0.0), squash=1.02)
        pose(ch, t + 10, **kw2)
        t += 10
        k += 1
    pose(ch, s + dur, **base)
    return s + dur, base


def clap_dust(ch, s, claps=3):
    """拍手拍灰扮冇事：兩手拍幾下，再拍拍膊頭、挺胸。"""
    expr(ch, s, "happy", blend=3, blush=0.0, sweat=1.0)
    pose(ch, s)
    t = s + 4
    for k in range(claps):
        pose(ch, t, reachL=(0.16, -0.34, 0.12), reachR=(-0.16, -0.34, 0.12), spine=(-2, 0, 0), squash=0.99)
        pose(ch, t + 3, reachL=(0.035, -0.4, 0.13), reachR=(-0.035, -0.4, 0.13), spine=(2, 0, 0), squash=1.01,
             head=(4, 0, 0))
        t += 6
    M.set_hand(ch, t, "both", "open", blend=2)
    for k in range(2):
        pose(ch, t + 4, reachR=(0.2, -0.12, 0.3), reachL=(0.12, -0.25, -0.05), head=(0, -10, -12), spine=(0, 0, 6))
        pose(ch, t + 8, reachR=(0.16, -0.18, 0.24), reachL=(0.12, -0.25, -0.05), head=(0, -10, -10), spine=(0, 0, 6))
        t += 8
    M.set_hand(ch, t + 2, "both", "mitten", blend=2)
    pose(ch, t + 8, spine=(-8, 0, 0), head=(-8, 0, 0), squash=1.04, shL=(0, 0, 0.02), shR=(0, 0, 0.02),
         armL=(-10, 25, 0), armR=(-10, 25, 0), foreL=(80, 0), foreR=(80, 0), hips_loc=(0, 0, 0.01))
    return t + 8


def cough(ch, s, path_mouth=None, seed=7):
    """咳出一啖黑煙：身向前一縮、嘴 O。"""
    expr(ch, s, "deadpan", blend=1, eyes="wide", mouth="O", mouth_size=0.9, blush=0.0)
    pose(ch, s + 3, spine=(-6, 0, 0), head=(-10, 0, 0), squash=1.03)
    pose(ch, s + 6, spine=(16, 0, 0), head=(14, 0, 0), squash=0.94, shL=(0, 0, 0.04), shR=(0, 0, 0.04),
         hips_loc=(0, 0, -0.02))
    pose(ch, s + 12, spine=(4, 0, 0), head=(2, 0, 0))
    if path_mouth is not None:
        puff_from(path_mouth, s + 6, n=4, seed=seed, size=0.07, rise=0.45, drift=(0.0, -0.4))
    expr(ch, s + 10, "deadpan", blend=3, eyes="half", blush=0.0)
    return s + 14


def lean_over_rail(ch, s, dur, rail_y=-0.25, rail_z=1.97, root_x=0.3, follow=None, deep=1.0):
    """伏喺欄杆（身探好出、頭貼近海）；follow＝[(格, 左右)] 頭跟住擰。"""
    base = dict(spine=(34 * deep, 0, 0), head=(30, 0, 0), neck=(10, 0, 0), hips_loc=(0, 0.07, -0.03))
    tg = {"L": (root_x - 0.22, rail_y, rail_z), "R": (root_x + 0.22, rail_y, rail_z)}
    kw = X.pose_reach_world(ch, s + 8, tg, **base)
    M.set_hand(ch, s + 6, "both", "open", blend=2)
    if follow:
        for f, d in follow:
            k2 = dict(kw)
            # 2026-11-26 v4：擰頭幅度收細、頭唔好垂咁低（之前低角度見到後腦）
            k2["head"] = (20, d * 8, d * 27)
            k2["neck"] = (6, 0, d * 8)
            k2["spine"] = (34 * deep, 0, d * 8)
            pose(ch, f, **k2)
    pose(ch, s + dur, **kw)
    return s + dur, kw


def press_button(ch, s, remote_side="L"):
    """撳大紅掣：另一隻手舉到好高（預備）→ 用力篤落去（squash）→ 即刻縮低匿埋。return (結束格, 撳落格)。"""
    expr(ch, s, "mischievous", blend=3)
    hold = dict(reachL=(0.06, -0.36, 0.05), head=(12, 0, 4), spine=(10, 0, 0), hips_loc=(0, 0, -0.04))
    pose(ch, s + 4, **hold)
    M.set_hand(ch, s + 4, "R", "point", blend=2)
    up = dict(hold)
    up.update(reachR=(-0.12, -0.2, 0.62), poleR=(-0.8, 0.2, 0.0), head=(-6, 0, -8), spine=(-6, 0, -6), squash=1.06,
              max_stretch=1.5, hips_loc=(0, 0, 0.0))
    pose(ch, s + 10, **up)
    expr(ch, s + 10, "furious", blend=2, smoke=0.0, flush=0.0)
    pose(ch, s + 14, **up)
    hit = s + 17
    dn = dict(hold)
    dn.update(reachR=(0.02, -0.4, 0.09), head=(16, 0, 0), spine=(14, 0, 0), squash=0.9, hips_loc=(0, 0, -0.07))
    pose(ch, hit, **dn)
    dn2 = dict(dn)
    dn2.update(squash=0.95)
    pose(ch, hit + 3, **dn2)
    expr(ch, hit + 1, "happy", blend=2, sparkles=0.0)
    return hit + 6, hit


def cower(ch, s, dur, low=0.32):
    """縮低匿埋：蹲低、兩手按住頭盔、眼瞇、震。"""
    expr(ch, s, "embarrassed", blend=2, flush=0.0, blush=0.4)
    base = dict(hips_loc=(0, 0.02, -low), spine=(26, 0, 0), head=(18, 0, 0),
                reachL=(0.18, -0.1, 0.72), reachR=(-0.18, -0.1, 0.72), poleL=(0.9, -0.2, 0.2), poleR=(-0.9, -0.2, 0.2),
                max_stretch=1.5, footL=(HIP_J.x + 0.04, -0.06, ANKLE_Z), footR=(-HIP_J.x - 0.04, -0.06, ANKLE_Z))
    pose(ch, s + 5, **base)
    M.set_hand(ch, s + 4, "both", "open", blend=2)
    t = s + 5
    k = 0
    while t + 2 < s + dur:
        d = 1 if k % 2 == 0 else -1
        kw = dict(base)
        kw.update(hips_loc=(d * 0.008, 0.02, -low), spine=(26, d * 2, 0))
        pose(ch, t + 2, interp="LINEAR", **kw)
        t += 2
        k += 1
    pose(ch, s + dur, **base)
    return s + dur, base


def peek_over(ch, s, dur, low=0.3):
    """喺沙包後面縮低，再慢慢探頭出嚟望左望右。"""
    expr(ch, s, "mischievous", blend=3)
    crouch = dict(hips_loc=(0, 0.02, -low), spine=(16, 0, 0), head=(4, 0, 0), armL=(40, 20, 0), armR=(40, 20, 0),
                  foreL=(90, 0), foreR=(90, 0), footL=(HIP_J.x + 0.04, -0.06, ANKLE_Z),
                  footR=(-HIP_J.x - 0.04, -0.06, ANKLE_Z))
    pose(ch, s, **crouch)
    up = dict(crouch)
    up.update(hips_loc=(0, 0.02, -low * 0.35), spine=(8, 0, 0))
    pose(ch, s + 8, **up)
    t = s + 8
    for k, d in enumerate((1, -1)):
        kw = dict(up)
        kw.update(head=(2, 0, d * 30), neck=(0, 0, d * 8))
        pose(ch, t + 4, **kw)
        expr(ch, t + 1, "mischievous", blend=1, look=(d * 0.02, 0))
        pose(ch, t + 9, **kw)
        t += 10
    pose(ch, max(t + 3, s + dur), **up)
    return max(t + 3, s + dur), up


def wring_coat(ch, s, dur):
    """擰乾件袍：兩手揸住衫腳扭（手腕反向轉）。"""
    expr(ch, s, "meh", blend=3, sweat=1.0)
    base = dict(reachL=(0.1, -0.33, -0.32), reachR=(-0.1, -0.33, -0.32), spine=(18, 0, 0), head=(16, 0, 0),
                hips_loc=(0, 0, -0.04), skirt=(-22, 0, 0))
    pose(ch, s + 6, **base)
    t = s + 6
    k = 0
    while t + 6 < s + dur:
        d = 1 if k % 2 == 0 else -1
        kw = dict(base)
        kw.update(handL=(0, 0, d * 70), handR=(0, 0, -d * 70), spine=(18, d * 4, 0), head=(16, d * 6, 0),
                  squash=1.0 + 0.02 * d)
        pose(ch, t + 6, **kw)
        t += 6
        k += 1
    pose(ch, s + dur, **base)
    return s + dur


def calc_tap(ch, s, dur, frantic=1.0):
    """撳計數機：兩手攞住，右手篤篤篤（越撳越快），頭貼近。"""
    expr(ch, s, "thinking", blend=3, question=0.0)
    base = dict(reachL=(0.08, -0.38, 0.12), reachR=(-0.04, -0.38, 0.15), head=(22, 0, 0), spine=(8, 0, 0))
    pose(ch, s + 5, **base)
    M.set_hand(ch, s + 4, "R", "point", blend=2)
    t = s + 5
    k = 0
    while t + 3 < s + dur:
        step = max(2, int(5 - 3 * frantic * (t - s) / max(1, dur)))
        x = (-0.06 if k % 3 == 0 else (-0.02 if k % 3 == 1 else 0.02))
        kw = dict(base)
        kw.update(reachR=(x, -0.43, 0.16), head=(22, 0, (k % 2) * 4 - 2))
        pose(ch, t + step // 2, **kw)
        pose(ch, t + step, **base)
        t += step
        k += 1
    pose(ch, s + dur, **base)
    return s + dur, base


def sigh_reflect(ch, s, dur):
    """背住鏡頭望海反省：膊頭沉、頭垂、嘆氣（身縮一縮再放）。"""
    expr(ch, s, "meh", blend=4, blush=0.3)
    base = dict(head=(18, 0, 0), spine=(8, 0, 0), shL=(0, 0, -0.03), shR=(0, 0, -0.03), armL=(0, 4, 0),
                armR=(0, 4, 0), foreL=(8, 0), foreR=(8, 0))
    pose(ch, s + 10, **base)
    t = s + 10
    while t + 30 < s + dur:
        inh = dict(base)
        inh.update(shL=(0, 0, 0.03), shR=(0, 0, 0.03), head=(8, 0, 0), spine=(-2, 0, 0), squash=1.03)
        pose(ch, t + 14, **inh)
        pose(ch, t + 30, **base)
        t += 30
    pose(ch, s + dur, **base)
    return s + dur


def pocket_reveal(ch, s, side="L"):
    """由實驗袍袋攞出嚿嘢：手伸入袋（偷偷望一望）→ 慢慢抽出 → 放喺面前睇（星星眼）。return (結束格, 攞到格, 持住 kw)。"""
    sg = 1 if side == "L" else -1
    expr(ch, s, "mischievous", blend=3)
    pose(ch, s)
    inp = {f"reach{side}": (sg * 0.2, -0.27, 0.05), "head": (16, sg * 8, sg * 14), "spine": (6, 0, sg * 6)}
    pose(ch, s + 8, **inp)
    M.set_hand(ch, s + 6, side, "open", blend=2)
    w = dict(inp)
    w.update({f"reach{side}": (sg * 0.2, -0.25, 0.02)})
    pose(ch, s + 14, **w)
    grab = s + 14
    M.set_hand(ch, s + 15, side, "mitten", blend=2)
    # 2026-11-27 v2：攞出嚟擺喺身側前面（胸口高度）望，唔好近塊面
    show = {f"reach{side}": (sg * 0.38, -0.42, 0.14), f"pole{side}": (sg * 0.9, 0.1, -0.4), "max_stretch": 1.4,
            "head": (8, sg * 6, sg * 20), "spine": (-2, 0, sg * 5), "squash": 1.02}
    pose(ch, s + 24, interp="BACK", easing="EASE_OUT", **show)
    expr(ch, s + 22, "sparkle", blend=3)
    return s + 30, grab, show


def raise_high(ch, s, side="L", hold=40):
    """舉高：先縮（預備）→ 手一下舉高（拉長）→ 過衝回彈 → 望鏡頭奸笑，膊頭郁兩下。"""
    sg = 1 if side == "L" else -1
    other = "R" if side == "L" else "L"
    pre = {f"reach{side}": (sg * 0.3, -0.34, 0.08), "squash": 0.9, "hips_loc": (0, 0, -0.06), "spine": (10, 0, 0),
           "head": (8, 0, 0), f"arm{other}": (20, 30, 0), f"fore{other}": (70, 0)}
    pose(ch, s + 5, **pre)
    # 2026-11-27 v2：手伸盡、舉到頭側上面同出面（離開嘴），唔好貼住塊面
    up = {f"reach{side}": (sg * 0.68, -0.14, 0.58), f"pole{side}": (sg * 0.9, 0.2, -0.3), "squash": 1.1,
          "hips_loc": (0, 0, 0.03), "spine": (-6, 0, -sg * 4), "head": (-6, sg * 4, sg * 6), "max_stretch": 1.5,
          f"arm{other}": (-10, 35, 0), f"fore{other}": (60, 0), f"hand{other}": (0, 0, 0)}
    pose(ch, s + 9, **up)
    ov = dict(up)
    ov.update(squash=0.98, hips_loc=(0, 0, -0.01))
    pose(ch, s + 12, **ov)
    st = dict(up)
    st.update(squash=1.02, hips_loc=(0, 0, 0.0))
    pose(ch, s + 15, **st)
    expr(ch, s + 8, "smug", blend=2)
    t = s + 15
    k = 0
    while t + 8 < s + hold:
        kw = dict(st)
        kw.update(shL=(0, 0, 0.03), shR=(0, 0, 0.03), head=(-6, sg * 4, sg * 9), squash=1.03)
        pose(ch, t + 4, **kw)
        pose(ch, t + 8, **st)
        t += 8 + (k % 2) * 6
        k += 1
    pose(ch, s + hold, **st)
    return s + hold, st


def blast_sit(ch, s, direction=-1, distance=1.4):
    """俾爆炸吹飛（冇預備，s 就係爆嗰格）：一格壓扁 → 飛、側翻一圈、頭髮爆起 → 跌坐彈兩彈。return (坐定格, 坐姿 kw)。
    （抽自 mascot.action_blown_back 前半段；之後唔起身，留俾後面嘅笑位）"""
    sg = direction
    p0 = M.root_pos(ch, s)
    M.root_key(ch, s - 1, *p0)
    expr(ch, s, "shock_O", blend=1, exclaim=1.0, sweat=0.0, blush=0.0)
    M.set_hand(ch, s, "both", "open", blend=1)
    pose(ch, s, squash=0.78, spine=(-10, 0, 0), head=(-10, 0, 0), hips_loc=(0, 0, -0.02),
         armL=(30, 120, 0), armR=(30, 120, 0), foreL=(20, 0), foreR=(20, 0))
    fly = dict(squash=1.18, hips_loc=(0, 0, 0.72), hips_rot=(0, sg * 35, 0), spine=(-14, -sg * 6, 0),
               head=(-16, -sg * 10, 0), armL=(-20, 140 if sg < 0 else 100, 0), armR=(-20, 100 if sg < 0 else 140, 0),
               foreL=(15, 0), foreR=(15, 0), legL=(25, 18, 35), legR=(-15, 18, 15), hair_s=(1.05, 1.05, 1.5),
               hair=(0, -sg * 14, 0), skirt=(25, -sg * 10, 0))
    pose(ch, s + 6, **fly)
    hl_ = ch.L["hips"]
    r0 = M.get(hl_, "rotation_euler", 1, s)
    key(hl_, "rotation_euler", s, [None, r0, None])
    key(hl_, "rotation_euler", s + 15, [None, r0 + sg * 2 * math.pi, None])
    M.root_key(ch, s, *p0, interp="LINEAR")
    M.root_key(ch, s + 7, *(p0 + Vector((sg * distance * 0.55, 0, 0))))
    fly2 = dict(fly)
    fly2.update(hips_loc=(0, 0, 0.42), hips_rot=(0, sg * 18, 0), legL=(55, 15, 20), legR=(40, 18, 30),
                armL=(-10, 120, 0), armR=(-10, 120, 0), squash=1.04)
    pose(ch, s + 11, **fly2)
    M.root_key(ch, s + 15, *(p0 + Vector((sg * distance, 0, 0))))
    sit = dict(hips_loc=(0, 0.04, -0.49), spine=(-8, 0, 0), head=(4, 0, 0), armL=(-40, 24, 0), armR=(-40, 24, 0),
               foreL=(10, 0), foreR=(10, 0), skirt=(-10, 0, 0), skirt_s=(1.12, 1.12, 0.55),
               footL=(HIP_J.x + 0.03, -0.44, 0.1), footR=(-HIP_J.x - 0.03, -0.44, 0.1))
    land = dict(sit)
    land.update(squash=0.78, hips_rot=(0, -sg * 6, 0), hair_s=(1.05, 1.05, 0.8), armL=(-10, 70, 0), armR=(-10, 70, 0))
    pose(ch, s + 15, **land)
    b1 = dict(sit)
    b1.update(hips_loc=(0, 0.04, -0.4), squash=1.07, hips_rot=(0, sg * 4, 0), hair_s=(1, 1, 1.2), armL=(-20, 50, 0),
              armR=(-20, 50, 0))
    pose(ch, s + 19, **b1)
    pose(ch, s + 23, squash=0.95, **sit)
    pose(ch, s + 26, squash=1.0, **sit)
    M.set_hand(ch, s + 20, "both", "mitten")
    return s + 26, sit


def spit_water(path_mouth, f, n=14, seed=9, dirv=(0.0, -1.0)):
    """噴返啖水出嚟：一條水弧（水滴逐粒射出、拋物線跌落）。"""
    rnd = random.Random(seed)
    m = FX.m_spray()
    me = FX.mesh_ico(2)
    out = []
    p0 = path_mouth(f) if callable(path_mouth) else Vector(path_mouth)
    for k in range(n):
        o = FX._obj(f"spit_{seed}_{k}", me, m)
        t0 = f + k // 2
        v = Vector((dirv[0] * 1.6 + rnd.uniform(-0.15, 0.15), dirv[1] * 1.6 + rnd.uniform(-0.15, 0.15), 1.2))
        for j in range(0, 22, 2):
            t = j / 24
            p = p0 + v * t + Vector((0, 0, -4.9 * t * t))
            if p.z < 1.0:
                p.z = 1.0
            FX.loc_key(o, t0 + j, p)
        s = rnd.uniform(0.018, 0.03)
        FX.scale_key(o, t0 - 1, 0, "CONSTANT")
        FX.scale_key(o, t0, s)
        FX.scale_key(o, t0 + 20, s * 0.8, "CONSTANT")
        FX.scale_key(o, t0 + 21, 0, "CONSTANT")
        out.append(o)
    return out


def water_dump(center, f, n=46, seed=11, h=5.0, r=0.7):
    """一大嚿水由天跌落嚟淋落個人度（先一舊大水團，撞落去爆成水花）。"""
    rnd = random.Random(seed)
    c = Vector(center)
    blob = FX._obj(f"dump_{seed}", FX.mesh_puff(seed % 5), FX.m_spray())
    for j, (t, z, s) in enumerate(((-10, h, (0.5, 0.5, 0.7)), (-3, h * 0.35, (0.45, 0.45, 0.9)), (0, 0.9, (0.75, 0.75, 0.4)),
                                   (3, 0.4, (1.0, 1.0, 0.15)))):
        key(blob, "location", f + t, [c.x, c.y, c.z + z], "QUAD" if j == 0 else None, "EASE_IN" if j == 0 else None)
        key(blob, "scale", f + t, list(s))
    key(blob, "scale", f - 11, [0, 0, 0], "CONSTANT")
    FX.alpha_key(blob, f, 1.0)
    FX.alpha_key(blob, f + 6, 0.0)
    key(blob, "scale", f + 7, [0, 0, 0], "CONSTANT")
    me = FX.mesh_ico(2)
    m = FX.m_spray()
    for k in range(n):
        o = FX._obj(f"dumpd_{seed}_{k}", me, m)
        a = rnd.uniform(0, 2 * math.pi)
        v = Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(0.8, 2.4) + Vector((0, 0, rnd.uniform(1.0, 2.6)))
        p0 = c + Vector((math.cos(a) * r * 0.4, math.sin(a) * r * 0.4, 0.9))
        for j in range(0, 20, 2):
            t = j / 24
            p = p0 + v * t + Vector((0, 0, -9.8 * t * t))
            p.z = max(1.01, p.z)
            FX.loc_key(o, f + j, p)
        s = rnd.uniform(0.03, 0.07)
        FX.scale_key(o, f - 1, 0, "CONSTANT")
        FX.scale_key(o, f, s)
        FX.scale_key(o, f + 18, s * 0.6, "CONSTANT")
        FX.scale_key(o, f + 19, 0, "CONSTANT")
    return blob


def rain_debris(center, f0, f1, n=30, seed=13, r=2.5, h=7.0):
    """水柱之後：水滴由天陸續跌返落嚟（有先後、有延遲）。"""
    rnd = random.Random(seed)
    me = FX.mesh_teardrop()
    m = FX.m_spray()
    c = Vector(center)
    for k in range(n):
        o = FX._obj(f"rain_{seed}_{k}", me, m)
        o.rotation_euler = (math.pi, 0, 0)
        t0 = rnd.randint(f0, f1)
        p = c + Vector((rnd.uniform(-r, r), rnd.uniform(-r * 0.6, r * 0.6), 0))
        fall = rnd.randint(14, 22)
        key(o, "location", t0, [p.x, p.y, c.z + h], "QUAD", "EASE_IN")
        key(o, "location", t0 + fall, [p.x, p.y, c.z + 0.01])
        s = rnd.uniform(0.03, 0.06)
        FX.scale_key(o, t0 - 1, 0, "CONSTANT")
        FX.scale_key(o, t0, (s, s, s * 2.2))
        FX.scale_key(o, t0 + fall, (s * 1.6, s * 1.6, s * 0.3), "CONSTANT")
        FX.scale_key(o, t0 + fall + 2, 0, "CONSTANT")


def fall_onto(obj, path_target, f_start, f_hit, h=6.0, bounce=None, spin=(0.2, 0.1, 0.3), stick=None, f_end=None):
    """件嘢由天跌落嚟撞中目標：加速跌（ease in）→ 撞（squash）→ bounce＝(彈去邊, 幾多格) 或 stick＝黐住 path（例如頭盔頂）。"""
    T = path_target(f_hit)
    key(obj, "location", f_start, [T.x, T.y, T.z + h], "QUAD", "EASE_IN")
    key(obj, "location", f_hit, list(T))
    for k in range(f_start, f_hit + 1, 2):
        key(obj, "rotation_euler", k, [spin[0] * (k - f_start), spin[1] * (k - f_start), spin[2] * (k - f_start)])
    show_at(obj, f_start, pop=False)
    s0 = list(obj.scale) if any(obj.scale) else [1, 1, 1]
    key(obj, "scale", f_hit, [s0[0] * 1.3, s0[1] * 1.3, s0[2] * 0.6])
    key(obj, "scale", f_hit + 3, s0, "BACK", "EASE_OUT")
    if bounce:
        tgt, n = bounce
        tgt = Vector(tgt)
        for j in range(1, n + 1):
            t = j / n
            p = T.lerp(tgt, t) + Vector((0, 0, 4 * 0.6 * t * (1 - t)))
            key(obj, "location", f_hit + j, list(p))
            key(obj, "rotation_euler", f_hit + j, [spin[0] * (f_hit - f_start + j * 2), 0, spin[2] * (f_hit - f_start + j * 2)])
        key(obj, "location", f_hit + n + 5, list(tgt + Vector((0.08, 0, 0))), "BEZIER", "EASE_OUT")
    if stick:
        rest_rot = stick[1] if len(stick) > 1 else (0, 0, 0)
        for k in range(f_hit + 1, (f_end or f_hit + 200) + 1, 2):
            p = stick[0](k)
            key(obj, "location", k, list(p))
            flop = 0.35 * math.sin((k - f_hit) * 0.8) * math.exp(-max(0, k - f_hit - 30) / 40)
            key(obj, "rotation_euler", k, [rest_rot[0] + flop, rest_rot[1], rest_rot[2]])


# ================================================================ ⑤ 2026-11-26 修弱位加嘅嘢（衝擊星、鴨仔、熱水魚、期待動作、嘆氣）

def impact_burst(pos, f, cam, size=1.0, seed=1, col="#FFF3B0", rays=14):
    """衝擊星＋放射線（代替全白閃）：向住鏡頭嘅扁星形，f 彈出、f+3 放射線向外散、f+5 收。冇字。"""
    rnd = random.Random(seed)
    root = empty(f"impact_{seed}", None, tuple(pos))
    tr = root.constraints.new("TRACK_TO")
    tr.target = cam
    tr.track_axis = "TRACK_Z"
    tr.up_axis = "UP_Y"
    m_core = mat(f"impact_core", col, rough=0.5, emit=col, strength=1.15)
    m_ray = mat(f"impact_ray", "#FFFFFF", rough=0.5, emit="#FFFFFF", strength=1.0)
    # 星：10 個角、長短唔一
    bm = bmesh.new()
    n = 10
    vs = []
    for i in range(2 * n):
        a = math.pi * i / n + rnd.uniform(-0.05, 0.05)
        r = (1.0 if i % 2 == 0 else 0.42) * (rnd.uniform(0.75, 1.15) if i % 2 == 0 else 1.0)
        vs.append(bm.verts.new((r * math.cos(a), r * math.sin(a), 0)))
    bm.faces.new(vs)
    star = _obj(f"impact_{seed}_star", bm, m_core, root, smooth=False)
    star.visible_shadow = False
    # 放射線：一條條幼長三角
    rr = empty(f"impact_{seed}_rays", root)
    for k in range(rays):
        a = 2 * math.pi * k / rays + rnd.uniform(-0.12, 0.12)
        r0, r1 = 1.25, rnd.uniform(2.0, 2.8)
        w = rnd.uniform(0.04, 0.07)
        d = Vector((math.cos(a), math.sin(a), 0))
        nrm = Vector((-d.y, d.x, 0))
        bm = bmesh.new()
        v1 = bm.verts.new(d * r0 + nrm * w)
        v2 = bm.verts.new(d * r0 - nrm * w)
        v3 = bm.verts.new(d * r1)
        bm.faces.new((v1, v2, v3))
        o = _obj(f"impact_{seed}_ray{k}", bm, m_ray, rr, smooth=False)
        o.visible_shadow = False
    key(root, "scale", 0, [0, 0, 0], "CONSTANT")
    key(root, "scale", f - 1, [0, 0, 0], "CONSTANT")
    key(root, "scale", f, [size] * 3)
    key(root, "scale", f + 3, [size * 1.15] * 3)
    key(root, "scale", f + 5, [size * 0.5] * 3, "CONSTANT")
    key(root, "scale", f + 6, [0, 0, 0], "CONSTANT")
    key(rr, "scale", f, [0.85] * 3)
    key(rr, "scale", f + 4, [1.35] * 3)
    key(root, "rotation_euler", f, [0, 0, 0])
    return root


def make_duck(name, loc, yaw=0.0, scale=1.0):
    """鴨仔（卡通、黃身橙嘴），浮喺水面；前面向本地 +X。"""
    root = empty(name, loc=loc)
    root.rotation_euler = (0, 0, R(yaw))
    root.scale = (scale,) * 3
    y = mat("duck_y", "#FFD23F", 0.55)
    o = mat("duck_o", "#F28900", 0.5)
    ell(name + "_body", (0.26, 0.17, 0.14), y, root, (0, 0, 0.08))
    ell(name + "_tail", (0.08, 0.06, 0.06), y, root, (-0.24, 0, 0.16), rot=(0, R(-35), 0))
    head = empty(name + "_neck", root, (0.17, 0, 0.26))
    ell(name + "_head", (0.12, 0.11, 0.11), y, head, (0, 0, 0.05))
    ell(name + "_beak", (0.08, 0.06, 0.025), o, head, (0.12, 0, 0.03))
    for s_ in (-1, 1):
        ell(f"{name}_eye{s_}", (0.018,) * 3, mat("duck_eye", "#111111", 0.3), head, (0.08, s_ * 0.07, 0.09))
        ell(f"{name}_wing{s_}", (0.15, 0.03, 0.08), mat("duck_w", "#F5C02E", 0.6), root, (-0.02, s_ * 0.16, 0.12),
            rot=(R(s_ * 10), 0, 0))
    return dict(root=root, neck=head)


def duck_drift(d, p0, p1, f0, f1, water_z=0.0):
    """鴨仔悠閒咁飄過：慢、輕輕浮、頭郁吓（望吓左右）。"""
    r = d["root"]
    P0, P1 = Vector(p0), Vector(p1)
    for f in range(f0, f1 + 1, 4):
        t = (f - f0) / max(1, f1 - f0)
        p = P0.lerp(P1, t)
        p.z = water_z + 0.015 * math.sin(f * 0.25)
        key(r, "location", f, list(p))
        key(r, "rotation_euler", f, [R(3 * math.sin(f * 0.2)), R(2 * math.sin(f * 0.17)), r.rotation_euler.z])
    for k, f in enumerate(range(f0, f1, 16)):
        key(d["neck"], "rotation_euler", f, [0, R(-6 if k % 3 == 0 else 4), R(25 * math.sin(k * 1.7))])


def hot_fish(name, spot, f_up, f_dive, water_z=0.0, scale=1.0):
    """「熱水浴」魚：卡通紅魚彈上水面、打側浮住冒蒸氣、眼轉圈（暈熱），之後翻身插返落水游走（冇受傷）。
    只係表達「落鈉嗰個位又熱」；唔畫骨、唔畫傷口。"""
    fi = make_fish(name, scale, col="#F27E5F")
    S = Vector(spot)
    # 眼：加白色圈圈（暈）——用兩個細環代替圓點
    rings = []
    for s_ in (-1, 1):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.016 * scale, minor_radius=0.004 * scale, major_segments=16,
                                         minor_segments=6)
        t = bpy.context.active_object
        t.name = f"{name}_dz{s_}"
        H.link(t, mat("fish_dz", "#111111", 0.3), smooth=True)
        t.parent = fi
        t.location = (0.104 * scale, s_ * 0.05 * scale, 0.027 * scale)
        t.rotation_euler = (R(90), 0, 0)
        rings.append(t)
    up_top = S + Vector((0, 0, water_z + 0.25 * scale))
    float_p = S + Vector((0.15, 0.0, water_z + 0.035 * scale))
    key(fi, "location", f_up - 1, list(S + Vector((0, 0, water_z - 0.3))), "CONSTANT")
    key(fi, "location", f_up, list(S + Vector((0, 0, water_z - 0.05))))
    key(fi, "location", f_up + 5, list(up_top), "BEZIER", "EASE_OUT")
    key(fi, "location", f_up + 11, list(float_p), "BACK", "EASE_OUT")
    key(fi, "rotation_euler", f_up, [0, R(-80), R(30)])
    key(fi, "rotation_euler", f_up + 6, [R(40), R(-10), R(50)])
    key(fi, "rotation_euler", f_up + 11, [R(85), 0, R(60)])      # 打側浮住
    for f in range(f_up + 13, f_dive - 2, 3):
        key(fi, "location", f, list(float_p + Vector((0.02 * math.sin(f * 0.4), 0, 0.012 * math.sin(f * 0.6)))))
        key(fi, "rotation_euler", f, [R(85 + 6 * math.sin(f * 0.5)), 0, R(60 + 5 * math.sin(f * 0.33))])
    # 翻身、彈起、插返落水（游走）
    key(fi, "rotation_euler", f_dive, [R(85), 0, R(60)])
    key(fi, "rotation_euler", f_dive + 4, [0, R(-30), R(70)])
    key(fi, "location", f_dive + 4, list(float_p + Vector((0.12, 0.05, 0.22 * scale))), "BEZIER", "EASE_OUT")
    key(fi, "rotation_euler", f_dive + 10, [0, R(70), R(80)])
    key(fi, "location", f_dive + 10, list(float_p + Vector((0.3, 0.12, -0.25))))
    show_at(fi, f_up, pop=False)
    hide_at(fi, f_dive + 11)
    # 魚身冒蒸氣
    FX.smoke_stream(lambda f: float_p + Vector((0, 0, 0.03)), f_up + 8, f_dive, every=3, life=24, rise=0.35 * scale,
                    size=0.035 * scale, grow=1.8, drift=(0.05, 0.0), seed=77, mat=FX.m_steam(), peak=0.7, h0=0.0)
    return fi


def rub_hands(ch, s, dur, lean=10):
    """期待到搓手：兩手喺胸前搓（上下交錯）、踮腳彈下彈下、頭側吓側吓。"""
    base = dict(reachL=(0.05, -0.36, 0.1), reachR=(-0.05, -0.36, 0.1), spine=(lean, 0, 0), head=(-4, 0, 0),
                hips_loc=(0, 0, 0.0))
    pose(ch, s + 4, **base)
    M.set_hand(ch, s + 3, "both", "open", blend=2)
    t = s + 4
    k = 0
    while t + 4 < s + dur:
        d = 1 if k % 2 == 0 else -1
        kw = dict(base)
        kw.update(reachL=(0.03, -0.37, 0.1 + 0.035 * d), reachR=(-0.03, -0.37, 0.1 - 0.035 * d),
                  hips_loc=(0, 0, 0.02 if k % 4 < 2 else -0.005), squash=1.02 if k % 4 < 2 else 0.99,
                  head=(-4, 0, 8 * math.sin(k * 0.7)), spine=(lean, 0, 3 * math.sin(k * 0.7)),
                  footL=(HIP_J.x, 0, ANKLE_Z + (0.03 if k % 4 < 2 else 0)), toeL=(20 if k % 4 < 2 else 0),
                  footR=(-HIP_J.x, 0, ANKLE_Z + (0.03 if k % 4 < 2 else 0)), toeR=(20 if k % 4 < 2 else 0))
        pose(ch, t + 4, **kw)
        t += 4
        k += 1
    pose(ch, s + dur, **base)
    return s + dur, base


def sigh_heavy(ch, s, dur):
    """背住鏡頭反省：大大力吸氣（膊頭聳起、身拉高）→ 嘆氣（成個人沉落去、頭垂），兩次；第二次嘆得更大。"""
    base = dict(head=(20, 0, 0), spine=(10, 0, 0), shL=(0, 0, -0.035), shR=(0, 0, -0.035), armL=(0, 4, 0),
                armR=(0, 4, 0), foreL=(8, 0), foreR=(8, 0), squash=0.98, hips_loc=(0, 0, -0.01))
    pose(ch, s + 6, **base)
    t = s + 6
    k = 0
    while t + 22 < s + dur:
        big = 1.0 + 0.5 * k
        inh = dict(base)
        inh.update(shL=(0, 0, 0.05 * big), shR=(0, 0, 0.05 * big), head=(4, 0, 0), spine=(-4, 0, 0),
                   squash=1.0 + 0.04 * big, hips_loc=(0, 0, 0.01))
        pose(ch, t + 10, interp="BEZIER", easing="EASE_OUT", **inh)
        pose(ch, t + 13, **inh)
        dn = dict(base)
        dn.update(shL=(0, 0, -0.05), shR=(0, 0, -0.05), head=(26, 0, 0), spine=(14, 0, 0), squash=0.95,
                  hips_loc=(0, 0, -0.025))
        pose(ch, t + 22, interp="BEZIER", easing="EASE_IN_OUT", **dn)
        t += 24
        k += 1
    pose(ch, s + dur, **base)
    return s + dur


# ================================================================ 2026-11-27 真聲版 v2 加：鉗、正常色魚（嫌熱彈一彈）

def make_tongs(name="tongs", length=0.30, jaw=0.032):
    """實驗室鉗（簡單幾何）：握位喺手心，兩支臂沿手指方向（手本地 -Z）伸出去，鉗口夾住 jaw 闊嘅嘢。
    用 X.carry(ch, tongs, 'L', f0, f1, offset=TONG_GRIP) 跟手；鈉用 offset=tong_tip(length) 夾喺鉗口。"""
    root = empty(name)
    mm = mat("tong_metal", "#B9C2CC", 0.28, metallic=0.85)
    mg = mat("tong_grip", "#F28900", 0.55)
    z0, z1 = -0.10, -0.10 - length
    for s_ in (-1, 1):
        tube(f"{name}_arm{s_}", [(s_ * 0.010, 0, z0), (s_ * 0.016, 0, z0 - 0.10), (s_ * (jaw * 0.5 + 0.007), 0, z1 + 0.02)],
             0.011, mm, root)
        box(f"{name}_jaw{s_}", (0.007, 0.016, 0.024), mm, root, (s_ * (jaw * 0.5 + 0.008), 0, z1 + 0.004))
        cyl(f"{name}_grip{s_}", 0.016, 0.10, mg, root, (s_ * 0.013, 0, z0 - 0.05), rot=(0, R(s_ * 2), 0))
    cyl(name + "_hinge", 0.02, 0.04, mm, root, (0, 0, z0 + 0.012), rot=(R(90), 0, 0))
    return root


TONG_GRIP = (0, -0.02, 0.0)


def tong_tip(length=0.30):
    return (0, -0.02, -0.10 - length + 0.004)


def hop_fish(name, spot, f_up, f_dive, water_z=0.0, scale=1.0, away=(1.0, 0.4)):
    """正常色魚：彈出水面 → 喺半空嫌熱咁震兩震（頭頂一滴汗）→ 插返落水、再彈一下游走。冇紅色、唔打側、唔圈圈眼。"""
    fi = make_fish(name, scale)
    S = Vector(spot)
    av = Vector((away[0], away[1], 0)).normalized()
    yaw = math.atan2(av.y, av.x)
    # 汗滴（淺藍水滴，掛喺魚頭頂）
    sw = ell(name + "_sweat", (0.018 * scale, 0.018 * scale, 0.028 * scale), mat("fish_sweat", "#BFE6FF", 0.2,
             emit="#BFE6FF", strength=0.3), fi, (0.07 * scale, 0.0, 0.11 * scale))
    key(sw, "scale", 0, [0, 0, 0], "CONSTANT")
    key(sw, "scale", f_up + 5, [0, 0, 0], "CONSTANT")
    key(sw, "scale", f_up + 6, [1.3, 1.3, 1.3], "BACK", "EASE_OUT")
    key(sw, "scale", f_up + 9, [1, 1, 1])
    key(sw, "scale", f_dive + 6, [1, 1, 1], "CONSTANT")
    key(sw, "scale", f_dive + 7, [0, 0, 0], "CONSTANT")
    top = S + Vector((0, 0, water_z + 0.55 * scale))
    key(fi, "location", f_up - 1, list(S + Vector((0, 0, water_z - 0.3))), "CONSTANT")
    key(fi, "location", f_up, list(S + Vector((0, 0, water_z - 0.02))))
    key(fi, "location", f_up + 6, list(top), "BEZIER", "EASE_OUT")
    # 半空停一停、震（嫌熱）
    hang = max(f_up + 10, min(f_dive - 6, f_up + 14))
    for k, f in enumerate(range(f_up + 7, hang + 1)):
        d = 1 if k % 2 == 0 else -1
        key(fi, "location", f, list(top + Vector((0.012 * d * scale, 0, 0.01 * scale))), "LINEAR")
        key(fi, "rotation_euler", f, [R(14 * d), R(-10), yaw + R(10 * d)], "LINEAR")
    key(fi, "rotation_euler", f_up, [0, R(-70), yaw])
    key(fi, "rotation_euler", f_up + 6, [0, R(-15), yaw])
    # 插返落水（向 away 方向）
    p1 = S + av * 0.55 * scale + Vector((0, 0, water_z - 0.15))
    key(fi, "location", hang + 7, list(p1), "BEZIER", "EASE_IN")
    key(fi, "rotation_euler", hang + 7, [0, R(65), yaw])
    # 再彈一下游走（細啲）
    p2 = S + av * 1.3 * scale + Vector((0, 0, water_z + 0.22 * scale))
    p3 = S + av * 2.0 * scale + Vector((0, 0, water_z - 0.2))
    fa = max(hang + 10, f_dive)
    key(fi, "location", fa, list(p1))
    key(fi, "location", fa + 5, list(p2), "BEZIER", "EASE_OUT")
    key(fi, "rotation_euler", fa + 1, [0, R(-40), yaw])
    key(fi, "location", fa + 11, list(p3))
    key(fi, "rotation_euler", fa + 11, [0, R(60), yaw])
    show_at(fi, f_up, pop=False)
    hide_at(fi, fa + 12)
    return fi, hang + 7, fa


def scream_mouth(ch, f_on, f_off, name="scream_mouth"):
    """下巴跌專用大 O 嘴（2026-11-27 v2）：深色橢圓口腔＋上排牙＋粉紅舌，貼住塊面弧度。
    掛喺 head_c（跟頭郁、跟 head_stretch 拉長），f_on 彈出、f_off 收。原本嘅嘴由表情縮細收埋喺後面。"""
    sc = bpy.context.scene
    mj = ch.N["mouth"]
    hc = ch.N["head_c"]
    md = mat("scream_dark", "#4A1A22", 0.6)
    mt = mat("scream_tongue", "#E2707A", 0.6)
    mw = mat("scream_teeth", "#FFFFFF", 0.4)
    bm = bmesh.new()
    M._paint(M._badge(bm, M._ellipse2d(0.052, 0.074, 32, cz=-0.03), 0.014, y0=-0.006), 0)
    M._paint(M._badge(bm, M._ellipse2d(0.033, 0.02, 18, cz=-0.074), 0.01, y0=-0.014), 1)
    M._paint(M._badge(bm, [(-0.034, 0.03), (0.034, 0.03), (0.03, 0.017), (-0.03, 0.017)], 0.008, y0=-0.014), 2)
    M._conform(bm.verts)
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    for m_ in (md, mt, mw):
        me.materials.append(m_)
    o = bpy.data.objects.new(name, me)
    sc.collection.objects.link(o)
    sc.frame_set(max(1, f_on - 1))
    W = mj.matrix_world.normalized()
    o.parent = hc
    o.matrix_parent_inverse = hc.matrix_world.inverted()
    o.matrix_basis = W
    key(o, "scale", 0, [0, 0, 0], "CONSTANT")
    key(o, "scale", f_on - 1, [0, 0, 0], "CONSTANT")
    key(o, "scale", f_on, [0.8, 1, 0.4], "BACK", "EASE_OUT")
    key(o, "scale", f_on + 4, [1.0, 1, 1.15])
    for k, f in enumerate(range(f_on + 8, f_off - 4, 4)):
        d = 1 if k % 2 == 0 else -1
        key(o, "scale", f, [1.0 + 0.03 * d, 1, 1.15 - 0.05 * d])
    key(o, "scale", f_off - 3, [1.0, 1, 1.1])
    key(o, "scale", f_off, [0, 0, 0], "CONSTANT")
    return o


# ================================================================ 2026-11-27 ep06「呼氣變乾冰」加：路人（企／坐）、坐低姿勢、倒數大字
# 新函數，冇改上面任何舊函數。

def make_person(name, loc, yaw=0.0, shirt="#5E86B8", pants="#3B4A5E", skin="#E2B48E", hair="#2A2420",
                height=1.0, apron=None, cap=None, seated=False, glasses=False, bald=False):
    """路人（大人比例：細頭、瘦長身，同 mascot 大頭公仔明顯唔同）。前面向本地 -Y。
    return dict(root, body, head, armL, armR, cheeks, flush, eyes)。armX 係膊頭 pivot（rotation_euler x＝向前舉）。
    seated＝坐姿（大腿向前、膝頭屈），原點喺座位面下面嘅地面。"""
    root = empty(name, loc=loc)
    root.rotation_euler = (0, 0, R(yaw))
    root.scale = (height,) * 3
    m_sh = mat(f"{name}_shirt", shirt, 0.8)
    m_pt = mat(f"{name}_pants", pants, 0.85)
    m_sk = mat(f"{name}_skin", skin, 0.75)
    m_hr = mat(f"{name}_hair", hair, 0.7)
    body = empty(name + "_body", root, (0, 0, 0.0))
    hip_z = 0.45 if seated else 0.86
    for s_ in (-1, 1):
        if seated:
            tube(f"{name}_thigh{s_}", [(s_ * 0.08, 0.0, hip_z), (s_ * 0.09, -0.36, hip_z + 0.02)], 0.06, m_pt, body)
            tube(f"{name}_shin{s_}", [(s_ * 0.09, -0.36, hip_z + 0.02), (s_ * 0.09, -0.4, 0.06)], 0.048, m_pt, body)
            ell(f"{name}_foot{s_}", (0.055, 0.1, 0.04), mat("person_shoe", "#2B2B2B"), body, (s_ * 0.09, -0.45, 0.04))
        else:
            tube(f"{name}_leg{s_}", [(s_ * 0.08, 0.0, hip_z), (s_ * 0.085, 0.0, 0.07)], 0.06, m_pt, body)
            ell(f"{name}_foot{s_}", (0.055, 0.1, 0.04), mat("person_shoe", "#2B2B2B"), body, (s_ * 0.085, -0.04, 0.04))
    ell(name + "_hip", (0.15, 0.11, 0.09), m_pt, body, (0, 0, hip_z + 0.02))
    torso = empty(name + "_torso", body, (0, 0, hip_z))
    cyl(name + "_chest", 0.15, 0.56, m_sh, torso, (0, 0, 0.3), r2=0.17)
    if apron:
        box(name + "_apron", (0.15, 0.01, 0.26), mat(f"{name}_apron", apron, 0.85), torso, (0, -0.165, 0.2))
    arms = {}
    for side, s_ in (("L", 1), ("R", -1)):
        a = empty(f"{name}_arm{side}", torso, (s_ * 0.19, 0, 0.54))
        tube(f"{name}_upper{side}", [(0, 0, 0), (s_ * 0.02, 0, -0.27)], 0.045, m_sh, a)
        tube(f"{name}_fore{side}", [(s_ * 0.02, 0, -0.27), (s_ * 0.02, -0.02, -0.5)], 0.04, m_sk, a)
        ell(f"{name}_hand{side}", (0.045,) * 3, m_sk, a, (s_ * 0.02, -0.02, -0.53))
        arms[side] = a
    head = empty(name + "_head", torso, (0, 0, 0.6))
    M.mark_head(head, name, (0.12, 0.115, 0.14), (0, 0, 0.15),
                [(0, -0.115, 0.09), (0, -0.12, 0.14), (0, -0.105, 0.18), (0, -0.09, 0.04)])
    ell(name + "_neck", (0.055, 0.055, 0.06), m_sk, head, (0, 0, 0.0))
    ell(name + "_face", (0.12, 0.115, 0.14), m_sk, head, (0, 0, 0.15))
    if not bald:
        ell(name + "_hairtop", (0.125, 0.12, 0.08), m_hr, head, (0, 0.015, 0.23))
    ell(name + "_nose", (0.022, 0.028, 0.026), mat(f"{name}_nose", skin, 0.7), head, (0, -0.12, 0.14))
    eyes = []
    for s_ in (-1, 1):
        e = ell(f"{name}_eye{s_}", (0.016, 0.01, 0.018), mat("person_eye", "#1A1A1A"), head, (s_ * 0.045, -0.105, 0.18))
        eyes.append(e)
    if glasses:
        for s_ in (-1, 1):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.03, minor_radius=0.005, location=(0, 0, 0))
            g = bpy.context.active_object
            g.name = f"{name}_glass{s_}"
            H.link(g, mat("person_glasses", "#222222", 0.4), parent=head)
            g.location = (s_ * 0.045, -0.115, 0.18)
            g.rotation_euler = (R(90), 0, 0)
    cheeks = []
    for s_ in (-1, 1):
        c = ell(f"{name}_cheek{s_}", (0.045, 0.04, 0.045), m_sk, head, (s_ * 0.07, -0.085, 0.11))
        c.scale = (0.3, 0.3, 0.3)
        cheeks.append(c)
    fl = ell(name + "_flush", (0.122, 0.04, 0.05), mat("person_flush", "#E2574C", 0.7, alpha=0.6), head, (0, -0.085, 0.12))
    fl.scale = (0, 0, 0)
    if cap:
        ell(name + "_cap", (0.13, 0.13, 0.06), mat(f"{name}_cap", cap, 0.6), head, (0, 0, 0.26))
        box(name + "_capb", (0.08, 0.06, 0.01), mat(f"{name}_cap", cap, 0.6), head, (0, -0.14, 0.24))
    return dict(root=root, body=body, torso=torso, head=head, armL=arms["L"], armR=arms["R"], cheeks=cheeks,
                flush=fl, eyes=eyes)


def person_idle(p, f0, f1, seed=1, sway=1.0, every=6):
    """路人常駐小動作：呼吸、身左右輕擺（車廂搖）、頭偶爾轉。"""
    rnd = random.Random(seed)
    ph = rnd.uniform(0, 6.28)
    for f in range(f0, f1 + 1, every):
        t = f / 24
        key(p["torso"], "rotation_euler", f, [R(1.5 * math.sin(t * 1.3 + ph)), R(sway * 2.5 * math.sin(t * 0.9 + ph)), 0])


def person_head(p, ks):
    """ks＝[(格, 轉頭度數, 低頭度數)]（正＝向角色左轉）。"""
    for f, yaw, pitch in ks:
        key(p["head"], "rotation_euler", f, [R(pitch), 0, R(yaw)])


def person_hold_breath(p, f0, f1=None, puff=1.0):
    """屏住氣：兩邊面珠脹大、面紅；f1 之後放返（唔畀就一直屏）。"""
    for c in p["cheeks"]:
        key(c, "scale", f0 - 1, [0.3, 0.3, 0.3])
        key(c, "scale", f0 + 6, [1.1 * puff, 1.1 * puff, 1.0 * puff], "BACK", "EASE_OUT")
        for k, f in enumerate(range(f0 + 12, (f1 or f0 + 600), 10)):
            v = puff * (1.08 + 0.05 * math.sin(k * 1.3))
            key(c, "scale", f, [v, v, v * 0.95])
        if f1:
            key(c, "scale", f1, [1.1 * puff] * 3)
            key(c, "scale", f1 + 5, [0.3, 0.3, 0.3])
    key(p["flush"], "scale", f0 - 1, [0, 0, 0])
    key(p["flush"], "scale", f0 + 8, [1, 1, 1])
    if f1:
        key(p["flush"], "scale", f1, [1, 1, 1])
        key(p["flush"], "scale", f1 + 6, [0, 0, 0])


def person_eyes_pop(p, f, dur=24):
    """眼凸：兩隻眼即刻變大（卡通驚），dur 格後縮返。"""
    for e in p["eyes"]:
        key(e, "scale", f - 1, [1, 1, 1])
        key(e, "scale", f + 2, [1.9, 1.9, 1.9], "BACK", "EASE_OUT")
        key(e, "scale", f + dur, [1.9, 1.9, 1.9])
        key(e, "scale", f + dur + 5, [1, 1, 1])


def person_arm(p, side, ks):
    """ks＝[(格, 向前舉度數, 向外張度數)]。"""
    s_ = 1 if side == "L" else -1
    for f, fw, out in ks:
        key(p["arm" + side], "rotation_euler", f, [R(fw), R(s_ * out), 0])


def sit_kw(seat_h=0.38, fwd=0.22, spread=0.03, **extra):
    """mascot 坐喺櫈（座位高 seat_h，root 喺地面）：hips 落到座位、腳踭踩地。return pose kw（可以加其他關節）。"""
    hz = -(M.HIPS_Z - seat_h - 0.1)
    kw = dict(hips_loc=(0, 0.02, hz), spine=(-4, 0, 0), skirt=(-28, 0, 0), skirt_s=(1.1, 1.1, 0.7),
              footL=(HIP_J.x + spread, -fwd - 0.12, ANKLE_Z), footR=(-HIP_J.x - spread, -fwd - 0.12, ANKLE_Z))
    kw.update(extra)
    return kw


def big_digit(name, text, loc, f_on, f_off, size=0.7, col="#F28900", rot=(90, 0, 0), parent=None):
    """倒數大字（3D 字、橙色、深藍描邊感嘅厚度）：f_on 彈出（過衝）、f_off 縮走。rot 令佢面向鏡頭。"""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = size * 0.08
    cu.bevel_depth = size * 0.015
    cu.size = size
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat(f"digit_{col}", col, 0.4, emit=col, strength=0.35))
    o.parent = parent
    o.location = loc
    o.rotation_euler = tuple(R(v) for v in rot)
    # 每粒 key 喺唔同格（同一格 key 兩次會變兩粒 key，之後嘅值會錯）
    f_off = max(f_off, f_on + 5)
    ks = {0: 0.0, f_on - 1: 0.0, f_on: 0.3, min(f_on + 4, f_off - 2): 1.15}
    for f, v in ((f_on + 7, 1.0), (f_off - 2, 1.0)):
        if f not in ks and f < f_off and f > f_on:
            ks[f] = v
    ks[f_off] = 0.0
    for f in sorted(ks):
        ip = "CONSTANT" if ks[f] == 0.0 and f < f_on else ("BACK" if f == f_on else None)
        key(o, "scale", f, [ks[f]] * 3, ip, "EASE_OUT" if ip == "BACK" else None)
    key(o, "rotation_euler", f_on, [R(rot[0]), R(rot[1]), R(rot[2] - 12)])
    key(o, "rotation_euler", min(f_on + 6, f_off - 1), [R(rot[0]), R(rot[1]), R(rot[2] + 4)])
    key(o, "rotation_euler", f_off, [R(rot[0]), R(rot[1]), R(rot[2])])
    return o
