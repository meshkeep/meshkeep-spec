import sys, struct, time
sys.path.insert(0, ".")
from jlib import *
path, kind, jid, cur = sys.argv[1], sys.argv[2], int(sys.argv[3], 16), int(sys.argv[4])
p, h = open_when_up(path, kind)
print("hello", h)
p.last.pop(6, None)
p.send(p.mk(0x06, struct.pack("<II", jid, cur)), wait=1.5)
r = p.last.get(6)
print("read_events reply body", None if r is None else (len(r), r[:40].hex()))
# dump all frames seen as raw text too
p.send(p.mk(0x06, struct.pack("<II", jid, cur)), wait=1.5)
for f in getattr(p, "frames", []):
    if f[:1] == b"\xd0":
        print("push", f[:14].hex(), len(f))
    else:
        print("frame", f[:16].hex(), len(f))
p.close()
