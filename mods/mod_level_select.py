#!/usr/bin/env python3
"""
BombSweeper NES ROM Hack: Enable Level Select on Title Screen

The game has a built-in but hidden level select feature on the title screen,
gated by zero-page $6B (autorepeat_active). When $6B is non-zero, pressing
LEFT/RIGHT or A/B on the title screen cycles through levels 1-99 via the
handle_difficulty_select routine ($C0D3). A hidden key combo normally
activates this; this patch enables it by default.

Approach: Hook state_title_init ($C000) to set $6B=1 before calling the
original disable_sprites_bg ($C944). Uses a tail-call (JMP) so the stack
stays clean.

Patches:
  1. CPU $C000 (file 0x0010): JSR $C944 -> JSR $E38C
     Redirects title init to our new routine.

  2. CPU $E38C (file 0x239C): 7 bytes of new code
     enable_level_select:
       LDA #$01        ; A9 01
       STA $6B         ; 85 6B  (autorepeat_active = 1)
       JMP $C944       ; 4C 44 C9  (tail-call original)
"""

import sys

PATCHES = [
    {
        "offset": 0x0010,
        "original": bytes([0x20, 0x44, 0xC9]),         # JSR $C944
        "modified": bytes([0x20, 0x8C, 0xE3]),         # JSR $E38C
        "desc": "Hook state_title_init -> enable_level_select",
    },
    {
        "offset": 0x239C,
        "original": bytes(7),                           # 7 zero bytes
        "modified": bytes([
            0xA9, 0x01,       # LDA #$01
            0x85, 0x6B,       # STA $6B
            0x4C, 0x44, 0xC9, # JMP $C944
        ]),
        "desc": "New routine: enable_level_select at $E38C",
    },
]


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.nes> [output.nes]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "BombSweeper_level_select.nes"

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

    print(f"Patched: level select enabled on title screen (LEFT/RIGHT or A/B to cycle)")
    print(f"Written to {output_path}")


if __name__ == "__main__":
    main()
