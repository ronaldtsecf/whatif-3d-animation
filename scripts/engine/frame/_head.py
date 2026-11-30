# What-if 鏡頭框架（共用，由 scripts/engine/frame 砌入每集 shots.py；唔好喺集夾改 shots.py）
# 用法（喺呢個夾）：
#   Blender -b -P shots.py -- --shot 3                 # render 成個鏡頭（解像度跟 timing.json render_res，預設 720x1280）
#   Blender -b -P shots.py -- --shot 3 --res 1080x1920 # 指定解像度
#   Blender -b -P shots.py -- --shot 3 --still         # 出 1080x1920 靜態圖（timing.json 入面 beats.still 嗰格）
#   Blender -b -P shots.py -- --shot 3 --quick 10      # 快睇：均勻抽 10 格、細解像度 → _quick/shot_3/（--frames 1,20,30 指定格）
#   Blender -b -P shots.py -- --shot 3 --check         # 唔 render，逐格檢查 mascot 有冇出畫面／入字幕區
#   Blender -b -P shots.py -- --shot 3 --py audit_hook.py --audit-tag after --norender   # 卡位審計
#   加 --timing 另一個.json 可以用另一份時間表（試新長度唔使改正本）
# 鏡頭長度同鏡頭內關鍵時刻全部喺 timing.json。爆炸位有 hit-stop（定格 2–3 格）同閃白，喺 render 迴圈處理。
import bpy
import sys
import os
import json
import math
import random
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.environ.get("WHATIF_ENGINE") or "@@ENGINE_PATH@@"   # make_shots.sh 砌 shots.py 時換成真路徑
sys.path.insert(0, ENGINE)
sys.path.insert(0, HERE)   # 集夾有同名檔就用集夾嗰個
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None, cast=str):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            return cast(argv[i + 1])
        return True
    return default


SHOT = int(arg("--shot", 0, int))
bpy.ops.wm.read_factory_settings(use_empty=True)

import mascot as M          # noqa: E402
import mascot_extra as X    # noqa: E402
import harbour as H         # noqa: E402
import fx as FX             # noqa: E402
import comedy as C          # noqa: E402
from mathutils import Vector  # noqa: E402

TIM = json.load(open(arg("--timing", None, str) or os.path.join(HERE, "timing.json")))
FPS = TIM["fps"]
SAFE_TOP = 1 / 8          # 頂部留空（份量牌）
SAFE_BOTTOM = 1 / 4       # 底部留空（字幕）
SHIFT_Y = -0.063          # 鏡頭向下移，令畫面中心對準「安全帶」中間


class Shot:
    def __init__(self, n):
        self.n = n
        self.cfg = TIM["shots"][str(n)]
        self.dur = self.cfg["dur"] * TIM.get("scale", 1.0)
        self.F = int(round(self.dur * FPS))
        k = self.dur / self.cfg.get("design_dur", self.dur) if self.cfg.get("follow_dur", True) else 1.0
        self.k = k
        self.sc = bpy.context.scene
        self.sc.frame_start, self.sc.frame_end = 1, self.F
        self.sc.render.fps = FPS
        self.hitstops = []      # [(格, 定幾多格)]：之後幾格都顯示呢格（時間凍結），再跳返正常
        self.flashes = []       # [(格, 強度)]：成個畫面閃白

    def b(self, name):
        """beat（秒）→ 格數（由 1 開始）。"""
        sec = self.cfg["beats"][name] * self.k
        return max(1, min(self.F, int(round(sec * FPS)) + 1))

    def hit(self, f, hold=2, flash=0.55):
        self.hitstops.append((f, hold))
        if flash:
            self.flashes.append((f, flash))

    def src(self, k):
        for f, n in self.hitstops:
            if f < k <= f + n:
                return f
        return k

    def flash(self, k):
        a = 0.0
        # 2026-11-26 v4：閃白最多 2 格、唔好全白（原作者 嫌刺眼）——第 1 格 p（約 55%），第 2 格 p×0.35；
        # 其餘交俾 hit-stop 定格、震鏡同衝擊星（comedy.impact_burst）
        for f, p in self.flashes:
            d = k - f
            if 0 <= d <= 1:
                a = max(a, min(0.6, p) * (1.0, 0.35)[d])
        return a


# ---------------------------------------------------------------- 鏡頭機位


class CamRig:
    def __init__(self, lens=35, shift_y=SHIFT_Y, handheld=0.018, F=400, seed=1):
        sc = bpy.context.scene
        self.drift = H.empty("cam_drift")
        self.shake = H.empty("cam_shake", parent=self.drift)
        cd = bpy.data.cameras.new("cam")
        cd.lens = lens
        cd.sensor_fit = "AUTO"
        cd.shift_y = shift_y
        cd.clip_start = 0.05
        cd.clip_end = 900
        self.data = cd
        self.cam = bpy.data.objects.new("cam", cd)
        sc.collection.objects.link(self.cam)
        self.cam.parent = self.shake
        self.tgt = H.empty("cam_target", parent=self.shake)
        tr = self.cam.constraints.new("TRACK_TO")
        tr.target = self.tgt
        tr.track_axis = "TRACK_NEGATIVE_Z"
        tr.up_axis = "UP_Y"
        sc.camera = self.cam
        self.segs = []
        # 手持感：好輕嘅慢漂（鏡頭同目標一齊郁，唔會暈）
        rnd = random.Random(seed)
        ph = [rnd.uniform(0, 6.28) for _ in range(6)]
        for f in range(0, F + 30, 8):
            t = f / FPS
            M.key(self.drift, "location", f, [handheld * (math.sin(0.9 * t + ph[0]) + 0.5 * math.sin(2.3 * t + ph[1])),
                                              handheld * 0.5 * math.sin(0.7 * t + ph[2]),
                                              handheld * (math.sin(1.1 * t + ph[3]) + 0.4 * math.sin(2.9 * t + ph[4]))])
        # 閃白板（貼住鏡頭前面；透明度喺 render 迴圈逐格set）
        bpy.ops.mesh.primitive_plane_add(size=1.0)
        fl = bpy.context.active_object
        fl.name = "flash_plane"
        # 2026-11-26 v4：底色黑、只靠發光 1.0 → 閃板本身亮度＝1，唔會疊燈光變爆白
        H.link(fl, H.fade_mat("fx_whiteflash2", "#000000", emit="#FFFDF5", strength=1.0, alpha=1.0, rough=1.0))
        fl.parent = self.cam
        fl.location = (0, 0, -0.1)
        fl.color = (1, 1, 1, 0.0)
        self.flash_plane = fl

    def seg(self, f0, f1, loc0, tgt0, loc1=None, tgt1=None, lens=35, lens1=None, ease="EASE_IN_OUT", shift_y=None,
            mascot=True):
        """一段機位：f0 至 f1 由 (loc0,tgt0) 郁去 (loc1,tgt1)。段與段之間係硬切。"""
        loc1 = loc1 or loc0
        tgt1 = tgt1 or tgt0
        lens1 = lens1 or lens
        for o, a, b in ((self.cam, loc0, loc1), (self.tgt, tgt0, tgt1)):
            M.key(o, "location", f0, list(a), "BEZIER", ease)
            M.key(o, "location", f1, list(b), "BEZIER", ease)
        self.data.lens = lens
        self.data.keyframe_insert("lens", frame=f0)
        self.data.lens = lens1
        self.data.keyframe_insert("lens", frame=f1)
        if shift_y is not None:
            self.data.shift_y = shift_y
            self.data.keyframe_insert("shift_y", frame=f0)
            self.data.keyframe_insert("shift_y", frame=f1)
        self.segs.append((f0, f1, mascot))

    def path(self, keys, mascot=True, shift_y=None):
        """連續運鏡（中間唔停）：keys＝[(格, 鏡頭位, 目標位, 鏡頭焦距)]，首尾 ease、中間順滑。"""
        for i, (f, loc, tgt, lens) in enumerate(keys):
            ip = "BEZIER"
            M.key(self.cam, "location", f, list(loc), ip)
            M.key(self.tgt, "location", f, list(tgt), ip)
            self.data.lens = lens
            self.data.keyframe_insert("lens", frame=f)
            if shift_y is not None:
                self.data.shift_y = shift_y
                self.data.keyframe_insert("shift_y", frame=f)
        self.segs.append((keys[0][0], keys[-1][0], mascot))

    def shake_at(self, f, dur=14, amp=0.25, seed=1):
        rnd = random.Random(seed)
        M.key(self.shake, "location", f - 1, [0, 0, 0])
        for k in range(dur):
            a = amp * (1 - k / dur) ** 1.5
            M.key(self.shake, "location", f + k, [rnd.uniform(-a, a), rnd.uniform(-a, a) * 0.3, rnd.uniform(-a, a)],
                  "LINEAR")
        M.key(self.shake, "location", f + dur, [0, 0, 0])


# ---------------------------------------------------------------- render 設定


def setup_render(res=(720, 1280), samples=12):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = samples
    except Exception:
        pass
    for attr, val in (("use_shadows", True), ("use_raytracing", False), ("use_fast_gi", False)):
        if hasattr(sc.eevee, attr):
            try:
                setattr(sc.eevee, attr, val)
            except Exception:
                pass
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.film_transparent = False
    FX.setup_glow(threshold=1.3, strength=0.85, size=0.65)
    for o in bpy.data.objects:
        mm = o.material_slots[0].material if o.type == "MESH" and o.material_slots else None
        if mm is not None and mm.name.startswith("fx_"):
            o.visible_shadow = False


def render_res():
    r = arg("--res", None, str)
    if r:
        w, h = r.lower().split("x")
        return int(w), int(h)
    return tuple(TIM.get("render_res", [720, 1280]))


def new_mascot(loc, yaw=0.0):
    return M.make_mascot("tc_kid", loc=loc, yaw=yaw, goggles="neck")


def finish_mascot(ch, F, seed=7):
    M.pose(ch, F + 2)
    M.add_life(ch, 1, F + 2, seed=seed)
    X.bake_props(ch)


def wear(ch, look, f=1):
    """連戲：每級開頭帶住上一級嘅傷。look：'singed'（燒過眉、輕微熏黑）／'helmet'（頭盔＋牙痛式繃帶＋紗布）／'wrapped'（成身包紮）。"""
    if look == "singed":
        C.soot_patches(ch, f, seed=3, n=6, alpha=0.6)
        C.singe_brows(ch, f)
        C.hair_spikes(ch, f, big=False)
    elif look in ("helmet", "helmet_wet"):
        C.soot_patches(ch, f, seed=5, n=4, alpha=0.42, size=0.85)
        C.singe_brows(ch, f)
        C.torn_hem(ch, f)
        C.coat_dirty(f + 1, "#CFC8BC" if look == "helmet" else "#B7C3C9", blend=1)
        C.chin_wrap(ch, f)
        C.plaster(ch, f, x=-0.25, z=-0.1)
        C.limb_bandage(ch, f, "foreR", r=0.085)
        C.limb_bandage(ch, f, "foreL", z=-0.13, r=0.082, name="lbandL")
        C.helmet(ch, f)
    elif look == "wrapped":
        C.soot_patches(ch, f, seed=8, n=3, alpha=0.35, size=0.8)
        C.singe_brows(ch, f)
        C.torn_hem(ch, f)
        C.coat_dirty(f + 1, "#DED8CC", blend=1)
        C.bandage_head(ch, f)
        C.chin_wrap(ch, f)
        C.plaster(ch, f, x=-0.25, z=-0.1)
        C.plaster(ch, f, x=0.26, z=0.02, name="plaster2")
        C.limb_bandage(ch, f, "foreR")
        C.limb_bandage(ch, f, "shinL", z=-0.12, r=0.088, name="lband2")
        C.hair_spikes(ch, f, big=False, name="spk7")


def mpath(ch, node, f0, f1, off=(0, 0, 0)):
    n = ch.L.get(node) or ch.N[node]
    return C.world_path(n, f0, f1, step=2, offset=off)


def make_uncle(x, y=-0.75, look=None):
    u = C.make_uncle("uncle", (x, y, 1.0), yaw=180)
    if look == "helmet":
        u["hat"].scale = (0, 0, 0)
        m = C.mat("helmet", "#FFC21A", rough=0.35)
        C.ell("uncle_helm", (0.15, 0.15, 0.12), m, u["head"], (0, 0, 0.2))
        C.cyl("uncle_helmb", 0.18, 0.02, C.mat("helmet_rim", "#E5A200"), u["head"], (0, 0, 0.17))
    return u


