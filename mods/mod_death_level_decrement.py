#!/usr/bin/env python3
"""
BombSweeper NES ROM Hack: Death Decrements Level + Fix 2-Digit Lives Display

=== MOD: Death Decrements Level ===

When the player dies, both lives AND the current level decrement by one.
For example, dying on level 5 with 5 lives sends the player to level 4 with 4 lives. If the player dies with only 1 life remaining, the game
ends normally (game over).

The minimum level is 1 — dying on level 1 keeps the player at level 1.

Implementation:
  The original death handler at $CBC9 does:
    C6 60     DEC $60      (lives--)
    10 02     BPL $CBCF    (branch if lives >= 0 = still alive)
    A2 06     LDX #$06     (game over state)
    4C 0C D1  JMP $D10C

  We hook the 6-byte sequence C6 60 10 02 A2 06 with a JSR to new code
  at $E4D5, which:
    1. DEC $60 (lives--)
    2. If lives < 0 → game over (LDX #6; JMP $D10C)
    3. If lives >= 0 → DEC $2B (level--); clamp to min 1; RTS
  After RTS, the original JMP $D10C at $CBCF runs with X=3 (normal death).

Patches:
  1. CPU $CBC9 (file 0x0BD9): hook death sequence → JSR $E4D5 + NOP×3
  2. CPU $E4D5 (file 0x24E5): new death_with_level_dec routine (25 bytes)

=== FIX: 2-Digit Lives Display ===

The lives HUD counter (\$60) passes LDX #$01 to render_number_small, which
renders only 1 digit. Once lives exceed 9 (possible with the extra-lives mod
that grants +1 per level), only the units digit is shown on screen.

Fix: change LDX #$01 → LDX #$02 so the renderer outputs both tens and
units digits, matching the 2-digit format already used for levels and timer.

Patch:
  3. CPU $C85D (file 0x086D): LDX #$01 → LDX #$02 (2-digit lives display)
"""

import sys

# New routine at $E4D5 (CPU), file offset 0x24E5
# Layout:
#   E4D5: C6 60     DEC $60       lives--
#   E4D7: 10 08     BPL +8        branch to E4E1 (still_alive) if lives >= 0
#   E4D9: A2 06     LDX #$06      game over state
#   E4DB: 4C 0C D1  JMP $D10C     game over
#   E4DE: 00 00 00  (padding / unreachable)
#   E4E1: C6 2B     DEC $2B       level--           <- BPL target
#   E4E3: A5 2B     LDA $2B
#   E4E5: C9 01     CMP #$01
#   E4E7: B0 02     BCS +2        skip if level >= 1
#   E4E9: A9 01     LDA #$01      clamp to min 1
#   E4EB: 85 2B     STA $2B       store level (always; harmless when already >= 1)
#   E4ED: 60        RTS           → back to $CBCF → JMP $D10C with X=3 (normal death)

DEATH_ROUTINE_ADDR = 0xE4D5
DEATH_ROUTINE_FILE = 0x24E5
DEATH_ROUTINE = bytes([
    0xC6, 0x60,             # DEC $60  (lives--)
    0x10, 0x08,             # BPL +8   (-> E4E1 = still_alive)
    0xA2, 0x06,             # LDX #$06 (game over state)
    0x4C, 0x0C, 0xD1,       # JMP $D10C
    0x00, 0x00, 0x00,       # padding  (3 bytes; BPL skips to E4E1 = E4D5+12)
    0xC6, 0x2B,             # DEC $2B  (level--)
    0xA5, 0x2B,             # LDA $2B
    0xC9, 0x01,             # CMP #$01
    0xB0, 0x02,             # BCS +2   (>= 1 → skip)
    0xA9, 0x01,             # LDA #$01
    0x85, 0x2B,             # STA $2B  (level = max(level, 1))
    0x60,                   # RTS
])

PATCHES = [
    # 1. Hook the 6-byte death sequence at $CBC9 (file 0x0BD9)
    {
        "offset": 0x0BD9,
        "original": bytes([0xC6, 0x60, 0x10, 0x02, 0xA2, 0x06]),
        "modified": bytes([
            0x20, DEATH_ROUTINE_ADDR & 0xFF, (DEATH_ROUTINE_ADDR >> 8) & 0xFF,
            0xEA, 0xEA, 0xEA,   # NOP NOP NOP (pad to 6 bytes)
        ]),
        "desc": f"Death hook ($CBC9): JSR ${DEATH_ROUTINE_ADDR:04X} + 3×NOP",
    },
    # 2. New routine at $E4D5 (file 0x24E5)
    {
        "offset": DEATH_ROUTINE_FILE,
        "original": bytes(len(DEATH_ROUTINE)),   # expect zeros (unused space)
        "modified": DEATH_ROUTINE,
        "desc": f"New: death_with_level_dec at ${DEATH_ROUTINE_ADDR:04X} ({len(DEATH_ROUTINE)} bytes)",
    },
    # 3. Fix lives display: LDX #$01 → LDX #$02 at $C85D (file 0x086D)
    {
        "offset": 0x086D,
        "original": bytes([0x01]),
        "modified": bytes([0x02]),
        "desc": "Lives display fix ($C85D): LDX #$01 → LDX #$02 (2-digit render)",
    },
]


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.nes> [output.nes]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "BombSweeper_death_level_dec.nes"

    with open(input_path, "rb") as f:
        rom = bytearray(f.read())

    if rom[:4] != b"NES\x1a":
        print("Error: not a valid iNES ROM", file=sys.stderr)
        sys.exit(1)

    for p in PATCHES:
        actual = rom[p["offset"] : p["offset"] + len(p["original"])]
        if actual != p["original"]:
            print(
                f"Error at 0x{p['offset']:04X}: expected {p['original'].hex().upper()}, "
                f"found {actual.hex().upper()}",
                file=sys.stderr,
            )
            sys.exit(1)
        rom[p["offset"] : p["offset"] + len(p["modified"])] = p["modified"]
        print(f"  {p['desc']}")

    with open(output_path, "wb") as f:
        f.write(rom)

    print(f"Patched: death decrements level (min 1); lives display shows 2 digits")
    print(f"Written to {output_path}")


if __name__ == "__main__":
    main()
