cd ~/meshkeep-bench/s19c
for n in $(seq 2 20); do
  s=$((20261220 + n)); t=$(printf t%02d $n)
  sleep 3
  ./mkhost bench c3 --bench benchC3.toml --invite-file invite.txt --rts-seed $s --transmit --out runs/$t > runs/$t.console 2>&1
  echo "$t exit $?" >> runs/plain.log
done
echo done >> runs/plain.log
