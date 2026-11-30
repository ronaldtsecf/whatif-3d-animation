# 共用庫（chachaanteng.py）：ep06「呼氣變乾冰」加，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 茶餐廳場景：綠白紙皮石地、卡位（高背卡座＋檯）、牆身綠色下半、紅底菜牌、掛牆鐘（指針可以快轉）、吊扇、
# 報紙、奶茶杯（杯入面唔准有乾冰同霧）、伙記（企喺度、圍裙）同拖把。
# 座標：地面 z=0；卡位向住 -Y（鏡頭由 -Y 望去 +Y）；mascot 坐喺卡座 y≈SEAT_Y。
import bpy
import math
import random
from mathutils import Vector

import harbour as H
import mascot as M
import comedy as C

R = math.radians
key = M.key
SEAT_Y = 1.05        # mascot 坐嘅卡座（root 喺呢個 y）
SEAT_H = 0.42
TABLE = Vector((0, 0.5, 0.82))   # 檯面中心


def _font():
    import os
    p = __import__("whatif_env").FONT
    if os.path.exists(p):
        try:
            return bpy.data.fonts.load(p, check_existing=True)
        except Exception:
            return None
    return None


def text3d(name, body, loc, size, mat, parent=None, rot=(90, 0, 0), extrude=0.005, align="CENTER"):
    """3D 字（中文用 Noto Sans HK；冇字體就用 Blender 預設）。"""
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.size = size
    cu.extrude = extrude
    f = _font()
    if f is not None and any(ord(c) > 127 for c in body):
        cu.font = f
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat)
    o.parent = parent
    o.location = loc
    o.rotation_euler = tuple(R(v) for v in rot)
    return o


def _checker_floor(name, size=(14, 10), c1="#358866", c2="#C8BEA4", scale=70.0):
    m = bpy.data.materials.new(name + "_mat")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    ck = nt.nodes.new("ShaderNodeTexChecker")
    ck.inputs["Color1"].default_value = H.hex2rgb(c1)
    ck.inputs["Color2"].default_value = H.hex2rgb(c2)
    ck.inputs["Scale"].default_value = scale
    nt.links.new(ck.outputs["Color"], p.inputs["Base Color"])
    p.inputs["Roughness"].default_value = 0.55
    o = H.add("plane", (0, 0, 0), (size[0] / 2, size[1] / 2, 1))
    o.name = name
    H.link(o, m)
    return o


def make_clock(name, loc, r=0.28, parent=None):
    """掛牆鐘：白面、深藍框、12 個刻度、時針分針（分針可以快轉）。面向 -Y。return dict(root, minute, hour)。"""
    root = H.empty(name, loc=loc, parent=parent)
    mf = H.mat("clock_frame", "#24407A", rough=0.4)
    mw = H.mat("clock_face", "#FBF7EE", rough=0.6)
    mh = H.mat("clock_hand", "#1A1A1A", rough=0.5)
    mr = H.mat("clock_red", "#D23B2E", rough=0.5)
    C.cyl(name + "_frame", r * 1.08, 0.05, mf, root, rot=(R(90), 0, 0), seg=40)
    C.cyl(name + "_face", r, 0.056, mw, root, (0, -0.002, 0), rot=(R(90), 0, 0), seg=40)
    for k in range(12):
        a = 2 * math.pi * k / 12
        C.box(f"{name}_tick{k}", (0.008 if k % 3 else 0.014, 0.004, 0.03), mh, root,
              (r * 0.82 * math.sin(a), -0.032, r * 0.82 * math.cos(a)), rot=(0, a, 0))
    hour = H.empty(name + "_hour", loc=(0, -0.036, 0), parent=root)
    C.box(name + "_hourm", (0.014, 0.004, r * 0.3), mh, hour, (0, 0, r * 0.25))
    minute = H.empty(name + "_min", loc=(0, -0.04, 0), parent=root)
    C.box(name + "_minm", (0.009, 0.004, r * 0.42), mr, minute, (0, 0, r * 0.38))
    C.cyl(name + "_pin", 0.018, 0.02, mh, root, (0, -0.045, 0), rot=(R(90), 0, 0))
    return dict(root=root, minute=minute, hour=hour)


def spin_clock(c, f0, f1, turns=1.0, start_min=0.0):
    """分針由 f0 至 f1 快轉 turns 圈（時針跟住行 1/12）；ease in-out。"""
    a0 = 2 * math.pi * start_min / 60
    key(c["minute"], "rotation_euler", f0, [0, a0, 0], "BEZIER", "EASE_IN_OUT")
    key(c["minute"], "rotation_euler", f1, [0, a0 + 2 * math.pi * turns, 0])
    key(c["hour"], "rotation_euler", f0, [0, R(90) + a0 / 12, 0], "BEZIER", "EASE_IN_OUT")
    key(c["hour"], "rotation_euler", f1, [0, R(90) + (a0 + 2 * math.pi * turns) / 12, 0])


def make_fan(name, loc):
    """吊扇（天花），return 扇葉 pivot（俾 spin_fan 轉）。"""
    root = H.empty(name, loc=loc)
    m = H.mat("fan_body", "#E9E4D8", rough=0.5)
    mb = H.mat("fan_blade", "#B7793F", rough=0.6)
    C.cyl(name + "_rod", 0.02, 0.4, m, root, (0, 0, 0.2))
    C.cyl(name + "_hub", 0.12, 0.1, m, root)
    piv = H.empty(name + "_piv", parent=root)
    for k in range(4):
        a = k * math.pi / 2
        C.box(f"{name}_b{k}", (0.42, 0.06, 0.008), mb, piv, (0.48 * math.cos(a), 0.48 * math.sin(a), -0.03), rot=(R(6), 0, a))
    return piv


def spin_fan(piv, f0, f1, rps=1.2):
    key(piv, "rotation_euler", f0, [0, 0, 0], "LINEAR")
    key(piv, "rotation_euler", f1, [0, 0, 2 * math.pi * rps * (f1 - f0) / 24], "LINEAR")


def make_newspaper(name="newspaper", w=0.42, h=0.3):
    """攤開嘅報紙（兩版微微摺）：灰白紙、標題黑粗條、一格相、幾行灰字條。原點喺中間、紙面向 -Y。"""
    root = C.empty(name)
    mp = H.mat("news_paper", "#EDEAE1", rough=0.9)
    mk = H.mat("news_ink", "#3A3A3A", rough=0.8)
    mg = H.mat("news_grey", "#9C998F", rough=0.85)
    mph = H.mat("news_photo", "#7FA3C0", rough=0.8)
    for s_ in (-1, 1):
        pg = C.empty(f"{name}_pg{s_}", root, (0, 0, 0))
        pg.rotation_euler = (0, 0, R(s_ * 8))
        C.box(f"{name}_sheet{s_}", (w / 2, 0.003, h / 2), mp, pg, (s_ * w / 2, 0, 0))
        C.box(f"{name}_head{s_}", (w * 0.4, 0.004, 0.025), mk, pg, (s_ * w / 2, -0.002, h * 0.36))
        for k in range(6):
            C.box(f"{name}_ln{s_}_{k}", (w * (0.18 if k % 2 else 0.4), 0.004, 0.006), mg, pg,
                  (s_ * w / 2 + (-w * 0.2 if k % 2 else 0), -0.002, h * 0.2 - k * 0.045))
        if s_ > 0:
            C.box(f"{name}_ph", (w * 0.16, 0.004, h * 0.15), mph, pg, (w * 0.7, -0.003, -h * 0.05))
    return root


def make_milk_tea(name, loc, parent=None):
    """港式奶茶（白杯碟、茶色）。杯入面冇乾冰、冇霧。"""
    root = H.empty(name, loc=loc, parent=parent)
    mw = H.mat("cup_white", "#FAF8F2", rough=0.3)
    mt = H.mat("milk_tea", "#B98552", rough=0.3)
    C.cyl(name + "_saucer", 0.11, 0.012, mw, root, (0, 0, 0.006), seg=24)
    C.cyl(name + "_cup", 0.06, 0.1, mw, root, (0, 0, 0.062), r2=0.07, seg=24)
    C.cyl(name + "_tea", 0.064, 0.004, mt, root, (0, 0, 0.105), seg=24)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.03, minor_radius=0.009, major_segments=16, minor_segments=6)
    h = bpy.context.active_object
    h.name = name + "_handle"
    H.link(h, mw, smooth=True, parent=root)
    h.location = (0.075, 0, 0.065)
    h.rotation_euler = (R(90), 0, 0)
    return root


def make_mop(name="mop"):
    """拖把：長木柄＋灰白布頭。握位喺原點（柄頂），布頭喺本地 -Z 1.3 米。"""
    root = C.empty(name)
    mh = H.mat("mop_handle", "#C08A52", rough=0.6)
    mc = H.mat("mop_cloth", "#D9D6CC", rough=0.95)
    C.cyl(name + "_stick", 0.018, 1.3, mh, root, (0, 0, -0.65))
    head = C.empty(name + "_head", root, (0, 0, -1.3))
    rnd = random.Random(3)
    for k in range(14):
        a = 2 * math.pi * k / 14
        C.tube(f"{name}_str{k}", [(0.02 * math.cos(a), 0.02 * math.sin(a), 0),
                                  (0.12 * math.cos(a + rnd.uniform(-0.2, 0.2)), 0.12 * math.sin(a), -0.09)], 0.018, mc,
               head)
    return dict(root=root, head=head)


def build(name="cct", front_booth=False):
    """砌成個茶餐廳角落，return dict（clock、fan、table、floor…）。front_booth＝要唔要對面卡座（會擋住鏡頭，預設唔要）。"""
    sc = bpy.context.scene
    world = bpy.data.worlds.new(name + "_world")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = H.hex2rgb("#FBEEDA")
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.35
    _checker_floor(name + "_floor")
    m_wall = H.mat("cct_wall", "#F4EBD6", rough=0.9)
    m_wain = H.mat("cct_wain", "#3E8E6E", rough=0.6)
    m_trim = H.mat("cct_trim", "#F28900", rough=0.5)
    m_seat = H.mat("cct_seat", "#8E2F2B", rough=0.45)
    m_seat2 = H.mat("cct_seat2", "#6E2421", rough=0.5)
    m_top = H.mat("cct_tabletop", "#F2E7CF", rough=0.35)
    m_edge = H.mat("cct_tableedge", "#C7CCD1", rough=0.25, metallic=0.8)
    m_board = H.mat("cct_menu", "#C0392B", rough=0.6)
    m_txt = H.mat("cct_menu_txt", "#FFF6E0", rough=0.6, emit="#FFF6E0", strength=0.2)
    m_ceil = H.mat("cct_ceil", "#FBF7EE", rough=0.9)
    # 牆：後牆（y=1.75）、左牆（x=-3.4）
    H.link(H.add("cube", (0, 1.8, 1.8), (6, 0.05, 1.8)), m_wall)
    H.link(H.add("cube", (0, 1.74, 0.55), (6, 0.02, 0.55)), m_wain)
    H.link(H.add("cube", (0, 1.72, 1.1), (6, 0.02, 0.025)), m_trim)
    H.link(H.add("cube", (-3.4, 0, 1.8), (0.05, 6, 1.8)), m_wall)
    H.link(H.add("cube", (-3.36, 0, 0.55), (0.02, 6, 0.55)), m_wain)
    H.link(H.add("cube", (0, 0, 3.6), (6, 6, 0.05)), m_ceil)
    # 卡位：後卡座（mascot 坐）＋前卡座（矮背，對住鏡頭）
    booths = [(SEAT_Y, SEAT_Y + 0.32, 1.25)] + ([(-0.05, -0.37, 0.95)] if front_booth else [])
    for y, back_y, hb in booths:
        H.link(H.bevel(H.add("cube", (0, y, SEAT_H - 0.04), (0.95, 0.27, 0.06)), 0.04, 3), m_seat)
        H.link(H.add("cube", (0, y, (SEAT_H - 0.1) / 2), (0.92, 0.25, (SEAT_H - 0.1) / 2)), m_seat2)
        H.link(H.bevel(H.add("cube", (0, back_y, hb / 2), (0.95, 0.06, hb / 2)), 0.04, 3), m_seat)
    # 檯：單腳鐵檯
    H.link(H.bevel(H.add("cube", tuple(TABLE), (0.75, 0.3, 0.025)), 0.012, 2), m_top)
    H.link(H.add("cube", (TABLE.x, TABLE.y, TABLE.z - 0.03), (0.76, 0.31, 0.012)), m_edge)
    H.link(H.add("cyl", (TABLE.x, TABLE.y, TABLE.z / 2), (0.04, 0.04, TABLE.z / 2), vertices=16), m_edge, True)
    H.link(H.add("cyl", (TABLE.x, TABLE.y, 0.015), (0.28, 0.28, 0.015), vertices=24), m_edge, True)
    # 菜牌（紅底白字）
    items = ["奶茶", "菠蘿油", "餐蛋麵", "西多士", "凍檸茶"]
    for k, it in enumerate(items):
        x = -2.6 + k * 1.3
        H.link(H.add("cube", (x, 1.74, 2.45), (0.55, 0.02, 0.32)), m_board)
        text3d(f"{name}_menu{k}", it, (x, 1.715, 2.48), 0.22, m_txt)
        text3d(f"{name}_price{k}", f"${18 + 4 * k}", (x, 1.715, 2.2), 0.13, m_txt)
    clk = make_clock(name + "_clock", (1.9, 1.7, 1.55))
    fan = make_fan(name + "_fan", (0.6, 0.2, 3.15))
    # 隔籬卡位（背景，冇人）
    for x in (-2.6, 2.6):
        H.link(H.bevel(H.add("cube", (x, SEAT_Y + 0.32, 0.6), (0.6, 0.06, 0.6)), 0.04, 3), m_seat)
        H.link(H.bevel(H.add("cube", (x, 0.5, 0.82), (0.5, 0.3, 0.025)), 0.012, 2), m_top)
        H.link(H.add("cyl", (x, 0.5, 0.41), (0.04, 0.04, 0.41), vertices=16), m_edge, True)
    # 燈
    sun_d = bpy.data.lights.new(name + "_sun", "SUN")
    sun_d.energy = 1.7
    sun_d.color = (1.0, 0.96, 0.9)
    sun = bpy.data.objects.new(name + "_sun", sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (R(50), 0, R(-25))
    for k, (loc, e) in enumerate((((0.5, -1.5, 3.0), 110), ((-1.8, 0.5, 3.2), 55), ((2.2, 0.0, 3.0), 50))):
        ld = bpy.data.lights.new(f"{name}_area{k}", "AREA")
        ld.energy = e
        ld.size = 2.5
        ld.color = (1.0, 0.95, 0.86)
        lo = bpy.data.objects.new(f"{name}_area{k}", ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (0, 0, 0)
    return dict(clock=clk, fan=fan, table=TABLE, seat_y=SEAT_Y, seat_h=SEAT_H)
