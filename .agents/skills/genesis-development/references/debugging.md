# Debugging Genesis ROMs

## Symptom to cause

| Symptom                                              | Usual cause                                                                                                      | Check                                                                                                                 |
| ---------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Black screen, nothing happens                        | Display never enabled (reg 1 bit 6); TMSS not written; crashed in init; bad reset vector                         | MAME debugger: break at the entry point; `xxd -l 16 game.bin` shows SSP and PC                                        |
| Black screen only on later consoles / `genesis_tmss` | Missing TMSS write or `SEGA` not at `$100`                                                                       | `xxd -s 0x100 -l 16 game.bin`                                                                                         |
| Freeze, or jumps to the `exception` loop             | **Address error**: word/long access at an odd address (often data after an odd-length string)                    | MAME debugger: the PC at the exception; `.align 2` after byte data                                                    |
| Garbage tiles, or graphics in the wrong place        | Wrong VRAM command bits; auto-increment not 2; data written while a previous command was half-sent               | Rebuild the command with the macro; read status once at init; never interleave VDP access in interrupts and main code |
| Everything shifted or a solid color                  | Name table base registers wrong, or plane size mismatch                                                          | MAME's tilemap viewer (debugger, F4) or BlastEm's VRAM viewer                                                         |
| Sprites missing                                      | Link chain broken, sprite parked at X = 0 masking the rest, Y/X without the +128 offset, sprite table base wrong | Dump the table from VRAM (`$D800` in the template) and walk the links                                                 |
| Sprites flicker or drop on busy lines                | More than 20 sprites / 320 pixels on a line (H40)                                                                | Status bit 6; rotate list order each frame                                                                            |
| Wrong colors                                         | CRAM format (`0000 BBB0 GGG0 RRR0`), wrong palette bits in the tile attribute, color 0 is transparent            | MAME palette viewer                                                                                                   |
| Colored dots during gameplay                         | CRAM writes during active display                                                                                | Move palette writes into V-blank                                                                                      |
| Graphics corrupt after DMA, only for some data       | DMA source crossing a 128 KB boundary, or length/address not divided by 2                                        | Map file: the data's address; split or realign                                                                        |
| Music stutters or the Z80 crashes                    | 68000 holding the Z80 bus too long, or DMA from ROM while the Z80 reads ROM samples                              | Release `$A11100` as soon as possible; tell the driver about DMA                                                      |
| Works in one emulator only                           | Uninitialised VDP registers or RAM, writing the VDP too early, relying on emulator leniency                      | Test MAME and BlastEm; init all 24 registers and zero RAM                                                             |
| `m68k-elf-as`: "Missing )" on lines with `\|`        | `\|` is a comment in m68k GAS                                                                                    | Assemble with `--bitwise-or` (the template does)                                                                      |
| `ld: cannot find entry symbol start`                 | Entry label not `.global`                                                                                        | `.global start`                                                                                                       |

## MAME headless runner (agents should use this first)

`scripts/mame-run.py` drives MAME with a generated Lua script: holds pad buttons for N frames per step, saves a screenshot after each step (MAME's renderer, 320x224 in H40), peeks memory through the 68000 bus by address or symbol, and optionally records audio. MAME keeps running after a Lua error, so the script caps every run with `-seconds_to_run` (default 120 emulated seconds) and prints any `[LUA ERROR]` lines.

```sh
# 30 idle frames, Right+Down for 60, Left for 200; print px and py (words) and frame_count (long)
python3 .agents/skills/genesis-development/scripts/mame-run.py genesis game.bin out 30 RD:60 L:200 \
    --sym=game.sym --peek=px:w,py:w,frame_count:l
# with audio
python3 .../mame-run.py genesis game.bin out 30 L:200 --wav=out/a.wav
```

- Buttons: `U D L R A B C T` (T = Start), pad 1. Peek sizes `:b :w :l`; addresses `0xFF0004` or names from `m68k-elf-nm -n game.elf` output (the template writes `game.sym`).
- Systems: `genesis` (US NTSC), `megadriv` (PAL), `megadrij` (Japan), `genesis_tmss` (needs the TMSS ROM). No BIOS needed for the first three.
- Speed: the template's 290-frame run takes about 2 seconds.
- Check audio per half-second window:

  ```sh
  python3 -c "import wave,array,sys; w=wave.open(sys.argv[1]); c=w.getnchannels(); r=w.getframerate(); a=array.array('h',w.readframes(w.getnframes())); s=r//2*c; [print(f'{i/c/r:4.1f}s peak={max(map(abs,a[i:i+s]))}') for i in range(0,len(a),s)]" out/a.wav
  ```

Template check, Dec 2026 (MAME 0.289, binutils 2.47): sprite starts centred (px `$0098`, py `$0068`), +60/+60 after 60 frames of Right+Down, clamps at x = 0 pushing Left, and the audio peak jumps from ~250 to ~1,900 at the frame the sprite hits the edge. `frame_count` matches the frame number within 2 (the boot frames).

Beyond screenshots:

- **Bots:** extend the Lua (in `mame-run.py`) to read game state with `space:read_u16(addr)` each frame and choose input, like the NES skill's autoplay bots.
- **Who wrote this byte:** `space:install_write_tap(start, end, "name", function(offset, data, mask) print(string.format("%06x <- %04x pc=%06x", offset, data, manager.machine.devices[":maincpu"].state["PC"].value)) end)`. Keep the returned handle in a global variable or the tap is garbage-collected. Verified in MAME 0.289; the PC it reports is a few bytes past the writing instruction (68000 prefetch), so look up the instruction just before it in `objdump -d`.
- **VDP state:** the VDP is not memory-mapped for reading VRAM. Read it in the debugger (below) or have a debug build copy what you need to RAM.

## MAME debugger

`mame genesis -cart game.bin -window -debug`. Breakpoints `bp 200`, watchpoints `wp ff0004,2,w`, `go`, step `F11`, memory windows (`Ctrl+M`), and, in the emulation window, MAME's graphics viewer (`F4`: tiles, tilemaps, palettes). Symbols are not imported; keep `game.sym` or `game.map` open beside it. Exceptions: the template's `exception` handler parks in `bra .` with interrupts off, so break there and look at the stack (`a7`) to find the faulting PC.

## BlastEm

Not installed here. Its debugger (start with `-d`) understands 68000 and Z80, has a VRAM/CRAM viewer, and its GDB remote stub lets `m68k-elf-gdb` source-debug a C (SGDK) build with `out/rom.out`. It is the most accurate emulator for VDP timing questions.

## In-ROM diagnostics

- Backdrop color as a profiler (`frame-and-vblank.md`).
- An exception handler that draws the vector number, PC and status register as hex text on plane A is worth writing once a project grows; SGDK has one built in (it shows a crash screen with the registers).
- Bisect with `bra .`.

## Finding where the frame goes

- **Ablation first:** build variants with one phase disabled and compare frames rendered per second over a fixed run. Frame rates are quantised (60, 30, 20 fps), so "no change" can hide a 30% saving; also time single phases.
- **Single-phase timing:** wait for a new frame, spin until the V counter (`$C00008` high byte) reads 0, run the function, then read the counter and the frame delta. The counter jumps during V-blank (NTSC goes to `$EA` then `$E5`), so only trust readings inside the visible area. A profiler that does `u32 * 262` calls `__mulsi3` itself; use `mulu.w`.
- **Instruction trace:** start MAME with `-debug -debugger none -debugscript file` (the file can just say `g`) and, from an `-autoboot_script` Lua frame callback, run `manager.machine.debugger:command('trace out.log,maincpu,noloop')` and later `trace off`. Bucket the PCs with `m68k-elf-addr2line -f -e game.elf` to get a per-function or per-line histogram; inlined code shows under its source line. Remember the spin loop waiting for V-blank will top the list.
- **Calibrate:** time a `dbra` loop of known length with interrupts on and off to see the interrupt overhead.

## Build sanity

- `m68k-elf-objdump -d game.elf | less` to read what was actually assembled.
- `game.map` shows where every section landed; check `.bss` is in `$FF0000+` and ROM end matches the header.
- After changing the header, re-run `fix-checksum.py` (the Makefile does).
