# 安裝同首跑清單（macOS）

> 原作者喺 Apple Silicon Mac（M 系列）實跑過。Windows／Linux 未試：Blender、ffmpeg、whisper.cpp 都有對應版本，但 shell script 用 zsh 寫，要自己改。
> 標 👤 嘅步驟要你自己做（要密碼、要下載、或者要開 app）；其餘可以叫 Claude 做。

## 0. 攞 repo

```bash
git clone https://github.com/ronaldtsecf/whatif-chem-animation.git ~/whatif-chem-animation
```

想 Claude Code 自動識得呢個 skill：將個夾連結入 skill 夾（新開對話就會見到）：

```bash
mkdir -p ~/.claude/skills && ln -s ~/whatif-chem-animation ~/.claude/skills/whatif-chem-animation
```

## 1. 裝工具（👤 喺終端機打）

未有 Homebrew 先跟 https://brew.sh 裝。

```bash
brew install --cask blender
brew install ffmpeg whisper-cpp fribidi python@3.14
```

- Blender：用 5.x（原作者用 5.3）。第一次喺 Finder 開一次 Blender，等 macOS 問完「確定開啟」。
- `fribidi`：字幕排中文（Pillow 嘅 raqm 排字引擎）要用。
- Blender 唔喺 `/Applications/Blender.app`：設 `export BLENDER=<Blender 執行檔路徑>`。

## 2. 工作夾同 Python 環境

所有集、聲效、模型預設放 `~/whatif-videos/`（想放第二度：`export WHATIF_HOME=<夾>`，寫入 `~/.zshrc`）。

```bash
mkdir -p ~/whatif-videos
$(brew --prefix)/bin/python3.14 -m venv ~/whatif-videos/venv
~/whatif-videos/venv/bin/pip install -r ~/whatif-chem-animation/scripts/requirements.txt
~/whatif-videos/venv/bin/python -c "from PIL import features; print('raqm', features.check('raqm'))"
```

要見到 `raqm True`；`False` 即係 fribidi 冇裝好。所有 script 會自動用 `~/whatif-videos/venv/bin/python`（想用第二個：`export PY=<python 路徑>`）。

## 3. Whisper 模型（👤 約 3GB，只係錄咗音先要）

由 whisper.cpp 官方 Hugging Face 頁（`ggerganov/whisper.cpp`）下載 `ggml-large-v3.bin`，放：

```text
~/whatif-videos/models/ggml-large-v3.bin
```

（或者 `export WHISPER_MODEL=<路徑>`。）原作者量過嘅聽錯規律係用完整 large-v3，唔好用 turbo 版頂替。

## 4. 字體（👤）

字幕同標籤用 **Noto Sans HK 可變字重版**（免費，Google Fonts「Noto Sans HK」下載包入面嘅 variable 檔），檔名要係 `NotoSansHK-VariableFont_wght.ttf`，放 `~/Library/Fonts/`。想用第二隻字：`export WHATIF_FONT=<字體路徑>`。

## 5. 真聲效庫（可選，一句指令）

```bash
~/whatif-chem-animation/scripts/sfx_fetch.sh
```

由 Mixkit 官網下載 28 個免費聲效同音樂原檔（約 50MB），對 sha256，再剪成出片用嘅檔，放 `~/whatif-videos/sfx-real/`。要見到「出片用 28/28 個有」。

- **授權**：Mixkit 免費授權容許你將聲混入自己嘅片（包括商用、社交平台），但**唔准將聲檔單獨再分發**，所以呢個 repo 唔附聲檔、每個人自己下載；你都唔好將 `sfx-real/` 夾公開分享。詳情見 [SOURCES.md](../assets/sfx-real/SOURCES.md)。
- 唔跑呢步都出到片：畫面入面嘅聲（落水、爆炸、嘶嘶）會用程式合成聲頂住，冇背景音樂。

## 6. 自檢同煙霧測試

```bash
~/whatif-chem-animation/scripts/doctor.sh
~/whatif-chem-animation/scripts/smoke_test.sh
```

- `doctor.sh` 逐項印 ✅／❌／⚠️。⚠️ 唔算失敗：Whisper 錄音之後先要，聲效庫唔齊會用合成聲頂住。
- `smoke_test.sh` 用示範集開一個 `_smoke` 集，build 晒八個鏡頭、逐格檢查，格數要同 `smoke_baseline.json` 一樣，約 1 至 2 分鐘。全部過先算裝好。

## 7. 出第一條冇旁白預覽（約 10 至 15 分鐘）

```bash
~/whatif-chem-animation/scripts/new_episode.sh ep01-demo --from-example
cd ~/whatif-videos/ep01-demo/shots && ./render_all.sh
cd ../post && ~/whatif-videos/venv/bin/python build.py --novoice
```

出嚟喺 `~/whatif-videos/ep01-demo/post/out/ep01_冇旁白預覽.mp4`（720p；冇旁白、冇字幕，其他字層同聲效照出）。M 系列 Mac 八個鏡頭 720p 大約 5 至 10 分鐘。

想試有旁白：自己照 `ep01-demo/script.md` 讀一次錄音，跟 [engine.md 第 5 節](engine.md#5-錄完音到預覽一張清單) 做。

## 8. 撞到嘅問題

- **brew 搵唔到 `whisper-cpp`**：試 `brew install whisper.cpp`（兩個名都用過）。
- **系統 `python3` 太新，套件裝唔到**：照第 2 步用 Homebrew 嘅 `python3.14` 開 venv。
- **Blender 不停印「Shadow buffer full」**：唔使理，畫面冇影響。
- **1080p 成片大過 50MB**：正常；要傳手機先另出 720p 版。
