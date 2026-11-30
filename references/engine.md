# 程式：點分、點開新集、每個指令

> 示範集 `examples/ep01-sodium-harbour/`（「如果將鈉掉落維港」）係第一個完整例子；寫新集時照住佢寫。下面指令假設 repo 喺 `~/whatif-chem-animation`、工作夾喺 `~/whatif-videos`（`$WHATIF_HOME`）。

## 1. 三層

| 層 | 位置 | 改唔改 |
|---|---|---|
| 共用庫 | `scripts/engine/`（呢個 repo） | 加新函數得；改舊函數要保留舊行為，改完跑 `scripts/smoke_test.sh` |
| 每集骨架 | `scripts/template/` | 只喺發現所有集都要改先改 |
| 每集 | `$WHATIF_HOME/<集名>/`（重檔，唔入 Git） | 呢集獨有：`shots/_body.py`、`shots/timing.json`、`post/config.json`、`post/build.py` 入面嘅牌字同聲效表 |

每集嘅 `shots/shots.py` 係砌出嚟（`make_shots.sh`：`engine/frame/_head.py`＋`_parts_helpers.py`＋集嘅 `_body.py`＋`_check.py`＋`_tail.py`），**唔好直接改 shots.py**。`shots.py` 會先搵集夾、再搵共用庫 import（集夾有同名檔就用集夾嗰個，例如示範集嘅 `vignette.py`）。

共用庫位置由 `new_episode.sh` 開集時寫入集夾嘅 script；想臨時指去第二個庫，用環境變數 `WHATIF_ENGINE`。

## 2. 共用庫庫存

| 檔 | 有乜 | 由邊集加 |
|---|---|---|
| `mascot.py` | 主角公仔（`make_mascot("kid")`；顏色喺 `COL`，可以 `M.COL.update(...)` 換）、17 個基本動作（`action_walk／run／tiptoe／point／wave／jump_scare／blown_back／fall_sit／shrug／think／facepalm／cheer／nod／shake_head／hold_and_drop／peek／idle`）、18 個表情（`set_expression`）、`pose`、常駐生命層 `add_life`（呼吸、眨眼、頭髮袍襬延遲擺） | ep01 |
| `mascot_extra.py` | 加嘅動作（`action_hold_show`、`action_grin_at_cam` 等）、道具跟手 `carry`、`bake_props` | ep01 |
| `comedy.py` | 傷勢／裝備（燒眉、熏黑 `soot_patches`、頭髮豎、繃帶、`chin_wrap`、膠布、頭盔、濕身）、道具（遙控大紅掣、沙包、計數機、魚、舊鞋、紫色金屬、音符、星星、鉗 `make_tongs`／`tong_tip`／`TONG_GRIP`（夾危險化學品用）、大 O 嘴 `scream_mouth`、跳水魚 `hop_fish`）、路人（釣魚阿伯、海鷗、跳魚、鴨仔、影相路人）、搞笑動作（吹口哨扮冇事、四圍望、咳煙、撳掣、匿埋、擰乾件袍、下巴跌、由袋攞嘢舉高、吹飛跌坐、搓手）、衝擊星 `impact_burst`、煙絲 | ep01 |
| `harbour.py` | 維港場景 `build()`（海、海旁欄杆、尖沙咀、對岸樓、山、文化中心、太空館）、泥頭車、巨型貨船、`water_height` | ep01 |
| `fx.py` | 鈉（卡通鉻面）、氣泡、白煙、火（芯＋光暈＋點光）、卡通爆炸、水柱、蘑菇蒸氣雲、粉紅暈、鈉山材質、發光後製 | ep01 |
| `frame/_head.py` | `Shot`（timing、beats、hit-stop、閃白）、`CamRig`（機位段、手持漂移、震鏡）、render 設定、`new_mascot`／`finish_mascot`／`wear`（傷勢連戲）、`make_uncle` | ep01 |
| `frame/_parts_helpers.py` | 水面物件亂竄路線 `dart_path`、水面高度 | ep01 |
| `frame/_check.py` | `--check`：逐格投影 mascot 頭手腳，查出畫面、入頂部 1/8 份量牌區、入底部 1/4 字幕區（`CHECK` 行）；再另印 `SAFETY` 行（2026-11-27 加）：危險道具最近表面離任何角色口面參考點 < 0.45 米、道具喺塊面前面畫面上貼口面、鏡頭入頭／切到頭部件、頭遮畫面 ≥ 65% 或者突然衝向鏡頭。SAFETY 唔理機位段 `mascot=False`（頭喺畫面就量），只量口面唔量手 | ep01；SAFETY ep06 |
| `frame/_tail.py` | 主程式：`--shot`、`--check`、`--still`、`--quick`、`--res`、`--timing`、`--py` hook | ep01 |
| `audit_hook.py`／`audit_report.py` | 卡位審計（呆等、靜止機位、機械移動） | ep01 |
| `assemble.py`／`contact.py`／`sheet.py` | 串 animatic、抽格 contact sheet | ep01 |
| `post/align.py` | Whisper（large-v3、`-l yue`）攞每個字時間，同稿逐字對；cache 喺集 `post/_align/` | ep01 |
| `post/fit_timing.py` | 按把聲計每個鏡頭長度同 beats，寫 `shots/timing.json` | ep01 |
| `post/script_text.py` | 讀實錄稿 md 嘅【分段稿】同【純講稿】，兩邊唔一致就停 | ep01 |
| `post/sfx_synth.py` | 合成頂位聲效（落水、嘶嘶、火、卜、爆炸、水柱、船笛、口哨、滑音笛、蟋蟀、鴨仔等） | ep01 |
| `post/sfx_real.py`＋`assets/sfx-real/` | 真聲效（Mixkit 27 粒）＋背景音樂（Comical）：合成聲按對應表換真聲、缺檔自動跌返合成、`--synth` 全合成、音樂鋪底講嘢自動壓低、靜場收、`fx_dips` 指定聲某段時間另外收細（v4）；庫檔驗／抄（`--verify`／`--fetch`）。見第 7 節 | ep01 |
| `voice_cut.py` | 按秒數表切走重講、每級一個聲檔，`--tight` 收緊停頓＋1.1 倍 | 2026-11-27 |
| `dryice.py` | 乾冰（`make_dry_ice` 米粒／方粒／一舊、`make_pile` 一堆（可逐粒彈出）、`make_mountain` 乾冰山、`make_slab` 一層）、貼地白霧（`fog_floor` 由一點流開、`fog_carpet` 成張霧地氈可淡走）、凍傷連戲（`frozen_hand` 凍紫結霜、`hand_bandage`、`loose_bandage`、`red_nose`、`pant_frost`、`frost_specks`、`neck_blanket` 頸巾毛氈、`mummy_wrap` 木乃伊）、動作（`shiver` 打冷震、`sneeze` 乞嚏、`stretch_yawn`）、道具符號（`make_magnifier` 放大鏡、`dots_bubble`「…」、`zzz`）。ep06 v2 審片後：白霧淡啲灰啲（底 1/4 字幕唔好成片白）、`make_slab(mat=)` 可換暗啲材質、`frozen_hand` 手腕都會紫 | ep06（2026-11-27） |
| `chachaanteng.py` | 茶餐廳場景 `build()`（綠白紙皮石地、卡位、檯、紅底菜牌中文字、掛牆鐘、吊扇）、`make_clock`／`spin_clock`（快轉表示時間過）、`make_fan`／`spin_fan`、`make_newspaper`、`make_milk_tea`（杯入面冇嘢）、`make_mop`、`text3d`（3D 中文字） | ep06 |
| `mtr.py` | 港鐵車廂 `build()`（長櫈、扶手柱、門、窗外隧道光飛過、面光）、`open_doors`（門扇滑開）、`passengers`（一堆乘客，可屏氣） | ep06 |
| `lab.py` | 實驗室 `build()`（實驗枱、深色擋板、試劑架、門＋掛鈎）、`make_whiteboard`＋`formula`／`write_limewater_board`（化學式下標用細字砌、箭咀幾何畫）、`make_test_tube`＋`milky`（清 → 奶白）＋`precipitate`＋`bubbles_in`、`make_rack`、`make_stand_syringe`（鐵架夾冇針頭針筒＋膠喉）＋`push_plunger`、`make_teacher`（mascot 模型：淺藍袍（物件層材質）、高 1.28 倍、灰髮、鬚、呔、護目鏡戴眼）、`write_limewater_board(two_lines=True)`（直度畫面見得晒成條式）、`hanging_blanket` | ep06 |
| `football.py` | 足球場 `build(offset, scale)`（間條草、白線、龍門、看台、燈柱、四周地），可以同其他場景放同一個檔 | ep06 |
| `harbour.py` 加 | `make_bench`（海旁長櫈） | ep06 |
| `comedy.py` 加 | 路人 `make_person`（企／坐、面珠、面紅、眼鏡、圍裙）＋`person_idle`／`person_head`／`person_hold_breath`（屏氣）／`person_eyes_pop`／`person_arm`；`sit_kw`（mascot 坐櫈姿勢）；`big_digit`（倒數大字，每粒 key 唔撞格） | ep06 |
| `metalcity.py` | 會變身金屬材質 `staged_metal_mat`／`metal_key`／`metal_ramp`（原色 → 鈉銀光 → 氧化變暗）、`sodiumize`（一堆物件換材質，可以 `sweep` 一浪浪掃過）、`objs_with_mat`、`sparkle_wave`；`rubber_gloves`（mascot 黃色厚膠手套）、`person_gloves`（路人洗碗手套）、`grumpy_cloud`（黑口黑面烏雲）；公屋走廊 `build_corridor`＋`make_door`（門鉸、鈉門柄、鈉鎖、門牌、揮春）；`make_key`、`make_bow`（蝴蝶結，兩瓣可分開郁）、`make_plastic_knife`、`make_teapot`（不鏽鋼茶壺，可變暗）、`make_cloth`、`plastic_tongs`（膠鉗）；`make_umbrella`＋`umbrella_open`（木柄、鈉遮骨）、`spark_fountain`（向上火花）、`fireworks`（煙花）、`rain`（雨絲池）、`splash_at`；`make_puddle`（NaOH 水氹＋白色鹼漬邊）、`make_ph_paper`＋`ph_turn`、`o2_molecule`；`sag_bench`（櫈腳軟、櫈面坐低）、`wreck_promenade`（海旁鈉欄杆燈柱燒剩樁）；`build_at_offset`（同一鏡頭放第二個場景，例如茶餐廳擺喺 x+400）；`suppress_blinks`（大眼表情嗰幾格唔眨眼）、`follow_upright`（道具跟手但企直）。安全標記：鎖匙、蝴蝶結、門柄、鎖、茶壺、遮骨（sodium）、水氹（naoh） | ep02（2026-11-27） |

**安全標記慣例**（SAFETY 靠佢）：新危險道具函數建出嚟嘅物件加 `obj["whatif_hazard"] = "<類別>"`（`mascot.mark_hazard(obj, "dry_ice")`；標 empty 就連佢下面全部 mesh 一齊量）；遠景佈景（乾冰山、大面積乾冰層、鈉山）唔標。新角色喺頭部節點用 `mascot.mark_head(節點, 名, 頭橢球半徑, 中心, [口面參考點])`（mascot／老師、`make_person`、`make_uncle` 已標）。而家標咗：乾冰細件（`make_dry_ice`、`make_pile`、≤ 1 米嘅 `make_slab`）、鈉／鉀（`make_sodium`、`make_potassium`）、試管（`make_test_tube`）、針筒（`make_stand_syringe` 嘅針筒連推桿）、`metalcity` 鈉造細件（鎖匙、蝴蝶結、門柄、鎖、茶壺、遮骨）同 NaOH 水氹。**火都要標**（`mark_hazard(obj, "fire")`：欄杆火、著火嘅遮、火海舌火）——ep02 v1 審片見公仔同阿伯企喺著火欄杆前，火未標所以 SAFETY 量唔到；標咗之後量到 0.00–0.30 米，後移企位先 0 格。

示範集獨有、冇入共用庫：`vignette.py`（1947 湖邊真事插畫）、`_body.py`（八個鏡頭）、`build.py` 嘅聲效表同牌字。

## 3. 開新集

```bash
~/whatif-chem-animation/scripts/new_episode.sh ep02-乾冰入口
```

開出 `~/whatif-videos/ep02-乾冰入口/`：`shots/`（`_body.py` 一個例子鏡頭、`timing.json`、出片 script）、`post/`（`build.py`、`config.json`）、`voice/`、`script.md`、`episode.md`。加 `--from-example` 就用示範集做起點。

之後：
1. 改 `shots/_body.py`：每級一個 `shotN(S)`，`SHOTS = {0: shot0, …}`；`timing.json` 每級一項（錄音前先手寫設計秒數同 beats）。可以參考 `examples/ep01-sodium-harbour/shots/_body.py` 點寫。
2. 改 `post/build.py` 頂部註明「每集要改」嗰幾樣（重點字、牌字、份量牌文字、聲效表 `sfx_plan`）。
3. 改 `post/config.json`：`script.md` 照格式寫字幕稿；錄完音寫 `fit.shots` anchors（寫法見示範集 `post/config.json`，每個鏡頭有 `_說明`）；`sfx_real.music` 揀曲、按呢集靜場笑位寫 `quiet`／`dips`（第 7 節）。
4. 字層 `layers`：`lab_until_level`＝「只限老師喺實驗室示範」牌顯示到第幾級完，只畀真係老師示範份量嗰級（預設 1，之後收走）；`hot5_max_right`＝右邊說明牌（`build.py` 嘅 `HOT5`）右緣上限，預設 930 避 IG 右邊掣，三角尖自動重計，尖位出咗牌身會停低報錯。「危險，唔好試」全片長期，唔喺度設。

## 4. 指令（喺集夾跑）

`B`＝Blender 執行檔（`/Applications/Blender.app/Contents/MacOS/Blender`）；`PY`＝後製 Python（`~/whatif-videos/venv/bin/python`）。集夾入面嘅 script 會自己搵。`voice_cut.py`、`audit_report.py` 只用標準庫，`python3` 都得。

鏡頭（`cd shots`）：

```bash
./make_shots.sh                                # 改完 _body.py 砌 shots.py（下面三個 script 會自動跑）
$B -b -P shots.py -- --shot 3 --check          # 唔 render，逐格查出畫面／入留空區（CHECK）＋安全畫面（SAFETY）
$B -b -P shots.py -- --shot 3 --quick 10       # 抽 10 格細圖 → _quick/shot_3/
$B -b -P shots.py -- --shot 3 --still          # 1080x1920 靜態圖（beats.still 嗰格）
./quick_all.sh 12                              # 全部鏡頭抽 12 格＋check
./render_all.sh                                # 全部鏡頭 720p → out/shot_N.mp4（M 系列 Mac 約 5 至 10 分鐘）
RES=1080x1920 ./render_all.sh                  # 高清
./render_all.sh 3 5                            # 淨係重出第 3、5 個
```

`--check` 印兩行：`CHECK shot N: k 格有問題`（構圖，煙霧測試基準靠佢）同 `SAFETY shot N: k 格有問題`＋逐段明細（格數、鏡頭內同全片秒數、最近距離、邊件道具）。交審片前 SAFETY 要 0 格；有報就改 `_body.py`，真係誤報先講理由。`WHATIF_SAFETY_DEBUG=1` 逐格印量度數。

### 卡位審計

```bash
./audit_all.sh v1                              # 逐格記座標 → _audit/v1/
$PY ~/whatif-chem-animation/scripts/engine/audit_report.py v1 --md 卡位審計.md
$PY …/engine/audit_report.py v0 v1 --md 比較.md   # 前後比較
```

錄音同對時間（`cd voice`，再 `cd ../post`）：

```bash
whisper-cli -m ~/whatif-videos/models/ggml-large-v3.bin -l yue -mc 0 -osrt -f raw16k.wav   # 先 ffmpeg -i raw.m4a -ar 16000 -ac 1 raw16k.wav；-mc 0 唔可以漏（見下）
python3 …/engine/voice_cut.py ranges.json --tight          # 切每級、收緊 → tight/seg_N.wav
$PY …/engine/post/fit_timing.py --dry-run                  # 喺 post/ 跑：試計，唔寫
$PY …/engine/post/fit_timing.py                            # 寫 ../shots/timing.json（舊版備份去 ../shots/_exp/）
```

`fit_timing.py` 印「Whisper 對到 N/M 字」，少過八成要人手睇；「anchor 次序打交叉」警告要睇吓個 beat 次序啱唔啱（示範集都有幾個，畫面冇問題）。

後製（`cd post`）：

```bash
$PY build.py --check        # 唔出片：印字幕表、聲效表、檢查（要先有 shots/out/shot_N.mp4）
$PY build.py                # 出片 → out/<out_name>、字幕.srt、聲效時間表.txt、字幕對時表.md
$PY build.py --stills       # config stills 指定嘅 1080x1920 樣板圖
$PY build.py --novoice      # 未錄音：唔出字幕，其他照出
$PY build.py --synth        # 全合成對照（唔用真聲效、冇音樂）→ out/<out_name>_全合成對照.mp4
$PY build.py --audio-only   # 只出聲軌 out/_mix.wav、_mix_norm.wav（改聲效／音樂時試聲快好多）
```

## 5. 錄完音到預覽：一張清單

1. `cd voice`：`ffmpeg -i raw.m4a -ar 16000 -ac 1 raw16k.wav` → `whisper-cli … -mc 0 -osrt -f raw16k.wav` → 睇 `raw16k.wav.srt` 搵重講位，用耳核切位。
   - **一定要加 `-mc 0`**（唔帶上文）：唔加，長錄音後半段會不停重複同一句、轉咗做簡體字。
   - 搵切位：`ffmpeg -i raw16k.wav -af silencedetect=n=-35dB:d=0.3 -f null -` 列晒停頓，切位揀停頓中間、前後留約 0.1 秒；切完逐個 `tight/seg_N.wav` 再轉一次字，核冇重講殘留、冇切甩字。
2. 寫 `ranges.json`（每級保留邊幾段秒數，重講嗰段唔包）：
   ```json
   {"src": "raw.m4a", "levels": {"0": [[2.95, 12.95]], "1": [[13.38, 25.6], [29.65, 34.5]]}}
   ```
3. `python3 …/engine/voice_cut.py ranges.json --tight` → 聽 `tight/clean_full.mp3` 一次。
4. 寫實錄稿（第 8 站）入 `script.md`，`post/config.json` 寫 `fit.shots` anchors。
5. `cd ../post`：`$PY …/engine/post/fit_timing.py --dry-run` 睇數 → `$PY …/engine/post/fit_timing.py`。
6. 改 `shots/_body.py` 跟新 beats → `cd ../shots && ./quick_all.sh 12`（抽格＋check）。
7. `./render_all.sh` → `./audit_all.sh v1` → `python3 …/engine/audit_report.py v1 --md 卡位審計.md`。
8. `cd ../post`：`$PY build.py --check` → `$PY build.py` → 交獨立審片（第 13 站）。

## 6. 煙霧測試（改完共用庫一定要跑）

```bash
~/whatif-chem-animation/scripts/smoke_test.sh
```

用示範集鏡頭開 `_smoke` 集，查：集夾冇共用庫檔、八個鏡頭 build 到、每個鏡頭 `--check` 問題格數同基準（`scripts/smoke_baseline.json`）一樣、6 格快睇出到、後製工具 import 到。約 1 分半。有 ❌ 唔好繼續做其他集。

## 7. 聲效同背景音樂

**三種聲，一張聲效表**（每集 `build.py` 嘅 `sfx_plan()`）：
- `lib(...)`：介面聲（pop、click、ping、whoosh-short 等）。預設用 `engine/post/ui_sfx.py` 程式合成；想用你自己嘅聲，喺 `post/config.json` 寫 `sfx_lib`（放 `<名>.wav` 嘅夾）同 `sfx_catalog`（`{"sounds": {"pop": {"gain_db": -1.5}}}`）。
- `syn(...)`／`bed(...)`：畫面入面嘅聲（落水、嘶嘶、爆炸、水柱……）。先用 `sfx_synth.py` 合成一粒校好大細，**真聲效庫有對應類就自動換真聲**，響度對齊嗰粒合成聲。
- `xtra(...)`：合成版冇嘅真聲（頭頂星星 `stars`、洩氣長號 `sad_trombone`）；全合成或者缺檔就唔加（長號會跌返滑音笛）。

**真聲效庫擺位**：

| 樣嘢 | 位置 |
|---|---|
| 對應表、剪位、封頂、音樂曲目、每個原檔 sha256 | `assets/sfx-real/catalog.json`（數字正本） |
| 來源、授權、處理說明 | `assets/sfx-real/SOURCES.md` |
| Mixkit 原檔＋剪好嘅 wav | 本機 `$WHATIF_HOME/sfx-real/`（唔入 Git：Mixkit 授權唔准單獨再分發聲檔） |

`scripts/sfx_fetch.sh` 由 Mixkit 官網下載原檔（只補缺）、對 sha256、剪好。`scripts/doctor.sh` 會驗，唔齊出 ⚠️（唔係 ❌，出片會自動用返合成）。

**每集設定**：`post/config.json` 嘅 `"sfx_real"`（template 已經有，欄位說明寫喺檔入面）：

```json
"sfx_real": {
  "enabled": true,
  "override": {"hiss": {"trim_db": -5}},
  "music": {"track": "comical",
            "quiet": [{"from_beat": [5, "pink_gone", -0.45], "to_beat": [5, "_end", 0], "db": -40, "ramp": 0.35}],
            "dips":  [{"beat": [3, "boom", -0.1], "len": 1.6, "db": -10}]}
}
```

- `enabled: false` 或者 `build.py --synth`：全合成、冇音樂。
- 音樂：`track` 揀庫入面嘅曲（而家得 `comical`，預設），`file` 用庫外嘅曲（先查清授權）。講嘢時基本比旁白細 21 dB，再逐 0.05 秒保證最少細 21 dB；旁白停嘅位升 6 dB；尾 3.5 秒淡出（數喺 catalog `mix_defaults`，每集可以蓋過）。`quiet` 收靜場（笑位、蟋蟀位）、`dips` 大爆炸短暫收細；時間用 `[鏡頭, beat, 微調秒]`（`_start`／`_end` 都得）或者 `from_t`／`to_t`／`t` 全片秒數。**靜場同 dips 每集自己寫**，唔好抄示範集嗰幾個 beat 名。
- `fx_dips`（預設空）：指定類別聲效喺某段時間另外收細，唔移時間點、唔刪聲，`聲效時間表.txt` 用途欄會寫「另收細」。時間用 `cue`＝`[級, 頭句字幕包含嘅字, 尾句字幕包含嘅字]`＋`pre`／`post`，或者 `from_beat`／`to_beat`。例子：`{"names": ["whoosh-short", "slide_whistle"], "cue": [0, "係一隻軟到", "都切得開"], "pre": 0.2, "post": 0.1, "db": -7.5, "ramp": 0.08}`。**用之前先用淨旁白轉一次字**，淨旁白都聽錯就係錄音本身，唔好壓聲（見 lessons.md 第 3 節）。
- 缺檔：`build.py` 開頭會印「真聲效缺 N 粒（…），呢幾類自動用返合成」。
- 仍然合成：海鷗叫 `squawk`、船笛 `ship_horn`、拋嘢 `whoosh`（Mixkit 冇合用）。

**加新聲／換聲**：先試聽、揀定 → 原檔放 `$WHATIF_HOME/sfx-real/original/`，`catalog.json` 加一類（`mixkit`、`start`／`end`、`fit`、`cat`）→ `$PY engine/post/sfx_real.py --prep --out <試夾>` 剪好、聽過，搬入 `sfx-real/` → `--manifest` 重計 sha256 → `SOURCES.md` 加一行（來源、授權）。要配合嘅每集事件喺 `sfx_plan()` 用 `syn`／`bed`（有合成版）或者 `xtra`（冇合成版）。
