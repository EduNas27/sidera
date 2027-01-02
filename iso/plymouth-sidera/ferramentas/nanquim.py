#!/usr/bin/env python3
"""Refaz as telas de boot do Nanquim (../tema-nanquim-pb e ../tema-nanquim-cor) a partir da do Sidera (../tema).   nanquim.py
Um quadro de mangá com a lua e a cidade, sem a mascote. Cada pasta tem só o que muda; o resto vem de ../tema, como em tema-estrela.
A senha do disco, as mensagens e a atualização são o mesmo código do tema do Sidera: daqui saem só posições, cores e imagens."""
import math
import sys
from pathlib import Path

import cairo
import numpy as np
from PIL import Image

AQUI = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AQUI.parents[1] / "bin"))
import sidera_nanquim as sn  # noqa: E402
import sidera_nanquim_arte as arte  # noqa: E402

X0, Y0, W, H = 440, 30, 1040, 780                           # onde o quadro fica, na tela de 1920x1080
QUADRO = [(110, 12), (1028, 12), (930, 768), (12, 768)]     # inclinado, como os da tela de bloqueio
LX, LY, LR = 520, 350, 255                                  # a lua, dentro da imagem


def cena(c: dict, acesa: bool) -> cairo.ImageSurface:
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(s)
    cr.set_source_rgb(0, 0, 0)
    cr.paint()
    arte.poligono(cr, QUADRO)
    cr.save()
    cr.clip()
    c = c if acesa else c | {"janela": c["predio"]}
    arte.cena(cr, W, H, c, 7, LX / W, LY / H, LR / H, "forte")
    if acesa:                                               # a estrela da lua acende junto com a cidade
        arte.estrela(cr, LX - LR * .22, LY - LR * .2, LR * .62)
        arte.cor(cr, c["fundo"])
        cr.fill()
        arte.estrela(cr, LX - LR * .22, LY - LR * .2, LR * .5)
        arte.cor(cr, c["ativo"])
        cr.fill()
    cr.restore()
    arte.poligono(cr, QUADRO)
    cr.set_line_join(cairo.LINE_JOIN_MITER)
    cr.set_line_width(8)
    arte.cor(cr, c["texto"] if c["ativo"] == c["texto"] else c["bloco"])
    cr.stroke()
    return s


def solta(c: dict, tam: int, r: float, borda: float) -> cairo.ImageSurface:
    """Uma estrela sozinha, com contorno de tinta para aparecer também em cima da lua."""
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, tam, tam)
    cr = cairo.Context(s)
    arte.estrela(cr, tam / 2, tam / 2, r)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)
    cr.set_line_width(borda)
    arte.cor(cr, c["fundo"])
    cr.stroke_preserve()
    arte.cor(cr, c["ativo"])
    cr.fill()
    return s


def em_tinta(im: Image.Image, cor: str) -> Image.Image:
    """O mesmo texto na tinta do tema. Nos textos, o desenho está na transparência."""
    a = np.array(im.convert("RGBA")).astype(float)
    a[..., :3] = [int(cor[i:i + 2], 16) for i in (1, 3, 5)]
    return Image.fromarray(a.astype("uint8"))


def sem_cor(im: Image.Image) -> Image.Image:
    a = im.convert("RGBA")
    luz = np.array(a.convert("RGB")).max(2)                 # pelo canal mais forte: o azul da marca não escurece
    return Image.fromarray(np.dstack([luz, luz, luz, np.array(a)[..., 3]]).astype("uint8"))


def troca(t: str, a: str, b: str, n: int = 1) -> str:
    assert t.count(a) == n, (a, t.count(a))
    return t.replace(a, b)


def roteiro(c: dict) -> str:
    t = (AQUI / "tema/sidera.script").read_text()
    t = troca(t, '# Sidera "Órbita":', '# Sidera "Nanquim". Feito por ferramentas/nanquim.py a partir de ../tema: mude lá.\n# ')
    for nome in ("aberta", "fechada"):
        t = troca(t, f'imagem("{nome}"), 540, 40', f'imagem("{nome}"), {X0}, {Y0}')
    cx, cy = X0 + LX, Y0 + LY
    sx, sy = round(cx - LR * .22), round(cy - LR * .2)
    t = troca(t, 'imagem("estrela-apagada"), 599, 341', f'imagem("fechada"), {X0}, {Y0}')
    t = troca(t, 'imagem("estrela-so"), 705, 363', f'imagem("estrela-so"), {sx - 170}, {sy - 170}')
    t = troca(t, "Scale(Math.Int(784 * e), Math.Int(900 * e)), 538, 38", f"Scale(Math.Int({W + 8} * e), Math.Int({H + 8} * e)), {X0 - 4}, {Y0 - 4}")
    # a órbita passa na frente e atrás da lua
    t = troca(t, "Math.Cos(a) * 225 * o.r;  y = Math.Sin(a) * 58 * o.r", "Math.Cos(a) * 400 * o.r;  y = Math.Sin(a) * 96 * o.r")
    t = troca(t, "if (y < 0) {                                               # atrás: mais fraca, some atrás da estrela\n            op = 0.45;  d = x;  if (d < 0) d = -d;\n            if (d < 90) op = 0.45 * d / 90;",
              f"if (y < 0) {{                                               # atrás da lua\n            d = x;  if (d < 0) d = -d;\n            op = passo(d, {LR - 25}, {LR + 15});")
    t = troca(t, "(632 + y - x * 0.17)", f"({cy} + y - x * 0.17)")
    t = troca(t, "Math.Cos(a) * 225 * raio;  y = Math.Sin(a) * 58 * raio", "Math.Cos(a) * 400 * raio;  y = Math.Sin(a) * 96 * raio")
    t = troca(t, "global.meio + x * global.e - o.m", f"global.meio + (x + {cx - 960}) * global.e - o.m", 2) if cx != 960 else t
    t = troca(t, "(618 + 14 * (1 - p) + y - x * 0.17)", f"({cy} + {sy - cy} * p + y - x * 0.17)")
    t = troca(t, "if (p > 0.85) op", f"x += {sx - cx} * p;  if (p > 0.85) op")
    t = troca(t, "Math.Cos(a) * 348", "Math.Cos(a) * 318")     # atualização: um anel em volta da lua inteira
    t = troca(t, "(620 + y * 106)", f"({cy} + y * 318)")
    t = troca(t, "if (y < 0) op = op * 0.55;\n        o.s.SetX(Math.Int(global.meio + Math.Cos(a) * 318", "\n        o.s.SetX(Math.Int(global.meio + Math.Cos(a) * 318")
    r, g, b = (round(v, 3) for v in sn._rgb(c["texto"]))
    t = troca(t, "0.88, 0.91, 1)", f"{r}, {g}, {b})", 2)
    return troca(t, "0.65, 0.7, 0.86)", "{}, {}, {})".format(*(round(v, 3) for v in sn._rgb(c["apoio"]))))


for versao, nome in (("pb", "Preto e branco"), ("cor", "Colorida")):
    c = arte.padrao(versao) | ({} if versao == "cor" else {"ativo": sn.PB["texto"]})
    d = AQUI / f"tema-nanquim-{versao}"
    d.mkdir(exist_ok=True)
    for arq, s in (("aberta", cena(c, True)), ("fechada", cena(c, False)), ("estrela-so", solta(c, 340, LR * .5, 0.1)), ("estrela", solta(c, 38, 16, 5))):
        s.write_to_png(str(d / f"{arq}.png"))
        im = Image.open(d / f"{arq}.png")
        if arq in ("aberta", "fechada"):                    # poucas cores: cabe em bem menos espaço no initramfs
            im = im.convert("RGB").quantize(128, dither=Image.Dither.NONE)
        im.save(d / f"{arq}.png", optimize=True)
    Image.new("RGBA", (2, 2), (0, 0, 0, 0)).save(d / "olhos.png")
    for f in ("senha", "errada", "caps", "desligando", "reiniciando", "atualizando", "nao-desligue", "pronto", "porcento", "linha", *(f"n{i}" for i in range(10))):
        im = Image.open(AQUI / f"tema/{f}.png").convert("RGBA")
        if im.getextrema()[3] == (255, 255):
            sys.exit(f"{f}.png sem transparência: não dá para trocar a tinta")
        em_tinta(im, c["texto"]).save(d / f"{f}.png", optimize=True)
    if versao == "pb":
        for f in ("marca-acesa", "marca-apagada"):
            sem_cor(Image.open(AQUI / f"tema/{f}.png")).save(d / f"{f}.png", optimize=True)
    (d / "sidera.script").write_text(roteiro(c))
    (d / f"sidera-nanquim-{versao}.plymouth").write_text(f"""[Plymouth Theme]
Name=Sidera Nanquim ({nome})
Description=Um quadro de mangá: a lua de nanquim sobre a cidade
ModuleName=script

[script]
ImageDir=/usr/share/plymouth/themes/sidera-nanquim-{versao}
ScriptFile=/usr/share/plymouth/themes/sidera-nanquim-{versao}/sidera.script
""")
    print(d.name, sum(f.stat().st_size for f in d.iterdir()) // 1024, "KB")
