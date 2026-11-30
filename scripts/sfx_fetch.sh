#!/bin/zsh
# 攞真聲效庫：由 Mixkit 官網逐粒下載原檔（每個用家自己下載，唔經呢個 repo 轉發），
# 對 sha256，再按 assets/sfx-real/catalog.json 剪好放去 $WHATIF_HOME/sfx-real/。
# Mixkit 授權：聲效同音樂可以免費混入你自己嘅片（包括商用、社交平台），但唔可以將聲檔單獨再分發。
# 用法：sfx_fetch.sh            （下載＋剪＋驗）
#       sfx_fetch.sh --verify   （淨係驗）
SK=${0:A:h}
source $SK/env.sh
if [ "$1" = "--verify" ]; then exec $PY $SK/engine/post/sfx_real.py --verify; fi
exec $PY $SK/engine/post/sfx_real.py --fetch
