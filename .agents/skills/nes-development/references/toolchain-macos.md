# Toolchain on macOS (Apple Silicon)

Status checked 2026-12-07. Re-check versions before giving install instructions.

## What runs natively

| Tool                              | Purpose                                                  | macOS arm64?                                                     | Get it                                                                                                                    |
| --------------------------------- | -------------------------------------------------------- | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| **cc65** (cc65, ca65, ld65, cl65) | C compiler, assembler, linker                            | Yes                                                              | `brew install cc65` (2.19 bottled)                                                                                        |
| **Mesen** 2.x                     | Accurate emulator and the best NES debugger              | Yes (needs SDL2: `brew install sdl2`)                            | https://www.mesen.ca/ (builds on github.com/nesdev-org/MesenCE releases). The original SourMesen/Mesen2 repo is archived. |
| **OpenEmu-Silicon**               | Play-testing with the FCEU or Nestopia core              | Yes                                                              | Build from `~/Documents/dev/OpenEmu-Silicon`                                                                              |
| **Tiled**                         | Map editor; the starter kit's levels are `.tmx`          | Yes                                                              | https://www.mapeditor.org/ or `brew install --cask tiled`                                                                 |
| **Node.js**                       | Runs the starter kit's tmx2c, chr2img and sprite_def2img | Yes                                                              | Already installed via nvm                                                                                                 |
| **NEXXT** / NES Screen Tool       | CHR tile and nametable editor                            | Windows only: run under Wine or CrossOver                        | https://frankengraphics.itch.io/nexxt                                                                                     |
| **FamiStudio**                    | Music and SFX tracker with its own NES sound engine      | Yes                                                              | https://famistudio.org/                                                                                                   |
| **FamiTracker**                   | The tracker the starter kit's `.ftm` files use           | Windows only (Wine). Dn-FamiTracker is also Windows.             |                                                                                                                           |
| **create-nes-game**               | The starter kit's build tool                             | **No.** Windows and Ubuntu x64 only. Docker image is amd64-only. | See the Docker section below                                                                                              |

Alternatives for pixel art that run natively: Aseprite with an indexed 4-color palette, then convert PNG to CHR with a script; or YY-CHR under Wine.

## Path A: plain ca65 or cc65 project (native, fast)

```sh
brew install cc65
cp -R .agents/skills/nes-development/templates/nrom-asm nes/my-nes-game
cd nes/my-nes-game
make            # produces game.nes and game.dbg
make run        # opens in Mesen if installed, else OpenEmu
```

Verified on this Mac (Dec 2026): the template builds cleanly and runs correctly headless. See the headless smoke test in `debugging.md`.

For C, start from nesdoug's neslib templates (https://github.com/nesdoug). They ship `crt0.s`, `neslib.s` and an `.cfg`. Copy the `cc65`/`ca65`/`ld65` lines from `c-and-cc65.md` into the Makefile.

## Path B: nes-starter-kit

The kit expects `create-nes-game`, which does not ship for macOS. Two options:

**B1. Docker (closest to upstream CI).** The kit's own CI uses `igwgames/create-nes-game:v1.0.13` on ubuntu-latest. The image has no arm64 variant, so force amd64 emulation (Docker Desktop with Rosetta):

```sh
cd ~/Documents/dev/my-starter-game
docker run --rm --platform linux/amd64 -v "$PWD":/work -w /work \
  igwgames/create-nes-game:v1.0.16 \
  sh -c 'cp -a /root/. "$HOME" 2>/dev/null; create-nes-game download-dependencies --assume-yes && create-nes-game build'
```

Not yet verified on this Mac. The `cp -a /root/.` step mirrors the kit's CI (`.github/workflows/main.yml`), which copies the tool home directory before building. `download-dependencies` puts tools under `tools/` in the mounted project, so they persist between runs. The ROM and `.dbg` file land in `rom/`. Run them natively in Mesen.

**B2. Native cc65 plus node (no create-nes-game).** The pieces exist natively:

- cc65 from Homebrew.
- The kit's linker configs in `config/`.
- The asm runtime in `source/assembly/`.
- The node tools from https://gh.nes.science/nes-starter-kit-tools, source zip. Run `npm install` in each tool's `src/` folder, then call `node .../tmx2c/src/index.js 3 overworld levels/overworld.tmx source/c/generated/overworld` and so on.

create-nes-game's exact compiler and linker flags are not documented. To reproduce them, run one Docker build with `--verbose` and copy the commands into a Makefile. Do this only if Docker is not an option.

The build hooks you would need to replicate (from `.create-nes-game.config.json`):

- **before build:** `tmx2c 3 overworld levels/overworld.tmx source/c/generated/overworld`
- **after build:** `chr2img graphics/tiles.chr graphics/palettes/main_bg.pal graphics/generated/tiles.png`, and `sprite_def2img ./source/c/sprites/sprite_definitions.c ./graphics/sprites.chr ./graphics/palettes/main_sprite.pal graphics/generated/sprites.png`

## Testing in OpenEmu-Silicon

- OpenEmu-Silicon lives in its own checkout at `~/Documents/dev/OpenEmu-Silicon` (not installed in `/Applications` as of Dec 2026); its NES cores are `FCEU/` and `Nestopia/` there. OpenEmu picks the core by file extension, so `.nes` works.
- Import: drag the ROM onto the OpenEmu library window, or `open -a OpenEmu game.nes`. If several cores claim NES, set the default in Preferences, Cores.
- OpenEmu copies imported ROMs into its library. A rebuilt ROM with the same name may still launch the old copy. Delete it from the library and re-import, or give each build a unique filename.
- No debugger. Use Mesen for anything beyond "does it play right".
- A ROM that works in Mesen but misbehaves in FCEU or Nestopia (or the reverse) usually depends on unspecified behavior. Common causes: reading `$2002` timing, uninitialized RAM, writing the PPU outside vblank. Fix the ROM; don't blame the core.

## Real hardware (optional)

Flash carts: Everdrive N8 or N8 Pro, PowerPak. Or buy a reproduction board that matches your mapper (InfiniteNESLives sells NROM, UxROM, MMC1 and MMC3 boards). The starter kit's `guide/section_4/real_nes.md` covers this.
