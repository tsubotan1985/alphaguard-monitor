"""S 要求のフレーミング変種を試して、NAK 固定から抜けられるか確認する。"""
import time

import serial

PORT, BAUD = "COM9", 38400
WAKE = bytes([0x02])


def tail(cmd: str) -> bytes:
    body = bytes([0x03]) + cmd.encode() + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


S = tail("S")


def read_for(ser, secs):
    buf = b""
    t0 = time.time()
    while time.time() - t0 < secs:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            t0 = time.time()
    return buf


def show(label, b):
    print(f"{label:28s} len={len(b):4d} {b[:20].hex(' ')}", flush=True)


def main() -> None:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)

    # 1 EOT を送ってから通常手順
    ser.reset_input_buffer()
    ser.write(b"\x04")
    time.sleep(0.2)
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(S)
    show("1 EOT + wake + S", read_for(ser, 2.0))

    # 2 tail のみ
    ser.reset_input_buffer()
    ser.write(S)
    show("2 S only", read_for(ser, 1.5))

    # 3 wake 2回
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(0.03)
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(S)
    show("3 wake x2 + S", read_for(ser, 1.5))

    # 4 バイトごとに 20 ms
    ser.reset_input_buffer()
    for b in bytes([0x02]) + S:
        ser.write(bytes([b]))
        time.sleep(0.02)
    show("4 bytewise 20ms", read_for(ser, 1.5))

    # 5 wake 03 -> 0.3s -> tail
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(0.3)
    ser.write(S)
    show("5 wake +0.3s S", read_for(ser, 1.5))

    # 6 連続 2 回: 失敗してもすぐ再送
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(S)
    time.sleep(0.3)
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(S)
    show("6 immediate retry", read_for(ser, 2.0))

    # 7 長めのブレーク(Break)送出
    ser.reset_input_buffer()
    ser.send_break(0.25)
    time.sleep(0.2)
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(S)
    show("7 break + wake + S", read_for(ser, 2.0))
    ser.close()


if __name__ == "__main__":
    main()
