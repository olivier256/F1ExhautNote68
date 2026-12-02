/* ROM minimale : valide la chaîne compilateur -> ROM -> BlastEm instrumenté.
   Un fond bleu, quatre sprites de 16 x 16 qui rebondissent ; la table des
   sprites est préparée en RAM et transférée par DMA à chaque VBlank. Les
   marqueurs encadrent le travail de chaque image. */
#include "md.h"

#define NB_SPRITES 4

static volatile u16 vblank_count;
static u16 sat[NB_SPRITES * 4]; /* copie RAM de la table des sprites */
static s16 pos_x[NB_SPRITES], pos_y[NB_SPRITES];
static s16 vit_x[NB_SPRITES], vit_y[NB_SPRITES];

void vint(void)
{
    vblank_count++;
}

static void vdp_init(void)
{
    VDP_REG(0, 0x04);   /* pas d'interruption horizontale */
    VDP_REG(1, 0x34);   /* mode 5, DMA permis, VBlank activée, affichage coupé */
    VDP_REG(2, VRAM_PLANE_A >> 10);
    VDP_REG(3, VRAM_WINDOW >> 10);
    VDP_REG(4, VRAM_PLANE_B >> 13);
    VDP_REG(5, VRAM_SAT >> 9);
    VDP_REG(7, 0x00);   /* fond : palette 0, couleur 0 */
    VDP_REG(10, 0xFF);
    VDP_REG(11, 0x00);  /* défilement plein écran */
    VDP_REG(12, 0x81);  /* H40, pas d'ombre ni de lumière */
    VDP_REG(13, VRAM_HSCROLL >> 10);
    VDP_REG(15, 0x02);  /* incrément automatique de 2 */
    VDP_REG(16, 0x01);  /* plans de 64 x 32 cellules */
    VDP_REG(17, 0x00);
    VDP_REG(18, 0x00);
}

static void vram_clear(void)
{
    u16 i;
    VDP_CTRL32 = VDP_VRAM_WRITE(0);
    for (i = 0; i < 0x8000; i++) {
        VDP_DATA = 0;
    }
}

static void palette_init(void)
{
    /* Format CRAM : 0000 BBB0 GGG0 RRR0. */
    static const u16 pal[4] = { 0x0620, 0x0EEE, 0x00EE, 0x000E };
    u16 i;
    VDP_CTRL32 = VDP_CRAM_WRITE(0);
    for (i = 0; i < 4; i++) {
        VDP_DATA = pal[i];
    }
}

static void tiles_init(void)
{
    /* Tiles 1 à 4 : un carré 16 x 16 (jaune, bordure rouge), colonnes d'abord. */
    u16 t, row;
    VDP_CTRL32 = VDP_VRAM_WRITE(32);
    for (t = 0; t < 4; t++) {
        for (row = 0; row < 8; row++) {
            u16 haut = (t == 0 || t == 2) && row == 0;
            u16 bas = (t == 1 || t == 3) && row == 7;
            u32 ligne;
            if (haut || bas) {
                ligne = 0x33333333UL;
            } else {
                ligne = 0x22222222UL;
                if (t < 2) ligne = (ligne & 0x0FFFFFFFUL) | 0x30000000UL;
                else ligne = (ligne & 0xFFFFFFF0UL) | 0x00000003UL;
            }
            VDP_DATA32 = ligne;
        }
    }
}

static void sat_build(void)
{
    u16 i;
    for (i = 0; i < NB_SPRITES; i++) {
        u16 *e = sat + i * 4;
        e[0] = (u16)(pos_y[i] + 128);
        e[1] = (u16)((0x5 << 8) | (i + 1 < NB_SPRITES ? i + 1 : 0)); /* 2 x 2 cellules, lien */
        e[2] = 1;                                                     /* tile 1, palette 0 */
        e[3] = (u16)(pos_x[i] + 128);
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

static void move_sprites(void)
{
    u16 i;
    for (i = 0; i < NB_SPRITES; i++) {
        pos_x[i] += vit_x[i];
        pos_y[i] += vit_y[i];
        if (pos_x[i] < 0 || pos_x[i] > 320 - 16) vit_x[i] = -vit_x[i];
        if (pos_y[i] < 0 || pos_y[i] > 224 - 16) vit_y[i] = -vit_y[i];
    }
}

int main(void)
{
    u16 i, last;
    vdp_init();
    vram_clear();
    palette_init();
    tiles_init();
    for (i = 0; i < NB_SPRITES; i++) {
        pos_x[i] = (s16)(40 + i * 60);
        pos_y[i] = (s16)(30 + i * 40);
        vit_x[i] = (s16)(1 + i);
        vit_y[i] = (s16)(2 - i);
        if (!vit_y[i]) vit_y[i] = 1;
    }
    sat_build();
    VDP_REG(1, 0x74);                   /* affichage activé */
    __asm__ volatile("move.w #0x2500, %%sr" ::: "cc"); /* VBlank (niveau 6) permise */

    last = vblank_count;
    for (;;) {
        while (vblank_count == last) {
        }
        last = vblank_count;
        MD_MARK(1);                     /* début du travail de l'image */
        dma_to_vram(sat, VRAM_SAT, NB_SPRITES * 4);
        move_sprites();
        sat_build();
        MD_MARK(2);                     /* fin du travail de l'image */
    }
}
