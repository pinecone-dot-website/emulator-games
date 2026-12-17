NAME  := mmc5-test
B     := build
CA65  := ca65
LD65  := ld65
MESEN ?= /Applications/Mesen.app

.PHONY: all test run clean

all: $(B)/$(NAME).nes

$(B)/chr.bin: tools/chr.py | $(B)
	python3 tools/chr.py $@

$(B)/main.o: main.s $(B)/chr.bin | $(B)
	$(CA65) -g main.s -o $@

$(B)/$(NAME).nes: $(B)/main.o mmc5.cfg
	$(LD65) -C mmc5.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

$(B):
	mkdir -p $(B)

# Headless Mesen: self-test results, IRQ timing, and a screenshot in build/shots/.
test: $(B)/$(NAME).nes
	python3 tools/check.py $(B)/$(NAME).nes $(B)/$(NAME).labels $(B)/shots

run: $(B)/$(NAME).nes
	open -a "$(MESEN)" $(abspath $(B)/$(NAME).nes)

clean:
	rm -rf $(B)
