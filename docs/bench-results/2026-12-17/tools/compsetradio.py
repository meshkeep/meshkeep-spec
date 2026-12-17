#!/usr/bin/env python3
"""Set a MeshCore companion to the bench radio settings, repeat off (CMD_SET_RADIO_PARAMS).
usage: compsetradio.py PORT"""
import sys, serial, struct, time, datetime
s = serial.Serial(sys.argv[1], 115200, timeout=0.2)
time.sleep(0.3); s.reset_input_buffer()
p = bytes([11]) + struct.pack("<II", 869462, 62500) + bytes([8, 8, 0])
s.write(b"<" + struct.pack("<H", len(p)) + p)
time.sleep(1); d = s.read(256)
print(datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "reply", d.hex())
