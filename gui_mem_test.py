"""GUI の本体データ読出ボタンをヘッドレスで最後まで通すテスト（ダイアログは自動選択）。"""
import sys
import time

sys.path.insert(0, r"C:\Users\youichi\Documents\Work\Python\alphaguard-monitor")

from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

from alphaguard import gui  # noqa: E402

called = {"info": []}
QInputDialog.getItem = staticmethod(lambda *a, **k: (a[3][0] if len(a) > 3 else "1", True))
QMessageBox.information = staticmethod(lambda *a, **k: called["info"].append(a[2]) or 0)
QMessageBox.warning = staticmethod(lambda *a, **k: called["info"].append("WARN:" + str(a[2])) or 0)

app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setStyleSheet(gui.QSS)
w = gui.MainWindow()
w.show()
w.read_instrument_memory()
t0 = time.time()
while time.time() - t0 < 70 and not called["info"]:
    app.processEvents()
    time.sleep(0.2)
print("RESULT:", called["info"])
print("STATUS:", w.statusBar().currentMessage())
