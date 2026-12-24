"""V 応答を長時間読む（複数ブロックが来るか確認）。"""
import time

import serial

PORT, BAUD = "COM9", 38400

body = bytes([0x02, 4]) + b"V" + bytes([0x01, 0x03])
body += bytes([sum(body) & 0xFF])
print("send", body.hex(" "))
ser = serial.Serial(PORT, BAUD, timeout=0.05)
ser.reset_input_buffer()
ser.write(body[:1])
time.sleep(0.1)
ser.write(body[1:])
t0 = time.time()
buf, last = b"", None
events = []
while time.time() - t0 < 20:
    c = ser.read(ser.in_waiting or 1)
    if c:
        buf += c
        events.append((round(time.time() - t0, 2), len(c), c[:16].hex(" ")))
        last = time.time()
    elif buf and last and time.time() - last > 3.0:
        break
ser.close()
print("total", len(buf))
for e in events[:80]:
    print(e)
open("resp_V_probe2.hex", "w").write(buf.hex(" "))
