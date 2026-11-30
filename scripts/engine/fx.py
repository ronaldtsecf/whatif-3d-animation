# 共用庫（fx.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 特效：鈉、氣泡、白煙、火（有光暈）、卡通爆炸、水柱、蒸氣雲、粉紅暈、發光後製
# 全部用 keyframe 預先計好（冇物理模擬），所以每次 render 結果一樣。
import bpy
import bmesh
import math
import random
from mathutils import Vector

import harbour as H
import mascot as M

key = M.key


def _obj(name, mesh, material, loc=(0, 0, 0), scale=(1, 1, 1), parent=None):
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    if material is not None:
        # 同一個 mesh 會俾唔同特效共用，所以材質掛喺物件度（唔係 mesh）
        if len(mesh.materials) == 0:
            mesh.materials.append(material)
        o.material_slots[0].link = "OBJECT"
        o.material_slots[0].material = material
    o.location = loc
    o.scale = scale
    if parent is not None:
        o.parent = parent
    return o


_MESH = {}


def mesh_ico(sub=2, smooth=True):
    k = ("ico", sub, smooth)
    if k not in _MESH:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
        me = bpy.data.meshes.new(f"m_ico{sub}")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = smooth
        _MESH[k] = me
    return _MESH[k]


def mesh_puff(seed):
    """白煙／蒸氣用嘅「棉花球」：ico 加少少凹凸。"""
    k = ("puff", seed)
    if k not in _MESH:
        rnd = random.Random(seed)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        ph = [rnd.uniform(0, 6.28) for _ in range(3)]
        for v in bm.verts:
            n = v.co.normalized()
            v.co = n * (1.0 + 0.05 * math.sin(n.x * 3 + ph[0]) * math.sin(n.y * 3 + ph[1]) + 0.03 * math.sin(n.z * 4 + ph[2]))
        me = bpy.data.meshes.new(f"m_puff{seed}")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        _MESH[k] = me
    return _MESH[k]


def mesh_spiky(seed, spikes=1.7):
    """卡通爆炸星形（ico 每隔一點推出去）。"""
    k = ("spiky", seed, spikes)
    if k not in _MESH:
        rnd = random.Random(seed)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        for i, v in enumerate(bm.verts):
            v.co = v.co.normalized() * (spikes * rnd.uniform(0.85, 1.15) if i % 2 == 0 else rnd.uniform(0.75, 0.95))
        me = bpy.data.meshes.new(f"m_spiky{seed}")
        bm.to_mesh(me)
        bm.free()
        _MESH[k] = me
    return _MESH[k]


def mesh_teardrop(seg=14, rings=10):
    """火舌：下圓上尖嘅水滴形，原點喺底。"""
    k = ("tear",)
    if k not in _MESH:
        bm = bmesh.new()
        prof = []
        for i in range(rings + 1):
            t = i / rings                       # 0 = 底，1 = 頂
            z = t * 1.0
            if t < 0.3:
                r = math.sin(t / 0.3 * math.pi / 2) * 0.5
            else:
                r = 0.5 * (1 - (t - 0.3) / 0.7) ** 1.3
            prof.append((max(r, 0.0), z))
        verts = []
        for (r, z) in prof:
            ring = []
            for j in range(seg):
                a = j / seg * math.tau
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
            verts.append(ring)
        for i in range(len(verts) - 1):
            for j in range(seg):
                bm.faces.new([verts[i][j], verts[i][(j + 1) % seg], verts[i + 1][(j + 1) % seg], verts[i + 1][j]])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        me = bpy.data.meshes.new("m_tear")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        _MESH[k] = me
    return _MESH[k]


def alpha_key(o, f, a, interp=None):
    key(o, "color", f, [None, None, None, a], interp)


def scale_key(o, f, s, interp=None, easing=None):
    s = (s, s, s) if not isinstance(s, (tuple, list)) else s
    key(o, "scale", f, list(s), interp, easing)


def loc_key(o, f, p, interp=None, easing=None):
    key(o, "location", f, list(p), interp, easing)


def hide_until(o, f_show, f_hide=None):
    """用 scale 0 收埋（CONSTANT 跳）。"""
    s = list(o.scale)
    key(o, "scale", f_show - 1, [0, 0, 0], "CONSTANT")
    key(o, "scale", f_show, s)
    if f_hide is not None:
        key(o, "scale", f_hide, s, "CONSTANT")
        key(o, "scale", f_hide + 1, [0, 0, 0], "CONSTANT")


# ---------------------------------------------------------------- 材質


def sodium_mat():
    """似銀色金屬：全金屬、低粗糙度、加清漆層，反射天空。"""
    if "sodium_metal" in H._mats:
        return H._mats["sodium_metal"]
    m = bpy.data.materials.new("sodium_metal")
    m.use_nodes = True
    nt = m.node_tree
    p = H._principled(m)
    # 卡通鉻面：用反射方向揀色帶（深灰／亮白相間），一睇就知係銀色金屬
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    stops = [(0.0, "#3A3F47"), (0.4, "#767E89"), (0.48, "#BFC5CC"), (0.52, "#F4F6F8"), (0.6, "#848B95"),
             (0.8, "#B9BFC6"), (1.0, "#E9ECEF")]
    els = ramp.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for e, (pos, col) in zip(els, stops):
        e.position = pos
        e.color = H.hex2rgb(col)
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["From Min"].default_value = -1.0
    mapr.inputs["From Max"].default_value = 1.0
    nt.links.new(tc.outputs["Reflection"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Metallic"].default_value = 0.35
    p.inputs["Roughness"].default_value = 0.2
    for k in ("Specular IOR Level", "Specular"):
        if k in p.inputs:
            p.inputs[k].default_value = 1.0
    ek = "Emission Color" if "Emission Color" in p.inputs else "Emission"
    nt.links.new(ramp.outputs["Color"], p.inputs[ek])
    p.inputs["Emission Strength"].default_value = 0.35
    m.diffuse_color = H.hex2rgb("#E4E8EE")
    H._mats["sodium_metal"] = m
    return m


def sodium_pile_mat():
    """貨船鈉山用：遠鏡大塊平面一樣要睇得出係銀色金屬（2026-11-26 原作者：鈉山白色唔似金屬）。
    做法：反射方向揀色帶但成條色帶暗啲、對比大（頂面中灰、側面深灰、窄窄一條亮邊），全金屬、發光好低。"""
    if "sodium_pile" in H._mats:
        return H._mats["sodium_pile"]
    m = bpy.data.materials.new("sodium_pile")
    m.use_nodes = True
    nt = m.node_tree
    p = H._principled(m)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    stops = [(0.0, "#2E333B"), (0.35, "#575F6A"), (0.5, "#8D96A2"), (0.56, "#E8ECF0"), (0.62, "#7A828D"),
             (0.85, "#A4ACB6"), (1.0, "#C3C9D0")]
    els = ramp.color_ramp.elements
    while len(els) < len(stops):
        els.new(0.5)
    for e, (pos, col) in zip(els, stops):
        e.position = pos
        e.color = H.hex2rgb(col)
    mapr = nt.nodes.new("ShaderNodeMapRange")
    mapr.inputs["From Min"].default_value = -1.0
    mapr.inputs["From Max"].default_value = 1.0
    nt.links.new(tc.outputs["Reflection"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mapr.inputs["Value"])
    nt.links.new(mapr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Metallic"].default_value = 0.85
    p.inputs["Roughness"].default_value = 0.28
    ek = "Emission Color" if "Emission Color" in p.inputs else "Emission"
    nt.links.new(ramp.outputs["Color"], p.inputs[ek])
    p.inputs["Emission Strength"].default_value = 0.08
    m.diffuse_color = H.hex2rgb("#8D96A2")
    H._mats["sodium_pile"] = m
    return m


def make_sodium(name, size=0.1, kind="cube", seed=1):
    """kind: 'cube'（切出嚟嘅方塊，倒角）／'ball'（熔咗嘅波）／'chunk'（唔規則一舊）。size = 半邊長。"""
    if kind == "ball":
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=1.0)
        me = bpy.data.meshes.new(name + "_m")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        o = _obj(name, me, sodium_mat(), scale=(size, size, size * 0.8))
        o["whatif_hazard"] = "sodium"      # 安全檢查：唔准近口面（見 mascot.mark_hazard）
        return o
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    if kind == "chunk":
        rnd = random.Random(seed)
        for v in bm.verts:
            v.co.x *= rnd.uniform(0.8, 1.15)
            v.co.y *= rnd.uniform(0.8, 1.15)
            v.co.z *= rnd.uniform(0.75, 1.0)
    me = bpy.data.meshes.new(name + "_m")
    bm.to_mesh(me)
    bm.free()
    o = _obj(name, me, sodium_mat(), scale=(size, size, size * (0.8 if kind == "chunk" else 1.0)))
    md = o.modifiers.new("bv", "BEVEL")
    md.width = 0.22
    md.segments = 4
    md.limit_method = "NONE"
    for p in me.polygons:
        p.use_smooth = True
    md2 = o.modifiers.new("ws", "WEIGHTED_NORMAL") if hasattr(bpy.types, "WeightedNormalModifier") else None
    o["whatif_hazard"] = "sodium"          # 安全檢查：唔准近口面（見 mascot.mark_hazard）
    return o


def make_sodium_cube_pile(name, base_n=7, cube=1.6, height_layers=6, seed=3):
    """貨船上面堆到似山嘅銀色方塊（金字塔形，冇咁整齊）。原點喺堆底中心。"""
    rnd = random.Random(seed)
    root = H.empty(name)
    bm = bmesh.new()
    for layer in range(height_layers):
        n = max(base_n - layer, 1)
        for i in range(n):
            for j in range(max(n - 5, 1)):
                if rnd.random() < 0.12 and layer > 0:
                    continue
                x = (i - (n - 1) / 2) * cube * 1.02 + rnd.uniform(-0.15, 0.15)
                y = (j - (max(n - 5, 1) - 1) / 2) * cube * 1.02 + rnd.uniform(-0.15, 0.15)
                z = layer * cube * 0.98 + cube / 2
                s = cube * 0.48
                r = bmesh.ops.create_cube(bm, size=s * 2)
                rz = rnd.uniform(-0.12, 0.12)
                for v in r["verts"]:
                    vx, vy = v.co.x, v.co.y
                    v.co.x = vx * math.cos(rz) - vy * math.sin(rz) + x
                    v.co.y = vx * math.sin(rz) + vy * math.cos(rz) + y
                    v.co.z += z
    me = bpy.data.meshes.new(name + "_m")
    bm.to_mesh(me)
    bm.free()
    o = _obj(name + "_cubes", me, sodium_pile_mat(), parent=root)
    md = o.modifiers.new("bv", "BEVEL")
    md.width = 0.12
    md.segments = 2
    for p in me.polygons:
        p.use_smooth = True
    return root


# 可淡出材質
def m_bubble():
    return H.fade_mat("fx_bubble", "#EAF7FF", emit="#FFFFFF", strength=0.4, alpha=0.85, rough=0.2)


def m_smoke():
    return H.fade_mat("fx_smoke", "#F4F4F2", emit="#FFFFFF", strength=0.35, alpha=0.75, rough=1.0, soft=True)


def m_steam():
    return H.fade_mat("fx_steam", "#F7F7F5", emit="#FFFFFF", strength=0.5, alpha=0.9, rough=1.0, soft=True)


def m_dark_smoke():
    return H.fade_mat("fx_dsmoke", "#8D8A86", emit="#9A9690", strength=0.15, alpha=0.85, rough=1.0, soft=True)


def m_spray():
    return H.fade_mat("fx_spray", "#DDF2FF", emit="#E8F6FF", strength=0.6, alpha=0.95, rough=0.2)


def m_ripple():
    return H.fade_mat("fx_ripple", "#D6EEFA", emit="#FFFFFF", strength=0.3, alpha=0.7, rough=0.3)


def m_flame_core():
    return H.fade_mat("fx_flame_core", "#FFF6B0", emit="#FFE873", strength=9.0, alpha=1.0)


def m_flame_out():
    return H.fade_mat("fx_flame_out", "#FFB020", emit="#FFA41C", strength=6.0, alpha=0.92)


def m_flame_halo():
    return H.fade_mat("fx_flame_halo", "#FFB020", emit="#FF9A1A", strength=3.0, alpha=0.35, soft=True)


def m_flash():
    return H.fade_mat("fx_flash", "#FFFBE6", emit="#FFF6D0", strength=30.0, alpha=1.0)


def m_burst():
    return H.fade_mat("fx_burst", "#FFD24A", emit="#FFC23A", strength=8.0, alpha=1.0)


def m_burst2():
    return H.fade_mat("fx_burst2", "#F28900", emit="#F28900", strength=6.0, alpha=1.0)


# ---------------------------------------------------------------- 氣泡／白煙／水紋


def fizz(path, f0, f1, every=2, spread=0.08, size=0.018, life=7, seed=1, z_fn=None):
    """path(f) -> Vector：鈉嘅位置。周圍不停冒細白泡，泡大一大就爆（淡出）。"""
    rnd = random.Random(seed)
    me = mesh_ico(2)
    out = []
    f = f0
    i = 0
    while f < f1:
        c = path(f)
        a = rnd.uniform(0, math.tau)
        r = spread * rnd.uniform(0.6, 1.3)
        p = c + Vector((math.cos(a) * r, math.sin(a) * r, 0))
        if z_fn:
            p.z = z_fn(p)
        o = _obj(f"fizz_{seed}_{i}", me, m_bubble())
        s = size * rnd.uniform(0.6, 1.4)
        loc_key(o, f, p)
        loc_key(o, f + life, p + Vector((math.cos(a) * r * 0.6, math.sin(a) * r * 0.6, s * 1.5)))
        scale_key(o, f - 1, 0, "CONSTANT")
        scale_key(o, f, s * 0.3)
        scale_key(o, f + life - 1, s)
        scale_key(o, f + life, s * 1.5)
        alpha_key(o, f, 1.0)
        alpha_key(o, f + life - 2, 1.0)
        alpha_key(o, f + life, 0.0)
        scale_key(o, f + life + 1, 0, "CONSTANT")
        out.append(o)
        i += 1
        f += every if rnd.random() > 0.3 else max(1, every - 1)
    return out


def smoke_stream(path, f0, f1, every=4, life=40, rise=1.0, size=0.12, grow=2.5, drift=(0.25, 0.05),
                 seed=2, mat=None, peak=0.8, h0=0.05, f_fadeout=None):
    """白煙：由 path(f) 位置一嚿嚿升起，大咗慢慢淡出（唔會突然消失）。f_fadeout 之後唔再出新煙。"""
    rnd = random.Random(seed)
    mat = mat or m_smoke()
    out = []
    f = f0
    i = 0
    stop = f1 if f_fadeout is None else min(f1, f_fadeout)
    while f < stop:
        # 2026-11-26：一嚿大波 → 每次 2 至 3 嚿細啲、大細唔一、淡啲（柔和，唔似棉花球）
        for sub in range(rnd.choice((2, 2, 3))):
            c = path(f) + Vector((rnd.uniform(-1, 1) * size * 0.6, rnd.uniform(-1, 1) * size * 0.6, h0))
            o = _obj(f"smk_{seed}_{i}", mesh_puff(i % 5), mat)
            s0 = size * rnd.uniform(0.45, 1.05)
            L = int(life * rnd.uniform(0.8, 1.25))
            wob = rnd.uniform(-1, 1)
            pk = peak * rnd.uniform(0.45, 0.75)
            dx = rnd.uniform(0.7, 1.3)
            for k in range(0, L + 1, 4):
                t = k / L
                p = c + Vector((drift[0] * dx * t * rise + 0.08 * wob * math.sin(t * 5 + sub), drift[1] * t * rise,
                                rise * rnd.uniform(0.85, 1.0) * (t ** 0.8)))
                loc_key(o, f + k, p)
                sc = s0 * (0.4 + grow * t ** 0.7)
                scale_key(o, f + k, (sc, sc * rnd.uniform(0.8, 1.2), sc * rnd.uniform(0.7, 1.0)))
                a = pk * min(1.0, t / 0.18) * (1 - max(0.0, (t - 0.3) / 0.7)) ** 1.4
                alpha_key(o, f + k, a)
            scale_key(o, f - 1, 0, "CONSTANT")
            scale_key(o, f + L + 1, 0, "CONSTANT")
            o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))
            out.append(o)
            i += 1
        f += every
    return out


def ripples(path, f0, f1, every=10, life=24, r0=0.05, r1=0.5, thick=0.012, seed=3, z=0.0):
    me = None
    out = []
    f = f0
    i = 0
    while f < f1:
        c = path(f)
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=thick, major_segments=32, minor_segments=4,
                                         location=(0, 0, 0))
        o = bpy.context.active_object
        o.name = f"rip_{seed}_{i}"
        H.link(o, m_ripple())
        loc_key(o, f, (c.x, c.y, z + 0.01))
        scale_key(o, f - 1, 0, "CONSTANT")
        scale_key(o, f, (r0, r0, 1))
        scale_key(o, f + life, (r1, r1, 1))
        alpha_key(o, f, 1.0)
        alpha_key(o, f + life, 0.0)
        scale_key(o, f + life + 1, 0, "CONSTANT")
        out.append(o)
        i += 1
        f += every
    return out


# ---------------------------------------------------------------- 火（有光暈）


def flame(path, f0, f1, size=0.25, seed=4, light_energy=60, big_halo=False):
    """黃色火焰：幾舌水滴形火（芯黃白、外層橙）＋半透明光暈波＋點光；f0 長出、f1 收細。"""
    rnd = random.Random(seed)
    root = H.empty(f"flame_{seed}")
    tear = mesh_teardrop()
    parts = []
    spec = [(0, 0, 1.0, 0.75, m_flame_out()), (0.07, 0.04, 0.7, 0.5, m_flame_out()), (-0.08, -0.02, 0.75, 0.5, m_flame_out()),
            (0.02, -0.06, 0.6, 0.45, m_flame_out()), (0, 0, 0.62, 0.42, m_flame_core()), (0.03, 0.02, 0.45, 0.3, m_flame_core())]
    for j, (dx, dy, h, w, mm) in enumerate(spec):
        o = _obj(f"flame_{seed}_{j}", tear, mm, loc=(dx * size * 2.5, dy * size * 2.5, 0), parent=root)
        parts.append((o, h, w))
    halo = _obj(f"flame_{seed}_halo", mesh_ico(2), m_flame_halo(), loc=(0, 0, size * 0.9), parent=root)
    halo2 = _obj(f"flame_{seed}_halo2", mesh_ico(2), m_flame_halo(), loc=(0, 0, size * 0.7), parent=root)
    ld = bpy.data.lights.new(f"flame_light_{seed}", "POINT")
    ld.color = (1.0, 0.72, 0.3)
    ld.shadow_soft_size = 0.2
    lo = bpy.data.objects.new(f"flame_light_{seed}", ld)
    bpy.context.scene.collection.objects.link(lo)
    lo.parent = root
    lo.location = (0, 0, size * 1.2)
    grow = 8
    for f in range(f0 - 1, f1 + grow + 2, 2):
        g = min(1.0, max(0.0, (f - f0) / grow))
        if f > f1:
            g = max(0.0, 1 - (f - f1) / grow)
        g = g * g * (3 - 2 * g)
        loc_key(root, f, path(f))
        for j, (o, h, w) in enumerate(parts):
            fl = 1.0 + 0.22 * math.sin(f * 1.7 + j * 2.1) + 0.12 * math.sin(f * 3.1 + j)
            sw = 1.0 + 0.1 * math.sin(f * 2.3 + j * 1.3)
            key(o, "scale", f, [w * size * sw * g, w * size * sw * g, h * size * 2.2 * fl * g])
            key(o, "rotation_euler", f, [0.12 * math.sin(f * 0.9 + j), 0.12 * math.cos(f * 1.1 + j), 0])
        hs = size * (1.25 + 0.08 * math.sin(f * 1.3)) * g
        scale_key(halo, f, (hs, hs, hs * 1.35))
        hs2 = size * (1.65 + 0.1 * math.sin(f * 0.9)) * g
        scale_key(halo2, f, (hs2, hs2, hs2 * 1.2) if big_halo else 0)
        ld.energy = light_energy * g * (0.85 + 0.15 * math.sin(f * 2.2))
        ld.keyframe_insert("energy", frame=f)
    return root


# ---------------------------------------------------------------- 卡通爆炸


def explosion(center, f, scale=1.0, seed=5, water_z=0.0, n_drops=40, n_debris=10, n_smoke=10, crown=True,
              ring=True, light_energy=3000, smoke_mat=None, drop_mat=None, burst_cols=None, flash=True, burst=True,
              drop_speed=(3.0, 6.0), drop_size=(0.06, 0.16), ring_r=4.5, flash_max=3.0, burst_k=1.0, burst_len=16):
    """卡通爆炸：閃光 → 星形火球 → 水花冠、水滴、碎片四濺 → 煙慢慢淡出。
    2026-11-27：burst_k＝星形火球大細倍數、burst_len＝火球幾多格散晒（預設 16；收細閃光用）。"""
    rnd = random.Random(seed)
    c = Vector(center)
    S = scale
    out = []
    # 閃光
    if flash:
        fl = _obj(f"ex_flash_{seed}", mesh_ico(2), m_flash(), loc=c + Vector((0, 0, 0.3 * min(S, flash_max / 3.0))))
        scale_key(fl, f - 1, 0, "CONSTANT")
        FS = min(S, flash_max / 3.0)
        scale_key(fl, f, 0.3 * FS)
        scale_key(fl, f + 3, 2.2 * FS)
        scale_key(fl, f + 9, 3.0 * FS)
        alpha_key(fl, f, 1.0)
        alpha_key(fl, f + 3, 0.9)
        alpha_key(fl, f + 9, 0.0)
        scale_key(fl, f + 10, 0, "CONSTANT")
        out.append(fl)
    # 星形火球（兩層：黃、橙）
    for j, (mm, sz, dl) in enumerate(((m_burst2(), 1.5, 0), (m_burst(), 1.05, 1)) if burst else ()):
        b = _obj(f"ex_burst_{seed}_{j}", mesh_spiky(seed + j), mm, loc=c + Vector((0, 0, 0.5 * S)))
        b.rotation_euler = (rnd.uniform(0, 1), rnd.uniform(0, 1), rnd.uniform(0, 6))
        sz = sz * burst_k
        L = max(6, int(burst_len))
        q = lambda x: max(1, int(round(x * L / 16)))      # noqa: E731
        scale_key(b, f - 1 + dl, 0, "CONSTANT")
        scale_key(b, f + dl, 0.2 * S * sz)
        scale_key(b, f + q(4) + dl, 1.0 * S * sz, "BEZIER")
        scale_key(b, f + q(10) + dl, 1.15 * S * sz)
        scale_key(b, f + L + dl, 0.6 * S * sz)
        alpha_key(b, f + q(8) + dl, 1.0)
        alpha_key(b, f + L + dl, 0.0)
        scale_key(b, f + L + 1 + dl, 0, "CONSTANT")
        key(b, "rotation_euler", f, [None, None, b.rotation_euler.z])
        key(b, "rotation_euler", f + L, [None, None, b.rotation_euler.z + 0.6])
        key(b, "location", f + dl, list(c + Vector((0, 0, 0.4 * S))))
        key(b, "location", f + L + dl, list(c + Vector((0, 0, 1.0 * S))))
        out.append(b)
    # 光
    if light_energy:
        ld = bpy.data.lights.new(f"ex_light_{seed}", "POINT")
        ld.color = (1.0, 0.8, 0.45)
        ld.shadow_soft_size = 0.5
        lo = bpy.data.objects.new(f"ex_light_{seed}", ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = c + Vector((0, 0, 1.0 * S))
        for ff, e in ((f - 1, 0), (f, light_energy * S * S), (f + 4, light_energy * 0.6 * S * S), (f + 14, 0)):
            ld.energy = e
            ld.keyframe_insert("energy", frame=ff)
    # 水花冠
    if crown:
        cone_me = None
        n = 14
        for k in range(n):
            a = k / n * math.tau + rnd.uniform(-0.1, 0.1)
            bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.14 * S, radius2=0.0, depth=1.0,
                                            location=(0, 0, 0))
            o = bpy.context.active_object
            o.name = f"ex_crown_{seed}_{k}"
            for v in o.data.vertices:
                v.co.z += 0.5
            H.link(o, drop_mat or m_spray(), smooth=True)
            r = 0.55 * S
            o.location = c + Vector((math.cos(a) * r, math.sin(a) * r, water_z))
            o.rotation_mode = "QUATERNION"   # 向外斜
            dirv = Vector((math.cos(a) * 0.45, math.sin(a) * 0.45, 1.0)).normalized()
            o.rotation_quaternion = dirv.to_track_quat("Z", "Y")
            hgt = S * rnd.uniform(1.6, 2.6)
            key(o, "scale", f - 1, [0, 0, 0], "CONSTANT")
            key(o, "scale", f, [1, 1, 0.1])
            key(o, "scale", f + 6, [1, 1, hgt], "BEZIER")
            key(o, "scale", f + 18, [0.8, 0.8, hgt * 0.7])
            key(o, "scale", f + 30, [0.5, 0.5, 0.05])
            alpha_key(o, f + 18, 1.0)
            alpha_key(o, f + 30, 0.0)
            key(o, "scale", f + 31, [0, 0, 0], "CONSTANT")
            out.append(o)
    # 水滴＋碎片（拋物線）
    g = -9.8 * max(0.6, S ** 0.5)
    for k in range(n_drops + n_debris):
        deb = k >= n_drops
        a = rnd.uniform(0, math.tau)
        el = rnd.uniform(0.9, 1.35)
        sp = rnd.uniform(*drop_speed) * S ** 0.7
        v = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))) * sp
        if deb:
            o = _obj(f"ex_deb_{seed}_{k}", mesh_ico(1, False), sodium_mat() if k % 2 else m_dark_smoke())
            s = rnd.uniform(0.05, 0.11) * S
        else:
            o = _obj(f"ex_drop_{seed}_{k}", mesh_ico(1), drop_mat or m_spray())
            s = rnd.uniform(*drop_size) * S
        p = c + Vector((0, 0, 0.3 * S))
        scale_key(o, f - 1, 0, "CONSTANT")
        land = None
        for t in range(0, 48, 2):
            tt = t / 24
            pp = p + v * tt + Vector((0, 0, 0.5 * g * tt * tt))
            if pp.z < water_z and t > 4:
                land = f + t
                pp.z = water_z
                loc_key(o, f + t, pp)
                break
            loc_key(o, f + t, pp)
            scale_key(o, f + t, s * (1.0 if deb else (1.0 + 0.3 * math.sin(t))))
        e = land if land else f + 46
        alpha_key(o, e - 6, 1.0)
        alpha_key(o, e, 0.0)
        scale_key(o, e + 1, 0, "CONSTANT")
        out.append(o)
    # 煙
    sm = smoke_mat or m_dark_smoke()
    for k in range(n_smoke * 2):
        a = rnd.uniform(0, math.tau)
        o = _obj(f"ex_smk_{seed}_{k}", mesh_puff(k % 5), sm)
        rr = rnd.uniform(0.6, 1.9)
        p0 = c + Vector((math.cos(a) * 0.3 * S, math.sin(a) * 0.3 * S, 0.6 * S))
        p1 = c + Vector((math.cos(a) * rr * S, math.sin(a) * rr * S, (1.4 + rnd.uniform(0, 2.0)) * S))
        L = int(rnd.uniform(40, 66))
        sz = rnd.uniform(0.35, 0.95)
        pk = rnd.uniform(0.5, 0.85)
        scale_key(o, f + 3, 0, "CONSTANT")
        for t in range(4, L + 1, 4):
            w = t / L
            we = 1 - (1 - w) ** 2
            loc_key(o, f + t, p0.lerp(p1, we))
            scale_key(o, f + t, S * sz * (0.5 + 0.9 * we))
            alpha_key(o, f + t, pk * min(1.0, w / 0.15) * (1 - max(0.0, (w - 0.35) / 0.65)) ** 1.3)
        scale_key(o, f + L + 1, 0, "CONSTANT")
        out.append(o)
    # 衝擊波水圈
    if ring:
        out += ripples(lambda ff: c, f, f + 1, every=10, life=22, r0=0.3 * S, r1=ring_r * S, thick=0.05 * min(1.0, S), seed=seed + 50,
                       z=water_z)
    return out


# ---------------------------------------------------------------- 水柱＋蒸氣雲


def water_column(center, f0, height=45.0, radius=5.0, rise=20, hold=26, fall=30, seed=8):
    """巨型水柱：急升（ease-out）→ 頂部散開 → 塌返落嚟；return root。"""
    c = Vector(center)
    root = H.empty(f"col_root_{seed}", loc=c)
    bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=1.0, radius2=0.55, depth=1.0, location=(0, 0, 0))
    col = bpy.context.active_object
    col.name = f"col_{seed}"
    for v in col.data.vertices:
        v.co.z += 0.5
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.subdivide(number_cuts=6)
    bpy.ops.object.mode_set(mode="OBJECT")
    tex = bpy.data.textures.new(f"col_tex_{seed}", "CLOUDS")
    tex.noise_scale = 0.35
    dm = col.modifiers.new("disp", "DISPLACE")
    dm.texture = tex
    dm.strength = 0.25
    H.link(col, m_spray(), smooth=True)
    col.parent = root
    scale_key(col, f0 - 1, 0, "CONSTANT")
    key(col, "scale", f0, [radius * 0.6, radius * 0.6, 0.5])
    key(col, "scale", f0 + rise, [radius, radius, height], "BEZIER", "EASE_OUT")
    key(col, "scale", f0 + rise + hold, [radius * 1.1, radius * 1.1, height * 1.03])
    key(col, "scale", f0 + rise + hold + fall, [radius * 1.6, radius * 1.6, 0.5])
    alpha_key(col, f0 + rise + hold, 1.0)
    alpha_key(col, f0 + rise + hold + fall, 0.0)
    scale_key(col, f0 + rise + hold + fall + 1, 0, "CONSTANT")
    return root


def steam_cloud(center, f0, height=40.0, size=9.0, n=26, life=150, seed=9, f_end=None, mushroom=True):
    """蒸氣蘑菇雲：幼莖（跟水柱升）→ 頂部扁闊嘅帽（外圈大、向外捲）→ 海面一圈底湧；全部柔和半透明、慢慢淡出。
    n＝大約幾多嚿（2026-11-26 改：多啲、細啲，唔似棉花球）。"""
    rnd = random.Random(seed)
    c = Vector(center)
    out = []
    N = n * 2
    for k in range(N):
        part = "cap" if k < N * 0.5 else ("stem" if k < N * 0.8 else "base")
        a = rnd.uniform(0, math.tau)
        d = int(rnd.uniform(0, 10))
        if part == "cap":
            ring = rnd.random() < 0.65                    # 外圈（捲邊）定中間（帽頂）
            r = size * (rnd.uniform(0.55, 1.05) if ring else rnd.uniform(0.0, 0.5))
            pz = height * (rnd.uniform(0.86, 1.0) if ring else rnd.uniform(0.98, 1.12))
            p0 = c + Vector((math.cos(a) * r * 0.15, math.sin(a) * r * 0.1, pz * 0.55))
            s1 = size * rnd.uniform(0.28, 0.5) * (1.1 if ring else 0.9)
            d += 8                                         # 帽遲少少先開（似由莖頂翻出嚟）
        elif part == "stem":
            r = size * rnd.uniform(0.0, 0.16)
            pz = height * rnd.uniform(0.1, 0.85)
            p0 = c + Vector((math.cos(a) * r * 0.3, math.sin(a) * r * 0.3, pz * 0.1))
            s1 = size * rnd.uniform(0.14, 0.26)
        else:
            r = size * rnd.uniform(0.5, 1.4)
            pz = height * rnd.uniform(0.0, 0.06)
            p0 = c + Vector((math.cos(a) * r * 0.2, math.sin(a) * r * 0.2, 0.0))
            s1 = size * rnd.uniform(0.18, 0.32)
        p1 = c + Vector((math.cos(a) * r, math.sin(a) * r * 0.6, pz))
        o = _obj(f"steam_{seed}_{k}", mesh_puff(k % 5), m_steam())
        L = int(life * rnd.uniform(0.85, 1.1))
        if f_end:
            L = min(L, f_end - (f0 + d))
        scale_key(o, f0 + d - 1, 0, "CONSTANT")
        for t in range(0, L + 1, 4):
            w = t / L
            we = 1 - (1 - min(1.0, w * 3.0)) ** 3   # 頭三分一時間升到位
            loc_key(o, f0 + d + t, p0.lerp(p1, we) + Vector((w * size * 0.25, 0, w * size * 0.3)))
            scale_key(o, f0 + d + t, s1 * (0.3 + 0.7 * we + 0.35 * w))
            alpha_key(o, f0 + d + t, 0.8 * min(1.0, w / 0.06) * (1 - max(0.0, (w - 0.45) / 0.55)) ** 1.1)
        scale_key(o, f0 + d + L + 1, 0, "CONSTANT")
        o.rotation_euler = (rnd.uniform(0, 3), rnd.uniform(0, 3), rnd.uniform(0, 3))
        out.append(o)
    return out


# ---------------------------------------------------------------- 粉紅暈


def pink_patch(center, f0, f_full, f_gone, r0=1.0, r1=14.0, peak=0.75, z=0.18, quick=False, alpha=0.88, name="pink_patch"):
    """淡粉紅色一片喺海面暈開再散走（只係示意鹼性）。邊位軟（徑向漸變）。
    2026-11-27 quick=True：一出現就開始散（唔脹大，r0→略細），f_gone 前散晒；f_full 唔用。"""
    m = bpy.data.materials.new("fx_pink")
    m.use_nodes = True
    nt = m.node_tree
    p = H._principled(m)
    # 2026-11-26：之前半透明粉紅疊藍海變咗紫 → 中心幾乎唔透明、自己發光，睇落係淡粉紅
    p.inputs["Base Color"].default_value = H.hex2rgb("#FFA8CF")
    ek = "Emission Color" if "Emission Color" in p.inputs else "Emission"
    p.inputs[ek].default_value = H.hex2rgb("#FF8FC0")
    p.inputs["Emission Strength"].default_value = 0.45
    p.inputs["Roughness"].default_value = 0.4
    tc = nt.nodes.new("ShaderNodeTexCoord")
    grad = nt.nodes.new("ShaderNodeTexGradient")
    grad.gradient_type = "SPHERICAL"
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (1, 1, 1, 1)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.0
    nmr = nt.nodes.new("ShaderNodeMapRange")
    nmr.inputs["From Min"].default_value = 0.3
    nmr.inputs["From Max"].default_value = 0.7
    nmr.inputs["To Min"].default_value = 0.75
    nmr.inputs["To Max"].default_value = 1.0
    mixn = nt.nodes.new("ShaderNodeMath")
    mixn.operation = "MULTIPLY"
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(tc.outputs["Object"], grad.inputs["Vector"])
    nt.links.new(grad.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mixn.inputs[0])
    nt.links.new(noise.outputs["Fac"], nmr.inputs["Value"])
    nt.links.new(nmr.outputs["Result"], mixn.inputs[1])
    # 散走：唔係成片變透明（半透明粉紅疊藍海會變紫），而係由邊位一忽忽溶走——
    # mask = smoothstep(thr, thr+0.18, 形狀×雜訊)，thr 由 0 key 去 1；仍見到嘅位保持唔透明，所以一直係淡粉紅
    dis = nt.nodes.new("ShaderNodeMapRange")
    dis.name = "dissolve"
    dis.interpolation_type = "SMOOTHSTEP"
    dis.inputs["From Min"].default_value = 0.0
    dis.inputs["From Max"].default_value = 0.35
    nt.links.new(mixn.outputs[0], dis.inputs["Value"])
    nt.links.new(dis.outputs["Result"], mul.inputs[0])
    nt.links.new(oi.outputs["Alpha"], mul.inputs[1])
    nt.links.new(mul.outputs[0], p.inputs["Alpha"])
    H._blend(m)
    c = Vector(center)
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=1.0, fill_type="NGON", location=(c.x, c.y, z))
    o = bpy.context.active_object
    o.name = name
    H.link(o, m)
    if quick:
        scale_key(o, f0 - 1, 0, "CONSTANT")
        key(o, "scale", f0, [r0, r0 * 0.8, 1])
        key(o, "scale", f_gone, [r0 * 0.85, r0 * 0.68, 1])
        alpha_key(o, f0, 0.0)
        alpha_key(o, f0 + 4, alpha)
        alpha_key(o, f_gone, alpha)
        sock_a, sock_b = dis.inputs["From Min"], dis.inputs["From Max"]
        for f, thr in ((f0 + 3, 0.0), (f_gone - 3, 0.62), (f_gone, 0.9)):
            sock_a.default_value = thr
            sock_b.default_value = thr + 0.35
            sock_a.keyframe_insert("default_value", frame=f)
            sock_b.keyframe_insert("default_value", frame=f)
        scale_key(o, f_gone + 1, 0, "CONSTANT")
        key(o, "rotation_euler", f0, [0, 0, 0])
        key(o, "rotation_euler", f_gone, [0, 0, 0.3])
        return o
    scale_key(o, f0 - 1, 0, "CONSTANT")
    key(o, "scale", f0, [r0, r0 * 0.8, 1])
    key(o, "scale", f_full, [r1 * 0.7, r1 * 0.55, 1], "BEZIER", "EASE_OUT")
    key(o, "scale", f_gone, [r1, r1 * 0.8, 1])
    alpha_key(o, f0, 0.0)
    alpha_key(o, f0 + 10, 0.88)
    alpha_key(o, f_gone, 0.88)
    sock_a, sock_b = dis.inputs["From Min"], dis.inputs["From Max"]
    for f, thr in ((f0, 0.0), (f_full, 0.0), (f_gone - 4, 0.62), (f_gone, 0.85)):
        sock_a.default_value = thr
        sock_b.default_value = thr + 0.35
        sock_a.keyframe_insert("default_value", frame=f)
        sock_b.keyframe_insert("default_value", frame=f)
    scale_key(o, f_gone + 1, 0, "CONSTANT")
    key(o, "rotation_euler", f0, [0, 0, 0])
    key(o, "rotation_euler", f_gone, [0, 0, 0.5])
    return o


# ---------------------------------------------------------------- 後製：發光（compositor glare / bloom）


def setup_glow(threshold=1.0, strength=0.9, size=0.6, quality="Medium"):
    sc = bpy.context.scene
    ng = bpy.data.node_groups.new("comp_glow", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Bloom"
    gl.inputs["Quality"].default_value = quality
    gl.inputs["Threshold"].default_value = threshold
    gl.inputs["Strength"].default_value = strength
    gl.inputs["Size"].default_value = size
    out = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs[0], out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True
    return gl
