# 每個 shell script 開頭 source 呢個檔：揀 Python、Blender、工作夾。全部可以用環境變數蓋過。
WHATIF_HOME=${WHATIF_HOME:-~/whatif-videos}
export WHATIF_HOME
PY=${PY:-$WHATIF_HOME/venv/bin/python}
[ -x "$PY" ] || PY=$(command -v python3)
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
[ -x "$BLENDER" ] || BLENDER=$(command -v blender)
B=$BLENDER
