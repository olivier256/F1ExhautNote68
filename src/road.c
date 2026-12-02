/* La route.

   Le plan B (128 x 32 cellules) contient deux routes droites et centrées,
   dessinées une fois pour toutes par tools/road.py : la version claire en
   pixels 0 à 511, la sombre en 512 à 1023. Chaque ligne d'écran sous
   l'horizon montre la route à une distance fixe. À chaque image, le moteur
   choisit pour chaque ligne la version (bande claire ou sombre du segment
   vu) et le décalage horizontal (virages).

   Virages (modèle de F1 Exhaust Note 32) : on suit les segments devant la
   caméra ; la pente latérale de la route cumule la courbure de chaque
   segment, et l'écart latéral cumule la pente. L'écart du début de chaque
   segment est projeté sur sa ligne d'écran (écart x hauteur au-dessus de
   l'horizon / 640) ; entre deux débuts de segment, les lignes sont
   interpolées linéairement. Devant la caméra, la route reste droite ; elle
   tourne en s'éloignant.
   Par segment : deux multiplications 16 x 16 ; par ligne : une addition.
   Aucune division. */
#include "road.h"

u16 road_hscroll[224 * 2];
s16 road_shift[ROAD_LINES];

#define ROAD_CENTER 256   /* centre de la route dans chaque version */
#define DARK_OFFSET 512   /* la version sombre, 512 pixels plus loin */
#define SHIFT_MAX 200     /* au-delà, on verrait la route voisine du plan */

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
        VDP_DATA = road_plane[i];
    }
    VDP_CTRL32 = VDP_CRAM_WRITE(0);
    for (i = 0; i < 6; i++) {
        VDP_DATA = palette[i];
    }
    for (i = 0; i < 224 * 2; i++) {
        road_hscroll[i] = 0;
    }
}

void road_advance(RoadPos *p, u16 speed4)
{
    p->frac += speed4;
    while (p->frac >= 64) {
        p->frac -= 64;
        if (++p->segment == track_count) {
            p->segment = 0;
        }
    }
}

#define SEGMENTS_AHEAD 47      /* segments projetés (table road_v16 : 48 segments) */
#define S16_MAX (SHIFT_MAX * 16)

/* Remplit les lignes L = from à to + 1 (from > to), de s16 en ajoutant
   slope (1/16 de pixel par ligne), dans la version base. */
static inline __attribute__((always_inline)) s16 fill(s16 from, s16 to, s16 s16v, s16 slope, u16 base)
{
    u16 *h = road_hscroll + (ROAD_HORIZON + from) * 2 + 1;
    s16 *rs = road_shift + from;
    s16 i;
    /* Pas de bornage par ligne : les deux extrémités sont bornées à
       SHIFT_MAX, et l'interpolation reste entre elles, à l'arrondi de la
       pente près (quelques pixels, loin de la route voisine du plan). */
    for (i = from - to; i; i--) {
        s16 sh = s16v >> 4;
        *rs-- = sh;
        *h = (base + (u16)sh) & 0x3FF;
        h -= 2;
        s16v += slope;
    }
    return s16v;
}

static u16 version(s16 e)
{
    return (u16)(160 - ROAD_CENTER - ((e & 1) ? DARK_OFFSET : 0));
}

void road_update(const RoadPos *p)
{
    const s16 *end = track_seg + track_count;
    const s16 *t = track_seg + p->segment;
    const u16 g = 64 - p->frac;     /* reste du segment de la caméra, en quarts d'unité */
    s16 e = *t, c = e >> 1;
    s16 lcur = ROAD_LINES - 1;      /* prochaine ligne à remplir */
    s16 scur = 0;                   /* son décalage, 1/16 de pixel */
    s16 slope = 0;
    s32 x, dx;
    u16 k, d4 = g;
    /* Fin du segment de la caméra : la route y a dévié de c x g² / 2 et
       pris la pente c x g (g en segments ; écart en 1/16 d'unité). */
    dx = (s16)(muls16(c, (s16)g) >> 6);                 /* c x g/64 */
    x = muls16((s16)dx, (s16)g) >> 7;                   /* c x (g/64)² / 2 */
    for (k = 0; k < SEGMENTS_AHEAD; k++) {
        /* Début du segment k + 1 de la caméra : sa ligne. On ne le projette
           que s'il tombe sur une nouvelle ligne (vers l'horizon, plusieurs
           segments partagent une ligne). */
        s16 lb = (s16)(road_v16[d4] >> 4);
        /* Les débuts de segment sous l'écran (ligne bornée à 127) donnent le
           décalage de départ de la ligne du bas : on les projette aussi. */
        if (lb < lcur || lcur == ROAD_LINES - 1) {
            s32 xw = x >> 4;
            s32 proj;
            s16 sb;
            if (xw > 32767) xw = 32767; else if (xw < -32767) xw = -32767;
            proj = muls16((s16)xw, (s16)road_kl[lb]) >> 8;
            sb = proj > S16_MAX ? S16_MAX : (proj < -S16_MAX ? -S16_MAX : (s16)proj);
            if (lb < lcur) {
                slope = (s16)(muls16(sb - scur, road_recip[lcur - lb]) >> 15);
                fill(lcur, lb, scur, slope, version(e));
                lcur = lb;
            }
            scur = sb;
        }
        /* Segment suivant. */
        if (++t == end) {
            t = track_seg;
        }
        e = *t;
        c = e >> 1;
        x += dx + (c >> 1);
        dx += c;
        d4 += 64;
    }
    /* Au-delà des segments projetés, jusqu'à l'horizon (quelques lignes) :
       de l'herbe seule. Le défilement montre le plan autour du pixel 512,
       entre les deux routes (étroites si près de l'horizon). Un décor sur
       le plan A couvrira cette bande. */
    fill(lcur, -1, 0, 0, (u16)(160 - 2 * ROAD_CENTER));
}
