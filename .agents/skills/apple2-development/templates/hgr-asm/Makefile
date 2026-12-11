NAME  := game
CA65  := ca65
LD65  := ld65
# AppleCommander command-line tool ("ac"); see references/disks-and-dos.md.
AC    ?= ac
LOAD  := 0x6000

.PHONY: all dsk test clean

all: $(NAME).bin

$(NAME).bin: main.o apple2.cfg
	$(LD65) -C apple2.cfg -o $@ --dbgfile $(NAME).dbg -m $(NAME).map -Ln $(NAME).labels main.o

main.o: main.s
	$(CA65) -g main.s -o $@

# Put the binary on a DOS 3.3 data disk as a B file at $6000. Boot a DOS 3.3 master in drive 1,
# this disk in drive 2, then: BRUN GAME,D2
dsk: $(NAME).bin
	rm -f $(NAME).dsk
	$(AC) -dos140 $(NAME).dsk
	$(AC) -p $(NAME).dsk GAME B $(LOAD) < $(NAME).bin

# Headless smoke test: 20 idle frames, then L (right) for 30 frames, then I (up) for 20.
test: $(NAME).bin
	$(APPLE2_PY) $(SKILL)/scripts/headless-run.py $(NAME).bin out 20 L:30 I:20 \
	  --labels=$(NAME).labels --peek=px,py,frame

APPLE2_PY ?= $(HOME)/.cache/apple2-headless/venv/bin/python
# Folder of the apple2-development skill. Override when the template is copied elsewhere:
#   make test SKILL=/path/to/.agents/skills/apple2-development
SKILL ?= ../..

clean:
	rm -rf *.o $(NAME).bin $(NAME).dbg $(NAME).map $(NAME).labels $(NAME).dsk out
