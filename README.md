# BombSweeper NES ROM Hack

A collection of seven ROM patches for the NES game **BombSweeper** (1990, Hudson Soft / Electro Brain). The patches are written in Python and apply directly to the original ROM binary, producing a fully modified `.nes` file playable in any NES emulator.

---

## Table of Contents

- [Repository Structure](#repository-structure)
- [Getting Started (Fork / Clone)](#getting-started-fork--clone)
- [The Original Game](#the-original-game)
- [The Modified ROM](#the-modified-rom)
- [All Modifications](#all-modifications)
- [Running the Game with Mesen](#running-the-game-with-mesen)
- [Controls (Mesen Keyboard Defaults)](#controls-mesen-keyboard-defaults)
- [How to Apply the Patches](#how-to-apply-the-patches)
- [Technical Notes](#technical-notes)

---

## Repository Structure

```
.
├── README.md                            <- This file
├── BombSweeper_modded.nes               <- Pre-built output ROM with all 7 mods applied
├── check_hash.py                        <- Utility: verifies SHA-256 of any .nes file
│
├── mods/
│   ├── apply_all_mods.py                <- Master script: applies all 7 mods in one command
│   ├── mod_extra_lives.py               <- Mod 1: 5 starting lives + bonus life per level
│   ├── mod_more_time.py                 <- Mod 2: 99-tick timer per level (~50 seconds)
│   ├── mod_level_select.py              <- Mod 3: Level select on title screen (LEFT/RIGHT/A/B)
│   ├── mod_phase_walls.py               <- Mod 4: Phase through walls (scales with level)
│   ├── mod_level_select_screen.py       <- Mod 5: Dedicated level select screen after START
│   └── mod_death_level_decrement.py     <- Mod 6+7: Death decrements level + 2-digit lives fix
│
└── ROM/
    └── BombSweeper.nes                  <- Original unmodified ROM (not tracked by git -- add your own)
```

### File Descriptions

| File | Purpose |
|------|---------|
| `mods/apply_all_mods.py` | The single command to go from original ROM to fully modded ROM. Verifies the input ROM by SHA-256 checksum, applies all 17 byte patches in order, and writes the output file. |
| `mods/mod_extra_lives.py` | Standalone script for Mod 1 only. Changes starting lives from 3 to 5 and hooks the level-complete handler to award +1 life each time a level is cleared. |
| `mods/mod_more_time.py` | Standalone script for Mod 2 only. Changes the per-level countdown timer to always start at 99 ticks (~50 seconds) regardless of game mode. |
| `mods/mod_level_select.py` | Standalone script for Mod 3 only. Enables the game's built-in but hidden level select feature on the title screen by setting the `autorepeat_active` flag at startup. |
| `mods/mod_phase_walls.py` | Standalone script for Mod 4 only. Adds a wall-phasing ability. When a wall push is blocked, the player can pass through it instead. The number of phases available equals the current level number. |
| `mods/mod_level_select_screen.py` | Standalone script for Mod 5 only. Inserts a fully new dedicated level select screen between the title screen and the game, with real-time number display and multi-step input (LEFT/RIGHT +/-1, UP/DOWN +/-10). |
| `mods/mod_death_level_decrement.py` | Standalone script for Mods 6 and 7. Hooks the death handler so that dying also decrements the current level (minimum level 1). Also fixes a display bug where the lives HUD showed only the units digit when lives exceeded 9. |
| `BombSweeper_modded.nes` | Pre-built ROM with all modifications already applied. You can run this directly in an emulator without running any scripts. |
| `check_hash.py` | Utility script to verify the SHA-256 checksum of a `.nes` file. Use this to confirm your original ROM matches the expected hash before patching. |
| `ROM/BombSweeper.nes` | The original unmodified ROM. Not included in the repository for copyright reasons. You must supply your own legally-obtained copy. |

---

## Getting Started (Fork / Clone)

If you are setting up this project from scratch after forking or cloning the repository, follow these steps.

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/BombSweeper-NES-Hack.git
cd BombSweeper-NES-Hack
```

### 2. Confirm Python is installed

```bash
python --version
```

Python 3.6 or later is required. No third-party packages are needed — all scripts use only the Python standard library.

### 3. Add the original ROM

The original `BombSweeper.nes` ROM is not included in the repository for copyright reasons. You must provide your own legally-obtained copy and place it at:

```
ROM/BombSweeper.nes
```

### 4. Verify the ROM checksum

Before patching, confirm your ROM file is the correct version:

```bash
python check_hash.py ROM/BombSweeper.nes
```

The SHA-256 must match:

```
211bb7710e136be04e8acd391af9a29c3720053e2744729f6b9b2d758b876972
```

If the hash does not match, the patching scripts will warn you and may fail on the byte-verification checks.

### 5. Apply all mods

From the root of the repository, run:

```bash
python .\mods\apply_all_mods.py .\ROM\BombSweeper.nes
```

This produces `BombSweeper_modded.nes` in the root of the repository. See [How to Apply the Patches](#how-to-apply-the-patches) for full output details and options.

### 6. Run the game

Open the output file in [Mesen](https://www.mesen.ca/):

```
File -> Open -> BombSweeper_modded.nes
```

Or drag and drop `BombSweeper_modded.nes` directly onto the Mesen window.

---

## The Original Game

**BombSweeper** (known as *Bomb Man* in Japan) is a single-player NES puzzle game released in 1990 by Hudson Soft and published in North America by Electro Brain.

### Gameplay Overview

The player controls a character on a grid-based maze. The objective of each level is to reach the bomb at the end of the maze. The maze is filled with **wall tiles** that block movement. Walls can be **pushed** — pressing into a wall moves it one cell in that direction, provided the cell beyond it is empty. If another wall or the edge of the board is directly behind the wall being pushed, the move is blocked.

The puzzle element comes from planning which walls to push and in what order. Pushing the wrong wall can create an impassable arrangement, requiring the player to restart the level.

### Core Mechanics

- **Grid movement:** The player moves one cell at a time in four directions (up, down, left, right).
- **Wall pushing:** Walking into a wall pushes it one cell in the direction of movement, if the cell behind it is clear.
- **Bombs:** Each level has a bomb that must be reached to advance. Touching the bomb completes the level.
- **Lives:** The player starts with a limited number of lives. Running out of time or getting stuck costs a life. Losing all lives ends the game.
- **Timer:** Each level has a countdown timer. When it reaches zero, the player loses a life and the level resets.
- **Two game modes:** Game A uses a wider board (50-tick timer), Game B uses a narrower board (40-tick timer). The mode is selected on the title screen.
- **Level progression:** The game has 99 levels. Levels increase in maze complexity as the level number rises.
- **HUD:** The HUD displays the current level number, remaining lives, and countdown timer at the top of the screen.

### Original Game Limits

- 3 starting lives, no way to earn more.
- Timer is 50 or 40 ticks per level (~25 or 20 seconds).
- No ability to skip to a specific level — must start from level 1 every time.
- No ability to pass through walls under any circumstance.
- Lives counter only rendered as a single digit (a latent display bug for values >= 10).

---

## The Modified ROM

`BombSweeper_modded.nes` contains all seven modifications applied on top of the original ROM. The game is still fully functional and the modifications are designed to complement each other:

- You now start with **5 lives** and earn an additional life for each level completed.
- Each level gives you **99 ticks** (~50 seconds) to find the bomb.
- You can **choose your starting level** (1-99) from the dedicated level select screen before the game begins.
- On higher levels you have **wall phases** equal to the level number, letting you pass through otherwise-impassable walls.
- The lives counter correctly displays **two digits** when you accumulate 10 or more lives.
- If you die, you **drop back one level** as well as lose one life, so there is a real cost to dying. Dying on level 1 keeps you at level 1.

---

## All Modifications

### Mod 1 — Extra Lives (`mods/mod_extra_lives.py`)

**What changed:** Starting lives increased from 3 to 5. Additionally, each time a level is successfully completed, the player is awarded one bonus life.

**How it works:** The original game initialises the lives zero-page counter (`$60`) to the value `$02` (which maps to 3 displayed lives, since the counter is zero-indexed). This is patched to `$04` (5 lives). A hook is also written into the level-complete handler (`$CC08`) that redirects to a 5-byte trampoline at `$E4C0`. The trampoline increments `$60` before jumping back to the original destination.

**Why:** The original 3 lives with no replenishment mechanism makes late-game levels extremely unforgiving, especially on a first playthrough.

---

### Mod 2 — More Time (`mods/mod_more_time.py`)

**What changed:** The per-level countdown timer is always set to 99 ticks (~50 seconds) at the start of every level, regardless of whether Game A or Game B mode is selected.

**How it works:** The timer initialisation code at `$CB24` originally does `LDA $5E` (loading the board width, which doubles as the tick count — 50 for Game A, 40 for Game B). This is replaced with `LDA #$63` (immediate load of 99 decimal), bypassing the board-width variable entirely.

**Why:** The original timer is very tight on complex levels, especially at higher level numbers where the maze is denser.

---

### Mod 3 — Level Select on Title Screen (`mods/mod_level_select.py`)

**What changed:** The game's built-in but normally hidden level select feature is enabled by default on the title screen. Pressing LEFT or RIGHT (or A or B) on the title screen cycles through levels 1-99 before starting the game.

**How it works:** The game has a `handle_difficulty_select` routine (`$C0D3`) that processes level-cycling input, but it is gated by a zero-page flag `$6B` (`autorepeat_active`) that is never set during normal play. A hook is injected into `state_title_init` (`$C000`), redirecting its first `JSR $C944` to a 7-byte trampoline at `$E38C` that sets `$6B = 1` before tail-calling the original destination.

**Why:** Replaying from level 1 every session after reaching a high level is tedious.

---

### Mod 4 — Phase Through Walls (`mods/mod_phase_walls.py`)

**What changed:** When a wall push is blocked by another wall, the player can phase through the blocking wall instead of being stopped. The number of phases available per level equals the level number (e.g. level 7 gives 7 phases, level 50 gives 50 phases).

**How it works:** All four directional wall-check routines in `draw_board` (`$CBD3`) are hooked. Each hook calls a corresponding `phase_check_X` routine in a 101-byte block at `$E327`. When a check finds a blocking wall, it reads `$6D` (phase count). If non-zero, it decrements `$6D`, then pops the JSR return address off the stack and jumps directly to the movement code for that direction — bypassing the blocked-push path entirely. A separate `init_level_phase` routine sets `$6D = $2B` (level number) at the start of each level.

**Why:** Some puzzle arrangements are genuinely unsolvable due to early wrong pushes. Phases provide an escape valve that scales naturally with level difficulty.

---

### Mod 5 — Level Select Screen (`mods/mod_level_select_screen.py`)

**What changed:** A fully new screen is inserted between the title screen and the game. After pressing START on the title screen, a "SELECT LEVEL" screen appears showing the current level number and allowing the player to adjust it before committing.

**Controls on the level select screen:**

| Input | Effect |
|-------|--------|
| LEFT / RIGHT arrow keys (or A / S) | +/-1 level |
| UP arrow key | +10 levels |
| DOWN arrow key | -10 levels |
| W (Start) | Begin game at selected level |

**How it works:** The `START` handler at `$C0C5` — which normally writes `game_state = 2` and returns — is replaced with `JMP $E393`. The 301-byte routine at `$E393` disables PPU rendering, clears the nametable, writes "SELECT LEVEL" and "PRESS START" text tiles directly to the PPU, sets a minimal palette, re-enables rendering, then enters an NMI-synchronized input polling loop. Edge detection (new presses only, not held) drives level adjustments. Pressing START writes `game_state = 2` and exits back to the normal game startup.

**Why:** Combining this with Mod 3 gives full, intuitive level selection in a dedicated UI rather than buried on the title screen.

---

### Mod 6 — Death Decrements Level (`mods/mod_death_level_decrement.py`)

**What changed:** When the player dies (timer runs out or gets stuck), the current level decrements by one in addition to the lives counter. The minimum level is 1 — dying on level 1 keeps the player at level 1. Dying with exactly 1 life remaining still triggers a normal game over.

**How it works:** The original 6-byte death sequence at `$CBC9` (`DEC $60; BPL +2; LDX #$06`) is replaced with `JSR $E4D5; NOP; NOP; NOP`. The new 25-byte routine at `$E4D5` performs the `DEC $60` itself, then branches: if lives went negative, it sets `X = 6` and jumps to `$D10C` for game over (identical to the original path). If lives are still non-negative, it decrements `$2B` (level), clamps the result to a minimum of 1, and returns — the original `JMP $D10C` at `$CBCF` then runs with `X = 3` (normal respawn death), as before.

**Why:** Without this, the player can grind a high level indefinitely with no downside to dying, since Mod 1 replenishes lives on every level clear. This adds meaningful consequence to failure.

---

### Mod 7 — 2-Digit Lives Display Fix (`mods/mod_death_level_decrement.py`)

**What changed:** The lives HUD counter now correctly displays two digits. Previously, any lives value of 10 or higher would show only the units digit (e.g. 12 lives displayed as "2").

**How it works:** `render_number_small` accepts a digit-count parameter in the `X` register. For the lives display, the call at `$C85C` was `LDX #$01` (one digit). This single byte at file offset `0x086D` is changed from `$01` to `$02`, telling the renderer to output both the tens and units digits — matching the format already used for the level number and timer.

**Why:** Mod 1 awards lives freely, so values above 9 are common and the original display code was visually broken for them.

---

## Running the Game with Mesen

[Mesen](https://www.mesen.ca/) is the recommended emulator — it is cycle-accurate, has excellent NES compatibility, and has been used throughout development and testing of these mods.

### Steps

1. Download and install Mesen from [https://www.mesen.ca/](https://www.mesen.ca/).
2. Open Mesen.
3. Go to **File -> Open** and select `BombSweeper_modded.nes`.
4. The game will start immediately.

Alternatively, drag and drop `BombSweeper_modded.nes` directly onto the Mesen window.

---

## Controls (Mesen Keyboard Defaults)

Mesen maps NES controller buttons to keyboard keys by default. The mappings below reflect the standard Mesen layout.

### Title Screen & Level Select Screen

| Key | NES Button | Action |
|-----|-----------|--------|
| `Left` / `Right` Arrow Keys | D-Pad LEFT / RIGHT | Cycle level -1 / +1 |
| `A` / `S` Keys | B / A Button | Cycle level -1 / +1 (same as arrows) |
| `Up` / `Down` Arrow Keys | D-Pad UP / DOWN | Cycle level +10 / -10 (level select screen only) |
| `Q` | Select | Cycle Game A / Game B mode (title screen) |
| `W` | Start | Confirm selection and enter the game |

### In-Game

| Key | NES Button | Action |
|-----|-----------|--------|
| Arrow Keys | D-Pad | Move player / push walls |
| `Up` / `Down` Arrow Keys | D-Pad UP / DOWN | Navigate up / down |
| `W` or `Esc` | Start | Pause / unpause the game |
| `Q` | Select | Cycle options |

> **Note:** If your keys are not responding as expected, go to **Tools -> Input Configuration** in Mesen to view or remap the keyboard layout.

---

## How to Apply the Patches

### Prerequisites

- Python 3.6 or later (no third-party packages required)
- The original unmodified `BombSweeper.nes` ROM placed at `ROM/BombSweeper.nes`

The original ROM SHA-256 must match:

```
211bb7710e136be04e8acd391af9a29c3720053e2744729f6b9b2d758b876972
```

### Apply all mods at once (recommended)

From the root of the repository:

```bash
python .\mods\apply_all_mods.py .\ROM\BombSweeper.nes
```

This writes `BombSweeper_modded.nes` to the current directory. To specify a custom output path:

```bash
python .\mods\apply_all_mods.py .\ROM\BombSweeper.nes .\BombSweeper_modded.nes
```

Expected output:

```
Applying all mods to BombSweeper.nes:
  OK  0x0AD5: Lives: LDA #$02 -> LDA #$04 at $CAC5 (3 -> 5 starting lives)
  OK  0x0C18: Board update hook: JMP $C257 -> JMP $E4C0 at $CC08 (+1 life per level)
  OK  0x24D0: New: level_advance_bonus at $E4C0 (INC lives, JMP $C257)
  OK  0x0B34: Timer: LDA $5E -> LDA #$63 at $CB24 (99 ticks = ~50 seconds)
  OK  0x0010: Title init hook: JSR $C944 -> JSR $E38C at $C000
  OK  0x239C: New: enable_level_select at $E38C (set autorepeat_active=1, JMP $C944)
  OK  0x0AE6: Level init hook: JSR $C944 -> JSR $E327 at $CAD6
  OK  0x0C7D: RIGHT wall check hook at $CC6D -> JSR $E32E
  OK  0x0C2F: LEFT wall check hook at $CC1F -> JSR $E346
  OK  0x0CD0: UP wall check hook at $CCC0 -> JSR $E35E
  OK  0x0D28: DOWN wall check hook at $CD18 -> JSR $E375
  OK  0x2337: New code block at $E327 (101 bytes: phase check routines, count=level#)
  OK  0x00D5: START handler hook: LDA #$02;STA $05;RTS -> JMP $E393;NOP;NOP at $C0C5
  OK  0x23A3: Level select screen at $E393 (301 bytes: screen setup + input loop)
  OK  0x0BD9: Death hook ($CBC9): JSR $E4D5 + 3xNOP (death decrements level)
  OK  0x24E5: New: death_with_level_dec at $E4D5 (25 bytes)
  OK  0x086D: Lives display fix ($C85D): LDX #$01 -> LDX #$02 (2-digit render)

All mods applied successfully.
Output: BombSweeper_modded.nes
SHA-256: <output hash>
```

### Apply individual mods

Each standalone script can be applied to the original ROM independently and chained in sequence. Apply them in this order, since some share the same free ROM space:

```bash
python .\mods\mod_extra_lives.py            .\ROM\BombSweeper.nes  BombSweeper_1.nes
python .\mods\mod_more_time.py              BombSweeper_1.nes      BombSweeper_2.nes
python .\mods\mod_level_select.py           BombSweeper_2.nes      BombSweeper_3.nes
python .\mods\mod_phase_walls.py            BombSweeper_3.nes      BombSweeper_4.nes
python .\mods\mod_level_select_screen.py    BombSweeper_4.nes      BombSweeper_5.nes
python .\mods\mod_death_level_decrement.py  BombSweeper_5.nes      BombSweeper_modded.nes
```

> **Important:** `mod_death_level_decrement.py` must be applied **after** `mod_extra_lives.py`, since it places new code at `$E4D5` which sits just above the `$E4C0` trampoline written by the extra-lives mod.

---

## Technical Notes

All new code is placed in the **unused upper region of the PRG-ROM** (`$E327`-`$E4ED`, file offsets `0x2337`-`0x24ED`). The original game's PRG-ROM is 16 KB (one bank, mapped to `$C000`-`$FFFF`). The area from roughly `$E300` onward is unpopulated in the original ROM (all zero bytes), giving approximately 500 bytes of working space.

The iNES file layout is: 16-byte header + 16,384-byte PRG-ROM + 8,192-byte CHR-ROM. CPU address `$ADDR` maps to file offset `$ADDR - $C000 + 16`.

Key zero-page variables used:

| Address | Variable | Notes |
|---------|----------|-------|
| `$05` | `game_state` | Main state machine index |
| `$07` | `nmi_flag` | Set each NMI; polled for timing |
| `$0D` | `controller_buttons` | Current frame button state |
| `$2B` | `difficulty_level` | Current level number (1-99) |
| `$60` | `lives` | Zero-indexed lives counter |
| `$6B` | `autorepeat_active` | Enables level cycling on title screen |
| `$6D` | `phase_count` | Wall phases remaining this level (added by Mod 4) |
| `$5E` | `board_width` | Also used as timer init value in original |
| `$5F` | `timer` | Per-level countdown |