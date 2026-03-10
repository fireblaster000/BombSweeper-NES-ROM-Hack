#!/usr/bin/env python3
"""
BombSweeper NES ROM Hack: Apply All Modifications

Applies all modifications to a clean BombSweeper.nes ROM:
  1. Extra lives (3 -> 5, +1 bonus life per level completed)
  2. More time per level (50/40 ticks -> 99 ticks, ~50 seconds)
  3. Level select on title screen (LEFT/RIGHT or A/B to cycle levels 1-99)
  4. Phase through walls (phase count = level number, scales with progress)
  5. Level select screen (dedicated screen after pressing START)
  6. Death decrements level (dying steps back one level, min level 1)
  7. Fix 2-digit lives display (lives > 9 now shows both digits correctly)

Usage:
  python apply_all_mods.py rom/BombSweeper.nes [output.nes]

Expected input ROM SHA-256:
  211bb7710e136be04e8acd391af9a29c3720053e2744729f6b9b2d758b876972
"""

import hashlib
import sys

EXPECTED_SHA256 = "211bb7710e136be04e8acd391af9a29c3720053e2744729f6b9b2d758b876972"

# All patches as (file_offset, original_bytes_hex, modified_bytes_hex, description)
PATCHES = [
    # =========================================================================
    # MOD 1: Extra lives (3 -> 5, +1 per level)
    # =========================================================================
    (0x0AD5, "A902", "A904",
     "Lives: LDA #$02 -> LDA #$04 at $CAC5 (3 -> 5 starting lives)"),
    (0x0C18, "4C57C2", "4CC0E4",
     "Board update hook: JMP $C257 -> JMP $E4C0 at $CC08 (+1 life per level)"),
    (0x24D0,
     "00" * 5,
     "E6604C57C2",
     "New: level_advance_bonus at $E4C0 (INC lives, JMP $C257)"),

    # =========================================================================
    # MOD 2: More time per level
    # =========================================================================
    (0x0B34, "A55E", "A963",
     "Timer: LDA $5E -> LDA #$63 at $CB24 (99 ticks = ~50 seconds)"),

    # =========================================================================
    # MOD 3: Level select on title screen
    # =========================================================================
    (0x0010, "2044C9", "208CE3",
     "Title init hook: JSR $C944 -> JSR $E38C at $C000"),
    (0x239C, "00000000000000", "A901856B4C44C9",
     "New: enable_level_select at $E38C (set autorepeat_active=1, JMP $C944)"),

    # =========================================================================
    # MOD 4: Phase through walls
    # =========================================================================
    (0x0AE6, "2044C9", "2027E3",
     "Level init hook: JSR $C944 -> JSR $E327 at $CAD6"),
    (0x0C7D, "B98000C902900160", "202EE3900360EAEA",
     "RIGHT wall check hook at $CC6D -> JSR $E32E"),
    (0x0C2F, "B98000C902900160", "2046E3900360EAEA",
     "LEFT wall check hook at $CC1F -> JSR $E346"),
    (0x0CD0, "B980004A900160", "205EE3900260EA",
     "UP wall check hook at $CCC0 -> JSR $E35E"),
    (0x0D28, "B980004A900160", "2075E3900260EA",
     "DOWN wall check hook at $CD18 -> JSR $E375"),
    (0x2337,
     "00" * 101,
     "A52B856D4C44C9"
     "B98000C902901048A56DF008C66D6868684C92CC68386060"
     "B98000C902901048A56DF008C66D6868684C42CC68386060"
     "B980004A901048A56DF008C66D6868684CE6CC68386060"
     "B980004A901048A56DF008C66D6868684C3FCD68386060",
     "New code block at $E327 (101 bytes: phase check routines, count=level#)"),

    # =========================================================================
    # MOD 5: Level select screen
    # =========================================================================
    (0x00D5, "A902850560", "4C93E3EAEA",
     "START handler hook: LDA #$02;STA $05;RTS -> JMP $E393;NOP;NOP at $C0C5"),
    (0x23A3,
     "00" * 301,
     "2044C9206FC9AD0220A9218D0620A98A8D0620A200"
     "BDA9E48D0720E8E00CD0F52081E4AD0220A9228D06"
     "20A92B8D0620A200BDB5E48D0720E8E00BD0F5AD02"
     "20A93F8D0620A9008D0620A90F8D0720A9308D0720"
     "A90F8D07208D0720A21C8D0720CAD0FAA900850085"
     "01852D8D00012053C9A50D856EA9008507A507F0FC"
     "A56E49FF250D856F2910D05CA56F2981D015A56F29"
     "42D01DA56F2908D023A56F2904D02C4C05E4E62BA5"
     "2BC964902FA901852BD029C62BA52BD023A963852B"
     "D01DA52B18690AC964901238E9634C6DE4A52B38E9"
     "0AF002B003186963852BA921A0CF2043C84C05E420"
     "44C9A902850560AD0220A9218D0620A9CF8D0620A5"
     "2BA200C90A9005E90AE8B0F709D0488A09D08D0720"
     "688D072060ECDEE5DEDCED00E5DEEFDEE5E9EBDEEC"
     "CC00ECEDDAEBED",
     "Level select screen at $E393 (301 bytes: screen setup + input loop)"),

    # =========================================================================
    # MOD 6: Death decrements level (dying goes back one level, min 1)
    #
    # Hooks the 6-byte death sequence at $CBC9 to also DEC $2B (level).
    # If level would go below 1, it clamps to 1.
    # Game over path (lives exhausted) is unchanged.
    # =========================================================================
    (0x0BD9, "C6601002A206", "20D5E4EAEAEA",
     "Death hook ($CBC9): JSR $E4D5 + 3xNOP (death decrements level)"),
    (0x24E5,
     "00" * 25,
     "C660"      # DEC $60  (lives--)
     "1008"      # BPL +8   (-> still_alive at $E4E1)
     "A206"      # LDX #$06 (game over state)
     "4C0CD1"    # JMP $D10C
     "000000"    # padding
     "C62B"      # DEC $2B  (level--)        <- BPL target ($E4E1)
     "A52B"      # LDA $2B
     "C901"      # CMP #$01
     "B002"      # BCS +2   (skip if level >= 1)
     "A901"      # LDA #$01
     "852B"      # STA $2B  (level = max(level, 1))
     "60",       # RTS      -> $CBCF -> JMP $D10C (X=3, normal death)
     "New: death_with_level_dec at $E4D5 (25 bytes)"),

    # =========================================================================
    # MOD 7: Fix 2-digit lives display
    #
    # render_number_small is invoked with LDX #$01 (1 digit) for the lives
    # counter. Once lives can exceed 9 (mod 1 grants +1 per level), the tens
    # digit is invisible. Change to LDX #$02 so both digits render.
    # =========================================================================
    (0x086D, "01", "02",
     "Lives display fix ($C85D): LDX #$01 -> LDX #$02 (2-digit render)"),
]


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.nes> [output.nes]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "BombSweeper_modded.nes"

    with open(input_path, "rb") as f:
        rom = bytearray(f.read())

    if rom[:4] != b"NES\x1a":
        print("Error: not a valid iNES ROM", file=sys.stderr)
        sys.exit(1)

    sha = hashlib.sha256(rom).hexdigest()
    if sha != EXPECTED_SHA256:
        print(f"Warning: ROM SHA-256 mismatch", file=sys.stderr)
        print(f"  Expected: {EXPECTED_SHA256}", file=sys.stderr)
        print(f"  Actual:   {sha}", file=sys.stderr)

    print("Applying all mods to BombSweeper.nes:")
    for offset, orig_hex, mod_hex, desc in PATCHES:
        original = bytes.fromhex(orig_hex)
        modified = bytes.fromhex(mod_hex)

        actual = rom[offset : offset + len(original)]
        if actual != original:
            print(
                f"  FAIL at 0x{offset:04X}: expected {orig_hex.upper()}, "
                f"found {actual.hex().upper()}",
                file=sys.stderr,
            )
            sys.exit(1)

        rom[offset : offset + len(modified)] = modified
        print(f"  OK  0x{offset:04X}: {desc}")

    with open(output_path, "wb") as f:
        f.write(rom)

    print(f"\nAll mods applied successfully.")
    print(f"Output: {output_path}")
    print(f"SHA-256: {hashlib.sha256(rom).hexdigest()}")


if __name__ == "__main__":
    main()