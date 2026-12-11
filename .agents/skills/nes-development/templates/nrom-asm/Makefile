NAME  := game
CA65  := ca65
LD65  := ld65
MESEN ?= /Applications/Mesen.app

.PHONY: all run clean

all: $(NAME).nes

$(NAME).nes: main.o nrom.cfg
	$(LD65) -C nrom.cfg -o $@ --dbgfile $(NAME).dbg -m $(NAME).map main.o

main.o: main.s
	$(CA65) -g main.s -o $@

# Mesen for debugging (reads game.dbg); otherwise OpenEmu for play-testing.
run: $(NAME).nes
	@if [ -d "$(MESEN)" ]; then open -a "$(MESEN)" $(abspath $(NAME).nes); \
	else open -a OpenEmu $(abspath $(NAME).nes); fi

clean:
	rm -f *.o $(NAME).nes $(NAME).dbg $(NAME).map
