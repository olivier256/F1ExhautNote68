/* Accès au matériel Mega Drive : VDP, marqueurs de mesure. Types 16 bits
   par défaut : le 68000 calcule en 16 bits deux fois plus vite qu'en 32. */
#ifndef MD_H
#define MD_H

typedef unsigned char u8;
typedef signed char s8;
typedef unsigned short u16;
typedef signed short s16;
typedef unsigned long u32;
typedef signed long s32;

#define VDP_DATA (*(volatile u16 *)0xC00000)
#define VDP_DATA32 (*(volatile u32 *)0xC00000)
#define VDP_CTRL (*(volatile u16 *)0xC00004)
#define VDP_CTRL32 (*(volatile u32 *)0xC00004)

/* Multiplications 16 x 16 -> 32 bits, en une instruction (muls.w, mulu.w :
   38 à 70 cycles). Écrites à la main : GCC ne reconnaît pas toujours un
   produit 16 bits, et appellerait alors __mulsi3 (absent : l'édition de
   liens échoue). */
static inline s32 muls16(s16 a, s16 b)
{
    s32 r = a;
    __asm__("muls.w %1, %0" : "+d"(r) : "dmi"(b) : "cc");
    return r;
}

static inline u32 mulu16(u16 a, u16 b)
{
    u32 r = a;
    __asm__("mulu.w %1, %0" : "+d"(r) : "dmi"(b) : "cc");
    return r;
}

/* Division 32 / 16 -> quotient 16 bits signé, en une instruction (divs.w,
   jusqu'à 158 cycles). Le quotient doit tenir sur 16 bits : à vérifier
   avant l'appel. */
static inline s16 divs16(s32 a, s16 b)
{
    s32 r = a;
    __asm__("divs.w %1, %0" : "+d"(r) : "dmi"(b) : "cc");
    return (s16)r;
}

/* Division 32 / 16 saturée : si le quotient ne tient pas sur 16 bits
   (indicateur V de divs.w), +32767 ou -32767 selon le signe de a. b > 0. */
static inline s16 divs16_sat(s32 a, s16 b)
{
    s32 r = a;
    __asm__("divs.w %2, %0\n\t"
            "bvc.s 1f\n\t"
            "move.w #32767, %0\n\t"
            "tst.l %1\n\t"
            "bpl.s 1f\n\t"
            "neg.w %0\n"
            "1:"
            : "+d"(r) : "d"(a), "dmi"(b) : "cc");
    return (s16)r;
}

/* Registre VDP n (0 à 23). */
#define VDP_REG(n, v) (VDP_CTRL = (u16)(0x8000 | ((n) << 8) | ((v) & 0xFF)))

/* Commandes d'adresse (Genesis Technical Overview, §G). */
#define VDP_VRAM_WRITE(a) (0x40000000UL | (((u32)(a) & 0x3FFF) << 16) | ((u32)(a) >> 14))
#define VDP_CRAM_WRITE(a) (0xC0000000UL | ((u32)(a) << 16))
#define VDP_VSRAM_WRITE(a) (0x40000010UL | ((u32)(a) << 16))
#define VDP_DMA_FLAG 0x80UL

/* Carte de la VRAM (mode H40, comme l'exemple 2 du manuel). */
#define VRAM_SAT 0xA800   /* table des sprites, 640 octets */
#define VRAM_HSCROLL 0xAC00
#define VRAM_WINDOW 0xB000
#define VRAM_PLANE_A 0xC000
#define VRAM_PLANE_B 0xE000

/* Marqueur de mesure : BlastEm instrumenté (BLASTEM_MD_LOG) note l'image, la
   ligne et le cycle 68000 de chaque écriture. Sans effet sur une console :
   $A13000 est la zone /TIME de la cartouche, sans circuit ici. */
#define MD_MARK(v) (*(volatile u16 *)0xA13000 = (u16)(v))

#endif
