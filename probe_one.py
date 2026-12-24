"""単一コマンドを送って応答を全文ダンプする。"""
import sys
import time

import serial

PORT = "COM9"
BAUD = 38400


def build(cmd: str, payload: bytes = b"") -> bytes:
    body = bytes([0x02, 0x03]) + bytes([ord(cmd)]) + payload + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


def main() -> None:
    cmd = sys.argv[1]
    split = (sys.argv[2] == "split") if len(sys.argv) > 2 else True
    wait = float(sys.argv[3]) if len(sys.argv) > 3 else 4.0
    ser = serial.Serial(PORT, BAUD, timeout=0.25)
    ser.reset_input_buffer()
    frame = build(cmd)
    if split:
        ser.write(frame[:1])
        time.sleep(0.1)
        ser.write(frame[1:])
    else:
        ser.write(frame)
    buf = b""
    t0 = time.time()
    last = None
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            last = time.time()
        elif last and time.time() - last > 0.8:
            break
    ser.close()
    print("cmd", cmd, "split" if split else "oneshot", "len", len(buf))
    print(buf.hex(" "))
    print("ascii:", "".join(chr(b) if 32 <= b < 127 else "." for b in buf))
    with open(f"resp_{cmd}.hex", "w") as fh:
        fh.write(buf.hex(" "))


if __name__ == "__main__":
    main()
