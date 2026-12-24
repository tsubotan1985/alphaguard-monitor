"""pytest なしで回す簡易テストランナー（tests/ の test_* 関数を呼ぶ）。"""
import importlib
import os
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

fail = 0
for modname in ("test_protocol", "test_memory"):
    mod = importlib.import_module(modname)
    for name in sorted(dir(mod)):
        if name.startswith("test_") and callable(getattr(mod, name)):
            try:
                getattr(mod, name)()
                print("PASS", modname, name)
            except Exception:  # noqa: BLE001
                fail += 1
                print("FAIL", modname, name)
                traceback.print_exc()
print("failures:", fail)
sys.exit(1 if fail else 0)
