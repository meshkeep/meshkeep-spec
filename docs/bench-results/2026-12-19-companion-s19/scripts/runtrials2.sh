#!/bin/bash
# usage: runtrials2.sh PLATFORM PORT ROTSPAN START_MODE START_INDEX ; stops after the first FAIL
cd ~/meshkeep-bench/s19b
plat=$1; port=$2; span=$3; smode=$4; sidx=$5
PY=~/esp-venv/bin/python
started=0
for mode in app rot; do
  i=0
  for d in $(grep "^$plat $mode " times.txt | cut -d" " -f3-); do
    i=$((i+1))
    if [ $started = 0 ]; then
      if [ "$mode" = "$smode" ] && [ $i -eq $sidx ]; then started=1; else continue; fi
    fi
    n=$(printf %02d $i)
    $PY trial.py $port $plat $mode $d trials/$plat-$mode-$n.json $span > trials/$plat-$mode-$n.out 2>&1
    sleep 2
  done
done
echo done > trials/$plat.done
