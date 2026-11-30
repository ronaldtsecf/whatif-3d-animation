# 鏡頭 4 中間嘅「真事」插畫：雪地冰湖、崖邊、幾個桶滾落冰面爆開（舊相片啡調）
# 喺遠處（x=1000）另砌一個場，用另一部鏡頭；靠 timeline marker 切鏡頭。之後先疊「1947 美國」字。
import bpy
import bmesh
import math
import random
from mathutils import Vector

import harbour as H
import fx as FX
import mascot as M

V = Vector((1000, 0, 0))
SEPIA = {"snow": "#EFE4CC", "ice": "#D9CDB2", "ice2": "#BFAE8A", "crack": "#7A6446", "shine": "#FFF6E2", "cliff": "#8A6A49", "cliff2": "#6E5238",
         "tree": "#4A3A2A", "barrel": "#4E3826", "band": "#2E2219", "sky0": "#F1E4C8", "sky1": "#B49A72"}


def _m(name, col, rough=0.9, emit=0.15):
    return H.mat("vg_" + name, SEPIA[col], rough=rough, emit=SEPIA[col], strength=emit)


def barrel_starts(f_in, f_out, n=6):
    """每個桶開始滾嘅格（第 k 個桶喺 f0+29+2k 格爆）。插畫短（< 5 秒）就照舊 4 個、每 9 格一個。"""
    if f_out - f_in < 120:
        return [f_in + 4 + k * 9 for k in range(4)]
    first, last = f_in + 10, f_out - 46
    return [int(round(first + (last - first) * k / (n - 1))) for k in range(n)]


def build(f_in, f_out, cam_main):
    sc = bpy.context.scene
    rnd = random.Random(47)
    root = H.empty("vignette", loc=V)
    # 天幕（包住成個場嘅大球，只係俾鏡頭見到，啡色漸變）
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=300, location=V)
    dome = bpy.context.active_object
    dome.name = "vg_dome"
    m = bpy.data.materials.new("vg_dome")
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = H.hex2rgb(SEPIA["sky0"])
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = H.hex2rgb(SEPIA["sky1"])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs[0], nt.nodes.get("Material Output").inputs["Surface"])
    dome.data.materials.append(m)
    dome.visible_shadow = False
    # 冰湖（前景）同雪地
    lake = H.add("plane", V + Vector((0, 10, 0)), (60, 30, 1))
    H.link(lake, _m("ice", "ice", rough=0.15, emit=0.12))
    # 2026-11-26：冰湖感覺要明顯 → 冰面一塊塊（淺色冰板＋深色裂紋網）、幾條反光、岸邊積雪
    for k in range(16):   # 冰板（淺色、略為唔規則）
        p = V + Vector((rnd.uniform(-16, 16), rnd.uniform(-1, 22), 0.01))
        s = H.add("plane", p, (rnd.uniform(1.5, 3.5), rnd.uniform(0.8, 1.8), 1), rot=(0, 0, rnd.uniform(0, 3)))
        H.link(s, _m("ice2", "ice2", rough=0.4, emit=0.1))
    m_crack = _m("crack", "crack", rough=0.8, emit=0.0)
    for k in range(14):   # 裂紋：一條條之字形深色幼線
        x, y = rnd.uniform(-15, 15), rnd.uniform(0, 22)
        a = rnd.uniform(0, math.pi)
        for seg in range(rnd.randint(3, 6)):
            L = rnd.uniform(1.2, 3.0)
            a += rnd.uniform(-0.7, 0.7)
            cx, cy = x + math.cos(a) * L / 2, y + math.sin(a) * L / 2
            ln = H.add("plane", V + Vector((cx, cy, 0.02)), (L / 2, 0.045, 1), rot=(0, 0, a))
            H.link(ln, m_crack)
            x, y = x + math.cos(a) * L, y + math.sin(a) * L
    m_shine = _m("shine", "shine", rough=0.1, emit=0.6)
    for k in range(6):    # 冰面反光（斜斜幾條淺色光帶）
        p = V + Vector((rnd.uniform(-12, 12), rnd.uniform(2, 20), 0.025))
        sh = H.add("plane", p, (rnd.uniform(1.5, 3.0), 0.12, 1), rot=(0, 0, math.radians(25)))
        H.link(sh, m_shine)
    for k in range(10):   # 湖邊積雪堆
        p = V + Vector((rnd.uniform(-20, 20), rnd.uniform(26, 29), 0.0))
        sn = H.add("ico", p, (rnd.uniform(1.5, 3.0), rnd.uniform(1.0, 1.8), rnd.uniform(0.4, 0.9)), subdivisions=2)
        H.link(sn, _m("snow", "snow", emit=0.2), smooth=True)
    # 崖（後面一排低多邊形石崖，頂有雪）
    bm = bmesh.new()
    xs = [x * 2.0 for x in range(-16, 17)]
    top, bot, back = [], [], []
    for x in xs:
        h = 7.5 + 1.8 * math.sin(x * 0.31) + rnd.uniform(-0.6, 0.6)
        bot.append(bm.verts.new((x, 30 + rnd.uniform(-0.6, 0.6), 0)))
        top.append(bm.verts.new((x, 33 + rnd.uniform(-0.4, 0.4), h)))
        back.append(bm.verts.new((x, 42, h + 0.5)))
    for i in range(len(xs) - 1):
        bm.faces.new([bot[i], bot[i + 1], top[i + 1], top[i]])
        bm.faces.new([top[i], top[i + 1], back[i + 1], back[i]])
    me = bpy.data.meshes.new("vg_cliff")
    bm.to_mesh(me)
    bm.free()
    cliff = bpy.data.objects.new("vg_cliff", me)
    sc.collection.objects.link(cliff)
    cliff.location = V
    me.materials.append(_m("cliff", "cliff", emit=0.1))
    # 崖頂雪＋樹
    snowtop = H.add("cube", V + Vector((0, 37.5, 8.3)), (34, 4.5, 0.4))
    H.link(snowtop, _m("snow", "snow", emit=0.2))
    for k in range(14):
        x = rnd.uniform(-30, 30)
        if -6 < x < 6:
            continue
        t = H.add("cone", V + Vector((x, rnd.uniform(36, 41), 10.5)), (1, 1, 1), vertices=7, radius1=1.0,
                  radius2=0.0, depth=rnd.uniform(3.5, 5))
        H.link(t, _m("tree", "tree", emit=0.05))
    # 岸邊雪地（前景下面）
    near = H.add("cube", V + Vector((0, -6, -0.2)), (60, 6, 0.4))
    H.link(near, _m("snow", "snow", emit=0.2))
    # 光（暖色，只照呢度：用細範圍嘅 area light）
    ld = bpy.data.lights.new("vg_light", "AREA")
    ld.energy = 30000
    ld.size = 40
    ld.color = (1.0, 0.88, 0.7)
    lo = bpy.data.objects.new("vg_light", ld)
    sc.collection.objects.link(lo)
    lo.location = V + Vector((-10, -10, 40))
    lo.rotation_euler = (math.radians(25), math.radians(-15), 0)

    # 桶：由崖頂邊滾落去冰面，一個接一個爆
    barrels = []
    m_b = _m("barrel", "barrel", rough=0.6, emit=0.05)
    m_band = _m("band", "band", rough=0.5, emit=0.0)
    # 2026-11-26 真聲版：插畫段跟旁白拉長到約 7 秒 →「一桶一桶」：6 個桶平均分佈喺成段（計法同 post/build.py barrel_booms 一樣）
    starts = barrel_starts(f_in, f_out)
    n = len(starts)
    booms = []
    for k in range(n):
        b = H.empty(f"vg_barrel_{k}")
        # 2026-11-26：桶大啲（半徑 0.55 → 1.05），遠鏡都認得出係油桶
        body = H.add("cyl", (0, 0, 0), (1.05, 1.05, 1.5), vertices=20)
        H.link(body, m_b, True, b)
        for zz in (-0.85, 0.0, 0.85):
            band = H.add("cyl", (0, 0, zz), (1.08, 1.08, 0.09), vertices=20)
            H.link(band, m_band, True, b)
        x = -9.0 + k * (18.0 / max(1, n - 1)) + rnd.uniform(-0.5, 0.5)
        f0 = starts[k]
        t_fall = 16
        p_top = V + Vector((x, 33.5, 8.9))
        p_edge = V + Vector((x, 32.5, 8.2))
        p_land = V + Vector((x + rnd.uniform(-1, 1), 24 - k * 0.8, 1.05))
        f_land = f0 + 10 + t_fall
        # 滾（橫放，繞 X 轉）
        b.rotation_euler = (0, math.radians(90), 0)
        FX.loc_key(b, f_in - 2, p_top)
        FX.loc_key(b, f0, p_top)
        FX.loc_key(b, f0 + 10, p_edge)
        for t in range(1, t_fall + 1):
            w = t / t_fall
            p = p_edge.lerp(p_land, w)
            p.z = p_edge.z + (p_land.z - p_edge.z) * w * w + 1.2 * w * (1 - w)
            FX.loc_key(b, f0 + 10 + t, p)
        M.key(b, "rotation_euler", f0, [0, math.radians(90), 0])
        M.key(b, "rotation_euler", f_land, [-math.radians(700), math.radians(90), 0])
        f_boom = f_land + 3 + k * 2
        FX.scale_key(b, f_boom, 1.0, "CONSTANT")
        FX.scale_key(b, f_boom + 1, 0.0, "CONSTANT")
        booms.append((p_land, f_boom))
        barrels.append(b)
    for k, (p, fb) in enumerate(booms):
        # 2026-11-27 v2：黃色閃光／火球收細、短啲（獨立審片：大爆炸閃光太搶），保留桶落冰面爆開（冰花、碎片、煙）
        FX.explosion(p, fb, scale=1.6, seed=470 + k, water_z=V.z + 0.1, n_drops=18, n_debris=8, n_smoke=9,
                     crown=True, light_energy=0, drop_mat=_m("snow", "snow", emit=0.4), ring_r=3.0,
                     flash_max=1.0, burst_k=0.45, burst_len=8)
    # 鏡頭
    cd = bpy.data.cameras.new("vg_cam")
    cd.lens = 30
    cd.shift_y = -0.063
    cd.clip_end = 900
    cam = bpy.data.objects.new("vg_cam", cd)
    sc.collection.objects.link(cam)
    tgt = H.empty("vg_cam_tgt")
    tr = cam.constraints.new("TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    M.key(cam, "location", f_in, list(V + Vector((2.0, 6.0, 6.5))), "BEZIER")
    M.key(cam, "location", f_out, list(V + Vector((1.2, 8.5, 6.0))), "BEZIER")
    M.key(tgt, "location", f_in, list(V + Vector((0.5, 30, 4.6))))
    M.key(tgt, "location", f_out, list(V + Vector((0.0, 30, 4.0))))
    # 舊相框：鏡頭前面一塊半透明啡色暗角
    vig = H.add("plane", (0, 0, -0.2), (0.16, 0.26, 1))
    vig.parent = cam
    vm = bpy.data.materials.new("vg_vignette")
    vm.use_nodes = True
    nt = vm.node_tree
    for nd in list(nt.nodes):
        if nd.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(nd)
    tc2 = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 0.62, 1.0)
    gr = nt.nodes.new("ShaderNodeTexGradient")
    gr.gradient_type = "SPHERICAL"
    rp = nt.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].position = 0.48
    rp.color_ramp.elements[0].color = (0.2, 0.2, 0.2, 1)
    rp.color_ramp.elements[1].position = 0.74
    rp.color_ramp.elements[1].color = (1, 1, 1, 1)
    tr_ = nt.nodes.new("ShaderNodeBsdfTransparent")
    em2 = nt.nodes.new("ShaderNodeEmission")
    em2.inputs["Color"].default_value = H.hex2rgb("#2A1C10")
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc2.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], gr.inputs["Vector"])
    nt.links.new(gr.outputs["Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], mx.inputs["Fac"])
    nt.links.new(em2.outputs[0], mx.inputs[1])
    nt.links.new(tr_.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], nt.nodes.get("Material Output").inputs["Surface"])
    H._blend(vm)
    vig.data.materials.append(vm)
    vig.visible_shadow = False
    # 用 marker 切鏡頭
    for nm, f, c in (("main_a", 1, cam_main), ("story", f_in, cam), ("main_b", f_out, cam_main)):
        mk = sc.timeline_markers.new(nm, frame=f)
        mk.camera = c
    return cam
