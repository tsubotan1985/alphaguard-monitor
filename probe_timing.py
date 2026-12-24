"""wake 0x02 と tail の間隔を振って、いつ ACK+データ が返るかを調べる。"""
import time

import serial

PORT, BAUD = "COM9", 38400
WAKE = bytes([0x02])


def tail(cmd: str) -> bytes:
    body = bytes([0x03]) + cmd.encode() + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


def attempt(cmd: str, gap: float, wait: float = 1.2) -> bytes:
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


def summarize(b: bytes) -> str:
    if not b:
        return "no response"
    return f"len={len(b)} head={b[:10].hex(' ')}"


def main() -> None:
    time.sleep(2)
    for cmd in ("S", "A"):
        for gap in (0.03, 0.06, 0.10, 0.15, 0.25, 0.40, 0.70):
            b = attempt(cmd, gap)
            print(f"cmd={cmd} gap={gap:.2f} -> {summarize(b)}", flush=True)
            time.sleep(1.2)
    # 再現性: S 成功直後に A を同じ手順で
    for i in range(2):
        print("S again:", summarize(attempt("S", 0.12)), flush=True)
        time.sleep(1.2)
        print("A:", summarize(attempt("A", 0.12)), flush=True)
        time.sleep(1.2)


if __name__ == "__main__":
    main()
