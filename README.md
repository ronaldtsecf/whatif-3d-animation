# What-if 3D 動畫短片：一步步指引（Claude Code skill）

「如果將一嚿鈉掉落維港，會點？」「如果地球停止轉動一秒？」「如果每日存一蚊、存五十年？」

呢套 **Claude Code skill** 會一步步帶你，由一個「如果……」嘅諗法開始，做出一條 60 至 120 秒、直度嘅 **3D 搞笑 what-if 動畫短片**，啱放 IG Reels、TikTok 同 YouTube Shorts。**任何科目同題材都用得**：科學、歷史、地理、數學、理財、日常生活都得。

- **一步步帶住行**：揀題 → 砌「一級慘過一級」階梯 → 核事實 → 寫稿 → 錄音 → 砌 3D 鏡頭 → 後製 → 審片 → 出片。Claude 每一步都會講清而家做緊乜、要你做乜，其餘佢做。
- **唔係 AI 生成片**：主角公仔、場景、爆炸、煙全部由 Claude 寫程式喺 Blender 砌出嚟，每一格都可以重出、逐格檢查。
- **你把聲**：旁白你自己錄，講錯唔緊要，Claude 會幫你剪走、對時間、出字幕。
- **有把關**：事實獨立重算一次；安全畫面（危險嘢唔近公仔口面）程式逐格量度；仲有審片清單。
- **全部免費工具**：Blender、ffmpeg、whisper.cpp、Mixkit 免費聲效。

由香港一位中學化學老師喺 2026 年 11 月出片時整理，免費分享俾老師同創作者。

## 你需要

- 一部 Mac（Apple Silicon 最好；Windows／Linux 未試）
- [Claude Code](https://claude.com/claude-code)
- 約 10GB 空位

唔使識寫程式。裝好之後同 Claude 講：

> 「用 what-if skill 幫我諗幾條題目，我教中三物理。」

或者：

> 「用 what-if skill 開第一條片，題目係如果全香港停電一日。」

## 安裝（約 30 分鐘）

詳細步驟：[references/setup.md](references/setup.md)。簡單版係喺「終端機」（Terminal）逐行打：

```bash
git clone https://github.com/ronaldtsecf/whatif-3d-animation.git ~/whatif-3d-animation
mkdir -p ~/.claude/skills && ln -s ~/whatif-3d-animation ~/.claude/skills/whatif-3d-animation
brew install --cask blender
brew install ffmpeg whisper-cpp fribidi python@3.14
```

然後開 Claude Code，講：「幫我跟 whatif-3d-animation 嘅 setup.md 裝好同跑自檢。」

## 先試示範片

同 Claude 講「先試吓示範片」，或者自己打：

```bash
~/whatif-3d-animation/scripts/new_episode.sh ep01-demo --from-example
cd ~/whatif-videos/ep01-demo/shots && ./render_all.sh
cd ../post && ~/whatif-videos/venv/bin/python build.py --novoice
```

大約 10 分鐘後，`~/whatif-videos/ep01-demo/post/out/` 會出一條「如果將鈉掉落維港」嘅冇旁白預覽片。

## 題目靈感

| 範疇 | 例子 |
|---|---|
| 化學 | 如果將鈉掉落維港？如果呼氣變乾冰？ |
| 物理 | 如果由 IFC 天台跌一個硬幣落嚟？如果光速得每秒 10 米？ |
| 生物 | 如果人唔使瞓覺？如果世界冇咗蚊？ |
| 地理 | 如果維港填晒？如果香港喺赤道？ |
| 數學 | 如果一張紙對摺 42 次？ |
| 理財 | 如果每日存一蚊、存五十年？ |
| 日常 | 如果全香港冷氣同時開？ |

更多公式同「一級慘過一級」階梯範本：[references/ideas.md](references/ideas.md)。

## 入面有乜

| 位置 | 內容 |
|---|---|
| `SKILL.md` | 一步步指引（第 0 至 11 步），Claude 照住帶你行 |
| `references/` | 題材靈感、安裝、程式說明、審查清單、風格決定同踩過嘅坑、批量做法 |
| `scripts/engine/` | 共用程式庫：主角公仔（17 個動作、18 個表情）、搞笑道具同路人、維港／茶餐廳／港鐵車廂／實驗室／足球場／公屋走廊場景、火、爆炸、煙、水柱等特效、逐格安全檢查、Whisper 對時間、字幕同混音 |
| `examples/ep01-sodium-harbour/` | 完整示範集：八個鏡頭嘅程式、字幕稿、後製設定 |
| `assets/sfx-real/` | 27 粒聲效＋1 首音樂嘅清單（聲檔要自己由 Mixkit 下載，見下面） |

現成場景同道具偏向化學同香港街景；其他題材要嘅場景（例如太空、森林、銀行），Claude 會新砌，再加入共用庫俾下集用。所以第一條新題材會慢啲。

## 授權

- 程式同文件：MIT（見 [LICENSE](LICENSE)），隨便用、隨便改。
- **聲效同音樂唔喺呢個 repo**：Mixkit 免費授權容許你混入自己嘅片（包括商用），但唔准單獨再分發聲檔，所以 `scripts/sfx_fetch.sh` 會由 Mixkit 官網幫你自己下載。詳情：[assets/sfx-real/SOURCES.md](assets/sfx-real/SOURCES.md)。
- 示範集「鈉掉落維港」嘅旁白稿同鏡頭係原作者作品，可以拎嚟學、拎嚟改；請唔好原條照出。

## 安全

What-if 片成日玩危險嘢。呢套流程預設：
- 危險題材全片出「危險，唔好試」。
- 觀眾喺屋企做得到嘅危險組合，唔出份量同步驟。
- 危險嘢唔准近公仔口面，程式會逐格檢查。

出片前請自己再審一次。

---

**English summary.** A step-by-step Claude Code skill for designing and producing short, vertical, comedic 3D "what-if" videos on any subject ("What if you dropped sodium into Victoria Harbour?", "What if the Earth stopped spinning for one second?"). Claude guides the creator through picking a topic, building an escalating ladder, fact-checking, scripting, recording, then writes Python that drives Blender to build every shot procedurally (no AI video generation), and handles retake cutting, Whisper timing, Cantonese subtitles, sound effects, loudness and frame-by-frame safety checks. Docs are in Cantonese. Code is MIT; Mixkit audio is not redistributed — `scripts/sfx_fetch.sh` downloads it for each user.
