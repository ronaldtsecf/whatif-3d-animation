# 共用庫（football.py）：ep06「呼氣變乾冰」加，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 足球場（俯視／斜望用）：深淺間條草地、白線（邊線、中線、中圈、禁區）、兩個龍門、四邊矮看台同街燈柱。
# 可以同其他場景放埋同一個 Blender 檔（offset 移開），共用天空同太陽。
# 座標：場中心＝offset，地面 z＝offset.z；長邊沿 X（約 100 米 × 64 米，按 scale 縮）。
import bpy
import math
from mathutils import Vector

import harbour as H
import comedy as C

R = math.radians


def build(offset=(0, 0, 0), scale=1.0, name="pitch", stands=True, ground=True):
    """砌足球場，return dict(center, size=(長, 闊), goals)。scale＝1 係 100×64 米。
    ground＝四周加一大塊地（同其他場景放埋同一個檔、遠處冇地時用）。"""
    o = Vector(offset)
    Lx, Ly = 100.0 * scale, 64.0 * scale
    if ground:
        H.link(H.add("plane", (o.x, o.y, o.z - 0.03), (Lx * 4, Ly * 6, 1)), H.mat("pitch_ground", "#8A9474", rough=1.0))
    g1 = H.mat("grass1", "#4E9A45", rough=0.9)
    g2 = H.mat("grass2", "#5BAA50", rough=0.9)
    mw = H.mat("pitch_line", "#F7F7F2", rough=0.6, emit="#FFFFFF", strength=0.15)
    n = 12
    for k in range(n):
        x = o.x - Lx / 2 + Lx * (k + 0.5) / n
        H.link(H.add("plane", (x, o.y, o.z), (Lx / n / 2, Ly / 2 + 4 * scale, 1)), g1 if k % 2 else g2)
    H.link(H.add("plane", (o.x, o.y, o.z - 0.01), (Lx / 2 + 12 * scale, Ly / 2 + 12 * scale, 1)),
           H.mat("pitch_track", "#B5553E", rough=0.9))
    t = 0.12 * scale
    z = o.z + 0.01

    def line(x0, y0, x1, y1):
        c = ((x0 + x1) / 2, (y0 + y1) / 2, z)
        L = math.hypot(x1 - x0, y1 - y0)
        a = math.atan2(y1 - y0, x1 - x0)
        H.link(H.add("plane", c, (L / 2 + t / 2, t / 2, 1), rot=(0, 0, a)), mw)
    hx, hy = Lx / 2, Ly / 2
    line(o.x - hx, o.y - hy, o.x + hx, o.y - hy)
    line(o.x - hx, o.y + hy, o.x + hx, o.y + hy)
    line(o.x - hx, o.y - hy, o.x - hx, o.y + hy)
    line(o.x + hx, o.y - hy, o.x + hx, o.y + hy)
    line(o.x, o.y - hy, o.x, o.y + hy)
    bpy.ops.mesh.primitive_torus_add(major_radius=9.15 * scale, minor_radius=t / 2, major_segments=64, minor_segments=4,
                                     location=(o.x, o.y, z))
    H.link(bpy.context.active_object, mw)
    bpy.context.active_object.scale = (1, 1, 0.05)
    for s_ in (-1, 1):
        bx = o.x + s_ * hx
        bd = 16.5 * scale
        bw = 20.0 * scale
        line(bx, o.y - bw, bx - s_ * bd, o.y - bw)
        line(bx, o.y + bw, bx - s_ * bd, o.y + bw)
        line(bx - s_ * bd, o.y - bw, bx - s_ * bd, o.y + bw)
    goals = []
    mg = H.mat("goal_post", "#FFFFFF", rough=0.4)
    mn = H.mat("goal_net", "#E8E8E8", rough=0.9, alpha=0.35)
    for s_ in (-1, 1):
        gx = o.x + s_ * hx
        gw, gh = 7.3 * scale / 2, 2.44 * scale
        root = H.empty(f"{name}_goal{s_}", loc=(gx, o.y, o.z))
        for yy in (-gw, gw):
            H.link(H.add("cyl", (gx, o.y + yy, o.z + gh / 2), (0.08 * scale, 0.08 * scale, gh / 2), vertices=10), mg, True)
        H.link(H.add("cyl", (gx, o.y, o.z + gh), (0.08 * scale, 0.08 * scale, gw), rot=(R(90), 0, 0), vertices=10), mg,
               True)
        H.link(H.add("cube", (gx + s_ * 1.0 * scale, o.y, o.z + gh / 2), (1.0 * scale, gw, gh / 2)), mn)
        goals.append(root)
    if stands:
        ms = [H.mat(f"stand{k}", c, rough=0.8) for k, c in enumerate(("#F28900", "#24407A", "#E9E4D8"))]
        for s_ in (-1, 1):
            for k in range(3):
                H.link(H.add("cube", (o.x, o.y + s_ * (hy + 8 * scale + k * 2.2 * scale), o.z + 0.8 * scale + k * 1.4 * scale),
                             (hx, 1.1 * scale, 0.8 * scale + k * 0.6 * scale)), ms[k % 3])
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = o.x + sx * (hx + 8 * scale), o.y + sy * (hy + 8 * scale)
                H.link(H.add("cyl", (x, y, o.z + 12 * scale), (0.3 * scale, 0.3 * scale, 12 * scale), vertices=10),
                       H.mat("pitch_pole", "#8C949C", 0.5), True)
                H.link(H.add("cube", (x, y, o.z + 24 * scale), (2.0 * scale, 0.3 * scale, 1.0 * scale)),
                       H.mat("pitch_lamp", "#FFFFFF", emit="#FFF8E0", strength=1.5))
    return dict(center=o, size=(Lx, Ly), goals=goals)
