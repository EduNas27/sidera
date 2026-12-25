#!/usr/bin/env python3
"""Monta uma folha com as fotos das telas: fotos.py saida.png foto1.png foto2.png …"""
import sys
from PIL import Image
im = [Image.open(a).convert("RGB") for a in sys.argv[2:]]
im = [i.resize((800, round(i.height * 800 / i.width))) for i in im]
h = max(i.height for i in im); n = (len(im) + 1) // 2
o = Image.new("RGB", (1600 if len(im) > 1 else 800, h * n))
for k, i in enumerate(im): o.paste(i, (k % 2 * 800, k // 2 * h))
o.save(sys.argv[1])
