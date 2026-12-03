| road_lines en assembleur : le même calcul que la version C de src/road.c
| (à lire d'abord), ligne par ligne, de bas en haut.
|
|   d0 profondeur de la ligne, puis décalage   a0 road_zline (de la fin)
|   d1 temporaire                               a1 road_hscroll (mot du plan A)
|   d2 profondeur du début du segment suivant  a2 track_curve (segment vu)
|   d3 courbure << 13   d4 dx   d5 x (16.16)   a3 track_dark  (segment vu)
|   d6 défilement vertical de la couleur vue   a4 road_geom (ligne L) :
|   d7 compteur de lignes                         0 demi-largeur, 208 bord
|                                                 droit, 416 tout bitume,
|                                                 624 poids e
|                                               a5 road_shift  a6 défilements verticaux

#if ROAD_ASM
#define HORIZON 120
#define LINES 104
#define LMIN 2
#define INTERP 40                        /* ROAD_INTERP de src/road.h */
#define PL 64
#define CX0 285
#define CDX0 690
#define VS_DARK ((-120) & 0x3FF)
#define VS_GRASS(L) ((104 - 120 - (L)) & 0x3FF)  /* ROAD_VS_GRASS de src/road.h */

| Placement de la ligne : d0 = décalage du centre (pixels).
.macro PLACE
    move.w  %d0, -(%a5)                 | road_shift
    add.w   #160, %d0                   | X, centre à l'écran
    move.w  %d0, %d1
    sub.w   (%a4), %d1                  | bord gauche X - w
    bmi.s   8f
    cmp.w   #320, %d1
    ble.s   7f
    move.w  #320, %d1
7:  sub.w   #PL, %d1
    bra.s   9f
8:  add.w   (%a4), %d0                  | bord droit X + w
    cmp.w   #320, %d0
    bgt.s   6f
    tst.w   %d0
    bpl.s   5f
    moveq   #0, %d0
5:  sub.w   208(%a4), %d0
    move.w  %d0, %d1
    bra.s   9f
6:  move.w  416(%a4), %d1               | aucun bord : tout bitume
9:  move.w  %d1, -(%a1)                 | plan A
    subq.l  #2, %a1                     | (plan B : car_update)
    move.w  %d6, -(%a6)                 | défilement vertical du plan A
    subq.l  #2, %a6                     | (plan B : car_update)
.endm

    .text
    .globl  road_lines
road_lines:
    movem.l %d2-%d7/%a2-%a6, -(%sp)     | 44 octets
    move.l  48(%sp), %a0                | p
    move.l  52(%sp), %a6                | vs (ligne 0 ; plan A : premier mot)
    lea     LINES * 4 - 2(%a6), %a6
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
    | Sous l'écran : courbure c interpolée à avancée + road_zline[103] / 2 ;
    | x = 0x8000 + c x CX0, dx = (c x CDX0) >> 8
    move.w  2(%a0), %d0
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
    move.w  %d1, %d4
    muls    #CDX0, %d4
    asr.l   #8, %d4                     | dx
    muls    #CX0, %d1
    move.l  %d1, %d5
    add.l   #0x8000, %d5                | x (arrondi)
    lea     road_geom + LINES * 2, %a4
    lea     road_zline + LINES * 2, %a0
    lea     road_shift + LINES * 2, %a5
    lea     road_hscroll + (HORIZON + LINES) * 4 - 2, %a1
    move.w  #LINES - INTERP - 1, %d7    | lignes L = 103 à INTERP

.Lline:
    subq.l  #2, %a4
    move.w  -(%a0), %d0
    cmp.w   %d2, %d0
    bcc     .Lnext                      | la ligne voit un segment plus loin
.Lsame:
    move.w  624(%a4), %d1
    move.l  %d3, %d0
    asr.l   %d1, %d0
    add.l   %d0, %d4                    | dx += (c << 13) >> e
    add.l   %d4, %d5                    | x += dx
    move.l  %d5, %d0
    swap    %d0                         | décalage, pixels
    PLACE
    dbra    %d7, .Lline

    | Lignes L = INTERP - 1 à LMIN : courbure interpolée dans le segment,
    | c = c0 + ((c1 - c0) x f) >> 8, f = 256 - suivant + profondeur.
    move.w  #INTERP - LMIN - 1, %d7
.Lline2:
    subq.l  #2, %a4
    move.w  -(%a0), %d0
    cmp.w   %d2, %d0
    bcc     .Lnext2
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
    move.w  624(%a4), %d1
    asr.l   %d1, %d3
    add.l   %d3, %d4                    | dx += (c << 13) >> e
    add.l   %d4, %d5                    | x += dx
    move.l  %d5, %d0
    swap    %d0
    PLACE
    dbra    %d7, .Lline2

    | Lignes 1 et 0 : de l'herbe (LMIN = 2).
    clr.w   -(%a5)
    clr.w   -(%a1)
    subq.l  #2, %a1
    move.w  #VS_GRASS(1), -(%a6)
    subq.l  #2, %a6
    clr.w   -(%a5)
    clr.w   -(%a1)
    move.w  #VS_GRASS(0), -(%a6)
    movem.l (%sp)+, %d2-%d7/%a2-%a6
    rts

.Lnext:
    add.w   #256, %d2
    addq.l  #2, %a2
    addq.l  #2, %a3
    cmp.w   %d2, %d0
    bcc.s   .Lnext
    pea     .Lsame
| Courbure et couleur du segment vu (a2, a3) : d3 = c << 13, d6.
.Lsegment:
    move.w  (%a2), %d3
    swap    %d3
    clr.w   %d3
    asr.l   #3, %d3
    moveq   #0, %d6
    tst.w   (%a3)
    beq.s   1f
    move.w  #VS_DARK, %d6
1:  rts

.Lnext2:
    add.w   #256, %d2
    addq.l  #2, %a2
    addq.l  #2, %a3
    cmp.w   %d2, %d0
    bcc.s   .Lnext2
    moveq   #0, %d6
    tst.w   (%a3)
    beq     .Lsame2
    move.w  #VS_DARK, %d6
    bra     .Lsame2
#endif
