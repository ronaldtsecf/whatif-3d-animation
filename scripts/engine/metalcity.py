# 共用庫（metalcity.py）：ep02「如果香港所有金屬一夜之間變晒鈉」加（2026-11-27）。只係加新函數，唔改舊函數。
# 會變身嘅金屬材質（原色 → 鈉銀光 → 氧化變暗）、公屋走廊同門、鎖匙／蝴蝶結、膠刀、茶壺、抹布、
# 鈉骨遮、火花噴泉、煙花、落雨、NaOH 水氹、pH 紙、O₂ 分子、厚膠手套、路人手套、黑口黑面烏雲、軟咗嘅長櫈。
# 安全標記：鈉造、會近口面嘅細件（鎖匙、蝴蝶結、茶壺、遮骨、門柄）同 NaOH 水氹都 mark_hazard；
#   大佈景（欄杆、燈柱）唔標（同乾冰山一樣），要量就自己喺 _body 標。
import bpy
import bmesh
import math
import random
from mathutils import Vector

import mascot as M
import harbour as H
import fx as FX
import comedy as C

R = math.radians
key = M.key


# ================================================================ 會變身嘅金屬材質


def _ramp(nt, stops):
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for e, (pos, col) in zip(els, stops):
        e.position = pos
        e.color = H.hex2rgb(col)
    return ramp


def staged_metal_mat(name, base="#9AA3AD", rough=0.4, metallic=0.6):
    """一個材質三個樣：原本金屬色 →（shine）卡通鉻面鈉銀光 →（dull）氧化變暗（灰、有細斑）。
    用 metal_key(m, "shine"/"dull", 格, 0–1) key；兩個都 0＝原色。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    out = nt.nodes.get("Material Output")
    p0 = H._principled(m)
    p0.inputs["Base Color"].default_value = H.hex2rgb(base)
    p0.inputs["Roughness"].default_value = rough
    p0.inputs["Metallic"].default_value = metallic
    # 鈉銀光（同 fx.sodium_mat 一樣做法：反射方向揀色帶）
    p1 = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["From Min"].default_value = -1.0
    mapr.inputs["From Max"].default_value = 1.0
    r1 = _ramp(nt, [(0.0, "#3A3F47"), (0.4, "#767E89"), (0.48, "#BFC5CC"), (0.52, "#F4F6F8"), (0.6, "#848B95"),
                    (0.8, "#B9BFC6"), (1.0, "#E9ECEF")])
    nt.links.new(tc.outputs["Reflection"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], r1.inputs["Fac"])
    nt.links.new(r1.outputs["Color"], p1.inputs["Base Color"])
    ek = "Emission Color" if "Emission Color" in p1.inputs else "Emission"
    nt.links.new(r1.outputs["Color"], p1.inputs[ek])
    p1.inputs["Emission Strength"].default_value = 0.35
    p1.inputs["Metallic"].default_value = 0.35
    p1.inputs["Roughness"].default_value = 0.2
    # 氧化變暗：灰色、細斑、霧面
    p2 = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 22.0
    # ep02 v2：暗啲、對比大啲（審片：「慢慢變暗」睇唔出）
    r2 = _ramp(nt, [(0.3, "#4A4E55"), (0.55, "#62666C"), (0.78, "#8A877F")])
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], r2.inputs["Fac"])
    nt.links.new(r2.outputs["Color"], p2.inputs["Base Color"])
    p2.inputs["Roughness"].default_value = 0.9
    p2.inputs["Metallic"].default_value = 0.1
    mixA = nt.nodes.new("ShaderNodeMixShader")
    mixA.name = "mix_shine"
    mixA.inputs[0].default_value = 0.0
    nt.links.new(p0.outputs[0], mixA.inputs[1])
    nt.links.new(p1.outputs[0], mixA.inputs[2])
    mixB = nt.nodes.new("ShaderNodeMixShader")
    mixB.name = "mix_dull"
    mixB.inputs[0].default_value = 0.0
    nt.links.new(mixA.outputs[0], mixB.inputs[1])
    nt.links.new(p2.outputs[0], mixB.inputs[2])
    nt.links.new(mixB.outputs[0], out.inputs["Surface"])
    m.diffuse_color = H.hex2rgb(base)
    return m


def metal_key(m, which, f, v, interp=None):
    """which＝"shine"（變鈉銀光）／"dull"（氧化變暗）；v 0–1。"""
    inp = m.node_tree.nodes["mix_" + which].inputs[0]
    inp.default_value = v
    inp.keyframe_insert("default_value", frame=f)
    if interp:
        ad = m.node_tree.animation_data
        for fc in getattr(ad.action, "fcurves", []) if ad and ad.action else []:
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - f) < 0.5:
                    kp.interpolation = interp


def metal_ramp(m, which, f0, f1, v0=0.0, v1=1.0):
    metal_key(m, which, max(0, f0), v0)
    metal_key(m, which, max(f0 + 1, f1), v1)


def objs_with_mat(*names):
    """搵出用緊某啲材質名嘅物件（例如維港嘅 "rail"、"lamp_post"、"bench_iron"）。"""
    out = []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.material_slots:
            mm = o.material_slots[0].material
            if mm is not None and mm.name.split(".")[0] in names:
                out.append(o)
    return out


def sodiumize(objs, name, base="#9AA3AD", f_shine=None, shine_len=6, f_dull=None, dull_len=30, start_shiny=False,
              sweep=None, bins=8, axis=0):
    """將一堆金屬物件換做會變身嘅材質。sweep＝(起點座標, 終點座標, 格數)：沿 axis（0＝x）由起點掃去終點，
    逐段（bins 段，每段一個材質）遲啲先變（銀光一浪浪掃過／一浪浪變暗）。start_shiny＝一開始已經係鈉銀光。
    return [材質...]。"""
    if not objs:
        return []
    groups = {}
    for o in objs:
        if sweep:
            a, b, n = sweep
            t = (o.matrix_world.to_translation()[axis] - a) / (b - a) if b != a else 0.0
            k = max(0, min(bins - 1, int(t * bins)))
        else:
            k = 0
        groups.setdefault(k, []).append(o)
    mats = []
    for k, objs_k in sorted(groups.items()):
        m = staged_metal_mat(f"{name}_{k}", base)
        off = int(sweep[2] * (k + 0.5) / bins) if sweep else 0
        if start_shiny:
            metal_key(m, "shine", 0, 1.0)
        if f_shine is not None:
            metal_ramp(m, "shine", f_shine + off, f_shine + off + shine_len)
        if f_dull is not None:
            if start_shiny or f_shine is not None:
                metal_key(m, "shine", 0 if start_shiny else f_shine + off + shine_len, 1.0)
            metal_ramp(m, "dull", f_dull + off, f_dull + off + dull_len)
        for o in objs_k:
            for sl in o.material_slots:
                sl.material = m
        mats.append(m)
    return mats


def sparkle_wave(objs, f0, frames, every=1, seed=3, size=0.06, name="swave"):
    """銀光一浪：每件物件喺佢輪到嗰格閃一粒星（星貼喺物件頂）。"""
    if not objs:
        return []
    xs = [o.matrix_world.to_translation().x for o in objs]
    a, b = min(xs), max(xs)
    out = []
    m = M._mat("star", M.COL["star"], 0.3, emit=1.6)
    for k, o in enumerate(objs):
        p = o.matrix_world.to_translation()
        t = (p.x - a) / (b - a) if b > a else 0.0
        f = f0 + int(t * frames)
        top = max((o.matrix_world @ Vector(c)).z for c in o.bound_box)
        bm = bmesh.new()
        M._badge(bm, M._star2d(size, size * 0.2, 4), 0.006)
        s = C._obj(f"{name}{k}", bm, m, None, (p.x, p.y - 0.06, top + 0.05), rot=(R(90), 0, 0), smooth=False)
        key(s, "scale", 0, [0, 0, 0], "CONSTANT")
        key(s, "scale", f - 1, [0, 0, 0])
        key(s, "scale", f + 3, [1.2] * 3)
        key(s, "scale", f + 9, [0, 0, 0])
        key(s, "rotation_euler", f, [R(90), 0, 0])
        key(s, "rotation_euler", f + 9, [R(90), R(60), 0])
        out.append(s)
    return out


# ================================================================ 厚膠手套（mascot）同路人手套


def rubber_gloves(ch, col="#FFC928"):
    """mascot 兩隻手換厚膠手套色（三個手形都換），手腕加一圈手套口。全片戴住：開鏡頭時叫一次。"""
    gm = H.mat("rubber_glove", col, rough=0.35, spec=0.6)
    cuffs = []
    for side in ("L", "R"):
        parent = None
        for o in ch.V["hand" + side].values():
            for i in range(len(o.data.materials)):
                o.data.materials[i] = gm
            parent = o.parent
        c = C.cyl(f"{ch.name}_gcuff{side}", 0.069, 0.05, gm, parent, (0, 0, -0.005), seg=18)
        cuffs.append(c)
    return cuffs


def person_gloves(p, col="#FFC928"):
    """make_person 路人：手同前臂換做黃色洗碗手套（茶餐廳伙記嗰種長手套）。"""
    gm = H.mat("dish_glove", col, rough=0.35, spec=0.6)
    nm = p["root"].name
    for side in ("L", "R"):
        for part in ("hand", "fore"):
            o = bpy.data.objects.get(f"{nm}_{part}{side}")
            if o is not None:
                for i in range(len(o.data.materials)):
                    o.data.materials[i] = gm


def grumpy_cloud(head, f0, f1, z=0.42, seed=5, name="grump"):
    """黑口黑面：頭頂一朵細烏雲（三嚿深灰煙）上下浮、間唔中閃一下細閃電。"""
    rnd = random.Random(seed)
    root = C.empty(name, head, (0, 0, z))
    md = FX.m_dark_smoke()
    out = [root]
    for k in range(3):
        o = FX._obj(f"{name}_p{k}", FX.mesh_puff(k), md, loc=((k - 1) * 0.09, 0, rnd.uniform(-0.01, 0.02)), parent=root)
        o.scale = (0.08, 0.06, 0.06)
        FX.alpha_key(o, f0, 0.0)
        FX.alpha_key(o, f0 + 4, 0.9)
        FX.alpha_key(o, f1 - 4, 0.9)
        FX.alpha_key(o, f1, 0.0)
        out.append(o)
    key(root, "scale", 0, [0, 0, 0], "CONSTANT")
    key(root, "scale", f0 - 1, [0, 0, 0], "CONSTANT")
    key(root, "scale", f0 + 3, [1, 1, 1], "BACK", "EASE_OUT")
    key(root, "scale", f1, [1, 1, 1])
    key(root, "scale", f1 + 1, [0, 0, 0], "CONSTANT")
    for f in range(f0, f1, 6):
        key(root, "location", f, [0, 0, z + 0.015 * math.sin(f * 0.5)])
    bolt_m = H.mat("grump_bolt", "#FFE873", emit="#FFE873", strength=3.0)
    bm = bmesh.new()
    pts = [(0, 0), (0.03, -0.05), (0.0, -0.05), (0.025, -0.11), (-0.015, -0.04), (0.012, -0.04)]
    vs = [bm.verts.new((x, 0, zz)) for x, zz in pts]
    bm.faces.new(vs)
    bo = C._obj(name + "_bolt", bm, bolt_m, root, (0.02, -0.02, -0.03), smooth=False)
    key(bo, "scale", 0, [0, 0, 0], "CONSTANT")
    for f in range(f0 + 8, f1 - 4, 14):
        key(bo, "scale", f - 1, [0, 0, 0], "CONSTANT")
        key(bo, "scale", f, [1, 1, 1], "CONSTANT")
        key(bo, "scale", f + 3, [0, 0, 0], "CONSTANT")
    out.append(bo)
    return out


# ================================================================ 公屋走廊同門


def make_door(name, loc, col="#A8432F", w=1.0, h=2.5, number=None, fu=True):
    """公屋門：門框＋門扇（喺門鉸 empty 下面，轉 hinge z 開門）＋鈉門柄＋鈉鎖（細嘢有 hazard 標記）。
    前面向 -Y，原點喺門底中間（牆面）。return dict(root, hinge, slab, handle, handle_pivot, lock, keyhole（世界座標））。"""
    root = H.empty(name, loc=loc)
    mf = H.mat("door_frame", "#D9D2C2", rough=0.7)
    ms = H.mat(f"door_{col}", col, rough=0.55)
    na = FX.sodium_mat()
    for x in (-w / 2 - 0.06, w / 2 + 0.06):
        H.link(H.add("cube", (x, -0.03, h / 2), (0.06, 0.05, h / 2 + 0.06)), mf, False, root)
    H.link(H.add("cube", (0, -0.03, h + 0.06), (w / 2 + 0.12, 0.05, 0.06)), mf, False, root)
    hinge = H.empty(name + "_hinge", loc=(-w / 2, -0.02, 0), parent=root)
    slab = H.add("cube", (w / 2, 0, h / 2), (w / 2 - 0.01, 0.035, h / 2))
    H.link(H.bevel(slab, 0.015, 2), ms, False, hinge)
    # 門板線
    for z in (0.55, 1.75):
        H.link(H.add("cube", (w / 2, -0.037, z), (w / 2 - 0.12, 0.004, 0.36)), H.mat(f"door_{col}_pn", col, rough=0.7),
               False, hinge)
    hp = H.empty(name + "_hpiv", loc=(w - 0.14, -0.05, 0.95), parent=hinge)
    handle = C.box(name + "_handle", (0.12, 0.025, 0.022), na, hp, (-0.11, -0.04, 0), bevel=0.01)
    C.cyl(name + "_hbase", 0.035, 0.04, na, hp, (0, -0.02, 0), rot=(R(90), 0, 0))
    M.mark_hazard(handle, "sodium")
    lock = C.cyl(name + "_lock", 0.032, 0.05, na, hinge, (w - 0.14, -0.06, 1.15), rot=(R(90), 0, 0))
    M.mark_hazard(lock, "sodium")
    C.box(name + "_slot", (0.004, 0.003, 0.016), H.mat("keyhole", "#1A1A1A"), hinge, (w - 0.14, -0.087, 1.15))
    if number:
        import chachaanteng as CCT
        CCT.text3d(name + "_no", number, (w / 2, -0.04, h - 0.25), 0.16, H.mat("door_no", "#F4E6B8", rough=0.5),
                   parent=hinge)
    if fu:
        # 揮春「福」（紅色菱形）
        fm = H.mat("fu_red", "#C8262B", rough=0.6)
        d = C.box(name + "_fu", (0.15, 0.003, 0.15), fm, hinge, (w / 2, -0.04, 1.62), rot=(0, R(45), 0))
        import chachaanteng as CCT
        CCT.text3d(name + "_fut", "福", (w / 2, -0.046, 1.56), 0.18, H.mat("fu_gold", "#FFD24A", emit="#FFD24A",
                                                                          strength=0.2), parent=hinge)
    bpy.context.view_layer.update()
    kh = lock.matrix_world.to_translation() + Vector((0, -0.03, 0))
    return dict(root=root, hinge=hinge, slab=slab, handle=handle, handle_pivot=hp, lock=lock, keyhole=kh, w=w, h=h)


def build_corridor(name="corr", doors=((0.0, "12A", "#A8432F"), (2.6, "12B", "#2F6B8E"))):
    """公屋走廊：綠色紙皮石牆腳、米色牆、灰白地磚、光管、門（make_door）。牆面喺 y=0.6，鏡頭喺 -Y 望入去。
    return dict(doors=[...], wall_y)。"""
    sc = bpy.context.scene
    world = bpy.data.worlds.new(name + "_world")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = H.hex2rgb("#EEF2F0")
    bg.inputs["Strength"].default_value = 0.4
    WY = 0.6
    import chachaanteng as CCT
    CCT._checker_floor(name + "_floor", size=(16, 8), c1="#D3D0C8", c2="#BDB9AF", scale=40.0)
    H.link(H.add("cube", (0, WY + 0.05, 1.7), (9, 0.05, 1.7)), H.mat("corr_wall", "#EFE6D2", rough=0.9))
    H.link(H.add("cube", (0, WY - 0.005, 0.5), (9, 0.01, 0.5)), H.mat("corr_tile", "#7FB8A0", rough=0.5))
    H.link(H.add("cube", (0, WY - 0.012, 1.0), (9, 0.012, 0.02)), H.mat("corr_trim", "#3E8E6E", rough=0.5))
    H.link(H.add("cube", (0, 0, 3.4), (9, 4, 0.05)), H.mat("corr_ceil", "#F7F6F1", rough=0.9))
    # 光管
    for x in (-2.2, 1.3, 4.6):
        H.link(H.add("cube", (x, 0.0, 3.3), (0.6, 0.05, 0.03)), H.mat("tube_light", "#FFFFFF", emit="#FFFDF2",
                                                                       strength=3.0))
    # 走廊外邊矮牆（鏡頭後面，望唔到）＋ 一盆植物、鞋櫃
    pot = H.add("cyl", (-1.3, WY - 0.25, 0.2), (0.16, 0.16, 0.2), vertices=16)
    H.link(pot, H.mat("pot", "#B5653A", rough=0.8), True)
    for k in range(5):
        a = k * 1.25
        lf = H.add("sphere", (-1.3 + 0.08 * math.cos(a), WY - 0.25 + 0.08 * math.sin(a), 0.55 + 0.05 * k),
                   (0.07, 0.07, 0.2), segments=12, ring_count=8)
        lf.rotation_euler = (R(20 * math.cos(a)), R(20 * math.sin(a)), 0)
        H.link(lf, H.mat("plant", "#4E9A4A", rough=0.7), True)
    H.link(H.bevel(H.add("cube", (1.3, WY - 0.2, 0.3), (0.35, 0.16, 0.3)), 0.02, 2), H.mat("shoe_rack", "#8D6E52", 0.7))
    out = []
    for k, (x, no, col) in enumerate(doors):
        out.append(make_door(f"{name}_door{k}", (x, WY, 0.0), col=col, number=no))
    # 燈
    for k, (loc, e) in enumerate((((0.5, -1.6, 3.0), 160), ((-2.5, -0.5, 3.1), 60), ((3.5, -0.8, 3.1), 70))):
        ld = bpy.data.lights.new(f"{name}_area{k}", "AREA")
        ld.energy = e
        ld.size = 2.5
        ld.color = (1.0, 0.98, 0.94)
        lo = bpy.data.objects.new(f"{name}_area{k}", ld)
        sc.collection.objects.link(lo)
        lo.location = loc
    sun_d = bpy.data.lights.new(name + "_sun", "SUN")
    sun_d.energy = 1.2
    sun = bpy.data.objects.new(name + "_sun", sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (R(55), 0, R(-30))
    return dict(doors=out, wall_y=WY)


# ================================================================ 道具：鎖匙、蝴蝶結、膠刀、茶壺、抹布、膠鉗


def make_key(name="key", s=1.0):
    """鈉鎖匙（大過真嘅，卡通比例）：圈＋匙身＋齒。原點喺匙尖，匙身沿本地 +Z 去匙圈。hazard 標記。"""
    root = H.empty(name)
    na = FX.sodium_mat()
    bpy.ops.mesh.primitive_torus_add(major_radius=0.045 * s, minor_radius=0.014 * s, major_segments=20,
                                     minor_segments=8)
    ring = bpy.context.active_object
    ring.name = name + "_ring"
    H.link(ring, na, True, root)
    ring.location = (0, 0, 0.16 * s)
    ring.rotation_euler = (R(90), 0, 0)
    C.box(name + "_blade", (0.012 * s, 0.006 * s, 0.055 * s), na, root, (0, 0, 0.06 * s), bevel=0.003)
    for k, z in enumerate((0.03, 0.055, 0.08)):
        C.box(f"{name}_tooth{k}", (0.008 * s, 0.006 * s, 0.007 * s), na, root, (0.016 * s, 0, z * s))
    M.mark_hazard(root, "sodium")
    return root


def make_bow(name="bow", s=1.0):
    """鈉蝴蝶結：兩邊三角形瓣（左 lobes["L"]、右 lobes["R"]，各自喺自己 empty 下面，可以分開郁）＋中間結。
    原點喺中間結，瓣沿本地 ±X。return dict(root, L, R, knot)。"""
    root = H.empty(name)
    na = FX.sodium_mat()
    lobes = {}
    for side, sx in (("L", 1), ("R", -1)):
        piv = H.empty(f"{name}_{side}", parent=root)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.055 * s, radius2=0.008 * s, depth=0.1 * s)
        o = C._obj(f"{name}_lobe{side}", bm, na, piv, (sx * 0.055 * s, 0, 0), rot=(0, R(-sx * 90), 0))
        o.scale = (1.0, 0.45, 1.0)
        lobes[side] = piv
    knot = C.ell(name + "_knot", (0.03 * s, 0.024 * s, 0.032 * s), na, root)
    M.mark_hazard(root, "sodium")
    return dict(root=root, L=lobes["L"], R=lobes["R"], knot=knot)


def make_plastic_knife(name="pknife"):
    """膠刀（橙柄、淺藍刀身）：原點喺手柄中間，刀身沿本地 -Z（同 carry 嘅手指方向一致）。"""
    root = H.empty(name)
    C.box(name + "_grip", (0.016, 0.01, 0.05), H.mat("pk_grip", "#F28900", 0.5), root, (0, 0, 0), bevel=0.006)
    bm = bmesh.new()
    pts = [(-0.016, -0.05), (0.016, -0.05), (0.02, -0.16), (0.0, -0.2), (-0.012, -0.17)]
    vs = [bm.verts.new((x, 0, z)) for x, z in pts]
    bm.faces.new(vs)
    o = C._obj(name + "_blade", bm, H.mat("pk_blade", "#CFE7F5", 0.3), root, smooth=False, solid=0.006)
    return root


def make_teapot(name="teapot", m=None, s=1.0):
    """不鏽鋼茶壺（茶餐廳嗰種）：壺身（lathe）、壺嘴、手柄、蓋。m＝材質（預設 staged_metal_mat，可以 key 變暗）。
    原點喺壺底中間，壺嘴向本地 -X。hazard 標記（鈉）。return (root, 材質)。"""
    m = m or staged_metal_mat(name + "_m", "#C9CED4", rough=0.25, metallic=0.9)
    root = H.empty(name)
    bm = bmesh.new()
    prof = [(0.0, 0.0), (0.085, 0.0), (0.105, 0.04), (0.11, 0.09), (0.095, 0.14), (0.06, 0.165), (0.0, 0.17)]
    M._lathe(bm, [(r * s, z * s) for r, z in prof], seg=28)
    body = C._obj(name + "_body", bm, m, root)
    C.tube(name + "_spout", [(-0.09 * s, 0, 0.05 * s), (-0.15 * s, 0, 0.1 * s), (-0.19 * s, 0, 0.15 * s)], 0.016 * s, m,
           root, taper=0.4)
    C.tube(name + "_handle", [(0.095 * s, 0, 0.13 * s), (0.16 * s, 0, 0.12 * s), (0.17 * s, 0, 0.06 * s),
                              (0.1 * s, 0, 0.04 * s)], 0.012 * s, m, root)
    C.cyl(name + "_lid", 0.062 * s, 0.015 * s, m, root, (0, 0, 0.172 * s), r2=0.05 * s)
    C.ell(name + "_knob", (0.016 * s,) * 3, m, root, (0, 0, 0.19 * s))
    M.mark_hazard(root, "sodium")
    return root, m


def make_cloth(name="cloth", col="#E9DDBD"):
    """抹布：扁扁一嚿、有皺。原點喺中間。"""
    bm = bmesh.new()
    M._ellipsoid(bm, (0.07, 0.03, 0.05), (0, 0, 0), seg=14, rings=8)
    rnd = random.Random(len(name))
    for v in bm.verts:
        v.co += Vector((rnd.uniform(-0.008, 0.008), rnd.uniform(-0.006, 0.006), rnd.uniform(-0.008, 0.008)))
    return C._obj(name, bm, H.mat("cloth_" + col, col, 0.95), None)


def plastic_tongs(name="ptongs", length=0.30, jaw=0.032, col="#3FA7D6"):
    """膠鉗（全部金屬都變咗鈉，所以用膠）：同 comedy.make_tongs 一樣形，臂同鉗口換膠色。"""
    root = C.make_tongs(name, length=length, jaw=jaw)
    pm = H.mat("ptong_" + col, col, 0.4)
    for o in root.children_recursive:
        if o.type == "MESH" and o.material_slots and o.material_slots[0].material.name.startswith("tong_metal"):
            o.material_slots[0].material = None
            o.data.materials.clear()
            o.data.materials.append(pm)
    return root


# ================================================================ 鈉骨遮、火花噴泉、煙花、落雨


def make_umbrella(name="umb", r=0.6, ribs=8, col="#F28900", col2="#FFFFFF", shaft=0.95):
    """鈉骨遮：木遮柄（唔係金屬）、遮布（橙白相間）、遮骨係鈉（hazard 標記）。原點喺手揸位，遮柄沿本地 +Z。
    top（empty，遮頂）scale xy 0.12 → 1 就係撐開。return dict(root, top, canopy, ribs（empty）, tips（top 本地座標）, r)。"""
    root = H.empty(name)
    wood = H.mat("umb_wood", "#8B5A2B", 0.6)
    C.cyl(name + "_shaft", 0.012, shaft, wood, root, (0, 0, shaft / 2))
    C.tube(name + "_hook", [(0, 0, 0.0), (0, 0, -0.08), (0.04, 0, -0.12), (0.075, 0, -0.08)], 0.014, wood, root)
    top = H.empty(name + "_top", loc=(0, 0, shaft), parent=root)
    cm1 = H.mat("umb_" + col, col, 0.7)
    cm2 = H.mat("umb_" + col2, col2, 0.7)
    bm = bmesh.new()
    hgt = r * 0.38
    tip = bm.verts.new((0, 0, 0))
    rim = [bm.verts.new((r * math.cos(2 * math.pi * k / (ribs * 2)), r * math.sin(2 * math.pi * k / (ribs * 2)),
                         -hgt)) for k in range(ribs * 2)]
    for k in range(ribs * 2):
        f = bm.faces.new([tip, rim[k], rim[(k + 1) % (ribs * 2)]])
        f.material_index = k % 2
    me = bpy.data.meshes.new(name + "_canopy")
    bm.to_mesh(me)
    bm.free()
    can = bpy.data.objects.new(name + "_canopy", me)
    bpy.context.scene.collection.objects.link(can)
    me.materials.append(cm1)
    me.materials.append(cm2)
    can.parent = top
    md = can.modifiers.new("sol", "SOLIDIFY")
    md.thickness = 0.008
    rib_root = H.empty(name + "_ribs", parent=top)
    na = FX.sodium_mat()
    tips = []
    for k in range(ribs):
        a = 2 * math.pi * k / ribs
        p1 = Vector((r * 1.02 * math.cos(a), r * 1.02 * math.sin(a), -hgt * 1.02 - 0.012))
        C.tube(f"{name}_rib{k}", [(0, 0, -0.012), tuple(p1)], 0.008, na, rib_root)
        C.ell(f"{name}_ribtip{k}", (0.014,) * 3, na, rib_root, tuple(p1))
        tips.append(p1)
    C.ell(name + "_ferrule", (0.016, 0.016, 0.05), na, top, (0, 0, 0.03))
    M.mark_hazard(rib_root, "sodium")
    M.mark_hazard(bpy.data.objects[name + "_ferrule"], "sodium")
    return dict(root=root, top=top, canopy=can, ribs=rib_root, tips=tips, r=r, hgt=hgt)


def umbrella_open(u, f0, f1):
    key(u["top"], "scale", 0, [0.12, 0.12, 1.3], "CONSTANT")
    key(u["top"], "scale", f0, [0.12, 0.12, 1.3])
    key(u["top"], "scale", f1, [1, 1, 1], "BACK", "EASE_OUT")


def _spark_mat(col):
    return H.fade_mat("fx_spark_" + col.strip("#"), col, emit=col, strength=8.0, alpha=1.0)


def spark_fountain(path, f0, f1, per=3, speed=(1.6, 2.6), spread=0.45, life=12, size=0.018, cols=("#FFD54A", "#FFF2B0"),
                   seed=1, up=Vector((0, 0, 1)), g=-6.0, name="spk"):
    """火花噴泉：由 path(f) 一路向上噴金黃火星（有重力、拉長、淡出）。全部向上：鏡頭前面唔會飛埋塊面。"""
    rnd = random.Random(seed)
    me = FX.mesh_ico(1)
    out = []
    i = 0
    for f in range(f0, f1):
        for _ in range(per):
            p0 = path(f) + Vector((rnd.uniform(-0.02, 0.02), rnd.uniform(-0.02, 0.02), 0))
            a = rnd.uniform(0, math.tau)
            sp = rnd.uniform(*speed)
            v = Vector(up).normalized() * sp + Vector((math.cos(a), math.sin(a), 0)) * sp * spread * rnd.uniform(0.3, 1)
            o = FX._obj(f"{name}_{seed}_{i}", me, _spark_mat(rnd.choice(cols)))
            L = int(life * rnd.uniform(0.7, 1.2))
            s = size * rnd.uniform(0.6, 1.3)
            for k in range(0, L + 1, 2):
                t = k / 24.0
                p = p0 + v * t + Vector((0, 0, 0.5 * g * t * t))
                FX.loc_key(o, f + k, p)
                vel = v + Vector((0, 0, g * t))
                stretch = 1.0 + 3.0 * min(1.0, vel.length / 3.0)
                FX.scale_key(o, f + k, (s, s, s * stretch))
                FX.alpha_key(o, f + k, 1.0 - (k / L) ** 2)
                o.rotation_mode = "QUATERNION"
                o.rotation_quaternion = vel.normalized().to_track_quat("Z", "Y")
                o.keyframe_insert("rotation_quaternion", frame=f + k)
            FX.scale_key(o, f - 1, 0, "CONSTANT")
            FX.scale_key(o, f + L + 1, 0, "CONSTANT")
            out.append(o)
            i += 1
    return out


def fireworks(center, f, r=3.0, n=40, life=26, col="#FFD24A", col2="#FFF4C2", seed=1, size=0.09, g=-2.5,
              name="fw", trail=True):
    """一個煙花：中心閃一下 → n 粒火星向四面射出（ease-out，慢慢跌）→ 淡出。r＝爆開半徑（米）。"""
    rnd = random.Random(seed)
    c = Vector(center)
    me = FX.mesh_ico(1)
    out = []
    core = FX._obj(f"{name}_core_{seed}", FX.mesh_ico(2), _spark_mat(col2), loc=c)
    FX.scale_key(core, f - 1, 0, "CONSTANT")
    FX.scale_key(core, f, r * 0.08)
    FX.scale_key(core, f + 3, r * 0.16)
    FX.scale_key(core, f + 7, 0)
    out.append(core)
    for k in range(n):
        # 球面均勻分佈（黃金角）
        zz = 1 - 2 * (k + 0.5) / n
        rr = math.sqrt(max(0.0, 1 - zz * zz))
        a = k * 2.39996 + rnd.uniform(-0.1, 0.1)
        d = Vector((rr * math.cos(a), rr * math.sin(a), zz))
        R_ = r * rnd.uniform(0.85, 1.1)
        o = FX._obj(f"{name}_{seed}_{k}", me, _spark_mat(col if k % 3 else col2))
        o.rotation_mode = "QUATERNION"
        L = int(life * rnd.uniform(0.85, 1.15))
        for j in range(0, L + 1, 2):
            t = j / L
            e = 1 - (1 - t) ** 3
            p = c + d * R_ * e + Vector((0, 0, g * (t ** 2) * r * 0.25))
            FX.loc_key(o, f + j, p)
            v = d * (3 * (1 - t) ** 2) + Vector((0, 0, g * 2 * t * 0.25))
            st = 1.0 + (2.8 * (1 - t) if trail else 0)
            FX.scale_key(o, f + j, (size, size, size * st))
            o.rotation_quaternion = v.normalized().to_track_quat("Z", "Y") if v.length > 1e-4 else o.rotation_quaternion
            o.keyframe_insert("rotation_quaternion", frame=f + j)
            FX.alpha_key(o, f + j, 1.0 if t < 0.55 else max(0.0, 1 - (t - 0.55) / 0.45))
        FX.scale_key(o, f - 1, 0, "CONSTANT")
        FX.scale_key(o, f + L + 1, 0, "CONSTANT")
        out.append(o)
    return out


def rain(center, size_xy, f0, f1, n=140, z_top=4.0, z_ground=1.0, period=8, seed=2, name="rain", slant=(0.15, 0.0),
         f_fade=None):
    """落雨：n 條雨絲（池，循環用），喺 center 附近 size_xy 範圍由 z_top 跌落 z_ground，每 period 格一轉。
    f_fade＝之後雨停（每條跌完嗰轉就收）。"""
    rnd = random.Random(seed)
    m = H.fade_mat("fx_rain", "#CFE6F5", emit="#E6F3FF", strength=0.4, alpha=0.55, rough=0.2)
    me = FX.mesh_ico(1)
    cx, cy = center
    sx, sy = size_xy
    out = []
    end = f1 if f_fade is None else min(f1, f_fade)
    for k in range(n):
        o = FX._obj(f"{name}_{seed}_{k}", me, m)
        o.scale = (0.006, 0.006, 0.09)
        x, y = cx + rnd.uniform(-sx / 2, sx / 2), cy + rnd.uniform(-sy / 2, sy / 2)
        ph = rnd.randint(0, period - 1)
        p = period + rnd.randint(-1, 2)
        f = f0 + ph
        FX.scale_key(o, 0, 0, "CONSTANT")
        FX.scale_key(o, f - 1, 0, "CONSTANT")
        FX.scale_key(o, f, (0.006, 0.006, 0.09), "CONSTANT")
        while f < end:
            FX.loc_key(o, f, (x, y, z_top), "LINEAR")
            FX.loc_key(o, f + p - 1, (x + slant[0], y + slant[1], z_ground), "LINEAR")
            f += p
        FX.scale_key(o, f, 0, "CONSTANT")
        out.append(o)
    return out


def splash_at(p, f, n=6, seed=1, size=0.02, name="spl"):
    """雨滴打中：幾粒細水花彈開（淡出）。"""
    rnd = random.Random(seed)
    me = FX.mesh_ico(1)
    out = []
    for k in range(n):
        o = FX._obj(f"{name}_{seed}_{k}", me, FX.m_spray())
        a = rnd.uniform(0, math.tau)
        d = Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(0.04, 0.1)
        P = Vector(p)
        FX.scale_key(o, f - 1, 0, "CONSTANT")
        FX.loc_key(o, f, P)
        FX.scale_key(o, f, size)
        FX.loc_key(o, f + 3, P + d + Vector((0, 0, 0.05)))
        FX.loc_key(o, f + 6, P + d * 1.5)
        FX.alpha_key(o, f, 1.0)
        FX.alpha_key(o, f + 6, 0.0)
        FX.scale_key(o, f + 7, 0, "CONSTANT")
        out.append(o)
    return out


# ================================================================ 雨停之後：NaOH 水氹、pH 紙、O₂ 分子


def make_puddle(name, loc, r=0.5, seed=1, crust=True, aspect=0.7):
    """NaOH 水氹：唔規則扁圓（反光、帶少少藍）＋白色鹼漬邊。hazard 標記（naoh）。原點喺地面。"""
    rnd = random.Random(seed)
    root = H.empty(name, loc=loc)
    n = 28
    radii = []
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    for k in range(n):
        a = 2 * math.pi * k / n
        radii.append(r * (1 + 0.18 * math.sin(2 * a + ph[0]) + 0.1 * math.sin(3 * a + ph[1]) + 0.06 * math.sin(5 * a + ph[2])))

    def disk(nm, scale, z, mm):
        bm = bmesh.new()
        c = bm.verts.new((0, 0, z))
        vs = [bm.verts.new((radii[k] * scale * math.cos(2 * math.pi * k / n),
                            radii[k] * scale * aspect * math.sin(2 * math.pi * k / n), z)) for k in range(n)]
        for k in range(n):
            bm.faces.new([c, vs[k], vs[(k + 1) % n]])
        return C._obj(nm, bm, mm, root, smooth=True)
    if crust:
        disk(name + "_crust", 1.12, 0.004, H.mat("naoh_crust", "#F1EFE8", rough=0.9))
    wm = H.mat("naoh_puddle", "#A9C3CF", rough=0.04, metallic=0.0, spec=1.0, emit="#BFD5DE", strength=0.08)
    pud = disk(name + "_w", 1.0, 0.008, wm)
    M.mark_hazard(pud, "naoh")
    return dict(root=root, water=pud, r=r)


def make_ph_paper(name="ph"):
    """pH 紙條（黃色，可以 key 變色）：原點喺上端，紙條沿本地 -Z 落去。return (obj, 材質)。"""
    m = H.mat(name + "_m", "#F2C94C", rough=0.85)
    o = C.box(name, (0.016, 0.002, 0.07), m, None, (0, 0, 0))
    o.data.transform(__import__("mathutils").Matrix.Translation((0, 0, -0.07)))
    return o, m


def ph_turn(m, f, col="#4B2A84", dur=8):
    """pH 紙由下而上變色（簡化：成條 dur 格內變）。"""
    p = m.node_tree.nodes.get("Principled BSDF")
    inp = p.inputs["Base Color"]
    inp.keyframe_insert("default_value", frame=f)
    inp.default_value = H.hex2rgb(col)
    inp.keyframe_insert("default_value", frame=f + dur)


def o2_molecule(name, r=0.05, parent=None, loc=(0, 0, 0)):
    """O₂ 分子：兩粒紅波（O=O）。原點喺中間。"""
    root = H.empty(name, loc=loc, parent=parent)
    m = H.mat("oxy_red", "#E0463A", rough=0.35, spec=0.7)
    for sx in (-1, 1):
        C.ell(f"{name}_o{sx}", (r, r, r), m, root, (sx * r * 0.75, 0, 0))
    return root


# ================================================================ 軟咗嘅長櫈（鈉櫈腳）


def sag_bench(root, f0, f1, drop=0.22, tilt=6.0):
    """海旁長櫈（harbour.make_bench）鐵腳變軟：櫈面慢慢坐低 drop 米（落地嘅櫈腳壓扁、底仍然貼地），少少側。
    櫈腳材質係 bench_iron 或者 sodiumize 換咗嘅（名以 bench 開頭）。return [櫈腳]。"""
    legs = []
    for o in root.children:
        if o.type != "MESH" or not o.material_slots or o.material_slots[0].material is None:
            continue
        mn = o.material_slots[0].material.name
        if mn.startswith("bench_iron") or mn.startswith("bench_na"):
            legs.append(o)
    base = Vector(root.location)
    e = Vector(root.rotation_euler)
    key(root, "location", f0, list(base))
    key(root, "location", f1, list(base - Vector((0, 0, drop))), "BEZIER", "EASE_IN")
    key(root, "rotation_euler", f0, list(e))
    key(root, "rotation_euler", f1, [e.x, R(tilt), e.z], "BEZIER", "EASE_IN")
    out = []
    for o in legs:
        zs = [c[2] for c in o.bound_box]
        lo = min(zs) * o.scale.z + o.location.z
        hi = max(zs) * o.scale.z + o.location.z
        if lo > 0.05:            # 唔係落地嘅（橫條）
            continue
        h = hi - lo
        nh = max(0.02, hi - drop)
        key(o, "scale", f0, list(o.scale))
        key(o, "location", f0, list(o.location))
        key(o, "scale", f1, [o.scale.x * 1.3, o.scale.y * 1.3, o.scale.z * nh / h], "BEZIER", "EASE_IN")
        key(o, "location", f1, [o.location.x, o.location.y, o.location.z + (drop + hi) / 2 - (lo + hi) / 2],
            "BEZIER", "EASE_IN")
        out.append(o)
    return out


# ================================================================ 同一個鏡頭用兩個場景


def build_at_offset(builder, offset, name="offset_root", keep_world=True, drop_suns=True, **kw):
    """喺同一個 Blender 場景（同一個鏡頭）放第二個場景：叫 builder(**kw)（例如 chachaanteng.build），
    新砌嘅頂層物件全部掛喺一個放喺 offset 嘅 empty 下面（世界座標 = offset + 原本座標）。
    keep_world＝保留之前嘅天空（唔俾 builder 換走）；drop_suns＝刪走 builder 加嘅太陽燈（太陽唔理位置，會照到另一個場景）。
    return (builder 回傳, root)。"""
    sc = bpy.context.scene
    w0 = sc.world
    before = set(bpy.data.objects)
    res = builder(**kw)
    root = H.empty(name, loc=offset)
    new = [o for o in bpy.data.objects if o not in before and o is not root]
    for o in new:
        if drop_suns and o.type == "LIGHT" and o.data.type == "SUN":
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        if o.parent is None:
            o.parent = root
    if keep_world and w0 is not None:
        sc.world = w0
    return res, root


def wreck_promenade(f_end=600, seed=3, flames_until=None, stump_col="#7E8187"):
    """雨停之後嘅維港海旁（叫咗 harbour.build 之後用）：鈉欄杆、燈柱燒晒 → 淨返矮樁（灰、白色鹼漬），
    長櫈冇咗腳（櫈面跌落地）。flames_until＝格數：樁頂仲有細火，嗰格熄（之後冒煙）。return dict(stumps=[位置])。"""
    rnd = random.Random(seed)
    sm = H.mat("stump_na", stump_col, rough=0.9)
    cm = H.mat("naoh_crust", "#F1EFE8", rough=0.9)
    stumps = []
    for o in objs_with_mat("rail", "lamp_post"):
        p = o.matrix_world.to_translation()
        if o.dimensions.x > 1.0:              # 橫欄杆：冇咗
            o.hide_render = True
            o.scale = (0, 0, 0)
            continue
        z0 = 1.0
        r = max(o.dimensions.x, 0.07) / 2
        h = rnd.uniform(0.06, 0.16)
        o.hide_render = True
        o.scale = (0, 0, 0)
        s = C.cyl(o.name + "_stump", r * 1.2, h, sm, None, (p.x, p.y, z0 + h / 2), r2=r * 0.8, seg=12)
        C.cyl(o.name + "_crust", r * 2.2, 0.01, cm, None, (p.x, p.y, z0 + 0.005), seg=14)
        stumps.append(Vector((p.x, p.y, z0 + h)))
    # 燈泡（燈柱燒咗，燈泡跌咗落地）
    for o in bpy.data.objects:
        if o.type == "MESH" and o.material_slots and o.material_slots[0].material is not None and \
                o.material_slots[0].material.name.split(".")[0] == "lamp":
            p = o.matrix_world.to_translation()
            o.location = (p.x + 0.4, p.y - 0.3, 1.0 + 0.2)
    if flames_until:
        for k, p in enumerate(stumps):
            if abs(p.x) < 9 and k % 2 == 0:
                FX.flame(lambda f, p=p: p, 1, flames_until, size=0.12, seed=200 + k, light_energy=10)
                FX.smoke_stream(lambda f, p=p: p + Vector((0, 0, 0.1)), flames_until - 4, f_end, every=6, life=40,
                                rise=0.9, size=0.08, seed=300 + k, mat=FX.m_dark_smoke(), peak=0.6)
    return dict(stumps=stumps)


# ================================================================ mascot 小工具（喺 finish_mascot 之後叫）


def suppress_blinks(ch, ranges):
    """大眼表情（shock_O、eye_size > 1）嗰幾格唔好眨眼（教訓：放大咗嘅眼再眨會壓到似切開）。
    ranges＝[(f0, f1), ...]；將 add_life 喺呢啲範圍（前後多 4 格）嘅眨眼 key 拉返做 1。要喺 finish_mascot 之後叫。"""
    for side in ("L", "R"):
        o = ch.L["eye" + side]
        for i in range(3):
            fc = M._fcurve(o, "scale", i, create=False)
            if fc is None:
                continue
            for kp in fc.keyframe_points:
                f = kp.co[0]
                if any(a - 4 <= f <= b + 4 for a, b in ranges):
                    kp.co[1] = 1.0
                    kp.handle_left[1] = 1.0
                    kp.handle_right[1] = 1.0
            fc.update()


def follow_upright(ch, obj, side, f0, f1, off=(0, 0, 0), rot=(0, 0, 0)):
    """道具跟住手嘅位置（逐格 key location），但方向固定（例如遮要企直、茶壺唔好打側）。要喺 finish_mascot 之後叫。"""
    sc = bpy.context.scene
    M._update_all()
    hand = ch.L["hand" + side]
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        p = hand.matrix_world.to_translation() + Vector(off)
        key(obj, "location", f, list(p))
    key(obj, "rotation_euler", f0, [R(v) for v in rot])
    key(obj, "rotation_euler", f1, [R(v) for v in rot])
