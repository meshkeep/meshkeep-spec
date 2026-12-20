cd ~/meshkeep-bench/s19c
while read n s o j; do
  [ "$n" = trial ] && continue
  [ $n -lt 21 ] && continue
  t=$(printf t%02d $n)
  target=$(python3 -c "print(219 - round(0.0686*$o) + ($j))")
  sleep 3
  echo "$t target_idx $target" >> runs/switch.log
  ~/esp-venv/bin/python pos.py /dev/ttyUSB0 $target >> runs/switch.log 2>&1
  ./mkhost bench c3 --bench benchC3.toml --invite-file invite.txt --rts-seed $s --transmit --out runs/$t > runs/$t.console 2>&1
  echo "$t exit $?" >> runs/switch.log
done < seeds.txt
echo done >> runs/switch.log
