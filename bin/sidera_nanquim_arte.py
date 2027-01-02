#!/usr/bin/env python3
"""sidera_nanquim_arte — o desenho do Nanquim em Cairo: céu, lua, cidade, retícula e a Vésper (a arte real, nunca redesenhada).

  sidera_nanquim_arte.py papeis PASTA [LARGURAxALTURA]     os quatro papéis "Lua de nanquim" que vêm com o Sidera
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import sys
from pathlib import Path

import cairo

import sidera_comum as sc
import sidera_nanquim as sn

TAU = math.tau
PASTA = sn.LOCAL / "sidera" / "nanquim"                     # o que é feito neste computador, com a paleta da pessoa
VERSAO_ARTE = 1                                             # mudou o desenho: suba, para refazer o que está guardado


def cor(cr, h: str, a: float = 1.0) -> None:
    cr.set_source_rgba(*sn._rgb(h), a)


def estrela(cr, x: float, y: float, r: float) -> None:
    """A estrela de quatro pontas do Sidera, só o caminho."""
    k = r * .1

    def q(x1, y1, x2, y2):
        x0, y0 = cr.get_current_point()
        cr.curve_to(x0 + (x1 - x0) * 2 / 3, y0 + (y1 - y0) * 2 / 3, x2 + (x1 - x2) * 2 / 3, y2 + (y1 - y2) * 2 / 3, x2, y2)
    cr.move_to(x, y - r)
    q(x + k, y - k, x + r, y)
    q(x + k, y + k, x, y + r)
    q(x - k, y + k, x - r, y)
    q(x - k, y - k, x, y - r)
    cr.close_path()


def poligono(cr, pontos) -> None:
    cr.move_to(*pontos[0])
    for p in pontos[1:]:
        cr.line_to(*p)
    cr.close_path()


def pontinhos(cr, x: float, y: float, w: float, h: float, passo: float, de: tuple, ate: tuple, h_cor: str, nivel: str = "forte", a: float = .9) -> None:
    """Retícula que some de um canto para o outro: de = onde é cheia, até = onde acaba (em frações da caixa)."""
    if nivel == "nao":
        return
    a *= .45 if nivel == "suave" else 1
    dx, dy = ate[0] - de[0], ate[1] - de[1]
    n = dx * dx + dy * dy or 1
    cor(cr, h_cor, a)
    for j in range(int(h / passo) + 1):
        for i in range(int(w / passo) + 1):
            px, py = (i + .5) * passo, (j + .5) * passo
            if px > w or py > h:
                continue
            t = 1 - ((px / w - de[0]) * dx + (py / h - de[1]) * dy) / n
            if t > .04:
                cr.arc(x + px, y + py, passo * .34 * min(1, t), 0, TAU)
                cr.close_path()
        cr.fill()                                           # por fileira: num traçado só, o Cairo leva segundos


def cena(cr, W: float, H: float, c: dict, semente: int = 7, mx: float = .4, my: float = .47, r: float = .33, nivel: str = "forte") -> None:
    """Céu com linhas de velocidade, a lua com a estrela e a cidade em duas filas."""
    R = random.Random(semente * 7919)
    X, Y, raio = W * mx, H * my, H * r
    g = cairo.LinearGradient(0, 0, 0, H)
    g.add_color_stop_rgb(0, *sn._rgb(c["ceu_alto"]))
    g.add_color_stop_rgb(1, *sn._rgb(c["ceu_baixo"]))
    cr.set_source(g)
    cr.rectangle(0, 0, W, H)
    cr.fill()
    cor(cr, c["raio"])
    L = math.hypot(W, H) * 1.1
    for _ in range(150):
        a, d = R.random() * TAU, raio * (1.25 + R.random() * .25)
        esp = .002 + R.random() * .007
        poligono(cr, [(X + math.cos(a) * d * (1 + R.random() * .5), Y + math.sin(a) * d * (1 + R.random() * .5)),
                      (X + math.cos(a - esp) * L, Y + math.sin(a - esp) * L), (X + math.cos(a + esp) * L, Y + math.sin(a + esp) * L)])
        cr.fill()
    for k, qual in ((1.06, "halo"), (1, "lua")):
        cor(cr, c[qual])
        cr.arc(X, Y, raio * k, 0, TAU)
        cr.fill()
    if nivel != "nao":
        cr.save()
        cr.arc(X, Y, raio, 0, TAU)
        cr.clip()
        cr.push_group()                                     # os pontos se encostam: a transparência vale para o conjunto
        cor(cr, c["lua_ponto"])
        passo = H / 90
        for j in range(int(2 * raio / passo) + 2):
            y = Y - raio + j * passo
            for i in range(int(2 * raio / passo) + 2):
                x = X - raio + i * passo + (j % 2) * passo / 2
                t = ((x - X) * .6 + (y - Y) * .8) / raio
                if t > -.15:
                    cr.arc(x, y, min(passo * .72, passo * .6 * (t + .15)), 0, TAU)
                    cr.close_path()
            cr.fill()
        cr.pop_group_to_source()
        cr.paint_with_alpha(.5 if nivel == "suave" else 1)
        cr.restore()
    cor(cr, c["fundo"])
    estrela(cr, X - raio * .22, Y - raio * .2, raio * .62)
    cr.fill()
    u, t = H / 70, H / 270
    for fila in (0, 1):
        x = -H * .02
        while x < W:
            w = W * (.02 + R.random() * .045)
            h = H * ((.08 if fila else .17) + R.random() * (.11 if fila else .15))
            cor(cr, c["frente_traco" if fila else "predio_traco"])
            cr.rectangle(x, H - h, w + t * .3, h)
            cr.fill()
            cor(cr, c["frente" if fila else "predio"])
            cr.rectangle(x + t, H - h + t, w - 1.6 * t, h)
            cr.fill()
            if not fila:
                cor(cr, c["janela"])
                a = x + u * 1.5
                while a < x + w - u * 1.6:
                    b = H - h + u * 1.6
                    while b < H * .9:
                        if R.random() < .3:
                            cr.rectangle(a, b, u * .8, u)
                        b += u * 2
                    a += u * 1.7
                cr.fill()
            x += w


def vesper(altura: int, contorno: str = "", roupa: str = "vestido", rosto: str = "neutra"):
    """A Vésper dos arquivos do Sidera, nas cores dela, em RGBA; None se a arte não estiver instalada."""
    from PIL import Image, ImageChops, ImageFilter
    try:
        import sidera_papeis as sp
        im = sp.figura({"tipo": "vesper", "roupa": roupa, "expressao": rosto, "cabelo": "longo"})
    except Exception:                                       # noqa: BLE001  sem a arte, a cena fica sem ela
        return None
    if im is None:
        return None
    im = im.convert("RGBA")
    im = im.crop(im.getbbox())
    k = altura / im.height
    im = im.resize((round(im.width * k), altura), Image.LANCZOS)
    if contorno:
        e = max(2, round(altura / 160))
        tela = Image.new("RGBA", (im.width + 4 * e, im.height + 2 * e))
        tela.alpha_composite(im, (2 * e, 2 * e))
        borda = tela.getchannel("A")
        for _ in range(e):
            borda = borda.filter(ImageFilter.MaxFilter(3))
        borda = ImageChops.lighter(borda.filter(ImageFilter.GaussianBlur(.8)), tela.getchannel("A"))
        fundo = Image.new("RGBA", tela.size, contorno)
        fundo.putalpha(borda)
        fundo.alpha_composite(tela)
        im = fundo
    return im


def texto(cr, s: str, x: float, y: float, tam: float, peso: int, tinta: str, onde: str = "e", largura: float = 0, a: float = 1) -> float:
    """Escreve com a linha de base em y; onde = e(squerda), c(entro), d(ireita). Devolve a largura. Comprido demais: termina em …"""
    import gi
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo
    lay = PangoCairo.create_layout(cr)
    f = Pango.FontDescription()
    f.set_family("Outfit")
    f.set_absolute_size(tam * Pango.SCALE)
    f.set_weight(Pango.Weight(peso))
    lay.set_font_description(f)
    lay.set_text(s, -1)
    lay.set_single_paragraph_mode(True)
    if largura and lay.get_pixel_size()[0] > largura:
        lay.set_width(int(largura * Pango.SCALE))
        lay.set_ellipsize(Pango.EllipsizeMode.END)
    w = lay.get_pixel_size()[0]
    cor(cr, tinta, a)
    cr.move_to(x - (w / 2 if onde == "c" else w if onde == "d" else 0), y - lay.get_baseline() / Pango.SCALE)
    PangoCairo.show_layout(cr, lay)
    return w


def vinil(cr, x: float, y: float, r: float, c: dict, angulo: float = 0, foto=None) -> None:
    """O disco, com a capa do álbum no centro ou a estrela."""
    cr.save()
    cr.translate(x, y)
    cr.scale(r / 145, r / 145)

    def bola(raio, k):
        cor(cr, c[k])
        cr.arc(0, 0, raio, 0, TAU)
        cr.fill()
    bola(145, "texto")
    bola(139, "fundo")
    cor(cr, c["traco2"])
    cr.set_line_width(1.6)
    for g in (82, 96, 110, 124):
        cr.arc(0, 0, g, 0, TAU)
        cr.stroke()
    cr.rotate(angulo)
    cor(cr, c["bloco"])
    for a in (-1.83, 1.31):                                 # os dois brilhos do vinil, que mostram o giro
        cr.move_to(0, 0)
        cr.arc(0, 0, 138, a, a + .27)
        cr.close_path()
    cr.fill()
    bola(61, "ativo")
    if foto:
        cr.save()
        cr.arc(0, 0, 58, 0, TAU)
        cr.clip()
        cr.scale(116 / 256, 116 / 256)
        cr.set_source_surface(foto, -128, -128)
        cr.get_source().set_filter(cairo.FILTER_GOOD)
        cr.paint()
        cr.restore()
        bola(11, "fundo")
    else:
        estrela(cr, 0, 0, 46)
        cor(cr, c["sobre_ativo"])
        cr.fill()
    bola(5, "texto")
    cr.restore()


def capa(url: str):
    """A capa do álbum em 256 px, guardada em cache; None se não houver."""
    import urllib.request
    from urllib.parse import unquote, urlparse

    from PIL import Image, ImageOps
    pasta = sc.CACHE / "capas"
    if not url:
        return None
    dst = pasta / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".png")
    u = urlparse(url)
    if u.scheme == "file":
        p = Path(unquote(u.path))
        with Image.open(p) as im:                           # arquivos locais costumam ser temporários e reaproveitados: lê sempre
            return superficie(ImageOps.fit(im.convert("RGB"), (256, 256)))
    if not dst.exists():
        if u.scheme not in ("http", "https"):
            return None
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=6) as r:
            dados = r.read(6_000_000)
        pasta.mkdir(parents=True, exist_ok=True)
        import io
        with Image.open(io.BytesIO(dados)) as im:
            ImageOps.fit(im.convert("RGB"), (256, 256)).save(dst)
        for velha in sorted(pasta.glob("*.png"), key=lambda x: x.stat().st_mtime)[:-60]:
            velha.unlink(missing_ok=True)
    with Image.open(dst) as im:
        return superficie(im)


def superficie(im):
    """PIL → Cairo."""
    from PIL import Image, ImageChops
    im = im.convert("RGBA")
    r, g, b, a = im.split()
    r, g, b = (ImageChops.multiply(x, a) for x in (r, g, b))
    dados = bytearray(Image.merge("RGBA", (b, g, r, a)).tobytes())
    return cairo.ImageSurface.create_for_data(dados, cairo.FORMAT_ARGB32, im.width, im.height, im.width * 4)


def por_imagem(cr, im, x: float, y: float) -> None:
    cr.set_source_surface(superficie(im), x, y)
    cr.paint()


def lua_de_nanquim(W: int, H: int, c: dict, com_vesper: bool, nivel: str = "forte", contorno: bool = False) -> cairo.ImageSurface:
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(s)
    k = min(1, W / H / 1.5)                                 # monitor em pé: a lua sobe e diminui
    cena(cr, W, H, c, 7, .4 if k == 1 else .5, .47 if k == 1 else .34, .33 * max(.55, k), nivel)
    if com_vesper and (im := vesper(round(H * .8 * max(.7, k)), c["texto"] if contorno else "")):
        por_imagem(cr, im, W * (.985 if k == 1 else 1.0) - im.width, H - im.height)
    return s


def papel(op: dict, com_vesper: bool) -> Path:
    """O papel para estas opções e esta paleta. O que vem com o Sidera já serve na maioria dos casos; senão, faz e guarda."""
    # paleta tirada do papel: o desenho fica no azul da Sidera, senão papel e paleta mudariam um ao outro sem parar
    c = sn.cores(op) if sn._tema()[0] == "custom" else padrao(op["versao"], op)
    nome = f"lua-de-nanquim-{'colorida' if op['versao'] == 'cor' else 'preto-e-branco'}{'' if com_vesper else '-sem-vesper'}"
    pronto = sn.ARTE / "papeis" / f"{nome}.png"
    if op["reticula"] == "forte" and not op["contorno"] and c == padrao(op["versao"]) and pronto.exists():
        return pronto
    W, H = sc.resolucao_tela()
    chave = hashlib.sha1(json.dumps([VERSAO_ARTE, c, op["reticula"], op["contorno"] and com_vesper, W, H], sort_keys=True).encode()).hexdigest()[:10]
    p = PASTA / f"{nome}-{chave}.png"
    if not p.exists():
        PASTA.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".parte")
        lua_de_nanquim(W, H, c, com_vesper, op["reticula"], op["contorno"]).write_to_png(str(tmp))
        tmp.replace(p)
        for velho in sorted(PASTA.glob("lua-de-nanquim-*.png"), key=lambda x: x.stat().st_mtime)[:-8]:
            velho.unlink()
    return p


def padrao(versao: str, op: dict | None = None) -> dict:
    """As cores com a paleta Sidera e, sem op, as opções de fábrica."""
    antes = sn._paleta
    try:
        sn._paleta = lambda: dict(sc.CORES_PADRAO)
        return sn.cores((op or sn.OPCOES) | {"versao": versao})
    finally:
        sn._paleta = antes


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] != "papeis":
        sys.exit(__doc__.strip())
    W, H = (int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "3840x2160").split("x"))
    Path(sys.argv[2]).mkdir(parents=True, exist_ok=True)
    for v, n in (("pb", "preto-e-branco"), ("cor", "colorida")):
        for com in (True, False):
            p = Path(sys.argv[2]) / f"lua-de-nanquim-{n}{'' if com else '-sem-vesper'}.png"
            lua_de_nanquim(W, H, padrao(v), com).write_to_png(str(p))
            print(p, f"{p.stat().st_size / 1e6:.1f} MB")
