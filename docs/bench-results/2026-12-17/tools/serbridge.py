#!/usr/bin/env python3
"""Hold a serial port open (opening resets ESP32 boards), log every line with a UTC
timestamp, and send each line written to FIFO as a CLI command.
usage: serbridge.py PORT LOG FIFO"""
import sys, os, serial, datetime, select
port, logp, fifo = sys.argv[1:4]
if not os.path.exists(fifo): os.mkfifo(fifo)
s = serial.Serial(port, 115200, timeout=0)
log = open(logp, "a", buffering=1)
def ts(): return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3]
fd = os.open(fifo, os.O_RDWR | os.O_NONBLOCK)
buf = b""; cbuf = b""
log.write("%s # bridge open %s\n" % (ts(), port))
while True:
    r, _, _ = select.select([s.fileno(), fd], [], [], 1.0)
    if s.fileno() in r:
        d = s.read(4096)
        if d == b"" and not s.in_waiting:
            pass
        buf += d
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            log.write("%s < %s\n" % (ts(), line.rstrip(b"\r").decode("ascii", "backslashreplace")))
    if fd in r:
        cbuf += os.read(fd, 4096)
        while b"\n" in cbuf:
            c, cbuf = cbuf.split(b"\n", 1)
            log.write("%s > %s\n" % (ts(), c.decode("ascii", "backslashreplace")))
            s.write(c + b"\r")
