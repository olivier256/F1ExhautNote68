/* F1 Exhaust Note 68 : la route et ses palmiers, parcourus à vitesse fixe.
   Chaque image : au VBlank, transfert par DMA de la table de défilement
   et de la table des sprites calculées à l'image précédente, puis calcul
   des suivantes. Les
   marqueurs encadrent le travail de l'image. */
#include "md.h"
#include "road.h"
#include "props.h"

/* PROPS=0 (make) : la route seule, pour la comparer au rendu de référence. */
#ifndef WITH_PROPS
#define WITH_PROPS 1
#endif

/* Marqueurs de position (bits 15-12 : genre, bits 11-0 : valeur). */
#define MARK_SEGMENT 0x4000
#define MARK_FRAC 0x5000

static volatile u16 vblank_count;
u16 *volatile hint_ptr;         /* lu et avancé par hint (src/crt0.s) */

/* Première interruption horizontale à la ligne HINT_FIRST ; elle met le
   compteur à 0 (une interruption par ligne), mais le VDP l'a déjà rechargé :
   la suivante tombe à la ligne 2 x HINT_FIRST + 1 = 119, juste avant la
   route, puis une à chaque ligne. */
#define HINT_FIRST ((ROAD_HORIZON - 2) / 2)

void vint(void)
{
    vblank_count++;
    VDP_REG(10, HINT_FIRST);
    /* Défilements verticaux de l'image qui commence : ceux calculés par le
       dernier road_update, lus par l'interruption de chaque ligne. */
    hint_ptr = road_vs_ready;
    VDP_CTRL32 = 0x40000010UL;          /* VSRAM 0 : plans A et B */
    VDP_DATA32 = 0;
}

static void vdp_init(void)
{
    VDP_REG(0, 0x14);   /* interruption horizontale (défilement vertical de la route) */
    VDP_REG(1, 0x34);   /* mode 5, DMA permis, VBlank activée, affichage coupé */
    VDP_REG(2, VRAM_PLANE_A >> 10);
    VDP_REG(3, VRAM_WINDOW >> 10);
    VDP_REG(4, VRAM_PLANE_B >> 13);
    VDP_REG(5, VRAM_SAT >> 9);
    VDP_REG(7, 0x00);   /* fond : palette 0, couleur 0 (le ciel) */
    VDP_REG(10, HINT_FIRST);
    VDP_REG(11, 0x03);  /* défilement H ligne par ligne, V plein écran */
    VDP_REG(12, 0x81);  /* H40, pas d'ombre ni de lumière */
    VDP_REG(13, VRAM_HSCROLL >> 10);
    VDP_REG(15, 0x02);  /* incrément automatique de 2 */
    VDP_REG(16, 0x03);  /* plans de 128 x 32 cellules */
    VDP_REG(17, 0x00);
    VDP_REG(18, ROAD_HORIZON / 8);  /* fenêtre : les 15 premières rangées (le ciel) */
}

static void vram_clear(void)
{
    u16 i;
    VDP_CTRL32 = VDP_VRAM_WRITE(0);
    for (i = 0; i < 0x8000; i++) {
        VDP_DATA = 0;
    }
}

/* DMA 68000 -> VRAM ; source en RAM, longueur en mots. */
static void dma_to_vram(const void *src, u16 dst, u16 words)
{
    u32 s = (u32)src >> 1;
    VDP_REG(19, words);
    VDP_REG(20, words >> 8);
    VDP_REG(21, s);
    VDP_REG(22, s >> 8);
    VDP_REG(23, (s >> 16) & 0x7F);
    VDP_CTRL32 = VDP_VRAM_WRITE(dst) | VDP_DMA_FLAG;
}

int main(void)
{
    RoadPos pos = { 0, 0 };
    u16 last;
    vdp_init();
    vram_clear();
    road_init();
    props_init(car_first_tile + car_tile_count);
    road_update(&pos);
    car_update(&pos);
#if WITH_PROPS
    props_update(&pos);
#endif
    VDP_REG(1, 0x74);                   /* affichage activé */
    __asm__ volatile("move.w #0x2300, %%sr" ::: "cc"); /* VBlank (6) et ligne (4) permises */

    /* Une VBlank peut être en attente depuis l'initialisation : on la
       laisse passer, pour que la boucle démarre sur une vraie VBlank. */
    last = vblank_count;
    while (vblank_count == last) {
    }
    last = vblank_count;
    for (;;) {
        while (vblank_count == last) {
        }
        last = vblank_count;
        MD_MARK(1);                     /* début du travail de l'image */
        dma_to_vram(road_hscroll, VRAM_HSCROLL, 224 * 2);
#if WITH_PROPS
        dma_to_vram(sprite_table, VRAM_SAT, sprite_count * 4);
#endif
        road_advance(&pos, 48);
        /* Position de la table calculée ci-dessous, pour tools/roadcheck.py. */
        MD_MARK(MARK_SEGMENT | pos.segment);
        MD_MARK(MARK_FRAC | pos.frac);
        road_update(&pos);
        car_update(&pos);
#if WITH_PROPS
        props_update(&pos);
#endif
        MD_MARK(2);                     /* fin du travail de l'image */
    }
}
