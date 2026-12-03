| road_update en assembleur 68000 : exactement le calcul de la version C
| (src/road.c, compilée si ROAD_ASM = 0), qui en reste la description.
| Vérifié par make check.
|
| Registres pendant la boucle des segments :
|   d2 curveX (1/256 d'unité)     d3 curveDX          d4 limite (y128 < limite : le
|   d5 compteur de segments       d6 clip (lignes     bord couvre des lignes)
|   d7 near_x4 (bord proche       L >= clip déjà      a2 courbure du segment suivant
|      projeté, quarts de px)     couvertes)          a3 road_y128[z] du bord
|   a4 dernier bord projeté (a3)  a5 road_kz - road_y128 (road_kz[z] = (a3, a5))
|   a6 track_dark - track_curve (sombre du segment n = -2(a2, a6))
| Variables sur la pile : 0(sp) top, 2(sp) segment sombre.

#if ROAD_ASM

    .equ    HORIZON, 96
    .equ    LINES, 128
    .equ    HIDDEN, 416             | (160 - 768) & 0x3FF : A transparent, B herbe
    .equ    CENTER_OFS, -96         | 160 - 256 : centre de la route dans les plans

    .text
    .globl  road_update
road_update:
    movem.l %d2-%d7/%a2-%a6, -(%sp)     | 44 octets
    subq.l  #4, %sp
    move.l  52(%sp), %a0                | p
    moveq   #0, %d0
    move.w  (%a0), %d0                  | segment
    add.l   %d0, %d0
    lea     track_curve, %a2
    adda.l  %d0, %a2                    | courbure du segment de la caméra
    move.w  2(%a0), %d6                 | avancée (0 à 255)
    | n = 0 : curveDX = -(c0 x avancée) >> 8 ; curveX = curveDX ; curveDX += c0
    move.w  (%a2)+, %d1
    move.w  %d1, %d0
    muls    %d6, %d0
    asr.l   #8, %d0
    neg.l   %d0
    move.l  %d0, %d3
    move.l  %d0, %d2
    ext.l   %d1
    add.l   %d1, %d3
    | bord n = 1 : z = 512 - avancée
    moveq   #0, %d0
    move.w  #512, %d0
    sub.w   %d6, %d0
    add.l   %d0, %d0
    lea     road_y128, %a3
    adda.l  %d0, %a3
    move.l  #road_kz, %d0               | écarts entre tables (calculés ici :
    sub.l   #road_y128, %d0             | l'assembleur ne connaît pas leurs adresses)
    movea.l %d0, %a5
    move.l  #track_dark, %d0
    sub.l   #track_curve, %d0
    movea.l %d0, %a6
    move.w  #LINES, %d6                 | clip
    move.w  #LINES * 128 - 127, %d4     | limite
    suba.l  %a4, %a4                    | aucun bord projeté
    moveq   #0, %d7
    move.w  #158, %d5                   | n = 1 à 159

| --- Segments : la plupart ne couvrent aucune ligne (environ 54 cycles) ---
.Lloop:
    add.l   %d3, %d2                    | curveX += curveDX
    move.w  (%a2)+, %d0
    ext.l   %d0
    add.l   %d0, %d3                    | curveDX += courbure
    cmp.w   (%a3), %d4
    bhi.s   .Lcover                     | y128 < limite : des lignes à couvrir
.Lnext:
    lea     512(%a3), %a3
    dbra    %d5, .Lloop
    bra     .Lgrass

| --- Le segment n couvre les lignes top à clip - 1 ---
.Lcover:
    | Bord proche (n - 1), s'il n'a pas été projeté au tour d'avant :
    | curveX - (curveDX - courbure).
    lea     -512(%a3), %a0
    cmpa.l  %a0, %a4
    beq.s   1f
    move.l  %d2, %d1
    sub.l   %d3, %d1
    add.l   %d0, %d1
    move.w  0(%a0, %a5.l), %d0          | road_kz du bord n - 1
    bsr     project
    move.w  %d1, %d7
1:  | Bord lointain (n)
    move.l  %d2, %d1
    move.w  0(%a3, %a5.l), %d0          | road_kz du bord n
    bsr     project                     | d1.w = far_x4
    | top = (y128 + 127) >> 7
    move.w  (%a3), %d0
    add.w   #127, %d0
    lsr.w   #7, %d0
    move.w  %d0, (%sp)
    | sombre = track_dark[segment n] (même pas que track_curve)
    move.w  -2(%a2, %a6.l), 2(%sp)
    | Δx = near_x4 - far_x4 ; le bord lointain devient le proche
    move.w  %d7, %d0
    sub.w   %d1, %d0
    move.w  %d1, %d7
    | dy = near_y128 - y128 (> 0)
    move.w  -512(%a3), %d4
    sub.w   (%a3), %d4
    cmp.w   #3, %d4
    blo.s   8f
    cmp.w   #256, %d4
    bhs.s   8f
    | Petit écart (vers l'horizon) : pente = Δx x (65536 / dy) >> 3, sans division
    add.w   %d4, %d4
    lea     road_recip, %a0
    muls    0(%a0, %d4.w), %d0
    asr.l   #3, %d0
    cmp.l   #32767, %d0
    ble.s   9f
    move.w  #32767, %d0
    bra.s   5f
9:  cmp.l   #-32767, %d0
    bge.s   5f
    move.w  #-32767, %d0
    bra.s   5f
8:  | Sinon : num = Δx x 8192, divisé par dy (divisés par 2 si dy > 32 767)
    ext.l   %d0
    swap    %d0
    clr.w   %d0
    asr.l   #3, %d0
    tst.w   %d4
    bpl.s   2f
    lsr.w   #1, %d4
    asr.l   #1, %d0
2:  tst.w   %d4
    bne.s   3f
    moveq   #0, %d0                     | dy nul : pente nulle
    bra.s   5f
3:  divs.w  %d4, %d0                    | pente, 1/256 de pixel par ligne
    bvc.s   5f
    tst.l   %d0                         | débordement : d0 inchangé, signe de num
    bmi.s   4f
    move.w  #32767, %d0
    bra.s   5f
4:  move.w  #-32767, %d0
5:  | x = (far_x4 << 14) + 2 x pente x (128 top - y128) + 0x8000 (16.16)
    move.w  (%sp), %d4
    lsl.w   #7, %d4
    sub.w   (%a3), %d4
    muls    %d0, %d4
    add.l   %d4, %d4
    move.w  %d7, %d1
    ext.l   %d1
    swap    %d1
    clr.w   %d1
    asr.l   #2, %d1
    add.l   %d1, %d4
    add.l   #0x8000, %d4
    ext.l   %d0
    asl.l   #8, %d0                     | pas par ligne, 16.16
    | Pointeurs de la ligne top, et nombre de lignes (clip - top)
    move.w  (%sp), %d1
    lea     road_shift, %a0
    adda.w  %d1, %a0
    adda.w  %d1, %a0
    lea     road_hscroll + HORIZON * 4, %a1
    adda.w  %d1, %a1
    adda.w  %d1, %a1
    adda.w  %d1, %a1
    adda.w  %d1, %a1
    sub.w   %d1, %d6
    subq.w  #1, %d6
    tst.w   2(%sp)
    bne.s   .Ldark
.Llight:                                | ligne claire : A et B sur le centre
    move.l  %d4, %d1
    swap    %d1
    move.w  %d1, (%a0)+
    add.w   #CENTER_OFS, %d1
    and.w   #0x3FF, %d1
    move.w  %d1, (%a1)+
    move.w  %d1, (%a1)+
    add.l   %d0, %d4
    dbra    %d6, .Llight
    bra.s   .Lcovered
.Ldark:                                 | ligne sombre : A transparent, B sur le centre
    move.l  %d4, %d1
    swap    %d1
    move.w  %d1, (%a0)+
    move.w  #HIDDEN, (%a1)+
    add.w   #CENTER_OFS, %d1
    and.w   #0x3FF, %d1
    move.w  %d1, (%a1)+
    add.l   %d0, %d4
    dbra    %d6, .Ldark
.Lcovered:
    move.w  (%sp), %d6                  | clip = top
    move.w  %d6, %d4
    lsl.w   #7, %d4
    sub.w   #127, %d4                   | limite = clip x 128 - 127
    movea.l %a3, %a4                    | bord projeté
    bra     .Lnext

| --- Au-delà de 160 segments : de l'herbe ---
.Lgrass:
    move.w  %d6, %d0
    subq.w  #1, %d0
    bmi.s   7f
    lea     road_shift, %a0
    lea     road_hscroll + HORIZON * 4, %a1
    move.l  #HIDDEN * 65536 + HIDDEN, %d1
6:  clr.w   (%a0)+
    move.l  %d1, (%a1)+
    dbra    %d0, 6b
7:  addq.l  #4, %sp
    movem.l (%sp)+, %d2-%d7/%a2-%a6
    rts

| Entrée : d1.l = curveX (1/256 d'unité), d0.w = kz. Sortie : d1.w = écart
| projeté en quarts de pixel, (X x kz) >> 14 borné à ±2400 ; mêmes valeurs
| que la version C. Détruit d0 et a1.
project:
    asr.l   #8, %d1                     | X, unités du monde
    movea.w %d1, %a1
    cmpa.l  %d1, %a1
    bne.s   1f                          | X ne tient pas sur 16 bits
    cmp.w   #8191, %d0
    bhi.s   5f                          | bords proches (z < 1025) : kz x 4 déborderait
    | Chemin rapide : (X x 4 kz) >> 16, mot haut du produit (|résultat| <= 16 383)
    add.w   %d0, %d0
    add.w   %d0, %d0
    muls    %d0, %d1
    swap    %d1
    cmp.w   #2400, %d1
    ble.s   6f
    move.w  #2400, %d1
    rts
6:  cmp.w   #-2400, %d1
    bge.s   7f
    move.w  #-2400, %d1
7:  rts
5:  muls    %d0, %d1                    | (X x kz) >> 14
    moveq   #14, %d0
    asr.l   %d0, %d1
    bra.s   2f
1:  asr.l   #2, %d1                     | (X / 4 x kz) >> 12
    muls    %d0, %d1
    moveq   #12, %d0
    asr.l   %d0, %d1
2:  cmp.l   #2400, %d1
    ble.s   3f
    move.w  #2400, %d1
    rts
3:  cmp.l   #-2400, %d1
    bge.s   4f
    move.w  #-2400, %d1
4:  rts

#endif
