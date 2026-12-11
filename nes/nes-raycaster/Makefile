# Build: make. Needs cc65 (brew install cc65) and python3. Tests need Mesen.
NAME  := raycaster
B     := build
ROM   := $(B)/$(NAME).nes

all: $(ROM)

$(B):
	mkdir -p $(B)

$(B)/tables.inc: tools/gfx.py | $(B)
	python3 tools/gfx.py $(B)

$(B)/chr.bin: $(B)/tables.inc

$(B)/main.o: $(wildcard src/*.s) $(B)/tables.inc $(B)/chr.bin
	ca65 -g -I src -I $(B) --bin-include-dir $(B) -o $@ src/main.s

$(ROM): $(B)/main.o mmc3.cfg
	ld65 -C mmc3.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

run: $(ROM)
	if [ -d /Applications/Mesen.app ]; then open -a /Applications/Mesen.app $(ROM); else open -a OpenEmu $(ROM); fi

shots: $(ROM)
	python3 tools/mesen-shots.py $(ROM) $(B)/shots 60 U:40 R:30 U:60 L:45 B:20 BL:30 \
	  --labels=$(B)/$(NAME).labels --peek=px_hi,py_hi,pa_hi,pa_lo,fps_d1,fps_d0

check: $(ROM)
	python3 tools/checks.py $(ROM) $(B)/$(NAME).labels

# A bot pushes on the locked door, fetches the key, opens the door, enters area 2: PASS/FAIL
play: $(ROM)
	python3 tools/playthrough.py $(ROM) $(B)/$(NAME).labels $(B)/tables.inc $(B)/play

profile: $(ROM)
	python3 tools/mesen-profile.py $(ROM) $(B)/$(NAME).labels 120 120 U

clean:
	rm -rf $(B)

.PHONY: all run shots check play profile clean
