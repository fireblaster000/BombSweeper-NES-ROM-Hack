#!/usr/bin/env python3
"""
BombSweeper NES ROM Hack: Level Select Screen

Adds a dedicated level select screen that appears after pressing START
on the title screen. The player can cycle through levels 1-99 using
LEFT/RIGHT (±1), UP/DOWN (±10), or A/B (±1), then press START to begin.

Implementation:
  - Hooks the START handler's game_state transition at $C0C5 (common path
    after Game A/B mode setup). Instead of going directly to state 2
    (game_setup), jumps to new level select code.
  - New code at $E393 (unused ROM space):
    1. Clears screen and writes "SELECT LEVEL" + level number + "PRESS START"
    2. Enters a polling loop: reads controller via NMI, updates display
    3. On START: disables rendering, sets game_state=2, returns to main loop

  - Uses direct PPU writes for initial screen setup (rendering disabled)
  - Uses render_number_small ($C843) + VRAM buffer for dynamic number updates
  - Edge detection prevents held buttons from repeating

NES tile mapping (from CHR ROM):
  Digits 0-9: tiles $D0-$D9
  Letters A-Z: tiles $DA-$F3
  Space: tile $00

Hook point:
  CPU $C0C5 (file 0x00D5): original "LDA #$02; STA $05; RTS" (5 bytes)
  Patched to "JMP $E393; NOP; NOP" (5 bytes)

New code: ~260 bytes at $E393 (file 0x23A3)
"""

import sys


# Text tile encoding: A=$DA, B=$DB, ..., Z=$F3
def char_to_tile(c):
    if c == ' ':
        return 0x00
    if 'A' <= c <= 'Z':
        return 0xDA + (ord(c) - ord('A'))
    if '0' <= c <= '9':
        return 0xD0 + (ord(c) - ord('0'))
    raise ValueError(f"No tile for character: {c!r}")


def encode_text(s):
    return bytes(char_to_tile(c) for c in s)


SELECT_LEVEL_TEXT = encode_text("SELECT LEVEL")   # 12 bytes
PRESS_START_TEXT = encode_text("PRESS START")      # 11 bytes

# NES PPU/VRAM constants
VRAM_TITLE_ROW = 12    # Row for "SELECT LEVEL"
VRAM_TITLE_COL = 10
VRAM_NUM_ROW = 14       # Row for level number
VRAM_NUM_COL = 15
VRAM_PROMPT_ROW = 17    # Row for "PRESS START"
VRAM_PROMPT_COL = 11    # (32-11)/2 ≈ 10.5, use 11 for centering

# VRAM addresses = $2000 + row*32 + col
VRAM_TITLE = 0x2000 + VRAM_TITLE_ROW * 32 + VRAM_TITLE_COL   # $218A
VRAM_NUM = 0x2000 + VRAM_NUM_ROW * 32 + VRAM_NUM_COL          # $21CF
VRAM_PROMPT = 0x2000 + VRAM_PROMPT_ROW * 32 + VRAM_PROMPT_COL # $222B

# Existing subroutine addresses
DISABLE_SPRITES_BG = 0xC944
CLEAR_ALL_NT = 0xC96F
ENABLE_RENDERING = 0xC953
RENDER_NUM_SMALL = 0xC843

# New code base address
BASE_ADDR = 0xE393
BASE_FILE = 0x23A3


class Assembler:
    """Simple 6502 assembler with label support."""

    def __init__(self, base_addr):
        self.code = bytearray()
        self.base = base_addr
        self.labels = {}
        self.fixups = []  # (code_offset, label_name, kind)

    @property
    def pc(self):
        return self.base + len(self.code)

    def label(self, name):
        if name in self.labels:
            raise ValueError(f"Duplicate label: {name}")
        self.labels[name] = self.pc

    def emit(self, *bs):
        self.code.extend(bs)

    # --- Instructions ---

    def jsr(self, addr):
        self.emit(0x20, addr & 0xFF, (addr >> 8) & 0xFF)

    def jmp_addr(self, addr):
        self.emit(0x4C, addr & 0xFF, (addr >> 8) & 0xFF)

    def jmp_label(self, name):
        self.fixups.append((len(self.code) + 1, name, 'abs'))
        self.emit(0x4C, 0x00, 0x00)

    def _branch(self, opcode, name):
        self.fixups.append((len(self.code) + 1, name, 'rel'))
        self.emit(opcode, 0x00)

    def bne(self, name): self._branch(0xD0, name)
    def beq(self, name): self._branch(0xF0, name)
    def bcc(self, name): self._branch(0x90, name)
    def bcs(self, name): self._branch(0xB0, name)

    def lda_imm(self, val): self.emit(0xA9, val & 0xFF)
    def lda_zp(self, addr): self.emit(0xA5, addr & 0xFF)
    def lda_abs(self, addr): self.emit(0xAD, addr & 0xFF, (addr >> 8) & 0xFF)
    def lda_abs_x_label(self, name):
        self.fixups.append((len(self.code) + 1, name, 'abs'))
        self.emit(0xBD, 0x00, 0x00)

    def sta_zp(self, addr): self.emit(0x85, addr & 0xFF)
    def sta_abs(self, addr): self.emit(0x8D, addr & 0xFF, (addr >> 8) & 0xFF)

    def ldx_imm(self, val): self.emit(0xA2, val & 0xFF)
    def ldy_imm(self, val): self.emit(0xA0, val & 0xFF)

    def inx(self): self.emit(0xE8)
    def dex(self): self.emit(0xCA)

    def inc_zp(self, addr): self.emit(0xE6, addr & 0xFF)
    def dec_zp(self, addr): self.emit(0xC6, addr & 0xFF)

    def cpx_imm(self, val): self.emit(0xE0, val & 0xFF)
    def cmp_imm(self, val): self.emit(0xC9, val & 0xFF)

    def and_imm(self, val): self.emit(0x29, val & 0xFF)
    def and_zp(self, addr): self.emit(0x25, addr & 0xFF)
    def ora_imm(self, val): self.emit(0x09, val & 0xFF)
    def eor_imm(self, val): self.emit(0x49, val & 0xFF)

    def adc_imm(self, val): self.emit(0x69, val & 0xFF)
    def sbc_imm(self, val): self.emit(0xE9, val & 0xFF)

    def pha(self): self.emit(0x48)
    def pla(self): self.emit(0x68)
    def txa(self): self.emit(0x8A)
    def sec(self): self.emit(0x38)
    def clc(self): self.emit(0x18)
    def nop(self): self.emit(0xEA)
    def rts(self): self.emit(0x60)

    def data(self, bs):
        self.code.extend(bs)

    def resolve(self):
        for offset, name, kind in self.fixups:
            if name not in self.labels:
                raise ValueError(f"Undefined label: {name}")
            target = self.labels[name]
            if kind == 'abs':
                self.code[offset] = target & 0xFF
                self.code[offset + 1] = (target >> 8) & 0xFF
            elif kind == 'rel':
                pc_after = self.base + offset + 1
                delta = target - pc_after
                if delta < -128 or delta > 127:
                    raise ValueError(f"Branch to '{name}' out of range: {delta}")
                self.code[offset] = delta & 0xFF

    def get_bytes(self):
        self.resolve()
        return bytes(self.code)


def build_level_select_code():
    """Build the complete level select screen code."""
    asm = Assembler(BASE_ADDR)

    # === Screen Setup ===
    asm.label('level_select_screen')
    asm.jsr(DISABLE_SPRITES_BG)       # disable rendering
    asm.jsr(CLEAR_ALL_NT)             # clear all nametables

    # Write "SELECT LEVEL" at VRAM_TITLE
    asm.lda_abs(0x2002)               # reset PPU latch
    asm.lda_imm(VRAM_TITLE >> 8)
    asm.sta_abs(0x2006)
    asm.lda_imm(VRAM_TITLE & 0xFF)
    asm.sta_abs(0x2006)
    asm.ldx_imm(0x00)

    asm.label('write_title')
    asm.lda_abs_x_label('select_text')
    asm.sta_abs(0x2007)
    asm.inx()
    asm.cpx_imm(len(SELECT_LEVEL_TEXT))
    asm.bne('write_title')

    # Write initial level number (forward reference to subroutine)
    asm.fixups.append((len(asm.code) + 1, 'write_number_direct', 'abs'))
    asm.emit(0x20, 0x00, 0x00)       # JSR write_number_direct (patched later)

    # Write "PRESS START" at VRAM_PROMPT
    asm.lda_abs(0x2002)
    asm.lda_imm(VRAM_PROMPT >> 8)
    asm.sta_abs(0x2006)
    asm.lda_imm(VRAM_PROMPT & 0xFF)
    asm.sta_abs(0x2006)
    asm.ldx_imm(0x00)

    asm.label('write_prompt')
    asm.lda_abs_x_label('press_text')
    asm.sta_abs(0x2007)
    asm.inx()
    asm.cpx_imm(len(PRESS_START_TEXT))
    asm.bne('write_prompt')

    # Write simple palette: black bg ($0F), white text ($30)
    asm.lda_abs(0x2002)               # reset PPU latch
    asm.lda_imm(0x3F)
    asm.sta_abs(0x2006)
    asm.lda_imm(0x00)
    asm.sta_abs(0x2006)               # VRAM addr = $3F00

    asm.lda_imm(0x0F)                 # black
    asm.sta_abs(0x2007)               # $3F00
    asm.lda_imm(0x30)                 # white
    asm.sta_abs(0x2007)               # $3F01
    asm.lda_imm(0x0F)                 # black
    asm.sta_abs(0x2007)               # $3F02
    asm.sta_abs(0x2007)               # $3F03

    # Fill remaining 28 palette entries with black
    asm.ldx_imm(0x1C)                 # 28 entries
    asm.label('fill_pal')
    asm.sta_abs(0x2007)               # A still $0F
    asm.dex()
    asm.bne('fill_pal')

    # Reset scroll
    asm.lda_imm(0x00)
    asm.sta_zp(0x00)                  # scroll_x = 0
    asm.sta_zp(0x01)                  # scroll_y = 0

    # Clean VRAM buffer for dynamic updates
    asm.sta_zp(0x2D)                  # buffer index = 0
    asm.sta_abs(0x0100)               # terminator at buffer start

    # Enable rendering
    asm.jsr(ENABLE_RENDERING)

    # === Input Loop ===
    asm.label('input_loop')
    asm.lda_zp(0x0D)                  # current buttons
    asm.sta_zp(0x6E)                  # save as prev_buttons

    asm.lda_imm(0x00)
    asm.sta_zp(0x07)                  # clear NMI flag

    asm.label('wait_nmi')
    asm.lda_zp(0x07)
    asm.beq('wait_nmi')               # spin until NMI fires

    # Edge detection: new_presses = ~prev AND current
    asm.lda_zp(0x6E)                  # old buttons
    asm.eor_imm(0xFF)                 # invert
    asm.and_zp(0x0D)                  # AND with new state
    asm.sta_zp(0x6F)                  # save new_presses

    # Check START ($10)
    asm.and_imm(0x10)
    asm.bne('start_pressed')

    # Check RIGHT($01) or A($80) → +1
    asm.lda_zp(0x6F)
    asm.and_imm(0x81)
    asm.bne('inc1')

    # Check LEFT($02) or B($40) → -1
    asm.lda_zp(0x6F)
    asm.and_imm(0x42)
    asm.bne('dec1')

    # Check UP($08) → +10
    asm.lda_zp(0x6F)
    asm.and_imm(0x08)
    asm.bne('inc10')

    # Check DOWN($04) → -10
    asm.lda_zp(0x6F)
    asm.and_imm(0x04)
    asm.bne('dec10')

    # No input
    asm.jmp_label('input_loop')

    # --- +1 ---
    asm.label('inc1')
    asm.inc_zp(0x2B)
    asm.lda_zp(0x2B)
    asm.cmp_imm(0x64)                 # > 99?
    asm.bcc('update_display')
    asm.lda_imm(0x01)                 # wrap to 1
    asm.sta_zp(0x2B)
    asm.bne('update_display')         # always taken

    # --- -1 ---
    asm.label('dec1')
    asm.dec_zp(0x2B)
    asm.lda_zp(0x2B)
    asm.bne('update_display')         # if != 0, valid
    asm.lda_imm(0x63)                 # wrap to 99
    asm.sta_zp(0x2B)
    asm.bne('update_display')         # always taken

    # --- +10 ---
    asm.label('inc10')
    asm.lda_zp(0x2B)
    asm.clc()
    asm.adc_imm(0x0A)
    asm.cmp_imm(0x64)                 # >= 100?
    asm.bcc('store_level')
    asm.sec()
    asm.sbc_imm(0x63)                 # subtract 99 to wrap
    asm.jmp_label('store_level')

    # --- -10 ---
    asm.label('dec10')
    asm.lda_zp(0x2B)
    asm.sec()
    asm.sbc_imm(0x0A)
    asm.beq('wrap_dec')               # result = 0 → wrap
    asm.bcs('store_level')            # no borrow → valid
    asm.label('wrap_dec')
    asm.clc()
    asm.adc_imm(0x63)                 # add 99 to wrap

    asm.label('store_level')
    asm.sta_zp(0x2B)

    # --- Update display ---
    asm.label('update_display')
    asm.lda_imm(VRAM_NUM >> 8)        # $21
    asm.ldy_imm(VRAM_NUM & 0xFF)      # $CF
    asm.jsr(RENDER_NUM_SMALL)
    asm.jmp_label('input_loop')

    # --- START pressed ---
    asm.label('start_pressed')
    asm.jsr(DISABLE_SPRITES_BG)       # disable rendering
    asm.lda_imm(0x02)
    asm.sta_zp(0x05)                  # game_state = 2
    asm.rts()

    # === Helper: write level number directly to PPU ===
    asm.label('write_number_direct')
    asm.lda_abs(0x2002)               # reset PPU latch
    asm.lda_imm(VRAM_NUM >> 8)
    asm.sta_abs(0x2006)
    asm.lda_imm(VRAM_NUM & 0xFF)
    asm.sta_abs(0x2006)

    asm.lda_zp(0x2B)                  # difficulty_level
    asm.ldx_imm(0x00)                 # tens counter

    asm.label('div10')
    asm.cmp_imm(0x0A)
    asm.bcc('div_done')               # A < 10 → done
    asm.sbc_imm(0x0A)                 # A -= 10 (carry set from CMP)
    asm.inx()                         # tens++
    asm.bcs('div10')                  # always taken (carry set after SBC)

    asm.label('div_done')
    asm.ora_imm(0xD0)                 # ones digit → tile index
    asm.pha()                         # save ones tile
    asm.txa()
    asm.ora_imm(0xD0)                 # tens digit → tile index
    asm.sta_abs(0x2007)               # write tens tile
    asm.pla()
    asm.sta_abs(0x2007)               # write ones tile
    asm.rts()

    # === Text Data ===
    asm.label('select_text')
    asm.data(SELECT_LEVEL_TEXT)

    asm.label('press_text')
    asm.data(PRESS_START_TEXT)

    return asm.get_bytes()


def main():
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} <input.nes> [output.nes]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else "BombSweeper_level_select_screen.nes"

    with open(input_path, "rb") as f:
        rom = bytearray(f.read())

    if rom[:4] != b"NES\x1a":
        print("Error: not a valid iNES ROM", file=sys.stderr)
        sys.exit(1)

    # Build the new code
    new_code = build_level_select_code()
    print(f"  Level select code: {len(new_code)} bytes at ${BASE_ADDR:04X}")

    # Define patches
    patches = [
        # Hook: START handler common path ($C0C5) → JMP level_select_screen
        {
            "offset": 0x00D5,   # file offset of $C0C5
            "original": bytes([0xA9, 0x02, 0x85, 0x05, 0x60]),
            "modified": bytes([0x4C, BASE_ADDR & 0xFF, (BASE_ADDR >> 8) & 0xFF,
                               0xEA, 0xEA]),
            "desc": f"Hook START handler ($C0C5) -> JMP ${BASE_ADDR:04X}",
        },
        # New code block at $E393
        {
            "offset": BASE_FILE,
            "original": bytes(len(new_code)),   # expect zeros (unused ROM)
            "modified": new_code,
            "desc": f"Level select screen code at ${BASE_ADDR:04X} ({len(new_code)} bytes)",
        },
    ]

    # Apply patches
    for p in patches:
        actual = rom[p["offset"]: p["offset"] + len(p["original"])]
        if actual != p["original"]:
            print(f"Error at 0x{p['offset']:04X}: expected {p['original'].hex().upper()}, "
                  f"found {actual.hex().upper()}", file=sys.stderr)
            sys.exit(1)
        rom[p["offset"]: p["offset"] + len(p["modified"])] = p["modified"]
        print(f"  {p['desc']}")

    with open(output_path, "wb") as f:
        f.write(rom)

    print(f"Patched: level select screen added")
    print(f"Written to {output_path}")


if __name__ == "__main__":
    main()
