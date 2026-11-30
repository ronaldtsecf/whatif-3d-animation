#!/bin/zsh
# 砌 shots.py：共用框架（engine/frame）＋呢集 _body.py。改鏡頭只改 _body.py，然後跑呢個（render_all／quick_all／audit_all 會自動跑）。
cd "$(dirname "$0")"
E=${WHATIF_ENGINE:-__ENGINE__}   # new_episode.sh 開集時換成真路徑
{ sed "s#@@ENGINE_PATH@@#$E#" $E/frame/_head.py; cat $E/frame/_parts_helpers.py _body.py $E/frame/_check.py $E/frame/_tail.py; } > shots.py
