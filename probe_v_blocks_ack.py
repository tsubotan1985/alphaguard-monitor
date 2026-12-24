"""V+2 でデータブロックを 06(ACK) で促しながら全部読む。"""
import sys
import time

import serial

PORT, BAUD = "COM9", 38400
no = int(sys.argv[1]) if len(sys.argv) > 1 else 2
wait_first = float(sys.argv[2]) if len(sys.argv) > 2 else 35.0

ser = serial.Serial(PORT, BAUD, timeout=0.05)


def read_frame(idle=0.8, total=4.0):
    buf, t0, last = b"", time.time(), None
    while time.time() - t0 < total:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            last = time.time()
        elif buf and last and time.time() - last > idle:
            break
    return buf


print("sleep", wait_first, file=sys.stderr)
time.sleep(wait_first)
body = bytes([0x02, 4]) + b"V" + bytes([no, 0x03])
body += bytes([sum(body) & 0xFF])
ser.reset_input_buffer()
ser.write(body[:1])
time.sleep(0.1)
ser.write(body[1:])

frames = []
f = read_frame()
frames.append(f)
print("frame 0: len", len(f), f[:8].hex(" "), f[-4:].hex(" "))
for i in range(1, 40):
    ser.write(b"\x06")
    f = read_frame()
    if not f:
        print("no more after ack", i)
        break
    frames.append(f)
    print(f"frame {i}: len {len(f)} head {f[:12].hex(' ')} tail {f[-4:].hex(' ')}")
ser.close()
open(f"resp_V_{no}_blocks.hex", "w").write(" | ".join(x.hex(" ") for x in frames))
