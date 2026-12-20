"""Shared helpers for the S19 journal interruption trials (runs on radio1).

A reset is NOT a power cut. Heltec: the CP2102 RTS line pulls EN low (hard reset,
asynchronous to the firmware). Wio: CMD_REBOOT written by a timer thread at the
seeded time (software reset, processed between serial commands).
"""
import struct, threading, time, serial

REPORT = bytes([0x82, 0x06, 0x01, 0x00])  # Command::ReportState { all, channel 0 }


def frame(b):
    return b"<" + struct.pack("<H", len(b)) + b


class Port:
    def __init__(self, path, kind):
        self.kind = kind
        self.lock = threading.Lock()
        self.s = serial.Serial(path, 115200, timeout=0.05)
        self.rx = bytearray()
        self.last = {}
        self.text = bytearray()
        self.replies = 0
        self.tag = 0x10

    def pump(self, wait=0.0):
        end = time.time() + wait
        while True:
            d = self.s.read(4096)
            if d:
                self.rx.extend(d)
            rx = self.rx
            while True:
                i = rx.find(b">")
                if i < 0:
                    self.text.extend(rx); del rx[:]
                    break
                if i > 0:
                    self.text.extend(rx[:i]); del rx[:i]
                if len(rx) < 3:
                    break
                n = struct.unpack("<H", bytes(rx[1:3]))[0]
                if n > 400:
                    del rx[:1]; continue
                if len(rx) < 3 + n:
                    break
                p = bytes(rx[3:3 + n]); del rx[:3 + n]
                self.frames = getattr(self, 'frames', [])
                self.frames.append(p)
                if p[:1] == b"\x50" and len(p) >= 4:
                    self.replies += 1
                    self.last[p[1]] = p[4:]
            if time.time() >= end:
                return

    def send(self, payload, wait=0.3):
        with self.lock:
            self.s.write(frame(payload)); self.s.flush()
        self.pump(wait)

    def mk(self, op, data, chunk=False):
        self.tag = 0x10 + (self.tag - 0x10 + 1) % 0x70
        return bytes([0xD0, op, self.tag]) + (b"\x00\x01" if chunk else b"") + data

    def handshake(self):
        self.last.pop(1, None)
        self.send(bytes([0x16, 0x03]))
        self.send(bytes.fromhex("01010000000000006d6b686f73742d62656e6368"))
        for _ in range(5):
            self.send(bytes.fromhex("d001014d4b0182ad"), wait=0.5)
            if 1 in self.last:
                break
        self.send(self.mk(0x03, struct.pack("<I", int(time.time()))))
        return self.hello()

    def hello(self):
        self.last.pop(1, None)
        for _ in range(8):
            self.send(bytes.fromhex("d001014d4b0182ad"), wait=0.4)
            if 1 in self.last:
                break
        hb = self.last.get(1)
        if hb is None or len(hb) < 40:
            return None
        return struct.unpack("<III", hb[28:40])  # journal, first, next

    def report(self):
        self.send(self.mk(0x05, REPORT, chunk=True), wait=0.0)

    def kill(self):
        if self.kind == "heltec":
            self.s.dtr = False
            self.s.rts = True
            time.sleep(0.1)
            self.s.rts = False
        else:
            with self.lock:
                self.s.write(frame(bytes([19]) + b"reboot")); self.s.flush()

    def close(self):
        try:
            self.s.close()
        except Exception:
            pass


def open_when_up(path, kind, timeout=90):
    """Open the port and return (Port, hello) once the radio answers."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            p = Port(path, kind)
            h = p.handshake()
        except Exception:
            try:
                p.close()
            except Exception:
                pass
            time.sleep(0.5); continue
        if h is not None:
            return p, h
        p.close()
        time.sleep(1.0)
    return None, None
