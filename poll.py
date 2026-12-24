"""COM9 を 38400 で一定間隔ポーリングし、フレームの経時変化を記録する。"""
import json
import sys
import time

import serial

DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 240
INTERVAL = float(sys.argv[2]) if len(sys.argv) > 2 else 5

ser = serial.Serial("COM9", 38400, timeout=0.2)
frames = []
end = time.time() + DURATION
while time.time() < end:
    ser.reset_input_buffer()
    ser.write(b"\x02")
    time.sleep(0.1)
    ser.write(b"\x03S\x03\x5b")
    buf = b""
    t0 = time.time()
    while time.time() - t0 < 3.0:
        chunk = ser.read(4096)
        if chunk:
            buf += chunk
            t0 = time.time()
        elif buf:
            break
    frames.append({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "n": len(buf), "hex": buf.hex(" ")})
    print(frames[-1]["t"], frames[-1]["n"], buf[:24].hex(" "), flush=True)
    time.sleep(INTERVAL)

ser.close()
with open("poll_frames.json", "w") as fh:
    json.dump(frames, fh)
print("saved", len(frames))
