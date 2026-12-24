"""AlphaGUARD PQ2000 PRO (overdrive) RS232 フレームの解析。

実測で確定した仕様 (Genitron AlphaGUARD, 38400 8N1):
  要求: 0x02 -> 100ms -> 0x03 'S' 0x03 0x5B
  応答: 0x06(ACK) + 139バイトフレーム
        フレーム = [0x02 0x89 'S' 0x08 0x5B] + データ + [0x03] + [チェックサム]
        チェックサム = 0x02..0x03 の各バイトの総和 mod 256
  値は Campbell FLP 形式 (exponent byte + mantissa)。
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

FRAME_LEN = 139
STX = 0x02
ETX = 0x03
ACK = 0x06
NAK = 0x15
HEADER = bytes([0x02, 0x89, 0x53, 0x08, 0x5B])
REQUEST_TAIL = bytes([0x03, 0x53, 0x03, 0x5B])  # ETX 'S' ETX checksum

# 0-based offsets (確定分)
OFF_DEVICE_TIME = 5      # 6 bytes YY MM DD hh mm ss
OFF_MEAS_TIME = 11       # 6 bytes 最後に確定した測定の終了時刻
OFF_CYCLE = 25           # 1 byte 測定周期 [min]
OFF_RADON = 52           # FLP2: exponent f[52], mantissa f[53]
OFF_RADON_AUX = 50       # FLP2 (未確定: 濃度に連動する補助値, 誤差推定)
OFF_TEMP = 59            # FLP2
OFF_PRESSURE = 61        # FLP4: exponent f[61], mantissa f[62..64]
OFF_HUMIDITY = 65        # FLP2
OFF_ID = 127             # 10 ASCII: serial(6) + firmware(4)
OFF_ETX = 137
OFF_CHK = 138


def flp2(expo: int, mant: int) -> float:
    sign = 1.0 if expo & 0x80 else -1.0
    return sign * (mant / 256.0) * 2.0 ** ((expo & 0x7F) - 64)


def flp4(expo: int, m1: int, m2: int, m3: int) -> float:
    sign = 1.0 if expo & 0x80 else -1.0
    mant = (m1 * 65536 + m2 * 256 + m3) / 16777216.0
    return sign * mant * 2.0 ** ((expo & 0x7F) - 64)


def frame_checksum(frame: bytes | bytearray) -> int:
    return sum(frame[:OFF_CHK]) & 0xFF


def _bcd_datetime(b: bytes) -> datetime | None:
    # 例: 26 12 24 14 10 00 -> 2026-12-24 14:10:00 (各バイトは 2 桁 10 進をそのまま 1 バイトに)
    try:
        yy, mo, dd, hh, mi, ss = (int(f"{x:02x}") for x in b)
        return datetime(2000 + yy, mo, dd, hh, mi, ss)
    except ValueError:
        return None


@dataclass(frozen=True)
class Status:
    device_time: datetime | None
    meas_time: datetime | None
    cycle_min: int
    radon: float
    radon_aux: float
    temperature: float
    pressure: float
    humidity: float
    serial: str
    firmware: str
    raw: bytes


def parse_frame(frame: bytes) -> Status:
    if len(frame) != FRAME_LEN:
        raise ValueError(f"frame length {len(frame)} != {FRAME_LEN}")
    if frame[:5] != HEADER:
        raise ValueError("bad header")
    if frame[OFF_ETX] != ETX:
        raise ValueError("missing ETX")
    if frame_checksum(frame) != frame[OFF_CHK]:
        raise ValueError("checksum mismatch")
    ident = frame[OFF_ID:OFF_ID + 10].decode("ascii", errors="replace")
    return Status(
        device_time=_bcd_datetime(frame[OFF_DEVICE_TIME:OFF_DEVICE_TIME + 6]),
        meas_time=_bcd_datetime(frame[OFF_MEAS_TIME:OFF_MEAS_TIME + 6]),
        cycle_min=frame[OFF_CYCLE],
        radon=flp2(frame[OFF_RADON], frame[OFF_RADON + 1]),
        radon_aux=flp2(frame[OFF_RADON_AUX], frame[OFF_RADON_AUX + 1]),
        temperature=flp2(frame[OFF_TEMP], frame[OFF_TEMP + 1]),
        pressure=flp4(frame[OFF_PRESSURE], frame[OFF_PRESSURE + 1],
                      frame[OFF_PRESSURE + 2], frame[OFF_PRESSURE + 3]),
        humidity=flp2(frame[OFF_HUMIDITY], frame[OFF_HUMIDITY + 1]),
        serial=ident[:6].strip(),
        firmware=ident[6:].strip(),
        raw=bytes(frame),
    )


def find_frame(buf: bytes) -> tuple[bytes | None, bytes]:
    """バッファから有効なフレームを切り出す。残りバッファも返す。"""
    while True:
        i = buf.find(HEADER)
        if i < 0:
            # ヘッダ先頭 0x02 が末尾にある可能性を残して切り詰める
            keep = buf[-4:] if len(buf) >= 4 else buf
            return None, keep
        if len(buf) < i + FRAME_LEN:
            return None, buf[i:]
        frame = buf[i:i + FRAME_LEN]
        try:
            parse_frame(frame)
        except ValueError:
            buf = buf[i + 1:]
            continue
        return frame, buf[i + FRAME_LEN:]
