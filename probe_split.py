"""COM9 で 0x02 単体 / 'S' クエリ単体 の応答を切り分ける。"""
import time

import serial

ser = serial.Serial("COM9", 38400, timeout=0.2)


def drain(seconds):
    buf = b""
    t0 = time.time()
    while time.time() - t0 < seconds:
        c = ser.read(4096)
        if c:
            buf += c
            t0 = time.time()
    return buf


ser.reset_input_buffer()
ser.write(b"\x02")
r1 = drain(1.5)
print("after 0x02 only:", len(r1), r1[:12].hex(" "), "...", r1[-6:].hex(" ") if r1 else "")

ser.reset_input_buffer()
time.sleep(0.3)
r0 = drain(0.3)
print("idle:", len(r0))
ser.write(b"\x03S\x03\x5b")
r2 = drain(2.0)
print("after 'S' only:", len(r2), r2[:12].hex(" "), "...", r2[-6:].hex(" ") if r2 else "")
print("r2 head 20:", r2[:20].hex(" "))
print("r2 len/138:", len(r2))
ser.close()
