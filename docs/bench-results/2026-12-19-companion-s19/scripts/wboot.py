import serial, sys, time, os, struct, datetime
port, secs = sys.argv[1], float(sys.argv[2])
def ts(): return datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3]
def frame(b): return b"<" + struct.pack("<H", len(b)) + b
s = serial.Serial(port, 115200, timeout=0.2)
s.write(frame(bytes([0x16, 0x03]))); s.flush(); time.sleep(0.3); s.read(4096)
s.write(frame(bytes([19]) + b"reboot")); s.flush(); time.sleep(0.3)
print("%s # reboot sent" % ts(), flush=True)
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
