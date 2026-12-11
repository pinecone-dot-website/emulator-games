# Build: make. Needs cc65 (brew install cc65) and python3. Tests need Mesen.
NAME  := demo
B     := build
ROM   := $(B)/$(NAME).nes

all: $(ROM)

$(B):
	mkdir -p $(B)

$(B)/assets.inc: tools/gfx.py | $(B)
	python3 tools/gfx.py $@

$(B)/notes.inc: tools/notes.py | $(B)
	python3 tools/notes.py > $@

$(B)/main.o: $(wildcard src/*.s src/*.inc) $(B)/assets.inc $(B)/notes.inc
	ca65 -g -I src -I $(B) -o $@ src/main.s

$(ROM): $(B)/main.o nrom.cfg
	ld65 -C nrom.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

run: $(ROM)
	if [ -d /Applications/Mesen.app ]; then open -a /Applications/Mesen.app $(ROM); else open -a OpenEmu $(ROM); fi

shots: $(ROM)
	python3 tools/mesen-shots.py $(ROM) $(B)/shots 60 60 A:1 90 A:1 90 L:60 \
	  --labels=$(B)/$(NAME).labels --peek=fps_frames,shape,shown_plane,up_pending,job

# Mesen headless: raster timing, DMC IRQ safety, VRAM write safety, 3D frame rates.
check: $(ROM)
	python3 tools/checks.py $(ROM) $(B)/$(NAME).labels

# Cycle-exact CPU profile by routine (slow: Lua runs on every instruction).
profile: $(ROM)
	python3 tools/mesen-profile.py $(ROM) $(B)/$(NAME).labels 120 120

clean:
	rm -rf $(B)

.PHONY: all run shots check profile clean
