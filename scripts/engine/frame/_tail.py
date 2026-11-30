# ---------------------------------------------------------------- 主程式


def render_frames(S, info, d, res, samples, frames=None, prefix="f_"):
    """逐格 render：處理 hit-stop（定格）同閃白板。"""
    setup_render(res=res, samples=samples)
    sc = S.sc
    fl = info["cam"].flash_plane
    os.makedirs(d, exist_ok=True)
    for k in (frames or range(1, S.F + 1)):
        sc.frame_set(S.src(k))
        a = S.flash(k)
        fl.color = (1, 1, 1, a)
        fl.hide_render = a <= 0.001
        sc.render.filepath = os.path.join(d, f"{prefix}{k:04d}.png")
        bpy.ops.render.render(write_still=True)


def main():
    S = Shot(SHOT)
    t0 = time.time()
    info = SHOTS[SHOT](S)
    print(f"BUILD shot {SHOT} {time.time() - t0:.1f}s frames {S.F}")
    hook = arg("--py", None, str)
    if hook:
        hp = hook if os.path.isabs(hook) else os.path.join(HERE, hook)
        if not os.path.exists(hp):
            hp = os.path.join(ENGINE, hook)
        exec(open(hp).read(),
             dict(globals(), S=S, info=info))
    if arg("--norender"):
        return
    outdir = os.path.join(HERE, "out")
    os.makedirs(outdir, exist_ok=True)
    if arg("--check"):
        S.sc.render.resolution_x, S.sc.render.resolution_y = 720, 1280
        check(S, info)
        return
    if arg("--still"):
        f = S.b("still") if "still" in S.cfg["beats"] else S.F // 2
        if arg("--frame", None, int):
            f = arg("--frame", None, int)
        out = arg("--out", None, str) or os.path.join(outdir, f"still_{SHOT}.png")
        render_frames(S, info, os.path.dirname(out), (1080, 1920), 48, frames=[f], prefix="_still_")
        os.replace(os.path.join(os.path.dirname(out), f"_still_{f:04d}.png"), out)
        print("STILL", f)
        return
    q = arg("--quick", None, int)
    if q:
        d = os.path.join(HERE, "_quick", f"shot_{SHOT}")
        fl = arg("--frames", None, str)
        frames = [int(x) for x in fl.split(",")] if fl else [1 + round(i * (S.F - 1) / (q - 1)) for i in range(q)]
        render_frames(S, info, d, (270, 480), 6, frames=frames, prefix="q_")
        print("QUICK", frames, f"{time.time() - t0:.1f}s")
        return
    d = os.path.join(outdir, f"shot_{SHOT}")
    if arg("--save"):
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(outdir, f"shot_{SHOT}.blend"))
    t1 = time.time()
    render_frames(S, info, d, render_res(), 12)
    print(f"RENDER shot {SHOT}: {time.time() - t1:.1f}s for {S.F} frames")


main()
