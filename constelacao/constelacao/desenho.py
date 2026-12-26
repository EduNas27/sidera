"""Desenhos em Cairo da janela: céu, notebook em raio X, estrelas e gráficos. Coordenadas da prévia (1440 de largura)."""
from __future__ import annotations

import math
from functools import lru_cache

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

from .vesper import ARTE  # noqa: E402

TEXTO, FRACO, LINHA, AZUL, LARANJA = "#e6ecff", "#a9b9e6", "#9db8ff", "#6f9bff", "#ffb08a"


def cor(c, h, a=1.0):
    c.set_source_rgba(*(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)), a)


def rgba(h, a=1.0):
    return (*(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)), a)


def texto(c, x, y, t, tam, h=TEXTO, alinhar="e", peso=400, a=1.0, largura=None):
    """y = linha de base. alinhar: e(squerda), m(eio), d(ireita). Devolve a largura."""
    l = PangoCairo.create_layout(c)
    f = Pango.FontDescription("Outfit")
    f.set_absolute_size(tam * Pango.SCALE)
    f.set_weight(Pango.Weight(peso))
    l.set_font_description(f)
    l.set_text(str(t), -1)
    if largura:
        l.set_width(int(largura * Pango.SCALE))
        l.set_ellipsize(Pango.EllipsizeMode.END)
    w = l.get_pixel_size()[0]
    c.move_to(x - {"e": 0, "m": w / 2, "d": w}[alinhar], y - l.get_baseline() / Pango.SCALE)
    cor(c, h, a)
    PangoCairo.show_layout(c, l)
    return w


def caminho(c, pts, fechar=False):
    for i, p in enumerate(pts):
        (c.line_to if i else c.move_to)(*p)
    if fechar:
        c.close_path()


def brilho(c, x, y, r, paradas=((0, "#ffffff", .9), (.25, "#8fb4ff", .45), (1, "#5b8cff", 0)), achatar=1.0):
    c.save()
    c.translate(x, y)
    c.scale(1, achatar)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, r)
    for o, h, a in paradas:
        g.add_color_stop_rgba(o, *rgba(h, a))
    c.set_source(g)
    c.arc(0, 0, r, 0, 2 * math.pi)
    c.fill()
    c.restore()


def ponto(c, x, y, r, h="#ffffff", a=1.0):
    cor(c, h, a)
    c.arc(x, y, r, 0, 2 * math.pi)
    c.fill()


def ceu(c, w, h, n=120):
    s = 7
    for _ in range(n):
        v = []
        for _ in range(4):
            s = s * 16807 % 2147483647
            v.append(s / 2147483647)
        ponto(c, v[0] * w, v[1] * h, .5 + v[2] * 1.1, "#dfe8ff", .15 + v[3] * .55)


def vertical(y1, y2, a, b):
    g = cairo.LinearGradient(0, y1, 0, y2)
    g.add_color_stop_rgba(0, *a)
    g.add_color_stop_rgba(1, *b)
    return g


def P(u, t):
    """Projeção da base: u de -1 a 1, t de 0 (dobradiça) a 1 (frente)."""
    s = .85 * t + .15 * t * t
    return 570 + u * (275 + 75 * s), 454 + 216 * s


def caixa(u1, t1, u2, t2):
    return [P(u1, t1), P(u2, t1), P(u2, t2), P(u1, t2)]


def notebook_fundo(c):
    """O que não muda: tampa, dobradiças, base e teclas."""
    def forma(pts, fundo, borda, w=1.0):
        caminho(c, pts, True)
        c.set_source(fundo) if isinstance(fundo, cairo.Pattern) else cor(c, fundo)
        c.fill_preserve()
        cor(c, borda)
        c.set_line_width(w)
        c.stroke()
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    forma([(286, 92), (854, 92), (846, 446), (294, 446)], vertical(92, 446, rgba("#2b3452"), rgba("#141a30")), "#4a5988", 1.5)
    forma([(302, 112), (838, 112), (831, 424), (309, 424)], "#050815", "#0d1430")
    ponto(c, 570, 102, 2.4, "#5c6a96")
    for x in (334, 744):
        forma([(x, 442), (x + 62, 442), (x + 62, 454), (x, 454)], "#0b1022", "#4a5988")
    forma([(295, 454), (845, 454), (920, 670), (220, 670)], vertical(454, 670, rgba("#17203f"), rgba("#222d55")), "#6f86c8", 1.5)
    forma([(220, 670), (920, 670), (914, 684), (226, 684)], "#0c1226", "#4a5988")
    c.set_line_width(1)
    for j in range(4):
        for i in range(14):
            u, t = -.9 + i * .129 + (j % 2) * .012, .06 + j * .115
            caminho(c, caixa(u, t, u + .112, t + .092), True)
            cor(c, "#8fb0ff", .045)
            c.fill_preserve()
            cor(c, "#9db8ff", .16)
            c.stroke()


# chave, título, topo do rótulo, lado, ponto na peça, dobra da linha
PECAS = [("cpu", "Processador", 104, "l", (-.2, .27), (262, 438)), ("gpu", "Placa de vídeo", 250, "l", (-.085, .36), (250, 472)),
         ("temp", "Temperatura", 396, "l", (-.66, .27), (252, 506)), ("bat", "Bateria", 542, "l", (-.6, .75), (240, 610)),
         ("mem", "Memória", 104, "r", (.3, .17), (866, 438)), ("rede", "Rede", 250, "r", (.72, .16), (878, 470)),
         ("disco", "Disco", 396, "r", (.75, .37), (888, 504))]
SUPER = {"cpu": (-.3, .12, -.02, .42), "gpu": (-.12, .17, -.05, .37), "mem": (.1, .1, .5, .41), "rede": (.62, .08, .82, .24),
         "disco": (.58, .31, .92, .43), "temp": (-.84, .07, -.48, .47), "bat": (-.88, .56, .88, .95)}


def calor_cor(temp, limite):
    if temp is None:
        return "#5b8cff"
    f = max(0, min(1, (temp - 50) / max(1, limite - 50)))
    a, b, d = ((0x5b, 0x8c, 0xff), (0xb5, 0x86, 0xf0), (0xff, 0x6a, 0x4d))
    x, y, k = (a, b, f * 2) if f < .5 else (b, d, f * 2 - 1)
    return "#" + "".join(f"{round(p + (q - p) * k):02x}" for p, q in zip(x, y))


def notebook_vivo(c, m, sel, giro, limite, bat_lim, modulos=2):
    """Peças acesas, ventoinha, calor e bateria."""
    quente = calor_cor(m.temp, limite)
    x, y = P(-.2, .27)
    f = 0 if m.temp is None else max(0, min(1, (m.temp - 40) / 55))
    brilho(c, x, y, 40 + 130 * f, ((0, quente, .75), (1, quente, 0)), .55)
    caminho(c, [(x, y), P(-.36, .2), P(-.5, .2)])
    c.set_line_width(7)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    cor(c, quente, .55)
    c.stroke()

    def peca(k, b, fundo, fo):
        on = sel == k
        caminho(c, caixa(*b), True)
        cor(c, fundo, min(1, fo + .35) if on else fo)
        c.fill_preserve()
        cor(c, "#ffffff" if on else "#a9c0ff")
        c.set_line_width(2 if on else 1.2)
        c.stroke()
    peca("cpu", (-.3, .12, -.02, .42), "#24336b", .95)
    peca("cpu", (-.26, .17, -.15, .37), quente, .8)
    peca("gpu", (-.12, .17, -.05, .37), "#a78bff", .7)
    for t in (.1, .28)[:max(1, min(2, modulos))]:
        peca("mem", (.1, t, .5, t + .13), "#2b4a8f", .9)
        for i in range(4):
            caminho(c, caixa(.13 + i * .09, t + .025, .2 + i * .09, t + .105), True)
            cor(c, "#0a1024", .8)
            c.fill()
    peca("rede", (.62, .08, .82, .24), "#1f6f86", .85)
    peca("disco", (.58, .31, .92, .43), "#4b3f8f", .85)
    if m.bat is not None:
        for i in range(3):
            a = -.86 + i * .58
            peca("bat", (a, .58, a + .56, .93), "#0d1736", .85)
            cheio = max(0, min(1, (m.bat - i * 33.34) / 33.33))
            if cheio > 0:
                caminho(c, caixa(a + .02, .62, a + .02 + .52 * cheio, .89), True)
                cor(c, "#ff9a6b" if m.bat <= bat_lim and m.descarregando else AZUL, .6)
                c.fill()

    def aro(r, a):
        return P(-.66 + math.cos(a) * .17 * r, .27 + math.sin(a) * .19 * r)
    caminho(c, [aro(1, i / 28 * math.tau) for i in range(28)], True)
    cor(c, "#0a1024")
    c.fill_preserve()
    cor(c, "#ffffff" if sel == "temp" else "#a9c0ff")
    c.set_line_width(2 if sel == "temp" else 1.4)
    c.stroke()
    c.set_line_width(2)
    for i in range(9):
        a = i / 9 * math.tau + giro
        caminho(c, [aro(.22, a), aro(.55, a + .3), aro(.88, a + .45)])
        cor(c, "#a9c0ff", .8)
        c.stroke()
    ponto(c, 570, 563, 5, "#ff4a5f")


def ligacoes(c, sel, chaves):
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for k, _, top, lado, a, meio in PECAS:
        if k not in chaves:
            continue
        on, q, n = k == sel, P(*a), (254 if lado == "l" else 882, top + 42)
        caminho(c, [q, meio, n])
        c.set_line_width(2 if on else 1)
        c.set_dash([] if on else [2, 5])
        cor(c, "#ffffff" if on else LINHA)
        c.stroke()
        c.set_dash([])
        brilho(c, *q, 11)
        ponto(c, *q, 3)
        ponto(c, *meio, 2.4, "#cfdcff")
        brilho(c, *n, 24 if on else 14)
        ponto(c, *n, 4)


def curva(c, pts, base, h=AZUL, w=2.4, forca=.5, topo=None):
    if len(pts) < 2:
        return
    caminho(c, [(pts[0][0], base), *pts, (pts[-1][0], base)], True)
    c.set_source(vertical(topo if topo is not None else min(p[1] for p in pts), base, rgba(h, forca), rgba(h, 0)))
    c.fill()
    caminho(c, pts)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    c.set_line_width(w)
    cor(c, h)
    c.stroke()


@lru_cache(maxsize=2)
def rosto(cara: str, alt: int):
    """A Vésper na altura pedida, sumindo embaixo. Só as duas últimas ficam na memória."""
    from PIL import Image, ImageChops
    im = Image.open(ARTE / f"{cara}.webp").convert("RGBA")
    larg = round(im.width * alt / im.height)
    im = im.resize((larg, alt), Image.LANCZOS)
    m = Image.new("L", (1, alt), 255)
    ini, fim = int(alt * .80), int(alt * .97)
    for y in range(ini, alt):
        m.putpixel((0, y), max(0, round(255 * (1 - (y - ini) / (fim - ini)))))
    r, g, b, a = im.split()
    a = ImageChops.multiply(a, m.resize((larg, alt)))
    r, g, b = (ImageChops.multiply(x, a) for x in (r, g, b))      # o Cairo quer a cor já multiplicada pelo alfa
    dados = bytearray(Image.merge("RGBA", (b, g, r, a)).tobytes())
    return cairo.ImageSurface.create_for_data(dados, cairo.FORMAT_ARGB32, larg, alt, larg * 4)
