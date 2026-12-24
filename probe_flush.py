"""パーサが途中状態で止まっている可能性を、フィラーバイト送出や連続再送で解除できるか試す。"""
import time

import serial

PORT, BAUD = "COM9", 38400
S = bytes([0x03, 0x53, 0x03, 0x5B])
WAKE = b"\x02"


def attempt(ser, label, wait=1.5):
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(S)
    buf = b""
    t0 = time.time()
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            t0 = time.time()
    print(f"{label:24s} len={len(buf):4d} {buf[:16].hex(' ')}", flush=True)
    return buf


def main() -> None:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)

    attempt(ser, "baseline")

    # フィラー: 大量の 0x00 を流して同期を探す
    ser.write(bytes(256))
    time.sleep(0.3)
    attempt(ser, "after 256x 0x00")

    # 0x02 を大量に
    ser.write(bytes([0x02]) * 64)
    time.sleep(0.3)
    attempt(ser, "after 64x 0x02")

    # S テレグラムを 5 連続で
    for _ in range(5):
        ser.write(WAKE)
        time.sleep(0.05)
        ser.write(S)
        time.sleep(0.05)
    time.sleep(0.2)
    attempt(ser, "after 5x S burst")

    ser.close()


if __name__ == "__main__":
    main()
