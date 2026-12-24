"""30秒以上の沈黙を保って1文字ずつコマンドを試す（装置は応答直後ロックするため）。"""
import json
import sys
import time

import serial

PORT, BAUD = "COM9", 38400
WAKE = b"\x02"


def tail(cmd: str) -> bytes:
    body = bytes([0x03]) + cmd.encode() + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


def probe(cmd: str, wait: float = 2.0) -> bytes:
    ser = serial.Serial(PORT, BAUD, timeout=0.05)
    ser.reset_input_buffer()
    ser.write(WAKE)
    time.sleep(0.1)
    ser.write(tail(cmd))
    buf = b""
    t0 = time.time()
    last = None
    while time.time() - t0 < wait:
        c = ser.read(ser.in_waiting or 1)
        if c:
            buf += c
            last = time.time()
        elif last and time.time() - last > 0.5:
            break
    ser.close()
    return buf


def main() -> None:
    seq = sys.argv[1] if len(sys.argv) > 1 else "VABDGHIJKMNOPQTUWYZ"
    gap = float(sys.argv[2]) if len(sys.argv) > 2 else 32.0
    out_path = sys.argv[3] if len(sys.argv) > 3 else "probe_paced.json"
    results = []
    for i, ch in enumerate(seq):
        time.sleep(gap)  # 毎回、十分な沈黙を置く
        b = probe(ch)
        e = {"cmd": ch, "len": len(b), "hex": b.hex(" ")}
        results.append(e)
        print(time.strftime("%H:%M:%S"), f"{ch}: len={len(b):4d} {b[:16].hex(' ')}", flush=True)
        with open(out_path, "w") as fh:
            json.dump(results, fh)
    print("done")


if __name__ == "__main__":
    main()
