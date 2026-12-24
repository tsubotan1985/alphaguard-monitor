"""画面値とフレームの照合: 確定フィールドを名付けて表示する。"""
import os

HERE = os.path.dirname(__file__)
new = bytes.fromhex(open(os.path.join(HERE, "frame_latest.hex")).read())
old = bytearray(new)
rev = {51: 0xc4, 52: 0xfb, 53: 0xc5, 54: 0xf0, 57: 0x08, 61: 0xc7, 64: 0x26, 65: 0xab,
       67: 0xb3, 126: 0x8d, 16: 0x00, 10: 0x02, 11: 0x32, 139: 0x3c}
for k, v in rev.items():
    old[k - 1] = v
old = bytes(old)


def flp2(fr, p):
    """1-based p = exponent byte, p+1 = mantissa byte."""
    e = fr[p - 1]
    m = fr[p]
    sign = 1.0 if e & 0x80 else -1.0
    return sign * (m / 256.0) * 2.0 ** ((e & 0x7F) - 64)


def flp4(fr, p):
    """1-based p = exponent byte, p+1..p+3 = mantissa big-endian."""
    e = fr[p - 1]
    mant = (fr[p] * 65536 + fr[p + 1] * 256 + fr[p + 2]) / 16777216.0
    sign = 1.0 if e & 0x80 else -1.0
    return sign * mant * 2.0 ** ((e & 0x7F) - 64)


print("=== 候補フィールド (14:00測定フレーム -> 14:10測定フレーム) ===")
cands = [
    ("radon FLP2@53", lambda f: flp2(f, 53)),
    ("temp FLP2@60", lambda f: flp2(f, 60)),
    ("temp FLP4@60", lambda f: flp4(f, 60)),
    ("press FLP2@62", lambda f: flp2(f, 62)),
    ("press FLP4@62", lambda f: flp4(f, 62)),
    ("hum FLP2@66", lambda f: flp2(f, 66)),
    ("hum FLP4@66", lambda f: flp4(f, 66)),
    ("x FLP2@51", lambda f: flp2(f, 51)),
    ("x FLP4@51", lambda f: flp4(f, 51)),
    ("err FLP2@55", lambda f: flp2(f, 55)),
]
for name, fn in cands:
    try:
        print(f"{name:16s} old={fn(old):14.4f}  new={fn(new):14.4f}")
    except Exception as ex:
        print(name, ex)

print()
print("pos: old -> new (changed only)")
for k in range(139):
    if old[k] != new[k]:
        print(f"  {k+1:3d}: {old[k]:02x} -> {new[k]:02x}")

print("\nbytes 49..72 old:", old[48:72].hex(" "))
print("bytes 49..72 new:", new[48:72].hex(" "))
print("bytes 120..128 old:", old[119:128].hex(" "), " new:", new[119:128].hex(" "))
