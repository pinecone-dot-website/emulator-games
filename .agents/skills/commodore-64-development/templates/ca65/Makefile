SKILL ?= $(if $(wildcard ../../scripts/vc64-run.cpp),../..,../../.agents/skills/commodore-64-development)
VC64 ?= $(shell git rev-parse --show-toplevel)/../commodore64/src/virtualc64
ROMS ?= $(HOME)/Library/Application Support/VirtualC64/Roms
PYTHON ?= python3
REGION ?= pal

.PHONY: all run test runner
all: build/game.prg build/game.crt

build:
	mkdir -p $@

build/game.prg: main.s prg.cfg | build
	ca65 -g $< -o build/prg.o
	ld65 -C prg.cfg -m build/prg.map -Ln build/prg.lbl -o $@ build/prg.o

build/game.crt: main.s crt.cfg | build
	ca65 -g -D CART=1 $< -o build/crt.o
	ld65 -C crt.cfg -m build/crt.map -Ln build/crt.lbl -o $@ build/crt.o

run: build/game.crt
	open -a VirtualC64 "$<"

runner:
	cmake -S "$(SKILL)/scripts" -B build/runner -DCMAKE_BUILD_TYPE=Release -DVC64="$(VC64)"
	cmake --build build/runner --target vc64-run --parallel 6

test: all runner
	$(PYTHON) test.py "$(ROMS)" "$(REGION)"
