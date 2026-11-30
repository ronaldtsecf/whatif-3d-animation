#!/bin/zsh
# 開新一集 What-if 片嘅工作夾（放喺 $WHATIF_HOME，唔放入呢個 repo）。
# 用法：new_episode.sh <集名>                例如 new_episode.sh ep02-漂白水潔廁
#       new_episode.sh <集名> --from-example  用示範集 ep01「鈉掉落維港」做起點（試跑、學習、煙霧測試用）
# 結果：$WHATIF_HOME/<集名>/{shots,post,voice}/＋episode.md；shots.py 已砌好。
set -e
SK=${0:A:h}
source $SK/env.sh
EP_NAME=$1
[ -z "$EP_NAME" ] && { sed -n 2,5p $0; exit 1; }
EP=$WHATIF_HOME/$EP_NAME
[ -e $EP ] && { echo "已經有 $EP，唔覆蓋"; exit 1; }
EX=${SK:h}/examples/ep01-sodium-harbour
ENGINE=$SK/engine
mkdir -p $EP/shots $EP/post $EP/voice
for f in $SK/template/shots/*.sh; do sed "s#__ENGINE__#$ENGINE#" $f > $EP/shots/${f:t}; chmod +x $EP/shots/${f:t}; done
sed "s#__ENGINE__#$ENGINE#" $SK/template/post/build.py > $EP/post/build.py
if [ "$2" = "--from-example" ]; then
  cp $EX/shots/_body.py $EX/shots/vignette.py $EX/shots/timing.json $EP/shots/
  cp $EX/post/config.json $EP/post/config.json
  cp $EX/script.md $EP/script.md
  SRC="示範集 ep01（$EX）"
else
  cp $SK/template/shots/_body.py $SK/template/shots/timing.json $EP/shots/
  sed -e "s#__EP__#$EP_NAME#g" $SK/template/post/config.json > $EP/post/config.json
  sed -e "s#<集名>#$EP_NAME#" $SK/template/script.md > $EP/script.md
  SRC="空白範本"
fi
cat > $EP/episode.md <<EOM
# $EP_NAME

- 開集：$(date +%Y-%m-%d)，起點：$SRC
- 共用程式庫：$ENGINE（唔好抄入嚟；要改就改共用庫，改完跑 scripts/smoke_test.sh）
- 字幕稿：$EP/script.md
- 而家去到：第 0 站（開集）
EOM
(cd $EP/shots && ./make_shots.sh)
echo "開咗 $EP"
