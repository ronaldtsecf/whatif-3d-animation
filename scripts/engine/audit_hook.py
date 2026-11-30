# 共用庫（audit_hook.py）：由示範集 ep01 程式抽出，2026-11-27。改呢度會影響所有集，改完跑 scripts/smoke_test.sh。
# 卡位審計（Blender 入面跑）：逐格記低 mascot 關節、鏡頭、主要物件嘅世界座標，寫 JSON 俾 audit_report.py 分析。
# 用法：Blender -b -P shots.py -- --shot 3 --py audit_hook.py --audit-tag after
# （shots.py 會 exec 呢個檔，S、info、arg 已經喺 globals）
import json
import os
import bpy

tag = arg("--audit-tag", "now", str)
sc = bpy.context.scene
ch = info["ch"]
cam = sc.camera
PTS = ["head_c", "handL", "handR", "footL", "footR", "hips"]
PROP_PREFIX = ("na", "truck", "cargo", "ferry", "boat", "pile", "fisher", "gull", "fish", "shoe", "remote",
               "bag", "calc", "potassium", "k_chunk", "photog", "lens_", "bandage", "helmet")
props = [o for o in bpy.data.objects if o.name.startswith(PROP_PREFIX) and o.parent is None]
props += list(info.get("props", []))
seen = set()
props = [o for o in props if not (o.name in seen or seen.add(o.name))]
segs = [(a, b, m) for (a, b, m) in info["cam"].segs]
rows = []
for f in range(1, S.F + 1):
    sc.frame_set(f)
    mw = cam.matrix_world
    fwd = mw.to_3x3() @ __import__("mathutils").Vector((0, 0, -1))
    tgt = info["cam"].tgt.matrix_world.to_translation()
    feat = any(a <= f <= b and m for (a, b, m) in segs)
    r = dict(f=f, feat=feat,
             cam=list(mw.to_translation()), fwd=list(fwd), tgt=list(tgt), lens=cam.data.lens,
             m={nm: list((ch.L.get(nm) or ch.N.get(nm)).matrix_world.to_translation()) for nm in PTS},
             root=list(ch.root.matrix_world.to_translation()),
             p={o.name: list(o.matrix_world.to_translation()) for o in props})
    rows.append(r)
od = os.path.join(HERE, "_audit", tag)
os.makedirs(od, exist_ok=True)
json.dump(dict(shot=S.n, fps=FPS, F=S.F, rows=rows), open(os.path.join(od, f"shot_{S.n}.json"), "w"))
print("AUDIT", S.n, tag, len(rows), "frames", len(props), "props")
