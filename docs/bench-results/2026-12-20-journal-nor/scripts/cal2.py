import sys, time
sys.path.insert(0, ".")
from jlib import *
# usage: cal2.py PORT : reset, then stream until the first sequence moves; print boot hello, next at the move
path = sys.argv[1]
p, h = open_when_up(path, "heltec")
p.kill(); p.close(); time.sleep(4)
p, h0 = open_when_up(path, "heltec")
print("boot hello", h0, flush=True)
t0 = time.time(); prev = h0; cmds = 0
while time.time() - t0 < 120:
    r0 = p.replies
    p.report(); cmds += 1
    e = time.time() + 2
    while p.replies == r0 and time.time() < e:
        p.pump(0.01)
    h = p.hello()
    if h and h[1] != prev[1]:
        print("MOVE after cmds", cmds, "events since boot hello", h[2] - h0[2], "hello", h, "secs %.1f" % (time.time() - t0), flush=True)
        break
    prev = h or prev
p.close()
