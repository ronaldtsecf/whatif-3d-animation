# What-if 3D 搞笑化學動畫短片（Claude Code skill）

「如果將一嚿鈉掉落維港，會發生咩事？」——呢個 repo 係一套 **Claude Code skill**，教 Claude 用程式指揮 Blender，由零砌出 60 至 120 秒、直度嘅 3D 搞笑化學短片（IG Reels／TikTok／Shorts）：

- 主角公仔、場景、爆炸、水柱、煙全部由 Python 程式喺 Blender 生成，**唔用 AI 生成影片**，每一格都可以重出、可以逐格檢查安全。
- 旁白由老師自己錄，Claude 負責剪走講錯嘅位、按把聲對時間、出字幕。
- 內置獨立審查：化學數字重算、安全畫面（危險化學品唔近口面）逐格量度、審片清單。
- 工具全部免費：Blender、ffmpeg、whisper.cpp、Mixkit 免費聲效。

由香港一位中學化學老師喺 2026 年 11 月出片時整理出嚟，免費分享俾其他老師同創作者。

## 你需要

- 一部 Mac（Apple Silicon 最好；Windows／Linux 未試）
- [Claude Code](https://claude.com/claude-code)
- 約 10GB 空位（Blender、Whisper 模型、出片）

唔使識寫程式：裝好之後同 Claude 講「用 what-if skill 開第一條片，題目係……」，佢會一站一站帶你行，到要你揀題、改稿、錄音、睇片嘅位先停低問你。

## 安裝（約 30 分鐘）

詳細步驟：[references/setup.md](references/setup.md)。簡單版：

```bash
git clone https://github.com/ronaldtsecf/whatif-chem-animation.git ~/whatif-chem-animation
mkdir -p ~/.claude/skills && ln -s ~/whatif-chem-animation ~/.claude/skills/whatif-chem-animation
brew install --cask blender
brew install ffmpeg whisper-cpp fribidi python@3.14
```

跟住開 Claude Code，講：「幫我跟 whatif-chem-animation 嘅 setup.md 裝好同跑自檢。」

## 先試示範集

```bash
~/whatif-chem-animation/scripts/new_episode.sh ep01-demo --from-example
cd ~/whatif-videos/ep01-demo/shots && ./render_all.sh
cd ../post && ~/whatif-videos/venv/bin/python build.py --novoice
```

大約 10 分鐘後，你會喺 `~/whatif-videos/ep01-demo/post/out/` 見到「鈉掉落維港」嘅冇旁白預覽片。

## 入面有乜

| 位置 | 內容 |
|---|---|
| `SKILL.md` | 成條流程（19 站：揀題 → 事實階梯 → 稿 → 錄音 → 砌鏡頭 → 後製 → 審片 → 出片） |
| `references/` | 安裝、程式說明、審查清單、風格決定同踩過嘅坑、批量做法 |
| `scripts/engine/` | 共用程式庫：公仔（17 個動作、18 個表情）、搞笑道具同路人、維港／茶餐廳／港鐵車廂／實驗室／足球場場景、鈉／火／爆炸／乾冰特效、逐格安全檢查、Whisper 對時間、字幕同混音 |
| `examples/ep01-sodium-harbour/` | 完整示範集：八個鏡頭嘅程式、字幕稿、後製設定（程式註解提到嘅 ep02、ep06 係原作者其他集，冇附喺度；佢哋加嘅場景同道具已經喺共用庫） |
| `assets/sfx-real/` | 27 粒聲效＋1 首音樂嘅清單（聲檔要自己由 Mixkit 下載，見下面） |

## 授權

- 程式同文件：MIT（見 [LICENSE](LICENSE)），隨便用、隨便改。
- **聲效同音樂唔喺呢個 repo**：Mixkit 免費授權容許混入你自己嘅片（包括商用），但唔准單獨再分發聲檔，所以 `scripts/sfx_fetch.sh` 會由 Mixkit 官網幫你自己下載。詳情：[assets/sfx-real/SOURCES.md](assets/sfx-real/SOURCES.md)。
- 示範集「鈉掉落維港」嘅旁白稿同鏡頭係原作者作品，可以拎嚟學、拎嚟改；請唔好原條照出。

## 安全

片入面嘅化學反應好多都好危險。呢套流程預設：全片長期出「危險，唔好試」、老師示範份量嗰級出「只限老師喺實驗室示範」、家居危險混合（例如漂白水撈潔廁劑）唔出份量同步驟、危險化學品唔准近公仔口面。出片前請自己再審一次。

---

**English summary.** A Claude Code skill for making short, vertical, comedic 3D "what-if" chemistry videos ("What if you dropped sodium into Victoria Harbour?"). Claude writes Python that drives Blender to build every shot procedurally (no AI video generation), the teacher records the narration, and the pipeline handles cutting retakes, Whisper-based timing, Cantonese subtitles, sound effects, loudness, and frame-by-frame safety checks. Docs are in Cantonese. Code is MIT; Mixkit sound files are not redistributed — `scripts/sfx_fetch.sh` downloads them from Mixkit for each user.
