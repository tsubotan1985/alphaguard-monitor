"""取得したフレームを保存し、FLP2/FLP4 の全オフセットを試して値の並びを推定する。"""
import sys

RAW = bytes.fromhex(
    "06 02 89 53 08 5b 26 12 24 14 01 04 26 12 24 14 00 00 80 00 fd 40 ff a4 ef 8e "
    "0a fe f5 de e6 ff d3 7f fe 09 11 3b 4b 33 43 9b 19 22 29 79 69 83 8b 00 00 c4 "
    "fb c5 f0 01 00 08 05 00 c5 c7 ca fe 26 ab c6 b3 c0 00 c0 00 00 00 fb bf 3d ff "
    "43 7f 3d fd e2 be 6a 7c ee 2f 7f 7f 3d 1d 2a fd eb de 87 ff 41 95 7f 5e ff 0a "
    "ff 28 ff ff 50 7f e7 ff 33 f3 dc cd f7 bb 0d cd 82 06 03 cf e5 19 8d c0 45 46 "
    "31 34 37 39 45 32 35 30 03 f0"
)

if len(sys.argv) > 1:
    with open(sys.argv[1], "rb") as fh:
        RAW = fh.read()

print("len", len(RAW))
for i in range(0, len(RAW), 16):
    chunk = RAW[i:i + 16]
    txt = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
    print(f"{i+1:4d}: " + " ".join(f"{b:02x}" for b in chunk).ljust(48) + " " + txt)


def flp2(mant: int, expo: int) -> float:
    sign = 1.0 if expo & 0x80 else -1.0
    return sign * (mant / 256.0) * 2 ** ((expo & 0x7F) - 64)


def flp4(m1: int, m2: int, m3: int, expo: int) -> float:
    sign = 1.0 if expo & 0x80 else -1.0
    mant = (m3 + m2 * 256 + m1 * 65536) / 16777216.0
    return sign * mant * 2 ** ((expo & 0x7F) - 64)


print("\n== FLP2 candidates (1-based start index, value) ==")
for i in range(len(RAW) - 1):
    v = flp2(RAW[i], RAW[i + 1])
    if 1 <= abs(v) <= 1100:
        print(f"  @{i+1:3d}: {v:12.4f}   (mant={RAW[i]:02x} exp={RAW[i+1]:02x})")

print("\n== FLP4 candidates ==")
for i in range(len(RAW) - 3):
    v = flp4(RAW[i + 1], RAW[i + 2], RAW[i + 3], RAW[i])
    if 1 <= abs(v) <= 1100:
        print(f"  @{i+1:3d}: {v:12.4f}   ({RAW[i]:02x} {RAW[i+1]:02x} {RAW[i+2]:02x} {RAW[i+3]:02x})")
