/* La route, ligne par ligne (méthode des jeux de l'époque : pages de Lou,
   « Lou's Pseudo 3d Page »).

   Le plan B contient deux routes droites dessinées une fois pour toutes par
   tools/road.py : la claire centrée sur le pixel 256, la sombre sur 768,
   de l'herbe autour. Le plan A reste libre pour la voiture du joueur.

   Chaque ligne d'écran 96 + L a une profondeur fixe (road_zline). De bas en
   haut, pour chaque ligne : le segment vu à cette profondeur (position de
   la caméra + profondeur) donne sa courbure et sa couleur ; la courbure
   s'ajoute à la pente dx, la pente au décalage x, et la ligne défile pour
   placer le centre de sa route (claire ou sombre) en 160 + x. Ni
   projection ni division : un décalage et deux additions par ligne.

   Le poids de la courbure dépend de la ligne. Pour un virage de courbure c
   constante, la projection exacte (celle de F1 Exhaust Note 32) place le
   centre en x(L) = c x F(L), F(L) = 20 480 / (L + 0,5) (16.16) ; et pour
   un virage qui commence à une ligne L0, la même dérivée seconde à partir
   de L0, avec une pente nulle en L0. La pente reçoit donc, à chaque ligne,
   c x (F(L - 1) - 2 F(L) + F(L + 1)) : approché par (c << 13) >> e, e
   choisi par tools/road.py (road_wshift) pour que la pente cumulée suive
   la cible. */
#include "road.h"

u16 road_hscroll[224 * 2];
s16 road_shift[ROAD_LINES];

#define LIGHT (160 - 256)       /* défilement qui centre la route claire en 160 */
#define DARK (160 - 768)        /* la route sombre */
#define GRASS (160 - 512)       /* entre les deux routes : de l'herbe */


static const u16 palette[6] = {
    0x0EA6, /* 0 : ciel (couleur de fond) */
    0x02A2, /* 1 : herbe */
    0x0888, /* 2 : bitume */
    0x0666, /* 3 : bitume sombre */
    0x0EEE, /* 4 : blanc */
    0x000E, /* 5 : rouge */
};

void road_init(void)
{
    u16 i;
    const u32 *t = road_tiles;
    VDP_CTRL32 = VDP_VRAM_WRITE(road_first_tile * 32);
    for (i = road_tile_count * 8; i; i--) {
        VDP_DATA32 = *t++;
    }
    VDP_CTRL32 = VDP_VRAM_WRITE(VRAM_PLANE_B + (ROAD_HORIZON / 8) * 256);
    for (i = 0; i < 16 * 128; i++) {
        VDP_DATA = road_plane_b[i];
    }
    VDP_CTRL32 = VDP_CRAM_WRITE(0);
    for (i = 0; i < 6; i++) {
        VDP_DATA = palette[i];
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

#ifndef ROAD_ASM
#define ROAD_ASM 0
#endif

#if !ROAD_ASM
/* Version C de road_update : la description du calcul. Avec ROAD_ASM = 1
   (défaut du Makefile), c'est src/road_asm.S, le même calcul en
   assembleur, qui est assemblé. */
/* Courbure à la profondeur p (unités, depuis le début du segment de la
   caméra), interpolée entre le segment vu et le suivant : elle varie sans
   à-coup quand la caméra avance. */
static inline __attribute__((always_inline)) s16 curve_at(const s16 *c, u16 f)
{
    return (s16)(c[0] + (muls16((s16)(c[1] - c[0]), (s16)f) >> 8));
}

void road_update(const RoadPos *p)
{
    const s16 *curve = track_curve + p->segment;
    const u16 *dark = track_dark + p->segment;
    const u16 *z = road_zline + ROAD_LINES;
    const s16 *mx = road_shmax + ROAD_LINES;
    u16 *h = road_hscroll + (ROAD_HORIZON + ROAD_LINES) * 2 + 1;   /* mot du plan B */
    s16 *rs = road_shift + ROAD_LINES;
    u16 next = ROAD_SEGMENT - p->frac;  /* profondeur du début du segment suivant */
    const u16 *e = road_wshift + ROAD_LINES;
    /* Sous l'écran, la courbure entre la caméra et la ligne du bas (prise à
       mi-chemin, interpolée) : x = c x F(128), dx = c x (F(128) - F(129))
       (voir plus haut), arrondis. */
    const u16 pc = p->frac + (road_zline[ROAD_LINES - 1] >> 1);
    const s16 c0 = curve_at(curve + (pc >> 8), pc & 255);
    s32 x = 0x8000L + ((s32)c0 << 7) + ((s32)c0 << 5);    /* 16.16 */
    s32 dx = (s32)c0 + (c0 >> 2);
    s32 cs = (s32)*curve << 13;
    s16 ofs = *dark ? DARK : LIGHT;
    s16 n;
    for (n = ROAD_LINES - ROAD_LMIN; n; n--) {
        const u16 zl = *--z;
        s16 sh, m;
        if (zl >= next) {
            /* La ligne voit un segment plus loin : sa courbure et sa couleur. */
            do {
                next += ROAD_SEGMENT;
                curve++;
                dark++;
            } while (zl >= next);
            cs = (s32)*curve << 13;
            ofs = *dark ? DARK : LIGHT;
        }
        if (n <= ROAD_INTERP - ROAD_LMIN) {
            /* Lignes du haut (L < ROAD_INTERP) : un pixel y vaut beaucoup de
               courbure ; elle est interpolée dans le segment. */
            cs = (s32)curve_at(curve, (u16)(ROAD_SEGMENT - next + zl)) << 13;
        }
        dx += cs >> *--e;
        x += dx;
        sh = (s16)(x >> 16);
        m = *--mx;
        if (sh > m) {
            sh = m;
        } else if (sh < -m) {
            sh = -m;
        }
        *--rs = sh;
        h -= 2;
        *h = (u16)(ofs + sh);   /* le VDP n'utilise que les 10 bits du bas */
    }
    /* Au-delà de 160 segments : de l'herbe. */
    for (n = ROAD_LMIN; n; n--) {
        *--rs = 0;
        h -= 2;
        *h = (u16)GRASS & 0x3FF;
    }
}
#endif
