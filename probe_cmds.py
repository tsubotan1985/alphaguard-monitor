"""AlphaGUARD のコマンド探索（未知コマンドへの応答を記録）。

フレーム: 02 [03 cmd 03 chk]   chk = sum(02 03 cmd 03) & 0xff
危険そうな文字 (C/L/R/E/X) は既定で除外する。
"""
import json
import string
import sys
import time

import serial

PORT = "COM9"
BAUD = 38400
SAFE = "SABDGHIJKMNOPQTUVWYZ"


def build(cmd: int) -> bytes:
    body = bytes([0x02, 0x03, cmd, 0x03])
    return body + bytes([sum(body) & 0xFF])


def probe(ser: serial.Serial, cmd: int, wait: float = 1.5) -> bytes:
    ser.reset_input_buffer()
    frame = build(cmd)
    ser.write(frame[:1])
    time.sleep(0.12)
    ser.write(frame[1:])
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
    # 後片付け: 流れ続けるデータがあれば捨てる
    time.sleep(0.2)
    extra = ser.read(ser.in_waiting or 0) if ser.in_waiting else b""
    if extra:
        buf += b"<...>" if False else extra
    return buf


def main() -> None:
    letters = sys.argv[1] if len(sys.argv) > 1 else SAFE
    out_path = sys.argv[2] if len(sys.argv) > 2 else "probe_cmds_result.json"
    ser = serial.Serial(PORT, BAUD, timeout=0.25)
    results = []
    for ch in letters:
        r = probe(ser, ord(ch))
        entry = {"cmd": ch, "len": len(r), "head": r[:24].hex(" "), "tail": r[-8:].hex(" "),
                 "raw_len": len(r)}
        results.append(entry)
        print(f"{ch}: len={len(r):4d} head={r[:16].hex(' ')} tail={r[-8:].hex(' ')}", flush=True)
    ser.close()
    json.dump(results, open(out_path, "w"), indent=1)
    print("saved", out_path)


if __name__ == "__main__":
    main()
