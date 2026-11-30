# 共用庫（lab.py）：ep06「呼氣變乾冰」加，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 學校實驗室：實驗枱（黑枱面、白櫃）、白板（化學式，下標用細字砌，唔靠字體有冇 ₂）、試管架、試管（液體可以由清變奶白、
# 底部白色沉澱）、鐵架＋夾（夾住冇針頭針筒）、膠喉、試劑樽層架、門＋掛鈎；老師角色（mascot 同一套模型：高啲、灰髮、鬚、
# 護目鏡戴眼、呔）。
# 安全：實驗由老師做；針筒冇針頭；試管喺架（唔用手拎近面）；全部角色護目鏡戴喺眼。
# 座標：地面 z=0；實驗枱沿 X，枱面高 BENCH_H，枱前邊 y=BENCH_Y0（鏡頭由 -Y 望入去）。
import bpy
import math
import random
from mathutils import Vector

import harbour as H
import mascot as M
import fx as FX
import comedy as C

R = math.radians
key = M.key
BENCH_H = 0.78
BENCH_Y0 = 0.4      # 枱前邊
BENCH_Y1 = 1.2      # 枱後邊


def _text(name, body, loc, size, mat, parent=None, rot=(90, 0, 0), align="LEFT", cjk=False):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.align_x = align
    cu.align_y = "BOTTOM_BASELINE"      # 用 baseline 對齊：中英字型唔同都對得齊，下標先真係低過正文
    cu.size = size
    cu.extrude = 0.002
    if cjk or any(ord(c) > 127 for c in body):
        import os
        p = __import__("whatif_env").FONT
        if os.path.exists(p):
            cu.font = bpy.data.fonts.load(p, check_existing=True)
    o = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat)
    o.parent = parent
    o.location = loc
    o.rotation_euler = tuple(R(v) for v in rot)
    return o


def formula(name, tokens, origin, size, mat, parent=None, gap=0.35):
    """砌一行化學式（喺 parent 嘅 XZ 平面，面向 -Y）。tokens：
       字串＝普通字；("_", "2")＝下標；" "＝空隙；"->"＝箭咀（幾何畫，唔靠字體）。return 總闊。"""
    x = 0.0
    out = []
    vl = bpy.context.view_layer
    cjk = any(ord(c) > 127 for t in tokens for c in (t[1] if isinstance(t, tuple) else t))   # 有中文就成行用同一隻字型
    for k, t in enumerate(tokens):
        if t == " ":
            x += size * gap
            continue
        if t == "->":
            L = size * 1.6
            C.box(f"{name}_arr{k}", (L / 2 - size * 0.12, 0.003, size * 0.045), mat, parent,
                  (origin[0] + x + L / 2 - size * 0.12, origin[1], origin[2] + size * 0.33))
            for s_ in (-1, 1):
                C.box(f"{name}_arh{k}{s_}", (size * 0.2, 0.003, size * 0.045), mat, parent,
                      (origin[0] + x + L - size * 0.2, origin[1], origin[2] + size * 0.33 + s_ * size * 0.1),
                      rot=(0, R(s_ * 35), 0))
            x += L
            continue
        sub = isinstance(t, tuple)
        s = size * (0.62 if sub else 1.0)
        dz = (-size * (0.12 if cjk else 0.2)) if sub else 0.0      # 中文字型 baseline 位置唔同，下標落少啲
        o = _text(f"{name}_t{k}", t[1] if sub else t, (origin[0] + x, origin[1], origin[2] + dz), s, mat, parent, cjk=cjk)
        vl.update()
        w = o.dimensions.x
        x += w + size * (0.03 if sub else 0.06)
        out.append(o)
    return x


def make_whiteboard(name, loc, w=3.4, h=1.5, parent=None):
    """白板（鋁框、筆槽、兩支筆）。原點喺板中心，面向 -Y。return root。字用 formula()／_text() 寫上去（y=-0.03）。"""
    root = H.empty(name, loc=loc, parent=parent)
    mw = H.mat("wb_white", "#FBFBF8", rough=0.25)
    mf = H.mat("wb_frame", "#B8BEC4", rough=0.3, metallic=0.7)
    C.box(name + "_board", (w / 2, 0.02, h / 2), mw, root)
    for s_ in (-1, 1):
        C.box(f"{name}_fv{s_}", (0.025, 0.03, h / 2 + 0.025), mf, root, (s_ * (w / 2 + 0.01), 0, 0))
        C.box(f"{name}_fh{s_}", (w / 2 + 0.035, 0.03, 0.025), mf, root, (0, 0, s_ * (h / 2 + 0.01)))
    C.box(name + "_tray", (w * 0.35, 0.07, 0.015), mf, root, (0, -0.06, -h / 2 - 0.03))
    for k, col in enumerate(("#2F6FB5", "#D23B2E")):
        C.cyl(f"{name}_pen{k}", 0.012, 0.13, H.mat(f"wb_pen{k}", col, 0.4), root, (-0.3 + 0.2 * k, -0.07, -h / 2 - 0.01),
              rot=(0, R(90), 0))
    return root


def write_limewater_board(wb, w=3.4, h=1.5, size=0.15, two_lines=False):
    """白板內容：標題「石灰水測試 CO₂」＋ Ca(OH)₂(aq) + CO₂(g) → CaCO₃(s) + H₂O(l)＋「變奶白 = 白色沉澱 CaCO₃」。
    two_lines＝化學式分兩行（直度畫面一個鏡頭見得晒成條式）：Ca(OH)₂(aq) + CO₂(g) ／ → CaCO₃(s) + H₂O(l)。"""
    navy = H.mat("wb_ink", "#1F3566", rough=0.5)
    red = H.mat("wb_ink_red", "#D23B2E", rough=0.5)
    y = -0.025
    formula(wb.name + "_title", ["石灰水測試 CO", ("_", "2"), " ", "(limewater)"], (-w / 2 + 0.15, y, h / 2 - 0.3),
            size * 1.0, red, wb)
    l1 = ["Ca(OH)", ("_", "2"), "(aq)", " ", "+", " ", "CO", ("_", "2"), "(g)"]
    l2 = ["->", " ", "CaCO", ("_", "3"), "(s)", " ", "+", " ", "H", ("_", "2"), "O(l)"]
    lines = [l1, l2] if two_lines else [l1 + [" "] + l2]
    for j, toks in enumerate(lines):
        # 先試砌一次量闊度，太闊就縮細
        tw = formula(wb.name + f"_eqm{j}", toks, (0, 0.5, -50), size, navy, None)
        for o in [o for o in bpy.data.objects if o.name.startswith(wb.name + f"_eqm{j}")]:
            bpy.data.objects.remove(o, do_unlink=True)
        s = size * min(1.0, (w - 0.3) / tw)
        zz = (0.12 - j * 0.32) if two_lines else -0.08
        formula(wb.name + f"_eq{j}", toks, (-w / 2 + 0.15 + (0.12 if j else 0.0), y, zz), s, navy, wb)
    formula(wb.name + "_note", ["變奶白 milky ＝ 白色沉澱 CaCO", ("_", "3")], (-w / 2 + 0.15, y, -h / 2 + 0.16),
            size * 0.8, red, wb)


def make_test_tube(name, loc, parent=None, r=0.032, h=0.3, fill=0.55):
    """試管（透明玻璃、圓底）＋液體（清 → 奶白用 milky()）＋底部沉澱（precipitate()）。原點喺管底。
    return dict(root, liquid_mat, liquid, ppt, top)。"""
    root = H.empty(name, loc=loc, parent=parent)
    mg = H.mat("tube_glass", "#DDEFF7", rough=0.05, alpha=0.22, spec=0.9)
    C.cyl(name + "_glass", r, h, mg, root, (0, 0, h / 2 + r * 0.5), seg=20)
    C.ell(name + "_bottom", (r, r, r), mg, root, (0, 0, r * 0.5), seg=20, rings=10)
    bpy.ops.mesh.primitive_torus_add(major_radius=r * 1.05, minor_radius=r * 0.18, major_segments=20, minor_segments=6)
    lip = bpy.context.active_object
    lip.name = name + "_lip"
    H.link(lip, mg, smooth=True, parent=root)
    lip.location = (0, 0, h + r * 0.5)
    ml = bpy.data.materials.new(name + "_liquid")
    ml.use_nodes = True
    p = ml.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = H.hex2rgb("#E9F6FA")
    p.inputs["Roughness"].default_value = 0.2
    p.inputs["Alpha"].default_value = 0.18
    H._blend(ml)
    lh = h * fill
    liq = C.cyl(name + "_liq", r * 0.86, lh, ml, root, (0, 0, lh / 2 + r * 0.5), seg=20)
    C.ell(name + "_liqb", (r * 0.86, r * 0.86, r * 0.86), ml, root, (0, 0, r * 0.5), seg=16, rings=8)
    # 奶白層：同液體一樣大，用物件透明度（obj.color alpha）由 0 淡入，唔靠材質 key
    mm = H.fade_mat("milky_liquid", "#F3F3EC", emit="#FFFFFF", strength=0.25, alpha=1.0, rough=0.6)
    milk = C.cyl(name + "_milk", r * 0.87, lh, mm, root, (0, 0, lh / 2 + r * 0.5), seg=20)
    milkb = C.ell(name + "_milkb", (r * 0.87, r * 0.87, r * 0.87), mm, root, (0, 0, r * 0.5), seg=16, rings=8)
    for o in (milk, milkb):
        o.color = (1, 1, 1, 0.0)
    ppt = C.ell(name + "_ppt", (r * 0.86, r * 0.86, r * 0.9), H.mat("ppt_white", "#FFFFFF", rough=0.8, emit="#FFFFFF",
                                                                      strength=0.6), root,
                (0, 0, r * 0.55), seg=16, rings=8)
    ppt.scale = (0, 0, 0)
    M.mark_hazard(root, "limewater")       # 安全檢查：成支試管（連液體）唔准近口面
    return dict(root=root, liquid_mat=ml, liquid=liq, ppt=ppt, top=lh + r * 0.5, r=r, milk=[milk, milkb])


def milky(tube, f0, f1):
    """由 f0 至 f1 液體由清（淺藍透明）變奶白（實白）。之後唔變返清。"""
    for o in tube.get("milk", []):
        FX.alpha_key(o, f0, 0.0)
        FX.alpha_key(o, f1, 0.9)


def precipitate(tube, f0, f1):
    """白色沉澱：由 f0 開始喺管底慢慢積（scale 由 0 大到 1）。"""
    o = tube["ppt"]
    key(o, "scale", f0 - 1, [0, 0, 0])
    key(o, "scale", f1, [1, 1, 1], "BEZIER", "EASE_OUT")


def bubbles_in(tube, src_local, f0, f1, every=3, seed=1, size=0.008):
    """氣泡（CO₂）由膠喉出口（試管本地座標）一粒粒升上液面。"""
    rnd = random.Random(seed)
    out = []
    i = 0
    top = tube["top"]
    me = FX.mesh_ico(2)
    for f in range(f0, f1, every):
        o = FX._obj(f"{tube['root'].name}_bub{i}", me, FX.m_bubble(), parent=tube["root"])
        p0 = Vector(src_local) + Vector((rnd.uniform(-0.004, 0.004), rnd.uniform(-0.004, 0.004), 0))
        life = rnd.randint(10, 15)
        s = size * rnd.uniform(0.7, 1.3)
        FX.loc_key(o, f, p0)
        FX.loc_key(o, f + life, (p0.x + rnd.uniform(-0.008, 0.008), p0.y, top - 0.005))
        FX.scale_key(o, f - 1, 0, "CONSTANT")
        FX.scale_key(o, f, s)
        FX.scale_key(o, f + life, s * 1.3)
        FX.scale_key(o, f + life + 1, 0, "CONSTANT")
        out.append(o)
        i += 1
    return out


def make_rack(name, loc, n=4, parent=None):
    """木試管架（n 個窿），return (root, [每個窿嘅本地 x])。"""
    root = H.empty(name, loc=loc, parent=parent)
    mw = H.mat("rack_wood", "#C9965E", rough=0.7)
    W = 0.12 * n
    C.box(name + "_base", (W / 2 + 0.03, 0.07, 0.012), mw, root, (0, 0, 0.012))
    C.box(name + "_top", (W / 2 + 0.03, 0.07, 0.012), mw, root, (0, 0, 0.1))
    for s_ in (-1, 1):
        C.box(f"{name}_side{s_}", (0.012, 0.07, 0.055), mw, root, (s_ * (W / 2 + 0.03), 0, 0.055))
    xs = [-W / 2 + 0.06 + 0.12 * k for k in range(n)]
    return root, xs


def make_stand_syringe(name, loc, parent=None, tip_to=None, syr_z=0.62):
    """鐵架＋夾＋冇針頭針筒（垂直，咀向下）。return dict(root, plunger, tip_world)。
    plunger 本地 z 由 0（滿 CO₂）推落去 -0.16（推晒）。tip_to＝世界座標：膠喉由針筒咀彎落去嗰點（試管入面）。"""
    root = H.empty(name, loc=loc, parent=parent)
    mi = H.mat("stand_iron", "#3B4048", rough=0.4, metallic=0.6)
    mg = H.mat("syringe_glass", "#E6F2F8", rough=0.05, alpha=0.3, spec=0.9)
    mo = H.mat("syringe_flange", "#F28900", rough=0.5)
    mw = H.mat("syringe_rod", "#F4F1EA", rough=0.5)
    C.box(name + "_base", (0.16, 0.11, 0.015), mi, root, (0, 0, 0.015))
    C.cyl(name + "_rod", 0.012, 0.9, mi, root, (-0.1, 0.04, 0.45))
    C.box(name + "_clamp", (0.1, 0.012, 0.012), mi, root, (-0.03, 0.04, syr_z))
    sy = H.empty(name + "_syr", parent=root, loc=(0.06, 0.04, syr_z))
    M.mark_hazard(sy, "syringe")           # 安全檢查：針筒（連推桿）唔准近口面；鐵架、膠喉唔計
    C.cyl(name + "_barrel", 0.032, 0.26, mg, sy, (0, 0, 0), seg=20)
    C.cyl(name + "_fl", 0.055, 0.012, mo, sy, (0, 0, 0.13), seg=20)
    C.cyl(name + "_nozzle", 0.009, 0.05, mw, sy, (0, 0, -0.155), seg=10)
    pl = H.empty(name + "_plunger", parent=sy, loc=(0, 0, 0))
    C.cyl(name + "_pl_rod", 0.01, 0.24, mw, pl, (0, 0, 0.2), seg=10)
    C.cyl(name + "_pl_head", 0.03, 0.02, H.mat("syringe_rubber", "#2B2F36", 0.6), pl, (0, 0, 0.08), seg=16)
    C.cyl(name + "_pl_thumb", 0.045, 0.012, mw, pl, (0, 0, 0.32), seg=16)
    bpy.context.view_layer.update()
    tip = sy.matrix_world @ Vector((0, 0, -0.18))
    hose = None
    if tip_to is not None:
        T = Vector(tip_to)
        mid = (tip + T) / 2 + Vector((0, 0, 0.05))
        pts = [tip, tip + Vector((0, 0, -0.06)), mid + Vector((0.0, 0, 0.0)), T + Vector((0, 0, 0.16)), T]
        hose = C.tube(name + "_hose", [tuple(p) for p in pts], 0.006, H.mat("hose", "#E9D9B0", 0.4, alpha=0.7))
    return dict(root=root, syr=sy, plunger=pl, tip=tip, hose=hose)


def push_plunger(st, f0, f1, depth=0.16):
    key(st["plunger"], "location", f0, [0, 0, 0], "BEZIER", "EASE_IN_OUT")
    key(st["plunger"], "location", f1, [0, 0, -depth])


def make_teacher(name, loc, yaw=0.0, scale=1.28):
    """老師：同 mascot 一套模型，高啲、灰白頭髮、鬚、橙色呔、護目鏡戴喺眼（實驗枱一定戴眼）。
    要好似 mascot 咁收尾：finish（pose＋add_life＋bake_props）。"""
    ch = M.make_mascot(name, loc=loc, yaw=yaw, goggles="eyes")
    ch.root.scale = (scale,) * 3
    # 老師件袍換淺藍（物件層材質，唔郁 mascot 嘅共用材質）→ 一眼分得出係老師
    mc = H.mat("teacher_coat", "#A9CBEB", rough=0.75)
    for o in ch.coll.objects:
        if o.type == "MESH":
            for sl in o.material_slots:
                if sl.material is not None and sl.material.name.startswith("msc_coat"):
                    sl.link = "OBJECT"
                    sl.material = mc
    hc = ch.N["head_c"]
    mh = H.mat("teacher_hair", "#C9CCD1", rough=0.7)
    C.ell(name + "_greyhair", (0.43, 0.41, 0.24), mh, hc, (0, 0.03, 0.2), coll=ch.coll)
    p, n = C.head_surf(0.0, -0.16, 0.012)
    C.ell(name + "_mous", (0.1, 0.03, 0.03), H.mat("teacher_mous", "#6E6A66", 0.7), hc, tuple(p), coll=ch.coll)
    C.box(name + "_tie", (0.035, 0.01, 0.12), H.mat("teacher_tie", "#F28900", 0.5), ch.L["chest"], (0, -0.24, 0.16),
          coll=ch.coll)
    return ch


def build(name="lab"):
    """砌實驗室角落，return dict（door、hook、bench 尺寸）。"""
    sc = bpy.context.scene
    world = bpy.data.worlds.new(name + "_world")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = H.hex2rgb("#EEF2F5")
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.3
    m_floor = H.mat("lab_floor", "#9AA6B1", rough=0.6)
    m_wall = H.mat("lab_wall", "#EAF0EE", rough=0.9)
    m_wain = H.mat("lab_wain", "#9CB9C9", rough=0.7)
    m_top = H.mat("lab_top", "#2B2F36", rough=0.35)
    m_cab = H.mat("lab_cab", "#F4F1EA", rough=0.6)
    m_handle = H.mat("lab_handle", "#B8BEC4", rough=0.3, metallic=0.7)
    m_door = H.mat("lab_door", "#B7793F", rough=0.6)
    H.link(H.add("plane", (0, 0, 0), (8, 6, 1)), m_floor)
    H.link(H.add("cube", (0, 2.6, 1.8), (8, 0.05, 1.8)), m_wall)
    H.link(H.add("cube", (0, 2.54, 0.5), (8, 0.02, 0.5)), m_wain)
    H.link(H.add("cube", (-3.6, 0, 1.8), (0.05, 6, 1.8)), m_wall)
    # 實驗枱
    cy = (BENCH_Y0 + BENCH_Y1) / 2
    hl = 1.9
    H.link(H.bevel(H.add("cube", (0, cy, BENCH_H - 0.025), (hl, (BENCH_Y1 - BENCH_Y0) / 2, 0.025)), 0.01, 2), m_top)
    H.link(H.add("cube", (0, cy + 0.02, (BENCH_H - 0.05) / 2), (hl - 0.05, (BENCH_Y1 - BENCH_Y0) / 2 - 0.04,
                                                                (BENCH_H - 0.05) / 2)), m_cab)
    for k in range(4):
        x = -hl + 0.5 + k * 0.95
        H.link(H.add("cube", (x, BENCH_Y0 + 0.015, 0.4), (0.4, 0.01, 0.3)), H.mat("lab_cabdoor", "#E6E2D8", 0.6))
        H.link(H.add("cube", (x + 0.3, BENCH_Y0 + 0.005, 0.55), (0.012, 0.012, 0.06)), m_handle)
    # 枱後擋板（深色：試管清 → 奶白喺前面睇得出）
    H.link(H.add("cube", (0, BENCH_Y1 + 0.02, BENCH_H + 0.32), (hl, 0.02, 0.32)), H.mat("lab_splash", "#2F3A48", rough=0.5))
    # 試劑層架（後牆）
    m_shelf = H.mat("lab_shelf", "#C9965E", rough=0.7)
    rnd = random.Random(2)
    for z in (1.85, 2.35):
        H.link(H.add("cube", (2.3, 2.45, z), (1.0, 0.12, 0.02)), m_shelf)
        for k in range(6):
            col = rnd.choice(["#7FB07A", "#C56B8A", "#5E86B8", "#E3C46C", "#B9504A", "#8C7BC9"])
            x = 1.45 + k * 0.33
            b = H.add("cyl", (x, 2.45, z + 0.13), (0.07, 0.07, 0.11), vertices=14)
            H.link(b, H.mat(f"bottle{k % 6}", col, 0.3, alpha=0.75), True)
            H.link(H.add("cyl", (x, 2.45, z + 0.27), (0.03, 0.03, 0.03), vertices=10), m_top, True)
    # 門（左牆）＋掛鈎
    H.link(H.add("cube", (-3.56, -0.6, 1.1), (0.03, 0.55, 1.1)), m_door)
    H.link(H.add("cube", (-3.54, -0.6, 2.24), (0.05, 0.62, 0.04)), m_handle)
    H.link(H.add("cube", (-3.52, -0.15, 1.1), (0.02, 0.02, 0.06)), m_handle)
    hook = Vector((-3.5, 0.3, 1.75))
    H.link(H.add("cyl", tuple(hook), (0.012, 0.012, 0.06), rot=(0, R(90), 0), vertices=8), m_handle, True)
    # 燈
    sun_d = bpy.data.lights.new(name + "_sun", "SUN")
    sun_d.energy = 1.3
    sun = bpy.data.objects.new(name + "_sun", sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (R(48), 0, R(-20))
    for k, (loc, e) in enumerate((((0, -1.5, 3.2), 110), ((-2.5, 0.5, 3.0), 50), ((2.5, 0.5, 3.0), 50))):
        ld = bpy.data.lights.new(f"{name}_area{k}", "AREA")
        ld.energy = e
        ld.size = 2.5
        lo = bpy.data.objects.new(f"{name}_area{k}", ld)
        sc.collection.objects.link(lo)
        lo.location = loc
    return dict(hook=hook, bench_h=BENCH_H, bench_y0=BENCH_Y0, bench_y1=BENCH_Y1)


def hanging_blanket(name, hook, f_end=600, col="#E07A2E", col2="#24407A"):
    """門口掛鈎上嘅毛氈（仲結住白霜、冒少少白霧）——上一級嘅毛氈除低咗掛喺度。"""
    import dryice as D
    root = H.empty(name, loc=tuple(hook))
    m = H.mat("blanket", col, rough=0.95)
    m2 = H.mat("blanket2", col2, rough=0.95)
    C.box(name + "_cloth", (0.03, 0.32, 0.45), m, root, (0.04, 0, -0.45), rot=(0, R(4), 0))
    for k in range(3):
        C.box(f"{name}_st{k}", (0.032, 0.32, 0.025), m2, root, (0.045, 0, -0.2 - 0.25 * k), rot=(0, R(4), 0))
    D.frost_specks(root, 2, n=22, r=0.3, seed=31, loc=(0.08, 0, -0.5), size=0.02, name=name + "_fr")
    D.fog_floor(lambda f: Vector(hook) + Vector((0.12, 0, -0.85)), 1, f_end, every=6, life=50, spread=0.4,
                size=0.1, seed=33, peak=0.5, flat=0.5, rise=-0.25)
    return root
