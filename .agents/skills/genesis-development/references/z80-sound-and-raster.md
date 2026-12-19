# Z80 sample playback, YM2612 sharing, DMA hazards, raster effects

Source-cited research gathered for the Wacky Cart Genesis port (freestanding C + GNU 68k asm +
custom Z80 driver, no SGDK). What that port actually built and measured is in the last section,
"Applied and measured".
Where a claim comes from emulator source and not a hardware measurement, it says so. "UNCERTAIN" marks
anything one source states that I couldn't confirm elsewhere.

Clocks used below (NTSC): MCLK = 53.693175 MHz; 68000 = MCLK/7 = 7.67 MHz; Z80 = MCLK/15 = 3.58 MHz;
the YM2612 is clocked at the 68k clock. One scanline is 3420 MCLK, which is **488.6 68k cycles** or **228
Z80 cycles**. A frame (262 lines) is about 127,900 68k cycles.
(3420 MCLK/line: Nemesis's tables, https://gendev.spritesmind.net/forum/viewtopic.php?p=17697 ;
GPGX `MCYCLES_PER_LINE`, Z80 cycles = MCLK/15 in `core/genesis.c`.)

---

## 1. Z80 DAC playback: loop structure, rates, timing, banking, bus penalties

### Bank register ($6000) and the $8000-$FFFF window

- The Z80 window `$8000-$FFFF` maps 32 KB of 68k space at `(bank << 15) | (addr & $7FFF)`.
- To set the bank, write 9 times to `$6000`. Only bit 0 of each write counts. The first write is A15
  and the ninth is A23. SGDK's macro (`inc/snd/z80_mac.i80`, 101 Z80 cycles):
  ```
  LD HL,$6000
  LD (HL),A ; A15
  RRCA
  LD (HL),A ; A16
  ... (repeated, one RRCA between writes)
  LD (HL),A ; A22
  LD (HL),L ; A23 = 0  (L = $00 because HL = $6000)
  ```
  Echo uses the same pattern (`src-z80/core/macro.z80` BankSwitch, and `ld (hl),l` x9 sets bank 0 at boot).
  A 4 MB ROM is banks 0-127, so A22 and A23 are always 0. SGDK's `setBankFast` writes `L` twice for those
  (97 cycles).
  - https://github.com/Stephane-D/SGDK/blob/master/inc/snd/z80_mac.i80
  - https://github.com/sikthehedgehog/Echo/blob/master/src-z80/core/macro.z80
- The 68k side can set the bank too: SGDK `Z80_setBank()` does 9 byte writes to `$A06000` with the Z80 bus held.

### Cost of Z80 reads from the 68k bus (measured)

- Mask of Destiny measured this with a logic analyser on a Genesis 2:
  - BR→BG takes 2 68k cycles, or 3 if the request lands 1 cycle into a 68k bus operation.
  - The Z80 gets **2-4 wait states per banked access, averaging about 2.9**.
  - In a `POP`, the second byte read always had at least 4 wait states, and once 5. A 68k bus cycle gets in
    between the two reads. One `POP` averaged about 3.5 wait states per byte.
  - His routine measured 81 cycles on hardware against 76 predicted.
- Stef (SGDK) budgets about 1 extra cycle per banked byte (`POP HL` = 12 instead of 10), later 2. Mask of
  Destiny's data suggests counting a `POP` as about 17.
- The 68k loses cycles each time: "something in the neighborhood of 9-11 68K cycles is typical" per Z80 access.
- https://gendev.spritesmind.net/forum/viewtopic.php?p=22062 ("Wait States on Z80 Bank Access")
- Other contention on the same bus:
  - A full VDP FIFO stalls the 68000 and holds the bus until a slot frees.
  - VDP DMA has priority, so a long DMA stalls the Z80's ROM reads. TmEE heard audible dropouts during large
    DMAs.
  - Chilly Willy: split big DMAs into pieces.
  - Stopping the Z80 every frame for joypad reads hurt DAC quality in NBA Jam TE 32X (Steve Snake).
  - https://gendev.spritesmind.net/forum/viewtopic.php?p=4454
- **Design consequence:** never read ROM one byte per output sample. Burst-copy into a Z80-RAM buffer instead:
  Echo copies 16 bytes, XGM/XGM2 fill ring buffers, and SGDK's PCM driver copies 2 bytes per sample with
  `POP`. The jitter from 68k contention then hits the buffer refill and not the DAC write.

### Loop structures in real drivers

1. **Polling timer A (Echo, XGM2).** Timer A overflows at `53267 Hz / (1024 - TA)` on NTSC (YM clock / 144).
   The driver polls the status bit (`ld a,($4000) / rrca`), resets the flag with `$27 = $1F` (or `$15` /
   `$3F` style values), then writes `$2A` and the sample.
   - Echo:
     - Timer setup: `$24=$FE, $25=$03`, giving TA = 1019 and about 10.65 kHz.
     - Echo sprinkles a `PollPCM` macro (`ld a,($4000) ; rrca ; rst $08`) all through its music code.
     - The handler at `rst $08` acknowledges timer A, writes `$2A`/sample, and every 16 samples bank-switches
       if needed and refills a 16-byte RAM buffer.
     - EWF samples are unsigned 8-bit, nominally 10250 Hz. `$FF` is the end marker, so data uses `$00-$FE`.
     - https://github.com/sikthehedgehog/Echo/blob/master/src-z80/core/main.z80
     - https://github.com/sikthehedgehog/Echo/blob/master/src-z80/player/pcm.z80
     - https://github.com/sikthehedgehog/Echo/blob/master/doc/ewf.txt
   - XGM2 (SGDK 2023+):
     - TA = 1020 gives 13,317 Hz NTSC (13,195 PAL), about 222 samples per frame. That leaves about 269 Z80
       cycles per sample.
     - Timer values and rates: 1018 = 10.65 kHz, 1017 = 8.87 kHz, 1016 = 7.6 kHz, 1015 = 6.65 kHz.
       1021 = 17.75 kHz, which is "too high for driver playback".
     - It mixes 3 PCM channels into a Z80-RAM ring buffer. One output (`$27` ack plus `$2A` write) costs 61-69
       cycles.
     - https://github.com/Stephane-D/SGDK/blob/master/src/snd/xgm2/drv_xgm2.s80 (header comment)
     - https://github.com/Stephane-D/SGDK/blob/master/src/snd/xgm2/drv_xgm2_pcm_mac.i80
2. **Cycle counting (SGDK drv_pcm, XGM v1).** Every path through the loop is padded to a fixed cycle count.
   - drv_pcm (one channel, 8-32 kHz):
     - Cycles per sample: 32 kHz = 110, 22.05 kHz = 161, 16 kHz = 221, 13.4 kHz = 264, 11.025 kHz = 321,
       8 kHz = 443.
     - Per sample it reads 2 bytes from ROM via `SP`/`POP` into a RAM buffer (about 48 cycles), writes the DAC
       (30), waits (≥18) and loops (14).
     - It is written for the slower PAL clock (3.547 MHz) as the worst case.
     - https://github.com/Stephane-D/SGDK/blob/master/src/snd/pcm/drv_pcm.s80
   - XGM v1: 4 channels at 14 kHz, 254 cycles per sample output, all cycle-counted.
     https://github.com/Stephane-D/SGDK/blob/master/src/snd/drv_xgm.s80
   - Trade-off: cycle counting gets the highest rates, but 68k bus wait states (above) and DMA stalls make the
     pitch drift. Timer A self-corrects: a late sample is late, but the next tick isn't shifted.

- **Achievable rates in practice:** about 10-14 kHz while also running music (Echo, XGM, XGM2). A dedicated
  single-channel cycle-counted loop reaches 22-32 kHz.
- **Z80 VInt:** the VDP raises the Z80 /INT once per frame (IM 1 → `$0038`). It stays asserted for about one
  line; XGM2's notes say about 229 Z80 cycles. Either run with DI, or make the ISR short and keep it out of the
  address/data pair of a YM write. XGM2 wraps its sample write in `DI ... EI` for this reason.

---

## 2. Z80 reading banked ROM while the 68000 runs a VDP DMA

- **Hardware erratum.** If a DMA _starts_ while the Z80 is accessing the 68k bus (reading banked ROM, or
  writing the PSG at `$7F11`, which is on the VDP), the VDP can load garbage.
  - plutiedev: "every console is affected to some extent" (hardware-issues page). The using-the-z80 page says
    early revisions are worst, it "never happens in emulators", and the fix is a fast pause (BUSREQ without
    waiting for ack) around the DMA.
  - https://plutiedev.com/hardware-issues
  - https://plutiedev.com/using-the-z80
  - SGDK `inc/config.h`, `HALT_Z80_ON_DMA` (default 1): "Some Megadrive models need it to prevent some possible
    DMA transfer corruption or even 68000 memory or Z80 invalid data fetch in very rare case. This actually
    happen when Z80 access the main BUS exactly at same time you trigger a DMA operation."
    https://github.com/Stephane-D/SGDK/blob/master/inc/config.h
  - Sonic Retro discussion (secondhand, "IIRC"): Z80 ROM access during DMA from 68k RAM can corrupt RAM through
    glitchy address-bus signals. UNCERTAIN.
- **What drivers do.**
  - **SGDK (all drivers), `DMA_doDma` / queue flush:**
    1. Write the first DMA command word.
    2. Raise BUSREQ without waiting for ack (`Z80_getAndRequestBus(FALSE)`).
    3. Write the second, triggering, command word.
    4. Release the bus once the DMA completes. The 68k is frozen during a 68k→VDP DMA, so in practice the
       release runs right after.
       The queue flush holds BUSREQ around the whole queue.
       https://github.com/Stephane-D/SGDK/blob/master/src/dma.c
  - **SGDK also writes the triggering second command word from a RAM variable, not as an immediate from ROM:**
    "trigger DMA (second word command wrote from memory to avoid possible failure on some MD)". This is a
    separate known erratum. Do the same in our C/asm: put the command long in RAM and `move.w` it from there.
  - **XGM/XGM2 cooperative protection.**
    - The 68k sets a flag byte in Z80 RAM (XGM: `PROTECT_ARG`, "set to 1 from 68k during DMA (in vblank period)";
      XGM2: `IN_DMA` at VARS+$51) with a short BUSREQ, using `Z80_setBusProtection(TRUE)`.
    - The Z80 spins in `waitDMA` before touching the 68k bus, still outputting samples from its RAM buffer, and
      counts the wait.
    - SGDK's header says this is best effort. Heavy PSG data defeats it, because the Z80 must use the main bus
      to reach the PSG. Hence `Z80_setForceDelayDMA`, which delays queued DMA by about 3 scanlines so the Z80
      can refill first.
    - https://github.com/Stephane-D/SGDK/blob/master/inc/z80_ctrl.h
    - https://github.com/Stephane-D/SGDK/blob/master/src/snd/xgm2/drv_xgm2_fct.i80 (waitDMA)
    - https://github.com/Stephane-D/SGDK/blob/master/src/snd/xgm2.c
  - **Echo:** no DMA handshake in its docs or source. It limits exposure by refilling 16 samples at a time.
    The game must pause the Z80 itself.
  - **GEMS:** not researched. UNKNOWN.
- **Recommended for us.**
  - Keep each sample's ROM reads in bursts from a RAM ring buffer of at least 64-256 bytes.
  - Run all VRAM/CRAM/VSRAM DMA in VBlank behind a "DMA in progress" flag in Z80 RAM, which the Z80 checks
    before each ROM refill.
  - Also do the cheap BUSREQ (no ack wait) around the trigger word.
  - Size the buffer to cover the longest VBlank DMA. 7.7 KB of DMA is about 38 lines, which is about 8,700
    Z80 cycles, or about 32 samples at 13.3 kHz. A 64-byte lead is enough. XGM2 uses a 4x64-byte ring.
- **Emulators don't reproduce the corruption.** plutiedev: "never happens in emulators". MAME's Genesis VDP
  does DMA instantly (`insta_68k_to_vram_dma` in `src/devices/video/315_5313.cpp`) and models no FIFO or 68k
  stall, so MAME tests will never show DMA bandwidth or contention problems. GPGX does model DMA timing per
  line (below).

---

## 3. YM2612 address-latch contention between the 68000 and the Z80

- **BUSREQ granularity.** The Z80 samples /BUSREQ "with the rising edge of the last clock period of any
  machine cycle" and floats the bus on the next clock. A bus request can therefore land between _any_ two
  machine cycles. That includes the gap between `LD (HL),$2A` (address port) and `LD (DE),A` (data port), and
  even inside one multi-M-cycle instruction. plutiedev: "The most atomic operation you have on the Z80 side
  is an 8-bit access."
  - Zilog Z80 CPU Technical Manual / UM0080: https://www.manualslib.com/manual/3404919/Zilog-Z80-Cpu.html?page=20
  - https://plutiedev.com/using-the-z80
- **Failure mode** (follows from the latch behaviour below plus BUSREQ granularity; not one cited
  write-up):
  1. The Z80 writes address `$2A`.
  2. The 68k takes the bus and writes `$A04000 = $4C` (some TL) and `$A04001 = x`, then releases the bus.
  3. The Z80 resumes and writes its sample to `$4001`.
  4. The sample goes to register `$4C`, not the DAC, so an operator TL gets garbage and a sample is lost.

  The reverse case: the 68k writes its address, the Z80's address/data pair can't land inside a BUSREQ, but the
  68k's write can be dropped because the YM is still busy from the Z80's previous data write.
  - Sauraen (YM2612 die analysis): data writes don't unlatch the address, so repeated data writes go to the
    last address. A write that arrives before the previous one completes drops the older one.
    https://gendev.spritesmind.net/forum/viewtopic.php?p=27161

- **Recommended architecture** (Echo, XGM, XGM2 all do this): **only the Z80 touches the YM2612, and ideally
  the PSG too.**
  - The 68k posts commands into a mailbox in Z80 RAM, taking BUSREQ only for the few byte writes.
    - Echo uses command slots at `$1FFC-$1FFF` plus a second slot at `$1FF8-$1FFB`, with "busy" checks and
      retries.
    - XGM2 takes 68k commands at defined points in its frame loop.
  - Two-byte PSG tone writes (latch, then data) have the same interleaving hazard if both CPUs write the PSG.
    Pick one owner.
  - https://github.com/sikthehedgehog/Echo/blob/master/src-68k/echo.68k
  - https://github.com/sikthehedgehog/Echo/blob/master/src-z80/core/main.z80
- **If the 68k must write the YM:** use plutiedev's `PauseZ80` (request the bus and wait for ack), do the
  writes, then `ResumeZ80`. The Z80 driver must then rewrite `$2A` before _every_ sample, which Echo and XGM2
  already do. The window above still exists, because the Z80 may be paused between its address and data
  writes, so this is only safe if the Z80 does its address/data pairs under a 68k-visible lock flag. Simpler
  to forbid it.
- **Hold BUSREQ as briefly as possible.** The Z80 is frozen meanwhile, the timer-A tick is missed, and the
  sample is late (audible).
- **PSG writes from the Z80 cost a 68k bus access**, because the PSG sits on the VDP at `$C00011` and the Z80
  reaches it via `$7F11`. They are subject to the DMA hazard in section 2. SGDK says: "Z80 requires the main BUS
  to access PSG" (`z80_ctrl.h`). plutiedev also lists "PSG on the 68000 bus".

---

## 4. YM2612 busy flag, write spacing, DAC behaviour, loudness

### Busy flag and spacing

- Read status only from `$4000` (Z80) or `$A04000` (68k). Only bits 7 (busy), 1 (timer B) and 0 (timer A) are
  meaningful; the others differ between chip revisions.
  - https://plutiedev.com/hardware-issues
  - Stef, https://gendev.spritesmind.net/forum/viewtopic.php?p=27161
- Only _data_ writes set busy; address writes don't. Don't poll busy between an address write and its data
  write (Sauraen, p=27155 in the thread above).
- Measured spacing from XGM2's header (Z80 cycles):

  | Write                                       | Z80 cycles                                          |
  | ------------------------------------------- | --------------------------------------------------- |
  | Address → data                              | 6 measured as enough (8 calculated, "17 YM cycles") |
  | Between writes to `$21-$2F`, except `$28`   | No wait                                             |
  | Between writes to `$28` (key on/off)        | About 53                                            |
  | Between writes to `$30-$9E` (operator regs) | 39                                                  |
  | Between writes to `$A0-$B6`                 | 22                                                  |

  DAC (`$2A`) and timer-reset (`$27`) writes are fast.
  https://github.com/Stephane-D/SGDK/blob/master/src/snd/xgm2/drv_xgm2.s80

- Other figures:
  - Sauraen: at least 1 internal cycle (about 4 Z80 cycles) between any writes, about 24 internal cycles
    (about 70 Z80) for non-`$2X` writes.
  - Stef: some registers need about 25 Z80 cycles, others about 70-80.
  - Echo assumes 19 Z80 cycles is enough (Sik).
  - TmEE: TL and pan (`$B4`) writes needed longer gaps.
  - https://gendev.spritesmind.net/forum/viewtopic.php?p=27161
- From the 68k, the YM runs on the same clock. 1 internal YM cycle = 6 68k cycles, so about 144 68k cycles for
  non-`$2X` writes (Sauraen). The 68k must also hold BUSREQ to write at all.
- **Emulators.**
  - MAME (ymfm) raises busy for `32 * 6 = 192` YM clocks after each data write. That is about 25 µs, about
    90 Z80 cycles or 192 68k cycles, and it never drops writes.
    https://github.com/aaronsgiles/ymfm/blob/main/src/ymfm_opn.cpp
  - Genesis Plus GX doesn't emulate busy at all: `YM2612Read` returns only timer flags.
    https://github.com/ekeeke/Genesis-Plus-GX/blob/master/core/sound/ym2612.c
  - Busy-poll loops therefore pass in both emulators. Code that skips the waits may work in emulators and fail
    on hardware (plutiedev "Hardware delays").
- Practical rule for a Z80 driver:
  - DAC: `$2A` address + data back-to-back, no busy check.
  - FM: either check busy before each address, or space writes by the table above.
  - Never poll busy between the address and data writes.

### DAC

- `$2B` bit 7 = DAC enable. While it's set, **FM channel 6 is replaced**. The DAC value goes out in channel 6's
  slot. The only channel-6 register that still matters is the **L/R pan in `$B6` (port 1 / part II)**: keep it at
  `$C0` or the DAC is silent.
  - Sega manual text (smspower mirror): "If the DAC enable is 1, the DAC data is output as a replacement for
    channel 6 ... turning on the DAC turns off FM channel 6." The only ch6 register that affects the DAC is the
    stereo portion of B4H. https://www.smspower.org/maxim/Documents/YM2612
  - Both emulators agree:
    - GPGX computes only channels 1-5 when `dacen` is set: `out_fm[5] = dacout`.
    - ymfm adds the DAC using `ch_output_0/1(0x102)`, which is ch6's pan.
- Value format: `$2A` is **unsigned 8-bit, `$80` = 0**.
  - GPGX: `dacout = (v - 0x80) << 6`, which spans the full ±8192 14-bit range of one channel.
  - ymfm: 9-bit, `(data ^ 0x80) << 1`; the 9th LSB is test register `$2C` bit 3.
  - So **full-scale DAC = one FM channel at maximum output.** The FM channels together can easily be louder.
- **Loudness tips** (my synthesis of the above):
  - Normalise and compress samples to use the whole `$00-$FF` range.
  - Lower the FM TLs or the music mix so drums and voices sit on top.
  - Pan ch6 both ways (`$C0`).
  - Write `$80` when idle, so there's no DC step. Echo writes `$2A=$80` then `$2B=$00` at sample end.
  - Avoid toggling `$2B` mid-music, which pops.
  - The undocumented `$2C` "loud DAC" test bits differ between chip variants and no commercial game uses them
    (Sik, nukeykt). Don't use them.
    https://gendev.spritesmind.net/forum/viewtopic.php?p=35612
- **Ladder effect** (discrete YM2612, model 1 and early model 2; not the YM3438/ASIC):
  - Each channel's 9-bit output gets an offset: +4 LSB if ≥0, -4 (or -3) LSB if <0. This is crossover
    distortion that makes quiet sounds buzzy or louder than expected.
  - Emulated in GPGX ("discrete" chip type) and in ymfm (`dac_discontinuity`).
  - For samples: keep them loud, because low-level detail near `$80` gets distorted.
  - https://github.com/ekeeke/Genesis-Plus-GX/blob/master/core/sound/ym2612.c (lines ~2110-2130)
  - Discussion: https://gendev.spritesmind.net/forum/viewtopic.php?p=27098
- **Good rates.** The YM samples channel 6 at about 53.3 kHz.
  - TmEE: writing faster than half that (about 26 kHz) drops writes and garbles sound.
  - Stef heard 32 kHz as clearer than 22 kHz. This disagrees with TmEE: UNCERTAIN; stay ≤ 26 kHz.
  - Timer-A-locked rates are `53267/n`: 26.6, 17.8, 13.3, 10.65, 8.88, 7.6 kHz. 13.3 kHz is the sweet spot for
    a driver that also plays music. Use 8-10.65 kHz for long voice clips to save ROM. 4 MB holds a lot: one
    second at 13.3 kHz is about 13 KB.

---

## 5. HInt counter (reg 10), latency, HBlank length, CRAM dots, per-line colour

### Reload semantics (three sources agree)

- Charles MacDonald's genvdp.txt (v1.5f) says the counter is reloaded from reg 10 on line 0, whenever it
  expires, and on lines 225-261 (all of VBlank except line 224). When it expires with reg 0 bit 4 (IE1) set, a
  level-4 interrupt fires.
  Copy: https://otakon273.duckdns.org/Consoles/RomHacking.net/rhdn_20240801/documents/[231]genvdp.txt
  (slow host; summary via search).
- GPGX `core/system.c`:
  - Reloads `h_counter = reg[10]` on the last VBlank line.
  - On each active line: `if (h_counter == 0) { h_counter = reg[10]; fire } else h_counter--;`.
- MAME `315_5313.cpp`:
  - Decrements on lines ≤224; on -1 it reloads and fires.
  - Reloads every line outside active display.
- **Consequences.**
  - reg 10 = N fires on lines N, 2N+1, 3N+2, …, every N+1 lines. N = 0 fires every line.
  - A **write to reg 10 takes effect at the next reload, not immediately.** The reload happens at the moment
    of expiry, _before_ your handler runs. A value written inside HInt handler _k_ sets the gap between HInt
    _k+1_ and _k+2_, one split late.
  - Writes made during VBlank set the first split, because the counter is reloaded every blank line.
- **Recipe for irregular splits.**
  - In VBlank: reg 10 = gap0 - 1.
  - In handler k: write reg 10 = gap[k+2] - 1.
  - The gap from split 0 to split 1 is still gap0 unless you rewrite reg 10 after the last VBlank reload but
    before split 0 fires.
  - Workarounds:
    - Make the first two gaps equal, or insert a dummy split.
    - Or set reg 10 = 0 (every line) and count lines in software. That costs about 60-100 68k cycles per line,
      about 15-20% of the CPU.
  - (Derived from the sources above; test on hardware or BlastEm.)

### Timing within a line (H40, Nemesis's measurements)

- HCounter runs `$000-$16C`, then jumps to `$1C9-$1FF`.
- Active display is `$01A-$159` (320 px, 2560 MCLK).
- HINT is asserted on the 68k IPL lines at **`$149→$14A`**, about 16 px before the end of active display.
  (H32: `$109→$10A`.)
- HBlank flag set at `$165→$166`, cleared at `$00A→$00B`.
- VINT at `$000→$001`.
- Segment lengths in MCLK: right border 112, back porch 72, HSYNC 314, front porch 258, left border 104.
- https://gendev.spritesmind.net/forum/viewtopic.php?p=17697
- Derived (my arithmetic):
  - **HBlank flag duration ≈ 640-650 MCLK ≈ 92 68k cycles.**
  - From HINT assertion to the first active pixel of the next line ≈ 988 MCLK ≈ **141 68k cycles**.
- **68000 interrupt latency.**
  - The current instruction must finish: up to about 160 cycles for DIVS; MOVEM and long loops are similar.
  - Then group-1 exception processing takes **44 cycles** for an autovectored interrupt (MC68000 UM Table 8-14,
    "44(5/3)"). This is a secondary confirmation and may be a few cycles more on MD because of the /VPA E-clock
    sync: UNCERTAIN.
  - So with a typical 4-20 cycle instruction in flight, the handler's first instruction runs about 50-65
    cycles after IPL. That leaves about **75-90 68k cycles before the next line's pixels**, and fewer before
    the left border.
  - Keep the handler minimal: preload `a5` = VDP control, use `move.w #$87xx,(a5)` (12 cycles) or a
    pre-computed `move.l`.
- Snake's trick for measuring: fill with NOPs so latency is at most 3 cycles (same thread family,
  p=8416). https://gendev.spritesmind.net/forum/viewtopic.php?p=8416

### CRAM dots

- CRAM is single-ported and read every pixel. A CPU/DMA write to CRAM while the VDP is outputting shows the
  written colour as a 1-pixel dot at the current beam position, one per word written. Dots happen with the
  display on or off, and also in the borders. Writes during true HBlank or VBlank put them in blanking, where
  they're invisible. Writes during the side borders show on the border.
  - TmEE, Charles MacDonald: https://gendev.spritesmind.net/forum/viewtopic.php?p=17179
  - https://plutiedev.com/sonic-water
  - https://rasterscroll.com/mdgraphics/graphical-effects/palette-swapping/
- Mask of Destiny: "won't manage more than 8 colors changed per line" in HBlank, even polling. Sonic hides the
  water-line dots under ripple sprites. Burning Force leaves them visible.
- **Emulation.** BlastEm shows CRAM dots (rasterscroll); Exodus does too, by reputation (UNCERTAIN). Genesis
  Plus GX and MAME do **not** show them.
  - GPGX is line-based: a CRAM write within the first 860 MCLK of a line re-renders that line
    (`remap_line`, `core/vdp_ctrl.c`).
  - MAME renders per line with no dots.
  - So the MAME test harness can't catch dot problems.
- **Avoid dots entirely: change the backdrop _register_, not CRAM.**
  - Writing reg 7 (`$87pc`, palette/colour index 0-63) mid-frame never touches CRAM. Preload a gradient into
    unused CRAM entries; each line, just select the index.
  - Road Rash 1/2/3 do exactly this during HBlank. GPGX special-cases it: "Backdrop color modified during HBLANK
    (Road Rash 1,2,3)", `core/vdp_ctrl.c` case 7.
  - Cost per line: one `move.w #$87xx,(a5)` plus HInt overhead, about 44 + 12 + 20 (rte) + register save, so
    about 80-100 68k cycles. Every line is about 18% of the CPU; every 4th line is about 5%.
  - This is the cheapest way to get a smooth sky gradient with 9-bit colours beyond the 4×16 palettes.
- Full palette swaps at a split (Sonic water): write up to about 8 words per HBlank, or hide the dots under
  sprites or HUD. It's cheaper to swap at a line where a HUD bar or solid colour hides the dots.
- **CPU cost for a per-line gradient through CRAM:** about 100-130 cycles per line (set address `move.l` 20 +
  data 8-12 + overhead). Over 224 lines that's about 25k cycles, about 20% of a frame, plus dots in the left
  border unless the write is timed into HBlank. Prefer the reg-7 method.

---

## 6. H-scroll modes and table layout

- **Reg 11 (`$8Bxx`)**
  - Bits 1-0 (HSCR/LSCR):
    - 00 = full screen.
    - 01 = "prohibited": the first 8 lines' entries repeat every 8 lines.
    - 10 = per 8-pixel cell row.
    - 11 = per line.
  - Bit 2 = VSCR: 0 full, 1 = per 2-cell (16 px) column.
  - Bit 3 = IE2 (external interrupt).
  - https://plutiedev.com/vdp-registers
- **Reg 13 (`$8Dxx`)**: H-scroll table base = value × `$400` (1 KB aligned in VRAM).
- **Layout.** Each line uses one longword: word +0 = plane A, word +2 = plane B. Only the low 10 bits count.
  Positive values move the plane right, so scroll value = -cameraX.
  - The entry is at `hscb + (line & mask) * 4`, with mask = `$00` / `$07` / `$F8` / `$FF` for modes 0-3.
    GPGX `hscroll_mask_table`, `core/vdp_ctrl.c`; render in `core/vdp_render.c`.
  - So per-line mode needs **224 × 4 = 896 bytes (`$380`)** NTSC, or 960 for V30.
  - Cell mode reads entries 0, 8, 16, …, so the table still spans `$380`.
  - The index is the _screen_ line, unaffected by vertical scroll.
- **VSRAM** in 2-cell mode holds 20 columns × (A,B) = 40 words (H40). Later VDPs have 64 words.
  - The partially visible leftmost column ("column -1") gets garbage on early VDPs and a copy of column 0 on
    model 2 VA4+ (plutiedev hardware-issues).
  - Avoid a fine hscroll in combination with per-column vscroll on plane edges.
- **DMA budget for updating tables.**
  - 68k→VRAM DMA moves 18 bytes per line during active display (H40) and 204 bytes per blank line. GPGX
    `vdp_dma_update`: H32 = 16/166; VRAM fill and copy are slower.
  - NTSC VBlank is lines 224-261, 38 lines, so **about 7.7 KB per frame**, less setup. PAL has about 18 KB.
  - A full per-line hscroll table (896 B) is about 12% of NTSC VBlank DMA.
  - https://github.com/ekeeke/Genesis-Plus-GX/blob/master/core/vdp_ctrl.c
- Other gotchas: a DMA can't cross a 128 KB source boundary (it wraps), and length 0 = 65536 (plutiedev
  hardware-issues).
- **Parallax practice** (rasterscroll, general):
  - Build the table in RAM each frame, using per-band (not per-line) fills for distant layers, and DMA it in
    VBlank.
  - Use plane B for far layers (sky, mountains) with bands at 1/8, 1/4, 1/2 speed, and plane A for the near
    scenery or road.
  - Line-scroll the road or ground with a perspective ramp (scroll × 1/z per line) to get Road Rash / OutRun
    style curves.
  - Combine with per-line VSRAM writes from HInt for hills; that's how Road Rash does its road.
  - Sine-offset lines underwater give the Gaiares / Sonic JP ripple.
  - https://rasterscroll.com/mdgraphics/graphical-effects/palette-swapping/

---

## 7. Boot: Z80 reset, BUSREQ, TAS

- **Load sequence** (plutiedev):
  1. `$A11200 = $000` (assert reset).
  2. `$A11100 = $100` (request bus).
  3. `$A11200 = $100` (release reset).
  4. Copy the driver into `$A00000` with **byte writes only** ("word accesses won't work").
  5. `$A11200 = $000` and wait **≥192 cycles**. The example uses `move.w #20,d0` with a `dbf` loop.
  6. `$A11200 = $100` and `$A11100 = $000`.
  - The Z80 program runs from `$0000` and must fit in 8 KB. https://plutiedev.com/using-the-z80
  - Pause: write `$100` to `$A11100` and poll `btst #0,$A11100` until it's clear.
- **Gotchas** (from the GPGX implementation, `core/genesis.c` and `core/mem68k.c`):
  - **BUSACK (bit 0 / bit 8 of `$A11100`) reads "granted" (0) only when BUSREQ is asserted _and_ reset is
    released.** If you poll for the bus while the Z80 is held in reset, you spin forever in GPGX.
  - 68k access to Z80 RAM is only mapped in that same state (`zstate == 3`). Writes while reset is held are
    ignored. Release reset before copying, as plutiedev's order does.
  - The other bits of `$A11100` return open-bus or prefetch data (the Time Killers note). Test bit 0 only;
    never compare the whole word.
  - **Asserting Z80 reset also resets and silences the YM2612** (`fm_reset`, the shared reset line). Releasing
    it resets both. Init the YM _after_ the final reset release, from the Z80.
    plutiedev also lists the 192-cycle delay after resetting the Z80 and YM2612 as something emulators skip.
- **TAS:** on most consoles TAS doesn't write back; it behaves like `BTST #7`. On model 3 VA2 it does write
  back. Don't use TAS for locks on the MD, including Z80↔68k handshakes (TAS against Z80 RAM wouldn't work
  anyway). https://plutiedev.com/hardware-issues
- Related: the Z80 accessing the 68k bus _while the 68k touches the I/O ports_ can shorten its bus cycle and
  read bad data. Workaround: halt the Z80 around I/O access, or keep the Z80 off the bus at that moment. This
  only matters if the Z80 is reading banked ROM then; SEGA's guidance is to read pads only in VBlank.
  - https://plutiedev.com/hardware-issues
  - https://gendev.spritesmind.net/forum/viewtopic.php?p=4454
- The Genesis Flashback lacks `LD IYH,nn`; old Echo broke on it. Avoid undocumented Z80 opcodes.
  https://plutiedev.com/hardware-issues

---

## Emulator coverage (for the MAME-based test harness)

- **MAME 315_5313:**
  - Instant DMA and a FIFO that always reads empty, so there is no DMA stall or contention.
  - Line-based rendering with no CRAM dots.
  - HInt counter semantics match the hardware.
  - YM busy flag modelled (192 clocks); DAC ladder modelled.
- **Genesis Plus GX:**
  - DMA bandwidth per line modelled.
  - Line-granular raster: CRAM and backdrop writes within about 860 MCLK of line start apply to that line.
  - No CRAM dots, no YM busy flag; ladder modelled for the "discrete" type.
- **BlastEm:** shows CRAM dots and is more cycle-accurate. Use it to verify raster timing if it's available.
- **None of them reproduce the Z80/DMA corruption erratum.**

---

## Applied and measured (Wacky Cart, December 2026, MAME 0.289)

The port at `genesis/wacky-cart` applies the above; its code is a worked example.

- **Z80 owns the YM2612, 68000 owns the PSG.** `tools/z80.py` assembles a 161-byte driver (Python,
  no Z80 toolchain) that polls timer A (TA = 1019, 10.65 kHz), writes `$27=$15` then the DAC byte, and
  between ticks applies one queued FM write: busy-poll, address, data. The 68000 stages FM writes in
  RAM and copies them into a 64-entry ring at `$1E00` (4 bytes each, so 8-bit offsets wrap by
  themselves) during one short bus hold per frame. Drum samples (kick, snare, hat, tom; 6.2 KB,
  synthesized) live in Z80 RAM, so the Z80 never uses the 68k bus and the DMA erratum cannot trigger.
  The 68000 writes the PSG itself at `$C00011`; a PSG write does not disturb a pending VDP command.
- **Boot order matters in practice.** Polling BUSACK before releasing reset hangs; YM setup must go
  through the driver after the final reset release (the reset clears the YM).
- **Per-line colour via CRAM writes, every second line.** `a4` (table pointer) and `a5` (`$C00004`) are
  reserved with `-ffixed-a4 -ffixed-a5`; the handler is `move.l (a4)+,(a5)`, `move.w (a4)+,-4(a5)`,
  `rte` (about 100 cycles with the exception). 112 interrupts a frame cost about 11% of the CPU,
  measured with a calibrated `dbra` loop with the interrupt on and off. libgcc's arithmetic helpers use
  only d0-d1/a0-a1, so reserving a4/a5 is safe; check with `objdump` if the toolchain changes.
- **Precompute raster programs into ROM.** Rebuilding 48 floor colours in VInt cost about 6% of the
  CPU. Storing every (track, road phase) program (3 x 256 x 116 events x 6 bytes = 522 KB) reduced VInt
  to choosing a pointer. A cartridge has up to 4 MB; tables are often cheaper than code.
- **MAME limits:** instant DMA, no CRAM dots, no DMA erratum. The CRAM write lands 80-240 cycles after
  the interrupt depending on the instruction in flight, so on hardware some writes can reach the next
  line's left border (a dot, or a colour a line late). Check in BlastEm before relying on it, or use the
  reg 7 backdrop method where only the backdrop changes.
