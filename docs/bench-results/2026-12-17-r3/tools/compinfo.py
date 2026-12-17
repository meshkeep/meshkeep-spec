#!/usr/bin/env python3
"""Read a MeshCore companion's device info and radio settings over USB serial (read only).
usage: compinfo.py PORT"""
import sys, serial, struct, time, datetime
s = serial.Serial(sys.argv[1], 115200, timeout=0.2)
def send(p): s.write(b"<" + struct.pack("<H", len(p)) + p)
def frames(secs):
    end = time.time() + secs; buf = b""; out = []
    while time.time() < end:
        buf += s.read(512)
        while True:
            i = buf.find(b">")
            if i < 0 or len(buf) < i + 3: break
            n = struct.unpack("<H", buf[i+1:i+3])[0]
            if len(buf) < i + 3 + n: break
            out.append(buf[i+3:i+3+n]); buf = buf[i+3+n:]
    return out
print(datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 0.5); s.reset_input_buffer()
send(bytes([22, 3]))
for f in frames(2):
    if f[0] == 13:
        print("device: fw_ver_code", f[1], "build", f[8:20].split(b"\0")[0].decode(), "board", f[20:60].split(b"\0")[0].decode(), "version", f[60:80].split(b"\0")[0].decode(), "repeat", f[80] if len(f) > 80 else "?")
send(bytes([1, 3]) + b"\0"*6 + b"mkbench")
for f in frames(2):
    if f[0] == 5:
        tx = struct.unpack("b", f[2:3])[0]; mx = f[3]
        i = 4 + 32 + 8 + 4
        freq, bw = struct.unpack("<II", f[i:i+8]); sf, cr = f[i+8], f[i+9]
        print("self: name %r tx %d dBm (max %d) freq %.4f MHz bw %.1f kHz sf %d cr %d pubkey %s" % (f[i+10:].decode("utf-8","replace"), tx, mx, freq/1000, bw/1000, sf, cr, f[4:10].hex()))
send(bytes([56, 2]))
for f in frames(2):
    if f[0] == 24 and f[1] == 2:
        v = struct.unpack("<7I", f[2:30])
        print("packets: recv %d sent %d sent_flood %d sent_direct %d recv_flood %d recv_direct %d recv_errors %d" % v)
