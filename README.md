# Emulator Games

Homebrew games and graphics experiments for classic consoles, built as real ROMs and tested in emulators.

- **[NES](nes/)** — Wacky Cart, a raycaster, driving, mowing, sidescrolling, and demo projects.
- **[Genesis / Mega Drive](genesis/wacky-cart/)** — Wacky Cart: a first-person kart racer with four drivers, three tracks, AI opponents, and shaded model-rendered sprites.
- **[Apple II](appleii/)** — [demo-raycasting](appleii/demo-raycasting/), a hi-res first-person raycaster proof of concept; [demo-applesoft](appleii/demo-applesoft/), a BASIC shape-table demo about a stolen cow; and [demo-double](appleii/demo-double/), its sequel in 16-color double lo-res and double hi-res.
- **[Atari 2600](atari-2600/raycaster/)** — Far Beacon, a 40-ray first-person maze with a live map and proximity sonar.
- **[Commodore 64](commodore64/raycaster/)** — Far Beacon with 80 rays, a VIC-II sunset, a perspective floor grid and SID sonar.
- **[Shared assets](shared/)** — resources shared between projects.

## Far Beacon

The same starting view on two machines.

| [Atari 2600](atari-2600/raycaster/) · 40 rays                                                   | [Commodore 64](commodore64/raycaster/) · 80 rays                                                                     |
| ----------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------- |
| ![Striped walls and sunset in the Atari maze](atari-2600/raycaster/build/screenshots/start.png) | ![The same corridor with a setting sun and floor grid on the C64](commodore64/raycaster/build/screenshots/start.png) |

## Build and play

Each game has its own build instructions. To build and play Genesis Wacky Cart:

```sh
make -C genesis/wacky-cart
make -C genesis/wacky-cart run
```

Requires `m68k-elf-gcc`, `m68k-elf-binutils`, Python 3 with Pillow, and MAME. Run `make -C genesis/wacky-cart test` for automated race tests. See the [game README](genesis/wacky-cart/README.md) for controls and sprite generation.
