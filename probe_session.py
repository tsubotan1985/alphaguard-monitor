"""沈黙時間と連続試行で装置の応答がどう変わるかを記録する（チャンク到着時刻付き）。"""
import time

import serial

PORT, BAUD = "COM9", 38400
S = bytes([0x03, 0x53, 0x03, 0x5B])
WAKE = b"\x02"


def attempt(wait=1.2):
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    chunk = ser.read(ser.in_waiting or 0)
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(S)
    t0 = time.time()
    buf = b""
    events = []
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            events.append((time.time() - t0, len(c), c[:12].hex(" ")))
            buf += c
    ser.close()
    return buf, events


def summarize(buf, events):
    head = buf[:14].hex(" ")
    iev = "; ".join(f"{t:.3f}s/{n}B/{h}" for t, n, h in events[:4])
    return f"len={len(buf):4d} head={head} | {iev}"


if __name__ == "__main__":
    print("-- 45s silence --", flush=True)
    time.sleep(45)
    b, e = attempt()
    print("A1", summarize(b, e), flush=True)
    time.sleep(5)
    b, e = attempt()
    print("A2 (+5s)", summarize(b, e), flush=True)
    time.sleep(30)
    b, e = attempt()
    print("A3 (+30s)", summarize(b, e), flush=True)
    time.sleep(5)
    b, e = attempt()
    print("A4 (+5s)", summarize(b, e), flush=True)
    time.sleep(65)
    b, e = attempt()
    print("A5 (+65s)", summarize(b, e), flush=True)
