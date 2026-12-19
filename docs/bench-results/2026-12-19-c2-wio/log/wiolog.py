#!/usr/bin/env python3
"""Reboot the Wio companion (CMD_REBOOT frame) and log its USB serial text
from as early in the boot as the port can be reopened.
usage: wiolog.py PORT SECS [--no-reboot]"""
import sys, os, time, serial, datetime
port, secs = sys.argv[1], float(sys.argv[2])
reboot = "--no-reboot" not in sys.argv
def ts(): return datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3]
def emit(b):
    t = b.decode("ascii", "backslashreplace")
    print("%s %s" % (ts(), t), flush=True)
if reboot:
    s = serial.Serial(port, 115200, timeout=0.2)
    f = bytes([19]) + b"reboot"
    s.write(b"<" + bytes([len(f), 0]) + f); s.flush(); time.sleep(0.3)
    try: s.close()
    except Exception: pass
    print("%s # reboot sent" % ts(), flush=True)
    while os.path.exists(port): time.sleep(0.01)
end = time.time() + secs
s = None
while time.time() < end and s is None:
    try:
        s = serial.Serial(port, 115200, timeout=0.1); s.dtr = True
        print("%s # port open" % ts(), flush=True)
    except Exception:
        time.sleep(0.02)
buf = b""
while time.time() < end:
    try: d = s.read(4096)
    except Exception as e:
        print("%s # read error %s" % (ts(), e), flush=True); break
    if d:
        buf += d
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            emit(line.rstrip(b"\r"))
if buf: emit(buf)
