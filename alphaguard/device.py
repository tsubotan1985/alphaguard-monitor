"""AlphaGUARD のシリアル接続と問い合わせ。"""
from __future__ import annotations

import time

import serial
import serial.tools.list_ports

from .protocol import ACK, HEADER, NAK, REQUEST_TAIL, Status, find_frame

DEFAULT_BAUDS = (38400, 115200, 9600, 19200, 57600, 4800, 1200)


def list_ports() -> list[tuple[str, str]]:
    return [(p.device, p.description or "") for p in serial.tools.list_ports.comports()]


class AlphaGuard:
    """1 本のシリアルポートを占有して問い合わせる。"""

    def __init__(self, port: str, baud: int | None = None, timeout: float = 0.25):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.ser: serial.Serial | None = None
        self.last_raw: bytes = b""

    # ---- open/close -------------------------------------------------
    def open(self) -> int:
        if self.baud:
            self._open_at(self.baud)
            return self.baud
        last_err: Exception | None = None
        for b in DEFAULT_BAUDS:
            try:
                self._open_at(b)
                st = self.query(timeout=1.5)
                if st is not None:
                    self.baud = b
                    return b
            except Exception as exc:  # noqa: BLE001
                last_err = exc
            self._close()
        raise ConnectionError(f"{self.port} で AlphaGUARD の応答なし ({last_err})")

    def _open_at(self, baud: int) -> None:
        self._close()
        self.ser = serial.Serial(self.port, baud, bytesize=8, parity="N",
                                 stopbits=1, timeout=self.timeout)
        time.sleep(0.15)
        self.ser.reset_input_buffer()

    def _close(self) -> None:
        if self.ser is not None:
            try:
                self.ser.close()
            finally:
                self.ser = None

    def close(self) -> None:
        self._close()

    # ---- query ------------------------------------------------------
    def query(self, timeout: float = 2.5) -> Status | None:
        if self.ser is None:
            raise ConnectionError("port not open")
        ser = self.ser
        ser.reset_input_buffer()
        ser.write(bytes([0x02]))
        time.sleep(0.1)
        ser.write(REQUEST_TAIL)
        buf = b""
        deadline = time.time() + timeout
        last_data = None
        while time.time() < deadline:
            chunk = ser.read(ser.in_waiting or 1)
            if chunk:
                buf += chunk
                last_data = time.time()
                frame, _ = find_frame(buf)
                if frame is not None:
                    self.last_raw = frame
                    return _parse(frame)
            if last_data and time.time() - last_data > 0.6:
                break
        self.last_raw = buf
        return None


def _parse(frame: bytes) -> Status:
    from .protocol import parse_frame
    return parse_frame(frame)
