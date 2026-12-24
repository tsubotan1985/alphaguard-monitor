"""COM9 に既知の AlphaGUARD クエリを投げて生バイトを確認する。"""
import sys
import time

import serial
import serial.tools.list_ports

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM9"
BAUD = int(sys.argv[2]) if len(sys.argv) > 2 else 9600

print("ports:", [(p.device, p.description) for p in serial.tools.list_ports.comports()])

ser = serial.Serial(PORT, BAUD, bytesize=8, parity="N", stopbits=1, timeout=0.2)
print("opened", ser.name, ser.baudrate)

# 1) passive listen 1s (何か勝手に流れてくるか)
time.sleep(1.0)
idle = ser.read(4096)
print("passive bytes:", len(idle), idle.hex(" "))

# 2) documented query: 0x02, 100ms, 0x03 'S' 0x03 0x5B
ser.reset_input_buffer()
ser.write(b"\x02")
time.sleep(0.1)
ser.write(b"\x03S\x03\x5b")
buf = b""
t0 = time.time()
while time.time() - t0 < 5.0:
    chunk = ser.read(4096)
    if chunk:
        buf += chunk
        t0 = time.time()  # extend on activity
    elif buf:
        break
ser.close()

print("reply bytes:", len(buf))
print("hex:", buf.hex(" "))
print("ascii:", "".join(chr(b) if 32 <= b < 127 else "." for b in buf))
for i in range(0, len(buf), 16):
    chunk = buf[i:i + 16]
    print(f"{i+1:4d}: " + " ".join(f"{b:02x}" for b in chunk))
