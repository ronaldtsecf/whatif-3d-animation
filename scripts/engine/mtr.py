# 共用庫（mtr.py）：ep06「呼氣變乾冰」加，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 港鐵車廂（沿 X 軸長）：灰地、白牆、兩邊不銹鋼長櫈、企位直柱、頂部扶手橫杆、門（紅色閂門燈）、
# 窗外隧道（黑底＋一條條光飛過，表示車行緊）、路線圖燈條；乘客用 comedy.make_person（企／坐），可以屏氣、轉頭、眼凸。
# 座標：地面 z=0；車廂中線 y=0，闊 W（y 由 -W/2 至 +W/2）；鏡頭通常由 -Y 斜望或者沿 X 望。
import bpy
import math
import random
from mathutils import Vector

import harbour as H
import mascot as M
import comedy as C

R = math.radians
key = M.key
W = 3.0          # 車廂闊
HGT = 2.9        # 車廂高
SEAT_H = 0.46


def build(name="mtr", length=16.0, f_end=600, tunnel_speed=16.0):
    """砌一卡車廂，return dict(poles=[(x,y)], doors=[x], lights, seat_y)。f_end＝隧道燈要郁到第幾格。"""
    sc = bpy.context.scene
    world = bpy.data.worlds.new(name + "_world")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes.get("Background").inputs["Color"].default_value = H.hex2rgb("#2A2E36")
    world.node_tree.nodes.get("Background").inputs["Strength"].default_value = 0.25
    L = length
    panels = []
    m_floor = H.mat("mtr_floor", "#7C838B", rough=0.8)
    m_wall = H.mat("mtr_wall", "#DDE2E6", rough=0.6)
    m_steel = H.mat("mtr_steel", "#C9CED4", rough=0.22, metallic=0.85)
    m_win = H.mat("mtr_window", "#141A24", rough=0.15)
    m_door = H.mat("mtr_door", "#D7DBDF", rough=0.4, metallic=0.3)
    m_red = H.mat("mtr_red", "#E0352B", rough=0.4, emit="#FF3B2E", strength=1.2)
    m_line = H.mat("mtr_line", "#E0352B", rough=0.5)
    m_line2 = H.mat("mtr_line2", "#2F6FB5", rough=0.5)
    m_ceil = H.mat("mtr_ceil", "#F4F5F6", rough=0.6)
    m_lamp = H.mat("mtr_lamp", "#FFFFFF", emit="#FFFFFF", strength=1.2)
    m_strip = H.mat("mtr_tunnel_light", "#FFE7B0", emit="#FFE7B0", strength=4.0)
    H.link(H.add("cube", (0, 0, -0.05), (L / 2, W / 2, 0.05)), m_floor)
    H.link(H.add("cube", (0, 0, HGT + 0.05), (L / 2, W / 2, 0.05)), m_ceil)
    # 地下黃色警示線（門口）＋中線
    doors = [x for x in (-L / 2 + 2.5, -L / 2 + 2.5 + 5.5, -L / 2 + 2.5 + 11.0) if x < L / 2 - 1]
    for s_ in (-1, 1):
        y = s_ * W / 2
        # 牆：門口留位
        H.link(H.add("cube", (0, y + s_ * 0.05, HGT / 2), (L / 2, 0.05, HGT / 2)), m_wall)
        # 窗（每兩道門之間兩個）＋隧道光
        for k in range(int(L / 2.75)):
            x = -L / 2 + 1.0 + k * 2.75
            if any(abs(x - d) < 1.0 for d in doors):
                continue
            H.link(H.add("cube", (x, y + s_ * 0.01, 1.62), (0.9, 0.02, 0.42)), m_win)
        # 門（兩扇）＋紅燈
        for d in doors:
            for k in (-1, 1):
                pan = H.empty(f"{name}_door{s_}_{d:.1f}_{k}", loc=(d + k * 0.42, y, 0.0))
                H.link(H.add("cube", (d + k * 0.42, y + s_ * 0.005, 1.05), (0.4, 0.02, 1.02)), m_door, parent=pan)
                H.link(H.add("cube", (d + k * 0.42, y - s_ * 0.002, 1.5), (0.18, 0.012, 0.3)), m_win, parent=pan)
                for o in pan.children:
                    o.location = o.location - pan.location
                panels.append((pan, k, s_, d))
            H.link(H.add("cube", (d, y - s_ * 0.01, 2.22), (0.5, 0.012, 0.03)), m_red)
            # 門頂路線圖燈條
            H.link(H.add("cube", (d, y - s_ * 0.01, 2.45), (0.8, 0.012, 0.07)), m_line2)
            H.link(H.add("cube", (d, y - s_ * 0.015, 2.45), (0.7, 0.012, 0.012)), m_line)
            H.link(H.add("plane", (d, y * 0.82, 0.003), (0.85, 0.12, 1)), H.mat("mtr_yellow", "#F2C230", rough=0.6))
        # 長櫈（門之間）
        for a, b in zip([-L / 2] + [d + 0.9 for d in doors], [d - 0.9 for d in doors] + [L / 2]):
            if b - a < 0.8:
                continue
            cx, hl = (a + b) / 2, (b - a) / 2
            H.link(H.bevel(H.add("cube", (cx, y - s_ * 0.3, SEAT_H), (hl, 0.25, 0.03)), 0.02, 2), m_steel)
            H.link(H.add("cube", (cx, y - s_ * 0.12, SEAT_H / 2), (hl, 0.06, SEAT_H / 2)), m_steel)
    # 頂扶手橫杆（兩條）＋企位直柱（每道門前面一條）
    poles = []
    for y in (-0.55, 0.55):
        r = H.add("cyl", (0, y, 2.15), (0.025, 0.025, L / 2), rot=(0, R(90), 0), vertices=12)
        H.link(r, m_steel, True)
    for d in doors:
        for dx in (-1.5, 1.5):
            x = d + dx
            if abs(x) > L / 2 - 0.3:
                continue
            H.link(H.add("cyl", (x, 0, HGT / 2), (0.03, 0.03, HGT / 2), vertices=12), m_steel, True)
            poles.append((x, 0.0))
    # 天花燈（兩條長光管）
    for y in (-0.9, 0.9):
        H.link(H.add("cube", (0, y, HGT - 0.02), (L / 2 - 0.3, 0.08, 0.02)), m_lamp)
    # 隧道光：窗外一條條光飛過（沿 -X 移動、循環）
    rnd = random.Random(5)
    for s_ in (-1, 1):
        y = s_ * (W / 2 + 0.4)
        for k in range(10):
            o = H.add("cube", (0, y, 1.62 + rnd.uniform(-0.25, 0.25)), (0.25, 0.02, 0.025))
            o.name = f"{name}_tl{s_}_{k}"
            H.link(o, m_strip)
            x0 = -L / 2 + k * L / 10
            per = int(L / tunnel_speed * 24)
            for f0 in range(-per, f_end + per, per):
                ph = int((k / 10) * per)
                key(o, "location", f0 + ph, [L / 2 + 1, None, None], "LINEAR")
                key(o, "location", f0 + ph + per - 1, [-L / 2 - 1, None, None], "LINEAR")
                key(o, "location", f0 + ph + per, [L / 2 + 1, None, None], "CONSTANT")
    # 燈：面光
    sun_d = bpy.data.lights.new(name + "_sun", "SUN")
    sun_d.energy = 0.9
    sun = bpy.data.objects.new(name + "_sun", sun_d)
    sc.collection.objects.link(sun)
    sun.rotation_euler = (R(35), 0, R(20))
    for k, x in enumerate((-5.0, 0.0, 5.0)):
        ld = bpy.data.lights.new(f"{name}_area{k}", "AREA")
        ld.energy = 70
        ld.size = 3.0
        lo = bpy.data.objects.new(f"{name}_area{k}", ld)
        sc.collection.objects.link(lo)
        lo.location = (x, 0, HGT - 0.15)
        # 面光：由兩邊斜斜打向車廂中間（唔係淨係頂光，塊面先唔會黑）
        for s_ in (-1, 1):
            fd = bpy.data.lights.new(f"{name}_front{k}{s_}", "AREA")
            fd.energy = 45
            fd.size = 2.0
            fo = bpy.data.objects.new(f"{name}_front{k}{s_}", fd)
            sc.collection.objects.link(fo)
            fo.location = (x, s_ * (W / 2 - 0.25), 2.3)
            fo.rotation_euler = (R(-s_ * 60), 0, 0)
    return dict(poles=poles, doors=doors, W=W, seat_h=SEAT_H, length=L, panels=panels)


def open_doors(env, f0, f1, side=-1, slide=0.75, only=None):
    """開門：side 嗰邊（-1＝y 負、+1＝y 正）嘅門扇向兩邊滑開（f0 → f1，ease）。only＝淨係某道門（門中心 x）。"""
    for pan, k, s_, d in env["panels"]:
        if s_ != side or (only is not None and abs(d - only) > 0.01):
            continue
        p = pan.location.copy()
        key(pan, "location", f0, list(p), "BEZIER", "EASE_IN_OUT")
        key(pan, "location", f1, [p.x + k * slide, p.y, p.z])


PALETTE = ["#5E86B8", "#D98C5F", "#7FB07A", "#C56B8A", "#E3C46C", "#8C7BC9", "#4F9D9A", "#B9504A", "#F2EFE6",
           "#3B4A5E"]


def passengers(spots, seed=1, f_end=600, hold=None):
    """一堆乘客：spots＝[(x, y, yaw, seated)]；每個隨機衫色、身高、髮色，常駐輕擺。
    hold＝(f0, f1)：屏氣（面珠脹、面紅）。return [person dict]。"""
    rnd = random.Random(seed)
    out = []
    hairs = ["#2A2420", "#1A1A1A", "#5A3A22", "#8C8C8C"]
    skins = ["#E2B48E", "#D49A73", "#EDC4A0", "#C98E64"]
    for k, (x, y, yaw, seated) in enumerate(spots):
        p = C.make_person(f"pax{k}", (x, y, 0.0), yaw=yaw, shirt=PALETTE[k % len(PALETTE)],
                          pants=rnd.choice(["#3B4A5E", "#2B2F36", "#6E6A60"]), skin=rnd.choice(skins),
                          hair=rnd.choice(hairs), height=rnd.uniform(1.05, 1.2) if not seated else 1.1,
                          seated=seated, glasses=rnd.random() < 0.3, cap=rnd.choice([None, None, None, "#F28900"]))
        C.person_idle(p, 1, f_end, seed=seed * 10 + k)
        if hold:
            C.person_hold_breath(p, hold[0] + rnd.randint(0, 6), hold[1])
        out.append(p)
    return out
