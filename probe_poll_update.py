"""20秒間隔の連続ポーリングで、装置の10分毎の測定更新が反映されるか検証する。"""
import time

import serial

ser = serial.Serial("COM9", 38400, timeout=0.2)
end = time.time() + 420
last = None
while time.time() < end:
    ser.reset_input_buffer()
    ser.write(b"\x02")
    time.sleep(0.1)
    ser.write(b"\x03S\x03\x5b")
    buf = b""
    t0 = time.time()
    while time.time() - t0 < 2.5:
        c = ser.read(4096)
        if c:
            buf += c
            t0 = time.time()
        elif buf:
            break
    i = buf.find(b"\x02\x89\x53")
    f = buf[i:i + 139] if i >= 0 else b""
    if len(f) == 139:
        sig = f[5:17].hex()
        if sig != last:
            print(time.strftime("%H:%M:%S"), "NEW timeA/timeB", f[5:11].hex(" "), "|", f[11:17].hex(" "),
                  "rn", f[52:54].hex(" "), "t", f[59:61].hex(" "), "p", f[61:65].hex(" "), "rh", f[65:67].hex(" "), flush=True)
            last = sig
    else:
        print(time.strftime("%H:%M:%S"), "no frame", len(buf), buf[:10].hex(" "), flush=True)
    time.sleep(20)
ser.close()
print("done")
