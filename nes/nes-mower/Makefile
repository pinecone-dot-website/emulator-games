# Build: make. Needs cc65 (brew install cc65) and python3.
NAME  := mower
B     := build
ROM   := $(B)/$(NAME).nes
HEADLESS_MODULES ?= $(HOME)/.cache/nes-headless/node_modules

all: $(ROM)

$(B):
	mkdir -p $(B)

$(B)/assets.inc: tools/assets.py | $(B)
	python3 tools/assets.py $@

$(B)/main.o: $(wildcard src/*.s) $(B)/assets.inc
	ca65 -g -I src -I $(B) -o $@ src/main.s

$(ROM): $(B)/main.o nrom.cfg
	ld65 -C nrom.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

run: $(ROM)
	if [ -d /Applications/Mesen.app ]; then open -a /Applications/Mesen.app $(ROM); else open -a OpenEmu $(ROM); fi

# Cycle-accurate Mesen screenshots: title, start, mow a pass right, down, back left.
shots: $(ROM)
	python3 tools/mesen-shots.py $(ROM) $(B)/shots 40 T:2 30 R:110 D:16 L:110 \
	  --labels=$(B)/$(NAME).labels --peek=state,mx,my,pct,mowed_hi,mowed_lo,time_left

# Regression test: a bot mows every lawn in Mesen; fails on TIME'S UP or no progress.
autoplay: $(ROM)
	python3 tools/autoplay.py $(ROM) $(B)/$(NAME).labels $(B)/autoplay

clean:
	rm -rf $(B)

.PHONY: all run shots autoplay clean
