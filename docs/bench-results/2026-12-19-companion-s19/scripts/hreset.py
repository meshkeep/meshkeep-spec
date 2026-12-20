import serial,sys,time,datetime
# usage: hreset.py PORT SECS  -> hardware reset via RTS, then log serial text
s=serial.Serial(sys.argv[1],115200,timeout=0.2)
s.setDTR(False); s.setRTS(True); time.sleep(0.1); s.setRTS(False)
end=time.time()+float(sys.argv[2]); buf=b""
while time.time()<end:
    buf+=s.read(4096)
    while b"\n" in buf:
        l,buf=buf.split(b"\n",1)
        print(datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S.%f")[:-3],l.rstrip(b"\r").decode("ascii","replace"),flush=True)
