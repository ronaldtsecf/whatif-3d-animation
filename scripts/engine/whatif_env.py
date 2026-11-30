# 共用設定：全部路徑由環境變數揀，冇設就用預設值。Blender 入面同後製 Python 都 import 呢個檔。
#   WHATIF_HOME    工作夾（每集、聲效庫、模型）預設 ~/whatif-videos
#   WHISPER_CLI    whisper.cpp 嘅 whisper-cli，預設喺 PATH 搵
#   WHISPER_MODEL  Whisper 模型，預設 $WHATIF_HOME/models/ggml-large-v3.bin
#   WHATIF_FONT    中文字體，預設 ~/Library/Fonts/NotoSansHK-VariableFont_wght.ttf（Google Fonts 免費下載）
import os
import shutil

HOME = os.path.expanduser(os.environ.get("WHATIF_HOME", "~/whatif-videos"))
WHISPER = os.environ.get("WHISPER_CLI") or shutil.which("whisper-cli") or "/opt/homebrew/bin/whisper-cli"
MODEL = os.path.expanduser(os.environ.get("WHISPER_MODEL") or os.path.join(HOME, "models", "ggml-large-v3.bin"))
FONT = os.path.expanduser(os.environ.get("WHATIF_FONT") or "~/Library/Fonts/NotoSansHK-VariableFont_wght.ttf")
