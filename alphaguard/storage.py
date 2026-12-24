"""CSV ログの追記・読み出し。"""
from __future__ import annotations

import csv
import os
from datetime import datetime

from .protocol import Status

CSV_FIELDS = [
    "acquired_at", "device_time", "meas_time", "cycle_min",
    "radon_bq_m3", "temperature_c", "humidity_rh", "pressure_mbar",
    "serial", "firmware", "raw_hex",
]

DEFAULT_DIR = os.path.join(os.path.expanduser("~"), "Documents", "AlphaGuardMonitor")
DEFAULT_CSV = os.path.join(DEFAULT_DIR, "alphaguard_log.csv")


def _fmt_dt(dt: datetime | None) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else ""


def ensure_csv(path: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    if not os.path.exists(path):
        with open(path, "w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerow(CSV_FIELDS)


def append_row(path: str, st: Status, acquired: datetime | None = None) -> None:
    ensure_csv(path)
    acquired = acquired or datetime.now()
    row = {
        "acquired_at": acquired.strftime("%Y-%m-%d %H:%M:%S"),
        "device_time": _fmt_dt(st.device_time),
        "meas_time": _fmt_dt(st.meas_time),
        "cycle_min": st.cycle_min,
        "radon_bq_m3": f"{st.radon:.3f}",
        "temperature_c": f"{st.temperature:.3f}",
        "humidity_rh": f"{st.humidity:.3f}",
        "pressure_mbar": f"{st.pressure:.3f}",
        "serial": st.serial,
        "firmware": st.firmware,
        "raw_hex": st.raw.hex(),
    }
    with open(path, "a", newline="", encoding="utf-8") as fh:
        csv.DictWriter(fh, fieldnames=CSV_FIELDS).writerow(row)


def load_rows(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    out: list[dict] = []
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            parsed = dict(row)
            for key in ("acquired_at", "device_time", "meas_time"):
                parsed[key + "_dt"] = _parse_dt(row.get(key, ""))
            for key in ("radon_bq_m3", "temperature_c", "humidity_rh", "pressure_mbar"):
                parsed[key + "_f"] = _parse_f(row.get(key, ""))
            parsed["cycle_min_i"] = _parse_i(row.get("cycle_min", ""))
            out.append(parsed)
    return out


def _parse_dt(s: str) -> datetime | None:
    if not s:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _parse_f(s: str) -> float | None:
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _parse_i(s: str) -> int | None:
    try:
        return int(float(s))
    except (TypeError, ValueError):
        return None
