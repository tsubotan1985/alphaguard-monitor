"""確定済みフィールドの回帰テスト。"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from alphaguard.protocol import find_frame, parse_frame  # noqa: E402

# 14:10 測定（装置時刻 14:11:15）の実機フレーム
NEW_HEX = open(os.path.join(os.path.dirname(__file__), "frame_new.hex")).read().strip()
# 14:00 測定（装置時刻 14:09:48 -> 14:02:32 時点で取得）の実機フレーム
OLD_HEX = open(os.path.join(os.path.dirname(__file__), "frame_old.hex")).read().strip()


def test_parse_new():
    st = parse_frame(bytes.fromhex(NEW_HEX))
    assert abs(st.radon - 3.0) < 1e-6, st.radon
    assert abs(st.temperature - 25.875) < 1e-6, st.temperature
    assert abs(st.humidity - 41.5) < 1e-6, st.humidity
    assert abs(st.pressure - 1017.242) < 0.01, st.pressure
    assert st.cycle_min == 10
    assert st.serial == "EF1479"
    assert st.firmware == "E250"
    assert st.meas_time == datetime(2026, 12, 24, 14, 10, 0)
    assert st.device_time == datetime(2026, 12, 24, 14, 11, 15)


def test_parse_old():
    st = parse_frame(bytes.fromhex(OLD_HEX))
    assert abs(st.radon - 30.0) < 1e-6, st.radon
    assert abs(st.temperature - 24.875) < 1e-6, st.temperature
    assert abs(st.humidity - 44.75) < 1e-6, st.humidity
    assert abs(st.pressure - 1016.604) < 0.01, st.pressure
    assert st.meas_time == datetime(2026, 12, 24, 14, 0, 0)


def test_find_frame_with_noise():
    new = bytes.fromhex(NEW_HEX)
    buf = b"\x15\x15" + new[:5] + b"\x00" + new
    frame, rest = find_frame(buf)
    assert frame == new, "frame should be found after garbage"
    assert rest == b""


def test_checksum_rejects_corruption():
    new = bytearray(bytes.fromhex(NEW_HEX))
    new[60] ^= 0xFF
    try:
        parse_frame(bytes(new))
    except ValueError as exc:
        assert "checksum" in str(exc)
    else:
        raise AssertionError("corrupted frame accepted")


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
    print("ALL PASS")
