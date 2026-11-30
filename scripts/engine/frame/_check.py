# ---------------------------------------------------------------- 安全檢查（SAFETY）：危險道具近口面、鏡頭入咗頭
# 標記慣例見 mascot.py「安全檢查標記」：obj["whatif_hazard"]、頭部節點 whatif_char／whatif_head／whatif_face。
# 同 CHECK 唔同：唔理機位段有冇 mascot=False（公仔照樣喺場景），只要嗰個頭喺畫面入面就量。
SAFE_FACE_DIST = 0.45     # 危險道具（最近表面）離口面參考點最少幾多米
SAFE_TOL = 0.01           # 口面參考點係估位（±1 厘米），少過 0.45 − 呢個先報
SAFE_CAM_MARGIN = 0.03    # 鏡頭離頭部件表面 < clip_start＋呢個數 → 當切到
SAFE_HEAD_COVER = 0.65    # 一個頭（連頭髮）遮咗畫面幾多（面積比例）以上 → 「頭遮畫面」（刻意大特寫都唔應該超過）
SAFE_LUNGE = (0.30, 0.12, 8)  # 同一機位段，個頭遮畫面 ≥ 0.30 而且比之前 8 格最少嗰陣多咗 ≥ 0.12 → 「頭衝向鏡頭」
SAFE_FACE_APPARENT = 0.15  # 道具喺塊面前面、畫面上同口面參考點相距（換算返去塊面嗰個深度，米）少過呢個 → 睇落貼口面
HAIR_K = 1.12             # 頭橢球 × 呢個 ≈ 連頭髮外殼
_DEBUG = bool(os.environ.get("WHATIF_SAFETY_DEBUG"))


def _vis(m):
    """物件而家睇唔睇到：hide_render 或者 scale 0（show_at／hide_at）就當冇。"""
    if m.hide_render:
        return False
    return abs(m.matrix_world.to_3x3().determinant()) > 1e-12


def _near_surface(m, p):
    """點 p（世界）到 mesh m 表面最近距離（米，世界）。先用本地 bounding box 篩，近先用 closest_point_on_mesh。"""
    mw = m.matrix_world
    lp = mw.inverted() @ p
    bb = m.bound_box
    lo = Vector((min(c[0] for c in bb), min(c[1] for c in bb), min(c[2] for c in bb)))
    hi = Vector((max(c[0] for c in bb), max(c[1] for c in bb), max(c[2] for c in bb)))
    q = Vector((min(max(lp.x, lo.x), hi.x), min(max(lp.y, lo.y), hi.y), min(max(lp.z, lo.z), hi.z)))
    dbox = ((mw @ q) - p).length
    return dbox, lp, lo, hi


class _SafetyCheck:
    def _seg(self, f):
        for i, (a, b, _) in enumerate(self.segs):
            if a <= f <= b:
                return i
        return -1

    def _cover(self, c, r, R3):
        """半徑 r 嘅球（世界）遮咗畫面幾多（0–1）：由鏡頭逐點射線（網格抽樣）睇撞唔撞到個球（近平面前面唔計）。"""
        cam = self.cam
        cp = cam.matrix_world.to_translation()
        oc = c - cp
        dist = oc.length
        if dist <= r:
            return 1.0
        fwd = R3 @ Vector((0, 0, -1))
        if oc.dot(fwd) < -r:
            return 0.0
        fr = [Vector(v) for v in cam.data.view_frame(scene=bpy.context.scene)]   # 右上、右下、左下、左上（鏡頭本地）
        xs, ys = [v.x for v in fr], [v.y for v in fr]
        x0, x1, y0, y1, zf = min(xs), max(xs), min(ys), max(ys), fr[0].z
        # 快篩：個球對鏡頭嘅視角太細就唔使射
        half = max(x1 - x0, y1 - y0) / 2 / abs(zf)
        if r / dist < 0.03 * half:
            return 0.0
        n, nx, ny = 0, 18, 32
        clip = cam.data.clip_start
        for i in range(nx):
            u = x0 + (x1 - x0) * (i + 0.5) / nx
            for j in range(ny):
                w = y0 + (y1 - y0) * (j + 0.5) / ny
                d = (R3 @ Vector((u, w, zf))).normalized()
                t = oc.dot(d)
                if t <= clip:
                    continue
                if dist * dist - t * t < r * r:
                    n += 1
        return n / (nx * ny)

    def __init__(self, S, cam, segs=()):
        self.S, self.cam, self.segs = S, cam, list(segs)
        self.cov_hist = {}
        self.heads = [o for o in bpy.data.objects if "whatif_head" in o and "whatif_face" in o]
        hz = [o for o in bpy.data.objects if o.get("whatif_hazard")]
        self.haz = []      # [(mesh, 類別)]
        seen = set()
        for o in hz:
            for m in [o] + list(o.children_recursive):
                if m.type == "MESH" and m.name not in seen and m.data and len(m.data.vertices):
                    seen.add(m.name)
                    kind, a = o["whatif_hazard"], m
                    while a is not None:          # 用最近嗰層標記嘅類別
                        if a.get("whatif_hazard"):
                            kind = a["whatif_hazard"]
                            break
                        a = a.parent
                    self.haz.append((m, str(kind)))
        self.parts = {h.name: [m for m in h.children_recursive if m.type == "MESH" and m.data and len(m.data.vertices)]
                      for h in self.heads}
        self.on = bool(self.heads)
        self.bad = []      # [(格, {key: (距離, 說明)})]

    def _in_view(self, p, pad=0.1):
        from bpy_extras.object_utils import world_to_camera_view
        v = world_to_camera_view(bpy.context.scene, self.cam, p)
        return v.z > 0 and -pad <= v.x <= 1 + pad and -pad <= v.y <= 1 + pad

    def frame(self, f):
        if not self.on:
            return
        cam = self.cam
        cp = cam.matrix_world.to_translation()
        R3 = cam.matrix_world.to_3x3()
        fwd = (R3 @ Vector((0, 0, -1))).normalized()
        clip = cam.data.clip_start
        iss = {}
        dbg = []
        for h in self.heads:
            if not _vis(h):
                continue
            hw = h.matrix_world
            ch = str(h.get("whatif_char", h.name))
            a, b, c = h["whatif_head"]
            off = Vector(h["whatif_head_off"])
            hcw = hw @ off
            sc = max(hw.to_scale())
            if not self._in_view(hcw, pad=0.25) and (cp - hcw).length > 2.5 * a * sc:
                continue
            # ① 鏡頭入咗頭：鏡頭喺頭橢球入面（再加 clip_start），或者貼到頭部件（眼、頭髮、凸眼…）表面
            lp = hw.inverted() @ cp - off
            pad = (clip + SAFE_CAM_MARGIN) / max(sc, 1e-6)
            e = (lp.x / (a + pad)) ** 2 + (lp.y / (b + pad)) ** 2 + (lp.z / (c + pad)) ** 2
            if e < 1.0:
                d = (cp - hcw).length
                iss[("cam", ch, "頭")] = (d, f"鏡頭入咗 {ch} 個頭（離頭中心 {d:.2f}m）")
            elif (cp - hcw).length < 3.0 * max(a, b, c) * sc:
                for m in self.parts[h.name]:
                    if not _vis(m):
                        continue
                    dbox, lpm, lo, hi = _near_surface(m, cp)
                    if dbox > clip + SAFE_CAM_MARGIN:
                        continue
                    ok, loc, nor, _ = m.closest_point_on_mesh(lpm)
                    if not ok:
                        continue
                    d = ((m.matrix_world @ loc) - cp).length
                    if d < clip + SAFE_CAM_MARGIN:
                        k = ("cam", ch, "件")
                        if k not in iss or d < iss[k][0]:
                            iss[k] = (d, f"鏡頭切到 {ch} 頭部件 {m.name}（{d:.3f}m）")
            # ①b 頭衝入鏡頭：個頭（連頭髮）遮咗畫面一大片（ep06 v1 第 4 級乞嚏，黑髮遮半畫面）
            cov = self._cover(hcw, max(a, b, c) * sc * HAIR_K, R3)
            if _DEBUG and cov > 0.1:
                dbg.append(f"{ch} 遮 {cov:.2f}")
            seg = self._seg(f)
            hist = [cv for (ff, sg, cv) in self.cov_hist.get(h.name, []) if sg == seg and f - ff <= SAFE_LUNGE[2]]
            self.cov_hist.setdefault(h.name, []).append((f, seg, cov))
            if cov >= SAFE_HEAD_COVER:
                iss[("cover", ch, "")] = (-cov, f"{ch} 個頭遮咗畫面 {cov:.0%}")
            elif hist and cov >= SAFE_LUNGE[0] and cov - min(hist) >= SAFE_LUNGE[1]:
                iss[("lunge", ch, "")] = (-cov, f"{ch} 個頭衝向鏡頭（遮畫面 {min(hist):.0%} → {cov:.0%}）")
            # ② 危險道具近口面（只量口面，唔量手：第 3 級故意揸實乾冰係容許）
            if not self._in_view(hcw, pad=0.1):
                continue
            fp = h["whatif_face"]
            pts = [hw @ Vector(fp[i:i + 3]) for i in range(0, len(fp), 3)]
            # ③ 睇落貼口面：道具喺塊面同鏡頭中間，畫面上疊喺口面（ep06 v1 第 1 級放大鏡近鏡：實際 0.7 米，畫面似喺口前）
            app = None
            for m, kind in self.haz:
                if not _vis(m):
                    continue
                mw = m.matrix_world
                smp = [mw @ Vector(c_) for c_ in m.bound_box] + [mw @ (sum((Vector(c_) for c_ in m.bound_box), Vector()) / 8)]
                for p in pts:
                    dp = (p - cp).dot(fwd)
                    if dp <= clip:
                        continue
                    for q in smp:
                        dq = (q - cp).dot(fwd)
                        if dq <= clip or dq > dp - 0.05:
                            continue
                        lat = (cp + (q - cp) * (dp / dq) - p).length
                        if _DEBUG and self._in_view(q, pad=0.0):
                            dbg.append(f"{ch}/{m.name} 貼面差 {lat:.2f}")
                        if lat < SAFE_FACE_APPARENT * sc and self._in_view(q, pad=0.0):
                            if app is None or lat < app[0]:
                                app = (lat, kind, m.name, dp - dq)
            if app:
                k = ("appface", ch, app[1])
                iss[k] = (app[0], f"{app[1]} 喺 {ch} 塊面前面、畫面上貼口面（差 {app[0]:.2f}m，比塊面近鏡頭 {app[3]:.2f}m；{app[2]}）")
            reach = max(a, b, c) * sc + SAFE_FACE_DIST
            for m, kind in self.haz:
                if not _vis(m):
                    continue
                if (m.matrix_world.to_translation() - hcw).length > reach + 2.0 * max(m.dimensions):
                    continue
                best = None
                for p in pts:
                    dbox, lpm, lo, hi = _near_surface(m, p)
                    if dbox >= SAFE_FACE_DIST:
                        continue
                    ok, loc, nor, _ = m.closest_point_on_mesh(lpm)
                    d = ((m.matrix_world @ loc) - p).length if ok else dbox
                    if d < SAFE_FACE_DIST - SAFE_TOL and (best is None or d < best[0]):
                        best = (d, m.matrix_world @ loc, p)
                if best and self._in_view(best[1], pad=0.0):
                    k = ("face", ch, kind)
                    if k not in iss or best[0] < iss[k][0]:
                        # 畫面上睇落相距幾遠（換算去塊面深度）：細 → 一眼見到近；大 → 立體上近但鏡頭角度睇唔出
                        q, p = best[1], best[2]
                        dp, dq = (p - cp).dot(fwd), (q - cp).dot(fwd)
                        lat = (cp + (q - cp) * (dp / dq) - p).length if dq > clip else float("nan")
                        iss[k] = (best[0], f"{kind} 近 {ch} 口面 {best[0]:.2f}m（{m.name}；畫面上相距約 {lat:.2f}m）")
        if _DEBUG and dbg:
            print(f"  [SAFETY_DEBUG] {f}: " + "; ".join(sorted(set(dbg))[:12]))
        if iss:
            self.bad.append((f, iss))

    def report(self):
        S = self.S
        if not self.on:
            print(f"SAFETY shot {S.n}: 0 格有問題（冇標咗頭嘅角色，冇量）")
            return
        t0 = sum(TIM["shots"][k]["dur"] for k in TIM["shots"] if int(k) < S.n) * TIM.get("scale", 1.0)
        print(f"SAFETY shot {S.n}: {len(self.bad)} 格有問題（危險道具 {len(self.haz)} 件、角色頭 {len(self.heads)} 個；"
              f"口面 < {SAFE_FACE_DIST}m／鏡頭入頭）")
        runs = []    # [格頭, 格尾, key, 最近距離, 說明]
        last = {}
        for f, iss in self.bad:
            for k, (d, txt) in iss.items():
                r = last.get(k)
                if r is not None and r[1] == f - 1:
                    r[1] = f
                    if d < r[3]:
                        r[3], r[4] = d, txt
                else:
                    r = [f, f, k, d, txt]
                    runs.append(r)
                    last[k] = r
        for a, b, k, d, txt in sorted(runs, key=lambda r: (r[0], r[2])):
            ta, tb = (a - 1) / FPS, (b - 1) / FPS
            print(f"  {a}-{b}（鏡頭內 {ta:.2f}–{tb:.2f}s／全片 {t0 + ta:.2f}–{t0 + tb:.2f}s）: 最近 {txt}")

# ---------------------------------------------------------------- 檢查：mascot 有冇出畫面／入留空區（CHECK）＋ SAFETY


def check(S, info):
    from bpy_extras.object_utils import world_to_camera_view
    ch = info["ch"]
    sc = bpy.context.scene
    cam = sc.camera
    pts = ["head_c", "footL", "footR", "handL", "handR", "hips"]
    bad = []
    skip = set()
    for (a, b, m) in info["cam"].segs:
        if not m:
            skip.update(range(a, b + 1))
    sf = _SafetyCheck(S, cam, info["cam"].segs)
    for f in range(1, S.F + 1):
        if not sf.on and f in skip:
            continue
        sc.frame_set(f)
        sf.frame(f)
        if f in skip:
            continue
        ys, xs = [], []
        hc = None
        for nm in pts:
            node = ch.L.get(nm) or ch.N.get(nm)
            p = node.matrix_world.to_translation()
            v = world_to_camera_view(sc, cam, p)
            if nm == "head_c":
                hc = v
                # 塊面（額頭 +0.3）唔可以入頂 1/8；頭兩邊唔好出畫面（手腳出畫面喺近鏡係正常）
                top = world_to_camera_view(sc, cam, p + Vector((0, 0, 0.3)))
                ys.append(top.y)
                for dx in (-0.3, 0.3):
                    s2 = world_to_camera_view(sc, cam, p + Vector((dx, 0, 0)))
                    xs.append(s2.x)
        msg = []
        if min(xs) < 0.0 or max(xs) > 1.0:
            msg.append(f"x {min(xs):.2f}..{max(xs):.2f}")
        if max(ys) > 1.0 - SAFE_TOP:
            msg.append(f"頂 {max(ys):.2f}")
        if hc.y < SAFE_BOTTOM:
            msg.append(f"頭入字幕區 {hc.y:.2f}")
        if hc.z < 0:
            msg.append("鏡頭後面")
        if msg:
            bad.append((f, "; ".join(msg)))
    # 合併連續格
    out = []
    for f, m in bad:
        if out and out[-1][1] == f - 1 and out[-1][2] == m:
            out[-1][1] = f
        else:
            out.append([f, f, m])
    print(f"CHECK shot {S.n}: {len(bad)} 格有問題")
    for a, b, m in out:
        print(f"  {a}-{b}: {m}")
    sf.report()


