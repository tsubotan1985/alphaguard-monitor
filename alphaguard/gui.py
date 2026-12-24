"""AlphaGUARD Monitor — PySide6 GUI."""
from __future__ import annotations

import csv
import os
import shutil
import sys
import threading
import time
from datetime import datetime

import pyqtgraph as pg
from PySide6.QtCore import QSettings, Qt, QThread, Signal
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout,
    QHBoxLayout, QInputDialog, QLabel, QMainWindow, QMessageBox, QPushButton,
    QSpinBox, QStatusBar, QTabWidget, QVBoxLayout, QWidget,
)

from . import memory, storage
from .device import AlphaGuard, list_ports
from .protocol import Status


class MemWorker(QThread):
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, port: str, baud: int, no: int | None = None, delay: float = 0.0):
        super().__init__()
        self.port, self.baud, self.no, self.delay = port, baud, no, delay

    def run(self) -> None:
        try:
            if self.delay:
                time.sleep(self.delay)
            if self.no is None:
                self.done.emit(memory.read_directory(self.port, self.baud))
            else:
                self.done.emit(memory.read_series(self.port, self.baud, self.no))
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))

ACCENT = "#B5442A"     # 朱
INK = "#1F1F1F"
MUTED = "#6E6A63"
PAPER = "#FAF9F6"
LINE = "#E3DFD6"
CARD = "#FFFFFF"

QSS = f"""
QWidget {{ background: {PAPER}; color: {INK}; font-family: "Yu Gothic UI", "Meiryo", sans-serif; font-size: 13px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 20px; font-weight: 700; }}
QLabel#subtitle {{ color: {MUTED}; font-size: 12px; }}
QFrame#card {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 10px; }}
QLabel#cardTitle {{ color: {MUTED}; font-size: 12px; }}
QLabel#cardValue {{ font-size: 30px; font-weight: 700; }}
QLabel#cardUnit {{ color: {MUTED}; font-size: 12px; }}
QLabel#chip {{ color: {MUTED}; font-size: 12px; }}
QComboBox, QSpinBox {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 6px; padding: 4px 8px; }}
QPushButton {{ background: {CARD}; border: 1px solid {LINE}; border-radius: 6px; padding: 6px 14px; }}
QPushButton:hover {{ border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton#primary {{ background: #2A2520; color: white; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: #463E36; color: white; }}
QPushButton#primary:disabled {{ background: #B9B4AA; color: #F2F0EB; }}
QPushButton:disabled {{ color: #B9B4AA; }}
QTabWidget::pane {{ border: 1px solid {LINE}; border-radius: 8px; background: {CARD}; }}
QTabBar::tab {{ background: transparent; padding: 6px 16px; color: {MUTED}; }}
QTabBar::tab:selected {{ color: {ACCENT}; font-weight: 600; }}
QCheckBox {{ background: transparent; }}
"""

pg.setConfigOptions(background="w", foreground="#3A3A3A", antialias=True)


class PollWorker(QThread):
    status = Signal(object)
    failed = Signal(str)

    def __init__(self, dev: AlphaGuard, interval_s: float = 30.0, auto: bool = True):
        super().__init__()
        self.dev = dev
        self._interval = float(interval_s)
        self._auto = auto
        self._wake = threading.Event()
        self._stop = False
        self._first = True

    def set_interval(self, s: float) -> None:
        self._interval = float(s)

    def set_auto(self, on: bool) -> None:
        self._auto = on
        if on:
            self._wake.set()

    def trigger(self) -> None:
        self._wake.set()

    def stop(self) -> None:
        self._stop = True
        self._wake.set()

    def run(self) -> None:
        while not self._stop:
            if self._auto or self._first or self._wake.is_set():
                self._wake.clear()
                self._first = False
                try:
                    st = self.dev.query()
                    if st is None:
                        # たまに 1 回で応答が返らないことがある（60 秒放置後の実測例）ので再試行
                        time.sleep(0.4)
                        st = self.dev.query()
                    if st is not None:
                        self.status.emit(st)
                    else:
                        self.failed.emit("応答なし（フレームを受信できませんでした）")
                except Exception as exc:  # noqa: BLE001
                    if not self._stop:
                        self.failed.emit(str(exc))
            timeout = self._interval if self._auto else None
            self._wake.wait(timeout)


class Card(QFrame):
    def __init__(self, title: str, unit: str):
        super().__init__()
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(2)
        t = QLabel(title)
        t.setObjectName("cardTitle")
        self.value = QLabel("—")
        self.value.setObjectName("cardValue")
        self.unit = QLabel(unit)
        self.unit.setObjectName("cardUnit")
        lay.addWidget(t)
        lay.addWidget(self.value)
        lay.addWidget(self.unit)

    def set(self, text: str) -> None:
        self.value.setText(text)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("AlphaGUARD Monitor")
        self.resize(1180, 820)
        self.settings = QSettings("hermes", "alphaguard-monitor")
        self.dev: AlphaGuard | None = None
        self.worker: PollWorker | None = None
        self.csv_path = storage.DEFAULT_CSV
        self.logged_keys: set[str] = set()
        self.series: dict[str, tuple[list[float], list[float]]] = {
            "radon": ([], []), "temp": ([], []), "hum": ([], []), "press": ([], []),
        }
        self.last_status: Status | None = None

        root = QWidget()
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(20, 16, 20, 12)
        lay.setSpacing(12)

        # ---- header ----
        head = QHBoxLayout()
        tbox = QVBoxLayout()
        tbox.setSpacing(0)
        title = QLabel("AlphaGUARD Monitor")
        title.setObjectName("title")
        sub = QLabel("Genitron / Bertin AlphaGUARD PQ2000 PRO ・ RS232 ライブモニター & ロガー")
        sub.setObjectName("subtitle")
        tbox.addWidget(title)
        tbox.addWidget(sub)
        head.addLayout(tbox)
        head.addStretch(1)

        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(230)
        self.btn_refresh = QPushButton("↻")
        self.btn_refresh.setToolTip("ポート一覧を更新")
        self.baud_combo = QComboBox()
        self.baud_combo.addItem("自動", None)
        for b in (38400, 115200, 9600, 19200):
            self.baud_combo.addItem(f"{b}", b)
        self.btn_connect = QPushButton("接続")
        self.btn_connect.setObjectName("primary")
        head.addWidget(QLabel("ポート"))
        head.addWidget(self.port_combo)
        head.addWidget(self.btn_refresh)
        head.addWidget(QLabel("ボーレート"))
        head.addWidget(self.baud_combo)
        head.addSpacing(6)
        head.addWidget(self.btn_connect)
        lay.addLayout(head)

        # ---- info chips ----
        chips = QHBoxLayout()
        chips.setSpacing(18)
        self.lbl_state = QLabel("● 未接続")
        self.lbl_sn = QLabel("S/N: —")
        self.lbl_fw = QLabel("FW: —")
        self.lbl_devtime = QLabel("装置時刻: —")
        self.lbl_meastime = QLabel("測定時刻: —")
        self.lbl_cycle = QLabel("周期: —")
        for w in (self.lbl_state, self.lbl_sn, self.lbl_fw, self.lbl_devtime,
                  self.lbl_meastime, self.lbl_cycle):
            w.setObjectName("chip")
            chips.addWidget(w)
        chips.addStretch(1)
        lay.addLayout(chips)

        # ---- KPI cards ----
        cards = QHBoxLayout()
        cards.setSpacing(12)
        self.card_radon = Card("Rn 濃度", "Bq/m³")
        self.card_radon.value.setStyleSheet(f"color: {ACCENT};")
        self.card_temp = Card("温度", "°C")
        self.card_hum = Card("相対湿度", "%RH")
        self.card_press = Card("気圧", "mbar")
        for c in (self.card_radon, self.card_temp, self.card_hum, self.card_press):
            cards.addWidget(c, 1)
        lay.addLayout(cards)

        # ---- plots ----
        self.tabs = QTabWidget()

        self.plot_radon = pg.PlotWidget(axisItems={"bottom": pg.DateAxisItem()})
        self.plot_radon.setLabel("left", "Rn 濃度", units="Bq/m³")
        self.plot_radon.showGrid(x=True, y=True, alpha=0.25)
        self.plot_radon.getPlotItem().setContentsMargins(10, 10, 16, 10)
        self.curve_radon = self.plot_radon.plot([], [], pen=pg.mkPen(ACCENT, width=2),
                                                symbol="o", symbolSize=5,
                                                symbolBrush=ACCENT, symbolPen=None)
        self.tabs.addTab(self.plot_radon, "Rn 濃度")

        self.env_widget = pg.GraphicsLayoutWidget()
        self.env_widget.ci.setContentsMargins(10, 10, 16, 10)
        self.plot_env = self.env_widget.addPlot(row=0, col=0,
                                                axisItems={"bottom": pg.DateAxisItem()})
        self.plot_env.setLabel("left", "温度 (°C) / 湿度 (%RH)")
        self.plot_env.showGrid(x=True, y=True, alpha=0.25)
        self.plot_env.addLegend(offset=(10, 10))
        self.curve_temp = self.plot_env.plot([], [], pen=pg.mkPen("#c06014", width=2), name="温度 (°C)")
        self.curve_hum = self.plot_env.plot([], [], pen=pg.mkPen("#2E86AB", width=2), name="湿度 (%RH)")
        self.plot_press = self.env_widget.addPlot(row=1, col=0,
                                                 axisItems={"bottom": pg.DateAxisItem()})
        self.plot_press.setLabel("left", "気圧", units="mbar")
        self.plot_press.showGrid(x=True, y=True, alpha=0.25)
        self.curve_press = self.plot_press.plot([], [], pen=pg.mkPen("#4B6B3C", width=2))
        self.tabs.addTab(self.env_widget, "環境（温度・湿度・気圧）")
        lay.addWidget(self.tabs, 1)

        for p in (self.plot_radon, self.plot_env, self.plot_press):
            p.getViewBox().setDefaultPadding(0.10)
            p.getAxis("left").enableAutoSIPrefix(False)
            p.getAxis("bottom").enableAutoSIPrefix(False)
        self._attach_hover(self.plot_radon, {"radon": ("Rn", "Bq/m³", 1)})
        self._attach_hover(self.plot_env, {"temp": ("温度", "°C", 1),
                                           "hum": ("湿度", "%RH", 1)})
        self._attach_hover(self.plot_press, {"press": ("気圧", "mbar", 1)})

        # ---- bottom controls ----
        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        self.btn_now = QPushButton("今すぐ取得")
        self.chk_auto = QCheckBox("自動更新")
        self.chk_auto.setChecked(True)
        self.spin_interval = QSpinBox()
        self.spin_interval.setRange(5, 3600)
        self.spin_interval.setSuffix(" 秒")
        self.spin_interval.setValue(int(self.settings.value("interval_s", 30)))
        self.lbl_csv = QLabel(self._elide(self.csv_path, 52))
        self.lbl_csv.setObjectName("chip")
        self.lbl_csv.setToolTip(self.csv_path)
        self.btn_open_csv = QPushButton("CSVを開く")
        self.btn_save_csv = QPushButton("別名でCSV保存…")
        self.btn_mem = QPushButton("本体データ読出…")
        self.btn_mem.setToolTip("装置内蔵メモリの貯蔵シリーズを読み出します（接続は自動的に切断）")
        bottom.addWidget(self.btn_now)
        bottom.addWidget(self.chk_auto)
        bottom.addWidget(QLabel("間隔"))
        bottom.addWidget(self.spin_interval)
        bottom.addSpacing(12)
        bottom.addWidget(self.lbl_csv)
        bottom.addWidget(self.btn_open_csv)
        bottom.addWidget(self.btn_save_csv)
        bottom.addWidget(self.btn_mem)
        bottom.addStretch(1)
        lay.addLayout(bottom)

        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("ポートを選んで「接続」を押してください。")

        # ---- signals ----
        self.btn_refresh.clicked.connect(self.refresh_ports)
        self.btn_connect.clicked.connect(self.toggle_connect)
        self.btn_now.clicked.connect(self.poll_now)
        self.chk_auto.toggled.connect(self.on_auto_toggled)
        self.spin_interval.valueChanged.connect(self.on_interval_changed)
        self.btn_open_csv.clicked.connect(self.open_csv)
        self.btn_save_csv.clicked.connect(self.save_csv_as)
        self.btn_mem.clicked.connect(self.read_instrument_memory)

        self.refresh_ports()
        self.load_history()
        self._set_connected_ui(False)
        self._update_state_badge(False)

    # ------------------------------------------------------------------ UI helpers
    @staticmethod
    def _elide(text: str, n: int) -> str:
        return text if len(text) <= n else "…" + text[-(n - 1):]

    def refresh_ports(self) -> None:
        import re
        cur = self.port_combo.currentData()
        self.port_combo.clear()
        ports = list_ports()
        for dev, desc in ports:
            clean = re.sub(r"\s*\((COM\d+)\)\s*$", "", desc).strip()
            self.port_combo.addItem(f"{dev} — {clean}" if clean else dev, dev)
        if cur:
            i = self.port_combo.findData(cur)
            if i >= 0:
                self.port_combo.setCurrentIndex(i)
        elif ports:
            last = str(self.settings.value("port", ""))
            i = self.port_combo.findData(last) if last else -1
            if i >= 0:
                self.port_combo.setCurrentIndex(i)
            else:
                # CH340 を優先
                for i, (dev, desc) in enumerate(ports):
                    if "CH340" in desc.upper() or "CH34" in desc.upper():
                        self.port_combo.setCurrentIndex(i)
                        break
        if not ports:
            self.port_combo.addItem("（ポートが見つかりません）", None)

    def _update_state_badge(self, connected: bool) -> None:
        if connected:
            self.lbl_state.setText("● ライブ接続中")
            self.lbl_state.setStyleSheet("color: #2E7D32; font-size: 12px;")
        elif any(self.series[k][1] for k in self.series):
            self.lbl_state.setText("● 履歴表示（オフライン）")
            self.lbl_state.setStyleSheet(f"color: {MUTED}; font-size: 12px;")
        else:
            self.lbl_state.setText("● 未接続")
            self.lbl_state.setStyleSheet("")

    def _set_connected_ui(self, connected: bool) -> None:
        self.port_combo.setEnabled(not connected)
        self.baud_combo.setEnabled(not connected)
        self.btn_refresh.setEnabled(not connected)
        self.btn_connect.setText("切断" if connected else "接続")
        self.btn_now.setEnabled(connected)

    # ------------------------------------------------------------------ connect
    def toggle_connect(self) -> None:
        if self.dev is not None:
            self.disconnect_device()
        else:
            self.connect_device()

    def connect_device(self) -> None:
        port = self.port_combo.currentData()
        if not port:
            QMessageBox.warning(self, "AlphaGUARD Monitor", "シリアルポートが見つかりません。")
            return
        baud = self.baud_combo.currentData()
        self.statusBar().showMessage(f"{port} に接続中…")
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            dev = AlphaGuard(port, baud)
            used = dev.open()
        except Exception as exc:  # noqa: BLE001
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "接続エラー", f"{port} に接続できませんでした:\n{exc}")
            self.statusBar().showMessage("接続失敗")
            return
        QApplication.restoreOverrideCursor()
        self.dev = dev
        self.settings.setValue("port", port)
        self._update_state_badge(True)
        self._set_connected_ui(True)
        self.statusBar().showMessage(f"{port} 接続済み（{used} bps）。取得中…")

        self.worker = PollWorker(dev, interval_s=self.spin_interval.value(),
                                 auto=self.chk_auto.isChecked())
        self.worker.status.connect(self.on_status)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    def disconnect_device(self) -> None:
        if self.worker is not None:
            self.worker.stop()
            self.worker.wait(3000)
            self.worker = None
        if self.dev is not None:
            self.dev.close()
            self.dev = None
        self._set_connected_ui(False)
        self._update_state_badge(False)
        self.statusBar().showMessage("切断しました。")

    # ------------------------------------------------------------------ polling
    def poll_now(self) -> None:
        if self.worker is None:
            return
        if not self.chk_auto.isChecked():
            self.worker.trigger()

    def on_auto_toggled(self, on: bool) -> None:
        if self.worker is not None:
            self.worker.set_auto(on)

    def on_interval_changed(self, value: int) -> None:
        self.settings.setValue("interval_s", value)
        if self.worker is not None:
            self.worker.set_interval(float(value))

    def on_failed(self, msg: str) -> None:
        self.statusBar().showMessage(f"取得エラー: {msg}")

    # ------------------------------------------------------------------ hover tip
    def _attach_hover(self, plot: pg.PlotWidget, series_map: dict) -> None:
        """series_map: {series_key: (label, unit, digits)}"""
        vline = pg.InfiniteLine(angle=90, movable=False,
                                pen=pg.mkPen("#C9C4BA", width=1, style=Qt.DashLine))
        vline.setZValue(10)
        vline.hide()
        tip = pg.TextItem(anchor=(0, 1), fill=pg.mkBrush(255, 255, 255, 235),
                          border=pg.mkPen("#D8D3C8"))
        tip.setZValue(11)
        tip.hide()
        plot.addItem(vline, ignoreBounds=True)
        plot.addItem(tip, ignoreBounds=True)

        def on_move(scene_pos) -> None:
            vb = plot.getViewBox()
            pos = vb.mapSceneToView(scene_pos)
            x = pos.x()
            rows, nearest = [], None
            for key, (label, unit, digits) in series_map.items():
                xs, ys = self.series[key]
                if not xs:
                    continue
                j = min(range(len(xs)), key=lambda k: abs(xs[k] - x))
                rows.append(f"{label} {ys[j]:.{digits}f} {unit}")
                if nearest is None or abs(xs[j] - x) < abs(nearest - x):
                    nearest = xs[j]
            if not rows or nearest is None:
                vline.hide()
                tip.hide()
                return
            vline.setPos(nearest)
            vline.show()
            stamp = datetime.fromtimestamp(nearest).strftime("%Y-%m-%d %H:%M")
            tip.setHtml(f"<div style='font-size:11px;color:#3A3A3A;background:#ffffff'>"
                        f"{stamp}<br>" + "<br>".join(rows) + "</div>")
            tip.setPos(nearest, pos.y())
            tip.show()

        plot.scene().sigMouseMoved.connect(on_move)

    # ------------------------------------------------------------------ data
    def on_status(self, st: Status) -> None:
        self.last_status = st
        self.card_radon.set(f"{st.radon:.1f}")
        self.card_temp.set(f"{st.temperature:.1f}")
        self.card_hum.set(f"{st.humidity:.1f}")
        self.card_press.set(f"{st.pressure:.1f}")
        self.lbl_sn.setText(f"S/N: {st.serial or '—'}")
        self.lbl_fw.setText(f"FW: {st.firmware or '—'}")
        self.lbl_devtime.setText("装置時刻: " + (st.device_time.strftime("%Y-%m-%d %H:%M:%S")
                                            if st.device_time else "—"))
        self.lbl_meastime.setText("測定時刻: " + (st.meas_time.strftime("%Y-%m-%d %H:%M:%S")
                                              if st.meas_time else "—"))
        self.lbl_cycle.setText(f"周期: {st.cycle_min} 分")
        now = datetime.now()
        self.statusBar().showMessage(f"最終取得 {now.strftime('%H:%M:%S')} ・ "
                                     f"装置時刻 {st.device_time.strftime('%H:%M:%S') if st.device_time else '—'}")

        key = st.meas_time.strftime("%Y-%m-%d %H:%M:%S") if st.meas_time else None
        is_new = key is not None and key not in self.logged_keys
        if is_new:
            try:
                storage.append_row(self.csv_path, st)
            except Exception as exc:  # noqa: BLE001
                self.statusBar().showMessage(f"CSV 追記に失敗: {exc}")
            else:
                self.logged_keys.add(key)
                self._add_point(st, acquired=st.meas_time)

    def _add_point(self, st: Status, acquired: datetime | None) -> None:
        t = (st.meas_time or acquired or datetime.now()).timestamp()
        for name, value in (("radon", st.radon), ("temp", st.temperature),
                            ("hum", st.humidity), ("press", st.pressure)):
            xs, ys = self.series[name]
            xs.append(t)
            ys.append(value)
        self._refresh_curves()

    def _refresh_curves(self) -> None:
        self.curve_radon.setData(*self.series["radon"])
        self.curve_temp.setData(*self.series["temp"])
        self.curve_hum.setData(*self.series["hum"])
        self.curve_press.setData(*self.series["press"])
        xs = self.series["radon"][0]
        plots = (self.plot_radon, self.plot_env, self.plot_press)
        if not xs:
            return
        lo, hi = min(xs), max(xs)
        min_span = 1200.0  # 20 分。1 点だけのとき秒スケールになるのを防ぐ
        if hi - lo < min_span:
            mid = (lo + hi) / 2.0
            for p in plots:
                p.setXRange(mid - min_span / 2, mid + min_span / 2, padding=0.0)
        else:
            for p in plots:
                p.enableAutoRange(axis="x", enable=True)

    def load_history(self) -> None:
        rows = storage.load_rows(self.csv_path)
        pts: dict[str, list[tuple[float, float]]] = {k: [] for k in self.series}
        for r in rows:
            dt = r.get("meas_time_dt") or r.get("acquired_at_dt")
            if dt is None:
                continue
            key = r.get("meas_time") or ""
            if key:
                self.logged_keys.add(key)
            for name, col in (("radon", "radon_bq_m3_f"), ("temp", "temperature_c_f"),
                              ("hum", "humidity_rh_f"), ("press", "pressure_mbar_f")):
                v = r.get(col)
                if v is not None:
                    pts[name].append((dt.timestamp(), v))
        for name, seq in pts.items():
            seq.sort(key=lambda kv: kv[0])
            self.series[name] = ([p[0] for p in seq], [p[1] for p in seq])
        self._refresh_curves()
        if rows:
            last = rows[-1]
            if last.get("radon_bq_m3_f") is not None:
                self.card_radon.set(f"{last['radon_bq_m3_f']:.1f}")
                self.card_temp.set(f"{last['temperature_c_f']:.1f}")
                self.card_hum.set(f"{last['humidity_rh_f']:.1f}")
                self.card_press.set(f"{last['pressure_mbar_f']:.1f}")
            self.statusBar().showMessage(f"履歴 {len(rows)} 件を読み込みました。")

    # ------------------------------------------------------------------ 本体メモリ
    def read_instrument_memory(self) -> None:
        port = self.port_combo.currentData()
        if not port:
            return
        if self.dev is not None:
            self.disconnect_device()
        self._mem_port = port
        self._mem_worker = MemWorker(port, 38400, None)
        self._mem_worker.done.connect(self._on_dir_ready)
        self._mem_worker.failed.connect(self._on_mem_failed)
        self.btn_mem.setEnabled(False)
        self.statusBar().showMessage("本体の測定シリーズ一覧を取得中…")
        self._mem_worker.start()

    def _on_mem_failed(self, msg: str) -> None:
        self.btn_mem.setEnabled(True)
        self.statusBar().showMessage("本体読み出し失敗")
        QMessageBox.warning(self, "本体データ", f"読み出しに失敗しました:\n{msg}")

    def _on_dir_ready(self, entries) -> None:
        from datetime import datetime as _dt
        self.btn_mem.setEnabled(True)
        if not entries:
            self.statusBar().showMessage("貯蔵シリーズはありません")
            QMessageBox.information(self, "本体データ", "装置に貯蔵シリーズはありません。")
            return
        fmt = lambda d: d.strftime("%Y-%m-%d %H:%M:%S") if d else "?"
        labels = [f"No.{e.no}  {fmt(e.start)} 〜 {fmt(e.end)}" for e in entries]
        label, ok = QInputDialog.getItem(self, "本体データ", "読み出すシリーズ:",
                                        labels, 0, False)
        if not ok:
            return
        no = entries[labels.index(label)].no
        self.statusBar().showMessage(f"シリーズ No.{no} を読み出し中…（装置の応答待ち 31 秒）")
        self._mem_no = no
        self.btn_mem.setEnabled(False)
        self._mem_worker = MemWorker(self._mem_port, 38400, no, delay=memory.COOLDOWN)
        self._mem_worker.done.connect(self._on_series_ready)
        self._mem_worker.failed.connect(self._on_mem_failed)
        self._mem_worker.start()

    def _on_series_ready(self, series) -> None:
        self.btn_mem.setEnabled(True)
        out_dir = os.path.dirname(self.csv_path)
        os.makedirs(out_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        raw_path = os.path.join(out_dir, f"alphaguard_series_{series.no}_{stamp}.hex")
        with open(raw_path, "w") as fh:
            fh.write(series.raw.hex(" "))
        csv_path = raw_path[:-4] + ".csv"
        names = series.field_names
        times = series.row_times()
        with open(csv_path, "w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["time"] + names)
            for t, row in zip(times, series.records):
                w.writerow([t.strftime("%Y-%m-%d %H:%M:%S") if t else ""]
                           + [f"{v:.6g}" for v in row])
        msg = (f"シリーズ No.{series.no}\n"
               f"期間: {series.start} 〜 {series.end}\n"
               f"周期: {series.cycle_min} 分 ・ {len(series.records)} 点"
               f"（{len(names)} 項目）\n"
               f"生フレーム: {raw_path}\n値一覧: {csv_path}")
        self.statusBar().showMessage(f"シリーズ No.{series.no} を保存しました")
        QMessageBox.information(self, "本体データ", msg)

    # ------------------------------------------------------------------ CSV
    def open_csv(self) -> None:
        storage.ensure_csv(self.csv_path)
        try:
            os.startfile(self.csv_path)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            os.startfile(os.path.dirname(self.csv_path))  # type: ignore[attr-defined]

    def save_csv_as(self) -> None:
        storage.ensure_csv(self.csv_path)
        default = os.path.join(os.path.expanduser("~"), "Documents",
                               f"alphaguard_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
        dst, _ = QFileDialog.getSaveFileName(self, "CSV を別名で保存", default, "CSV (*.csv)")
        if not dst:
            return
        try:
            shutil.copyfile(self.csv_path, dst)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "保存エラー", str(exc))
            return
        self.statusBar().showMessage(f"保存しました: {dst}")

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.worker is not None:
            self.worker.stop()
            self.worker.wait(3000)
        if self.dev is not None:
            self.dev.close()
        super().closeEvent(event)


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    w = MainWindow()
    w.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
