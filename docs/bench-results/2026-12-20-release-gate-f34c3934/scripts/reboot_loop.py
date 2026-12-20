import serial, subprocess, time, re, sys
P = "/dev/ttyUSB0"
out = open("log/reboots.tsv", "w")
out.write("iter\trom_line\trst_line\tmeshkeep_line\thello\n")
for i in range(1, 101):
    s = serial.Serial(P, 115200, timeout=0.2)
    s.reset_input_buffer()
    s.dtr = False; s.rts = True; time.sleep(0.1); s.rts = False
    end = time.time() + 4; buf = b""
    while time.time() < end: buf += s.read(4096)
    s.close()
    t = buf.decode("ascii", "replace").replace("\r", "")
    rom = re.search(r"ESP-ROM:\S+", t); rst = re.search(r"rst:0x\w+ \(\w+\)", t); mk = re.search(r"meshkeep: .*", t)
    h = subprocess.run(["./mkhost", "radio", "hello", "--no-clock", "--port", P], capture_output=True, text=True).stdout.split()
    hs = " ".join(h[h.index("faults"):]) if "faults" in h else "NO ANSWER"
    out.write("%d\t%s\t%s\t%s\t%s\n" % (i, rom.group(0) if rom else "NO ROM LINE", rst.group(0) if rst else "-", (mk.group(0) if mk else "-")[:60], hs))
    out.flush()
