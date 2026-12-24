"""実機 E2E テスト: GUI を起動し COM9 に接続、取得・CSV追記・描画を確認する。"""
import os
import sys
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from alphaguard import gui, storage  # noqa: E402

RESULT = os.path.join(ROOT, "e2e_result.txt")


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(gui.QSS)
    w = gui.MainWindow()
    w.show()
    log = []

    def connect():
        i = w.port_combo.findData("COM9")
        if i >= 0:
            w.port_combo.setCurrentIndex(i)
        w.connect_device()
        log.append(f"connected={w.dev is not None}")

    def report_and_quit():
        log.append(f"state={w.lbl_state.text()}")
        log.append(f"cards={w.card_radon.value.text()},{w.card_temp.value.text()},"
                   f"{w.card_hum.value.text()},{w.card_press.value.text()}")
        log.append(f"sn={w.lbl_sn.text()} fw={w.lbl_fw.text()} meas={w.lbl_meastime.text()}")
        log.append(f"series_len={len(w.series['radon'][0])}")
        vr = w.plot_radon.viewRange()[0]
        log.append(f"x_view_span_s={vr[1] - vr[0]:.0f}")
        log.append(f"y_view={w.plot_radon.viewRange()[1]}")
        log.append(f"csv_exists={os.path.exists(w.csv_path)}")
        if os.path.exists(w.csv_path):
            log.append("csv_head=" + open(w.csv_path, encoding="utf-8").readline().strip())
            log.append("csv_rows=" + str(open(w.csv_path, encoding="utf-8").read().count("\n") - 1))
        pm = w.grab()
        ok = pm.save(os.path.join(ROOT, "screenshot_live.png"))
        log.append(f"shot_saved={ok}")
        w.disconnect_device()
        log.append(f"after_disconnect={w.lbl_state.text()}")
        open(RESULT, "w", encoding="utf-8").write("\n".join(log) + "\n")
        w.close()
        app.quit()

    QTimer.singleShot(1000, connect)
    QTimer.singleShot(25000, report_and_quit)
    app.exec()


if __name__ == "__main__":
    main()
    print(open(RESULT, encoding="utf-8").read())
