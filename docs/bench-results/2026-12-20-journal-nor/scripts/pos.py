import sys, time
sys.path.insert(0, ".")
from jlib import *
# usage: pos.py PORT TARGET_IDX : stream ReportState (3 events each) until next - boot_next is about TARGET_IDX
path, target = sys.argv[1], int(sys.argv[2])
p, h0 = open_when_up(path, "heltec")
n0 = h0[2]
need = max(0, (target - 2) // 3)
for i in range(need):
    r0 = p.replies
    p.report()
    e = time.time() + 2
    while p.replies == r0 and time.time() < e:
        p.pump(0.005)
h = p.hello()
print("pos boot_hello", h0, "cmds", need, "hello", h, "idx", h[2] - n0, flush=True)
p.close()
