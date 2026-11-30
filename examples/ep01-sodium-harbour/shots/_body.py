

# ================================================================ 鏡頭 0：開場（鬼祟、四圍望、差啲俾阿伯發現、扮冇事、壞笑）

def shot0(S):
    env = H.build()
    F = S.F
    x0, y0 = -2.0, -1.7
    ch = new_mascot((x0, y0, 1.0), 0)
    na = FX.make_sodium("na0", size=0.075, kind="chunk", seed=3)
    u = make_uncle(0.0, -0.7)
    C.uncle_idle(u, 1, F)
    stop, snap, ut, frz, ub, rv = (S.b(k) for k in ("stop", "snap", "uncle_turn", "freeze", "uncle_back", "reveal"))
    # 踮腳行（快過原本）
    M.set_expression(ch, 1, "mischievous", blend=1)
    e = M._gait(ch, 1, 0.85, 1, step_frames=9, stride=0.21, lift=0.1, crouch=0.07, lean=16, arm_amp=6, fore_bend=110,
                sh_lift=0.035, arm_fwd_bias=38, arm_out=14, toe_stance=26, ankle_raise=0.03, every=1,
                extra=dict(handL=(85, 0, 0), handR=(35, 0, 0)),     # 2026-11-27 v2：左手揸鉗，手腕屈向前下（鈉唔好翹到塊面）
                head_fn=lambda t, a: (-12 * a, 0, 26 * math.sin(2 * math.pi * t / 30) * a), turn_frames=5)
    e = C.look_around(ch, max(e, snap), n=3, step=6, left_low=True)
    # 阿伯轉頭 → mascot 定格「！」→ 收埋粒鈉吹口哨
    M.set_expression(ch, frz, "surprised", blend=0, exclaim=1.0)
    # 2026-11-27 v2：左手（鉗住鈉）定格時擺開身側、低過心口，唔好舉到塊面
    M.pose(ch, frz, squash=1.08, hips_loc=(0, 0, 0.03), armL=(10, 38, 0), armR=(30, 14, 0), foreL=(35, 0),
           foreR=(100, 0), head=(-4, 0, 30), shL=(0, 0, 0.05), shR=(0, 0, 0.05), hair_s=(1, 1, 1.3))
    M.pose(ch, frz + 5, squash=1.02, armL=(10, 38, 0), armR=(30, 14, 0), foreL=(35, 0), foreR=(100, 0),
           head=(-4, 0, 34), shL=(0, 0, 0.05), shR=(0, 0, 0.05))
    e, wb = C.whistle_innocent(ch, frz + 7, ub - frz - 1, look_side=1)
    C.music_notes(ch, frz + 12, ub)
    # 阿伯轉返去 → 偷睇一眼 → 攞出嚟、望鏡頭奸笑
    M.set_expression(ch, ub + 2, "mischievous", blend=2, look=(0.02, 0))
    k2 = dict(wb)
    k2.update(head=(-4, 0, 30))
    M.pose(ch, ub + 4, **k2)
    M.pose(ch, rv - 1, **k2)
    e, hold = X.action_hold_show(ch, rv, side="L", dur=16)
    X.action_grin_at_cam(ch, e, side="L", dur=F - e, hold_kw=hold)
    M.set_expression(ch, e + 2, "smug", blend=2, sparkles=1.0)
    # 2026-11-27 v2：用鉗夾住（唔可以用手掂鈉），鈉喺鉗口、遠離塊面
    tg0 = C.make_tongs("tongs0", jaw=0.07)
    X.carry(ch, tg0, "L", 1, F + 2, offset=C.TONG_GRIP)
    X.carry(ch, na, "L", 1, F + 2, offset=C.tong_tip())
    finish_mascot(ch, F)
    # 阿伯
    C.uncle_head_keys(u, [(1, 0, 0), (ut - 1, 0, 0), (ut + 5, 75, 6), (ub - 6, 78, 6), (ub, 0, 0), (F, 4, 2)])
    gl = C.make_gull("gull", (-2.7, -0.25, 1.99), yaw=-90)
    C.gull_fold(gl, 1)
    C.gull_judge(gl, 10, F)
    xe = M.root_pos(ch, F).x
    cam = CamRig(F=F)
    cam.path([(1, (x0 + 0.5, -5.2, 2.25), (x0 + 0.35, -1.6, 1.95), 32),
              (stop, (x0 + 1.2, -5.5, 2.3), (x0 + 0.9, -1.5, 1.95), 32),
              (ut, (-0.8, -4.9, 2.25), (-0.62, -1.2, 1.9), 30),
              (rv - 1, (-0.6, -4.6, 2.25), (-0.62, -1.2, 1.92), 30)])
    cam.seg(rv, F, (xe + 0.55, -4.4, 2.5), (xe + 0.05, -1.6, 2.22), (xe + 0.25, -3.85, 2.52), (xe + 0.04, -1.6, 2.26),
            lens=38, lens1=40)
    return dict(ch=ch, cam=cam, props=[na, tg0])


# ================================================================ 鏡頭 1：米粒（2026-11-26 真聲版：跟旁白次序攤開）
#   A 伏欄杆攞米粒（一粒米咁細）→ B 水面近鏡：浮喺水面 → R 佢伏低望、揚眉（density 細過水）→ B2 水面：熔成銀色波波、周圍走
#   → C 由海望返佢：嘶一聲嚇彈、問號（點解呢）→ B3 水面貼近：冒熱氣（放熱、九十八度熔）→ D 低角度：頭跟住粒鈉擰到暈
#   （hydrogen 推住佢走）→ E 側面：海鷗飛落嚟教訓佢（記住啦…），佢縮埋、標汗、拼命點頭（千祈唔好試）

def gull_scold(gl, f, seed=0):
    """海鷗教訓人：伸長頸向前啄兩啄、拍兩下翼。"""
    n = gl["neck"]
    M.key(n, "rotation_euler", f - 1, [0, 0, 0])
    M.key(n, "rotation_euler", f + 2, [math.radians(-28), 0, 0])
    M.key(n, "rotation_euler", f + 5, [math.radians(12), 0, 0])
    M.key(n, "rotation_euler", f + 8, [math.radians(-26), 0, math.radians(6)])
    M.key(n, "rotation_euler", f + 11, [math.radians(8), 0, 0])
    M.key(n, "rotation_euler", f + 16, [0, 0, 0])
    C.gull_flap(gl, f, f + 10, period=4, amp=40)
    C.gull_fold(gl, f + 12)


def shot1(S):
    env = H.build()
    F = S.F
    zf = water_z_fn(env["water"])
    rx, ry = 0.3, -0.78
    ch = new_mascot((rx, ry, 1.0), 180)
    na = FX.make_sodium("na1", size=0.035, kind="chunk", seed=5)
    u = make_uncle(2.4, -0.7)
    C.uncle_idle(u, 1, F)
    drop, cwat, land, cpeer, cwat2, melt = (S.b(k) for k in ("drop", "cut_water", "land", "cut_peer", "cut_water2",
                                                              "melt"))
    chs, hs, chot, cface, dz, cg, gf = (S.b(k) for k in ("cut_hiss", "hiss", "cut_hot", "cut_face", "dizzy",
                                                         "cut_gull", "gull"))
    sc1, sc2, prm = S.b("scold1"), S.b("scold2"), S.b("promise")
    SP = Vector((0.1, 1.25, 0))
    SP.z = zf(SP.x, SP.y)
    # 伏欄杆、眉毛郁兩下、放手
    ds = drop - 18
    M.set_expression(ch, 1, "mischievous", blend=1)
    hold0 = X.pose_reach_world(ch, 1, {"L": (rx - 0.22, -0.05, 2.12)}, spine=(10, 0, 4), head=(14, 0, 0))
    for k, f in enumerate(range(4, ds, 6)):
        M.set_expression(ch, f, "mischievous", blend=1, browL=(0.03 if k % 2 == 0 else -0.01, -8),
                         browR=(0.03 if k % 2 == 0 else -0.01, -8))
    X.hold_pose(ch, 1, ds, hold0, wobble=3)
    e, rel, kw = X.action_drop_over(ch, ds, side="L", reach_world=(rx - 0.2, 0.0, 2.12))
    # 2026-11-27 v2：用鉗夾住米粒（唔用手掂），鏡頭切去水面就收起個鉗
    tg1 = C.make_tongs("tongs1", length=0.26, jaw=0.04)
    X.carry(ch, tg1, "L", 1, cwat - 1, offset=C.TONG_GRIP)
    X.carry(ch, na, "L", 1, rel, offset=C.tong_tip(0.26))
    X.throw(ch, na, rel, (SP.x, SP.y, SP.z + 0.03), max(6, land - rel), apex=0, hide_after=False)
    # 伏低望：先慢慢側頭研究（佢浮喺水面、density 細過水），熔咗之後頭跟住佢周圍走
    fol = [(f, 0.35 * (1 if (f // 14) % 2 else -1)) for f in range(e + 10, cwat2, 14)]
    fol += [(f, (1 if (f // 9) % 2 else -1)) for f in range(cwat2 + 4, hs - 4, 9)]
    e2, lk = C.lean_over_rail(ch, e, hs - e - 1, root_x=rx, deep=0.9, follow=fol)
    M.set_expression(ch, e + 4, "thinking", blend=3, question=0.0, look=(0.0, -0.02))
    for k, f in enumerate(range(cpeer + 2, cwat2 - 2, 7)):
        M.set_expression(ch, f, "surprised", blend=2, exclaim=0.0, look=(0.0, -0.025),
                         browL=(0.04 if k % 2 == 0 else 0.0, 6), browR=(0.04 if k % 2 == 0 else 0.0, 6))
    M.set_expression(ch, cwat2 + 2, "sparkle", blend=3)
    # 嘶一聲嚇到彈 → 問號（點解呢？）
    e3 = M.action_jump_scare(ch, hs)
    M.set_expression(ch, hs + 30, "confused", blend=3, question=1.0)
    ls = hs + 44
    # 再伏低（熱氣近鏡時佢喺鏡外），頭跟住轉，越轉越快 → 暈
    fl = []
    t, gap, d = max(ls + 10, cface + 4), 11, 1
    while t < dz - 2:
        fl.append((t, d))
        d = -d
        gap = max(3.5, gap - 1.3)
        t += int(gap)
    e4, lk2 = C.lean_over_rail(ch, ls, dz - ls, root_x=rx, deep=1.0, follow=fl)
    M.set_expression(ch, ls + 2, "thinking", blend=3, question=0.0)
    for i, (f, d) in enumerate(fl):
        M.set_expression(ch, f - 1, "surprised" if i < 3 else "worried", blend=1, exclaim=0.0, look=(d * 0.022, -0.01))
    M.set_expression(ch, dz, "dizzy", blend=2)
    C.dizzy_stars(ch, dz + 2, sc1 + 4)
    # 暈：企返直、成個人打圈搖
    M.pose(ch, dz + 6, spine=(-4, 0, 0), head=(0, 0, 0))
    for k, f in enumerate(range(dz + 10, sc1 - 2, 7)):
        M.pose(ch, f, spine=(-4 + 6 * math.sin(k * 1.4), 8 * math.cos(k * 1.4), 0),
               head=(6 * math.sin(k * 1.4 + 1), 12 * math.cos(k * 1.4 + 1), 8 * math.sin(k * 0.9)),
               hips_loc=(0.03 * math.cos(k * 1.4), 0.02 * math.sin(k * 1.4), -0.01), armL=(5, 20, 0), armR=(5, 20, 0),
               foreL=(30, 0), foreR=(30, 0))
    # 俾海鷗教訓（記住啦…老師喺實驗室…）：嚇一嚇縮膊 → 摸後腦標汗 → 第二啄又縮一縮 → 千祈唔好試：拼命點頭
    M.set_expression(ch, sc1, "surprised", blend=1, exclaim=1.0)
    M.pose(ch, sc1 + 2, squash=0.9, hips_loc=(0, 0.03, -0.04), head=(-10, 0, 12), spine=(-6, 0, 0),
           shL=(0, 0, 0.06), shR=(0, 0, 0.06), armL=(10, 10, 0), armR=(10, 10, 0), foreL=(60, 0), foreR=(60, 0))
    M.set_expression(ch, sc1 + 8, "embarrassed", blend=3, flush=0.0, blush=0.5, sweat=1.0, look=(0.02, 0.0))
    X.action_nervous(ch, sc1 + 6, sc2 - sc1 - 6, side="L", expr=False)
    M.set_expression(ch, sc2, "deadpan", blend=1, eyes="closed", mouth="wavy", blush=0.5, sweat=1.0)
    M.pose(ch, sc2 + 2, squash=0.92, hips_loc=(0, 0.02, -0.03), head=(8, 0, 14), spine=(4, 0, 0),
           shL=(0, 0, 0.05), shR=(0, 0, 0.05), armL=(0, 12, 0), armR=(0, 12, 0), foreL=(50, 0), foreR=(50, 0))
    M.set_expression(ch, sc2 + 7, "embarrassed", blend=3, flush=0.0, blush=0.5, sweat=1.0, look=(0.02, 0.0))
    X.action_nervous(ch, sc2 + 6, prm - sc2 - 6, side="L", expr=False)
    e5 = M.action_nod(ch, prm, times=4, expr=False)
    M.set_expression(ch, prm, "embarrassed", blend=2, flush=0.0, blush=0.6, sweat=1.0, eyes="closed")
    M.set_expression(ch, e5, "sweat", blend=3, look=(-0.02, 0.0))
    if F - e5 > 2:
        X.action_nervous(ch, e5, F - e5, side="R", expr=False)
    finish_mascot(ch, F)
    # 鈉：落水（浮住、輕輕郁）→ 熔 → 亂竄；嘶嘶聲嗰下爆一嚿煙
    path = dart_path(SP, melt + 4, radius=0.42, seed=11, seg=(5, 9), zf=zf, step=0.8)
    sodium_on_water("na1", path, land, melt, 0.035, cube_obj=na, f_end=F)
    for f in range(land, melt + 7):            # 未熔之前：浮喺水面輕輕搖、慢慢飄（熔嗰格返到原位，唔會跳）
        w = min(1.0, (f - land) / max(1, melt - land))
        dr = math.sin(math.pi * w)
        q = SP + Vector((0.03 * dr + 0.005 * math.sin(f * 0.4) * dr, 0.02 * dr, 0.003 * math.sin(f * 0.55) + 0.0175))
        FX.loc_key(na, f, q)
        M.key(na, "rotation_euler", f, [0.12 * math.sin(f * 0.3), 0.1 * math.cos(f * 0.27), 0.04 * f])
    FX.explosion(SP, land, scale=0.08, seed=21, water_z=SP.z, n_drops=10, n_debris=0, n_smoke=0, crown=False,
                 flash=False, burst=False, light_energy=0, drop_speed=(1.5, 3.0), drop_size=(0.25, 0.4), ring_r=3)
    bp = lambda f: path(f) + Vector((0, 0, 0.02))      # noqa: E731
    FX.fizz(bp, land + 3, F, every=1, spread=0.045, size=0.011, life=6, seed=12)
    FX.smoke_stream(bp, land + 4, F, every=3, life=30, rise=0.42, size=0.018, grow=2.0, drift=(0.15, 0.05), seed=13,
                    peak=0.6, h0=0.03)
    FX.ripples(path, land + 3, F, every=7, life=20, r0=0.04, r1=0.2, thick=0.0025, seed=14, z=SP.z)
    FX.ripples(path, chs - 10, F, every=9, life=30, r0=0.06, r1=0.6, thick=0.006, seed=15, z=SP.z)
    FX.smoke_stream(bp, hs - 2, hs + 6, every=1, life=34, rise=1.3, size=0.07, grow=2.6, drift=(0.0, -0.3), seed=17,
                    peak=0.9, h0=0.02)
    FX.fizz(bp, hs - 2, hs + 8, every=1, spread=0.09, size=0.02, life=8, seed=18)
    # 放熱：近鏡嗰段多啲白色熱氣同氣泡
    FX.smoke_stream(bp, chot - 6, cface + 4, every=2, life=26, rise=0.5, size=0.026, grow=2.3, drift=(0.05, 0.02),
                    seed=19, mat=FX.m_steam(), peak=0.85, h0=0.02)
    FX.fizz(bp, chot - 2, cface + 2, every=1, spread=0.06, size=0.014, life=7, seed=20)
    C.jump_fish("fish1", path(melt + 20) + Vector((0.25, 0.1, -0.05)), path(melt + 20) + Vector((0.9, 0.5, -0.05)),
                melt + 24, h=0.45, n=16, scale=0.5)
    # 阿伯同海鷗
    C.uncle_startle(u, hs + 1)
    C.uncle_head_keys(u, [(1, 0, 6), (hs, 0, 6), (hs + 4, 60, 0), (hs + 40, 55, 0), (hs + 50, 0, 6), (sc1, 0, 6),
                          (sc1 + 8, 40, 0), (prm, 40, 0), (prm + 10, 0, 6)])
    # 2026-11-27 v2：海鷗由佢右後面高處斜落欄杆（舊路線由鏡頭左邊橫過佢個頭）
    gx = rx + 0.75
    gl = C.make_gull("gull", (8.0, -4.0, 6.5), yaw=150)
    C.gull_fly(gl, [(1, (8.0, -4.0, 6.5), 150), (gf - 30, (8.0, -4.0, 6.5), 150), (gf - 16, (4.6, -1.6, 4.0), 160),
                    (gf - 7, (2.4, -0.65, 2.9), 170), (gf, (gx, -0.25, 1.99), 200)])
    C.gull_judge(gl, gf + 6, sc1 - 2)
    gull_scold(gl, sc1)
    C.gull_judge(gl, sc1 + 18, sc2 - 2)
    gull_scold(gl, sc2)
    C.gull_judge(gl, sc2 + 18, prm - 2)
    gull_scold(gl, prm)
    C.gull_judge(gl, prm + 18, F)
    cam = CamRig(F=F)
    # A：前面中景（mascot 伏欄杆，攞住米粒）
    cam.path([(1, (1.25, 1.95, 2.2), (0.2, -0.6, 2.25), 32), (cwat - 1, (0.9, 1.55, 2.2), (0.2, -0.55, 2.2), 33)])

    def smooth_path(f, w=8):
        acc = Vector((0, 0, 0))
        for dd in range(-w, w + 1, 2):
            acc += path(max(1, f + dd))
        return acc / len(range(-w, w + 1, 2))

    def water_cam(f0, f1, off, lens, push=Vector((0.05, 0.12, 0.04))):
        """水面近鏡跟住粒鈉（未熔之前慢慢推近）。"""
        cam.seg(f0, f1, SP + off + push, SP + Vector((0, 0, 0.03)), SP + off, SP + Vector((0, 0, 0.03)), lens=lens,
                mascot=False)
        for f in range(f0 + 2, f1 - 1, 3):
            q = SP.lerp(smooth_path(f), 0.85)
            frac = (f - f0) / max(1, f1 - f0)
            M.key(cam.tgt, "location", f, list(q + Vector((0, 0, 0.03))))
            M.key(cam.cam, "location", f, list(q + off + push * (1 - frac)))
    # B：水面近鏡（浮喺水面）
    water_cam(cwat, cpeer - 1, Vector((0.2, 0.5, 0.17)), 50)
    # R：由海望返佢伏低研究（低角度見塊面）
    cam.seg(cpeer, cwat2 - 1, (0.8, 2.75, 1.5), (0.3, -0.75, 2.12), (0.62, 2.45, 1.56), (0.3, -0.75, 2.16), lens=35)
    # B2：水面近鏡（熔、周圍走）
    water_cam(cwat2, chs - 1, Vector((-0.15, 0.55, 0.19)), 48, push=Vector((-0.04, 0.12, 0.03)))
    # C：由海望返 mascot（嘶一聲嚇彈、問號）
    cam.seg(chs, chot - 1, (0.75, 2.9, 1.55), (0.3, -0.8, 2.15), (0.5, 2.5, 1.6), (0.3, -0.8, 2.15), lens=34)
    cam.shake_at(hs + 1, dur=8, amp=0.03, seed=5)
    # B3：貼近水面（冒熱氣）
    water_cam(chot, cface - 1, Vector((0.16, 0.36, 0.1)), 60, push=Vector((0.03, 0.08, 0.02)))
    # D：低角度貼近（頭跟住粒鈉擰到暈）
    cam.seg(cface, cg - 1, (0.6, 0.95, 1.15), (0.3, -0.55, 2.45), (0.15, 0.85, 1.2), (0.3, -0.55, 2.5), lens=28)
    # E：側面闊鏡（暈、海鷗落欄杆教訓佢、阿伯喺後面），慢慢推近
    cam.seg(cg, prm - 1, (-1.5, 1.4, 2.45), (0.5, -0.5, 2.32), (-1.3, 1.22, 2.43), (0.52, -0.5, 2.33), lens=32)
    cam.seg(prm, F, (-1.4, 1.05, 2.46), (0.5, -0.55, 2.34), (-1.3, 0.95, 2.45), (0.5, -0.55, 2.35), lens=31)
    if cwat > 2:
        C.hide_at(tg1, cwat)
    return dict(ch=ch, cam=cam, props=[na, gl["root"], tg1])


# ================================================================ 鏡頭 2：1 克（著火、卜！眉毛燒焦、面黑、拍手扮冇事）

def two_stage_path(p1, center2, f_go, f_arr):
    """第一段亂竄；f_go 之後慢慢游去 center2 附近（貼住海堤）。"""
    c2 = Vector(center2)

    def p(f):
        a = p1(f)
        if f <= f_go:
            return a
        t = min(1.0, (f - f_go) / max(1, f_arr - f_go))
        t = t * t * (3 - 2 * t)
        b = Vector((c2.x + 0.06 * math.sin(f * 0.5), c2.y + 0.04 * math.cos(f * 0.6), a.z))
        return a.lerp(b, t)
    return p


def shot2(S):
    """2026-11-26 真聲版：A 攞住方糖粒（半粒方糖咁大）→ 掟 → B 水面：講『著火』先著火、黃色火焰 → P 留意返：佢扮老師篤起手指
    搖頭（唔係 hydrogen 嘅顏色）→ B2 火焰貼近（係 sodium 嘅 flame colour），佢返去伏低 → D 低角度：火波游埋嚟、『完全反應』卜
    → E 呆、拍手扮冇事、咳黑煙（半公升 hydrogen）。"""
    env = H.build()
    F = S.F
    zf = water_z_fn(env["water"])
    rx, ry = 0.3, -0.9
    ch = new_mascot((rx, ry, 1.0), 180)
    cube = FX.make_sodium("na2", size=0.055, kind="cube")
    u = make_uncle(3.4, -0.7)
    C.uncle_idle(u, 1, F)
    toss, cwat, land, ign, clean, pop, clap, cgh = (S.b(k) for k in ("toss", "cut_water", "land", "ignite", "cut_lean",
                                                                     "pop", "clap", "cough"))
    cpt, wag, cfl2 = S.b("cut_point"), S.b("wag"), S.b("cut_flame2")
    SP = Vector((0.25, 2.1, 0))
    SP.z = zf(SP.x, SP.y)
    e, hold = X.action_hold_show(ch, 1, side="L", dur=max(8, toss - 1))
    e, rel = X.action_toss(ch, max(e, toss), side="L")
    # 2026-11-27 v2：用鉗夾住方糖粒、伸直手遠離塊面（舊版攞到嘴邊似食）；切去水面就收起個鉗
    tg2 = C.make_tongs("tongs2", jaw=0.07)
    X.carry(ch, tg2, "L", 1, cwat - 1, offset=C.TONG_GRIP)
    X.carry(ch, cube, "L", 1, rel, offset=C.tong_tip())
    X.throw(ch, cube, rel, (SP.x, SP.y, SP.z + 0.06), max(6, land - rel), apex=0.7, hide_after=False)
    # 睇住佢著火（鏡外）→ 留意返：企直扮老師
    e2, lk = C.lean_over_rail(ch, e, cpt - e - 1, root_x=rx, deep=1.0,
                              follow=[(f, (1 if (f // 10) % 2 else -1)) for f in range(e + 14, cpt - 6, 10)])
    M.set_expression(ch, e + 2, "thinking", blend=3, question=0.0)
    M.set_expression(ch, ign + 2, "sparkle", blend=3)
    # P：企返直、篤起右手手指（扮老師），講『唔係』嗰陣搖手指兼搖頭
    up = dict(spine=(-4, 0, -4), head=(-6, 0, -6), reachR=(-0.4, -0.32, 0.52), poleR=(-0.9, 0.3, -0.5),
              armL=(0, 14, 0), foreL=(70, 0), handL=(0, 0, 0), max_stretch=1.5, squash=1.02)
    M.pose(ch, cpt + 3, interp="BACK", easing="EASE_OUT", **up)
    M.set_hand(ch, cpt + 2, "R", "point", blend=2)
    M.set_expression(ch, cpt + 1, "smug", blend=3)
    k2 = dict(up)
    k2.update(head=(-8, 0, -2), reachR=(-0.4, -0.33, 0.58))
    # 「留意返」：手指篤兩篤（加重語氣）
    for j, f in enumerate(range(cpt + 9, wag - 6, 6)):
        kj = dict(up)
        kj.update(reachR=(-0.4, -0.36, 0.58 if j % 2 == 0 else 0.5), head=(-10 if j % 2 == 0 else -4, 0, -6),
                  squash=1.04 if j % 2 == 0 else 1.0)
        M.pose(ch, f, **kj)
    M.pose(ch, wag - 4, **k2)
    t, k = wag - 2, 0
    while t < cfl2 - 6:
        d = 1 if k % 2 == 0 else -1
        kw = dict(up)
        kw.update(reachR=(-0.4 + 0.07 * d, -0.33, 0.54), head=(-6, 0, -6 + 12 * d), handR=(0, 0, 18 * d))
        M.pose(ch, t, **kw)
        t += 5
        k += 1
    M.set_expression(ch, wag, "deadpan", blend=2, eyes="closed", mouth="smirk", browL=(0.03, 10), browR=(0.03, 10))
    M.pose(ch, cfl2 - 3, **up)
    M.set_expression(ch, cfl2 - 4, "smug", blend=3, sparkles=1.0)
    M.set_hand(ch, cfl2 + 2, "R", "mitten", blend=2)
    # B2／D：返去伏低，越伏越近（手痕）
    e3, lk = C.lean_over_rail(ch, cfl2, pop - cfl2 - 1, root_x=rx, deep=1.15,
                              follow=[(f, (1 if (f // 10) % 2 else -1) * (1.0 if f < clean else 0.5))
                                      for f in range(cfl2 + 12, pop - 3, 10)])
    M.set_expression(ch, cfl2 + 6, "sparkle", blend=3)
    M.set_expression(ch, clean + 8, "mischievous", blend=3, look=(0, -0.02))
    # 卜！：定格、閃白；即刻面黑、眉焦、頭髮豎、冒煙
    S.hit(pop, hold=3, flash=0.28)     # 2026-11-27 v2：閃光收細（舊版近全白、字幕睇唔清）
    M.set_expression(ch, pop, "shock_O", blend=0, exclaim=0.0, sweat=0.0, blush=0.0)
    kp = dict(lk)
    kp.update(squash=0.82, hips_loc=(0, 0.12, -0.06), spine=(-6, 0, 0), head=(-18, 0, 0), hair_s=(1, 1, 1.4))
    M.pose(ch, pop + 1, **kp)
    C.soot_patches(ch, pop + 1, seed=3, n=6, alpha=0.6)
    C.singe_brows(ch, pop + 1)
    C.hair_spikes(ch, pop + 1, big=False)
    # 呆住：眨兩下眼（2026-11-27 v2：頭頂灰色煙波配件 smoke 關咗，似浮喺頭頂嘅灰波；冒煙靠 smoke_stream／smoke_wisps）
    M.pose(ch, pop + 6, spine=(-4, 0, 0), head=(-6, 0, 0), squash=1.0, armL=(0, 10, 0), armR=(0, 10, 0),
           foreL=(30, 0), foreR=(30, 0))
    M.set_hand(ch, pop + 6, "both", "mitten")
    M.set_expression(ch, pop + 5, "deadpan", blend=2, eyes="wide", mouth="flat", blush=0.0, smoke=0.0)
    for bf in (pop + 14, pop + 24):
        M.set_expression(ch, bf, "deadpan", blend=1, eyes="closed", mouth="flat", blush=0.0, smoke=0.0)
        M.set_expression(ch, bf + 3, "deadpan", blend=1, eyes="wide", mouth="flat", blush=0.0, smoke=0.0)
    M.pose(ch, clap - 2, spine=(-2, 0, 0), head=(-4, 0, 0), armL=(0, 10, 0), armR=(0, 10, 0), foreL=(30, 0),
           foreR=(30, 0))
    e3 = C.clap_dust(ch, clap)
    M.set_expression(ch, clap, "happy", blend=3, blush=0.0, sweat=1.0, smoke=0.0)
    M.set_expression(ch, cgh, "deadpan", blend=1, eyes="wide", mouth="O", mouth_size=0.9, blush=0.0, smoke=0.0)
    M.set_expression(ch, cgh + 9, "happy", blend=3, blush=0.0, sweat=1.0, smoke=0.0)
    finish_mascot(ch, F)
    mouth = mpath(ch, "head_c", cgh, cgh + 10, off=(0, 0, -0.1))
    C.puff_from(lambda f: mouth(f) + Vector((0, 0.35, 0)), cgh + 2, n=4, seed=29, size=0.07, rise=0.45, drift=(0, 0.4))
    hp = mpath(ch, "head_c", pop, F, off=(0, 0, 0.42))
    FX.smoke_stream(hp, pop + 3, F, every=5, life=28, rise=0.5, size=0.04, grow=2.0, drift=(0.05, 0.0), seed=27,
                    mat=FX.m_dark_smoke(), peak=0.7, h0=0.0)
    C.smoke_wisps(ch, pop + 3, min(F, pop + 80), seed=44)
    # 鈉：落水 → 熔 → 亂竄著火 → 游埋海堤下面 → 卜
    melt = land + 8
    p1 = dart_path(SP, melt + 3, radius=0.5, seed=21, seg=(4, 7), zf=zf, step=1.0)
    near = Vector((rx, 0.45, 0))
    path = two_stage_path(p1, near, clean - 30, pop - 6)
    ball = sodium_on_water("na2", path, land, melt, 0.055, cube_obj=cube, f_end=pop)
    M.key(ball, "scale", pop, [0, 0, 0], "CONSTANT")
    FX.explosion(SP, land, scale=0.12, seed=31, water_z=SP.z, n_drops=12, n_debris=0, n_smoke=0, crown=False,
                 flash=False, burst=False, light_energy=0, drop_speed=(1.5, 3.0), drop_size=(0.25, 0.4), ring_r=3)
    bp = lambda f: path(f) + Vector((0, 0, 0.03))      # noqa: E731
    FX.fizz(bp, melt, pop, every=1, spread=0.075, size=0.016, life=6, seed=22)
    FX.smoke_stream(bp, melt + 2, F, every=2, life=34, rise=0.8, size=0.03, grow=2.4, drift=(0.2, 0.05), seed=23,
                    peak=0.7, h0=0.05, f_fadeout=pop)
    FX.ripples(path, melt, pop, every=6, life=20, r0=0.06, r1=0.3, thick=0.004, seed=24, z=SP.z)
    FX.flame(lambda f: path(f) + Vector((0, 0, 0.05)), ign, pop, size=0.085, seed=25, light_energy=12)
    pp = path(pop)
    FX.explosion(pp, pop, scale=0.32, seed=26, water_z=pp.z, n_drops=16, n_debris=4, n_smoke=6, crown=True,
                 light_energy=180, ring_r=3.0, flash_max=0.12, burst_k=0.4, burst_len=7)
    FX.smoke_stream(lambda f: pp + (Vector((rx, ry + 0.35, 2.4)) - pp) * min(1.0, (f - pop) / 6), pop, pop + 8,
                    every=1, life=24, rise=0.3, size=0.12, grow=2.0, drift=(0, -0.2), seed=28, mat=FX.m_dark_smoke(),
                    peak=0.9, h0=0.0)
    # 海鷗喺欄杆側頭睇佢扮老師 → 卜一聲嚇到甩毛飛走；阿伯彈一彈
    gl = C.make_gull("gull", (-0.45, -0.25, 1.99), yaw=-160)
    C.gull_fold(gl, 1)
    C.gull_judge(gl, 6, pop)
    C.gull_fly(gl, [(pop + 1, (-0.45, -0.25, 1.99), -160), (pop + 12, (-1.6, 0.8, 3.0), 120),
                    (pop + 40, (-4.5, 3.0, 4.5), 130)])
    C.feathers((-0.45, -0.25, 2.12), pop + 2, n=8, seed=4)
    C.uncle_startle(u, pop + 2)
    C.uncle_head_keys(u, [(1, 0, 6), (cpt, 0, 6), (cpt + 6, 45, 0), (cfl2, 45, 0), (cfl2 + 6, 0, 6), (pop + 2, 0, 6),
                          (pop + 7, 70, 0), (F, 72, 0)])
    cam = CamRig(F=F)
    # A：中景，慢慢推近佢手上粒方糖
    # 2026-11-27 v2：實驗室提示延長到第 3 級——有 mascot 嘅機位畫面向下移少少（shift_y），佢個頭喺提示牌下面
    S2Y = 0.06
    cam.path([(1, (1.05, 2.55, 2.25), (0.25, -0.8, 2.05), 32), (cwat - 1, (0.7, 1.75, 2.3), (0.22, -0.75, 2.12), 34)],
             shift_y=0.1)
    # B：水面（落水、熔、著火、黃色火焰）跟住個火波
    cam.seg(cwat, ign - 1, (SP.x + 0.45, SP.y + 1.15, SP.z + 0.4), (SP.x, SP.y, SP.z + 0.07),
            (SP.x + 0.38, SP.y + 1.0, SP.z + 0.36), (SP.x, SP.y, SP.z + 0.07), lens=40, mascot=False, shift_y=SHIFT_Y)
    for f in range(ign, cpt - 1, 4):
        q = path(f)
        M.key(cam.tgt, "location", f, list(q + Vector((0, 0, 0.1))))
        M.key(cam.cam, "location", f, list(q + Vector((0.3 - 0.1 * (f - ign) / max(1, cpt - ign), 0.95, 0.34))))
    cam.segs.append((ign, cpt - 1, False))
    # P：由海望返佢（扮老師篤手指）
    cam.seg(cpt, cfl2 - 1, (0.95, 2.35, 2.05), (0.28, -0.9, 2.3), (0.72, 1.95, 2.12), (0.28, -0.9, 2.34), lens=33,
            shift_y=S2Y)
    # B2：火焰貼近（另一個角度）
    cam.seg(cfl2, clean - 1, (SP.x - 0.3, SP.y + 0.75, SP.z + 0.24), (SP.x, SP.y, SP.z + 0.08), lens=46, mascot=False,
            shift_y=SHIFT_Y)
    for f in range(cfl2, clean - 1, 4):
        q = path(f)
        fr = (f - cfl2) / max(1, clean - cfl2)
        M.key(cam.tgt, "location", f, list(q + Vector((0, 0, 0.09))))
        M.key(cam.cam, "location", f, list(q + Vector((-0.32 + 0.12 * fr, 0.78 - 0.1 * fr, 0.24))))
    # D：低角度由海面望上：火波游埋嚟、卜、佢塊面
    cam.seg(clean, pop + 9, (0.95, 3.3, 1.05), (0.3, -0.3, 1.6), (0.82, 3.1, 1.08), (0.3, -0.3, 1.63), lens=28,
            shift_y=S2Y)
    # 卜之後：拉後少少（舊版個頭頂到份量牌同安全提示）
    cam.seg(pop + 10, F, (0.8, 1.95, 2.42), (0.3, -0.9, 2.3), (0.58, 1.6, 2.42), (0.3, -0.9, 2.32), lens=31, shift_y=0.1)
    cam.shake_at(pop + 1, dur=12, amp=0.07, seed=6)
    C.impact_burst(pp + Vector((0, 0, 0.15)), pop, cam.cam, size=0.16, seed=2)
    C.hide_at(tg2, cwat)
    return dict(ch=ch, cam=cam, props=[cube, ball, tg2])


# ================================================================ 鏡頭 3：1 公斤（掟完吹口哨扮冇事 → 背後爆 → 吹飛 → 熏黑、眨眼、咳煙、草帽跌落頭）

def shot3(S):
    env = H.build()
    F = S.F
    zf = water_z_fn(env["water"])
    rx, ry = 0.4, -0.95
    ch = new_mascot((rx, ry, 1.0), 180)
    wear(ch, "singed")
    blk = FX.make_sodium("na3", size=0.17, kind="chunk", seed=8)
    u = make_uncle(2.6, -0.7)
    C.uncle_idle(u, 1, F)
    hv, cw, land, wh, boom, cc, blink, cgh, hat = (S.b(k) for k in ("heave", "cut_wide", "land", "whistle", "boom",
                                                                    "cut_close", "blink", "cough", "hat"))
    e, rel = X.action_heave_throw(ch, hv)
    X.carry_two(ch, blk, hv + 8, rel, offset=(0, -0.12, -0.06))
    SP = Vector((0.6, 4.6, 0))
    SP.z = zf(SP.x, SP.y)
    X.throw(ch, blk, rel, (SP.x, SP.y, SP.z + 0.12), max(8, land - rel), apex=1.1, spin=(0.25, 0.1, 0.2),
            hide_after=False)
    e = X.turn(ch, max(e, land - 4), 0.0, frames=8)
    e, wb = C.whistle_innocent(ch, e, boom - e)
    C.music_notes(ch, e - (boom - wh) + 4, boom)
    # 爆：定格＋閃白 → 吹飛 → 熏黑
    S.hit(boom, hold=3, flash=0.5)
    e, sit = C.blast_sit(ch, boom, direction=-1, distance=1.5)
    C.char_skin(boom + 1, dark=True, blend=1)
    C.soot_patches(ch, boom + 1, seed=9, n=9, alpha=0.92, heavy=True, name="sootH")
    C.coat_dirty(boom + 1, "#8F877C", blend=1)
    C.hair_spikes(ch, boom + 1, big=True, name="spkb")
    C.torn_hem(ch, boom + 1)
    M.set_expression(ch, boom + 16, "dizzy", blend=2, smoke=0.0, blush=0.0)
    C.dizzy_stars(ch, boom + 17, blink - 2)
    # 坐喺度：白眼眨兩眨 → 咳一啖煙 → 草帽由天跌落頭 → 望上
    W = dict(eyes="wide", eye_size=1.1, browL=(0.0, 0), browR=(0.0, 0), mouth="flat", mouth_size=0.7, blush=0.0,
             smoke=0.0)
    M.set_expression(ch, blink - 1, W, blend=1)
    for bf in (blink + 4, blink + 13):
        M.set_expression(ch, bf, dict(W, eyes="closed"), blend=1)
        M.set_expression(ch, bf + 3, W, blend=1)
    k2 = dict(sit)
    k2.update(head=(2, 0, 0), spine=(-6, 0, 0))
    M.pose(ch, blink, **k2)
    M.pose(ch, cgh, **k2)
    M.set_expression(ch, cgh, dict(W, mouth="O", mouth_size=1.0), blend=1)
    kc = dict(sit)
    kc.update(spine=(14, 0, 0), head=(16, 0, 0), squash=0.95, shL=(0, 0, 0.04), shR=(0, 0, 0.04))
    M.pose(ch, cgh + 4, **kc)
    M.pose(ch, cgh + 10, **k2)
    M.set_expression(ch, cgh + 9, W, blend=2)
    kh = dict(sit)
    kh.update(squash=0.93, head=(6, 0, 0))
    M.pose(ch, hat, **kh)
    M.pose(ch, hat + 4, **k2)
    M.set_expression(ch, hat + 6, dict(W, look=(0.0, 0.03)), blend=3)
    ku = dict(sit)
    ku.update(head=(-14, 0, 4))
    M.pose(ch, hat + 10, **ku)
    M.pose(ch, F, **ku)
    finish_mascot(ch, F)
    # 鈉：落水、熔、亂竄、著火 → 爆
    melt = land + 6
    path = dart_path(SP, melt + 2, radius=0.55, seed=31, seg=(3, 6), zf=zf, step=1.0)
    ball = sodium_on_water("na3", path, land, melt, 0.17, cube_obj=blk, f_end=boom)
    M.key(ball, "scale", boom, [0, 0, 0], "CONSTANT")
    FX.explosion(SP, land, scale=0.4, seed=41, water_z=SP.z, n_drops=16, n_debris=0, n_smoke=0, crown=True,
                 flash=False, burst=False, light_energy=0, ring_r=3)
    bp = lambda f: path(f) + Vector((0, 0, 0.08))      # noqa: E731
    FX.fizz(bp, melt, boom, every=1, spread=0.25, size=0.05, life=6, seed=32)
    FX.smoke_stream(bp, melt, F, every=2, life=40, rise=2.4, size=0.12, grow=2.6, drift=(0.3, 0.1), seed=33,
                    peak=0.8, h0=0.1, f_fadeout=boom)
    FX.ripples(path, melt, boom, every=5, life=18, r0=0.2, r1=0.9, thick=0.012, seed=34, z=SP.z)
    FX.flame(lambda f: path(f) + Vector((0, 0, 0.12)), land + 12, boom, size=0.26, seed=35, light_energy=80)
    pb = path(boom)
    FX.explosion(pb, boom, scale=1.7, seed=36, water_z=pb.z, n_drops=50, n_debris=14, n_smoke=14, light_energy=1600,
                 flash_max=1.0)
    C.jump_fish("fish3a", pb + Vector((0.4, 0, 0)), pb + Vector((2.2, -1.0, 0)), boom + 2, h=2.2, n=22, scale=0.8)
    C.jump_fish("fish3b", pb + Vector((-0.4, 0, 0)), pb + Vector((-2.4, -0.6, 0)), boom + 3, h=1.8, n=20, scale=0.6,
                col="#C9A66B")
    # 煙由佢頭頂一路冒
    # 2026-11-27 v2：頭頂煙升低啲、細啲、快啲散（舊版灰色一嚿嚿升到頂部份量牌，似碎石）
    hp = mpath(ch, "head_c", boom + 14, F, off=(0, 0, 0.5))
    FX.smoke_stream(hp, boom + 16, F, every=5, life=20, rise=0.25, size=0.035, grow=1.8, drift=(0.05, 0.0), seed=37,
                    mat=FX.m_dark_smoke(), peak=0.6, h0=0.0)
    C.smoke_wisps(ch, boom + 18, F, seed=46, heavy=True,
                  spots=((0.24, 0.24), (-0.28, 0.12), (0.32, -0.08), (-0.2, -0.22)))
    mouth = mpath(ch, "head_c", cgh, cgh + 10, off=(0, -0.35, -0.12))
    C.puff_from(mouth, cgh + 4, n=4, seed=38, size=0.08, rise=0.5, drift=(0.0, -0.5))
    # 阿伯：一見佢掟就抱櫈縮開；爆嗰下草帽飛走 → 飛過嚟跌落 mascot 個頭
    C.uncle_head_keys(u, [(1, 0, 6), (land - 2, 0, 6), (land + 4, 70, 0), (boom, 70, 0), (boom + 6, 0, 0)])
    C.uncle_scoot(u, land + 6, 1.2, dur=24)
    C.uncle_startle(u, boom + 1)
    u["hat"].scale = (1, 1, 1)
    M.key(u["hat"], "scale", boom, [1, 1, 1], "CONSTANT")
    M.key(u["hat"], "scale", boom + 1, [0, 0, 0], "CONSTANT")
    hat_obj = C.empty("hatfly")
    m_h = C.mat("straw", "#E3C46C", 0.9)
    C.cyl("hatfly_brim", 0.27, 0.018, m_h, hat_obj, seg=28)
    C.cyl("hatfly_crown", 0.12, 0.11, m_h, hat_obj, (0, 0, 0.05), r2=0.1, seg=20)
    C.cyl("hatfly_band", 0.122, 0.03, C.mat("hatband", "#B03A2E"), hat_obj, (0, 0, 0.015), seg=20)
    hp2 = mpath(ch, "head_c", hat - 2, F, off=(0, 0, 0.42))
    bpy.context.scene.frame_set(boom)
    h0 = Vector((3.8, -0.7, 2.4))
    M.key(hat_obj, "location", boom + 1, list(h0))
    M.key(hat_obj, "location", boom + 18, list(h0 + Vector((0.5, 0.3, 4.5))), "BEZIER", "EASE_OUT")
    tgt = hp2(hat)
    for k, f in enumerate(range(boom + 20, hat - 6, 4)):
        t = (f - boom - 20) / max(1, hat - 6 - boom - 20)
        p = (h0 + Vector((0.5, 0.3, 4.5))).lerp(tgt + Vector((0, 0, 1.2)), t)
        p.x += 0.5 * math.sin(k * 1.3) * (1 - t)
        M.key(hat_obj, "location", f, list(p))
        M.key(hat_obj, "rotation_euler", f, [math.radians(25 * math.sin(k * 1.1)), math.radians(18 * math.cos(k)), k * 0.6])
    for f in range(hat, F + 1, 2):
        M.key(hat_obj, "location", f, list(hp2(f)))
        M.key(hat_obj, "rotation_euler", f, [0, math.radians(-8), 0])
    M.key(hat_obj, "location", hat - 6, list(tgt + Vector((0, 0, 1.2))))
    M.key(hat_obj, "scale", hat, [1.25, 1.25, 0.7])
    M.key(hat_obj, "scale", hat + 4, [1, 1, 1], "BACK", "EASE_OUT")
    C.rock(env["ferry"], boom + 6, amp=9, dur=70)
    cam = CamRig(F=F)
    cam.path([(1, (2.0, 2.35, 2.5), (0.35, -0.75, 1.9), 30), (cw - 1, (1.7, 1.9, 2.45), (0.35, -0.65, 1.92), 30)],
             shift_y=0.09)      # 2026-11-27 v2：畫面向下移少少，實驗室提示唔遮佢個頭
    cam.seg(cw, cc - 1, (1.1, -4.9, 2.6), (0.3, 1.2, 2.0), (0.7, -4.4, 2.55), (0.25, 1.2, 2.05), lens=26,
            shift_y=SHIFT_Y)
    cam.shake_at(boom + 1, dur=18, amp=0.24, seed=3)
    C.impact_burst(pb + Vector((0, 0, 1.2)), boom, cam.cam, size=1.3, seed=3)
    xl = rx - 1.5
    # 2026-11-26 真聲版：鏡頭對高少少，等佢個頭（同跌落嚟嘅草帽）唔好俾頂部份量牌／安全提示遮住
    # 2026-11-27 v2：再拉後少少、廣角少少——頭髮尖唔好掂到右上安全提示／實驗室提示，煙唔好升入份量牌
    cam.seg(cc, F, (xl + 0.6, -4.1, 2.2), (xl, -0.95, 2.02), (xl + 0.25, -3.65, 2.2), (xl, -0.95, 2.06), lens=30,
            shift_y=0.0)
    return dict(ch=ch, cam=cam, props=[blk, ball, hat_obj])


# ================================================================ 鏡頭 4：1 噸（繃帶頭盔、沙包、大紅掣；水柱；魚同鞋跌落頭盔；真事插畫；噴水）

def shot4(S):
    import vignette as VG
    env = H.build(gap=(-3.5, 3.6), wide=True)
    F = S.F
    zf = water_z_fn(env["water"])
    pk, pr, cwd, tip, land, colf, cu, cb, spl, fsh, sho, s_in, s_out, sp = (S.b(k) for k in (
        "peek", "press", "cut_wide", "tip", "land", "column", "cut_up", "cut_back", "splash", "fish", "shoe",
        "story_in", "story_out", "spit"))
    ccow, cwd2, wrg = S.b("cut_cower"), S.b("cut_wide2"), S.b("wring")
    truck, hinge = H.make_truck("truck", loc=(-2.0, -2.65, 1.0))
    SP = Vector((-2.0, 2.4, 0))
    SP.z = zf(SP.x, SP.y)
    blk = FX.make_sodium("na4", size=0.85, kind="cube")
    slot = H.empty("na4_slot", parent=H.bpy.data.objects["truck_bed"])
    slot.location = (0, -1.6, 0.18 + 0.85)
    t_up = tip + 26
    M.key(hinge, "rotation_euler", tip, [0, 0, 0], "BEZIER", "EASE_IN_OUT")
    M.key(hinge, "rotation_euler", t_up, [-math.radians(48), 0, 0])
    f_off = max(t_up + 2, land - 12)
    M.key(slot, "location", tip + 12, [0, -1.6, 1.03], "BEZIER", "EASE_IN")
    M.key(slot, "location", f_off, [0, 1.15, 1.03])
    M.key(hinge, "rotation_euler", F, [-math.radians(48), 0, 0])
    M._update_all()
    sc = bpy.context.scene
    for f in list(range(1, f_off + 1)):
        sc.frame_set(f)
        m = slot.matrix_world
        FX.loc_key(blk, f, m.to_translation())
        M.key(blk, "rotation_euler", f, list(m.to_euler()))
    P = slot.matrix_world.to_translation()
    E = Vector(slot.matrix_world.to_euler())
    T = SP + Vector((0, 0, 0.4))
    n = land - f_off
    for k in range(1, n + 1):
        t = k / n
        p = P.lerp(T, t)
        p.z = P.z + (T.z - P.z) * t * t
        FX.loc_key(blk, f_off + k, p)
        M.key(blk, "rotation_euler", f_off + k, list(E + Vector((-0.06 * k, 0.0, 0.0))))
    FX.loc_key(blk, land + 8, SP + Vector((0, 0, -1.6)))
    FX.scale_key(blk, land + 8, 0.85, "CONSTANT")
    FX.scale_key(blk, land + 9, 0, "CONSTANT")
    FX.explosion(SP, land, scale=1.3, seed=51, water_z=SP.z, n_drops=40, n_debris=0, n_smoke=0, crown=True,
                 flash=False, burst=False, light_energy=0, drop_size=(0.15, 0.32), ring_r=4)
    S.hit(colf, hold=2, flash=0.5)
    FX.explosion(SP + Vector((0, 0, 0.5)), colf, scale=2.2, seed=52, water_z=SP.z, n_drops=60, n_debris=16,
                 n_smoke=10, crown=True, light_energy=500, smoke_mat=FX.m_steam(), ring_r=6, flash=False, burst=False)
    FX.explosion(SP + Vector((0, 0, 0.3)), colf, scale=0.55, seed=55, water_z=SP.z, n_drops=0, n_debris=0,
                 n_smoke=0, crown=False, ring=False, light_energy=0, flash_max=0.6)
    FX.water_column(SP, colf + 2, height=42.0, radius=3.4, rise=22, hold=44, fall=40, seed=53)
    FX.steam_cloud(SP, colf + 4, height=46.0, size=11.0, n=36, life=210, seed=54, f_end=cb - 1)
    # mascot：沙包後面、繃帶＋頭盔、遙控
    mx, my = 2.0, -2.2
    ch = new_mascot((mx, my, 1.0), 180)
    wear(ch, "helmet")
    bags = C.make_sandbags("bags", (mx, my + 0.62, 1.0), n=4, rows=4)
    remote, btn = C.make_remote("remote")
    e, up = C.peek_over(ch, pk, pr - pk)
    e, hitf = C.press_button(ch, pr)
    M.key(btn, "location", hitf - 1, [0, -0.035, 0.03])
    M.key(btn, "location", hitf, [0, -0.02, 0.03])
    M.key(btn, "location", hitf + 8, [0, -0.035, 0.03])
    e, cw_kw = C.cower(ch, e, cb - e - 2)
    # 返嚟：企起身望上 → 下巴跌 → 水淋 → 魚跌落頭盔 → 鞋撻中 → 呆
    M.set_expression(ch, cb - 2, "shock_O", blend=2, sweat=0.0, blush=0.0)
    e2, lu = X.action_look_up(ch, cb - 2, spl - cb + 2, turn=-10, pitch=-34)
    C.mouth_stretch(ch, cb + 2, spl + 2)
    sq = dict(lu)
    sq.update(squash=0.72, hips_loc=(0, 0, -0.1), head=(6, 0, 0))
    M.pose(ch, spl + 1, **sq)
    M.set_expression(ch, spl + 1, "deadpan", blend=1, eyes="closed", mouth="wavy", blush=0.0)
    M.pose(ch, spl + 6, squash=1.06, head=(0, 0, 0), armL=(0, 20, 0), armR=(0, 20, 0), foreL=(20, 0), foreR=(20, 0))
    M.pose(ch, spl + 10)
    M.set_expression(ch, spl + 8, "deadpan", blend=2, eyes="half", blush=0.0)
    M.pose(ch, fsh, squash=0.9, head=(10, 0, 0))
    M.set_expression(ch, fsh, "dizzy", blend=1, blush=0.0)
    M.pose(ch, fsh + 5, squash=1.0, head=(-4, 0, 0))
    # 魚撻中頭盔：暈陀陀（成個人打圈搖）
    for k, f in enumerate(range(fsh + 9, sho - 5, 6)):
        M.pose(ch, f, spine=(4 * math.sin(k * 1.5), 6 * math.cos(k * 1.5), 0),
               head=(5 * math.sin(k * 1.5 + 1), 10 * math.cos(k * 1.5 + 1), 6 * math.sin(k * 0.9)),
               hips_loc=(0.025 * math.cos(k * 1.5), 0.015 * math.sin(k * 1.5), -0.01), armL=(5, 22, 0),
               armR=(5, 22, 0), foreL=(30, 0), foreR=(30, 0))
    M.pose(ch, sho - 1, head=(-4, 0, 6))
    M.pose(ch, sho + 1, squash=0.86, head=(14, 0, -10), spine=(6, 0, 0))
    M.set_expression(ch, sho + 1, "shock_O", blend=1, exclaim=0.0, sweat=0.0, blush=0.0)
    M.pose(ch, sho + 6, squash=1.0, head=(0, 0, 0))
    M.set_expression(ch, sho + 6, "deadpan", blend=3, eyes="half", sweat=1.0, blush=0.0)
    # 2026-11-26 真聲版：「但類似嘅事情真係發生過」→ 好似狗仔咁大力甩頭甩走啲水（擰衫嘅手會俾沙包遮，所以改甩頭）
    if s_in - wrg > 16:
        M.set_expression(ch, wrg, "deadpan", blend=1, eyes="closed", mouth="wavy", blush=0.0, sweat=1.0)
        t, k = wrg + 2, 0
        while t + 3 < s_in - 4:
            d = 1 if k % 2 == 0 else -1
            M.pose(ch, t, head=(2, 0, 30 * d), neck=(0, 0, 10 * d), spine=(2, 0, -6 * d), squash=0.98,
                   shL=(0, 0, 0.03), shR=(0, 0, 0.03), armL=(0, 16, 0), armR=(0, 16, 0), foreL=(30, 0), foreR=(30, 0),
                   hips_loc=(0.015 * d, 0, -0.01))
            t += 3
            k += 1
        M.set_expression(ch, s_in - 6, "deadpan", blend=2, eyes="half", blush=0.0, sweat=1.0)
    M.pose(ch, s_in - 1)
    M.pose(ch, s_out + 1)
    M.set_expression(ch, s_out + 1, "deadpan", blend=2, eyes="half", sweat=1.0, blush=0.0)
    M.pose(ch, sp, head=(-6, 0, 0), spine=(-4, 0, 0), squash=1.05)
    M.set_expression(ch, sp, "deadpan", blend=1, eyes="closed", mouth="O", mouth_size=0.8, blush=0.0)
    M.pose(ch, sp + 4, head=(10, 0, 0), spine=(8, 0, 0), squash=0.95)
    M.set_expression(ch, sp + 10, "deadpan", blend=2, eyes="half", sweat=1.0, blush=0.0)
    M.pose(ch, F, head=(2, 0, 0))
    X.carry(ch, remote, "L", 1, F + 2, offset=(0, -0.04, -0.12))
    C.coat_dirty(spl + 1, "#B7C3C9", blend=1, back="#CFC8BC")
    finish_mascot(ch, F)
    # 跌落嚟嘅嘢
    top = mpath(ch, "head_c", spl - 12, F, off=(0, 0.0, 0.58))
    C.water_dump(Vector((mx, my, 1.0)), spl, seed=11, h=6.0)
    C.rain_debris(Vector((mx - 1.0, my + 1.0, 1.0)), spl - 8, s_in, n=40, seed=13, r=2.6)
    fish = C.make_fish("fish4", 1.4)
    C.fall_onto(fish, top, fsh - 16, fsh, h=7.0, spin=(0.15, 0.05, 0.35),
                stick=(lambda f: top(f) + Vector((0, 0, 0.06)), (0, 0, 0.25)), f_end=F)
    shoe = C.make_shoe("shoe4")
    C.fall_onto(shoe, top, sho - 14, sho, h=6.0, spin=(0.3, 0.2, 0.2), bounce=((mx + 0.7, my - 0.4, 1.04), 12))
    C.dizzy_stars(ch, fsh + 1, fsh + 30, n=3, z=0.75)
    if s_in - wrg > 16:
        C.wet_drips(ch, wrg + 2, s_in, seed=17, every=2)       # 甩頭：多啲水滴
        C.spit_water(mpath(ch, "head_c", wrg, s_in, off=(0.0, 0.0, 0.3)), wrg + 4, n=14, seed=19, dirv=(1.0, 0.0))
        C.spit_water(mpath(ch, "head_c", wrg, s_in, off=(0.0, 0.0, 0.3)), wrg + 8, n=14, seed=23, dirv=(-1.0, 0.0))
    C.wet_drips(ch, spl + 6, F, seed=5, every=4)
    mouth = mpath(ch, "head_c", sp, sp + 10, off=(0, -0.38, -0.15))
    C.spit_water(mouth, sp + 3, n=16, seed=9, dirv=(0.0, 1.0))
    # 阿伯遠遠戴埋頭盔；海鷗企喺燈柱
    u = make_uncle(6.2, -0.7, look="helmet")
    C.uncle_idle(u, 1, F)
    C.uncle_head_keys(u, [(1, -40, 0), (colf, -40, 0), (colf + 4, -20, -20), (F, -25, -15)])
    C.rock(env["ferry"], colf + 10, amp=12, dur=120)
    cam = CamRig(F=F)
    # 近鏡：沙包後面探頭、撳掣
    cam.path([(1, (mx + 0.55, my + 2.6, 2.0), (mx, my, 2.0), 32), (cwd - 1, (mx + 0.3, my + 2.25, 2.05), (mx, my, 1.95), 34)])
    # 闊鏡：泥頭車（比私家車輕少少）升斗
    cam.seg(cwd, ccow - 1, (6.2, -8.6, 3.5), (-0.8, -0.4, 2.3), (5.9, -8.2, 3.6), (-0.85, -0.25, 2.5), lens=24)
    # 2026-11-26 真聲版：切返佢沙包後面縮埋震（hydrogen 會好多）
    cam.seg(ccow, cwd2 - 1, (mx + 1.05, my + 3.0, 2.05), (mx, my, 1.8), (mx + 0.8, my + 2.7, 2.0), (mx, my, 1.82),
            lens=32)
    # 第二個闊鏡（由海上望返岸）：鈉塊滑落、落水、水柱
    cam.seg(cwd2, cu - 1, (5.5, 10.5, 4.6), (-1.2, -0.6, 1.9), (4.8, 9.6, 4.9), (-1.4, -0.2, 2.4), lens=24)
    cam.seg(cu, cb - 1, (8.0, -28.0, 24.0), (-2.0, 14.0, 27.0), (8.8, -29.5, 25.0), (-2.0, 14.0, 30.0), lens=18,
            mascot=False)
    cam.shake_at(colf + 2, dur=20, amp=0.15, seed=4)
    C.impact_burst(SP + Vector((0, 0, 2.5)), colf, cam.cam, size=2.6, seed=4, col="#E8F6FF")
    cam.seg(cb, s_in - 1, (mx - 0.9, my + 3.5, 2.8), (mx, my, 2.45), (mx - 0.45, my + 3.0, 2.75), (mx, my, 2.4), lens=30)
    cam.shake_at(fsh, dur=6, amp=0.03, seed=8)
    cam.shake_at(sho, dur=6, amp=0.03, seed=9)
    cam.seg(s_out, F, (mx + 0.4, my + 2.8, 2.8), (mx, my, 2.4), (mx + 0.15, my + 2.4, 2.75), (mx, my, 2.4), lens=34)
    cam.segs.append((s_in, s_out - 1, False))
    VG.build(s_in, s_out, cam.cam)
    return dict(ch=ch, cam=cam, props=[blk, fish, shoe, remote])


# ================================================================ 鏡頭 5：維港有冇事（2026-11-26 v4 重做：期待 → 航拍見到嗰片好細好快散 → 維港當佢冇到過，攤手望鏡頭）
#   A 近鏡（0–2.3s）：伏欄杆、搓手、星星眼等大事發生（頭盔頂條魚連戲）
#   B 航拍（2.3–5.3s）：先喺落鈉位正上面見到淡粉紅一小片＋少少蒸氣，再急拉高見到成個維港——嗰片細到幾乎睇唔到、幾秒散走
#   C 近鏡反應（5.3–9.0s）：海面平靜、鴨仔悠閒飄過；落鈉位仲有一小撮蒸氣，一條紅卜卜「浸完熱水浴」嘅魚彈出嚟、
#     暈熱、翻身游走（冇受傷）；mascot 期待 → 洩氣 → 指住個位 → 轉身望鏡頭攤手（「就係咁？」）

def shot5(S):
    env = H.build(wide=True)
    F = S.F
    zf = water_z_fn(env["water"])
    rise, pk, pull, pf, aer, pg = (S.b(k) for k in ("rise", "pink", "pull", "pink_full", "aerial", "pink_gone"))
    lean, cb, dfl, fsh, pnt, fdv, trn, shr, blk = (S.b(k) for k in ("lean", "cut_back", "deflate", "fish", "point",
                                                                  "fish_dive", "turn", "shrug", "blink"))
    mx, my = 0.3, -0.8
    SPOT = Vector((mx - 0.4, 9.0, 0))
    SPOT.z = zf(SPOT.x, SPOT.y)
    ch = new_mascot((mx, my, 1.0), 180)
    wear(ch, "helmet_wet")
    # ---- A：搓手、踮腳、星星眼 → 揸住欄杆探前望出海（頭擡起，見到塊面）
    M.set_expression(ch, 1, "sparkle", blend=1)
    e, rb = C.rub_hands(ch, 1, lean - 1, lean=8)
    M.set_hand(ch, lean + 2, "both", "open", blend=2)
    tg = {"L": (mx - 0.22, -0.25, 1.97), "R": (mx + 0.22, -0.25, 1.97)}
    rail = X.pose_reach_world(ch, lean + 7, tg, spine=(14, 0, 0), head=(-12, 0, 0), neck=(-4, 0, 0),
                              hips_loc=(0, 0.06, 0.0))
    k = 0
    for f in range(lean + 13, rise + 20, 6):
        d = 1 if k % 2 else -1
        kw = dict(rail)
        kw.update(head=(-12 + 3 * (k % 2), 0, d * 12), spine=(14, 0, d * 4),
                  hips_loc=(0, 0.06, 0.025 if k % 2 else 0.0), squash=1.02 if k % 2 else 0.99)
        M.pose(ch, f, **kw)
        k += 1
    M.set_expression(ch, lean + 4, "happy", blend=3, sparkles=1.0, blush=0.6, look=(0.0, 0.015))
    # ---- C：背住鏡頭仲望住個海（連戲）→ 洩氣轉身面向鏡頭 → 背後條魚彈出 → 擰頭望、手指指後面 → 望返鏡頭攤手
    YAW_C = 28.0
    M.pose(ch, cb, **rail)
    M.set_expression(ch, cb, "happy", blend=1, sparkles=1.0, blush=0.6)
    kq = dict(rail)
    kq["head"] = (-8, 0, -10)
    M.pose(ch, dfl - 2, **kq)
    M.set_hand(ch, dfl, "both", "mitten", blend=2)
    e = X.turn(ch, dfl, YAW_C, frames=8)
    M.set_expression(ch, dfl + 3, "meh", blend=4, sweat=0.0, blush=0.0)
    sag = dict(spine=(6, 0, 0), head=(8, -8, -8), shL=(0, 0, -0.045), shR=(0, 0, -0.045), armL=(0, 6, 0),
               armR=(0, 6, 0), foreL=(10, 0), foreR=(10, 0), squash=0.95, hips_loc=(0, 0, -0.025))
    M.pose(ch, e + 2, interp="BEZIER", **sag)
    M.pose(ch, fsh + 2, **sag)
    # 背後條魚彈出（聽到聲）→ 擰頭望後面（左膊）
    back = dict(sag)
    back.update(head=(-4, -6, 78), neck=(0, 0, 22), spine=(0, 0, 26), squash=1.04, shL=(0, 0, 0.02),
                shR=(0, 0, 0.02))
    M.pose(ch, fsh + 6, interp="BACK", easing="EASE_OUT", **back)
    M.set_expression(ch, fsh + 4, "surprised", blend=1, exclaim=1.0, look=(0.025, 0.0))
    # 手指指後面
    M.set_hand(ch, pnt + 4, "L", "point", blend=2)
    pt = dict(back)
    pt.update(reachL=(0.36, 0.12, 0.34), poleL=(0.9, -0.2, -0.2), max_stretch=1.4)
    M.pose(ch, pnt + 8, interp="BACK", easing="EASE_OUT", **pt)
    pt2 = dict(pt)
    pt2.update(reachL=(0.38, 0.18, 0.38))
    M.pose(ch, pnt + 12, **pt2)
    M.pose(ch, pnt + 15, **pt)
    # 望返鏡頭（手仲指住後面）：「你睇到嗎？」
    ptc = dict(pt)
    ptc.update(head=(0, 4, 6), neck=(0, 0, 4), spine=(0, 0, 10))
    M.pose(ch, pnt + 22, **ptc)
    M.set_expression(ch, pnt + 21, "confused", blend=3, question=0.0, look=(0.0, 0.0))
    M.pose(ch, trn, **ptc)
    M.set_hand(ch, trn + 2, "L", "mitten", blend=2)
    M.set_expression(ch, trn + 2, "deadpan", blend=3, eyes="half", mouth="flat", blush=0.0)
    e = M.action_shrug(ch, max(trn + 4, shr), expr=False)
    M.set_expression(ch, shr + 6, "deadpan", blend=2, eyes="half", mouth="flat", browL=(0.03, 10),
                     browR=(0.03, 10), blush=0.0)
    M.set_expression(ch, blk, "deadpan", blend=1, eyes="closed", mouth="flat", blush=0.0)
    M.set_expression(ch, blk + 3, "deadpan", blend=1, eyes="half", mouth="flat", browL=(0.03, 10), browR=(0.03, 10),
                     blush=0.0)
    if F - e > 2:
        M.pose(ch, F, spine=(0, 0, 0), head=(2, 8, 6), shL=(0, 0, 0.02), shR=(0, 0, 0.02))
    fish = C.make_fish("fish5", 1.4)
    finish_mascot(ch, F)
    top = mpath(ch, "head_c", 1, F, off=(0, 0.0, 0.63))
    for f in range(1, F + 1, 2):
        M.key(fish, "location", f, list(top(f)))
        flop = 0.25 * math.sin(f * 0.35) * (1 if f < 60 else 0.3)
        if blk - 4 <= f <= blk + 10:      # 收尾：條魚撻一撻尾（補刀）
            flop = 0.5 * math.sin((f - blk) * 1.2)
        M.key(fish, "rotation_euler", f, [flop, 0, 0.4])
    C.wet_drips(ch, 1, lean + 10, seed=6, every=3)
    # ---- 落鈉位：淡粉紅一小片（只係示意鹼性）好快散走；一小撮蒸氣（又熱）；水圈
    # 2026-11-27 v2：粉紅一出現就開始散、唔脹大，約 1.7 秒散晒（化學上只係示意）
    pgone = min(pk + 40, cb - 2)
    FX.pink_patch((SPOT.x, SPOT.y), pk, pk + 1, pgone, r0=1.5, peak=0.7, z=SPOT.z + 0.1, quick=True)
    st = lambda f: SPOT + Vector((0, 0, 0.05))      # noqa: E731
    FX.smoke_stream(st, pk - 6, aer + 6, every=3, life=30, rise=2.4, size=0.45, grow=1.8, drift=(0.15, 0.1), seed=57,
                    mat=FX.m_steam(), peak=0.7, h0=0.0)
    # 近鏡「呢度：又鹼又熱」：落鈉位要睇得出——明顯蒸氣＋一小撮淡粉紅殘留＋一圈圈水紋
    hot_end = cb + int(round(2.9 * FPS))
    FX.pink_patch((SPOT.x, SPOT.y), cb - 2, cb - 1, hot_end, r0=0.42, z=SPOT.z + 0.06, quick=True, alpha=0.55,
                  name="pink_left")
    FX.smoke_stream(st, cb - 12, F, every=2, life=36, rise=1.5, size=0.24, grow=2.0, drift=(0.08, 0.02), seed=58,
                    mat=FX.m_steam(), peak=0.85, h0=0.0)
    FX.ripples(st, pk - 4, cb - 10, every=14, life=40, r0=0.3, r1=2.2, thick=0.03, seed=56, z=SPOT.z + 0.02)
    FX.ripples(st, cb - 10, F, every=9, life=36, r0=0.2, r1=1.3, thick=0.028, seed=59, z=SPOT.z + 0.02)
    # 2026-11-27 v2：魚改正常顏色：彈出水、嫌熱震兩震（頭頂一滴汗）、即刻游走（舊版紅色打側圈圈眼似煮熟）
    C.hop_fish("hopfish", SPOT + Vector((0.25, -0.4, 0)), fsh, fdv, water_z=0.0, scale=2.9, away=(0.5, 1.0))
    # 鴨仔悠閒飄過（C 段背景）
    duck = C.make_duck("duck", (mx - 4.2, 8.2, SPOT.z), yaw=0, scale=1.7)
    C.duck_drift(duck, (mx - 4.2, 8.2, 0), (mx - 0.6, 7.6, 0), cb - 8, F, water_z=SPOT.z)
    # 航拍嘅大場面：小輪慢慢過海
    ferry = env["ferry"]
    M.key(ferry, "location", 1, [-16, 24, 0])
    M.key(ferry, "location", F, [-7, 27, 0])
    C.bob(ferry, 1, F, amp=0.1, per=50, seed=3)
    # ---- 機位
    cam = CamRig(F=F)
    # A：喺海嗰邊望返佢（見到塊面）
    cam.seg(1, rise - 1, (mx + 1.0, 1.8, 2.05), (mx - 0.05, my, 2.42), (mx + 0.85, 1.55, 2.07), (mx - 0.05, my, 2.42),
            lens=32)
    # B：落鈉位正上面 → 急拉高見成個維港
    cam.path([(rise, SPOT + Vector((0.4, -3.2, 8.5)), SPOT + Vector((0, 0.3, 0)), 30),
              (pull, SPOT + Vector((0.3, -3.6, 9.5)), SPOT + Vector((0, 0.3, 0)), 30),
              (aer, SPOT + Vector((1.5, -6.5, 34.0)), SPOT + Vector((0.5, 14.0, 0.0)), 20),
              (cb - 1, SPOT + Vector((-2.4, -5.5, 33.0)), SPOT + Vector((-1.2, 14.0, 0.0)), 21)], mascot=False)
    # C：佢右後面、高少少：前景佢、背景海面同落鈉位；尾段轉身望鏡頭時推近
    # 2026-11-27 v2：「呢度」標籤出嘅 2.5 秒內鏡頭近乎唔郁（標籤三角要一直指住落鈉位），之後先推近
    ce = min(F - 12, cb + int(round(2.85 * FPS)))
    cam.seg(cb, ce - 1, (mx + 1.6, -3.6, 3.0), (mx - 0.6, 1.9, 1.75), (mx + 1.56, -3.53, 2.995),
            (mx - 0.6, 1.9, 1.755), lens=29)
    cam.seg(ce, F, (mx + 1.56, -3.53, 2.995), (mx - 0.6, 1.9, 1.755), (mx + 1.25, -3.05, 2.9), (mx - 0.7, 1.4, 1.95),
            lens=29, lens1=31)
    return dict(ch=ch, cam=cam, props=[fish])


# ================================================================ 鏡頭 6：要幾多（撳計數機頭頂冒煙 → 巨型貨船 → 下巴跌、計數機跌落地 → 掩面）

def shot6(S):
    env = H.build()
    F = S.F
    cl, lu, cw, cj, jaw, cpv, cm, rc = (S.b(k) for k in ("cut_low", "look_up", "cut_wide", "cut_jaw", "jaw", "cut_pov",
                                                        "cut_mid", "recalc"))
    ship = H.make_cargo_ship("cargo")
    pile = FX.make_sodium_cube_pile("pile", base_n=11, cube=2.0, height_layers=10, seed=6)
    pile.parent = ship
    pile.location = (4, 0, 4.2)
    # 2026-11-26 真聲版：「三、二、一，開估啦」講完先揭曉 → 揭曉前貨船喺鏡外好遠（低角度鏡頭睇唔到），切闊鏡嗰格先入鏡
    M.key(ship, "location", 1, [140, 27, 0], "CONSTANT")
    M.key(ship, "location", cw - 1, [140, 27, 0], "CONSTANT")
    M.key(ship, "location", cw, [48, 27, 0])
    M.key(ship, "location", F, [-2, 27, 0], "BEZIER", "EASE_OUT")
    C.rock(ship, cw, amp=1.2, dur=F - cw - 4, axis=0)
    ferry = env["ferry"]
    M.key(ferry, "location", 1, [-9, 15, 0])
    M.key(ferry, "location", F, [-4, 16, 0])
    C.bob(ferry, 1, F, amp=0.12, per=45, seed=4)
    C.bob(ship, 1, F, amp=0.15, per=70, seed=5)
    C.rock(ferry, cw + 20, amp=10, dur=F - cw - 30)
    mx, my = -1.4, -1.8
    ch = new_mascot((mx, my, 1.0), 0)
    wear(ch, "helmet")
    calc, scr = C.make_calculator("calc")
    e, cb = C.calc_tap(ch, 1, lu - 1, frantic=1.0)
    M.set_expression(ch, 34, "sweat", blend=3, smoke=0.0)     # 2026-11-27 v2：唔要頭頂灰色煙波（似頭盔頂浮咗粒灰球）
    M.set_expression(ch, lu, "surprised", blend=2, exclaim=1.0, smoke=0.0)
    e, up = X.action_look_up(ch, lu + 2, jaw - lu - 2, turn=18, pitch=-24)
    # 三、二、一：每數一下點一下頭（緊張等開估）
    for k in range(3):
        f = cl + 4 + int(round(k * 0.36 * FPS))
        if f + 5 < cw:
            nd = dict(up)
            nd.update(head=(up["head"][0] + 14, 0, up["head"][2]), squash=0.97)
            M.pose(ch, f, **nd)
            M.pose(ch, f + 5, **up)
            M.set_expression(ch, f, "worried", blend=1, eyes="closed")
            M.set_expression(ch, f + 5, "surprised", blend=1, exclaim=0.0)
    # 數完：緊張到震（等開估）
    t0 = cl + 4 + int(round(2 * 0.36 * FPS)) + 8
    for k, f in enumerate(range(t0, cw - 1, 3)):
        sh_ = dict(up)
        d = 1 if k % 2 == 0 else -1
        sh_.update(hips_loc=(d * 0.012, 0.04, -0.03), head=(up["head"][0] - 2, 0, up["head"][2] + 3 * d),
                   squash=0.97 + 0.015 * d, shL=(0, 0, 0.04), shR=(0, 0, 0.04))
        M.pose(ch, f, interp="LINEAR", **sh_)
    # 2026-11-27 v2：卡通驚訝重做（舊版嘴拉成紅色垂直三角、手 T-pose 似模型爛咗）：
    #   O 嘴（橢圓、拉長少少）＋ 下巴（頭下半）拉長 ＋ 眼瞪到最大 ＋ 雙手抱住兩邊面、手震
    M.set_expression(ch, jaw, "shock_O", blend=1, sweat=1.0, eye_size=1.6, mouth_size=0.3, smoke=0.0,
                     browL=(0.07, 12), browR=(0.07, 12), look=(0.0, 0.03))
    C.scream_mouth(ch, jaw, cpv + 30)
    M.set_expression(ch, cpv + 29, "shock_O", blend=2, sweat=1.0, eye_size=1.3, smoke=0.0)
    C.head_stretch(ch, jaw, cpv + 30, s=(0.95, 0.95, 1.13))
    jk = {k_: v_ for k_, v_ in up.items() if not k_.startswith(("arm", "fore"))}
    jk.update(squash=1.06, head=(-6, 0, 6), neck=(-3, 0, 2), reachL=(0.33, -0.16, 0.58), reachR=(-0.33, -0.16, 0.58),
              poleL=(0.9, 0.1, -0.4), poleR=(-0.9, 0.1, -0.4), max_stretch=1.5)
    M.pose(ch, jaw + 4, interp="BACK", easing="EASE_OUT", **jk)
    M.set_hand(ch, jaw + 2, "both", "open", blend=1)
    for k, f in enumerate(range(jaw + 8, cm - 4, 2)):
        j2 = dict(jk)
        d = 1 if k % 2 else -1
        j2.update(head=(jk["head"][0] + d * 1.5, 0, jk["head"][2] + d * 2), squash=1.06 + 0.012 * d,
                  hips_loc=(d * 0.008, 0.04, -0.02), reachL=(0.33, -0.16 + 0.015 * d, 0.58 + 0.012 * d),
                  reachR=(-0.33, -0.16 - 0.015 * d, 0.58 - 0.012 * d))
        M.pose(ch, f, interp="LINEAR", **j2)
    M.pose(ch, cm - 2, **jk)
    e = M.action_facepalm(ch, rc)
    M.set_expression(ch, rc + 12, "deadpan", blend=2, eyes="closed", mouth="wavy", sweat=1.0, smoke=0.0)
    if F - e > 24:
        e = M.action_shake_head(ch, e, times=3)
    if F - e > 2:
        X.idle_fill(ch, e, F)
    X.carry_two(ch, calc, 1, jaw + 1, offset=(0, -0.05, 0.02))
    calc_floor = (mx + 0.35, my - 0.35, 1.02)
    X.throw(ch, calc, jaw + 1, calc_floor, 12, apex=0.25, spin=(0.4, 0.1, 0.3), hide_after=False)
    finish_mascot(ch, F)
    M.key(calc, "location", jaw + 13, list(calc_floor))
    M.key(calc, "location", jaw + 18, [calc_floor[0] + 0.12, calc_floor[1] - 0.05, calc_floor[2] + 0.12], "BEZIER",
          "EASE_OUT")
    M.key(calc, "location", jaw + 23, [calc_floor[0] + 0.18, calc_floor[1] - 0.08, calc_floor[2]])
    M.key(calc, "rotation_euler", jaw + 23, [math.radians(-90), 0, math.radians(30)])
    M.key(calc, "rotation_euler", F, [math.radians(-90), 0, math.radians(30)])
    # 阿伯執櫈走人
    u = make_uncle(3.4, -0.75)
    C.uncle_idle(u, 1, F)
    C.uncle_head_keys(u, [(1, 0, 0), (cw, 0, -10), (cw + 8, 10, -25), (cm, 0, -20)])
    C.uncle_scoot(u, cm + 4, 2.5, dur=36, hop=0.1)
    cam = CamRig(F=F)
    cam.seg(1, cl - 1, (mx + 0.6, my - 3.0, 1.95), (mx, my, 2.2), (mx + 0.3, my - 2.65, 1.95), (mx, my, 2.2), lens=34)
    cam.seg(cl, cw - 1, (-4.0, -5.0, 1.2), (17.9, 15.5, 8.6), (-3.8, -4.8, 1.2), (17.9, 15.5, 9.4), lens=20)
    cam.seg(cw, cj - 1, (-24.0, -16.0, 17.0), (12.0, 22.0, 6.0), (-26.0, -18.0, 18.0), (8.0, 22.0, 6.0), lens=24,
            mascot=False)
    cam.seg(cj, cpv - 1, (mx + 0.4, my - 3.4, 2.45), (mx, my, 2.35), (mx + 0.15, my - 2.9, 2.4), (mx, my, 2.4), lens=32)
    cam.shake_at(jaw + 1, dur=8, amp=0.04, seed=6)
    cam.seg(cpv, cm - 1, (-1.0, -6.0, 2.3), (1.5, 27.0, 7.5), (-0.6, -5.6, 2.4), (2.6, 27.0, 8.2), lens=26)
    cam.seg(cm, F, (mx + 0.9, my - 3.8, 1.5), (mx + 0.3, my, 2.35), (mx + 0.5, my - 3.4, 1.52), (mx + 0.3, my, 2.4),
            lens=30)
    return dict(ch=ch, cam=cam, props=[calc, ship])


# ================================================================ 鏡頭 7：黃昏收尾（成身包紮反省 → 轉身 → 由袋攞出更大嚿紫色金屬 → 舉高壞笑）

def shot7(S):
    env = H.build(dusk=True)
    F = S.F
    tb, pkt, rv, rs = S.b("turn"), S.b("pocket"), S.b("reveal"), S.b("raise")
    mx, my = 0.2, -1.4
    ch = new_mascot((mx, my, 1.0), 180)
    wear(ch, "wrapped")
    thk = S.b("think")
    e = C.sigh_heavy(ch, 1, tb - 1)
    e = X.turn(ch, max(e, tb), 0.0, frames=12)
    M.set_expression(ch, e, "meh", blend=3)
    # 2026-11-26 真聲版：「down the group 就越 reactive、越劇烈」→ 托下巴諗 → 叮！諗到（再攞嘢出嚟）
    e = M.action_think(ch, max(e + 1, thk), idea=True)
    if pkt - e > 8:
        M.pose(ch, pkt - 4, head=(4, -10, -14))
    M.set_expression(ch, pkt - 8, "mischievous", blend=3, look=(-0.02, 0))
    e, grab, show = C.pocket_reveal(ch, max(e + 2, pkt), side="L")
    M.pose(ch, rs - 1, **show)
    e, st = C.raise_high(ch, rs, side="L", hold=F - rs)
    k = C.make_potassium("k_chunk", 0.15)
    k0 = tuple(k.scale)
    X.carry(ch, k, "L", grab, F + 2, offset=(0, -0.03, -0.17))
    finish_mascot(ch, F)
    M.key(k, "scale", grab - 1, [0, 0, 0], "CONSTANT")
    M.key(k, "scale", grab, list(k0))
    gp = C.empty("glints", None)
    kp = C.world_path(k, rv, F, step=2)
    for f in range(rv, F + 1, 2):
        M.key(gp, "location", f, list(kp(f)))
    C.glints(gp, rv + 4, F, n=3, r=0.24)
    # 海鷗陪佢睇日落 → 見到嚿嘢即刻飛走
    gl = C.make_gull("gull", (mx + 0.9, -0.25, 1.99), yaw=100)
    C.gull_fold(gl, 1)
    # 跳上佢右膊頭 → 用翼拍拍佢（安慰）→ 跳返落欄杆
    # 2026-11-27 v2：企喺膊頭外側少少（舊版企得太埋，背面鏡頭見到海鷗疊住佢個頭）
    shp = mpath(ch, "armR", 1, tb + 4, off=(0.27, 0.05, -0.03))
    g0 = Vector((mx + 0.9, -0.25, 1.99))
    r = gl["root"]
    M.key(r, "location", 1, list(g0))
    M.key(r, "location", 16, list(g0))
    M.key(r, "rotation_euler", 16, [0, 0, math.radians(100)])
    mid = (g0 + shp(26)) / 2 + Vector((0.25, 0, 0.2))
    M.key(r, "location", 21, list(mid))
    M.key(r, "rotation_euler", 21, [0, 0, math.radians(140)])
    M.key(r, "rotation_euler", 26, [0, 0, math.radians(178)])     # 2026-11-27 v2：企膊頭時面向佢個頭，兩隻翼前後擺（唔會橫過佢個頭）
    for f in range(26, tb - 8, 2):
        M.key(r, "location", f, list(shp(f)))
    mid2 = (shp(tb - 8) + g0) / 2 + Vector((0.25, 0, 0.2))
    M.key(r, "rotation_euler", tb - 9, [0, 0, math.radians(178)])
    M.key(r, "location", tb - 3, list(mid2))
    M.key(r, "location", tb + 2, list(g0))
    M.key(r, "rotation_euler", tb + 2, [0, 0, math.radians(100)])
    C.gull_flap(gl, 16, 26, period=4, amp=28)
    C.gull_fold(gl, 27)
    for wp, s_ in gl["wings"]:
        if s_ > 0:
            for f in range(30, tb - 10, 6):     # 2026-11-27 v2：拍細啲、低啲（拍膊頭，唔好掃過佢個頭）
                M.key(wp, "rotation_euler", f, [math.radians(70), 0, math.radians(-10)])
                M.key(wp, "rotation_euler", f + 3, [math.radians(48), math.radians(-4), math.radians(-2)])
            M.key(wp, "rotation_euler", tb - 9, [math.radians(70), 0, math.radians(-10)])
    C.gull_flap(gl, tb - 8, tb + 2, period=4, amp=28)
    C.gull_fold(gl, tb + 3)
    M.key(gl["neck"], "rotation_euler", 30, [math.radians(-10), 0, math.radians(10)])
    M.key(gl["neck"], "rotation_euler", tb - 9, [math.radians(-10), 0, math.radians(10)])
    C.gull_judge(gl, tb + 6, rs + 4)
    # 2026-11-27 v2：飛走向畫面右邊、遠離佢個頭（舊路線翼橫過佢個頭）
    C.gull_fly(gl, [(rs + 6, (mx + 0.9, -0.25, 1.99), 100), (rs + 18, (mx + 2.9, -0.7, 2.45), 10),
                    (F, (mx + 9.0, 0.5, 4.2), 15)])
    C.feathers((mx + 0.9, -0.25, 2.1), rs + 6, n=6, seed=7)
    cam = CamRig(F=F)
    cam.seg(1, tb + 5, (mx - 0.8, -5.6, 2.15), (mx + 0.3, 0.5, 2.0), (mx - 0.5, -5.0, 2.15), (mx + 0.3, 0.5, 2.0),
            lens=35, shift_y=-0.165)
    # 2026-11-27 v2：推近少啲——尾段佢個頭唔好頂到右上安全提示
    cam.seg(tb + 6, F, (mx + 0.95, -5.4, 2.3), (mx + 0.55, my, 2.32), (mx + 0.8, -5.0, 2.3), (mx + 0.55, my, 2.36),
            lens=35, lens1=35.5, shift_y=-0.165)
    return dict(ch=ch, cam=cam, props=[k, gl["root"]])


SHOTS = {0: shot0, 1: shot1, 2: shot2, 3: shot3, 4: shot4, 5: shot5, 6: shot6, 7: shot7}
