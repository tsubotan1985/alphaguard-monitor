"""コマンド送信と受信チャンクの到着タイミングを時系列で記録する。"""
import sys
import time

import serial

PORT = "COM9"
BAUD = 38400


def build(cmd: str) -> bytes:
    body = bytes([0x02, 0x03, ord(cmd), 0x03])
    return body + bytes([sum(body) & 0xFF])


def run(cmd: str, wait: float = 5.0) -> None:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    frame = build(cmd)
    t0 = time.time()
    ser.write(frame[:1])
    t_wake = time.time() - t0
    time.sleep(0.15)
    ser.write(frame[1:])
    t_cmd = time.time() - t0
    print(f"cmd={cmd} wake@0.00 tail@{t_cmd:.3f}")
    buf = b""
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            print(f"  t={time.time()-t0:6.3f} +{len(c):3d}B: {c[:24].hex(' ')}{'...' if len(c) > 24 else ''}", flush=True)
    ser.close()
    print("total", len(buf))


if __name__ == "__main__":
    run(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 5.0)
