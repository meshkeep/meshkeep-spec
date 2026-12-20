#!/usr/bin/env python3
"""200-message soak against a Meshkeep companion. usage: soak.py PORT CHANNEL_HEX N SPACING_S OUTDIR"""
import re, subprocess, sys, time, os, json
port, ch, n, spacing, out = sys.argv[1], sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
os.makedirs(out, exist_ok=True)
log = open(os.path.join(out, "soak.log"), "a")
def say(s):
    line = time.strftime("%H:%M:%S ", time.gmtime()) + s
    log.write(line + "\n"); log.flush(); print(line, flush=True)
def run(args, timeout=120):
    return subprocess.run(["./mkhost", "radio"] + args + ["--port", port], capture_output=True, text=True, timeout=timeout)
def hello():
    r = run(["hello"]).stdout
    g = lambda k: re.search(r"^%s (\S+)" % k, r, re.M)
    return g("journal").group(1), int(g("next sequence").group(1))
def status():
    r = run(["status"]).stdout
    d = {}
    for k in ("outbox messages", "heap budget", "heap used", "heap peak", "faults", "last error"):
        m = re.search(r"^%s (\S+)" % k, r, re.M)
        d[k] = m.group(1) if m else None
    return d
jid, cur = hello()
say("start journal %s next %d status %s" % (jid, cur, json.dumps(status())))
counts = {"queued": 0, "sent": 0, "stored": 0}
refused = 0
errors = 0
peak_seen = 0
t_next = time.time()
for i in range(1, n + 1):
    ref = "%02x%02x" % (i >> 8, i & 255) + "00" * 10
    t0 = time.time()
    r = run(["send", "--channel", ch, "--text", "soak %03d" % i, "--ref", ref])
    res = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
    if "ok" not in res[0]:
        errors += 1
        say("send %d: %s" % (i, res[0]))
    if i % 10 == 0 or i == n:
        w = run(["watch", "--from", "%s:%d" % (jid, cur), "--for", "6"], timeout=200)
        for l in w.stdout.splitlines():
            m = re.match(r"cursor (\S+):(\d+)", l)
            if m:
                jid, cur = m.group(1), int(m.group(2))
            if l.startswith("gap"):
                say("GAP: " + l)
            if re.search(r": queued$", l) or " queued " in l:
                counts["queued"] += 1
            if re.search(r": sent$", l):
                counts["sent"] += 1
            if re.search(r": stored \d+$", l):
                counts["stored"] += 1
        st = status()
        peak_seen = max(peak_seen, int(st["heap peak"] or 0))
        say("sent %d  events queued %d sent %d stored %d  status %s" % (i, counts["queued"], counts["sent"], counts["stored"], json.dumps(st)))
    # one message every `spacing` seconds
    t_next += spacing
    time.sleep(max(0, t_next - time.time()))
st = status()
say("done %d sends, %d send errors; final status %s; peak seen %d" % (n, errors, json.dumps(st), peak_seen))
