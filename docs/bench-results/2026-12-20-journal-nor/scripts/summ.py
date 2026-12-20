import glob, re, sys, os
# usage: summ.py RUNSDIR -> one line per trial
for d in sorted(glob.glob(sys.argv[1] + "/t*")):
    n = os.path.basename(d)
    nf = glob.glob(d + "/c3-*/notes.txt")
    if not nf:
        print(n, "NO RESULT"); continue
    t = open(nf[0]).read()
    g = lambda pat: (re.search(pat, t) or [None, "-"])[1]
    ver = g(r"verdict: (\S+)")
    seed = g(r"seed (\d+)"); off = g(r"offset (\d+) ms into")
    cur = re.search(r"starting cursor (\w+):(\d+) \(first sequence (\d+)\)", t)
    pushed = g(r"pushed (\d+) events")
    h = re.search(r"HELLO after reset: journal (\w+), first (\d+), next (\d+)", t)
    jl = g(r"journal after reset: ([^\n]*)")
    print(n, seed, off, ver, "cursor", cur.group(1) + ":" + cur.group(2) if cur else "-", "first_before", cur.group(3) if cur else "-", "pushed", pushed, "after", (h.group(1), h.group(2), h.group(3)) if h else "-", "|", jl)
