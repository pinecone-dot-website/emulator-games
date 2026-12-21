PYTHON ?= python3
JAVA   ?= $(firstword $(wildcard /opt/homebrew/opt/openjdk@25/bin/java) java)
AC_JAR ?= $(lastword $(wildcard $(HOME)/Documents/dev/AppleCommander/app/cli-ac/build/libs/AppleCommander-ac-*.jar))
AC     ?= $(if $(AC_JAR),$(JAVA) -jar $(AC_JAR),ac)
ROMPATH    ?= ../roms
DOS_MASTER ?= ../disks/dos33-system-master.do
B      := build
DSK    := $(B)/moofo2.dsk

.PHONY: all test play clean
all: $(DSK)

# One run of data.py also writes scene.bin.
$(B)/data.inc: tools/data.py
	$(PYTHON) tools/data.py

$(B)/double.bin: src/main.s apple2.cfg $(B)/data.inc
	ca65 -g -I $(B) src/main.s -o $(B)/main.o
	ld65 -C apple2.cfg -o $@ -m $(B)/double.map -Ln $(B)/double.labels $(B)/main.o

# A copy of the DOS 3.3 System Master whose HELLO (the program DOS runs at boot) is ours.
$(DSK): src/hello.bas $(B)/double.bin
	cp "$(DOS_MASTER)" $@.tmp
	$(AC) -u $@.tmp HELLO
	$(AC) -d $@.tmp HELLO
	$(AC) -bas $@.tmp HELLO < src/hello.bas
	$(AC) -p $@.tmp SCENE B 0x2000 < $(B)/scene.bin
	$(AC) -p $@.tmp DOUBLE B 0x6000 < $(B)/double.bin
	mv $@.tmp $@

test: $(DSK)
	$(PYTHON) tools/mame-test.py $(ROMPATH)

play: $(DSK)
	mame apple2ee -rompath "$(abspath $(ROMPATH))" -sl4 "" -flop1 "$(abspath $(DSK))" \
	  -cfg_directory $(B)/mame-play -nvram_directory $(B)/mame-play -window -skip_gameinfo $(PLAY_ARGS)

clean:
	rm -rf $(B)
