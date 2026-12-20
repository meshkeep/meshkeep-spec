import sys, time, json
sys.path.insert(0, ".")
from jlib import *
path, kind, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
p, h = open_when_up(path, kind)
print("hello", h, flush=True)
prev = h
t0 = time.time()
sent = 0
for i in range(n):
    r0 = p.replies
    p.report(); sent += 1
    e = time.time() + 2
    while p.replies == r0 and time.time() < e:
        p.pump(0.01)
    if i % 3 == 2:
        h2 = p.hello()
        if h2 is None:
            print("no hello", flush=True); continue
        if h2[1] != prev[1] or h2[0] != prev[0]:
            print("ROTATE/CHANGE at cmd", i, "before", prev, "after", h2, flush=True)
        prev = h2
print("end", prev, "cmds", sent, "secs %.1f" % (time.time() - t0))
p.close()
