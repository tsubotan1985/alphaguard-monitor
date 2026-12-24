"""NAK 固定状態からの回復を試す（長待ち・NAK読み切り後送信・wake反復・DTR/RTSトグル）。"""
import time

import serial

PORT, BAUD = "COM9", 38400
WAKE = bytes([0x02])


def tail(cmd: str) -> bytes:
    body = bytes([0x03]) + cmd.encode() + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


def read_for(ser, secs):
    buf = b""
    t0 = time.time()
    while time.time() - t0 < secs:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            t0 = time.time()  # 延長
    return buf


def show(label, b):
    print(f"{label}: len={len(b)} {b[:16].hex(' ')}", flush=True)


def main() -> None:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    # 1: 長待ち
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(0.12)
    ser.write(tail("S"))
    show("1 long-wait", read_for(ser, 6.0))

    # 2: wake の NAK を読み切ってから tail
    ser.reset_input_buffer()
    ser.write(WAKE)
    show("2 wake-nak", read_for(ser, 0.3))
    ser.write(tail("S"))
    show("2 tail-after-nak", read_for(ser, 3.0))

    # 3: wake 連打
    ser.reset_input_buffer()
    for _ in range(5):
        ser.write(WAKE)
        time.sleep(0.02)
    ser.write(tail("S"))
    show("3 wake x5", read_for(ser, 3.0))

    # 4: DTR/RTS トグル
    ser.reset_input_buffer()
    ser.dtr = False
    ser.rts = False
    time.sleep(0.3)
    ser.dtr = True
    ser.rts = True
    time.sleep(0.3)
    ser.write(WAKE)
    time.sleep(0.12)
    ser.write(tail("S"))
    show("4 dtr/rts toggle", read_for(ser, 3.0))

    # 5: 低速ボーレートで試す (ボーレート変更の確認)
    ser.close()
    for baud in (9600, 19200, 115200):
        s2 = serial.Serial(PORT, baud, timeout=0.05)
        s2.reset_input_buffer()
        s2.write(WAKE)
        time.sleep(0.12)
        s2.write(tail("S"))
        show(f"5 baud {baud}", read_for(s2, 2.0))
        s2.close()
        time.sleep(0.5)


if __name__ == "__main__":
    main()
