#!/usr/bin/env python3
"""
BombSweeper NES ROM Hack: Extra Lives (3 -> 5, +1 per level completed)

The original game gives the player 3 lives. The lives counter at zero-page $60 is initialized to 3 in state_game_setup ($CAC5) and counts down to -1
(BPL check), so value N means N+1 lives. Changing 3 -> 4 gives 5 lives.

Additionally, this mod hooks state 16 (board_update at $CC08) to grant +1 life each time a level is completed. The hook redirects JMP $C257
to new code at $E4C0 that does INC $60 before jumping to the original.

Patches:
  1. CPU $CAC5 (file 0x0AD5): LDA #$02 -> LDA #$04  (5 starting lives)
  2. CPU $CC08 (file 0x0C18): JMP $C257 -> JMP $E4C0  (hook board_update)
  3. CPU $E4C0 (file 0x24D0): 5 bytes new code  (INC $60; JMP $C257)
"""

import sys

PATCHES = [
    {
        "offset": 0x0AD5,
        "original": bytes([0xA9, 0x02]),           # LDA #$02 (3 lives)
        "modified": bytes([0xA9, 0x04]),           # LDA #$04 (5 lives)
        "desc": "Starting lives: 3 -> 5",
    },
    {
        "offset": 0x0C18,
        "original": bytes([0x4C, 0x57, 0xC2]),     # JMP $C257
        "modified": bytes([0x4C, 0xC0, 0xE4]),     # JMP $E4C0
        "desc": "Hook board_update for +1 life per level",
    },
    {
        "offset": 0x24D0,
        "original": bytes(5),                       # 5 zero bytes
        "modified": bytes([
            0xE6, 0x60,             # INC $60  (lives++)
            0x4C, 0x57, 0xC2,       # JMP $C257  (original destination)
        ]),
        "desc": "New: level_advance_bonus at $E4C0",
    },
]


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.nes> [output.nes]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "BombSweeper_extra_lives.nes"

    with open(input_path, "rb") as f:
        rom = bytearray(f.read())

    if rom[:4] != b"NES\x1a":
        print("Error: not a valid iNES ROM", file=sys.stderr)
        sys.exit(1)

    for p in PATCHES:
        actual = rom[p["offset"] : p["offset"] + len(p["original"])]
        if actual != p["original"]:
            print(f"Error at 0x{p['offset']:04X}: expected {p['original'].hex().upper()}, "
                  f"found {actual.hex().upper()}", file=sys.stderr)
            sys.exit(1)
        rom[p["offset"] : p["offset"] + len(p["modified"])] = p["modified"]
        print(f"  {p['desc']}")

    with open(output_path, "wb") as f:
        f.write(rom)

    print(f"Patched: starting lives 3 -> 5, +1 life per level completed")
    print(f"Written to {output_path}")


if __name__ == "__main__":
    main()
