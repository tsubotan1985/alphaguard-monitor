"""クエリ間隔ごとの装置応答の鮮度(キャッシュ挙動)を調べる。"""
import time

import serial

ser = serial.Serial("COM9", 38400, timeout=0.2)


def query():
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
    return buf[i:i + 139] if i >= 0 else b""


for wait in (0, 5, 15, 30, 60):
    time.sleep(wait)
    f = query()
    print(f"wait+{wait:2d}s PC {time.strftime('%H:%M:%S')} timeA {f[5:11].hex(' ')} "
          f"timeB {f[11:17].hex(' ')} len {len(f)}", flush=True)
ser.close()
