import sys
d = open(sys.argv[1], "rb").read()
found = []
for pg in range(0, len(d), 4096):
    p = d[pg:pg+4096]
    if len(p) < 4096 or p[:4] == b"\xff\xff\xff\xff": continue
    for e in range(0, 126):
        o = 64 + e * 32; ent = p[o:o+32]
        if ent[8:13] == b"reset" and ent[13] == 0:
            found.append((pg, e, ent[1], ent[24]))
print("nvs entries named reset:", found if found else "none (flag clear)")
