#!/usr/bin/env python3
"""
BombSweeper NES ROM Hack: More Time Per Level

The per-level countdown timer ($5F) is normally initialized from board_width
($5E), giving 50 ticks for Game A (~25s) or 40 ticks for Game B (~20s).
Each tick occurs every 30 frames (0.5s at 60fps).

This patch changes the timer init to always load 99 (the max displayable
2-digit value), giving ~50 seconds per level regardless of game mode.

Patch:
  CPU $CB24 (file 0x0B34): LDA $5E -> LDA #$63
  Original bytes: A5 5E  (load from zero-page board_width)
  Modified bytes: A9 63  (load immediate 99 decimal)
"""

import sys

PATCH_OFFSET = 0x0B34
ORIGINAL = bytes([0xA5, 0x5E])  # LDA $5E (load board_width)
MODIFIED = bytes([0xA9, 0x63])  # LDA #$63 (load 99)


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.nes> [output.nes]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "BombSweeper_more_time.nes"

    with open(input_path, "rb") as f:
        rom = bytearray(f.read())

    if rom[:4] != b"NES\x1a":
        print("Error: not a valid iNES ROM", file=sys.stderr)
        sys.exit(1)

    actual = rom[PATCH_OFFSET : PATCH_OFFSET + len(ORIGINAL)]
    if actual != ORIGINAL:
        print(f"Error: expected {ORIGINAL.hex().upper()} at offset 0x{PATCH_OFFSET:04X}, "
              f"found {actual.hex().upper()}", file=sys.stderr)
        sys.exit(1)

    rom[PATCH_OFFSET : PATCH_OFFSET + len(MODIFIED)] = MODIFIED

    with open(output_path, "wb") as f:
        f.write(rom)

    print(f"Patched: per-level timer -> 99 ticks (~50 seconds)")
    print(f"Written to {output_path}")


if __name__ == "__main__":
    main()
