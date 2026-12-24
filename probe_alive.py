"""十分待ってから S と D を順に試す。"""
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


time.sleep(70)
d = query(b"S")
print("S len", len(d), d[:8].hex(" "), "tail", d[-4:].hex(" "))
time.sleep(70)
d = query(b"D")
print("D len", len(d), d.hex(" "))
