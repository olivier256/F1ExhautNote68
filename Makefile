# F1ExhautNote68 : ROM Mega Drive, C pour 68000.
#   make          construit build/f1en68.bin
#   make run      lance BlastEm sans affichage (FRAMES images), en NTSC
#                 (région forcée à U : le cas le plus serré), avec mesures
#                 et captures (PPM et PNG) dans build/run/
#   blastem/build.sh  construit BlastEm instrumenté (une fois)

PREFIX  ?= m68k-elf-
CC      := $(PREFIX)gcc
OBJCOPY := $(PREFIX)objcopy
OBJDUMP := $(PREFIX)objdump

CFLAGS  := -m68000 -O2 -std=gnu99 -Wall -Wextra -ffreestanding -fno-builtin \
           -fomit-frame-pointer -fno-pic -fno-asynchronous-unwind-tables
LDFLAGS := -m68000 -nostdlib -T src/md.ld -Wl,--gc-sections -Wl,--no-warn-rwx-segments -Wl,--build-id=none -Wl,-z,noexecstack
# Pas de libgcc : ses multiplications et divisions 32 bits coûtent des
# centaines de cycles. Une référence à __udivsi3 ou __mulsi3 fait échouer
# l'édition de liens, ce qui signale un calcul 32 bits à éviter.

BLASTEM ?= blastem/blastem
FRAMES  ?= 120
DUMP_EVERY ?= 60

OBJS := build/crt0.o build/main.o build/road.o build/road_data.o build/track_data.o
HEADERS := src/md.h src/road.h

all: build/f1en68.bin

build/%.o: src/%.c $(HEADERS) | build
	$(CC) $(CFLAGS) -c $< -o $@

# Données produites à la compilation
build/road_data.c: tools/road.py | build
	python3 tools/road.py $@

build/track_data.c: tools/track.py data/track.txt | build
	python3 tools/track.py data/track.txt $@

build/%_data.o: build/%_data.c src/md.h
	$(CC) $(CFLAGS) -Isrc -c $< -o $@

build/%.o: src/%.s | build
	$(CC) -m68000 -c $< -o $@

build/f1en68.elf: $(OBJS) src/md.ld
	$(CC) $(LDFLAGS) $(OBJS) -o $@

build/f1en68.bin: build/f1en68.elf tools/checksum.py
	$(OBJCOPY) -O binary $< $@
	python3 tools/checksum.py $@

build:
	mkdir -p build

disasm: build/f1en68.elf
	$(OBJDUMP) -d $< > build/f1en68.lst

run: build/f1en68.bin
	rm -rf build/run && mkdir -p build/run
	SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
	BLASTEM_MD_LOG=build/run/md.log BLASTEM_DUMP_DIR=build/run BLASTEM_DUMP_EVERY=$(DUMP_EVERY) \
	$(BLASTEM) -r U -b $(FRAMES) build/f1en68.bin
	python3 tools/ppm2png.py build/run/*.ppm
	python3 tools/mdlog.py build/run/md.log

clean:
	rm -rf build

.PHONY: all disasm run clean
