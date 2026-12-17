#!/usr/bin/env python3
"""Serial CLI helper for the Meshkeep bench: send commands, log everything with UTC timestamps.
usage: sercli.py PORT [--listen SECS] [--wait SECS] [--log FILE] [cmd ...]"""
import sys, time, serial, argparse, datetime
ap = argparse.ArgumentParser()
ap.add_argument("port"); ap.add_argument("--listen", type=float, default=1.0)
ap.add_argument("--wait", type=float, default=2.0); ap.add_argument("--log")
ap.add_argument("--baud", type=int, default=115200)
ap.add_argument("--no-reset", action="store_true")
ap.add_argument("cmds", nargs="*")
a = ap.parse_args()
s = serial.Serial()
s.port = a.port; s.baudrate = a.baud; s.timeout = 0.1
s.dtr = False; s.rts = False   # do not reset ESP32 on open
s.open()
log = open(a.log, "a") if a.log else None
buf = b""
def ts(): return datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3]
def out(line):
    l = "%s %s" % (ts(), line)
    print(l, flush=True)
    if log: log.write(l + "\n"); log.flush()
def pump(secs):
    global buf
    end = time.time() + secs
    while time.time() < end:
        d = s.read(4096)
        if d:
            buf += d
            while b"\n" in buf:
                line, buf = buf.split(b"\n", 1)
                out("< " + line.rstrip(b"\r").decode("ascii", "backslashreplace"))
pump(a.listen)
for c in a.cmds:
    out("> " + c)
    s.write(c.encode() + b"\r")
    pump(a.wait)
if buf: out("< " + buf.decode("ascii", "backslashreplace"))
