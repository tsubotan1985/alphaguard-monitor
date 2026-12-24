"""しばらく沈黙させた後に S 要求を試す。"""
import time

import serial

PORT, BAUD = "COM9", 38400
S = bytes([0x03, 0x53, 0x03, sum([0x03, 0x53, 0x03]) & 0xFF])


def try_s(label: str) -> bytes:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(b"\x02")
    time.sleep(0.1)
    ser.write(S)
    buf = b""
    t0 = time.time()
    while time.time() - t0 < 2.0:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            t0 = time.time()
    ser.close()
    print(f"{label}: len={len(buf)} {buf[:12].hex(' ')}", flush=True)
    return buf


if __name__ == "__main__":
    time.sleep(180)
    try_s("after 3min silence")
    time.sleep(120)
    try_s("after +2min")
    time.sleep(240)
    try_s("after +4min")
