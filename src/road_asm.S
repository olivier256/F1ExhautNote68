| road_update en assembleur : le même calcul que la version C de src/road.c
| (à lire d'abord), ligne par ligne, de bas en haut.
|
|   d0 profondeur de la ligne, puis décalage   a0 road_zline (de la fin)
|   d1 temporaire                               a1 road_hscroll (mot du plan B)
|   d2 profondeur du début du segment suivant  a2 track_curve (segment vu)
|   d3 courbure << 13   d4 dx   d5 x (16.16)   a3 track_dark  (segment vu)
|   d6 défilement de la route vue (claire ou sombre)
|   d7 compteur de lignes                      a4 road_shmax  a5 road_shift
|                                               a6 road_wshift

#if ROAD_ASM
#define HORIZON 96
#define LINES 128
#define LMIN 2
#define INTERP 40                        /* ROAD_INTERP de src/road.h */
#define LIGHT (160 - 256)
#define DARK (160 - 768)
#define GRASS ((160 - 512) & 0x3FF)
#define SAFE 197                         /* plus petit road_shmax (ligne 223) */

    .text
    .globl  road_update
road_update:
    movem.l %d2-%d7/%a2-%a6, -(%sp)     | 44 octets
    move.l  48(%sp), %a0                | p
    moveq   #0, %d0
    move.w  (%a0), %d0                  | segment
    add.l   %d0, %d0
    lea     track_curve, %a2
    adda.l  %d0, %a2
    lea     track_dark, %a3
    adda.l  %d0, %a3
    move.w  #256, %d2
    sub.w   2(%a0), %d2                 | suivant : 256 - avancée
    bsr     .Lsegment
    | Sous l'écran : courbure c interpolée à frac + road_zline[127] / 2 ;
    | x = 0x8000 + c x 160, dx = c + c / 4
    move.l  48(%sp), %a0
    move.w  2(%a0), %d0                 | avancée
    move.w  road_zline + (LINES - 1) * 2, %d1
    lsr.w   #1, %d1
    add.w   %d1, %d0                    | pc
    moveq   #0, %d1
    move.w  %d0, %d1
    lsr.w   #8, %d1
    add.w   %d1, %d1
    lea     0(%a2, %d1.w), %a0          | segment de pc
    and.w   #255, %d0                   | f
    move.w  2(%a0), %d1
    sub.w   (%a0), %d1
    muls    %d0, %d1
    asr.l   #8, %d1
    add.w   (%a0), %d1                  | c
    move.w  %d1, %d0                    | (gardé pour x)
    ext.l   %d1
    move.l  %d1, %d4
    asr.w   #2, %d1
    ext.l   %d1
    add.l   %d1, %d4                    | dx
    move.w  %d0, %d1
    ext.l   %d1
    asl.l   #5, %d1
    move.l  %d1, %d5
    add.l   %d1, %d1
    add.l   %d1, %d1
    add.l   %d1, %d5                    | c << 5 + c << 7
    add.l   #0x8000, %d5                | x (arrondi)
    lea     road_wshift + LINES * 2, %a6
    lea     road_zline + LINES * 2, %a0
    lea     road_shmax + LINES * 2, %a4
    lea     road_shift + LINES * 2, %a5
    lea     road_hscroll + (HORIZON + LINES) * 4, %a1
    move.w  #LINES - INTERP - 1, %d7    | lignes L = 127 à INTERP

.Lline:
    move.w  -(%a0), %d0
    cmp.w   %d2, %d0
    bcc   .Lnext                      | la ligne voit un segment plus loin
.Lsame:
    move.w  -(%a6), %d1
    move.l  %d3, %d0
    asr.l   %d1, %d0
    add.l   %d0, %d4                    | dx += (c << 13) >> e
    add.l   %d4, %d5                    | x += dx
    move.l  %d5, %d0
    swap    %d0                         | décalage, pixels
    move.w  %d0, %d1
    add.w   #SAFE, %d1
    cmp.w   #2 * SAFE, %d1
    bhi   .Lclamp                     | hors de -SAFE..SAFE : la borne de la ligne
    subq.l  #2, %a4
.Lput:
    move.w  %d0, -(%a5)                 | road_shift
    add.w   %d6, %d0
    move.w  %d0, -(%a1)                 | plan B
    subq.l  #2, %a1                     | (plan A : reste 0)
    dbra    %d7, .Lline

    | Lignes L = INTERP - 1 à LMIN : courbure interpolée dans le segment,
    | c = c0 + ((c1 - c0) x f) >> 8, f = 256 - suivant + profondeur.
    move.w  #INTERP - LMIN - 1, %d7
.Lline2:
    move.w  -(%a0), %d0
    cmp.w   %d2, %d0
    bcc   .Lnext2
.Lsame2:
    move.w  #256, %d1
    sub.w   %d2, %d1
    add.w   %d0, %d1                    | f
    move.w  2(%a2), %d3
    sub.w   (%a2), %d3
    muls    %d1, %d3
    asr.l   #8, %d3
    add.w   (%a2), %d3                  | c
    swap    %d3
    clr.w   %d3
    asr.l   #3, %d3                     | c << 13
    move.w  -(%a6), %d1
    asr.l   %d1, %d3
    add.l   %d3, %d4                    | dx += (c << 13) >> e
    add.l   %d4, %d5                    | x += dx
    move.l  %d5, %d0
    swap    %d0
    move.w  %d0, %d1
    add.w   #SAFE, %d1
    cmp.w   #2 * SAFE, %d1
    bhi   .Lclamp2
    subq.l  #2, %a4
.Lput2:
    move.w  %d0, -(%a5)
    add.w   %d6, %d0
    move.w  %d0, -(%a1)
    subq.l  #2, %a1
    dbra    %d7, .Lline2
    bra   .Lgrass

.Lclamp2:
    move.w  -(%a4), %d1
    cmp.w   %d1, %d0
    bgt   1f
    neg.w   %d1
    cmp.w   %d1, %d0
    bge   .Lput2
1:  move.w  %d1, %d0
    bra   .Lput2

.Lnext2:
    add.w   #256, %d2
    addq.l  #2, %a2
    addq.l  #2, %a3
    cmp.w   %d2, %d0
    bcc   .Lnext2
    move.w  #LIGHT, %d6
    tst.w   (%a3)
    beq   .Lsame2
    move.w  #DARK, %d6
    bra   .Lsame2

.Lgrass:
    | Au-delà de 160 segments : de l'herbe.
    moveq   #LMIN - 1, %d7
1:  clr.w   -(%a5)
    move.w  #GRASS, -(%a1)
    subq.l  #2, %a1
    dbra    %d7, 1b
    movem.l (%sp)+, %d2-%d7/%a2-%a6
    rts

.Lclamp:
    move.w  -(%a4), %d1
    cmp.w   %d1, %d0
    bgt   1f
    neg.w   %d1
    cmp.w   %d1, %d0
    bge   .Lput
1:  move.w  %d1, %d0
    bra   .Lput

.Lnext:
    add.w   #256, %d2
    addq.l  #2, %a2
    addq.l  #2, %a3
    cmp.w   %d2, %d0
    bcc   .Lnext
    pea     .Lsame
| Courbure et couleur du segment vu (a2, a3) : d3 = c << 13, d6.
.Lsegment:
    move.w  (%a2), %d3
    swap    %d3
    clr.w   %d3
    asr.l   #3, %d3
    move.w  #LIGHT, %d6
    tst.w   (%a3)
    beq   1f
    move.w  #DARK, %d6
1:  rts
#endif
