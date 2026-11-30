# 共用庫（mascot_extra.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 示範集 ep01 加嘅 mascot 動作同道具工具（唔改 mascot.py 原檔，喺呢度擴充）
# 新動作：hold_show、grin_at_cam、drop_over、lean_look、toss、heave_throw、look_up、nervous、turn、hold_pose
# 道具：carry()／carry_two()／throw() 登記，最尾（add_life 之後）bake_props() 一次過計。
import bpy
import math
from mathutils import Vector, Matrix

import mascot as M

R = math.radians
pose = M.pose
key = M.key
set_expression = M.set_expression
set_hand = M.set_hand
HIP_J, ANKLE_Z = M.HIP_J, M.ANKLE_Z


# ---------------------------------------------------------------- 工具

def chest_local(ch, f, world_pt):
    """將世界座標點轉去 chest 空間（俾 reachX 用）。要先 key 好身體姿勢。"""
    M._update_all()
    bpy.context.scene.frame_set(f)
    return ch.L["chest"].matrix_world.inverted() @ Vector(world_pt)


def pose_reach_world(ch, f, targets, **kw):
    """先 key 身，再用世界座標計手要伸去邊（targets={'L': (x,y,z), 'R': ...}）。"""
    pose(ch, f, **kw)
    kw2 = dict(kw)
    for side, wp in targets.items():
        kw2["reach" + side] = tuple(chest_local(ch, f, wp))
    pose(ch, f, **kw2)
    return kw2


def turn(ch, s, yaw_to, frames=10, hop=True):
    """原地轉身（細細跳一下，唔會望落似滑行）。"""
    y0 = M.root_yaw(ch, s)
    M.root_key(ch, s, yaw=y0)
    if hop:
        pose(ch, s + frames // 2, hips_loc=(0, 0, 0.03), squash=1.03,
             footL=(HIP_J.x, 0, ANKLE_Z + 0.04), footR=(-HIP_J.x, 0, ANKLE_Z + 0.04))
    M.root_key(ch, s + frames, yaw=yaw_to, interp="BEZIER")
    pose(ch, s + frames, squash=0.97, hips_loc=(0, 0, -0.015))
    pose(ch, s + frames + 3)
    return s + frames + 3


def hold_pose(ch, s, e, kw, wobble=0.0):
    """喺 s 至 e 保持同一姿勢（生命層會再加呼吸搖擺）。"""
    pose(ch, s, **kw)
    if wobble and e - s > 16:
        mid = dict(kw)
        sp = list(kw.get("spine", (0, 0, 0)))
        mid["spine"] = (sp[0] + wobble, sp[1], sp[2])
        pose(ch, (s + e) // 2, **mid)
    pose(ch, e, **kw)
    return e


def idle_fill(ch, s, e):
    """空檔補 idle（唔改表情）。"""
    if e - s >= 24:
        return M.action_idle(ch, s, dur=e - s, expr=False)
    pose(ch, s)
    pose(ch, e)
    return e


# ---------------------------------------------------------------- 新動作

def action_hold_show(ch, s, side="L", dur=40, expr=True):
    """攞起手上件嘢（用鉗夾住）伸直手擺喺身側前面望，轉吓手腕欣賞。
    2026-11-27：舊版手舉到嘴邊（似食），改做手伸直、喺胸口高度、遠離塊面；頭轉過去望住。"""
    sg = 1 if side == "L" else -1
    if expr:
        set_expression(ch, s, "mischievous", blend=4)
    pose(ch, s)
    hold = {f"reach{side}": (sg * 0.40, -0.48, 0.30), f"pole{side}": (sg * 0.9, 0.1, -0.4), "max_stretch": 1.35,
            "head": (12, sg * 4, sg * 22), "spine": (-2, 0, sg * 6)}
    pose(ch, s + 8, interp="BEZIER", **hold)
    t = s + 8
    k = 0
    while t + 7 < s + dur:
        t += 7
        kw = dict(hold)
        kw[f"hand{side}"] = (0, 0, 28 if k % 2 == 0 else -22)
        kw["head"] = (12, sg * (7 if k % 2 == 0 else 1), sg * 22)
        pose(ch, t, **kw)
        k += 1
    pose(ch, s + dur, **hold)
    return s + dur, hold


def action_grin_at_cam(ch, s, side="L", dur=36, hold_kw=None, expr=True):
    """望鏡頭壞笑：頭轉返正、側少少，膊頭郁兩下（偷笑）。手可以保持攞住嘢。"""
    base = dict(hold_kw or {})
    base.update(head=(-4, 8, 4), spine=(0, 3, 0))
    if f"reach{side}" in base:      # 2026-11-27：手保持伸直、喺身側，唔好拎埋去面
        r = base[f"reach{side}"]
        base[f"reach{side}"] = (r[0] * 1.05, r[1] * 0.92, r[2] - 0.04)
    if expr:
        set_expression(ch, s, "smug", blend=3)
    pose(ch, s + 6, interp="BEZIER", **base)
    t = s + 6
    for k in range(3):
        kw = dict(base)
        kw.update(shL=(0, 0, 0.03), shR=(0, 0, 0.03), head=(-4, 8, 7), squash=1.02)
        pose(ch, t + 4, **kw)
        pose(ch, t + 8, **base)
        t += 8
    if expr:
        set_expression(ch, t, "mischievous", blend=4)
    pose(ch, s + dur, **base)
    return s + dur


def action_drop_over(ch, s, side="L", reach_world=None, expr=True):
    """伸手出欄杆外，手指一鬆放低件嘢，再望落去。return (結束格, 放手格)。"""
    sg = 1 if side == "L" else -1
    if expr:
        set_expression(ch, s, "mischievous", blend=4)
    pose(ch, s)
    kw = dict(spine=(10, 0, sg * 4), head=(16, 0, 0), hips_loc=(0, 0.03, -0.01))
    if reach_world is not None:
        kw = pose_reach_world(ch, s + 10, {side: reach_world}, **kw)
    else:
        kw[f"reach{side}"] = (sg * 0.18, -0.5, 0.25)
        pose(ch, s + 10, **kw)
    pose(ch, s + 16, **kw)
    rel = s + 18
    set_hand(ch, rel, side, "open", blend=1)
    kw2 = dict(kw)
    kw2.update(head=(26, 0, 0), spine=(16, 0, 0))
    pose(ch, s + 26, **kw2)
    if expr:
        set_expression(ch, s + 22, "thinking", blend=4, question=0.0)
    return s + 30, rel, kw2


def action_lean_look(ch, s, dur, rail_y, rail_z, root_x, yaw180=True, curious=True, expr=True):
    """兩手扶住欄杆，身探出去望落海；頭側吓側吓（好奇）。rail_* 係世界座標。"""
    if expr:
        set_expression(ch, s, "thinking" if curious else "surprised", blend=4)
    base = dict(spine=(24, 0, 0), head=(26, 0, 0), neck=(6, 0, 0), hips_loc=(0, 0.05, -0.02))
    tg = {"L": (root_x - 0.24 if yaw180 else root_x + 0.24, rail_y, rail_z),
          "R": (root_x + 0.24 if yaw180 else root_x - 0.24, rail_y, rail_z)}
    kw = pose_reach_world(ch, s + 10, tg, **base)
    set_hand(ch, s + 8, "both", "open", blend=2)
    t = s + 10
    k = 0
    while t + 14 < s + dur:
        t += 14
        kw2 = dict(kw)
        kw2["head"] = (26 + (4 if k % 2 else -2), 0, 10 if k % 2 == 0 else -10)
        pose(ch, t, **kw2)
        k += 1
    pose(ch, s + dur, **kw)
    return s + dur, kw


def action_toss(ch, s, side="L", expr=True):
    """低手拋：手拉後 → 向前向上揈 → 放手。return (結束格, 放手格)。"""
    sg = 1 if side == "L" else -1
    other = "R" if side == "L" else "L"
    if expr:
        set_expression(ch, s, "mischievous", blend=3)
    pose(ch, s)
    back = {f"arm{side}": (-45, 18, 0), f"fore{side}": (20, 0), "spine": (6, 0, -sg * 8), "squash": 0.95,
            "hips_loc": (0, 0, -0.03), f"arm{other}": (20, 20, 0), f"fore{other}": (40, 0)}
    pose(ch, s + 8, interp="BEZIER", **back)
    pose(ch, s + 11, **back)
    # 2026-11-27 v2：揈完手停喺膊頭高度、擺開身側（手揸住鉗，唔好揈到塊面前面）
    fwd = {f"arm{side}": (82, 34, 0), f"fore{side}": (8, 0), "spine": (-6, 0, sg * 6), "squash": 1.04,
           "head": (-10, 0, 0), f"arm{other}": (-10, 20, 0)}
    pose(ch, s + 16, **fwd)
    rel = s + 15
    set_hand(ch, rel, side, "open", blend=1)
    f2 = dict(fwd)
    f2.update(squash=1.0, head=(-14, 0, 0))
    pose(ch, s + 22, **f2)
    if expr:
        set_expression(ch, s + 18, "smug", blend=3)
    set_hand(ch, s + 30, side, "mitten")
    pose(ch, s + 34)
    return s + 34, rel


def action_heave_throw(ch, s, expr=True):
    """兩手抬起好重嘅一舊：蹲低、抬起（面紅、震）、抽到心口、向前推出去。return (結束格, 放手格, 抱住段 kw)。"""
    if expr:
        set_expression(ch, s, "angry", blend=4, anger=0.0, mouth="grit")
    pose(ch, s)
    low = dict(reachL=(0.12, -0.38, -0.32), reachR=(-0.12, -0.38, -0.32), spine=(30, 0, 0), head=(10, 0, 0),
               hips_loc=(0, 0.05, -0.16))
    pose(ch, s + 8, interp="BEZIER", **low)
    set_hand(ch, s + 6, "both", "open", blend=2)
    pose(ch, s + 12, **low)
    if expr:
        set_expression(ch, s + 12, "furious", blend=3, smoke=0.0, anger=0.0)
    lift = dict(reachL=(0.13, -0.4, 0.05), reachR=(-0.13, -0.4, 0.05), spine=(4, 0, 0), head=(-4, 0, 0),
                hips_loc=(0, 0.0, -0.04), squash=0.97)
    pose(ch, s + 22, **lift)
    # 震（好重）
    for k in range(6):
        d = 1 if k % 2 == 0 else -1
        kw = dict(lift)
        kw.update(hips_loc=(d * 0.01, 0, -0.045), spine=(4, d * 2, 0))
        pose(ch, s + 24 + k * 2, interp="LINEAR", **kw)
    up = dict(reachL=(0.17, -0.46, 0.22), reachR=(-0.17, -0.46, 0.22), spine=(-14, 0, 0), head=(-10, 0, 0),
              squash=1.03, hips_loc=(0, 0.03, 0.0))
    pose(ch, s + 40, interp="BEZIER", **up)
    pose(ch, s + 44, **up)
    thr = dict(reachL=(0.15, -0.52, 0.12), reachR=(-0.15, -0.52, 0.12), spine=(18, 0, 0), head=(4, 0, 0),
               squash=1.05, hips_loc=(0, -0.03, -0.02))
    pose(ch, s + 49, **thr)
    rel = s + 49
    if expr:
        set_expression(ch, s + 49, "smug", blend=3)
    pose(ch, s + 56, spine=(10, 0, 0), armL=(60, 20, 0), armR=(60, 20, 0), foreL=(10, 0), foreR=(10, 0))
    set_hand(ch, s + 58, "both", "mitten")
    pose(ch, s + 64)
    return s + 64, rel


def action_look_up(ch, s, dur, turn=0.0, pitch=-30.0, expr=True):
    """抬頭望好高嘅嘢：退後半步、頭向後仰、O 嘴，手垂低震吓震吓。turn＝頭轉幾多度（+＝畫面右）。"""
    if expr:
        set_expression(ch, s, "shock_O", blend=3, sweat=0.0)
    pose(ch, s)
    up = dict(head=(pitch, 0, turn), neck=(pitch / 3, 0, turn * 0.25), spine=(-10, 0, turn * 0.3), hips_loc=(0, 0.04, -0.02),
              armL=(-12, 14, 0), armR=(-12, 14, 0), foreL=(20, 0), foreR=(20, 0),
              footR=(-HIP_J.x, 0.12, ANKLE_Z))
    pose(ch, s + 10, interp="BEZIER", **up)
    t = s + 10
    k = 0
    while t + 10 < s + dur:
        t += 10
        kw = dict(up)
        kw["head"] = (pitch - (3 if k % 2 == 0 else 0), 0, turn + (4 if k % 2 == 0 else -4))
        pose(ch, t, **kw)
        k += 1
    pose(ch, s + dur, **up)
    return s + dur, up


def action_nervous(ch, s, dur, side="R", expr=True):
    """尷尬標汗：手摸後腦、頭側側、乾笑。"""
    sg = 1 if side == "L" else -1
    if expr:
        set_expression(ch, s, "sweat", blend=3)
    pose(ch, s)
    base = {f"reach{side}": (sg * 0.22, 0.05, 0.86), f"pole{side}": (sg * 0.9, -0.2, -0.2), "head": (6, 0, -sg * 10),
            "spine": (2, 0, -sg * 3), "max_stretch": 1.5}
    pose(ch, s + 8, interp="BEZIER", **base)
    set_hand(ch, s + 6, side, "open", blend=2)
    t = s + 8
    k = 0
    while t + 6 < s + dur - 6:
        t += 6
        kw = dict(base)
        kw[f"reach{side}"] = (sg * (0.2 if k % 2 == 0 else 0.25), 0.07, 0.84)
        pose(ch, t, **kw)
        k += 1
    pose(ch, s + dur - 6, **base)
    set_hand(ch, s + dur - 4, side, "mitten")
    pose(ch, s + dur)
    return s + dur


# ---------------------------------------------------------------- 道具（跟手／兩手／拋出）

def carry(ch, prop, side, f0, f1, offset=(0, -0.02, -0.16)):
    ch.state.setdefault("xprops", []).append(("hand", prop, side, f0, f1, offset))


def carry_two(ch, prop, f0, f1, offset=(0, -0.06, -0.02)):
    ch.state.setdefault("xprops", []).append(("two", prop, None, f0, f1, offset))


def throw(ch, prop, f_rel, target, flight, apex=1.0, spin=(0.3, 0.2, 0.25), hide_after=True):
    ch.state.setdefault("xprops", []).append(("throw", prop, f_rel, target, flight, apex, spin, hide_after))


def bake_props(ch):
    """add_life 之後先叫：逐格讀手嘅位置 key 道具。"""
    M._update_all()
    sc = bpy.context.scene
    last = {}
    for item in ch.state.get("xprops", []):
        kind = item[0]
        if kind in ("hand", "two"):
            _, o, side, f0, f1, off = item
            for f in range(f0, f1 + 1):
                sc.frame_set(f)
                first = (f == f0 and f0 > 1)
                if kind == "hand":
                    m = ch.L["hand" + side].matrix_world @ Matrix.Translation(off)
                    p, e = m.to_translation(), m.to_euler()
                else:
                    pl = ch.L["handL"].matrix_world.to_translation()
                    pr = ch.L["handR"].matrix_world.to_translation()
                    rm = ch.L["chest"].matrix_world.to_3x3()
                    p = (pl + pr) / 2 + rm @ Vector(off)
                    e = ch.root.matrix_world.to_euler()
                key(o, "location", f, list(p))
                key(o, "rotation_euler", f, list(e))
                if first:   # 拎起之前就擺喺嗰度
                    key(o, "location", 1, list(p), "CONSTANT")
                    key(o, "rotation_euler", 1, list(e), "CONSTANT")
                    key(o, "location", f0 - 1, list(p), "CONSTANT")
                    key(o, "rotation_euler", f0 - 1, list(e), "CONSTANT")
                last[o.name] = (f, p, e)
        elif kind == "throw":
            _, o, f_rel, target, flight, apex, spin, hide_after = item
            if o.name in last:
                f_s, P, E = last[o.name]
            else:
                sc.frame_set(f_rel)
                P, E = o.matrix_world.to_translation(), o.matrix_world.to_euler()
                f_s = f_rel
            T = Vector(target)
            E = Vector(E)
            for k in range(1, flight + 1):
                t = k / flight
                p = P.lerp(T, t) + Vector((0, 0, 4 * apex * t * (1 - t)))
                if apex <= 0:   # 直跌（加速）
                    p.z = P.z + (T.z - P.z) * t * t
                key(o, "location", f_s + k, list(p))
                key(o, "rotation_euler", f_s + k, list(E + Vector(spin) * k))
            if hide_after:
                s = list(o.scale)
                key(o, "scale", f_s + flight, s, "CONSTANT")
                key(o, "scale", f_s + flight + 1, [0, 0, 0], "CONSTANT")
    M._update_all()
