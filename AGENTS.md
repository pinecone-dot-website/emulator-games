# Emulator games

- Keep games under their platform directory (`nes/`, `genesis/`, `appleii/`).
- Read the matching development skill in `.agents/skills/` before changing console code.
- Preserve unrelated working-tree changes; do not commit unless asked.
- Build a real console ROM and verify it in an emulator. Inspect screenshots as well as
  controller input and game state. A successful compiler exit is not a gameplay test.
- Keep generated ROMs, graphics, maps, symbols, and emulator captures in the game's `build/`
  directory. Document build/run/test commands in its README.

## Wacky Cart

- `nes/wacky-cart` is the NES original; `genesis/wacky-cart` is its native Genesis port.
- The Genesis asset generator imports track definitions from the NES game. Driver sprites
  are rendered from `shared/wacky-cart/kart.html` at 10° via `make -C genesis/wacky-cart sprites`.
  Preserve the NES sources when working on the port. Regenerate with `make -C genesis/wacky-cart`.
- The Genesis port uses freestanding C and a GNU 68000 assembly boot stub, with the installed
  `m68k-elf-gcc` toolchain; it does not require SGDK or Docker.
- Run `make -C genesis/wacky-cart test` for MAME controller-driven races on all three tracks.
  See the port's own `AGENTS.md` for hardware constraints and test details.
