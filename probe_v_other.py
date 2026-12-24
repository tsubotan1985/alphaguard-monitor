"""V+0 / V+2 の応答を試してシリーズ違いを確認（35 秒間隔）。"""
import time

import serial

PORT, BAUD = "COM9", 38400


def query(no: int) -> bytes:
    body = bytes([0x02, 4]) + b"V" + bytes([no, 0x03])
    body += bytes([sum(body) & 0xFF])
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(body[:1])
    time.sleep(0.1)
    ser.write(body[1:])
    t0 = time.time()
    buf, last = b"", None
    while time.time() - t0 < 4.0:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            last = time.time()
        elif buf and last and time.time() - last > 0.6:
            break
    ser.close()
    return buf


for no in (0, 2):
    out = query(no)
    print(f"V+{no}: len={len(out)} head={out[:24].hex(' ')}")
    open(f"resp_V_{no}.hex", "w").write(out.hex(" "))
    time.sleep(35)
