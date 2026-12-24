"""装置の応答則を切り分ける: wake のみ / tail のみ / 間隔 / 有効コマンド後の無効コマンド。"""
import time

import serial

PORT, BAUD = "COM9", 38400


def chk(body: bytes) -> bytes:
    return body + bytes([sum(body) & 0xFF])


def tail(cmd: str) -> bytes:
    return chk(bytes([0x03]) + cmd.encode() + bytes([0x03]))


WAKE = bytes([0x02])


def read_for(ser, secs, label):
    buf = b""
    t0 = time.time()
    while time.time() - t0 < secs:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
    print(f"  [{label}] len={len(buf)} head={buf[:16].hex(' ')}")
    return buf


def main() -> None:
    # exp1: wake のみ
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(WAKE)
    read_for(ser, 2.0, "exp1 wake only")
    ser.close()
    time.sleep(2)

    # exp2: tail のみ (wake なし)
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(tail("A"))
    read_for(ser, 2.0, "exp2 tail(A) only")
    ser.close()
    time.sleep(2)

    # exp3: wake -> 1.0s -> tail(A)
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(WAKE)
    read_for(ser, 0.5, "exp3 after wake")
    time.sleep(0.5)
    ser.write(tail("A"))
    read_for(ser, 2.0, "exp3 after tail A")
    ser.close()
    time.sleep(2)

    # exp4: 有効 S の直後に無効 A
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(0.15)
    ser.write(tail("S"))
    r = read_for(ser, 1.0, "exp4 S reply")
    ser.write(tail("A"))
    read_for(ser, 2.0, "exp4 A reply after S")
    ser.close()


if __name__ == "__main__":
    main()
