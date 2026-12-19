PREFIX := m68k-elf-
CC := $(PREFIX)gcc
PYTHON ?= python3
SKILL := ../../.agents/skills/genesis-development
CFLAGS := -m68000 -O2 -ffreestanding -fno-builtin -fomit-frame-pointer -ffixed-a4 -ffixed-a5 -Wall -Wextra -g $(CFLAGS_EXTRA)

.PHONY: all run test navigation sprites clean
all: build/wacky-cart.bin
build/assets.h: tools/assets.py tools/race_art.py tools/faces.py tools/title.py ../../nes/wacky-cart/tools/title.py ../../nes/wacky-cart/tools/gfx.py art/kart-sprites.json ../../nes/wacky-cart/art/fonts/nintendo-nes-font/nintendo-nes-font.ttf
	@mkdir -p build
	$(PYTHON) tools/assets.py
build/start.o: src/start.S
	@mkdir -p build
	$(CC) -m68000 -c -Wa,--register-prefix-optional,--bitwise-or $< -o $@
build/score.h: tools/score.py ../../nes/wacky-cart/tools/notes.py ../../nes/wacky-cart/src/music.s
	@mkdir -p build
	$(PYTHON) tools/score.py > $@.tmp && mv $@.tmp $@
build/sound.h: tools/z80.py
	@mkdir -p build
	$(PYTHON) tools/z80.py > $@.tmp && mv $@.tmp $@
build/game.o: src/game.c src/audio.h build/score.h build/sound.h build/assets.h
	$(CC) $(CFLAGS) -c $< -o $@
build/wacky-cart.elf: build/start.o build/game.o md.ld
	$(CC) -m68000 -nostdlib -T md.ld -Wl,-Map,build/wacky-cart.map build/start.o build/game.o -lgcc -o $@
build/wacky-cart.bin: build/wacky-cart.elf
	$(PREFIX)objcopy -O binary $< $@
	$(PYTHON) $(SKILL)/scripts/fix-checksum.py $@
	@test $$(wc -c < $@) -le 4194304 || { echo "ROM is over 4 MB"; exit 1; }
	$(PREFIX)nm -n $< > build/wacky-cart.sym
	@! $(PREFIX)objdump -d $< | grep -E '%(a[0-7])@\+,%\1@\(' || { echo "gcc emitted move (An)+,d(An,...): the destination sees the incremented An"; rm -f $@; exit 1; }
sprites:
	$(PYTHON) tools/model_sprites.py
	$(MAKE) all
run: all
	mame genesis -cart $(abspath build/wacky-cart.bin) -window -skip_gameinfo
navigation: all
	$(PYTHON) tools/navigation.py
test: all
	$(PYTHON) tools/test.py
clean:
	rm -rf build
