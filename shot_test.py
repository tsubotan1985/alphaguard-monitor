"""アプリ起動→ウィンドウを前面に出してスクリーンショットを撮る。"""
import ctypes
import subprocess
import sys
import time
from ctypes import wintypes

from PIL import ImageGrab

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

user32 = ctypes.windll.user32

p = subprocess.Popen([sys.executable, "run.py"], cwd=r"C:\Users\youichi\Documents\Work\Python\alphaguard-monitor")
hwnd = None
for _ in range(40):
    time.sleep(0.5)
    hwnd = user32.FindWindowW(None, "AlphaGUARD Monitor")
    if hwnd:
        break
print("hwnd", hwnd)
if hwnd:
    user32.ShowWindow(hwnd, 9)       # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    time.sleep(1.0)
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    box = (rect.left, rect.top, rect.right, rect.bottom)
    print("rect", box)
    img = ImageGrab.grab(bbox=box)
    img.save("screenshot.png")
    print("saved", img.size)
time.sleep(0.5)
p.terminate()
print("terminated")
