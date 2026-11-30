# ================================================================ 呢集嘅鏡頭（由 template 抄嚟；只改呢個檔，跟住 ./make_shots.sh）
# 每級一個 shotN(S)：S.F＝格數、S.b("beat名")＝某 beat 喺第幾格（beats 喺 timing.json，錄完音由 fit_timing.py 寫）。
# 回傳 dict(ch=mascot, cam=CamRig, props=[...])；--check 同卡位審計靠呢個 dict。
# 可用：M（mascot 動作庫）、X（mascot_extra 動作同道具工具）、C（comedy 搞笑道具／傷勢／路人）、
#       H（harbour 維港場景）、FX（鈉、火、煙、爆炸、水柱）、new_mascot／finish_mascot／wear／make_uncle、CamRig。
# 完整例子：examples/ep01-sodium-harbour/shots/_body.py（八個鏡頭）。新道具／動作下集用得就寫入 engine，唔好寫喺度。


def shot0(S):
    env = H.build()                                  # 維港場景；新場景就喺 engine 加 build 函數
    F = S.F
    ch = new_mascot((-2.0, -1.7, 1.0), 0)
    M.set_expression(ch, 1, "mischievous", blend=1)
    e = M.action_wave(ch, S.b("wave"))
    M.action_shrug(ch, max(e, S.b("shrug")))
    finish_mascot(ch, F)                             # 一定要：補常駐生命層（呼吸、眨眼）
    cam = CamRig(F=F)
    cam.seg(1, F, (-1.5, -5.2, 2.25), (-1.95, -1.6, 1.95), (-1.6, -4.4, 2.3), (-1.95, -1.6, 1.98), lens=32)
    return dict(ch=ch, cam=cam, props=[])


SHOTS = {0: shot0}
