"""実機に D (ディレクトリ) と V+n を送って応答を確認する。"""
import sys
import time

import serial

PORT, BAUD = "COM9", 38400


def frame(cmd: bytes, payload: bytes = b"") -> bytes:
    body = bytes([0x02, len(payload) + 3]) + cmd + payload + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


def attempt(cmd: str, payload: bytes = b"", wait: float = 3.0) -> bytes:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    f = frame(cmd.encode(), payload)
    ser.write(f[:1])
    time.sleep(0.1)
    ser.write(f[1:])
    buf = b""
    t0 = time.time()
    last = None
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            last = time.time()
        elif last and time.time() - last > 0.6:
            break
    ser.close()
    return buf


if __name__ == "__main__":
    kind = sys.argv[1]
    pay = bytes(int(x, 16) for x in sys.argv[2:]) if len(sys.argv) > 2 else b""
    out = attempt(kind, pay)
    print("len", len(out))
    print(out.hex(" "))
    open(f"resp_{kind}.hex", "w").write(out.hex(" "))
