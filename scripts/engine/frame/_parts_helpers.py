# ---------------------------------------------------------------- 水面上嘅鈉：落水 → 熔成波 → 亂竄


def water_z_fn(water):
    cache = {}

    def z(x, y):
        k = (round(x, 2), round(y, 2))
        if k not in cache:
            cache[k] = H.water_height(water, x, y)
        return cache[k]
    return z


def dart_path(c, f0, radius=0.4, seed=1, seg=(6, 10), zf=None, lift=0.0, step=0.5, f_end=99999, settle=None):
    """亂竄路線：每 6 至 10 格轉一次方向（smoothstep），限住喺 c 附近 radius 之內。"""
    rnd = random.Random(seed)
    c = Vector(c)
    pts = [(f0, c.copy())]
    f, p = f0, c.copy()
    while f < min(f_end, f0 + 2000):
        n = rnd.randint(*seg)
        f += n
        a = rnd.uniform(0, math.tau)
        q = p + Vector((math.cos(a), math.sin(a), 0)) * rnd.uniform(0.4, 1.0) * radius * step
        if (q - c).length > radius:
            q = c + (q - c).normalized() * radius * rnd.uniform(0.3, 0.8)
        pts.append((f, q))
        p = q

    def path(ff):
        if ff <= pts[0][0]:
            q = pts[0][1]
        else:
            q = pts[-1][1]
            for i in range(len(pts) - 1):
                (fa, pa), (fb, pb) = pts[i], pts[i + 1]
                if fa <= ff <= fb:
                    t = (ff - fa) / (fb - fa)
                    t = t * t * (3 - 2 * t)
                    q = pa.lerp(pb, t)
                    break
        z = zf(q.x, q.y) if zf else 0.0
        return Vector((q.x, q.y, z + lift))
    return path


def sodium_on_water(name, path, f_land, f_melt, size, cube_obj=None, f_end=None, ball_scale=0.85):
    """方塊／粒仔落水後熔成銀色波，跟 path 走。return 個波。"""
    ball = FX.make_sodium(name + "_ball", size=size * ball_scale, kind="ball")
    ball.scale = (0, 0, 0)
    FX.scale_key(ball, f_melt - 1, 0, "CONSTANT")
    FX.scale_key(ball, f_melt, (size * 0.3, size * 0.3, size * 0.25))
    FX.scale_key(ball, f_melt + 6, (size * ball_scale, size * ball_scale, size * ball_scale * 0.8), "BACK", "EASE_OUT")
    end = f_end or (f_land + 400)
    for f in range(f_melt, end + 1, 2):
        p = path(f)
        FX.loc_key(ball, f, p + Vector((0, 0, size * 0.45)))
        w = 1 + 0.08 * math.sin(f * 1.9)
        if f > f_melt + 6:
            FX.scale_key(ball, f, (size * ball_scale * w, size * ball_scale / w, size * ball_scale * 0.8))
    if cube_obj is not None:
        # 方塊落水後停喺水面、縮細（熔走）
        for f in range(f_land, f_melt + 7):
            p = path(f)
            FX.loc_key(cube_obj, f, p + Vector((0, 0, size * 0.5)))
        s = list(cube_obj.scale)
        FX.scale_key(cube_obj, f_melt, s)
        FX.scale_key(cube_obj, f_melt + 6, [v * 0.2 for v in s])
        FX.scale_key(cube_obj, f_melt + 7, 0, "CONSTANT")
    return ball


