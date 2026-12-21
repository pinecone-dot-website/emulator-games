PYTHON ?= python3
JAVA   ?= $(firstword $(wildcard /opt/homebrew/opt/openjdk@25/bin/java) java)
AC_JAR ?= $(lastword $(wildcard $(HOME)/Documents/dev/AppleCommander/app/cli-ac/build/libs/AppleCommander-ac-*.jar))
AC     ?= $(if $(AC_JAR),$(JAVA) -jar $(AC_JAR),ac)
ROMPATH    ?= ../roms
DOS_MASTER ?= ../disks/dos33-system-master.do
B      := build
DSK    := $(B)/moofo.dsk

.PHONY: all art test play clean
all: $(DSK)
art: $(B)/shapes.bin

# One run of art.py writes all three files.
$(B)/shapes.bin: tools/art.py
	$(PYTHON) tools/art.py

# A copy of the DOS 3.3 System Master whose HELLO (the program DOS runs at boot) is ours.
$(DSK): src/moofo.bas $(B)/shapes.bin
	cp "$(DOS_MASTER)" $@.tmp
	$(AC) -u $@.tmp HELLO
	$(AC) -d $@.tmp HELLO
	$(AC) -bas $@.tmp HELLO < src/moofo.bas
	$(AC) -p $@.tmp SHAPES B 0x9000 < $(B)/shapes.bin
	$(AC) -p $@.tmp TITLE B 0x2000 < $(B)/title.bin
	$(AC) -p $@.tmp ENDING B 0x4000 < $(B)/ending.bin
	mv $@.tmp $@

test: $(DSK)
	$(PYTHON) tools/mame-test.py $(ROMPATH)

play: $(DSK)
	mame apple2ee -rompath "$(abspath $(ROMPATH))" -sl4 "" -flop1 "$(abspath $(DSK))" \
	  -cfg_directory $(B)/mame-play -nvram_directory $(B)/mame-play -window -skip_gameinfo $(PLAY_ARGS)

clean:
	rm -rf $(B)
