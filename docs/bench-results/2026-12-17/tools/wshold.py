#!/usr/bin/env python3
"""Open N /mk WebSockets, send HELLO on each, answer pings, hold for SECS, close.
usage: wshold.py N SECS [host]"""
import sys, time, select, struct, datetime
sys.argv += [] ; n, secs = int(sys.argv[1]), float(sys.argv[2])
host = sys.argv[3] if len(sys.argv) > 3 else "192.168.4.1"
sys.argv = [sys.argv[0], host, "0"]
import importlib.util
spec = importlib.util.spec_from_file_location("w", __file__.replace("wshold.py", "wstest_lib.py")); w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
HELLO = bytes([0xD0, 0x01, 0x01]) + b"MK" + bytes([1, 1, 173])
socks = [w.open_ws("ws%d" % (i + 1)) for i in range(n)]
for i, s in enumerate(socks):
    w.send_frame(s, 2, HELLO)
    op, p = w.read_frame(s)
    w.log("ws%d" % (i + 1), "hello reply op", op, "len", len(p))
end = time.time() + secs
while time.time() < end:
    r, _, _ = select.select(socks, [], [], 1.0)
    for s in r:
        op, p = w.read_frame(s)
        if op == 9: w.send_frame(s, 0xA, p)
w.log("closing")
for s in socks:
    w.send_frame(s, 8, struct.pack(">H", 1000)); s.close()
