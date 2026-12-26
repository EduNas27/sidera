#!/usr/bin/env python3
"""Tira das prévias aprovadas (Órbita) as camadas do tema de boot.  camadas.py <previas> <quadros 720p> <saída>"""
import glob, sys, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
PREV, QUAD, SAI = sys.argv[1:4]
CAIXA = (540, 40, 1320, 880)                                   # a Vésper, no quadro de 1920x1080
alta = Image.open(f"{PREV}/2-senha-do-disco.png").convert("RGB")
qs = sorted(glob.glob(f"{QUAD}/*.png"))
def ler(i): return np.asarray(Image.open(qs[i]).convert("RGB")).astype(np.float32)
def sobe(a): return np.asarray(Image.fromarray(a.clip(0, 255).astype("uint8")).resize((1920, 1080), Image.LANCZOS)).astype(np.float32)
centro = [float(ler(i)[400:420, 632:648].mean()) for i in range(125)]        # antes de a senha aparecer
topo, base = max(centro), min(centro[20:])
acesa = np.median([ler(i) for i in range(20, 125) if centro[i] > topo - 2], axis=0)
apagada = np.median([ler(i) for i in range(20, 125) if centro[i] < base + 6], axis=0)
A, F, H = sobe(acesa), sobe(apagada), np.asarray(alta).astype(np.float32)
# tira as estrelinhas da órbita da imagem nítida: onde ela é bem mais clara que a mediana
dif = Image.fromarray(((H - A).max(axis=2) > 26).astype("uint8") * 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(17)).filter(ImageFilter.GaussianBlur(3))
m = np.asarray(dif).astype(np.float32)[..., None] / 255
yy = np.arange(1080)[:, None, None]
m[:560] = 0                                                    # rosto e cabelo ficam como na arte nítida
m = np.maximum(m, ((yy - 800) / 24).clip(0, 1))                # rodapé: lá a prévia tem o texto da senha
aberta = H * (1 - m) + A * m
fechada = aberta + (F - A)                                     # mantém o traço nítido, muda luz e estrela
olhos = Image.new("L", (1920, 1080), 0); ImageDraw.Draw(olhos).polygon([(850, 235), (1040, 205), (1050, 262), (1000, 285), (870, 290), (845, 270)], fill=255)
o = np.asarray(olhos.filter(ImageFilter.GaussianBlur(5))).astype(np.float32)[..., None] / 255
fechada = fechada * (1 - o) + F * o
def salva(a, nome, caixa=None, cores=None):
    im = a if isinstance(a, Image.Image) else Image.fromarray(a.clip(0, 255).astype("uint8"))
    im = im.crop(caixa) if caixa else im
    im.save(f"{SAI}/{nome}.png", optimize=True)
def luz(im):                                                   # fundo preto -> transparência
    a = np.asarray(im.convert("RGB")).astype(np.float32); al = a.max(axis=2)
    rgb = np.where(al[..., None] > 0, a / np.maximum(al, 1)[..., None] * 255, 0)
    return Image.fromarray(np.dstack([rgb, al]).clip(0, 255).astype("uint8"), "RGBA")
salva(aberta, "aberta", CAIXA); salva(fechada, "fechada", CAIXA)
marca = alta.crop((780, 955, 1140, 1035)); salva(marca, "marca-acesa")
b = np.asarray(marca).astype(np.float32); b[8:74, 35:72] *= .18; salva(b, "marca-apagada")
est = np.asarray(alta.crop((941, 879, 979, 917))).astype(np.float32)      # o brilho some antes da borda, senão vira um quadrado
g = np.hypot(*np.mgrid[-18.5:19.5, -18.5:19.5]); est = luz(Image.fromarray((est * ((18 - g) / 8).clip(0, 1)[..., None]).astype("uint8"))); est.save(f"{SAI}/estrela.png")
def fonte(t):
    f = ImageFont.truetype(subprocess.check_output(["fc-match", "-f", "%{file}", "Outfit:regular"], text=True), t)
    f.set_variation_by_name("Regular"); return f
def texto(t, nome, tam=26, cor=(226, 232, 255)):
    f = fonte(tam); x0, y0, x1, y1 = f.getbbox(t); im = Image.new("RGBA", (int(f.getlength(t)) + 4, int(tam * 1.5)), cor + (0,))
    ImageDraw.Draw(im).text((2, 2), t, font=f, fill=cor + (255,)); im.save(f"{SAI}/{nome}.png")
texto("Digite a senha do disco", "senha"); texto("Senha errada. Tente de novo", "errada", cor=(255, 190, 200))
texto("Instalando atualizações, ", "atualizando"); texto("Desligando", "desligando"); texto("Reiniciando", "reiniciando")
texto("Não desligue o computador", "nao-desligue", 20, (150, 160, 200)); texto("Caps Lock ligado", "caps", 20, (255, 214, 140))
for n in range(10): texto(str(n), f"n{n}")
texto("%", "porcento"); Image.new("RGBA", (400, 2), (110, 120, 190, 200)).save(f"{SAI}/linha.png")
print("acesa/apagada", round(topo), round(base))
