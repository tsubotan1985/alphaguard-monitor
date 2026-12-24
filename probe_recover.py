"""装置が NAK を返し続ける状態から、時間経過・再試行で回復するかを確認する。"""
import time

import serial

PORT, BAUD = "COM9", 38400
WAKE = bytes([0x02])


def tail(cmd: str) -> bytes:
    body = bytes([0x03]) + cmd.encode() + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


def attempt(cmd: str = "S", gap: float = 0.12, wait: float = 1.5) -> bytes:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(gap)
    ser.write(tail(cmd))
    buf = b""
    t0 = time.time()
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
    ser.close()
    return buf


def summary(b: bytes) -> str:
    return f"len={len(b)} head={b[:12].hex(' ')}"


if __name__ == "__main__":
    for i in range(12):
        b = attempt()
        print(time.strftime("%H:%M:%S"), i, summary(b), flush=True)
        if len(b) >= 139:
            print("RECOVERED")
            break
        time.sleep(5)
