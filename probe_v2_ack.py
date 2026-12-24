"""V+2 の1ブロック目を受け取ったあと 06 を送って次ブロックが来るか試す。"""
import time

import serial

PORT, BAUD = "COM9", 38400

body = bytes([0x02, 4]) + b"V" + bytes([0x02, 0x03])
body += bytes([sum(body) & 0xFF])
time.sleep(35)
ser = serial.Serial(PORT, BAUD, timeout=0.05)
ser.reset_input_buffer()
ser.write(body[:1])
time.sleep(0.1)
ser.write(body[1:])
buf = b""
t0 = time.time()
while time.time() - t0 < 2.0:
    c = ser.read(ser.in_waiting or 1)
    if c:
        buf += c
print("first", len(buf), buf[:10].hex(" "), buf[-4:].hex(" "))
ser.write(b"\x06")
t0 = time.time()
more = b""
while time.time() - t0 < 6.0:
    c = ser.read(ser.in_waiting or 1)
    if c:
        more += c
        t0 = time.time()
ser.close()
print("after 06:", len(more), more[:32].hex(" "))
open("resp_V_2_ack.hex", "w").write((buf + more).hex(" "))
