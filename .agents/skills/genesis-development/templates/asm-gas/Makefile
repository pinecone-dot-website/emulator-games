NAME    := game
PREFIX  := m68k-elf-
CC      := $(PREFIX)gcc
LD      := $(PREFIX)ld
OBJCOPY := $(PREFIX)objcopy
NM      := $(PREFIX)nm
PYTHON  ?= python3
# Folder of the genesis-development skill. Override when the template is copied elsewhere:
#   make SKILL=/path/to/.agents/skills/genesis-development
SKILL   ?= ../..

.PHONY: all run test clean

all: $(NAME).bin

# .S = preprocessed assembly: #define, // comments. -m68000 keeps out 68020+ instructions.
# --bitwise-or: in m68k gas, | starts a comment unless this is given.
main.o: main.S
	$(CC) -m68000 -c -x assembler-with-cpp -Wa,--register-prefix-optional,--bitwise-or -g $< -o $@

$(NAME).elf: main.o md.ld
	$(LD) -T md.ld -Map $(NAME).map -o $@ main.o

$(NAME).bin: $(NAME).elf
	$(OBJCOPY) -O binary $< $@
	$(PYTHON) $(SKILL)/scripts/fix-checksum.py $@
	$(NM) -n $< > $(NAME).sym

run: $(NAME).bin
	mame genesis -cart $(abspath $(NAME).bin) -window -skip_gameinfo

# Headless: 30 idle frames, Right+Down for 60, then Left for 200 (hits the edge and beeps).
test: $(NAME).bin
	$(PYTHON) $(SKILL)/scripts/mame-run.py genesis $(NAME).bin out 30 RD:60 L:200 \
	  --sym=$(NAME).sym --peek=px:w,py:w,frame_count:l

clean:
	rm -rf *.o $(NAME).elf $(NAME).bin $(NAME).map $(NAME).sym out
