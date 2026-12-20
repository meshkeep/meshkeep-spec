cd ~/meshkeep-bench/s19c
mkdir -p reboots; : > reboots/loop.tsv
for i in $(seq 1 100); do
  ~/esp-venv/bin/python rtsreset.py /dev/ttyUSB0
  sleep 4
  out=$(./mkhost radio hello --no-clock --port /dev/ttyUSB0 2>&1 | tr "\n" " ")
  echo "$i $(date -u +%T) $out" >> reboots/loop.tsv
done
echo done >> reboots/loop.tsv
