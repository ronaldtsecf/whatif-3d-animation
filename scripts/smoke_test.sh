#!/bin/zsh
# 煙霧測試：證明共用庫冇搬壞／新機郁得。用示範集 ep01 嘅鏡頭，喺 $WHATIF_HOME/_smoke/ 開新集。
# 用法：smoke_test.sh            （第 3 級 --check＋6 格快睇＋全部鏡頭 --check＋後製 import）
#       smoke_test.sh --keep     （做完唔清走 _smoke）
SK=${0:A:h}
source $SK/env.sh
ROOT=$WHATIF_HOME
SM=$ROOT/_smoke
[ -e $SM ] && rm -rf $SM
$SK/new_episode.sh _smoke --from-example || exit 1
cd $SM/shots
FAIL=0
# 1. 集夾唔可以有共用庫嘅檔（要由 engine import）
for f in mascot.py mascot_extra.py comedy.py harbour.py fx.py; do [ -e $f ] && { echo "❌ 集夾有 $f（應該由 engine import）"; FAIL=1; }; done
# 2. 第 3 級：build＋--check
OUT=$($B -b -P shots.py -- --shot 3 --check 2>&1)
echo "$OUT" | grep -E "BUILD|CHECK|Error|Traceback" | head -8
echo "$OUT" | grep -q "Traceback" && { echo "❌ 第 3 級 build 出錯"; FAIL=1; }
echo "$OUT" | grep -q "BUILD shot 3" && echo "✅ 第 3 級 build 到" || { echo "❌ 第 3 級 build 唔到"; FAIL=1; }
# 證明用緊 engine 嘅 mascot
$B -b --python-expr "import sys; sys.argv=['x','--','--shot','3']; exec(open('shots.py').read().split('def main():')[0]); import mascot; print('MASCOT_FROM', mascot.__file__)" 2>/dev/null | grep MASCOT_FROM
# 3. 6 格快睇
$B -b -P shots.py -- --shot 3 --quick 6 2>&1 | grep -E "QUICK|Traceback" | head -3
n=$(ls _quick/shot_3/*.png 2>/dev/null | wc -l | tr -d ' ')
[ "$n" = 6 ] && echo "✅ 快睇 6 格：$SM/shots/_quick/shot_3/" || { echo "❌ 快睇得 $n 格"; FAIL=1; }
# 4. 全部鏡頭 build＋--check，問題格數要同基準一樣（基準＝示範集原本程式自己跑出嚟嘅數，唔係 0）
BASE=$SK/smoke_baseline.json
for s in $(python3 -c "import json;print(' '.join(sorted(json.load(open('timing.json'))['shots'],key=int)))"); do
  r=$($B -b -P shots.py -- --shot $s --check 2>&1)
  got=$(echo "$r" | sed -n "s/^CHECK shot $s: \([0-9]*\) 格有問題.*/\1/p")
  want=$(python3 -c "import json;print(json.load(open('$BASE'))['check'].get('$s',''))" 2>/dev/null)
  if echo "$r" | grep -q Traceback || [ -z "$got" ]; then echo "❌ 鏡頭 $s build 唔到"; echo "$r" | grep -A5 Traceback | head -8; FAIL=1
  elif [ -n "$want" ] && [ "$got" != "$want" ]; then echo "❌ 鏡頭 $s check $got 格，基準 $want 格"; FAIL=1
  else echo "✅ 鏡頭 $s build＋check（$got 格，基準 ${want:-未記}）"; fi
done
# 5. 後製工具 import（唔出片）
cd ../post
WHATIF_POST=$PWD $PY -c "
import sys, os; sys.path.insert(0, os.path.expanduser('$SK/engine/post'))
import align, fit_timing, script_text, sfx_synth, sfx_real
print('POST_FROM', os.path.dirname(align.__file__)); print('POST_DIR', fit_timing.HERE)" && echo "✅ 後製工具 import 到" || { echo "❌ 後製工具 import 唔到"; FAIL=1; }
# 6. 真聲效：集 config 有 sfx_real、對應表讀到；缺檔只係警告（出片會用返合成）
WHATIF_POST=$PWD $PY -c "
import sys, os, json; sys.path.insert(0, os.path.expanduser('$SK/engine/post'))
import sfx_real
c = sfx_real._exp(json.load(open('config.json', encoding='utf-8')))
r = sfx_real.load(c); assert r is not None, 'config 冇開 sfx_real'
assert sfx_real.load(c, force_off=True) is None
n = len(r.kinds) + len(r.extra)
print(f'SFX_REAL {n - len(r.missing)}/{n} 粒有檔，音樂 {r.music_cfg[\"label\"]}', '（缺：' + ', '.join(r.missing) + '，會用返合成）' if r.missing else '')
" && echo "✅ 真聲效設定讀到（--synth 切得返全合成）" || { echo "❌ 真聲效設定讀唔到"; FAIL=1; }
[ "$1" = "--keep" ] || { cd $ROOT && rm -rf $SM; }
[ $FAIL = 0 ] && echo "煙霧測試全部過" || { echo "煙霧測試有 ❌"; exit 1; }
