#!/usr/bin/env python3
"""Depot /mk WebSocket bench checks over the AP: two sockets held (one answers pings, one
does not), a third must be closed with 1013, then times the close of the silent one.
usage: wstest.py [host] [hold_secs]. Every event is printed with a UTC timestamp."""
import base64, datetime, os, select, socket, struct, sys, time

host = sys.argv[1] if len(sys.argv) > 1 else "192.168.4.1"
hold = float(sys.argv[2]) if len(sys.argv) > 2 else 150


def ts():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3]


def log(*a):
    print(ts(), *a, flush=True)


def send_frame(s, opcode, payload):
    mask = os.urandom(4)
    head = bytes([0x80 | opcode, 0x80 | len(payload)])
    s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))


def recv_exact(s, n):
    d = b""
    while len(d) < n:
        c = s.recv(n - len(d))
        if not c:
            raise ConnectionError("closed")
        d += c
    return d


def read_frame(s):
    b0, b1 = recv_exact(s, 2)
    n = b1 & 0x7F
    if n == 126:
        n = struct.unpack(">H", recv_exact(s, 2))[0]
    elif n == 127:
        n = struct.unpack(">Q", recv_exact(s, 8))[0]
    return b0 & 0x0F, recv_exact(s, n)


def open_ws(name):
    s = socket.create_connection((host, 80), timeout=5)
    key = base64.b64encode(os.urandom(16)).decode()
    s.sendall((f"GET /mk HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
    head = b""
    while b"\r\n\r\n" not in head:
        head += recv_exact(s, 1)
    log(name, "upgrade:", head.split(b"\r\n", 1)[0].decode())
    return s


a = open_ws("ws1 (answers pings)")
b = open_ws("ws2 (silent)")
time.sleep(1)
c = open_ws("ws3 (third)")
try:
    op, p = read_frame(c)
    code = struct.unpack(">H", p[:2])[0] if op == 8 and len(p) >= 2 else None
    log("ws3 frame op", op, "close code", code)
except Exception as e:
    log("ws3 no frame:", e)
c.close()

start = time.time()
open_socks = {a: "ws1", b: "ws2"}
while open_socks and time.time() - start < hold:
    r, _, _ = select.select(list(open_socks), [], [], 1.0)
    for s in r:
        name = open_socks[s]
        try:
            op, p = read_frame(s)
        except Exception as e:
            log(name, "socket ended:", e, "after %.1f s" % (time.time() - start))
            del open_socks[s]
            continue
        if op == 9:
            log(name, "ping", p.hex())
            if s is a:
                send_frame(s, 0xA, p)
        elif op == 8:
            code = struct.unpack(">H", p[:2])[0] if len(p) >= 2 else None
            log(name, "close", code, "after %.1f s" % (time.time() - start))
            del open_socks[s]
        else:
            log(name, "op", op, p.hex())
log("still open after %.0f s:" % hold, sorted(open_socks.values()))
for s in open_socks:
    send_frame(s, 8, struct.pack(">H", 1000))
    s.close()
