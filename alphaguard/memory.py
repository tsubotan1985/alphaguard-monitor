"""AlphaGUARD 本体メモリ（貯蔵シリーズ）の読み出し。

DataEXPERT の通信モジュール CCM_AG04.exe（Java, REA で解析）と実機で確定したプロトコル:

  D                          -> 貯蔵シリーズ一覧
  V + <series no:1B>         -> ヘッダフレーム 'H'  = 02 CA 48 <199B> 03 chk
                                これ以降、06 (ACK) を 1 回送るごとに
                                'B' フレーム = 02 len 42 <addr:2B> <data:<=250B> 03 chk
                                が続き、最後に 'E' フレーム = 02 03 45 03 4d で終端。
                                'B' の data 部を連結したものが値ストリーム。

ヘッダ (199B payload, オフセットは payload 先頭=系列 No から):
  0      : 系列 No
  1..6   : 開始時刻 YY MM DD hh mm ss
  7..12  : 終了時刻 YY MM DD hh mm ss
  13..14 : データ領域の開始ワード番地 (16bit BE, 2 バイト単位)
  15..16 : 同 終了ワード番地   → (end - start) * 2 バイト = 点数 * 24
  17..32 : 16 バイトのフィールド記述子
             fmt = b & 7   (1:FLP2=2B, 2:FLP4=4B, 3:符号なし 1B, 4:2B 読み飛ばし,
                            5:int32 BE, 6:1B 読み飛ばし, 0:なし)
             dt  = b >> 3  (DTNames の添字。1=RADON, 2=RADON ERROR, 3=TEMPERATURE ...)
  33     : 測定周期 [分] (0x0a = 10 分)
  34..198: 165 バイトの固定ブロック (用途未確定。点データではない)

値ストリーム: 1 点 = 24 バイト。先頭から記述子の fmt に従う可変長フィールド
(合計 23B) を読み、末尾 1 バイトは余白 (読み飛ばし)。点の順序は時系列で、
最後の点がヘッダの終了時刻に一致する (点 i の時刻 = 終了時刻 − (N−1−i) × 周期)。

装置は応答直後しばらく次のコマンドを拒否するため、コマンド間は COOLDOWN 秒あける。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import serial

COOLDOWN = 31.0

# fConnectInsRS.<clinit> の DTName テーブル (添字は DescDT の値)
DT_NAMES = [
    "np", "RADON (Bq/m^3)", "RADON ERROR (Bq/m^3)", "TEMPERATURE (°C)",
    "PRESSURE (mbar)", "HUMIDITY (rel.-%)", "RELOCATION", "QA_CNT",
    "ANALOG INPUT 1", "SYSTEM QA", "GAMMA DOSE nSv/h", "GAMMA DOSE 1 nSv/h",
    "GAMMA DOSE 2 nSv/h", "COUNTER (cpm)", "VOLTAGE", "ODL Channel (nSv/h)",
    "DATA QA", "QA 2", "RESERVEQA2", "ANALOG INPUT 2",
    "RESERVE", "RESERVE", "RESERVE", "RESERVE", "RESERVE",
    "25.RESERVE", "26.RESERVE", "27.RESERVE", "28.RESERVE",
    "29.RESERVE", "30.RESERVE", "31.RESERVE",
]

HDR_LEN = 199          # V 応答ヘッダフレームの payload 長
REC_LEN_MIN = 24       # 1 点の最小ストリーム長 (余白 1B を含む)


def build_frame(cmd: str, payload: bytes = b"") -> bytes:
    body = bytes([0x02, len(payload) + 3]) + cmd.encode() + payload + bytes([0x03])
    return body + bytes([sum(body) & 0xFF])


@dataclass
class DirEntry:
    no: int
    start: datetime | None
    end: datetime | None


@dataclass
class MeasSeries:
    no: int
    start: datetime | None = None
    end: datetime | None = None
    cycle_min: int | None = None
    addr_start: int | None = None
    addr_end: int | None = None
    desc_fmt: list[int] = field(default_factory=list)
    desc_dt: list[int] = field(default_factory=list)
    records: list[list[float]] = field(default_factory=list)
    raw: bytes = b""

    @property
    def field_names(self) -> list[str]:
        return [DT_NAMES[d] if 0 <= d < len(DT_NAMES) else f"DT{d}" for d in self.desc_dt]

    def row_times(self) -> list[datetime | None]:
        """点 i の測定時刻。最後の点 = ヘッダの終了時刻 (TimeE)。"""
        n = len(self.records)
        if self.end is None or not self.cycle_min:
            return [None] * n
        return [self.end - timedelta(minutes=self.cycle_min * (n - 1 - i)) for i in range(n)]


def _dt(b: bytes) -> datetime | None:
    try:
        yy, mo, dd, hh, mi, ss = (int(f"{x:02x}") for x in b)
        return datetime(2000 + yy, mo, dd, hh, mi, ss)
    except ValueError:
        return None


# ------------------------------------------------------------- 値デコード

def _flp2(data: bytes, off: int) -> float:
    exp, man = data[off], data[off + 1]
    v = (man / 256.0) * 2.0 ** ((exp & 0x7F) - 64)
    return v if exp & 0x80 else -v


def _flp4(data: bytes, off: int) -> float:
    exp = data[off]
    man = int.from_bytes(data[off + 1:off + 4], "big")
    v = (man / 2 ** 24) * 2.0 ** ((exp & 0x7F) - 64)
    return v if exp & 0x80 else -v


def read_value(data: bytes, off: int, fmt: int) -> tuple[float, int]:
    """fConnectInsRS.ReadValue と同じ解釈。(値, 次のオフセット) を返す。"""
    if fmt == 1:                       # FLP2: 2 バイト
        return _flp2(data, off), off + 2
    if fmt == 2:                       # FLP4: 4 バイト
        return _flp4(data, off), off + 4
    if fmt == 3:                       # 符号なし 1 バイト
        return float(data[off]), off + 1
    if fmt == 4:                       # 2 バイト読み飛ばし (値は常に 0)
        return 0.0, off + 2
    if fmt == 5:                       # int32 (BE)
        return float(int.from_bytes(data[off:off + 4], "big", signed=True)), off + 4
    if fmt == 6:                       # 1 バイト読み飛ばし (値は常に 0)
        return 0.0, off + 1
    return 0.0, off                    # 0: 未使用 (進めない)


def decode_records(stream: bytes, fmt: list[int]) -> list[list[float]]:
    """値ストリーム -> 点ごとの値リスト。1 点 = 可変長フィールド + 余白 1 バイト。"""
    out: list[list[float]] = []
    off = 0
    n = len(stream)
    while off < n:
        p = off
        vals: list[float] = []
        ok = True
        for f in fmt:
            try:
                v, p = read_value(stream, p, f)
            except IndexError:
                ok = False
                break
            vals.append(v)
        if not ok or p > n:
            break
        out.append(vals)
        off = p + 1                    # 末尾 1 バイトの余白を読み飛ばす
    return out


# ------------------------------------------------------------- フレーム parse

def _strip_to_frame(buf: bytes) -> bytes | None:
    """buf の先頭から 02 len cmd ... 03 chk の 1 フレームを切り出す (無ければ None)。"""
    while buf and buf[0] != 0x02:
        buf = buf[1:]
    if len(buf) < 2:
        return None
    need = buf[1] + 2
    if len(buf) < need:
        return None
    return buf[:need]


def parse_dir(resp: bytes) -> list[DirEntry]:
    """D 応答から一覧を取り出す。"""
    fr = _strip_to_frame(resp)
    if fr is None or fr[2] != 0x44:          # 'D' 応答
        raise ValueError("no ACK/frame from instrument")
    payload = fr[3:fr[1]]
    out = []
    for i in range(0, len(payload) - 12, 13):
        rec = payload[i:i + 13]
        out.append(DirEntry(no=rec[0], start=_dt(rec[1:7]), end=_dt(rec[7:13])))
    return out


def parse_header(resp: bytes) -> MeasSeries:
    """V 応答の先頭（ACK + ヘッダフレーム）を解析する。"""
    fr = _strip_to_frame(resp)
    if fr is None or fr[2] != 0x48 or fr[1] != 0xCA:
        raise ValueError("not an overdrive V header frame")
    p = fr[3:fr[1]]
    if len(p) < HDR_LEN:
        raise ValueError("short V header")
    desc = p[17:33]
    fmt = [b & 7 for b in desc]
    dt = [b >> 3 for b in desc]
    while fmt and fmt[-1] == 0:          # 末尾の未使用枠 (fmt=0, DT=0) は落とす
        fmt.pop()
        dt.pop()
    return MeasSeries(
        no=p[0],
        start=_dt(p[1:7]),
        end=_dt(p[7:13]),
        addr_start=int.from_bytes(p[13:15], "big"),
        addr_end=int.from_bytes(p[15:17], "big"),
        desc_fmt=fmt,
        desc_dt=dt,
        cycle_min=p[33],
    )


def parse_meas(resp: bytes) -> MeasSeries:
    """後方互換: ヘッダのみの応答から MeasSeries を作る (点数は未確定)。"""
    return parse_header(resp)


# ------------------------------------------------------------- シリアル I/O

def _read_frame(ser: serial.Serial, timeout: float = 5.0) -> bytes:
    buf = b""
    t0 = time.time()
    while time.time() - t0 < timeout:
        c = ser.read(ser.in_waiting or 1)
        if not c:
            continue
        buf += c
        fr = _strip_to_frame(buf)
        if fr is not None:
            return fr
    raise TimeoutError("no frame from instrument")


def _write(ser: serial.Serial, frame: bytes) -> None:
    ser.write(frame[:1])
    time.sleep(0.1)
    ser.write(frame[1:])


def _query(port: str, baud: int, cmd: str, payload: bytes = b"", wait: float = 3.0) -> bytes:
    ser = serial.Serial(port, baud, timeout=0.05)
    try:
        ser.reset_input_buffer()
        _write(ser, build_frame(cmd, payload))
        buf, t0, last = b"", time.time(), None
        while time.time() - t0 < wait:
            c = ser.read(ser.in_waiting or 1)
            if c:
                buf += c
                last = time.time()
            elif last and time.time() - last > 0.6:
                break
        return buf
    finally:
        ser.close()


def read_directory(port: str, baud: int = 38400) -> list[DirEntry]:
    return parse_dir(_query(port, baud, "D"))


def read_series(port: str, baud: int, no: int) -> MeasSeries:
    """シリーズ no を読む。ヘッダ (H) のあと 06 でデータブロック (B) を促し、E で終端。"""
    ser = serial.Serial(port, baud, timeout=0.05)
    try:
        ser.reset_input_buffer()
        _write(ser, build_frame("V", bytes([no])))
        head = _read_frame(ser, timeout=5.0)
        series = parse_header(head)
        chunks: list[bytes] = []
        raw = head
        while True:
            ser.write(b"\x06")
            fr = _read_frame(ser, timeout=5.0)
            raw += fr
            if fr[2] == 0x45:                      # 'E' = 終端
                break
            if fr[2] == 0x42:                      # 'B' = データブロック
                payload = fr[3:fr[1]]
                chunks.append(payload[2:])         # 先頭 2 バイトはワード番地
            else:
                break
        stream = b"".join(chunks)
        series.records = decode_records(stream, series.desc_fmt)
        series.raw = raw
        return series
    finally:
        ser.close()
