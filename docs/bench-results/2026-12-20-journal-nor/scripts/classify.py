import re, glob, os
sw = open("runs/switch.log").read()
n0 = {m.group(1): int(m.group(2)) for m in re.finditer(r"(t\d+) target_idx \d+\npos boot_hello \(\d+, \d+, (\d+)\)", sw)}
prev_after = None
rows = []
for d in sorted(glob.glob("runs/t[0-9][0-9]")):
    t = os.path.basename(d)
    nt = open(glob.glob(d + "/c3-*/notes.txt")[0]).read()
    cur = int(re.search(r"starting cursor \w+:(\d+)", nt).group(1))
    pushed = int(re.search(r"pushed (\d+) events", nt).group(1))
    after = int(re.search(r"HELLO after reset: journal \w+, first \d+, next (\d+)", nt).group(1))
    first_b = int(re.search(r"first sequence (\d+)\)", nt).group(1))
    first_a = int(re.search(r"HELLO after reset: journal \w+, first (\d+)", nt).group(1))
    n = n0.get(t, prev_after)
    if n is None:
        prev_after = after; continue
    end = cur + pushed
    boundary = n + 219
    rows.append((t, n, cur - n, end - n, end - boundary, first_a - first_b))
    prev_after = after
print("trial boot_next cursor_idx reset_idx reset_minus_switch first_moved")
for r in rows: print(*r)
