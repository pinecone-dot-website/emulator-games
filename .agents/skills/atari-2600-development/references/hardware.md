# 6507, RIOT and cartridge layout

## Decode the address first

The NMOS 6507 executes 6502 instructions, including decimal arithmetic.
It has no external IRQ or NMI pins. It drives A0–A12, so the bus sees
`address & $1FFF`. Further partial decoding creates aliases inside that range.

| Common address | Function | Consequence |
| --- | --- | --- |
| $00–$2C writes | TIA controls and strobes | A write to $02 waits for horizontal sync |
| $00–$0D reads | Collision latches and controller inputs | A read of $02 returns P0 collisions |
| $80–$FF | 128 bytes of RIOT RAM | Use zero-page addressing |
| $0180–$01FF | Same RAM | Stack starts at $01FF with S=$FF |
| $0280–$0285 | RIOT ports, directions, timer and status | Requires absolute addressing |
| $0294–$0297 | RIOT timer start | The address selects the prescaler |
| $1000–$1FFF | Cartridge | Common link range $F000–$FFFF |

With A12 clear, A7 clear selects TIA. A7 set selects RIOT RAM if A9 is
clear, RIOT I/O if set. In particular, $0100–$017F hits TIA. A stack that
wraps into this range can fire strobes. Count two bytes per live `JSR` plus
explicit pushes. Leave a guard between the deepest stack and the last variable.

## Boot and reset

The processor fetches $FFFC/D through the cartridge window. For a 4 KiB
image check bytes $FFC/D in the file. For a mirrored 2 KiB image check
$7FC/D. The [starter](../templates/ca65/main.s) emits three little-endian
words at $FFFA, all pointing at `reset`. It reserves $F0–$FF for the
hardware stack through the stock linker configuration.

Set S and clear decimal mode before arithmetic. Initialize RIOT direction
registers, RAM, TIA controls, audio and collision latches. Clear stack RAM
before making calls. A broad TIA clear also touches WSYNC, RSYNC and HMOVE,
so finish it before starting the first timed frame. Keep the picture blank
while establishing sync. Start any timer you rely on explicitly.

The front-panel Reset switch is software input. A game needs to read it
and reinitialize its state while continuing to generate frames.

## Input

Write zero to `SWACNT` ($0281) and `SWBCNT` ($0283) for inputs. Set bits
in a direction register configure outputs. Read only the relevant bits.

| Signal | Register | Mask when testing for a low level |
| --- | --- | --- |
| Left port up, down, left, right | SWCHA $0280 | $10, $20, $40, $80 |
| Right port up, down, left, right | SWCHA $0280 | $01, $02, $04, $08 |
| Left and right fire | INPT4 $0C and INPT5 $0D | $80 each |
| Game reset and select | SWCHB $0282 | $01, $02 |

Directions and buttons are active low. `BIT INPT4` followed by `BMI released`
tests bit 7. For one-shot events, normalize to pressed bits and compute
`pressedNow & ~pressedLastFrame`. SWCHB also gives TV type on D3 (1 color)
and left/right difficulty on D6/D7 (1 for A).

VBLANK D1 blanks video. D6 enables trigger latching so a short press stays
low until D6 clears. D7 discharges the paddle capacitors. For paddles,
release D7 and time the rise of INPT0–3 D7 with a bounded sampling loop.
Preserve these controls across video transitions if using them.

## RIOT timer

| Start register | $0294 TIM1T | $0295 TIM8T | $0296 TIM64T | $0297 T1024T |
| --- | --- | --- | --- | --- |
| Cycles per tick | 1 | 8 | 64 | 1024 |

Write the count, do bounded work, then read `INTIM` ($0284). Underflow from
zero to $FF changes the countdown to one-cycle steps. A loop waiting only
for equality with zero can miss the window and wait through another wrap.
`TIMINT` ($0285) D7 indicates timer underflow. Reading INTIM can acknowledge
the flag. Choose one polling strategy and track the side effects.

For a timed blank, work backward from the final WSYNC. Subtract setup,
polling and exit costs before dividing by the prescaler. Leave margin, then
measure VSYNC intervals on the busiest frame. The starter uses explicit
lines so there is no timer rounding to account for.

## Cartridge growth

| Board | Image | Bank selection, in linked addresses |
| --- | --- | --- |
| Flat | 2 or 4 KiB | Mirror 2 KiB twice or fill one 4 KiB window |
| F8 | 8 KiB | $FFF8–$FFF9 select banks 0–1 |
| F6 | 16 KiB | $FFF6–$FFF9 select banks 0–3 |
| F4 | 32 KiB | $FFF4–$FFFB select banks 0–7 |

On these banked boards an access to a hotspot switches the whole 4 KiB
window. Reserve the hotspot bytes in **every** bank. Keep indexed dummy
reads, fall-through code and data tables away from them. Place matching
reset vectors and bootstrap code in every possible power-on bank.
For example, after `bit $fff8` the next opcode at PC+3 comes from bank 0.
Place a jump there, and restore the caller's bank before returning from
a cross-bank call. A regular `RTS` restores only the address.

Link a separate 4 KiB region per bank and concatenate them in board order.
Check the detected board in the emulator and exercise cold boot and return
paths. Extra cartridge RAM and other switching schemes have their own maps.
