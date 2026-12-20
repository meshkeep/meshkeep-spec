#!/usr/bin/env python3
"""One S19 interruption trial. A RESET, not a power cut.
usage: trial.py PORT KIND MODE DELAY_MS OUTFILE   (KIND heltec|wio, MODE app|rot)
"""
import json, re, subprocess, sys, threading, time
sys.path.insert(0, ".")
from jlib import *

path, kind, mode, delay_ms, out = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]
res = {"kind": kind, "mode": mode, "delay_ms": delay_ms, "t_start": time.strftime("%FT%TZ", time.gmtime())}


def settle(p, secs):
    p.pump(secs)


p, h = open_when_up(path, kind)
if h is None:
    res["verdict"] = "FAIL"; res["why"] = "radio did not answer before the trial"
    open(out, "w").write(json.dumps(res) + "\n"); print(json.dumps(res)); sys.exit(1)
if "--no-prereset" not in sys.argv:
    # clean reset while idle: a journal left damaged by an earlier trial is replaced at this boot,
    # so each trial starts from a journal the firmware accepted at boot
    p.kill(); p.close(); time.sleep(4)
    p, h = open_when_up(path, kind)
    if h is None:
        res["verdict"] = "FAIL"; res["why"] = "radio did not answer after the pre-trial reset"
        open(out, "w").write(json.dumps(res) + "\n"); print(json.dumps(res)); sys.exit(1)
    res["prereset"] = True
res["start"] = h
if mode == "rot":
    # bring the journal to 25-60 events short of a rotation. The file switch happens when next
    # sequence minus first sequence reaches two files' worth of events (1002 on the Heltec; the
    # Wio value is passed in), measured in the earlier pass, see README.
    span = int(sys.argv[6])
    per = 19.0
    for it in range(14):
        j, f, n = h
        short = f + span - n
        res['short_trace'] = res.get('short_trace', []) + [short]
        if 2 <= short <= 21:
            break
        need = short - 11.5 if short > 21 else short + span // 2 - 11.5
        k = max(1, int(round(need / per)))
        n_before = n
        for _ in range(k):
            p.report(); p.pump(0.02)
        settle(p, 1.5 + k * 0.1)
        h2 = p.hello()
        if h2 is None:
            p.close(); time.sleep(2); p, h2 = open_when_up(path, kind)
        if h2[2] > n_before and k > 0 and h2[1] == f:
            per = max(2.0, (h2[2] - n_before) / k)
        h = h2
    res["positioned"] = h
    res["position_iterations"] = it + 1
j0, f0, n0 = h
res["j0"], res["f0"], res["n0"] = "%08x" % j0, f0, n0
fired = {}


def killer():
    time.sleep(delay_ms / 1000.0)
    fired["t"] = time.time()
    p.kill()


t_stream = time.time()
threading.Thread(target=killer, daemon=True).start()
cmds = 0
while time.time() - t_stream < 12:
    if "t" in fired and time.time() > fired["t"] + 0.3:
        break
    try:
        p.report(); cmds += 1; p.pump(0.02)
    except Exception as e:
        res["stream_err"] = str(e); break
res["cmds_before_end"] = cmds
res["reset_fired"] = "t" in fired
p.close()
time.sleep(4)
p2, h1 = open_when_up(path, kind, timeout=90)
if h1 is None:
    res["verdict"] = "FAIL"; res["why"] = "radio did not answer after the reset"
    open(out, "w").write(json.dumps(res) + "\n"); print(json.dumps(res)); sys.exit(1)
j1, f1, n1 = h1
res["boot_text"] = [l for l in bytes(p2.text).decode("ascii", "replace").splitlines() if "meshkeep:" in l][:6]
res["j1"], res["f1"], res["n1"] = "%08x" % j1, f1, n1
p2.close()
time.sleep(1)
att_log = []
lines = []
seqs = []
gap = []
cur = n0
rc = 0
err = ""
for attempt in range(4):
    w = subprocess.run(["./mkhost", "radio", "watch", "--port", path, "--from", "%08x:%d" % (j0, cur), "--for", "10"],
                       capture_output=True, text=True, timeout=180)
    rc = w.returncode
    err = (err + " | " if err else "") + ("attempt %d rc %d: " % (attempt + 1, rc)) + w.stderr.strip()[:300]
    att_log.append((cur, w.returncode, len(w.stdout.splitlines()), w.stdout.splitlines()[-2:]))
    ls = w.stdout.splitlines()
    lines += ls
    seqs += [int(m.group(1)) for l in ls for m in [re.match(r"seq (\d+) ", l)] if m]
    gap += [l for l in ls if "gap" in l.lower() or l.startswith("GAP")]
    m = [re.match(r"cursor ([0-9a-f]+):(\d+)", l) for l in ls]
    m = [x for x in m if x]
    if gap and attempt == 0 and j1 != j0:
        break
    if m and int(m[-1].group(2)) >= n1 or not m:
        break
    cur = int(m[-1].group(2))
res["watch_attempts"] = attempt + 1
res["attempts"] = att_log
res["watch_rc"] = rc
res["watch_events"] = len(seqs)
res["watch_first"] = seqs[0] if seqs else None
res["watch_last"] = seqs[-1] if seqs else None
res["watch_gap_lines"] = gap[:2]
res["watch_stderr"] = err
consecutive = all(b == a + 1 for a, b in zip(seqs, seqs[1:]))
st = subprocess.run(["./mkhost", "radio", "status", "--port", path], capture_output=True, text=True, timeout=60).stdout
res["faults"] = re.search(r"^faults (0x[0-9a-f]+)", st, re.M).group(1) if re.search(r"^faults (0x[0-9a-f]+)", st, re.M) else None
res["last_error"] = re.search(r"^last error (-?\d+)", st, re.M).group(1) if re.search(r"^last error (-?\d+)", st, re.M) else None
why = []
if j1 == j0:
    res["outcome"] = "same journal"
    if n1 < n0:
        why.append("next sequence went backwards")
    if f1 > n0:
        why.append("journal first sequence past the cursor without GAP handling")
    start = n0 if n0 >= f1 else f1
    if gap and n0 >= f1:
        why.append("GAP reported for a cursor the journal still holds")
    if seqs and (seqs[0] != start or seqs[-1] != n1 - 1 or not consecutive):
        why.append("events not consecutive from %d to %d" % (start, n1 - 1))
    if not seqs and n1 > start:
        why.append("no events read though next sequence is past the cursor")
    if n0 < f1:
        res["outcome"] = "same journal, cursor rotated out (GAP, same ID)"
else:
    res["outcome"] = "new journal ID (recovery), GAP expected"
    if not gap:
        why.append("journal ID changed but the old cursor did not get GAP")
    if w.returncode not in (0,) and not gap:
        why.append("watch failed rc %d" % w.returncode)
if res["faults"] not in ("0x00", None) or res["last_error"] not in ("0", None):
    why.append("faults %s last error %s" % (res["faults"], res["last_error"]))
if not res["reset_fired"]:
    why.append("reset did not fire")
res["verdict"] = "FAIL" if why else "PASS"
res["why"] = "; ".join(why)
res["rotated_during"] = f1 > f0 and j1 == j0
open(out, "w").write(json.dumps(res) + "\n")
open(out + ".watch.txt", "w").write("\n".join((lines if res["verdict"] == "FAIL" else lines[:3] + ["..."] + lines[-3:])) + "\n" + st)
print(json.dumps(res))
