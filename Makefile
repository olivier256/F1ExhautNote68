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

# Objets : largeur des colonnes (8, 16 ou 32) ; SLICES=0 pour les tailles
# seules, sans tranches (comme les portages de l'époque).
COL     ?= 16
SLICES  ?= 1
PROPS   ?= 1
# ROAD_ASM=0 : road_update en C (src/road.c) au lieu de l'assembleur
ROAD_ASM ?= 1
CFLAGS  += -DPROP_COL=$(COL) -DPROP_SLICES=$(SLICES) -DWITH_PROPS=$(PROPS) -DROAD_ASM=$(ROAD_ASM)

OBJS := build/crt0.o build/main.o build/road.o build/road_asm.o build/props.o \
        build/road_data.o build/track_data.o build/props_data.o
HEADERS := src/md.h src/road.h src/props.h

all: build/f1en68.bin

build/%.o: src/%.c $(HEADERS) | build
	$(CC) $(CFLAGS) -c $< -o $@

# Données produites à la compilation
build/road_data.c: tools/road.py | build
	python3 tools/road.py $@

build/track_data.c: tools/track.py data/track.txt | build
	python3 tools/track.py data/track.txt $@

build/props_data.c: tools/props.py build/col-$(COL) | build
	python3 tools/props.py $(COL) $@

# Repère de la largeur de colonne : changer COL regénère les objets.
build/col-$(COL): | build
	rm -f build/col-*
	touch $@

build/%_data.o: build/%_data.c $(HEADERS)
	$(CC) $(CFLAGS) -Isrc -c $< -o $@

build/%.o: src/%.s | build
	$(CC) -m68000 -c $< -o $@

build/%.o: src/%.S | build
	$(CC) -m68000 -DROAD_ASM=$(ROAD_ASM) -c $< -o $@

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
	python3 tools/ppm2png.py $$(ls build/run/*.ppm 2>/dev/null)
	python3 tools/mdlog.py build/run/md.log

# Comparaison de la route au rendu de référence (tools/roadcheck.py) : ROM
# sans objets (PROPS=0), CHECK_FRAMES images (6 000 : un tour), une capture
# toutes les CHECK_EVERY images. Reconstruit ensuite la ROM normale.
CHECK_FRAMES ?= 6000
CHECK_EVERY ?= 30

check:
	$(MAKE) clean
	$(MAKE) PROPS=0
	rm -rf build/check && mkdir -p build/check
	SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
	BLASTEM_MD_LOG=build/check/md.log BLASTEM_DUMP_DIR=build/check BLASTEM_DUMP_EVERY=$(CHECK_EVERY) \
	$(BLASTEM) -r U -b $(CHECK_FRAMES) build/f1en68.bin
	python3 tools/roadcheck.py build/check/md.log build/check build/check/rapport; \
	st=$$?; rm -f build/*.o build/*_data.c build/f1en68.* build/col-*; \
	$(MAKE) >/dev/null && echo "ROM normale reconstruite : build/f1en68.bin"; exit $$st

clean:
	rm -rf build

.PHONY: all disasm run check clean
