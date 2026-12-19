#!/usr/bin/env python3
"""Reset-before-ack by hand on a Meshkeep USB companion: HELLO, SET_CLOCK,
Send(ref) on channel CH, REBOOT at once, then log the USB text for SECS.
usage: rba.py PORT CH_HEX SECS TEXT"""
import sys, os, time, serial, datetime, struct
port, ch, secs, text = sys.argv[1], int(sys.argv[2], 16), float(sys.argv[3]), sys.argv[4]
def ts(): return datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3]
def frame(b): return b"<" + struct.pack("<H", len(b)) + b
s = serial.Serial(port, 115200, timeout=0.2)
def tx(b, wait=0.4):
    s.write(frame(b)); s.flush(); time.sleep(wait); s.read(4096)
now = int(time.time())
tx(bytes([0x16, 0x03]))                                   # device query
tx(bytes.fromhex("01010000000000006d6b686f73742d62656e6368"))  # app start
tx(bytes.fromhex("d001014d4b0182ad"))                      # Meshkeep HELLO
tx(bytes.fromhex("d00305") + struct.pack("<I", now))      # SET_CLOCK
ref = struct.pack("<I", now) + struct.pack("<I", 0) + struct.pack("<I", 0x77)
cmd = bytes([0x82, 0x01, ch]) + ref + text.encode()
s.write(frame(bytes.fromhex("d00506") + bytes([0x00, 0x01]) + cmd)); s.flush()
time.sleep(0.05)
s.write(frame(bytes([19]) + b"reboot")); s.flush(); time.sleep(0.3)
print("%s # send ref %s then reboot, clock %d" % (ts(), ref.hex(), now), flush=True)
try: s.close()
except Exception: pass
t0 = time.time()
while os.path.exists(port) and time.time() - t0 < 5: time.sleep(0.01)
end = time.time() + secs
s = None
while time.time() < end and s is None:
    try:
        s = serial.Serial(port, 115200, timeout=0.1); s.dtr = True
        print("%s # port open" % ts(), flush=True)
    except Exception: time.sleep(0.02)
buf = b""
while time.time() < end:
    try: d = s.read(4096)
    except Exception as e:
        print("%s # read error %s" % (ts(), e), flush=True); break
    if d:
        buf += d
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            print("%s %s" % (ts(), line.rstrip(b"\r").decode("ascii", "backslashreplace")), flush=True)
