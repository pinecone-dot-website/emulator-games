# Build: make. Needs cc65 (brew install cc65) and python3. Tests need Mesen.
NAME  := racing
B     := build
ROM   := $(B)/$(NAME).nes

all: $(ROM)

$(B):
	mkdir -p $(B)

$(B)/tables.inc: tools/gfx.py tools/portraits.py tools/title.py art/kart-sprites.json | $(B)
	python3 tools/gfx.py $(B)

$(B)/chr.bin: $(B)/tables.inc

$(B)/notes.inc: tools/notes.py | $(B)
	python3 tools/notes.py > $@

$(B)/main.o: $(wildcard src/*.s) $(B)/tables.inc $(B)/chr.bin $(B)/notes.inc
	ca65 -g -I src -I $(B) --bin-include-dir $(B) -o $@ src/main.s

$(ROM): $(B)/main.o mmc3.cfg
	ld65 -C mmc3.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

run: $(ROM)
	if [ -d /Applications/Mesen.app ]; then open -a /Applications/Mesen.app $(ROM); else open -a OpenEmu $(ROM); fi

shots: $(ROM)
	python3 tools/mesen-shots.py $(ROM) $(B)/shots 20 T:4 30 T:4 30 T:4 60 240 A:60 AL:20 A:60 AR:30 A:40 \
	  --labels=$(B)/$(NAME).labels --peek=px_hi,py_hi,pa_hi,speed,race_state,pos_d

check: $(ROM)
	python3 tools/navigation.py $(ROM) $(B)/$(NAME).labels
	python3 tools/menutest.py $(ROM) $(B)/$(NAME).labels
	python3 tools/checks.py $(ROM) $(B)/$(NAME).labels
	CHECK_LEVEL=2 python3 tools/checks.py $(ROM) $(B)/$(NAME).labels

# A bot races three laps of each track, then a kart is put before an oil slick: PASS/FAIL
play: $(ROM)
	python3 tools/racebot.py $(ROM) $(B)/$(NAME).labels $(B)/tables.inc $(B)/play
	RACE_LEVEL=1 python3 tools/racebot.py $(ROM) $(B)/$(NAME).labels $(B)/tables.inc $(B)/play2
	RACE_LEVEL=2 python3 tools/racebot.py $(ROM) $(B)/$(NAME).labels $(B)/tables.inc $(B)/play3
	python3 tools/oiltest.py $(ROM) $(B)/$(NAME).labels $(B)/tables.inc $(B)/oil

# The kart sprites from the 3D model (../../shared/wacky-cart/kart.html) -> art/kart-sprites.json (needs Chrome)
sprites:
	python3 tools/model_sprites.py

profile: $(ROM)
	python3 tools/mesen-profile.py $(ROM) $(B)/$(NAME).labels 120 120 U

clean:
	rm -rf $(B)

.PHONY: all run shots check play sprites profile clean
