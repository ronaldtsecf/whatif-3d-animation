#!/bin/zsh
# 出晒鏡頭：每個鏡頭全格 PNG（解像度跟 timing.json render_res，或者 RES=1080x1920 ./render_all.sh）→ out/shot_N.mp4
# 用法：./render_all.sh            （全部八個，3 個一齊跑）
#       ./render_all.sh 3 5        （淨係重出第 3、5 個）
# 低優先（nice）同每個 Blender 限 3 條 thread。之後跑 ../post/build.py --novoice（或者有旁白就 build.py）出片。
cd "$(dirname "$0")"
B=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
[ -x "$B" ] || B=$(command -v blender)
./make_shots.sh || exit 1
if [ $# -gt 0 ]; then SHOTS=($@); else SHOTS=(0 1 2 3 4 5 6 7); fi
RESARG=(); [ -n "$RES" ] && RESARG=(--res $RES)
mkdir -p out
T0=$(date +%s)
one() {
  local s=$1 t=$(date +%s)
  [ -d out/shot_$s ] && rm -rf out/shot_$s
  nice -n 10 $B -b -t ${THREADS:-3} -P shots.py -- --shot $s $RESARG 2>&1 | grep -E "BUILD|RENDER shot|Error|Traceback"
  ffmpeg -loglevel error -y -framerate 24 -i out/shot_$s/f_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 out/shot_$s.mp4
  echo "shot $s 用咗 $(( $(date +%s) - t ))s" | tee -a out/render_log.txt
}
for s in $SHOTS; do
  one $s &
  while [ $(jobs -r | wc -l) -ge 3 ]; do sleep 2; done
done
wait
echo "全部用咗 $(( $(date +%s) - T0 ))s" | tee -a out/render_log.txt
