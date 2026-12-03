/* La route, vue d'une caméra basse, calculée ligne par ligne (méthode des
   jeux de l'époque : pages de Lou, « Lou's Pseudo 3d Page »).

   Le plan A est une pile de lignes de route dessinées par tools/road.py :
   pour chaque ligne d'écran 120 + L, une rangée claire (120 + L) et une
   sombre (L), à la largeur de la route à cette ligne. À chaque ligne, une
   interruption (src/crt0.s) écrit le défilement vertical qui montre la
   bonne rangée ; le défilement horizontal place la route. Au-dessus de
   l'horizon, la fenêtre (le ciel) recouvre tout. Le plan B : la voiture
   du joueur (car_update).

   Chaque ligne a une profondeur fixe (road_zline). De bas en haut, pour
   chaque ligne : le segment vu à cette profondeur donne sa courbure et sa
   couleur ; la courbure s'ajoute à la pente dx, la pente au décalage x :
   le centre de la route est en X = 160 + x. Ni projection ni division : un
   décalage et deux additions par ligne.

   Le poids de la courbure dépend de la ligne. Pour un virage de courbure c
   constante, la projection exacte (celle de F1 Exhaust Note 32) place le
   centre en x(L) = c x F(L), F(L) = K / (L + 0,5) (16.16, K selon la
   caméra : tools/road.py) ; et pour un virage qui commence à une ligne L0,
   la même dérivée seconde à partir de L0, avec une pente nulle en L0. La
   pente reçoit donc, à chaque ligne, c x (F(L - 1) - 2 F(L) + F(L + 1)) :
   approché par (c << 13) >> e, e choisi par tools/road.py (road_wshift)
   pour que la pente cumulée suive la cible. Dans les lignes du haut, la
   courbure est interpolée entre le segment vu et le suivant (sinon la
   route saute d'une image à l'autre).

   Placement (rangées : bord gauche en ROAD_PL, droit en road_pr ; une
   route plus large que l'écran y est resserrée, tools/road.py) : si le bord
   gauche X - w est à l'écran ou à droite, on cale la rangée sur lui ; sinon
   si le bord droit X + w l'est (ou à gauche), sur lui ; sinon l'écran n'est
   que du bitume (road_km). */
#include "road.h"

u16 road_hscroll[224 * 2];
s16 road_shift[ROAD_LINES];
static u16 vs_buffer[2][ROAD_VS_ENTRIES * 2];
u16 *road_vs_ready = vs_buffer[0];

static const u16 palette[8] = {
    0x0EA6, /* 0 : ciel (couleur de fond) */
    0x02A2, /* 1 : herbe */
    0x0888, /* 2 : bitume */
    0x0666, /* 3 : bitume sombre */
    0x0EEE, /* 4 : blanc */
    0x000E, /* 5 : rouge */
    0x0EA6, /* 6 : ciel opaque (fenêtre) */
    0x0E0E, /* 7 : magenta (sprite de test de make check) */
};

#define SKY_TILE 1              /* tile 1 : couleur 6 partout */

void road_init(void)
{
    u16 i;
    const u32 *t = road_tiles;
    VDP_CTRL32 = VDP_VRAM_WRITE(road_first_tile * 32);
    for (i = road_tile_count * 8; i; i--) {
        VDP_DATA32 = *t++;
    }
    VDP_CTRL32 = VDP_VRAM_WRITE(SKY_TILE * 32);
    for (i = 0; i < 8; i++) {
        VDP_DATA32 = 0x66666666UL;
    }
    VDP_CTRL32 = VDP_VRAM_WRITE(VRAM_PLANE_A);
    for (i = 0; i < 32 * 128; i++) {
        VDP_DATA = road_plane[i];         /* la route : plan A */
    }
    /* Fenêtre (64 cellules de large en H40) : le ciel, lignes 0 à 119. */
    VDP_CTRL32 = VDP_VRAM_WRITE(VRAM_WINDOW);
    for (i = 0; i < (ROAD_HORIZON / 8) * 64; i++) {
        VDP_DATA = SKY_TILE;
    }
    /* Plan B : la voiture (tout en priorité basse ; main.c montre l'image) */
    t = car_tiles;
    VDP_CTRL32 = VDP_VRAM_WRITE(car_first_tile * 32);
    for (i = car_tile_count * 8; i; i--) {
        VDP_DATA32 = *t++;
    }
    VDP_CTRL32 = VDP_VRAM_WRITE(VRAM_PLANE_B);
    for (i = 0; i < 32 * 128; i++) {
        VDP_DATA = car_plane[i];
    }
    VDP_CTRL32 = VDP_CRAM_WRITE(0);
    for (i = 0; i < 8; i++) {
        VDP_DATA = palette[i];
    }
    VDP_CTRL32 = VDP_CRAM_WRITE(2 * 32);
    for (i = 0; i < 16; i++) {
        VDP_DATA = car_palette[i];
    }
    for (i = 0; i < 224 * 2; i++) {
        road_hscroll[i] = 0;
    }
}

void road_advance(RoadPos *p, u16 speed)
{
    p->frac += speed;
    while (p->frac >= ROAD_SEGMENT) {
        p->frac -= ROAD_SEGMENT;
        if (++p->segment == track_count) {
            p->segment = 0;
        }
    }
}

/* Défilements verticaux : road_lines remplit un tampon pendant que
   l'autre s'affiche. */
void road_update(const RoadPos *p)
{
    static u8 back;
    u16 *vs = vs_buffer[back];
    vs[0] = 0;                  /* interruption de la ligne 59 (plan B : car_update) */
    road_lines(p, vs + 2);      /* ligne L : entrée 1 + L */
    road_vs_ready = vs;
    back ^= 1;
}

/* Images de la voiture dans le plan B : case 0 droite, 1 à 4 vers la
   gauche, 5 à 8 vers la droite ; 4 par bande de 72 lignes, collées
   (tools/car.py). main.c passe l'image choisie en priorité haute. */
u16 car_slot;

void car_update(const RoadPos *p)
{
    static u16 shown[2] = { 0xFFFF, 0xFFFF }, hs_slot = 0xFFFF;   /* par tampon */
    const u16 b = road_vs_ready == vs_buffer[1];
    s16 k = track_curve[p->segment + CAR_LOOKAHEAD] / CAR_STEER_DIV;
    u16 slot, i;
    if (k > 4) {
        k = 4;
    } else if (k < -4) {
        k = -4;
    }
    slot = k > 0 ? (u16)(k + 4) : (u16)-k;
    car_slot = slot;
    if (slot != hs_slot) {
        /* Défilement horizontal du plan B (road_lines n'y touche pas) :
           l'image (256 pixels) centrée. */
        const u16 hs = (u16)(32 - 256 * (s16)(slot % CAR_PER_BAND)) & 0x3FF;
        u16 *h = road_hscroll + ROAD_HORIZON * 2 + 1;
        for (i = ROAD_HORIZON; i < 224; i++) {
            *h = hs;
            h += 2;
        }
        hs_slot = slot;
    }
    if (slot != shown[b]) {
        /* Défilement vertical du plan B dans ce tampon, le même sur tout
           l'écran (vint le pose pour les lignes 0 à 59, l'entrée 0 pour
           60 à 119) : la bande de l'image tombe en bas, et ses tiles en
           priorité haute n'apparaissent nulle part ailleurs (le plan fait
           256 lignes, l'écran 224). */
        const u16 vb = (u16)(72 * (slot / CAR_PER_BAND) - CAR_TOP) & 0x3FF;
        u16 *v = road_vs_ready + 1;             /* entrée 0, plan B */
        for (i = ROAD_HORIZON - 1; i < 224; i++) {
            *v = vb;
            v += 2;
        }
        shown[b] = slot;
    }
}

#ifndef ROAD_ASM
#define ROAD_ASM 0
#endif

#if !ROAD_ASM
/* Version C de road_lines : la description du calcul. Avec ROAD_ASM = 1
   (défaut du Makefile), c'est src/road_asm.S, le même calcul en
   assembleur, qui est assemblé. */

/* Courbure à la profondeur f dans le segment c, interpolée avec le suivant :
   elle varie sans à-coup quand la caméra avance. */
static inline __attribute__((always_inline)) s16 curve_at(const s16 *c, u16 f)
{
    return (s16)(c[0] + (muls16((s16)(c[1] - c[0]), (s16)f) >> 8));
}

void road_lines(const RoadPos *p, u16 *vs)
{
    const s16 *curve = track_curve + p->segment;
    const u16 *dark = track_dark + p->segment;
    const u16 *z = road_zline + ROAD_LINES;
    const s16 *hw = road_geom + ROAD_LINES;             /* demi-largeur */
    const s16 *pr = hw + ROAD_LINES;                     /* bord droit */
    const s16 *km = pr + ROAD_LINES;                     /* tout bitume */
    const u16 *e = (const u16 *)km + ROAD_LINES;         /* poids */
    u16 *h = road_hscroll + (ROAD_HORIZON + ROAD_LINES) * 2;   /* mot du plan A */
    s16 *rs = road_shift + ROAD_LINES;
    u16 next = ROAD_SEGMENT - p->frac;  /* profondeur du début du segment suivant */
    /* Sous l'écran, la courbure entre la caméra et la ligne du bas (prise à
       mi-chemin, interpolée) : x = c x F(LINES), dx = c x (F(LINES) -
       F(LINES + 1)), arrondis. */
    const u16 pc = p->frac + (road_zline[ROAD_LINES - 1] >> 1);
    const s16 c0 = curve_at(curve + (pc >> 8), pc & 255);
    s32 x = 0x8000L + muls16(c0, ROAD_CX0);                /* 16.16 */
    s32 dx = muls16(c0, ROAD_CDX0) >> 8;
    s32 cs = (s32)*curve << 13;
    u16 vd = *dark ? ROAD_VS_DARK : 0;
    s16 n;
    vs += ROAD_LINES * 2;       /* au-delà du mot du plan A de la ligne 103 */
    for (n = ROAD_LINES - ROAD_LMIN; n; n--) {
        const u16 zl = *--z;
        s16 sh, X, w, a, hs;
        if (zl >= next) {
            /* La ligne voit un segment plus loin : sa courbure et sa couleur. */
            do {
                next += ROAD_SEGMENT;
                curve++;
                dark++;
            } while (zl >= next);
            cs = (s32)*curve << 13;
            vd = *dark ? ROAD_VS_DARK : 0;
        }
        if (n <= ROAD_INTERP - ROAD_LMIN) {
            cs = (s32)curve_at(curve, (u16)(ROAD_SEGMENT - next + zl)) << 13;
        }
        dx += cs >> *--e;
        x += dx;
        sh = (s16)(x >> 16);
        *--rs = sh;
        X = 160 + sh;
        w = *--hw;
        --pr;
        --km;
        a = X - w;                      /* bord gauche à l'écran */
        if (a >= 0) {
            if (a > 320) {
                a = 320;
            }
            hs = a - ROAD_PL;
        } else {
            a = X + w;                  /* bord droit */
            if (a <= 320) {
                if (a < 0) {
                    a = 0;
                }
                hs = a - *pr;
            } else {
                hs = *km;
            }
        }
        h -= 2;
        *h = (u16)hs;           /* le VDP n'utilise que les 10 bits du bas */
        vs -= 2;
        *vs = vd;
    }
    /* Au-delà de 160 segments : de l'herbe. */
    for (n = ROAD_LMIN; n; n--) {
        *--rs = 0;
        h -= 2;
        *h = 0;
        vs -= 2;
        *vs = ROAD_VS_GRASS(n - 1);
    }
}
#endif
