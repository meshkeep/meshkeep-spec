#!/usr/bin/env python3
"""Intel HEX -> UF2 for nRF52840 (family 0xADA52840), optionally filling ranges with 0xFF.
usage: hex2uf2.py IN.hex OUT.uf2 [--ff START:END ...]"""
import sys, struct
args = sys.argv[1:]; inp, outp = args[0], args[1]
ff = [tuple(int(x, 16) for x in a.split(":")) for a in args[3::2]] if "--ff" in args else []
mem = {}; base = 0
for line in open(inp):
    line = line.strip()
    if not line.startswith(":"): continue
    b = bytes.fromhex(line[1:]); n, addr, typ = b[0], (b[1] << 8) | b[2], b[3]; data = b[4:4+n]
    if typ == 0:
        for i, v in enumerate(data): mem[base + addr + i] = v
    elif typ == 2: base = struct.unpack(">H", data)[0] << 4
    elif typ == 4: base = struct.unpack(">H", data)[0] << 16
for s, e in ff:
    for a in range(s, e): mem[a] = 0xFF
pages = sorted({a & ~0xFF for a in mem})
out = bytearray()
for i, p in enumerate(pages):
    payload = bytes(mem.get(p + k, 0xFF) for k in range(256))
    blk = struct.pack("<IIIIIIII", 0x0A324655, 0x9E5D5157, 0x2000, p, 256, i, len(pages), 0xADA52840)
    blk += payload + b"\0" * (476 - 256) + struct.pack("<I", 0x0AB16F30)
    out += blk
open(outp, "wb").write(out)
print(len(pages), "blocks, %#x..%#x" % (pages[0], pages[-1] + 256))
