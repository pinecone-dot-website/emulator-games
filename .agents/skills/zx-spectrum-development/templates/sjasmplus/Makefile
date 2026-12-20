SKILL ?= $(if $(wildcard ../../scripts/mame-run.py),../..,../../.agents/skills/zx-spectrum-development)
SJASMPLUS ?= sjasmplus
PYTHON ?= python3
MAME ?= mame
RUNNER = $(SKILL)/scripts/mame-run.py

.PHONY: all test run
.DELETE_ON_ERROR:
all: build/game.tap build/game.z80

build/game.bin: main.asm Makefile
	mkdir -p build
	"$(SJASMPLUS)" --raw=$@ --sym=build/game.sym --lst=build/game.lst main.asm

build/game.tap: build/game.bin
	bin2tap.py -c 32767 -o 32768 -s 32768 $< $@

build/game.z80: build/game.tap
	tap2sna.py -c fast-load=0 -s 32768 $< $@ > build/load.log

run: build/game.z80
	MAME="$(MAME)" "$(PYTHON)" "$(RUNNER)" $< --play

test: build/game.z80
	MAME="$(MAME)" "$(PYTHON)" test.py "$(RUNNER)"

.PHONY: test128
build/ay.sna: ay128.asm Makefile
	mkdir -p build
	"$(SJASMPLUS)" --lst=build/ay.lst --sym=build/ay.sym ay128.asm

test128: build/ay.sna
	MAME="$(MAME)" "$(PYTHON)" test128.py "$(RUNNER)"
