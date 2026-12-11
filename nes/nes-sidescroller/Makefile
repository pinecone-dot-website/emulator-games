# Build: make. Needs cc65 (brew install cc65) and python3.
NAME  := sidescroller
B     := build
ROM   := $(B)/$(NAME).nes
HEADLESS_MODULES ?= $(HOME)/.cache/nes-headless/node_modules

all: $(ROM)

$(B):
	mkdir -p $(B)

$(B)/tiles.chr: assets/tiles.txt tools/chr.py | $(B)
	python3 tools/chr.py $< $@

$(B)/level.inc: assets/level.txt tools/level.py | $(B)
	python3 tools/level.py $< $@

$(B)/notes.inc: tools/notes.py | $(B)
	python3 tools/notes.py > $@

$(B)/main.o: $(wildcard src/*.s src/*.inc) $(B)/tiles.chr $(B)/level.inc $(B)/notes.inc
	ca65 -g -I src -I $(B) --bin-include-dir $(B) -o $@ src/main.s

$(ROM): $(B)/main.o nrom.cfg
	ld65 -C nrom.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

# Open in Mesen (with source-level debugging from the .dbg), else OpenEmu.
run: $(ROM)
	if [ -d /Applications/Mesen.app ]; then open -a /Applications/Mesen.app $(ROM); else open -a OpenEmu $(ROM); fi

# Headless smoke test: idle, run, climb both steps, leap into the first pit, respawn.
# Frames, RAM and audio land in build/test/.
test: $(ROM)
	NES_HEADLESS_MODULES=$(HEADLESS_MODULES) node tools/headless-run.mjs $(ROM) $(B)/test \
	  --labels=$(B)/$(NAME).labels --peek=px_hi,px_lo,py,on_ground,cam_hi,cam_lo \
	  --wav=$(B)/test/audio.wav 30 R:60 RA:20 R:40 RA:30 R:10 RA:30 R:40

# Regression test: a bot plays the level start to finish. Fails if it dies or gets stuck.
autoplay: $(ROM)
	NES_HEADLESS_MODULES=$(HEADLESS_MODULES) node tools/autoplay.mjs $(ROM) $(B)/$(NAME).labels assets/level.txt

clean:
	rm -rf $(B)

.PHONY: all run test autoplay clean
