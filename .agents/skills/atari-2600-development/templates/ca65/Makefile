SKILL ?= $(if $(wildcard ../../scripts/mame-run.py),../..,../../.agents/skills/atari-2600-development)
REGION ?= ntsc
MAME ?= mame
PYTHON ?= python3

ifeq ($(REGION),ntsc)
SYSTEM = a2600
else ifeq ($(REGION),pal)
SYSTEM = a2600p
FLAGS = -D PAL=1
else
$(error REGION must be ntsc or pal)
endif

OUT = build/$(REGION)
ROM = $(OUT)/game.bin

.PHONY: all run test
all: $(ROM)

$(ROM): main.s Makefile
	mkdir -p $(OUT)
	ca65 -g -t atari2600 $(FLAGS) -l $(OUT)/game.lst -o $(OUT)/game.o main.s
	ld65 -t atari2600 -Ln $(OUT)/game.lbl -m $(OUT)/game.map -o $@ $(OUT)/game.o

run: $(ROM)
	cd $(OUT) && "$(MAME)" $(SYSTEM) -cart game.bin -skip_gameinfo

test: $(ROM)
	MAME="$(MAME)" "$(PYTHON)" test.py "$(SKILL)/scripts/mame-run.py" $(REGION)
