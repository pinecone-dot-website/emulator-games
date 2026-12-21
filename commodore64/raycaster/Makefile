SKILL ?= ../../.agents/skills/commodore-64-development
VC64 ?= $(shell git rev-parse --show-toplevel)/../commodore64/src/virtualc64
ROMS ?= $(HOME)/Library/Application Support/VirtualC64/Roms
PYTHON ?= python3
REGION ?= pal

.PHONY: all run test runner preview
all: build/beacon.prg build/beacon.crt

build:
	mkdir -p $@

build/data.inc: tools/data.py | build
	$(PYTHON) $< > $@

build/beacon.prg: $(wildcard src/*.s) build/data.inc prg.cfg
	ca65 -g -I build -l build/beacon.lst -o build/beacon.o src/main.s
	ld65 -C prg.cfg -m build/beacon.map -Ln build/beacon.lbl -o $@ build/beacon.o

build/beacon.crt: cart.s crt.cfg build/beacon.prg
	ca65 -g cart.s -o build/crt.o
	ld65 -C crt.cfg -m build/crt.map -Ln build/crt.lbl -o $@ build/crt.o

run: build/beacon.crt
	open -a VirtualC64 "$<"

runner:
	cmake -S "$(SKILL)/scripts" -B build/runner -DCMAKE_BUILD_TYPE=Release -DVC64="$(VC64)"
	cmake --build build/runner --target vc64-run --parallel 6

test: all runner
	$(PYTHON) -B tools/test.py "$(ROMS)" "$(REGION)"

preview: all runner
	$(PYTHON) -B tools/preview.py "$(ROMS)"
