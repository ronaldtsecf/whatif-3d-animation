# What-if 真聲效庫：來源同授權

> 用途、剪位、封頂嘅**數字正本係同夾 `catalog.json`**，呢份記來源、授權同處理說明。
> **聲檔唔喺呢個 repo**：Mixkit 授權唔准單獨再分發聲檔，所以每個用家用 `scripts/sfx_fetch.sh` 由 Mixkit 官網自己下載，放 `$WHATIF_HOME/sfx-real/`（預設 `~/whatif-videos/sfx-real/`）。你都唔好將嗰個夾公開分享。
> 呢套 27 粒聲效＋1 首音樂係原作者喺 45 個 Mixkit 候選入面試聽揀出嚟、用喺示範集 ep01 嘅一套。

## 授權（2026-11-27 喺 mixkit.co/license 讀原文；用之前請自己再睇一次最新版）

| 類 | 授權 | 可以 | 唔可以 |
|---|---|---|---|
| 聲效 | Mixkit Sound Effects Free License | 商用、社交平台影片、網上廣告；唔使標示來源 | **唔可以將個聲單獨再分發**、轉發或者當素材賣（只可以混入片入面用） |
| 音樂 | Mixkit Stock Music Free License | 商用、社交平台影片、網上廣告、教育 | **唔可以用喺電視、電台、CD／DVD、遊戲**；唔可以 remix 成純音樂作品 |

## 逐粒

檔案網址係下載時用嘅 Mixkit 檔案位（聲效 `assets.mixkit.co/active_storage/sfx/<編號>/<編號>-preview.mp3`，音樂 `assets.mixkit.co/music/<編號>/<編號>.mp3`）。所有聲效入庫時都：轉 48kHz 單聲道、峰值統一 −1 dBFS（真正音量喺出片時按事件校）。

| 類 kind | 用途 | Mixkit 編號 名 | 原始檔 | 授權 | 封頂類 | 做過乜處理 |
|---|---|---|---|---|---|---|
| `splash_small` | 細水花（落水） | 1311 Water splash | [mp3](https://assets.mixkit.co/active_storage/sfx/1311/1311-preview.mp3) | 聲效 | 短促 | 截 0.28–1.3 秒、尾淡出 0.25 秒 | 
| `splash_big` | 大水花（大舊落水、水淋落嚟） | 1180 Jump into the water | [mp3](https://assets.mixkit.co/active_storage/sfx/1180/1180-preview.mp3) | 聲效 | 大聲（爆炸類） | 截 0.12–2.2 秒、尾淡出 0.35 秒；按事件長度再截（預設 1.4 秒） | 
| `fire_ignite` | 著火 | 1349 Fast ignition fire | [mp3](https://assets.mixkit.co/active_storage/sfx/1349/1349-preview.mp3) | 聲效 | 短促 | 截 0.95–2.9 秒、尾淡出 0.5 秒 | 
| `pok` | 「卜」細爆 | 2364 Hard pop click | [mp3](https://assets.mixkit.co/active_storage/sfx/2364/2364-preview.mp3) | 聲效 | 短促 | 截 0–0.45 秒、尾淡出 0.2 秒 | 
| `boom` | 大爆炸 | 1705 Fuel explosion | [mp3](https://assets.mixkit.co/active_storage/sfx/1705/1705-preview.mp3) | 聲效 | 大聲（爆炸類） | 截 0.03–2.95 秒、尾淡出 0.6 秒 | 
| `muffled_boom` | 遠處悶爆（真事插畫） | 1690 Distant explosion | [mp3](https://assets.mixkit.co/active_storage/sfx/1690/1690-preview.mp3) | 聲效 | 短促 | 截 0–1.1 秒、尾淡出 0.35 秒 | 
| `column_roar` | 水柱衝上天 | 1703 Explosion with rocks debris | [mp3](https://assets.mixkit.co/active_storage/sfx/1703/1703-preview.mp3) | 聲效 | 大聲（爆炸類） | 截 0.03–3.6 秒、尾淡出 1 秒 | 
| `air_rise` | 鏡頭升高風聲 | 607 Air whoosh and whistle | [mp3](https://assets.mixkit.co/active_storage/sfx/607/607-preview.mp3) | 聲效 | 短促 | 截 0–0.8 秒、尾淡出 0.15 秒 | 
| `thud` | 跌地 | 753 Heavy fall into mud | [mp3](https://assets.mixkit.co/active_storage/sfx/753/753-preview.mp3) | 聲效 | 短促 | 截 0.03–0.6 秒、尾淡出 0.1 秒 | 
| `hydraulic` | 泥頭車升斗 | 3117 Mechanical technology movements | [mp3](https://assets.mixkit.co/active_storage/sfx/3117/3117-preview.mp3) | 聲效 | 短促 | 截 0.02–1.6 秒、尾淡出 0.4 秒 | 
| `scrape` | 金屬塊滑落 | 1534 Metallic door sliding | [mp3](https://assets.mixkit.co/active_storage/sfx/1534/1534-preview.mp3) | 聲效 | 短促 | 截 0.05–2.5 秒、尾淡出 0.2 秒；按事件長度再截（預設 0.8 秒） | 
| `drops` | 水滴、碎水花跌返落嚟 | 3179 Water drop splashes in cave | [mp3](https://assets.mixkit.co/active_storage/sfx/3179/3179-preview.mp3) | 聲效 | 短促 | 截 0.02–0.45 秒、尾淡出 0.1 秒；一滴複製做 6 滴、每滴變調（0.85–1.2 倍）同大細唔同 | 
| `whistle_tune` | 吹口哨扮冇事 | 738 Cartoon whistling | [mp3](https://assets.mixkit.co/active_storage/sfx/738/738-preview.mp3) | 聲效 | 短促 | 截 0–0.66 秒、尾淡出 0.08 秒 | 
| `slide_whistle` | 滑音笛（嚇親彈起、暈、縮膊） | 395 Cartoon falling whistle | [mp3](https://assets.mixkit.co/active_storage/sfx/395/395-preview.mp3) | 聲效 | 短促 | 截 0–1.95 秒、尾淡出 0.06 秒；每次喺 0.95 秒附近截一段（預設 0.55 秒）；向上嗰下倒轉播 | 
| `boing` | boing 彈一彈 | 2894 Boing hit sound | [mp3](https://assets.mixkit.co/active_storage/sfx/2894/2894-preview.mp3) | 聲效 | 短促 | 截 0–0.55 秒、尾淡出 0.1 秒 | 
| `clang` | 噹（嘢撞頭盔） | 833 Metal hammer hit | [mp3](https://assets.mixkit.co/active_storage/sfx/833/833-preview.mp3) | 聲效 | 短促 | 截 0.08–0.6 秒、尾淡出 0.15 秒 | 
| `cough` | 咳出黑煙 | 2227 Young man coughing | [mp3](https://assets.mixkit.co/active_storage/sfx/2227/2227-preview.mp3) | 聲效 | 短促 | 截 0.08–1.08 秒、尾淡出 0.1 秒 | 
| `flutter` | 雀仔拍翼 | 2697 Fly wings movement | [mp3](https://assets.mixkit.co/active_storage/sfx/2697/2697-preview.mp3) | 聲效 | 短促 | 截 0.15–5.3 秒、尾淡出 0.12 秒；按事件長度再截（預設 0.8 秒） | 
| `flop` | 魚撻尾、嘢跌落頭 | 2457 Fish flapping | [mp3](https://assets.mixkit.co/active_storage/sfx/2457/2457-preview.mp3) | 聲效 | 短促 | 截 0–0.42 秒、尾淡出 0.08 秒 | 
| `pfft` | 噴水 | 2889 Funny cartoon fast splat | [mp3](https://assets.mixkit.co/active_storage/sfx/2889/2889-preview.mp3) | 聲效 | 短促 | 截 0–0.58 秒、尾淡出 0.12 秒 | 
| `quack` | 鴨仔呱 | 1014 Rubber duck squeak | [mp3](https://assets.mixkit.co/active_storage/sfx/1014/1014-preview.mp3) | 聲效 | 短促 | 截 0.02–0.56 秒、尾淡出 0.06 秒 | 
| `hiss` | 鈉嘶嘶聲（底聲） | 2833 Pouring soda in a glass | [mp3](https://assets.mixkit.co/active_storage/sfx/2833/2833-preview.mp3) | 聲效 | 底聲 | 由 0.2 秒開始；循環 2–5.8 秒段（駁口 0.3 秒交叉淡化）；普通版由平穩段 2 秒開始、大聲版由 0.9 秒開始（原檔頭有爆聲）；響度再 -3 dB | 
| `crackle` | 火噼啪（底聲） | 1329 Campfire burning crackles | [mp3](https://assets.mixkit.co/active_storage/sfx/1329/1329-preview.mp3) | 聲效 | 底聲 | 由 0.3 秒開始；循環 1–13.8 秒段（駁口 0.3 秒交叉淡化） | 
| `harbour_amb` | 海旁環境聲（底聲） | 1189 Sea waves ambience | [mp3](https://assets.mixkit.co/active_storage/sfx/1189/1189-preview.mp3) | 聲效 | 底聲 | 由 2 秒開始；循環 10–150 秒段（駁口 0.3 秒交叉淡化） | 
| `cricket` | 蟋蟀（冇反應靜場，底聲） | 1788 Summer crickets loop | [mp3](https://assets.mixkit.co/active_storage/sfx/1788/1788-preview.mp3) | 聲效 | 底聲 | 由 0.5 秒開始；循環 1–18.5 秒段（駁口 0.3 秒交叉淡化） | 
| `stars` | 頭頂星星（暈） | 746 Cartoon dazzle hit and birds | [mp3](https://assets.mixkit.co/active_storage/sfx/746/746-preview.mp3) | 聲效 | 短促 | 截 0–0.95 秒、尾淡出 0.3 秒；冇合成版，響度目標 -30 LUFS | 
| `sad_trombone` | 洩氣長號（期待落空） | 744 Trombone disappoint | [mp3](https://assets.mixkit.co/active_storage/sfx/744/744-preview.mp3) | 聲效 | 短促 | 截 0–1.45 秒、尾淡出 0.3 秒；冇合成版，響度目標 -35 LUFS | 
| `music_comical` | 背景音樂（示範集 ep01） | music 2 Comical（Ahjay Stelino） | [mp3](https://assets.mixkit.co/music/2/2.mp3) | 音樂 | — | 冇剪，只轉 48kHz 立體聲；講嘢時自動壓低、靜場收、尾段淡出（每集設定） | 

## 仍然係程式合成（Mixkit 冇合用）

- 海鷗叫 `squawk`、船笛 `ship_horn`：Mixkit 搵唔到合用嘅（下載清單已講）。
- 拋嘢 `whoosh`：冇換（介面 whoosh 唔係拋嘢聲）。
- 以上三樣喺 `engine/post/sfx_synth.py` 合成；搵到合用嘅真聲就照 engine.md 第 7 節加入 `catalog.json`。

## 校音規則（點解咁大細）

每粒真聲嘅響度＝同一位合成聲嘅響度（短促聲用最大瞬時響度 400ms、底聲用成段平均），保留合成版已經校好嘅相對大細；再封頂：短促聲 ≤ −2.5 dBFS、爆炸／水柱／大水花 ≤ −1、底聲 ≤ −6。旁白講嘢時聲效再壓低 12 dB、底聲 8 dB。
