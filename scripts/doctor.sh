#!/bin/zsh
# 自檢：逐項印 ✅／❌。唔裝任何嘢；缺乜就跟 references/setup.md 補。
SK=${0:A:h}
source $SK/env.sh
ok() { echo "✅ $1"; }; bad() { echo "❌ $1"; FAIL=1; }
FAIL=0
[ -n "$B" ] && [ -x "$B" ] && ok "Blender：$($B --version 2>/dev/null | head -1)" || bad "Blender 搵唔到（brew install --cask blender，或者設 BLENDER=<路徑>）"
if command -v ffmpeg >/dev/null; then
  for f in loudnorm ebur128 atempo silenceremove; do
    ffmpeg -hide_banner -filters 2>/dev/null | grep -q " $f " && ok "ffmpeg 濾鏡 $f" || bad "ffmpeg 冇 $f"
  done
else bad "ffmpeg 搵唔到（brew install ffmpeg）"; fi
command -v ffprobe >/dev/null && ok "ffprobe" || bad "ffprobe 搵唔到"
WCLI=${WHISPER_CLI:-$(command -v whisper-cli)}
warn() { echo "⚠️  $1"; }
# Whisper 只係錄咗音先要：缺咗只出 ⚠️，唔當失敗
[ -n "$WCLI" ] && [ -x "$WCLI" ] && ok "whisper-cli（$WCLI）" || warn "whisper-cli 搵唔到（brew install whisper-cpp）；錄音之後先要"
WMODEL=${WHISPER_MODEL:-$WHATIF_HOME/models/ggml-large-v3.bin}
[ -f "$WMODEL" ] && ok "Whisper 模型（$WMODEL）" || warn "Whisper 模型 $WMODEL 冇（見 references/setup.md 第 3 步）；錄音之後先要"
FONT=${WHATIF_FONT:-~/Library/Fonts/NotoSansHK-VariableFont_wght.ttf}
[ -f "$FONT" ] && ok "中文字體（$FONT）" || bad "$FONT 冇（Google Fonts 免費下載 Noto Sans HK，見 references/setup.md）"
if [ -n "$PY" ] && [ -x "$PY" ]; then
  $PY -c "from PIL import features; import numpy, scipy, fontTools; assert features.check('raqm')" 2>/dev/null \
    && ok "Python 套件（$PY）：numpy、scipy、Pillow＋raqm、fontTools" || bad "Python 套件唔齊或者冇 raqm（$PY；brew install fribidi；pip install -r $SK/requirements.txt）"
else bad "冇 Python（python3 -m venv \$WHATIF_HOME/venv）"; fi
# 真聲效庫：唔齊唔算 ❌，出片會自動用返程式合成聲
if [ -n "$PY" ] && [ -x "$PY" ]; then
  if $PY $SK/engine/post/sfx_real.py --verify --quiet 2>/dev/null; then ok "真聲效庫齊（$WHATIF_HOME/sfx-real）"
  else echo "⚠️  真聲效庫未齊：出片會用程式合成聲頂住。想用真聲效跑 $SK/sfx_fetch.sh"; fi
fi
[ -d $SK/engine/frame ] && ok "共用程式庫 $SK/engine" || bad "共用程式庫唔齊"
mkdir -p $WHATIF_HOME && ok "工作夾 $WHATIF_HOME"
[ $FAIL = 0 ] && echo "全部 OK" || { echo "有 ❌，跟 references/setup.md 補"; exit 1; }
