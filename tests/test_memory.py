"""本体メモリ（貯蔵シリーズ）の値デコード回帰テスト。

fixture は実機から 06(ACK) でブロックを促して取得した生フレーム一式 (' | ' 区切り hex)。
"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alphaguard import memory  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name):
    with open(os.path.join(HERE, name)) as fh:
        return [bytes.fromhex(s) for s in fh.read().split(" | ")]


def _series(frames):
    s = memory.parse_header(frames[0])
    chunks = []
    for f in frames[1:]:
        if f[2] == 0x45:                       # 'E' 終端
            break
        assert f[2] == 0x42                    # 'B' ブロック
        chunks.append(f[3:f[1]][2:])           # 先頭 2B はワード番地
    stream = b"".join(chunks)
    s.records = memory.decode_records(stream, s.desc_fmt)
    return s, stream


def test_series1():
    s, stream = _series(_load("resp_V_1_blocks.hex"))
    assert s.no == 1
    assert s.start == datetime(2025, 11, 17, 13, 22, 47)
    assert s.end == datetime(2025, 11, 17, 14, 30, 0)
    assert s.cycle_min == 10
    assert (s.addr_start, s.addr_end) == (0x30A0, 0x30F4)
    assert (s.addr_end - s.addr_start) * 2 == len(stream) == 24 * len(s.records) == 168
    assert len(s.records) == 7
    assert s.field_names[:3] == ["RADON (Bq/m^3)", "RADON ERROR (Bq/m^3)", "QA_CNT"]
    assert abs(s.records[0][0] - 58.0) < 1e-6          # Rn
    assert abs(s.records[0][7] - 21.5) < 1e-6          # 温度
    assert abs(s.records[6][8] - 1012.979) < 0.01      # 気圧
    assert s.row_times()[0] == datetime(2025, 11, 17, 13, 30, 0)
    assert s.row_times()[-1] == s.end


def test_series2():
    s, stream = _series(_load("resp_V_2_blocks.hex"))
    assert s.no == 2
    assert s.start == datetime(2026, 5, 25, 11, 48, 2)
    assert s.end == datetime(2026, 5, 25, 16, 40, 0)
    assert (s.addr_start, s.addr_end) == (0x30F4, 0x325C)
    assert (s.addr_end - s.addr_start) * 2 == len(stream) == 720
    assert len(s.records) == 30
    assert abs(s.records[0][0] - 11.3125) < 1e-6
    assert abs(s.records[0][8] - 1016.0574) < 0.01
    assert abs(s.records[0][9] - 74.5) < 1e-6
    assert abs(s.records[29][0] - 8.6875) < 1e-6
    assert s.row_times()[0] == datetime(2026, 5, 25, 11, 50, 0)


def test_read_value_formats():
    # fmt 1 = FLP2, 2 = FLP4, 3 = 1B, 4/6 = skip, 5 = int32
    assert abs(memory.read_value(bytes([0xC5, 0xDA]), 0, 1)[0] - 27.25) < 1e-6
    assert abs(memory.read_value(bytes([0xCA, 0xFE, 0x2F, 0x60]), 0, 2)[0] - 1016.74) < 0.01
    assert memory.read_value(bytes([0x31]), 0, 3)[0] == 49.0
    assert memory.read_value(bytes([1, 2]), 0, 4) == (0.0, 2)
    assert memory.read_value(bytes([0, 0, 1, 0]), 0, 5)[0] == 256.0
    assert memory.read_value(bytes([9]), 0, 6) == (0.0, 1)
    assert memory.read_value(b"", 0, 0) == (0.0, 0)
