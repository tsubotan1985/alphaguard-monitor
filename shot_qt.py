"""GUI の見た目 QA 用: ウィンドウを直接レンダリングして PNG 保存（サンプルデータ注入）。"""
import os
import sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication  # noqa: E402

from alphaguard import gui  # noqa: E402
from alphaguard.protocol import Status  # noqa: E402


def main() -> None:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(gui.QSS)
    w = gui.MainWindow()
    w.csv_path = os.path.join(os.environ.get("TEMP", "."), "alphaguard_shot_dummy.csv")
    if os.path.exists(w.csv_path):
        os.remove(w.csv_path)
    w.logged_keys.clear()
    w.show()

    # サンプルデータ 12 点 (10 分周期)
    base = datetime(2026, 12, 24, 11, 0)
    vals_run = [26.0, 14.0, 12.0, 9.0, 7.0, 8.5, 11.0, 16.0, 22.0, 30.0, 34.0, 27.0]
    t_run = [25.4, 25.6, 25.8, 26.0, 26.2, 26.4, 26.6, 26.8, 27.0, 27.1, 27.2, 27.0]
    p_run = [1016.2, 1016.4, 1016.6, 1016.8, 1017.0, 1017.1, 1017.2, 1017.4, 1017.6, 1017.8, 1017.6, 1017.4]
    h_run = [44.8, 44.5, 44.0, 43.5, 42.8, 42.0, 41.5, 41.0, 40.5, 40.0, 40.2, 40.6]
    for i in range(12):
        t = base + timedelta(minutes=10 * i)
        st = Status(device_time=t + timedelta(seconds=45), meas_time=t, cycle_min=10,
                    radon=vals_run[i], radon_aux=5.0, temperature=t_run[i],
                    pressure=p_run[i], humidity=h_run[i],
                    serial="EF1479", firmware="E250", raw=b"\x02" * 139)
        w.on_status(st)
    app.processEvents()

    pm = w.grab()
    ok1 = pm.save(os.path.join(ROOT, "screenshot_radon.png"))
    w.tabs.setCurrentIndex(1)
    app.processEvents()
    pm2 = w.grab()
    ok2 = pm2.save(os.path.join(ROOT, "screenshot_env.png"))
    print("saved screenshots:", ok1, ok2, "dummy csv rows:", open(w.csv_path).read().count("\n") - 1)
    w.close()


if __name__ == "__main__":
    main()
