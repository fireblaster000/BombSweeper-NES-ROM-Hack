#!/usr/bin/env python3
"""
BombSweeper NES ROM Hack: Phase Through Walls (scales with level)

BombSweeper is a maze puzzle game where the player pushes walls to create
paths to bombs. A wall can only be pushed if the cell beyond it is empty.
When another wall blocks the push, the player is stuck.

This patch adds a "phase" ability: when a wall push is blocked by a
neighbor wall, the player passes through the wall instead. The wall
stays in place; the cursor simply moves past it. The number of phases
per level equals the level number (level 1 = 1 phase, level 5 = 5, etc.).

Implementation:
  - Zero-page $6D stores phase_count (unused in original game)
  - At level start (state_board_init_wait), phase_count is set to
    difficulty_level ($2B), so it scales with progression
  - All 4 direction handlers in draw_board ($CBD3) are hooked at the
    neighbor-wall check. When blocked and phase_count > 0, the check
    routine pops its return address and jumps directly to the movement
    code, bypassing the wall-push logic.

New code is placed at $E327-$E38B (101 bytes in unused ROM space).

Board data format:
  - Cells stored at zero-page $80+ (7-column grid, 1 byte per cell)
  - Bit 0: horizontal wall (blocks UP/DOWN movement)
  - Bit 1: vertical wall (blocks LEFT/RIGHT movement)
  - LEFT/RIGHT checks use CMP #$02 (value >= 2 means vertical wall)
  - UP/DOWN checks use LSR A (bit 0 into carry = horizontal wall)

Hook structure (per direction):
  Original: LDA $0080,Y; {CMP #$02 | LSR A}; BCC +1; RTS
  Patched:  JSR phase_check_X; BCC +N; RTS; [NOP padding]

  phase_check_X:
    LDA $0080,Y       ; load neighbor cell (original instruction)
    {CMP #$02|LSR A}  ; check for wall
    BCC .done          ; no wall -> return normally (carry clear)
    PHA                ; save A
    LDA $6D            ; phase_count
    BEQ .blocked       ; no phases left -> restore and return blocked
    DEC $6D            ; use the phase
    PLA                ; clean stack (discard saved A)
    PLA                ; pop JSR return address low
    PLA                ; pop JSR return address high
    JMP $MOVE_CODE     ; jump directly to movement code for this direction
  .blocked:
    PLA                ; restore A
    SEC                ; carry set = wall exists
    RTS
  .done:
    RTS                ; carry clear = no wall
"""

import sys

# Direction-specific move targets (where cursor movement code starts)
MOVE_RIGHT = 0xCC92
MOVE_LEFT  = 0xCC42
MOVE_UP    = 0xCCE6
MOVE_DOWN  = 0xCD3F

# Addresses for new code in unused ROM space
BASE_ADDR  = 0xE327  # CPU address
BASE_FILE  = 0x2337  # File offset


def build_phase_check(move_target: int, use_lsr: bool) -> bytes:
    """Build a phase_check routine for one direction.

    Args:
        move_target: CPU address of the MOVE code for this direction
        use_lsr: True for UP/DOWN (check bit 0 via LSR), False for LEFT/RIGHT (CMP #$02)
    Returns:
        Assembled bytes for the routine
    """
    code = bytearray()
    code += bytes([0xB9, 0x80, 0x00])  # LDA $0080,Y

    if use_lsr:
        code += bytes([0x4A])           # LSR A
    else:
        code += bytes([0xC9, 0x02])     # CMP #$02

    # BCC .done — offset calculated after building rest of routine
    bcc_pos = len(code)
    code += bytes([0x90, 0x00])         # placeholder

    code += bytes([0x48])               # PHA
    code += bytes([0xA5, 0x6D])         # LDA $6D

    # BEQ .blocked — offset placeholder
    beq_pos = len(code)
    code += bytes([0xF0, 0x00])         # placeholder

    code += bytes([0xC6, 0x6D])         # DEC $6D
    code += bytes([0x68])               # PLA (discard)
    code += bytes([0x68])               # PLA (return addr lo)
    code += bytes([0x68])               # PLA (return addr hi)
    code += bytes([0x4C, move_target & 0xFF, (move_target >> 8) & 0xFF])  # JMP move_target

    blocked_pos = len(code)
    code += bytes([0x68])               # PLA (.blocked)
    code += bytes([0x38])               # SEC
    code += bytes([0x60])               # RTS

    done_pos = len(code)
    code += bytes([0x60])               # RTS (.done)

    # Fix branch offsets (relative to byte after the branch operand)
    code[bcc_pos + 1] = (done_pos - (bcc_pos + 2)) & 0xFF
    code[beq_pos + 1] = (blocked_pos - (beq_pos + 2)) & 0xFF

    return bytes(code)


def build_init_level_phase() -> bytes:
    """Build the init_level_phase routine (called at level start).
    Sets phase_count = difficulty_level ($2B), so it scales with level number.
    """
    return bytes([
        0xA5, 0x2B,       # LDA $2B  (load difficulty_level)
        0x85, 0x6D,       # STA $6D  (phase_count = level number)
        0x4C, 0x44, 0xC9, # JMP $C944 (tail-call disable_sprites_bg)
    ])


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.nes> [output.nes]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "BombSweeper_phase.nes"

    with open(input_path, "rb") as f:
        rom = bytearray(f.read())

    if rom[:4] != b"NES\x1a":
        print("Error: not a valid iNES ROM", file=sys.stderr)
        sys.exit(1)

    # Build new code
    init_code = build_init_level_phase()
    check_right = build_phase_check(MOVE_RIGHT, use_lsr=False)
    check_left  = build_phase_check(MOVE_LEFT,  use_lsr=False)
    check_up    = build_phase_check(MOVE_UP,    use_lsr=True)
    check_down  = build_phase_check(MOVE_DOWN,  use_lsr=True)

    new_code = init_code + check_right + check_left + check_up + check_down

    # Calculate CPU addresses for each routine
    addr_init  = BASE_ADDR
    addr_right = addr_init + len(init_code)
    addr_left  = addr_right + len(check_right)
    addr_up    = addr_left + len(check_left)
    addr_down  = addr_up + len(check_up)

    # Define all patches
    patches = [
        # Hook: state_board_init_wait ($CAD6) JSR $C944 -> JSR init_level_phase
        {
            "offset": 0x0AE6,
            "original": bytes([0x20, 0x44, 0xC9]),
            "modified": bytes([0x20, addr_init & 0xFF, (addr_init >> 8) & 0xFF]),
            "desc": f"Hook level init ($CAD6) -> ${addr_init:04X}",
        },
        # Hook: RIGHT neighbor check ($CC6D) — 8 bytes
        {
            "offset": 0x0C7D,
            "original": bytes([0xB9, 0x80, 0x00, 0xC9, 0x02, 0x90, 0x01, 0x60]),
            "modified": bytes([0x20, addr_right & 0xFF, (addr_right >> 8) & 0xFF,
                               0x90, 0x03, 0x60, 0xEA, 0xEA]),
            "desc": f"Hook RIGHT wall check ($CC6D) -> ${addr_right:04X}",
        },
        # Hook: LEFT neighbor check ($CC1F) — 8 bytes
        {
            "offset": 0x0C2F,
            "original": bytes([0xB9, 0x80, 0x00, 0xC9, 0x02, 0x90, 0x01, 0x60]),
            "modified": bytes([0x20, addr_left & 0xFF, (addr_left >> 8) & 0xFF,
                               0x90, 0x03, 0x60, 0xEA, 0xEA]),
            "desc": f"Hook LEFT wall check ($CC1F) -> ${addr_left:04X}",
        },
        # Hook: UP neighbor check ($CCC0) — 7 bytes
        {
            "offset": 0x0CD0,
            "original": bytes([0xB9, 0x80, 0x00, 0x4A, 0x90, 0x01, 0x60]),
            "modified": bytes([0x20, addr_up & 0xFF, (addr_up >> 8) & 0xFF,
                               0x90, 0x02, 0x60, 0xEA]),
            "desc": f"Hook UP wall check ($CCC0) -> ${addr_up:04X}",
        },
        # Hook: DOWN neighbor check ($CD18) — 7 bytes
        {
            "offset": 0x0D28,
            "original": bytes([0xB9, 0x80, 0x00, 0x4A, 0x90, 0x01, 0x60]),
            "modified": bytes([0x20, addr_down & 0xFF, (addr_down >> 8) & 0xFF,
                               0x90, 0x02, 0x60, 0xEA]),
            "desc": f"Hook DOWN wall check ($CD18) -> ${addr_down:04X}",
        },
        # New code block at $E327
        {
            "offset": BASE_FILE,
            "original": bytes(len(new_code)),
            "modified": new_code,
            "desc": f"New code at ${BASE_ADDR:04X} ({len(new_code)} bytes)",
        },
    ]

    # Apply patches
    for p in patches:
        actual = rom[p["offset"] : p["offset"] + len(p["original"])]
        if actual != p["original"]:
            print(f"Error at 0x{p['offset']:04X}: expected {p['original'].hex().upper()}, "
                  f"found {actual.hex().upper()}", file=sys.stderr)
            sys.exit(1)
        rom[p["offset"] : p["offset"] + len(p["modified"])] = p["modified"]
        print(f"  {p['desc']}")

    with open(output_path, "wb") as f:
        f.write(rom)

    print(f"Patched: phase through walls (1 per level)")
    print(f"Written to {output_path}")


if __name__ == "__main__":
    main()
