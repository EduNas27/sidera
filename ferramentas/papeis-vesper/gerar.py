#!/usr/bin/env python3
"""Papéis de parede da Vésper, a mascote do Sidera: um cenário por versão dela.

Uso: gerar.py [SAIDA] [NOME…]
A personagem vem de papeis/arte e nunca é ampliada. O cenário é todo desenhado aqui.
"""
import math
import random
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cairo
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
ARTE, AQUI = RAIZ / "papeis/arte", Path(__file__).resolve().parent / "arte"
COM_OCULOS = {"formal", "nerd", "perolas"}
SAIDA = Path(sys.argv[1]) if __name__ in ("__main__", "__mp_main__") and len(sys.argv) > 1 else RAIZ / "imagens/Wallpapers/Vesper"
L, A = 2560, 1440
AZUL = ("#070b18", "#142250", "#4F8CFF")

# nome: (roupa, cabelo ou idade, rosto, cores do céu, motivo)
VERSOES = {
    "vestido": ("vestido", {}, "", AZUL, "planeta"),
    "formal": ("formal", {}, "", ("#080b16", "#1b2140", "#d9b45a"), "cidade"),
    "nerd": ("nerd", {}, "", ("#0b0d1e", "#231f52", "#b79bff"), "constelacoes"),
    "perolas": ("perolas", {}, "", ("#0a0c1c", "#2a2b5c", "#dfe4ff"), "lua"),
    "pijama": ("pijama", {}, "sonolenta", ("#05070f", "#101a40", "#8FB8FF"), "crescente"),
    "sueter": ("sueter", {}, "feliz", ("#0b1020", "#2b3b66", "#cfdcff"), "neve"),
    "moletom": ("moletom_caneca", {}, "", ("#070a16", "#1a2350", "#ffb870"), "chuva"),
    "cabelo-curto": ("vestido", {"cabelo": "curto"}, "", ("#060d1a", "#0f3a5c", "#62d0ff"), "aneis"),
    "natal": ("natal", {}, "", ("#070d18", "#17364a", "#ff6b6b"), "natal"),
    "ano-novo": ("ano_novo", {}, "feliz", ("#060814", "#1d1f4d", "#ffd98a"), "fogos"),
    "festa-junina": ("festa_junina", {}, "feliz", ("#0a0b1c", "#3a2450", "#ffb347"), "bandeirinhas"),
    "aniversario": ("aniversario", {}, "", ("#0b0a1e", "#33245e", "#ff9fd0"), "confete"),
    "yandere": ("yandere", {}, "", ("#0a0408", "#3d0d1f", "#ff3b5c"), "lua"),
    "jovem": ("vestido", {"visual": "jovem"}, "", ("#070d1e", "#1a3f7a", "#9fd0ff"), "cometas"),
    "madura": ("vestido", {"visual": "madura"}, "", ("#08060f", "#2c1a4a", "#c792ea"), "eclipse"),
}


def rgb(h, a=None):
    c = tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return c if a is None else (*c, a)


def brilho(cr, x, y, r, cor, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, *rgb(cor, a))
    g.add_color_stop_rgba(1, *rgb(cor, 0))
    cr.set_source(g)
    cr.paint()


def estrela(cr, x, y, r, cor, a=1.0):
    """Estrela de quatro pontas do Sidera, com lados curvos."""
    brilho(cr, x, y, r * 2.2, cor, .22 * a)
    cr.move_to(x, y - r)
    for dx, dy in ((r, 0), (0, r), (-r, 0), (0, -r)):
        cx, cy = cr.get_current_point()
        cr.curve_to(x + (cx - x) * .12, y + (cy - y) * .12, x + dx * .12, y + dy * .12, x + dx, y + dy)
    cr.set_source_rgba(*rgb(cor, a))
    cr.fill()


def esfera(cr, x, y, r, clara, escura):
    brilho(cr, x, y, r * 1.7, clara, .35)
    g = cairo.RadialGradient(x - r * .45, y - r * .5, r * .05, x, y, r)
    g.add_color_stop_rgb(0, *rgb(clara))
    g.add_color_stop_rgb(1, *rgb(escura))
    cr.set_source(g)
    cr.arc(x, y, r, 0, 7)
    cr.fill()


def anel(cr, x, y, r, cor, giro=-.28, frente=True, n=5):
    for i in range(n):
        cr.save()
        cr.translate(x, y)
        cr.rotate(giro)
        cr.scale(1, .2)
        cr.arc(0, 0, r + i * 26, 0 if frente else math.pi, math.pi if frente else 2 * math.pi)
        cr.restore()
        cr.set_source_rgba(*rgb(cor, .55 - i * .08))
        cr.set_line_width(5 - i * .6)
        cr.stroke()


def linha(cr, pontos, cor, a, larg=2):
    cr.move_to(*pontos[0])
    for p in pontos[1:]:
        cr.line_to(*p)
    cr.set_source_rgba(*rgb(cor, a))
    cr.set_line_width(larg)
    cr.stroke()


def motivo(cr, nome, cor, al, cx):
    """O que muda de um cenário para outro. cx = centro da personagem."""
    if nome == "planeta":
        anel(cr, cx, 980, 760, cor, frente=False)
        esfera(cr, cx, 980, 560, "#4F8CFF", "#0c1638")
        anel(cr, cx, 980, 760, cor)
    elif nome == "aneis":
        esfera(cr, cx, 760, 430, "#3fb7e8", "#0a2140")
        for g in (-.5, .35):
            anel(cr, cx, 760, 620, cor, g, False, 3)
            anel(cr, cx, 760, 620, cor, g, True, 3)
    elif nome in ("lua", "eclipse"):
        y = 640
        if nome == "lua":
            esfera(cr, cx, y, 520, "#ff5a72" if cor == "#ff3b5c" else "#eef1ff", "#5a0f22" if cor == "#ff3b5c" else "#8790c8")
        else:
            brilho(cr, cx, y, 1000, cor, .75)
            cr.set_source_rgb(*rgb("#07050d"))
            cr.arc(cx, y, 520, 0, 7)
            cr.fill()
            cr.set_source_rgba(*rgb("#f1ddff", .9))
            cr.set_line_width(7)
            cr.arc(cx, y, 521, 0, 7)
            cr.stroke()
    elif nome == "crescente":
        brilho(cr, cx - 40, 640, 900, cor, .4)
        cr.push_group()
        cr.set_source_rgb(*rgb("#dfe9ff"))
        cr.arc(cx - 40, 640, 540, 0, 7)
        cr.fill()
        cr.set_operator(cairo.OPERATOR_DEST_OUT)
        cr.arc(cx + 150, 560, 480, 0, 7)
        cr.fill()
        cr.pop_group_to_source()
        cr.paint_with_alpha(.85)
        for x, y in ((300, 300), (760, 520), (1120, 220)):
            estrela(cr, x, y, 34, cor, .8)
    elif nome == "constelacoes":
        for _ in range(9):
            x, y = al.uniform(80, 2300), al.uniform(80, 900)
            pts = [(x, y)]
            for _ in range(al.randint(3, 5)):
                x, y = x + al.uniform(70, 190), y + al.uniform(-130, 130)
                pts.append((x, y))
            linha(cr, pts, cor, .4)
            for p in pts:
                estrela(cr, *p, al.uniform(9, 20), cor, .9)
        cr.set_source_rgba(*rgb(cor, .3))
        cr.set_line_width(3)
        for r in (470, 520, 700):
            cr.arc(cx, 660, r, 0, 7)
            cr.stroke()
        for i in range(48):
            g = i * math.pi / 24
            linha(cr, [(cx + math.cos(g) * 520, 660 + math.sin(g) * 520), (cx + math.cos(g) * (560 if i % 4 else 600), 660 + math.sin(g) * (560 if i % 4 else 600))], cor, .35, 3)
    elif nome == "cidade":
        esfera(cr, cx + 60, 480, 330, "#f3dfae", "#8c6a3a")
        for fundo, base, alt in (("#141b38", 1440, 620), ("#0c1126", 1440, 430)):
            x = -20
            while x < L:
                larg, h = al.randint(80, 190), al.uniform(.45, 1) * alt
                cr.set_source_rgb(*rgb(fundo))
                cr.rectangle(x, base - h, larg, h)
                cr.fill()
                for jx in range(int(x) + 16, int(x + larg) - 20, 28):
                    for jy in range(int(base - h) + 22, base - 20, 40):
                        if al.random() < .3:
                            cr.set_source_rgba(*rgb(cor, al.uniform(.25, .8)))
                            cr.rectangle(jx, jy, 11, 17)
                            cr.fill()
                x += larg + al.randint(-4, 14)
    elif nome in ("neve", "natal"):
        esfera(cr, cx, 560, 430, "#e6edff", "#6d80b8")
        for tom, alt in (("#1b2b4d", 420), ("#111d38", 280)):
            for x in range(-60, L + 60, 120):
                h = alt * al.uniform(.6, 1.1)
                for k in range(3):
                    cr.move_to(x + 80, A - h + k * h * .22)
                    cr.line_to(x + 80 - 60 - k * 24, A - h * .5 + k * h * .28)
                    cr.line_to(x + 80 + 60 + k * 24, A - h * .5 + k * h * .28)
                    cr.set_source_rgb(*rgb(tom))
                    cr.fill()
        if nome == "natal":
            for f, y0 in enumerate((70, 150)):
                pts = [(x, y0 + 60 * math.sin((x / L * 5 + f * .5) * math.pi) ** 2) for x in range(0, L + 1, 20)]
                linha(cr, pts, "#2c5a4a", .9, 5)
                for i, (x, y) in enumerate(pts[::5]):
                    c = ("#ff6b6b", "#ffd166", "#6ee7a8", "#7cc0ff")[i % 4]
                    brilho(cr, x, y + 14, 46, c, .6)
                    cr.set_source_rgb(*rgb(c))
                    cr.arc(x, y + 14, 9, 0, 7)
                    cr.fill()
        for _ in range(420):
            cr.set_source_rgba(1, 1, 1, al.uniform(.25, .85))
            cr.arc(al.uniform(0, L), al.uniform(0, A), al.uniform(1.5, 6), 0, 7)
            cr.fill()
    elif nome == "chuva":
        for _ in range(46):
            x, y, r = al.uniform(0, L), al.uniform(500, A), al.uniform(30, 120)
            cr.set_source_rgba(*rgb(al.choice((cor, "#4F8CFF", "#8FB8FF", "#ff8a5c")), al.uniform(.06, .22)))
            cr.arc(x, y, r, 0, 7)
            cr.fill()
        brilho(cr, cx, 700, 900, cor, .4)
        for _ in range(260):
            x, y, c = al.uniform(0, L), al.uniform(0, A), al.uniform(30, 90)
            linha(cr, [(x, y), (x - c * .16, y + c)], "#cfe0ff", al.uniform(.08, .28), 2)
    elif nome == "fogos":
        for x, y, r in ((cx - 420, 380, 330), (cx + 330, 300, 270), (620, 330, 250), (1080, 640, 170), (260, 690, 160)):
            c = al.choice((cor, "#8FB8FF", "#ff9fd0", "#ffffff"))
            brilho(cr, x, y, r * 1.4, c, .3)
            for i in range(44):
                g, k = i * math.tau / 44, al.uniform(.75, 1)
                for t in range(9):
                    p = .25 + t / 9 * .75
                    cr.set_source_rgba(*rgb(c, p * .8))
                    cr.arc(x + math.cos(g) * r * p * k, y + math.sin(g) * r * p * k + p * p * 26, 1.4 + p * 2.6, 0, 7)
                    cr.fill()
    elif nome == "bandeirinhas":
        brilho(cr, cx, 1300, 1000, "#ff8a3c", .55)
        cores = ("#ff6b6b", "#ffd166", "#6ee7a8", "#7cc0ff", "#c792ea")
        for f, (y0, barriga) in enumerate(((40, 150), (190, 130), (350, 100))):
            pts = [(x, y0 + barriga * math.sin(((x + f * 260) % 860) / 860 * math.pi)) for x in range(0, L + 1, 20)]
            linha(cr, pts, "#f4e6c8", .6, 3)
            for i, (x, y) in enumerate(pts[1::4]):
                cr.move_to(x - 24, y)
                for dx, dy in ((24, 0), (24, 62), (0, 42), (-24, 62)):
                    cr.line_to(x + dx, y + dy)
                cr.close_path()
                cr.set_source_rgba(*rgb(cores[(i + f) % 5], .82 - f * .18))
                cr.fill()
        for _ in range(130):
            x, y = al.gauss(cx, 700), al.uniform(500, A)
            brilho(cr, x, y, 16, "#ffb347", .7)
    elif nome == "confete":
        for x, y, r, c in ((cx - 610, 420, 105, "#8FB8FF"), (cx - 450, 270, 90, "#ff9fd0"), (cx + 430, 330, 100, "#c792ea"), (cx + 560, 560, 84, "#ffd166"), (300, 420, 80, "#7cc0ff")):
            linha(cr, [(x, y + r * 1.2), (x + 14, y + r * 2.6), (x - 8, y + r * 4)], "#dce6ff", .45, 2.5)
            cr.save()
            cr.translate(x, y)
            cr.scale(1, 1.18)
            esfera(cr, 0, 0, r, c, "#2b2350")
            cr.restore()
        for _ in range(240):
            cr.save()
            cr.translate(al.uniform(0, L), al.uniform(0, A))
            cr.rotate(al.uniform(0, 6))
            cr.set_source_rgba(*rgb(al.choice(("#ff9fd0", "#ffd166", "#7cc0ff", "#6ee7a8", "#ffffff")), al.uniform(.4, .9)))
            cr.rectangle(0, 0, al.uniform(8, 20), al.uniform(5, 9))
            cr.fill()
            cr.restore()
    elif nome == "cometas":
        esfera(cr, cx, 1120, 620, "#63a8f0", "#12305c")
        for x, y, c in ((260, 240, 520), (900, 150, 420), (620, 560, 360), (cx + 60, 200, 460), (1180, 420, 260)):
            g = cairo.LinearGradient(x, y, x + c, y - c * .45)
            g.add_color_stop_rgba(0, *rgb("#ffffff", .95))
            g.add_color_stop_rgba(1, *rgb(cor, 0))
            cr.move_to(x, y - 5)
            cr.line_to(x + c, y - c * .45)
            cr.line_to(x + 3, y + 6)
            cr.set_source(g)
            cr.fill()
            estrela(cr, x, y, 24, "#ffffff")


def ceu(cores, desenho, semente, cx=1860):
    c0, c1, cor = cores
    im = cairo.ImageSurface(cairo.FORMAT_RGB24, L, A)
    cr = cairo.Context(im)
    g = cairo.LinearGradient(0, 0, L * .35, A)
    g.add_color_stop_rgb(0, *rgb(c0))
    g.add_color_stop_rgb(1, *rgb(c1))
    cr.set_source(g)
    cr.paint()
    al = random.Random(semente)
    for _ in range(6):                                  # nebulosa bem leve
        brilho(cr, al.uniform(0, L), al.uniform(0, A), al.uniform(400, 900), cor, .07)
    for _ in range(620):
        cr.set_source_rgba(.88, .92, 1, al.uniform(.15, .85))
        cr.arc(al.uniform(0, L), al.uniform(0, A), al.uniform(.6, 2.3), 0, 7)
        cr.fill()
    motivo(cr, desenho, cor, al, cx)
    for x, y, r in ((1190, 330, 26), (520, 860, 20)):
        estrela(cr, x, y, r, "#8FB8FF" if cor != "#ff3b5c" else cor, .9)
    im.flush()
    return Image.frombuffer("RGB", (L, A), bytes(im.get_data()), "raw", "BGRX", im.get_stride(), 1).convert("RGBA")


def por(fundo, ela, x, y, cor):
    """Cola a personagem com um halo na cor da cena."""
    k = tuple(round(v * 255) for v in rgb(cor))
    mapa = Image.new("L", fundo.size)
    mapa.paste(ela.getchannel("A"), (x, y))
    halo = mapa.filter(ImageFilter.GaussianBlur(38)).point(lambda v: v * .5)
    fundo.alpha_composite(Image.merge("RGBA", [Image.new("L", fundo.size, v) for v in k] + [halo]))
    camada = Image.new("RGBA", fundo.size)
    camada.paste(ela, (x, y))
    fundo.alpha_composite(camada)


def figura(roupa, rosto="", cabelo="", visual="", oculos=None):
    """Ela inteira, 1024x1536, com as camadas de papeis/arte e, para o que os Papéis não usam, da pasta arte/ ao lado."""
    if roupa == "yandere":
        return Image.open(AQUI / "yandere.webp").convert("RGBA")
    corpo = "cabelo_curto" if cabelo == "curto" else {"moletom_caneca": "moletom"}.get(roupa, roupa)
    partes = [ARTE / f"camadas/corpos/{corpo}.webp"]
    if visual:
        partes += [p for p in (AQUI / f"{visual}_mecha.webp", AQUI / f"{visual}_neutra.webp") if p.is_file()]
    if rosto:
        partes.append(ARTE / f"camadas/rostos/{rosto}.webp")
    if roupa in COM_OCULOS if oculos is None else oculos:
        partes.append(ARTE / "camadas/acessorios/oculos_redondos.webp")
    ela = Image.open(partes[0]).convert("RGBA")
    for p in partes[1:]:
        ela.alpha_composite(Image.open(p).convert("RGBA"))
    return ela


def fazer(nome):
    semente = sum(map(ord, nome))
    if nome in VERSOES:
        roupa, extra, estado, cores, desenho = VERSOES[nome]
        ela = figura(roupa, estado, **extra)
        f = ceu(cores, desenho, semente)
        por(f, ela, 1860 - ela.width // 2, 40 if ela.getbbox()[1] > 8 else 20, cores[2])
    elif nome == "ilustracao":                          # o desenho termina no topo e embaixo: encosta em cima e some na névoa
        ela = Image.open(AQUI / "ilustracao.webp").convert("RGBA")
        m = Image.linear_gradient("L").resize((ela.width, 260)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        a = Image.new("L", ela.size, 255)
        a.paste(m, (0, ela.height - 260))
        ela.putalpha(ImageChops.multiply(ela.getchannel("A"), a))
        f = ceu(AZUL, "lua", semente)
        por(f, ela, 1860 - ela.width // 2, 0, AZUL[2])
    elif nome == "chibi":
        f = ceu(("#070b18", "#1a2c66", "#8FB8FF"), "nada", semente)
        s = cairo.ImageSurface(cairo.FORMAT_ARGB32, L, A)
        cr = cairo.Context(s)
        esfera(cr, 1700, 1560, 640, "#4F8CFF", "#0c1638")
        f.alpha_composite(Image.frombuffer("RGBA", (L, A), bytes(s.get_data()), "raw", "BGRa", s.get_stride(), 1).copy())
        for pose, alt, x, y in (("sentada_na_borda", 900, 1700, 250), ("dormindo", 420, 420, 860), ("musica", 420, 950, 330)):
            i = Image.open(ARTE / f"personagem/chibi/{pose}.webp").convert("RGBA")
            i = i.crop(i.getbbox())
            i.thumbnail((alt * 2, alt), Image.LANCZOS)
            por(f, i, x - i.width // 2, y, "#8FB8FF")
    else:                                               # elenco: todas as roupas juntas
        f = ceu(AZUL, "nada", semente)
        ordem = ("pijama", "nerd", "sueter", "formal", "natal", "yandere", "vestido", "ano_novo", "festa_junina", "moletom_caneca", "perolas", "aniversario")
        fundo, frente = ordem[::2], ordem[1::2]
        for fila, alt, y, passo, x0 in ((fundo, 1080, 90, 385, 225), (frente, 1130, 400, 385, 415)):
            for i, r in enumerate(fila):
                ela = figura(r).resize((round(alt * 1024 / 1536), alt), Image.LANCZOS)
                por(f, ela, x0 + i * passo - ela.width // 2, y, AZUL[2])
        chao = cairo.ImageSurface(cairo.FORMAT_ARGB32, L, A)      # escurece embaixo: esconde onde acaba a fila de trás
        cr = cairo.Context(chao)
        g = cairo.LinearGradient(0, 900, 0, A)
        g.add_color_stop_rgba(0, *rgb("#0a1026", 0))
        g.add_color_stop_rgba(.62, *rgb("#0a1026", .92))
        g.add_color_stop_rgba(1, *rgb("#0a1026", 1))
        cr.set_source(g)
        cr.paint()
        f.alpha_composite(Image.frombuffer("RGBA", (L, A), bytes(chao.get_data()), "raw", "BGRa", chao.get_stride(), 1).copy())
    SAIDA.mkdir(parents=True, exist_ok=True)
    f.convert("RGB").save(SAIDA / f"vesper-{nome}.jpg", quality=92, subsampling=0, optimize=True)
    return nome


def previas():
    """Imagens do README: faixa com ela e a grade de todos os papéis."""
    destino = RAIZ / "assets/readme"
    f = Image.open(SAIDA / "vesper-vestido.jpg").resize((1280, 720), Image.LANCZOS).crop((0, 0, 1280, 420))
    d = ImageDraw.Draw(f)

    def letra(n, peso):
        t = ImageFont.truetype(str(RAIZ / "assets/marca/Fontes/Outfit/Outfit-Variable.ttf"), n)
        t.set_variation_by_axes([peso])
        return t
    d.text((80, 118), "Vésper", "#DCE6FF", letra(104, 600))
    d.text((86, 250), "a mascote do Sidera", "#8FB8FF", letra(34, 400))
    d.text((86, 300), "18 papéis de parede · companheira de tela opcional", "#9aa8c9", letra(20, 400))
    f.save(destino / "vesper.webp", quality=90, method=6)
    fs = sorted(SAIDA.glob("vesper-*.jpg"))
    g = Image.new("RGB", (3 * 426 + 2, 6 * 240), "#0A0E1A")
    for i, p in enumerate(fs):
        g.paste(Image.open(p).resize((420, 236), Image.LANCZOS), (i % 3 * 427 + 3, i // 3 * 240 + 2))
    g.save(destino / "vesper-papeis.webp", quality=86, method=6)


if __name__ == "__main__":
    nomes = sys.argv[2:] or [*VERSOES, "ilustracao", "chibi", "elenco"]
    with ProcessPoolExecutor(5) as ex:
        for n in ex.map(fazer, nomes):
            print("feito", n)
    if SAIDA == RAIZ / "imagens/Wallpapers/Vesper" and not sys.argv[3:]:
        previas()
