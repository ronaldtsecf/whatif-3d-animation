# 共用庫（harbour.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 維港場景（由 scene.py 抽出嚟改寫成函數，俾八個鏡頭共用）
# 座標：尖沙咀海旁喺 y<0（地面 z=1.0），海面 z≈0，對岸（港島）喺 y≈54 之後。
# 鏡頭預設由 -Y 望去 +Y（即由尖沙咀望港島）。
import bpy
import bmesh
import math
import random
from mathutils import Vector

# ---------------------------------------------------------------- 顏色／材質工具


def hex2rgb(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c) + (1.0,)


C = {
    "orange": "#F28900", "orange_deep": "#D87600", "orange_soft": "#FDE4D3",
    "navy": "#0E1F3D", "cream": "#FBEEDA", "steel": "#7FA3C0", "indigo": "#2D4185",
    "gold": "#FFD24A", "yellow": "#FFE873", "paper": "#F7F4EE", "white": "#F4F1EA",
    "water": "#1F6FA0", "promenade": "#B9A58C", "rail": "#5A6470",
    "hill": "#3F6B4A", "hill2": "#5C8A5E",
}

_mats = {}


def _principled(m):
    return m.node_tree.nodes.get("Principled BSDF")


def _blend(m):
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        if hasattr(m, attr):
            try:
                setattr(m, attr, val)
            except Exception:
                pass


def mat(name, color, rough=0.6, metallic=0.0, emit=None, strength=0.0, alpha=1.0, spec=None):
    if name in _mats and _mats[name].name in bpy.data.materials:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = _principled(m)
    p.inputs["Base Color"].default_value = hex2rgb(color) if isinstance(color, str) else color
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metallic
    if spec is not None:
        for k in ("Specular IOR Level", "Specular"):
            if k in p.inputs:
                p.inputs[k].default_value = spec
    if emit:
        ek = "Emission Color" if "Emission Color" in p.inputs else "Emission"
        p.inputs[ek].default_value = hex2rgb(emit)
        p.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        p.inputs["Alpha"].default_value = alpha
        _blend(m)
    m.diffuse_color = hex2rgb(color) if isinstance(color, str) else color
    _mats[name] = m
    return m


def fade_mat(name, color, emit=None, strength=0.0, alpha=1.0, rough=0.8, shadow=False, soft=False):
    """可以逐件淡入淡出嘅材質：透明度 = alpha × 物件顏色嘅 alpha（obj.color[3]，可以 key）。"""
    if name in _mats and _mats[name].name in bpy.data.materials:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = _principled(m)
    p.inputs["Base Color"].default_value = hex2rgb(color)
    p.inputs["Roughness"].default_value = rough
    for k in ("Specular IOR Level", "Specular"):
        if k in p.inputs:
            p.inputs[k].default_value = 0.1
    if emit:
        ek = "Emission Color" if "Emission Color" in p.inputs else "Emission"
        p.inputs[ek].default_value = hex2rgb(emit)
        p.inputs["Emission Strength"].default_value = strength
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = alpha
    nt.links.new(oi.outputs["Alpha"], mul.inputs[0])
    # soft=True：邊位淡好多（(1-facing)^2.2，似高斯咁收邊），再乘一層雜訊令每嚿煙唔係完整一粒波
    # （2026-11-26 原作者：煙似一粒粒棉花球 → 改柔和、半透明）
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.5
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.2
    nt.links.new(lw.outputs["Facing"], inv.inputs[1])
    nt.links.new(inv.outputs[0], pw.inputs[0])
    tcn = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 3.2
    nz.inputs["Detail"].default_value = 3.0
    nt.links.new(tcn.outputs["Object"], nz.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.3
    mr.inputs["From Max"].default_value = 0.7
    mr.inputs["To Min"].default_value = 0.15
    mr.inputs["To Max"].default_value = 1.0
    nt.links.new(nz.outputs["Fac"], mr.inputs["Value"])
    mul3 = nt.nodes.new("ShaderNodeMath")
    mul3.operation = "MULTIPLY"
    nt.links.new(pw.outputs[0], mul3.inputs[0])
    nt.links.new(mr.outputs["Result"], mul3.inputs[1])
    mul2 = nt.nodes.new("ShaderNodeMath")
    mul2.operation = "MULTIPLY"
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    nt.links.new(mul3.outputs[0], mul2.inputs[1])
    nt.links.new(mul2.outputs[0] if soft else mul.outputs[0], p.inputs["Alpha"])
    _blend(m)
    m.use_backface_culling = True
    if hasattr(m, "use_transparency_overlap"):
        m.use_transparency_overlap = False
    m.diffuse_color = hex2rgb(color)
    _mats[name] = m
    return m


def link(obj, material, smooth=False, parent=None):
    obj.data.materials.clear()
    obj.data.materials.append(material)
    if smooth:
        for poly in obj.data.polygons:
            poly.use_smooth = True
    if parent is not None:
        obj.parent = parent
    return obj


def add(kind, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), **kw):
    fn = {
        "cube": bpy.ops.mesh.primitive_cube_add,
        "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
        "ico": bpy.ops.mesh.primitive_ico_sphere_add,
        "cyl": bpy.ops.mesh.primitive_cylinder_add,
        "cone": bpy.ops.mesh.primitive_cone_add,
        "torus": bpy.ops.mesh.primitive_torus_add,
        "plane": bpy.ops.mesh.primitive_plane_add,
        "circle": bpy.ops.mesh.primitive_circle_add,
    }[kind]
    fn(location=loc, rotation=rot, **kw)
    o = bpy.context.active_object
    o.scale = scale
    return o


def bevel(o, w=0.03, seg=3):
    md = o.modifiers.new("bevel", "BEVEL")
    md.width = w
    md.segments = seg
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    if parent is not None:
        o.parent = parent
    return o


# ---------------------------------------------------------------- 天空


def sky(dusk=False, sepia=False):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    wn = world.node_tree.nodes
    wl = world.node_tree.links
    bg = wn.get("Background")
    tc = wn.new("ShaderNodeTexCoord")
    sep = wn.new("ShaderNodeSeparateXYZ")
    ramp = wn.new("ShaderNodeValToRGB")
    wl.new(tc.outputs["Generated"], sep.inputs[0])
    wl.new(sep.outputs["Z"], ramp.inputs["Fac"])
    if sepia:
        stops = [(0.0, "#E9D9BA"), (0.45, "#B99C74")]
    elif dusk:
        stops = [(0.0, "#FFD58A"), (0.1, "#FFB07C"), (0.22, "#F59A8E"), (0.5, "#7C8FD0")]
    else:
        stops = [(0.02, "#FFE2C4"), (0.42, "#5FA4DA")]
    els = ramp.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for e, (pos, col) in zip(els, stops):
        e.position = pos
        e.color = hex2rgb(col)
    wl.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55 if not dusk else 0.75
    bg2 = wn.new("ShaderNodeBackground")
    wl.new(ramp.outputs["Color"], bg2.inputs["Color"])
    bg2.inputs["Strength"].default_value = 1.0
    lp_ = wn.new("ShaderNodeLightPath")
    mix = wn.new("ShaderNodeMixShader")
    wl.new(lp_.outputs["Is Camera Ray"], mix.inputs[0])
    wl.new(bg.outputs[0], mix.inputs[1])
    wl.new(bg2.outputs[0], mix.inputs[2])
    wl.new(mix.outputs[0], wn.get("World Output").inputs["Surface"])
    return world


# ---------------------------------------------------------------- 海


def water_material(dusk=False):
    m = bpy.data.materials.new("water")
    m.use_nodes = True
    nt = m.node_tree
    p = _principled(m)
    base = "#1B5E8C" if not dusk else "#3A5F95"
    p.inputs["Base Color"].default_value = hex2rgb(base)
    p.inputs["Roughness"].default_value = 0.3
    for k in ("Specular IOR Level", "Specular"):
        if k in p.inputs:
            p.inputs[k].default_value = 0.3
    # 斜睇淺色啲（fresnel 感）
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    mixc = nt.nodes.new("ShaderNodeMix")
    mixc.data_type = "RGBA"
    mixc.inputs["A"].default_value = hex2rgb(base)
    mixc.inputs["B"].default_value = hex2rgb("#4E9CC9" if not dusk else "#F2A98A")
    nt.links.new(lw.outputs["Facing"], mixc.inputs["Factor"])
    nt.links.new(mixc.outputs["Result"], p.inputs["Base Color"])
    # 會郁嘅細波紋（bump，用 4D noise 嘅 W 跟格數行）
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 1.2
    noise.inputs["Detail"].default_value = 3.0
    fc = noise.inputs["W"].driver_add("default_value")
    fc.driver.type = "SCRIPTED"
    fc.driver.expression = "frame/60"
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.25
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    m.diffuse_color = hex2rgb(base)
    return m


def build_water(x0=-160, x1=160, y0=-1.5, y1=57, cell=1.5, dusk=False):
    nx = int((x1 - x0) / cell)
    ny = int((y1 - y0) / cell)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=nx, y_subdivisions=ny, size=1,
                                    location=((x0 + x1) / 2, (y0 + y1) / 2, 0))
    water = bpy.context.active_object
    water.name = "water"
    water.scale = (x1 - x0, y1 - y0, 1)
    bpy.ops.object.transform_apply(scale=True)
    tex = bpy.data.textures.new("waves", "CLOUDS")
    tex.noise_scale = 1.6
    dm = water.modifiers.new("disp", "DISPLACE")
    dm.texture = tex
    dm.strength = 0.16
    dm.mid_level = 0.5
    link(water, water_material(dusk))
    return water


def water_height(water, x, y):
    """海面喺 (x, y) 嘅高度（讀已計 displacement 嘅網格）。"""
    dg = bpy.context.evaluated_depsgraph_get()
    ev = water.evaluated_get(dg)
    mw = water.matrix_world
    inv = mw.inverted()
    o = inv @ Vector((x, y, 50))
    d = (inv.to_3x3() @ Vector((0, 0, -1))).normalized()
    ok, loc, nrm, idx = ev.ray_cast(o, d)
    if ok:
        return (mw @ loc).z
    return 0.0


# ---------------------------------------------------------------- 尖沙咀海旁


def build_promenade(wide=False, gap=None, dusk=False):
    W = 60 if wide else 30
    prom = add("cube", (0, -6, 0.5), (W, 6, 0.5))
    # 黃昏用淺啲、暖啲嘅地磚色，唔好俾橙光照到變泥啡
    link(prom, mat("promenade" + ("_dusk" if dusk else ""), "#E2CCB0" if dusk else C["promenade"], rough=0.9))
    # 海堤正面（深啲，近海面睇到）
    link(add("cube", (0, 0.0, 0.5), (W, 0.06, 0.5)), mat("seawall_k", "#8C7F6E", rough=0.95))
    edge = add("cube", (0, -0.05, 0.98), (W, 0.12, 0.04))
    link(edge, mat("prom_edge", "#D9CBB5", rough=0.9))
    for i in range(-14, 15):
        link(add("cube", (i * 1.4, -4, 1.002), (0.015, 4, 0.002)), mat("tile_line", "#C2AB8E" if dusk else "#A8937A"), False)
    m_rail = mat("rail", C["rail"], rough=0.4, metallic=0.6)
    for i in range(-14, 15):
        x = i * 1.5 + 0.75
        if gap and gap[0] < x < gap[1]:
            continue
        link(add("cyl", (x, -0.25, 1.5), (0.035, 0.035, 0.5), vertices=10), m_rail, True)
    spans = [(-W, W)] if not gap else [(-W, gap[0]), (gap[1], W)]
    for (a, b) in spans:
        r = add("cyl", ((a + b) / 2, -0.25, 1.95), (0.04, 0.04, (b - a) / 2), rot=(0, math.radians(90), 0), vertices=12)
        link(r, m_rail, True)
    lamps = []
    for lx in (-6.6, 6.0):
        lp = add("cyl", (lx, -1.0, 2.6), (0.06, 0.06, 1.6), vertices=12)
        link(lp, mat("lamp_post", C["navy"], rough=0.5), True)
        lb = add("sphere", (lx, -1.0, 4.3), (0.22, 0.22, 0.22), segments=16, ring_count=8)
        link(lb, mat("lamp", C["cream"], emit=C["cream"], strength=1.5), True)
        lamps.append(lb)
    if wide:
        # 九龍嗰邊嘅陸地同樓（航拍先睇到）
        link(add("cube", (0, -45, 0.5), (160, 33, 0.5)), mat("land_k", "#9C9384", rough=1.0))
        random.seed(21)
        cols = ["#D8D2C6", "#B9C3CC", "#CDBFA6", "#E6E0D2", "#A9B6C2"]
        for i in range(38):
            x = -150 + i * 8 + random.uniform(-1.5, 1.5)
            if -14 < x < 14:
                continue
            h = random.uniform(6, 20)
            y = random.uniform(-26, -18)
            b = add("cube", (x, y, 1 + h / 2), (random.uniform(1.8, 3), random.uniform(1.8, 3), h / 2))
            link(b, mat(f"bldk{i % 5}", cols[i % 5], rough=0.85))
        # 文化中心（扁長弧頂）＋鐘樓
        m_cc = mat("cultural", "#E9C7B4", rough=0.85)
        bm = bmesh.new()
        prof = [(-3.4, 0.0), (3.4, 0.0), (3.4, 2.2)] + [(3.4 - 6.8 * t, 2.2 + 3.2 * math.sin(t * math.pi / 2))
                                                        for t in (0.2, 0.4, 0.6, 0.8, 1.0)]
        L = 13.0
        f0 = [bm.verts.new((-L / 2, y, z)) for y, z in prof]
        f1 = [bm.verts.new((L / 2, y, z)) for y, z in prof]
        bm.faces.new(f0[::-1])
        bm.faces.new(f1)
        n = len(prof)
        for i in range(n):
            bm.faces.new([f0[i], f0[(i + 1) % n], f1[(i + 1) % n], f1[i]])
        me = bpy.data.meshes.new("cultural")
        bm.to_mesh(me)
        bm.free()
        cc = bpy.data.objects.new("cultural", me)
        bpy.context.scene.collection.objects.link(cc)
        cc.location = (-9, -9, 1.0)
        link(cc, m_cc)
        dome = add("sphere", (3.5, -11, 1.0), (2.6, 2.6, 2.4), segments=32, ring_count=16)
        link(dome, mat("space_museum", "#F3F1EC", rough=0.6), True)
        ct = add("cube", (17, -5, 5.0), (0.8, 0.8, 4.0))
        link(ct, mat("clock_tower", "#D6A27E", rough=0.9))
        link(add("cone", (17, -5, 9.8), (1, 1, 1), vertices=4, radius1=0.9, radius2=0.0, depth=1.6),
             mat("clock_roof", "#6B5A4C"))
    return dict(lamps=lamps)


# ---------------------------------------------------------------- 天星小輪／細船


def make_ferry(name="ferry", loc=(-7, 22, 0), yaw=8, scale=1.0):
    ferry = empty(name)
    hull = add("cube", (0, 0, 0.35), (2.6, 0.9, 0.35))
    link(bevel(hull, 0.2, 3), mat("ferry_green", "#2E6B3F"), False, ferry)
    deck = add("cube", (0, 0, 1.0), (2.2, 0.8, 0.35))
    link(bevel(deck, 0.08, 2), mat("ferry_white", C["white"]), False, ferry)
    roof = add("cube", (0, 0, 1.4), (2.3, 0.85, 0.05))
    link(roof, mat("ferry_green", "#2E6B3F"), False, ferry)
    for side in (-1, 1):
        for i in range(-3, 4):
            link(add("cube", (i * 0.6, side * 0.81, 1.02), (0.2, 0.01, 0.15)), mat("ferry_win", C["navy"]), False, ferry)
    ferry.location = loc
    ferry.rotation_euler = (0, 0, math.radians(yaw))
    ferry.scale = (scale, scale, scale)
    return ferry


def make_boat(name, loc, yaw=0, col="#C9473B"):
    b = empty(name)
    h = add("cube", (0, 0, 0.25), (1.2, 0.45, 0.25))
    link(bevel(h, 0.15, 2), mat(f"boat_{col}", col), False, b)
    c = add("cube", (-0.2, 0, 0.7), (0.45, 0.35, 0.25))
    link(c, mat("boat_cab", C["white"]), False, b)
    b.location = loc
    b.rotation_euler = (0, 0, math.radians(yaw))
    return b


# ---------------------------------------------------------------- 港島


def boc_tower(cx, cy, s=3.4, H=34.0):
    scene = bpy.context.scene
    root = empty("BOC")
    m_glass = mat("boc_glass", "#5D7A99", rough=0.25, metallic=0.3)
    m_frame = mat("boc_frame", "#F2F2F0", rough=0.5)
    c = Vector((0, 0))
    corners = [Vector((s, s)), Vector((-s, s)), Vector((-s, -s)), Vector((s, -s))]
    heights = [H * 0.55, H * 0.72, H * 0.86, H]
    order = [3, 2, 1, 0]
    for qi in range(4):
        a, b2 = corners[qi], corners[(qi + 1) % 4]
        h = heights[order[qi]]
        top_drop = s * 1.3
        bm = bmesh.new()
        pts = [c, a, b2]
        bot = [bm.verts.new((p.x, p.y, 0)) for p in pts]
        tops = [bm.verts.new((pts[0].x, pts[0].y, h)), bm.verts.new((a.x, a.y, h - top_drop)),
                bm.verts.new((b2.x, b2.y, h - top_drop * 0.2))]
        bm.faces.new(bot[::-1])
        bm.faces.new(tops)
        for k in range(3):
            bm.faces.new([bot[k], bot[(k + 1) % 3], tops[(k + 1) % 3], tops[k]])
        me = bpy.data.meshes.new(f"boc_q{qi}")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new(f"boc_q{qi}", me)
        scene.collection.objects.link(ob)
        link(ob, m_glass, False, root)
    front_y = -s - 0.05
    seg = 8.0
    z = 0
    while z + seg <= H * 0.86:
        for (x0, z0, x1, z1) in ((-s, z, s, z + seg), (s, z, -s, z + seg)):
            p0, p1 = Vector((x0, front_y, z0)), Vector((x1, front_y, z1))
            mid = (p0 + p1) / 2
            L = (p1 - p0).length
            bar = add("cube", mid, (0.18, 0.08, L / 2))
            bar.rotation_mode = "QUATERNION"
            bar.rotation_quaternion = (p1 - p0).normalized().to_track_quat("Z", "Y")
            link(bar, m_frame, False, root)
        link(add("cube", (0, front_y, z + seg), (s, 0.08, 0.16)), m_frame, False, root)
        z += seg
    for sx in (-1, 1):
        link(add("cube", (sx * s, front_y, H * 0.43), (0.18, 0.1, H * 0.43)), m_frame, False, root)
    for sx in (-0.8, 0.8):
        link(add("cyl", (sx, 0.5, H + 3), (0.08, 0.08, 4), vertices=8), m_frame, False, root)
    root.location = (cx, cy, 0)
    root.rotation_euler = (0, 0, math.radians(15))
    return root


def ifc_tower(cx, cy, w=3.2, H=46.0):
    root = empty("IFC2")
    m_ifc = mat("ifc", "#AFC2D3", rough=0.3, metallic=0.2)
    m_rib = mat("ifc_rib", "#E9EEF2", rough=0.5)
    link(bevel(add("cube", (0, 0, H * 0.4), (w, w, H * 0.4)), 0.6, 2), m_ifc, False, root)
    steps = [(H * 0.8, 0.9), (H * 0.86, 0.8), (H * 0.91, 0.68), (H * 0.95, 0.55)]
    for i, (top, f) in enumerate(steps):
        nxt = steps[i + 1][0] if i + 1 < len(steps) else H
        link(bevel(add("cube", (0, 0, (top + nxt) / 2), (w * f, w * f, (nxt - top) / 2)), 0.3, 2), m_ifc, False, root)
    for sx in (-1, 1):
        for sy in (-1, 1):
            link(add("cone", (sx * w * 0.45, sy * w * 0.45, H + 1.2), (1, 1, 1), vertices=4, radius1=0.45,
                     radius2=0.0, depth=2.6), m_rib, False, root)
    for sx in (-1, 0, 1):
        link(add("cube", (sx * w * 0.6, -w - 0.03, H * 0.4), (0.07, 0.04, H * 0.4)), m_rib, False, root)
    root.location = (cx, cy, 0)
    return root


def build_island(dusk=False, wide=False):
    link(add("cube", (0, 54, 0.6), (160, 1.5, 0.6)), mat("seawall", "#8F8A80", rough=0.9))
    if wide:
        link(add("cube", (0, 90, 0.6), (160, 35, 0.6)), mat("land_h", "#8E8B7E", rough=1.0))
    random.seed(7)
    bcols = ["#E8E2D6", "#C9D3DD", "#9FB3C8", "#D8CBB4", "#B8C2C9", "#EFE9DC", "#7F95AD", "#CDBFA6"]
    m_win = mat("windows", "#FFF4D6", emit="#FFE9B0", strength=2.2 if dusk else 0.6)
    xs = [-30, -25, -21, -17, -12.5, -8.5, 9, 13, 17.5, 22, 26, 31, 36, -35]
    if wide:
        xs += [-41, -47, -53, -60, -67, 42, 48, 55, 62, 70]
    for i, x in enumerate(xs):
        w = random.uniform(2.6, 4.2)
        d = random.uniform(2.6, 4.0)
        h = random.uniform(9, 24)
        y = random.uniform(58, 65)
        b = add("cube", (x, y, h / 2), (w / 2, d / 2, h / 2))
        link(b, mat(f"bld{i % len(bcols)}", bcols[i % len(bcols)], rough=0.8))
        for k in range(2, int(h / 2.2)):
            link(add("cube", (x, y - d / 2 - 0.02, k * 2.2), (w / 2 * 0.8, 0.02, 0.12)), m_win)
    for i in range(14 if not wide else 26):
        x = (-34 if not wide else -68) + i * 5.3 + random.uniform(-1, 1)
        h = random.uniform(6, 14)
        b = add("cube", (x, 71, h / 2), (2.2, 2, h / 2))
        link(b, mat(f"bldb{i % 3}", ["#B4BFC9", "#C8C0B0", "#A5B2BF"][i % 3], rough=0.9))
    boc_tower(-3.5, 62, s=3.0, H=31.0)
    ifc_tower(5.5, 60, w=2.9, H=37.0)
    m_hill = mat("hill", C["hill"] if not dusk else "#3B5A4E", rough=1.0)
    m_hill2 = mat("hill2", C["hill2"] if not dusk else "#4F6E5C", rough=1.0)
    hills = [(-30, 110, 45, 18, 38, m_hill), (10, 118, 50, 20, 52, m_hill), (45, 108, 35, 16, 30, m_hill2),
             (-55, 100, 30, 14, 24, m_hill2)]
    if wide:
        hills += [(-95, 104, 40, 16, 30, m_hill), (85, 110, 40, 18, 34, m_hill)]
    for (x, y, sx, sy, sz, m) in hills:
        hh = add("ico", (x, y, -4), (sx, sy, sz), subdivisions=1)
        link(hh, m)


# ---------------------------------------------------------------- 燈


def lights(dusk=False):
    scene = bpy.context.scene
    sun_d = bpy.data.lights.new("sun", "SUN")
    sun_d.energy = 3.6 if not dusk else 3.4
    sun_d.color = (1.0, 0.95, 0.88) if not dusk else (1.0, 0.8, 0.58)
    sun_d.angle = math.radians(3)
    sun = bpy.data.objects.new("sun", sun_d)
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(55 if not dusk else 74), 0, math.radians(-35 if not dusk else -60))
    sun_d.specular_factor = 0.15   # 唔要海面一大忽白反光
    fill_d = bpy.data.lights.new("fill", "AREA")
    fill_d.energy = 80 if not dusk else 70
    fill_d.size = 4
    fill_d.color = (1, 1, 1) if not dusk else (1.0, 0.9, 0.86)
    fill = bpy.data.objects.new("fill", fill_d)
    scene.collection.objects.link(fill)
    fill.location = (3, -6, 4)
    fill.rotation_euler = (math.radians(60), 0, math.radians(30))
    return dict(sun=sun, fill=fill)


def build(dusk=False, wide=False, gap=None):
    """砌成個維港，return dict（water、ferry、lamps…）。"""
    sky(dusk=dusk)
    water = build_water(dusk=dusk, x0=-160 if wide else -75, x1=160 if wide else 75)
    pr = build_promenade(wide=wide, gap=gap, dusk=dusk)
    ferry = make_ferry()
    build_island(dusk=dusk, wide=wide)
    L = lights(dusk=dusk)
    d = dict(water=water, ferry=ferry)
    d.update(pr)
    d.update(L)
    return d


# ---------------------------------------------------------------- 貨車（鏡頭 4）同巨型貨船（鏡頭 6）


def make_truck(name="truck", loc=(0, 0, 1.0)):
    """泥頭車：車頭向 -Y、車斗喺後（+Y），車斗以後軸為鉸。return (root, bed, hinge_local)。"""
    root = empty(name, loc=loc)
    m_cab = mat("truck_cab", "#F28900", rough=0.5)
    m_dark = mat("truck_dark", "#2B2F36", rough=0.7)
    m_bed = mat("truck_bed", "#7F8C99", rough=0.6, metallic=0.3)
    m_glass = mat("truck_glass", "#9CC6E0", rough=0.1)
    link(bevel(add("cube", (0, -2.2, 1.35), (0.95, 0.75, 0.75)), 0.15, 3), m_cab, False, root)
    link(add("cube", (0, -2.96, 1.55), (0.8, 0.02, 0.35)), m_glass, False, root)
    link(add("cube", (0, 0.2, 0.62), (0.9, 2.4, 0.12)), m_dark, False, root)
    for y in (-2.2, -0.2, 1.4):
        for x in (-0.85, 0.85):
            link(add("cyl", (x, y, 0.42), (0.42, 0.42, 0.22), rot=(0, math.radians(90), 0), vertices=18), m_dark, True, root)
    hinge = empty(name + "_hinge", loc=(0, 2.3, 0.8), parent=root)
    bed = empty(name + "_bed", parent=hinge)
    # 車斗（開頂箱，後面冇板）
    link(add("cube", (0, -1.55, 0.12), (0.95, 1.55, 0.06)), m_bed, False, bed)
    for sx in (-1, 1):
        link(add("cube", (sx * 0.92, -1.55, 0.55), (0.05, 1.55, 0.45)), m_bed, False, bed)
    link(add("cube", (0, -3.05, 0.55), (0.95, 0.05, 0.45)), m_bed, False, bed)
    return root, hinge


def make_cargo_ship(name="cargo", L=64.0, Wd=10.0):
    """巨型貨船：深藍船身、橙色腰線、白色船橋；甲板上留位放銀色方塊山。原點喺水面、船中。"""
    root = empty(name)
    m_hull = mat("ship_hull", "#1F3566", rough=0.6)
    m_red = mat("ship_red", "#9E3A2E", rough=0.7)
    m_stripe = mat("ship_stripe", "#F28900", rough=0.5)
    m_white = mat("ship_white", "#F1EEE6", rough=0.6)
    m_win = mat("ship_win", "#22314D", rough=0.3)
    bm = bmesh.new()
    # 船身：船頭（+X）收尖
    hl = L / 2
    prof = [(-hl, -Wd / 2), (hl * 0.78, -Wd / 2), (hl, 0), (hl * 0.78, Wd / 2), (-hl, Wd / 2)]
    for z0, z1, mm in ((-1.2, 0.4, 0), (0.4, 4.2, 1)):
        bot = [bm.verts.new((x, y, z0)) for x, y in prof]
        top = [bm.verts.new((x * 1.0 + (0.8 if x > 0 and z1 > 1 else 0), y, z1)) for x, y in prof]
        f = bm.faces.new(bot[::-1])
        f.material_index = mm
        f = bm.faces.new(top)
        f.material_index = mm
        n = len(prof)
        for i in range(n):
            f = bm.faces.new([bot[i], bot[(i + 1) % n], top[(i + 1) % n], top[i]])
            f.material_index = mm
    me = bpy.data.meshes.new(name + "_hull")
    bm.to_mesh(me)
    bm.free()
    hull = bpy.data.objects.new(name + "_hull", me)
    bpy.context.scene.collection.objects.link(hull)
    me.materials.append(m_red)
    me.materials.append(m_hull)
    hull.parent = root
    link(add("cube", (0, 0, 3.4), (hl * 0.9, Wd / 2 + 0.03, 0.3)), m_stripe, False, root)
    # 船橋（船尾）
    link(add("cube", (-hl + 5, 0, 8.2), (3.2, Wd / 2 * 0.95, 4.0)), m_white, False, root)
    for k in range(3):
        link(add("cube", (-hl + 1.7, 0, 6.0 + k * 2.2), (0.05, Wd / 2 * 0.8, 0.35)), m_win, False, root)
    link(add("cube", (-hl + 5, 0, 12.6), (2.4, Wd / 2 * 1.05, 0.4)), m_white, False, root)
    link(add("cyl", (-hl + 6.5, 0, 14.5), (0.9, 0.9, 2.0), vertices=16), m_stripe, True, root)
    return root


# ---------------------------------------------------------------- 2026-11-27 ep06 加：海旁長櫈（新函數）


def make_bench(name="bench", loc=(0, 0, 1.0), yaw=0.0, length=1.8, seat_h=0.38):
    """海旁長櫈：木條櫈面＋木條櫈背、深綠鐵腳。前面向本地 -Y，原點喺地面中間。return (root, 座位高)。"""
    root = empty(name, loc=loc)
    root.rotation_euler = (0, 0, math.radians(yaw))
    m_w = mat("bench_wood", "#B7793F", rough=0.7)
    m_i = mat("bench_iron", "#2F4A3A", rough=0.5, metallic=0.4)
    for k in range(3):
        link(bevel(add("cube", (0, -0.12 + 0.12 * k, seat_h), (length / 2, 0.05, 0.022)), 0.01, 2), m_w, False, root)
    for k in range(3):
        link(bevel(add("cube", (0, 0.2, seat_h + 0.16 + 0.13 * k), (length / 2, 0.02, 0.045)), 0.01, 2), m_w, False,
             root)
    for x in (-length / 2 + 0.12, length / 2 - 0.12):
        link(add("cube", (x, -0.12, seat_h / 2), (0.025, 0.025, seat_h / 2)), m_i, False, root)
        link(add("cube", (x, 0.18, seat_h / 2 + 0.2), (0.025, 0.025, seat_h / 2 + 0.2)), m_i, False, root)
        link(add("cube", (x, 0.03, seat_h - 0.03), (0.03, 0.18, 0.02)), m_i, False, root)
    return root, seat_h
