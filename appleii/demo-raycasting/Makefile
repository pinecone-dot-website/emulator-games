NAME  := raycast
CA65  := ca65
LD65  := ld65
PYTHON ?= python3
# The apple2-development skill: its headless runner, and the py65 venv it needs.
SKILL ?= ../../.agents/skills/apple2-development
APPLE2_PY ?= $(HOME)/.cache/apple2-headless/venv/bin/python
# AppleCommander: the jar built in a local checkout
# (~/Documents/dev/AppleCommander: ./gradlew :app:cli-ac:bootJar) run with OpenJDK 25,
# else an "ac" on the PATH. (macOS's own /usr/sbin/ac is an unrelated accounting tool.)
JAVA   ?= $(firstword $(wildcard /opt/homebrew/opt/openjdk@25/bin/java) java)
AC_JAR ?= $(lastword $(wildcard $(HOME)/Documents/dev/AppleCommander/app/cli-ac/build/libs/AppleCommander-ac-*.jar))
AC     ?= $(if $(AC_JAR),$(JAVA) -jar $(AC_JAR),ac)
LOAD  := 0x6000
B     := build

.PHONY: all dsk test mame mame-boot play clean

all: $(B)/$(NAME).bin

$(B)/tables.inc: tools/tables.py
	$(PYTHON) tools/tables.py

$(B)/main.o: src/main.s $(B)/tables.inc
	$(CA65) -g -I $(B) src/main.s -o $@

$(B)/$(NAME).bin: $(B)/main.o apple2.cfg
	$(LD65) -C apple2.cfg -o $@ --dbgfile $(B)/$(NAME).dbg -m $(B)/$(NAME).map -Ln $(B)/$(NAME).labels $(B)/main.o

# DOS 3.3 disk (needs AppleCommander). With DOS_MASTER=<a DOS 3.3 System Master .dsk/.do>,
# it is a copy of that disk, so it boots: then BRUN RAYCAST. Without, a blank data disk:
# boot DOS 3.3 in drive 1, this in drive 2, BRUN RAYCAST,D2.
DOS_MASTER ?= $(wildcard ../disks/dos33-system-master.do)
dsk: $(B)/$(NAME).bin
	rm -f $(B)/$(NAME).dsk
	$(if $(DOS_MASTER),cp "$(DOS_MASTER)" $(B)/$(NAME).dsk,$(AC) -dos140 $(B)/$(NAME).dsk)
	$(AC) -p $(B)/$(NAME).dsk RAYCAST B $(LOAD) < $(B)/$(NAME).bin

# Headless: look around, walk forward, turn, walk; screenshots in build/test.
test: $(B)/$(NAME).bin
	rm -rf $(B)/test
	$(APPLE2_PY) $(SKILL)/scripts/headless-run.py $(B)/$(NAME).bin $(B)/test \
	  40 L:40 I:60 J:30 I:60 K:20 ESC:4 --labels=$(B)/$(NAME).labels \
	  --peek=heading,posx_hi,posx,posy_hi,posy,renders_hi,renders

# The real machine, an enhanced IIe in MAME. Apple's ROMs live in ../roms (git-ignored):
# apple2ee/, plus a2diskiing/ and d2fdc/ for the Disk II.
# mame:      no disk; the binary is poked into RAM and started with CALL 24576.
# mame-boot: boots build/raycast.dsk (made from the DOS 3.3 master) and types BRUN RAYCAST.
ROMPATH ?= ../roms
mame: $(B)/$(NAME).bin
	$(PYTHON) tools/mame-test.py "--rompath=$(ROMPATH)"
mame-boot: dsk
	$(PYTHON) tools/mame-test.py "--rompath=$(ROMPATH)" --disk=$(B)/$(NAME).dsk

# Play it: a normal MAME window (real speed, sound) booting the disk; MAME types BRUN RAYCAST
# once DOS is up (12 emulated seconds: at 8 the typing is lost while DOS boots). Keys: I/K or arrows walk, J/L or arrows turn, ESC back to BASIC.
# Scroll Lock (fn+F14 / Insert on some keyboards) toggles MAME's UI keys if they clash.
PLAY_ARGS ?=
play: dsk
	mame apple2ee -rompath "$(abspath $(ROMPATH))" -sl4 "" -flop1 "$(abspath $(B)/$(NAME).dsk)" \
	  -cfg_directory $(B)/mame-play -nvram_directory $(B)/mame-play \
	  -window -skip_gameinfo -autoboot_delay 12 -autoboot_command 'BRUN RAYCAST\n' $(PLAY_ARGS)

clean:
	rm -rf $(B)
