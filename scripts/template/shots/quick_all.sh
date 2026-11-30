#!/bin/zsh
# 快睇：每個鏡頭抽 N 格細圖 + 檢查，4 個一齊跑
cd "$(dirname "$0")"
B=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
[ -x "$B" ] || B=$(command -v blender)
./make_shots.sh || exit 1
N=${1:-12}; shift
if [ $# -gt 0 ]; then SHOTS=($@); else SHOTS=(0 1 2 3 4 5 6 7); fi
for s in $SHOTS; do
  ( [ -d _quick/shot_$s ] && rm -rf _quick/shot_$s; nice -n 10 $B -b -t 2 -P shots.py -- --shot $s --quick $N 2>&1 | grep -E "QUICK|Error|Traceback" ;
    nice -n 10 $B -b -t 2 -P shots.py -- --shot $s --check 2>&1 | grep -E "CHECK|SAFETY|^  [0-9]" | head -24 ) > _quick/log_$s.txt &
  while [ $(jobs -r | wc -l) -ge 4 ]; do sleep 1; done
done
wait
for s in $SHOTS; do cat _quick/log_$s.txt; done
