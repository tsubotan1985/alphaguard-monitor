"""V+2 を 35 秒待ってから、複数ブロックが続くか 30 秒観測する。"""
import time

import serial

PORT, BAUD = "COM9", 38400

no = 2
body = bytes([0x02, 4]) + b"V" + bytes([no, 0x03])
body += bytes([sum(body) & 0xFF])
print("sleep35...")
time.sleep(35)
ser = serial.Serial(PORT, BAUD, timeout=0.05)
ser.reset_input_buffer()
ser.write(body[:1])
time.sleep(0.1)
ser.write(body[1:])
t0 = time.time()
buf, last = b"", None
events = []
while time.time() - t0 < 30:
    c = ser.read(ser.in_waiting or 1)
    if c:
        buf += c
        events.append((round(time.time() - t0, 2), len(c)))
        last = time.time()
    elif buf and last and time.time() - last > 4.0:
        break
ser.close()
print("total", len(buf), "events", events[:40])
open("resp_V_2_long.hex", "w").write(buf.hex(" "))
