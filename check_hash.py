import hashlib

expected = "211bb7710e136be04e8acd391af9a29c3720053e2744729f6b9b2d758b876972"

with open("BombSweeper.nes", "rb") as f:
    rom = f.read()

actual = hashlib.sha256(rom).hexdigest()
print(f"Expected: {expected}")
print(f"Actual:   {actual}")
print("Match!" if actual == expected else "Mismatch!")