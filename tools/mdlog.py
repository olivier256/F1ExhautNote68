#!/usr/bin/env python3
"""Résumé du journal de BlastEm instrumenté (BLASTEM_MD_LOG).

Marqueurs : la ROM écrit 1 au début du travail d'une image et 2 à la fin ;
le temps 68000 entre les deux est le travail de l'image. Une image NTSC dure
environ 127 840 cycles 68000 (262 lignes x 3420 / 7)."""
import re
import sys

CYCLES_IMAGE = 262 * 3420 / 7

marks, frames = [], []
for line in open(sys.argv[1]):
    kv = dict(re.findall(r"(\w+)=(\S+)", line))
    if line.startswith("MARK"):
        marks.append((int(kv["f"]), int(kv["v"]), int(kv["c"]), int(kv["val"], 16)))
    elif line.startswith("FRAME"):
        frames.append({k: int(v) for k, v in kv.items()})

travail, debut = [], None
for f, v, c, val in marks:
    if val == 1:
        debut = (f, v, c)
    elif val == 2 and debut:
        travail.append((debut[0], debut[1], v, c - debut[2]))
        debut = None

print("images : %d, marqueurs : %d" % (len(frames), len(marks)))
if travail:
    cyc = [t[3] for t in travail]
    print("travail 68000 par image : moyenne %.0f cycles, max %d (%.1f %% d'une image), min %d"
          % (sum(cyc) / len(cyc), max(cyc), 100 * max(cyc) / CYCLES_IMAGE, min(cyc)))
    f, v0, v1, c = travail[-1]
    print("dernière image : lignes %d -> %d, %d cycles" % (v0, v1, c))
if frames:
    def pire(k):
        return max(fr[k] for fr in frames)
    print("DMA par image (max) : VRAM %d, CRAM %d, VSRAM %d, remplissage %d, copie %d ; pendant l'affichage %d octets"
          % (pire("dma_vram"), pire("dma_cram"), pire("dma_vsram"), pire("dma_fill"), pire("dma_copy"), pire("dma_active")))
    print("sprites (max) : %d listés, %d par ligne, %d points par ligne ; lignes en surnombre : %d (sprites), %d (points)"
          % (pire("sprites"), pire("spr_max"), pire("pix_max"), pire("spr_over_lines"), pire("pix_over_lines")))
