"""D と V+3..5 を 35 秒感覚で読む。"""
import time

import serial

PORT, BAUD = "COM9", 38400


def query(cmd: bytes, wait: float = 4.0) -> bytes:
    body = bytes([0x02, len(cmd) + 1]) + cmd + bytes([0x03])
    body += bytes([sum(body) & 0xFF])
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(body[:1])
    time.sleep(0.1)
    ser.write(body[1:])
    t0 = time.time()
    buf, last = b"", None
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            last = time.time()
        elif buf and last and time.time() - last > 0.6:
            break
    ser.close()
    return buf


time.sleep(35)
d = query(b"D")
print("D len", len(d), d.hex(" "))
open("resp_D2.hex", "w").write(d.hex(" "))
for no in (3, 4, 5):
    time.sleep(35)
    out = query(b"V" + bytes([no]))
    print(f"V+{no}: len={len(out)} {out[:32].hex(' ')}")
    open(f"resp_V_{no}.hex", "w").write(out.hex(" "))
