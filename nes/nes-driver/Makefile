# Build: make. Needs cc65 (brew install cc65) and python3.
NAME  := driver
B     := build
ROM   := $(B)/$(NAME).nes
HEADLESS_MODULES ?= $(HOME)/.cache/nes-headless/node_modules

all: $(ROM)

$(B):
	mkdir -p $(B)

# gfx.py writes all three files; the other two ride along with gfx.inc (make 3.81 has no &:).
$(B)/gfx.inc: tools/gfx.py | $(B)
	python3 tools/gfx.py $(B)
$(B)/chr.bin $(B)/nametables.bin: $(B)/gfx.inc

$(B)/main.o: $(wildcard src/*.s) $(B)/gfx.inc $(B)/chr.bin $(B)/nametables.bin
	ca65 -g -I src -I $(B) --bin-include-dir $(B) -o $@ src/main.s

$(ROM): $(B)/main.o nrom.cfg
	ld65 -C nrom.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

run: $(ROM)
	if [ -d /Applications/Mesen.app ]; then open -a /Applications/Mesen.app $(ROM); else open -a OpenEmu $(ROM); fi

# Cycle-accurate screenshots from Mesen's headless test runner: idle, floor it, steer, brake.
shots: $(ROM)
	python3 tools/mesen-shots.py $(ROM) $(B)/shots 30 A:240 AR:40 AL:60 A:200 B:60 \
	  --labels=$(B)/$(NAME).labels --peek=speed_hi,lat_px,curve,passed,crash_timer

# Measures where the raster loop's PPU writes land in each scanline (Mesen, cycle-accurate).
# Run after touching the raster loop, SPR0_X, or anything that changes frame timing.
timing: $(ROM)
	python3 tools/mesen-timing.py $(ROM) 60 600 A

clean:
	rm -rf $(B)

.PHONY: all run shots timing clean
