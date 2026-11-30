#!/bin/zsh
# 卡位審計：逐個鏡頭 build（唔 render）＋逐格記座標 → _audit/<tag>/；之後 python3 audit_report.py <tag>
# 用法：./audit_all.sh after [鏡頭...]
cd "$(dirname "$0")"
B=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
[ -x "$B" ] || B=$(command -v blender)
./make_shots.sh || exit 1
TAG=${1:-now}; shift
if [ $# -gt 0 ]; then SHOTS=($@); else SHOTS=(0 1 2 3 4 5 6 7); fi
for s in $SHOTS; do
  nice -n 10 $B -b -t 2 -P shots.py -- --shot $s --py audit_hook.py --audit-tag $TAG --norender 2>&1 | grep -E "AUDIT|Error|Traceback" &
  # 每次最多 4 個一齊跑
  while [ $(jobs -r | wc -l) -ge 4 ]; do sleep 1; done
done
wait
