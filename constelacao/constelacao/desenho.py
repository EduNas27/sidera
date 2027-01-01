"""Desenhos em Cairo da janela: céu, notebook em raio X, estrelas e gráficos. Coordenadas da prévia (1440 de largura)."""
from __future__ import annotations

import math
from functools import lru_cache

from .lingua import tr

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo  # noqa: E402

from . import maquina  # noqa: E402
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
    l.set_text(tr(str(t)), -1)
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
    return 570 + u * (275 + 75 * s), 372 + 300 * s


def caixa(u1, t1, u2, t2):
    return [P(u1, t1), P(u2, t1), P(u2, t2), P(u1, t2)]


@lru_cache(maxsize=32)
def _logo(arq: str, larg: int, alt: int):
    """O logo como superfície do Cairo, no maior tamanho que cabe em larg × alt."""
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf, GLib
    from PIL import Image, ImageChops
    try:
        p = GdkPixbuf.Pixbuf.new_from_file_at_size(arq, 600, 600)
    except GLib.Error:
        return None
    p = p if p.get_has_alpha() else p.add_alpha(False, 0, 0, 0)
    w, h = p.get_width(), p.get_height()
    im = Image.frombuffer("RGBA", (w, h), p.get_pixels(), "raw", "RGBA", p.get_rowstride(), 1)
    im = im.crop(im.getchannel("A").getbbox() or (0, 0, w, h))        # sem a margem vazia
    im.thumbnail((larg, alt), Image.LANCZOS)
    w, h = im.size
    r, g, b, a = im.split()
    n = max(1, sum(a.histogram()[128:]))
    escuro = n < w * h * .8 and sum(i * q for i, q in enumerate(im.convert("L").histogram(a.point(lambda v: 255 if v > 127 else 0)))) / n < 115
    r, g, b = (ImageChops.multiply(x, a) for x in (r, g, b))
    return cairo.ImageSurface.create_for_data(bytearray(Image.merge("RGBA", (b, g, r, a)).tobytes()), cairo.FORMAT_ARGB32, w, h, w * 4), escuro


def por_logo(c, vaga, x, y, larg, alt):
    """Centra o logo em (x, y). Devolve a largura desenhada, ou 0 se não houver logo."""
    arq = maquina.logo(vaga)
    achou = _logo(arq, round(larg * 3), round(alt * 3)) if arq else None
    if not achou:
        return 0
    sf, escuro = achou
    k = min(larg / sf.get_width(), alt / sf.get_height())
    if escuro:                                        # etiqueta clara, como a do próprio pente
        c.rectangle(x - larg / 2, y - alt / 2 - 1, larg, alt + 2)
        cor(c, "#e9eefc", .95)
        c.fill()
    c.save()
    c.translate(x - sf.get_width() * k / 2, y - sf.get_height() * k / 2)
    c.scale(k, k)
    c.set_source_surface(sf, 0, 0)
    c.get_source().set_filter(cairo.FILTER_GOOD)
    c.paint()
    c.restore()
    return sf.get_width() * k


def centro(b):
    q = caixa(*b)
    return sum(p[0] for p in q) / 4, sum(p[1] for p in q) / 4, (q[1][0] - q[0][0] + q[2][0] - q[3][0]) / 2, q[2][1] - q[0][1]


def notebook_fundo(c):
    """O que não muda: tampa, dobradiças, base, placa-mãe, conectores e saída de ar."""
    def forma(pts, fundo, borda, w=1.0):
        caminho(c, pts, True)
        c.set_source(fundo) if isinstance(fundo, cairo.Pattern) else cor(c, fundo)
        c.fill_preserve()
        cor(c, borda)
        c.set_line_width(w)
        c.stroke()
    pl = maquina.planta()
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    forma([(286, 92), (854, 92), (846, 364), (294, 364)], vertical(92, 364, rgba("#2b3452"), rgba("#141a30")), "#4a5988", 1.5)
    forma([(302, 110), (838, 110), (832, 346), (308, 346)], "#050815", "#0d1430")
    ponto(c, 570, 101, 2.4, "#5c6a96")
    for x in (334, 744):
        forma([(x, 360), (x + 62, 360), (x + 62, 372), (x, 372)], "#0b1022", "#4a5988")
    forma([P(-1, 0), P(1, 0), P(1, 1), P(-1, 1)], vertical(372, 672, rgba("#121a36"), rgba("#1c264b")), "#6f86c8", 1.5)
    forma([(220, 672), (920, 672), (914, 686), (226, 686)], "#0c1226", "#4a5988")
    forma([P(*p) for p in pl["placa"]], "#16305a", "#4f79b8", 1.1)
    for a, b in pl["portas"]:
        forma(caixa(-.995, a, -.925, b), "#8a97bd", "#c9d4f2", .8)
    if pl["vaga"]:
        caminho(c, caixa(*pl["vaga"]), True)
        c.set_dash([3, 3])
        cor(c, "#9db8ff", .45)
        c.set_line_width(1)
        c.stroke()
        c.set_dash([])
    u1, t1, u2, t2 = pl["aletas"]
    deitada = (u2 - u1) > (t2 - t1) * 2
    c.set_line_width(1.2)
    cor(c, "#a9c0ff", .6)
    for i in range(15):
        f = i / 14
        caminho(c, [P(u1 + (u2 - u1) * f, t1), P(u1 + (u2 - u1) * f, t2)] if deitada else [P(u1, t1 + (t2 - t1) * f), P(u2, t1 + (t2 - t1) * f)])
        c.stroke()
    if pl["real"]:
        x, y = P(.64, .87)
        if not por_logo(c, "linha", x, y, 96, 22):
            texto(c, x, y + 6, "ThinkPad", 19, "#c5d0ef", "m", 600)
        texto(c, x, y + 24, pl["nome"].replace("ThinkPad ", ""), 11, FRACO, "m")
        if not por_logo(c, "marca", 570, 355, 70, 13):
            texto(c, 570, 359, "Lenovo", 11, FRACO, "m", 500)


# chave, título, topo do rótulo, lado, dobra da linha
PECAS = [("cpu", "Processador", 96, "l", (264, 366)), ("gpu", "Placa de vídeo", 220, "l", (258, 398)),
         ("rede", "Rede", 344, "l", (270, 398)), ("bat", "Bateria", 468, "l", (258, 540)),
         ("mem", "Memória", 96, "r", (872, 366)), ("temp", "Temperatura", 220, "r", (878, 400)), ("disco", "Disco", 344, "r", (884, 500))]


def alvo(k):
    """O ponto da peça onde a linha chega."""
    pl = maquina.planta()
    if k == "temp":
        return P(*pl["ventoinha"][:2])
    u1, t1, u2, t2 = pl["mem"][0] if k == "mem" else pl[k]
    return {"mem": P(u2 - .02, (t1 + t2) / 2), "disco": P(u2 - .02, (t1 + t2) / 2), "bat": P(u1 + .03, (t1 + t2) / 2),
            "cpu": P((u1 + u2) / 2, t1), "gpu": P((u1 + u2) / 2, t2), "rede": P(u1, (t1 + t2) / 2)}[k]


def peca_em(x, y):
    """A peça debaixo do ponto (x, y), ou None."""
    pl = maquina.planta()
    u, t, ru, rt = pl["ventoinha"]
    for k, b in [(k, pl[k]) for k in ("cpu", "gpu", "rede", "disco")] + [("mem", b) for b in pl["mem"]] + [
            ("temp", (u - ru, t - rt, u + ru, t + rt)), ("bat", pl["bat"])]:
        q = caixa(*b)
        if q[0][1] <= y <= q[2][1] and min(q[0][0], q[3][0]) <= x <= max(q[1][0], q[2][0]):
            return k


def calor_cor(temp, limite):
    if temp is None:
        return "#5b8cff"
    f = max(0, min(1, (temp - 50) / max(1, limite - 50)))
    a, b, d = ((0x5b, 0x8c, 0xff), (0xb5, 0x86, 0xf0), (0xff, 0x6a, 0x4d))
    x, y, k = (a, b, f * 2) if f < .5 else (b, d, f * 2 - 1)
    return "#" + "".join(f"{round(p + (q - p) * k):02x}" for p, q in zip(x, y))


def notebook_vivo(c, m, sel, giro, limite, bat_lim):
    """As peças de verdade, com a marca de cada uma: calor, ventoinha e carga mudam."""
    pl, info = maquina.planta(), maquina.pecas()
    quente = calor_cor(m.temp, limite)
    f = 0 if m.temp is None else max(0, min(1, (m.temp - 40) / 55))

    def peca(k, b, fundo, fo=1.0):
        on = sel == k
        caminho(c, caixa(*b), True)
        cor(c, fundo, fo)
        c.fill_preserve()
        cor(c, "#ffffff" if on else "#a9c0ff")
        c.set_line_width(2.2 if on else 1.1)
        c.stroke()
        return centro(b)

    def marca(vaga, x, y, larg, alt, nome, tam):
        por_logo(c, vaga, x, y, larg, alt) or texto(c, x, y + tam * .36, nome, tam, "#ffffff", "m", 600, largura=larg)
    # bateria primeiro: é a maior
    if m.bat is not None:
        u1, t1, u2, t2 = pl["bat"]
        x, y, w, h = peca("bat", pl["bat"], "#0d1736")
        p = max(0, min(1, m.bat / 100))
        if p > 0:
            caminho(c, caixa(u1 + .015, t1 + .02, u1 + .015 + (u2 - u1 - .03) * p, t2 - .02), True)
            cor(c, "#ff9a6b" if m.bat <= bat_lim and m.descarregando else AZUL, .5)
            c.fill()
        cor(c, "#a9c0ff", .3)
        c.set_line_width(1)
        for i in (1, 2):
            caminho(c, [P(u1 + (u2 - u1) * i / 3, t1 + .02), P(u1 + (u2 - u1) * i / 3, t2 - .02)])
            c.stroke()
        texto(c, x, y - 2, f"{m.bat:.0f}%", 30, "#ffffff", "m", 300)
        if not por_logo(c, "bateria", x, y + 20, 90, 18):
            texto(c, x, y + 20, info["bat"][0], 12.5, "#ffffff", "m", 600, largura=w - 20)
        texto(c, x, y + 38, info["bat"][1], 12, "#dbe6ff", "m")
    # calor em volta do processador e pelo tubo até a saída de ar
    x, y, _w, _h = centro((pl["cpu"][0], pl["cpu"][1], pl["gpu"][2], pl["gpu"][3]))
    brilho(c, x, y, 40 + 95 * f, ((0, quente, .75), (1, quente, 0)), .6)
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for larg, h_, a in ((13, "#0a1024", .9), (10, "#c98d6a" if f > .5 else "#8d9cc9", .95), (4, quente, .9)):
        caminho(c, [P(*p) for p in pl["tubo"]])
        c.set_line_width(larg)
        cor(c, h_, a)
        c.stroke()
    c.set_line_cap(cairo.LINE_CAP_BUTT)
    # ventoinha
    u, t, ru, rt = pl["ventoinha"]

    def aro(r, a):
        return P(u + math.cos(a) * ru * r, t + math.sin(a) * rt * r)
    caminho(c, [aro(1, i / 36 * math.tau) for i in range(36)], True)
    cor(c, "#0a1024")
    c.fill_preserve()
    cor(c, "#ffffff" if sel == "temp" else "#a9c0ff")
    c.set_line_width(2.2 if sel == "temp" else 1.4)
    c.stroke()
    c.set_line_width(2)
    for i in range(11):
        a = i / 11 * math.tau + giro
        caminho(c, [aro(.32, a), aro(.6, a + .28), aro(.9, a + .42)])
        cor(c, "#a9c0ff", .8)
        c.stroke()
    caminho(c, [aro(.27, i / 24 * math.tau) for i in range(24)], True)
    cor(c, "#24336b")
    c.fill()
    # pentes
    for i, b in enumerate(pl["mem"]):
        p = info["pentes"][i] if i < len(info["pentes"]) else None
        if not p and (info["pentes"] or i):
            caminho(c, caixa(*b), True)
            c.set_dash([3, 3])
            cor(c, "#9db8ff", .45)
            c.set_line_width(1)
            c.stroke()
            c.set_dash([])
            continue
        x, y, w, h = peca("mem", b, "#0f3b3a")
        caminho(c, caixa(b[0] + .012, b[3] - .018, b[2] - .012, b[3] - .004), True)
        cor(c, "#e6c270", .85)
        c.fill()
        if p:
            marca(f"ram-{i + 1}", x, y - 8, w - 14, 17, p["marca"] or p["peca"] or "Memória", 11.5)
            texto(c, x, y + 11, f"{p['gb']} GB {p['tipo']}", 11, "#ffffff", "m", 500)
    # processador e vídeo: o mesmo chip quando o vídeo é integrado
    x, y, w, h = peca("cpu", pl["cpu"], "#24336b")
    marca("cpu", x, y, w - 3, h - 3, info["cpu"][0].split()[0], 10.5)
    x, y, w, h = peca("gpu", pl["gpu"], "#4a3f8f")
    marca("video", x, y, w - 3, h - 3, "Vega" if "Vega" in info["gpu"][0] else info["gpu"][0].split()[0], 9)
    x, y, w, h = peca("rede", pl["rede"], "#1f6f86")
    nome = info["rede"][0].split()
    if not por_logo(c, "rede", x, y, w - 4, h - 6):
        texto(c, x, y - 1, nome[0], 9.5, "#ffffff", "m", 600, largura=w)
        texto(c, x, y + 11, "Wi-Fi", 9.5, "#dff6ff", "m")
    x, y, w, h = peca("disco", pl["disco"], "#1b1f3f")
    lw = por_logo(c, "disco", x - w / 2 + 17, y, 24, h - 3)
    texto(c, x + (12 if lw else 0), y + 4.5, " ".join(info["disco"]), 12.5, "#ffffff", "m", 600, largura=w - (40 if lw else 10))


def ligacoes(c, sel, chaves):
    c.set_line_join(cairo.LINE_JOIN_ROUND)
    for k, _, top, lado, meio in PECAS:
        if k not in chaves:
            continue
        on, q, n = k == sel, alvo(k), (254 if lado == "l" else 882, top + 42)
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
