#!/usr/bin/env python3
"""Camadas a mais para atualizar e desligar, tiradas do tema e do vídeo do desligamento.  camadas-2.py <desligar-animacao.mp4> <atualizar-animacao.mp4>
Refaz também a "fechada" (estrela apagada): a primeira versão tinha restos das estrelinhas na mão. Rode só uma vez sobre o tema."""
import pathlib, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
T = pathlib.Path(__file__).resolve().parents[1] / "tema"
ab, fe = (Image.open(T / f"{n}.png").convert("RGB") for n in ("aberta", "fechada"))
def quadros(video, a, b):
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"select='between(n,{a},{b})'", "-fps_mode", "passthrough", f"{t}/%d.png"], check=True)
        return np.median([np.asarray(Image.open(p).convert("RGB")).astype(np.float32) for p in pathlib.Path(t).glob("*.png")], axis=0)
# o que muda quando a estrela apaga: a 1ª piscada do vídeo, com o anel ainda apagado, contra logo antes e logo depois
dif = quadros(sys.argv[2], 36, 39) - np.minimum(quadros(sys.argv[2], 20, 23), quadros(sys.argv[2], 53, 56))
dif = np.stack([np.asarray(Image.fromarray(dif[..., c]).resize((1920, 1080), Image.BICUBIC)) for c in range(3)], axis=2)[40:880, 540:1320]
yy, xx = np.mgrid[0:840, 0:780]; longe = np.hypot(xx - 420, yy - 578)[..., None]
dif = np.where(longe > 170, np.minimum(dif, 0), dif) * ((760 - yy[..., None]) / 30).clip(0, 1)      # sem o texto e as estrelas do vídeo
o = Image.new("L", ab.size, 0); ImageDraw.Draw(o).polygon([(310, 195), (500, 165), (510, 222), (460, 245), (330, 250), (305, 230)], fill=255)
o = np.asarray(o.filter(ImageFilter.GaussianBlur(5))).astype(np.float32)[..., None] / 255
fe = (np.asarray(ab) + dif) * (1 - o) + np.asarray(fe) * o
fe = Image.fromarray(fe.clip(0, 255).astype("uint8")); fe.save(T / "fechada.png", optimize=True)
def recorte(nome, mascara):                                     # pedaço da imagem "fechada", com a borda suave
    im = fe.convert("RGBA"); im.putalpha(mascara); cx = mascara.point(lambda v: 255 if v > 2 else 0).getbbox()
    im = Image.composite(im, Image.new("RGBA", im.size, (0, 0, 0, 0)), mascara.point(lambda v: 255 if v else 0)); im.crop(cx).save(T / f"{nome}.png", optimize=True); print(nome, "em", 540 + cx[0], 40 + cx[1])
m = Image.new("L", ab.size, 0); ImageDraw.Draw(m).rectangle((285, 150, 530, 262), fill=255)
recorte("olhos", m.filter(ImageFilter.GaussianBlur(7)))         # olhos fechados, com a estrela acesa
d = np.abs(np.asarray(ab).astype(int) - np.asarray(fe)).max(axis=2); d[:330] = 0
m = Image.fromarray((d > 5).astype("uint8") * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(25)).filter(ImageFilter.GaussianBlur(9))
recorte("estrela-apagada", m)                                   # estrela apagada, com os olhos abertos
a = quadros(sys.argv[1], 126, 132)                              # a estrela sozinha, que fica por último
a *= 250 / a[405:420, 632:648].max(); a = a[412 - 170:412 + 170, 640 - 170:640 + 170]
im = Image.fromarray(a.clip(0, 255).astype("uint8")).resize((510, 510), Image.LANCZOS)
n, s = np.asarray(im).astype(np.float32), np.asarray(im.filter(ImageFilter.GaussianBlur(9))).astype(np.float32)
y, x = np.mgrid[-254.5:255.5, -254.5:255.5]; r = np.hypot(x, y)[..., None]
k = (n.max(axis=2, keepdims=True) - s.max(axis=2, keepdims=True) > 6) | (r < 22)
k = np.asarray(Image.fromarray(k[..., 0].astype("uint8") * 255).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.5))).astype(np.float32)[..., None] / 255
a = (n * k + s * (1 - k)) * ((250 - r) / 90).clip(0, 1); al = a.max(axis=2)
Image.fromarray(np.dstack([np.where(al[..., None] > 0, a / np.maximum(al, 1)[..., None] * 255, 0), al]).clip(0, 255).astype("uint8"), "RGBA").save(T / "estrela-so.png", optimize=True)
f = ImageFont.truetype(subprocess.check_output(["fc-match", "-f", "%{file}", "Outfit:regular"], text=True), 26); f.set_variation_by_name("Regular")
t = "Tudo pronto. Reiniciando"; im = Image.new("RGBA", (int(f.getlength(t)) + 4, 39), (226, 232, 255, 0))
ImageDraw.Draw(im).text((2, 2), t, font=f, fill=(226, 232, 255, 255)); im.save(T / "pronto.png")
