h = open(r"C:\Users\youichi\Documents\Work\Python\alphaguard-monitor\resp_V.hex").read().split()
b = bytes(int(x, 16) for x in h)
print("len", len(b))
for i in range(0, len(b), 16):
    print(f"{i:3d}: " + " ".join(f"{x:02x}" for x in b[i:i + 16]))
i = b.find(bytes([0x0a]))
print("0x0a at", i)
vals = [int.from_bytes(b[j:j + 2], "big") for j in range(i + 1, len(b) - 5, 2)]
print("BE16 n=", len(vals), vals)
vals_le = [int.from_bytes(b[j:j + 2], "little") for j in range(i + 1, len(b) - 5, 2)]
print("LE16:", vals_le)
