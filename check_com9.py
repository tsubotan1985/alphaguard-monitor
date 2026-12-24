import serial
try:
    s = serial.Serial("COM9", 38400, timeout=0.2)
    s.close()
    print("COM9 free (app not connected)")
except Exception as e:  # noqa: BLE001
    print("COM9 busy ->", e)
