| Démarrage Mega Drive : vecteurs, en-tête, TMSS, initialisation de la RAM,
| appel de main(). Interruption verticale (niveau 6) relayée vers vint() en C.

    .section .vectors, "ax"
    .long   0x00000000          | pile initiale : haut de la RAM (FFFFFF + 1)
    .long   _start              | reset
    .rept   22
    .long   exception           | erreurs, instructions illégales, etc.
    .endr
    .long   exception           | 24 : interruption parasite
    .long   exception           | 25 : niveau 1
    .long   ext_int             | 26 : niveau 2 (externe)
    .long   exception           | 27 : niveau 3
    .long   hint                | 28 : niveau 4 (horizontale)
    .long   exception           | 29 : niveau 5
    .long   vint_entry          | 30 : niveau 6 (verticale)
    .long   exception           | 31 : niveau 7
    .rept   32
    .long   exception           | TRAP et réservés
    .endr

    .section .header, "a"
    .ascii  "SEGA MEGA DRIVE "                  | 100
    .ascii  "(C)OLIV 2026.DEC"                  | 110
    .ascii  "F1 EXHAUST NOTE 68                              " | 120 (48)
    .ascii  "F1 EXHAUST NOTE 68                              " | 150 (48)
    .ascii  "GM 00000000-00"                    | 180
    .word   0x0000                              | 18E : somme de contrôle (tools/checksum.py)
    .ascii  "J               "                  | 190 : manette 3 boutons
    .long   0x00000000, 0x003FFFFF              | 1A0 : ROM
    .long   0x00FF0000, 0x00FFFFFF              | 1A8 : RAM
    .ascii  "            "                      | 1B0 : pas de RAM externe
    .ascii  "            "                      | 1BC : pas de modem
    .ascii  "                                        " | 1C8 : mémo (40)
    .ascii  "JUE             "                  | 1F0 : régions

    .text
    .globl  _start
_start:
    move.w  #0x2700, %sr                | interruptions masquées
    | TMSS : écrire 'SEGA' si la console a une version non nulle
    move.b  0xA10001, %d0
    andi.b  #0x0F, %d0
    beq.s   1f
    move.l  #0x53454741, 0xA14000
1:
    | Copie de .data de la ROM vers la RAM
    lea     _data_load, %a0
    lea     _data_start, %a1
    lea     _data_end, %a2
2:  cmpa.l  %a2, %a1
    bhs.s   3f
    move.w  (%a0)+, (%a1)+
    bra.s   2b
3:
    | Mise à zéro de .bss
    lea     _bss_start, %a1
    lea     _bss_end, %a2
4:  cmpa.l  %a2, %a1
    bhs.s   5f
    clr.w   (%a1)+
    bra.s   4b
5:
    jsr     main
6:  bra.s   6b

vint_entry:
    movem.l %d0-%d1/%a0-%a1, -(%sp)
    jsr     vint
    movem.l (%sp)+, %d0-%d1/%a0-%a1
    rte

| Interruption de ligne : défilements verticaux des plans A et B pour la ligne
| suivante, pris dans la table de road_update (pointeur hint_ptr, posé par
| vint). Remet aussi le compteur d'interruptions à 0 (une par ligne). Rien
| pendant la VBlank : l'interruption de la ligne 224 peut arriver après
| vint, qui vient de remettre le pointeur au début de la table.
hint:
    btst    #3, 0xC00005                | VBlank
    bne.s   1f
    move.l  %a0, -(%sp)
    movea.l hint_ptr, %a0
    move.w  #0x8A00, 0xC00004           | registre 10 = 0
    move.l  #0x40000010, 0xC00004       | VSRAM 0 : plans A et B
    move.l  (%a0)+, 0xC00000
    move.l  %a0, hint_ptr
    move.l  (%sp)+, %a0
1:  rte

ext_int:
    rte

exception:
    move.w  #0x2700, %sr
7:  bra.s   7b
