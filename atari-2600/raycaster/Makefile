PYTHON ?= python3
MAME ?= mame
SKILL ?= ../../.agents/skills/atari-2600-development
REGION ?= ntsc
ifeq ($(REGION),ntsc)
SYSTEM = a2600
else ifeq ($(REGION),pal)
SYSTEM = a2600p
FLAGS = -D PAL=1
else
$(error REGION must be ntsc or pal)
endif
OUT = build/$(REGION)
BASE = $(OUT)/raycaster
ROM = $(BASE).bin

.PHONY: all run test
all: $(ROM)

$(OUT)/tables.inc: tools/tables.py Makefile
	mkdir -p $(OUT)
	$(PYTHON) $< > $@

$(ROM): $(OUT)/tables.inc $(wildcard src/*.s) fa.cfg
	ca65 -t atari2600 -g $(FLAGS) -I $(OUT) -l $(BASE).lst -o $(BASE).o src/main.s
	ld65 -C fa.cfg -Ln $(BASE).lbl -m $(BASE).map -o $@ $(BASE).o

run: $(ROM)
	cd $(OUT) && "$(MAME)" $(SYSTEM) -cart raycaster.bin -skip_gameinfo

test: $(ROM)
	MAME="$(MAME)" $(PYTHON) -B tools/test.py "$(SKILL)/scripts/mame-run.py" $(REGION)

.PHONY: preview
preview:
	$(MAKE) REGION=ntsc all
	MAME="$(MAME)" $(PYTHON) tools/preview.py "$(SKILL)/scripts/mame-run.py"
