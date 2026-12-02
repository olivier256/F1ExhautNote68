/* Carte mémoire Mega Drive : ROM en 000000, RAM de travail en FF0000. */
OUTPUT_FORMAT("elf32-m68k")
OUTPUT_ARCH(m68k)
ENTRY(_start)

MEMORY
{
    rom (rx)  : ORIGIN = 0x000000, LENGTH = 0x400000
    ram (rwx) : ORIGIN = 0xFF0000, LENGTH = 0x010000
}

SECTIONS
{
    .text : {
        KEEP(*(.vectors))   /* 000000 : table des vecteurs */
        . = 0x100;
        KEEP(*(.header))    /* 000100 : en-tête de la cartouche */
        . = 0x200;
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(2);
    } > rom

    .data : {
        _data_start = .;
        *(.data .data.*)
        . = ALIGN(2);
        _data_end = .;
    } > ram AT > rom
    _data_load = LOADADDR(.data);

    .bss (NOLOAD) : {
        _bss_start = .;
        *(.bss .bss.*) *(COMMON)
        . = ALIGN(2);
        _bss_end = .;
    } > ram

    _rom_end = LOADADDR(.data) + SIZEOF(.data);

    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
