#!/usr/bin/env python3
"""Vídeo-pitch do Sidera: cenas animadas com os prints do app, nas cores e fontes da marca.

Uso: ferramentas/video-pitch/gerar.py [saida.mp4] [--completo] [--amostra pasta]
Sem saída, grava em "<Vídeos>/Sidera — pitch.mp4" (~82 s). --completo: o vídeo do ecossistema inteiro
(peças, instalação e todas as funcionalidades, ~2,5 min) em "<Vídeos>/Sidera — ecossistema e
funcionalidades.mp4". --amostra grava só alguns quadros em PNG.
Precisa de python3-pillow e ffmpeg. Vídeo em H.264: usa a placa (VA-API) se houver; senão
libopenh264 ou libx264. Trilha ambiente gerada pelo próprio ffmpeg (sem música de terceiros).
Leva ~2,5 min (1920x1080, 30 quadros/s, ~82 s).
"""
import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

R = Path(__file__).resolve().parents[2]  # raiz do repositório
P = R / "docs/prints"
M = R / "assets/marca"
W, H, FPS = 1920, 1080, 30
FADE = 0.6

NOITE = (10, 14, 26)
AZUL = (79, 140, 255)
ESTRELA = (143, 184, 255)
INDIGO = (108, 124, 255)
NEVOA = (220, 230, 255)
SUAVE = (159, 176, 220)
CONTORNO = (42, 53, 80)

# ---------- fontes e texto ----------
_fontes = {}


def fonte(tam, peso=400, mono=False):
    k = (tam, peso, mono)
    if k not in _fontes:
        arq = M / ("Fontes/JetBrains-Mono/JetBrainsMono-Variable.ttf" if mono else "Fontes/Outfit/Outfit-Variable.ttf")
        f = ImageFont.truetype(str(arq), tam)
        f.set_variation_by_axes([peso])
        _fontes[k] = f
    return _fontes[k]


def texto(s, tam, peso=400, cor=NEVOA, mono=False, espaco=0.0, largura=None, entrelinha=1.25):
    """Camada RGBA com o texto (quebra em `largura`; `espaco` = tracking em fração do tamanho)."""
    f = fonte(tam, peso, mono)
    linhas = []
    for par in s.split("\n"):
        if largura is None:
            linhas.append(par)
            continue
        atual = ""
        for p in par.split():
            t = (atual + " " + p).strip()
            if f.getlength(t) <= largura or not atual:
                atual = t
            else:
                linhas.append(atual)
                atual = p
        linhas.append(atual)
    trk = espaco * tam

    def larg(l):
        return f.getlength(l) + trk * max(len(l) - 1, 0)
    asc, desc = f.getmetrics()
    lh = int(tam * entrelinha)
    w = int(max(larg(l) for l in linhas)) + 4
    h = lh * (len(linhas) - 1) + asc + desc + 4
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, l in enumerate(linhas):
        y = i * lh
        if trk:
            x = 0.0
            for c in l:
                d.text((x, y), c, font=f, fill=cor)
                x += f.getlength(c) + trk
        else:
            d.text((0, y), l, font=f, fill=cor)
    return im


def chip(s, tam=30):
    """Tecla de atalho no estilo do `code` do guia."""
    t = texto(s, tam, 500, ESTRELA, mono=True)
    pw, ph = 22, 12
    im = Image.new("RGBA", (t.width + 2 * pw, t.height + 2 * ph), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, im.width - 1, im.height - 1), 12, fill=(18, 24, 41, 235), outline=(52, 70, 120), width=2)
    im.alpha_composite(t, (pw, ph - 2))
    return im


# ---------- utilidades de animação ----------
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def janela(t, ini, dur=0.6):
    return ease((t - ini) / dur)


def com_alfa(im, a):
    if a >= 0.999:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    return im


def colar(base, camada, x, y, a=1.0):
    if a <= 0.003:
        return
    base.alpha_composite(com_alfa(camada, a), (int(x), int(y)))


# ---------- fundo ----------
def fundo_base():
    bw, bh = W + 240, H + 140
    k = 8
    peq = Image.new("RGB", (bw // k, bh // k), NOITE)
    for cx, cy, rx, ry, cor in [(0.8, 0.02, 0.55, 0.45, (34, 50, 120)), (0.12, 1.0, 0.5, 0.4, (24, 34, 84)),
                                (0.5, 0.55, 0.7, 0.5, (16, 22, 50))]:
        cam = Image.new("RGB", peq.size, cor)
        m = Image.new("L", peq.size, 0)
        X, Y, RX, RY = cx * peq.width, cy * peq.height, rx * peq.width, ry * peq.height
        ImageDraw.Draw(m).ellipse((X - RX, Y - RY, X + RX, Y + RY), fill=200)
        peq = Image.composite(cam, peq, m.filter(ImageFilter.GaussianBlur(peq.width / 9)))
    im = peq.filter(ImageFilter.GaussianBlur(3)).resize((bw, bh), Image.BICUBIC).convert("RGBA")
    d = ImageDraw.Draw(im)
    rnd = random.Random(7)
    for _ in range(520):
        x, y = rnd.uniform(0, bw), rnd.uniform(0, bh)
        r = rnd.choice([0.6, 0.8, 1.0, 1.3, 1.8])
        a = int(rnd.uniform(60, 230))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(220, 230, 255, a))
    return im


FUNDO = None


def fundo(tg):
    """Fundo com deriva lenta (paralaxe) pelo tempo global."""
    dx = 120 + 110 * math.sin(tg / 23)
    dy = 70 + 60 * math.cos(tg / 31)
    return FUNDO.crop((int(dx), int(dy), int(dx) + W, int(dy) + H))


# ---------- cartões (prints) ----------
def cartao(arq, escala, raio=18, crop=None):
    im = Image.open(arq).convert("RGBA")
    if crop:
        im = im.crop(crop)
    im = im.resize((int(im.width * escala), int(im.height * escala)), Image.LANCZOS)
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width - 1, im.height - 1), raio, fill=255)
    im.putalpha(mask)
    m = 70
    out = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m), (0, 0, 0, 0))
    sombra = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle((m, m + 18, m + im.width, m + im.height + 18), raio, fill=(0, 0, 0, 170))
    sombra = sombra.filter(ImageFilter.GaussianBlur(28))
    brilho = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(brilho).rounded_rectangle((m - 6, m - 6, m + im.width + 6, m + im.height + 6), raio + 6,
                                             fill=AZUL + (60,))
    brilho = brilho.filter(ImageFilter.GaussianBlur(34))
    out.alpha_composite(brilho)
    out.alpha_composite(sombra)
    out.alpha_composite(im, (m, m))
    ImageDraw.Draw(out).rounded_rectangle((m, m, m + im.width - 1, m + im.height - 1), raio, outline=(58, 76, 120), width=2)
    return out


def colar_cartao(base, c, cx, cy, escala, a):
    if a <= 0.003:
        return
    if abs(escala - 1) > 0.002:
        c = c.resize((int(c.width * escala), int(c.height * escala)), Image.BILINEAR)
    colar(base, c, cx - c.width / 2, cy - c.height / 2, a)


def logo(arq, largura):
    im = Image.open(arq).convert("RGBA")
    return im.resize((largura, int(im.height * largura / im.width)), Image.LANCZOS)


# ---------- cenas ----------
class Cena:
    dur = 5.0

    def quadro(self, t, tg):
        raise NotImplementedError


class Abertura(Cena):
    dur = 6.0

    def __init__(self):
        self.logo = logo(M / "Sidera/Logo-completo/sidera-logo-completo-fundo-escuro-2x.png", 1000)
        self.t1 = texto("Seu desktop Linux, do seu jeito.", 64, 600)
        self.t2 = texto("Tudo se ajusta pela interface, sem abrir arquivo nenhum.", 34, 350, SUAVE)

    def quadro(self, t, tg):
        f = fundo(tg)
        a = janela(t, 0.2, 1.2)
        esc = 0.92 + 0.08 * ease((t - 0.2) / 1.8)
        lg = self.logo.resize((int(self.logo.width * esc), int(self.logo.height * esc)), Image.BILINEAR)
        subir = 60 * janela(t, 1.9, 0.9)
        colar(f, lg, (W - lg.width) / 2, (H - lg.height) / 2 - 40 - subir, a)
        b = janela(t, 2.3, 0.8)
        colar(f, self.t1, (W - self.t1.width) / 2, 640 + 30 * (1 - b), b)
        c = janela(t, 2.9, 0.8)
        colar(f, self.t2, (W - self.t2.width) / 2, 735 + 30 * (1 - c), c)
        return f


class Desktop(Cena):
    dur = 6.5

    def __init__(self):
        im = Image.open(P / "2026-12-19-C-depois-musica-grande.png").convert("RGBA")
        self.im = im.resize((int(im.width * H / im.height), H), Image.LANCZOS)
        self.rot = texto("AMBIENTE DESKTOP", 26, 500, ESTRELA, mono=True, espaco=0.32)
        self.tit = texto("Bonito desde o\nprimeiro login", 78, 650)
        self.sub = texto("Barra, widgets, launcher e tela de bloqueio com a identidade do Sidera, em Fedora ou Arch.",
                         32, 350, SUAVE, largura=640)
        vel = Image.linear_gradient("L").rotate(90, expand=True).resize((W, H))  # escuro à esquerda
        self.veu = Image.new("RGBA", (W, H), NOITE + (255,))
        self.veu.putalpha(vel.point(lambda v: int(v * 0.8)))

    def quadro(self, t, tg):
        z = 1.0 + 0.06 * (t / self.dur)
        im = self.im.resize((int(self.im.width * z), int(self.im.height * z)), Image.BILINEAR)
        x = (im.width - W) / 2 + 40 * (t / self.dur)
        f = im.crop((int(x), int((im.height - H) / 2), int(x) + W, int((im.height - H) / 2) + H))
        f.alpha_composite(self.veu)
        colar(f, self.rot, 130, 300, janela(t, 0.5))
        colar(f, self.tit, 130 - 30 * (1 - janela(t, 0.8)), 350, janela(t, 0.8))
        colar(f, self.sub, 130, 560, janela(t, 1.3))
        return f


class Recurso(Cena):
    """Print num cartão de um lado, texto do outro."""

    def __init__(self, n, total, rotulo, titulo, sub, arq, escala, lado="d", tecla=None, crop=None, extra=None, dur=4.6):
        self.dur = dur
        self.lado = lado
        self.c = cartao(arq, escala, crop=crop)
        self.num = texto(f"{n:02d} / {total:02d}", 22, 500, INDIGO, mono=True, espaco=0.2)
        self.rot = texto(rotulo.upper(), 24, 500, ESTRELA, mono=True, espaco=0.32)
        self.tit = texto(titulo, 64, 650, largura=620, entrelinha=1.12)
        self.sub = texto(sub, 31, 350, SUAVE, largura=600, entrelinha=1.35)
        self.tecla = chip(tecla) if tecla else None
        self.extra = extra  # (cartão, dx, dy) a partir do centro do principal

    def quadro(self, t, tg):
        f = fundo(tg)
        # faixas fixas: texto com 620 px, print com 1070 px, 60 px entre eles
        tx = 110 if self.lado == "d" else W - 110 - 620
        cx = 790 + 535 if self.lado == "d" else 60 + 535
        a = janela(t, 0.15, 0.7)
        desl = (1 - a) * (80 if self.lado == "d" else -80)
        esc = 0.96 + 0.04 * a + 0.025 * (t / self.dur)
        colar_cartao(f, self.c, cx + desl, H / 2 + 10, esc, a)
        if self.extra:
            e, dx, dy = self.extra
            b = janela(t, 1.0, 0.6)
            colar_cartao(f, e, cx + dx, H / 2 + dy + 40 * (1 - b), 0.95 + 0.05 * b, b)
        alt = self.tit.height + self.sub.height + 120 + (self.tecla.height + 40 if self.tecla else 0)
        y = (H - alt) / 2
        colar(f, self.num, tx, y - 60, janela(t, 0.2))
        colar(f, self.rot, tx, y, janela(t, 0.3))
        y += 56
        colar(f, self.tit, tx - 25 * (1 - janela(t, 0.45)), y, janela(t, 0.45))
        y += self.tit.height + 26
        colar(f, self.sub, tx, y, janela(t, 0.8))
        if self.tecla:
            y += self.sub.height + 34
            colar(f, self.tecla, tx, y + 15 * (1 - janela(t, 1.1)), janela(t, 1.1))
        return f


class Promessas(Cena):
    dur = 7.5

    def __init__(self):
        self.rot = texto("SEGURANÇA", 24, 500, ESTRELA, mono=True, espaco=0.32)
        self.tit = texto("Mexa sem medo", 76, 650)
        itens = [("Vale na hora", "Mexeu, já aplicou. Sem reiniciar nada."),
                 ("Desfazer", "Todo ajuste tem um botão para voltar atrás."),
                 ("Prévia de 15 s", "Escala e atalhos voltam sozinhos se você não confirmar."),
                 ("Validado antes", "A configuração é conferida antes de ficar.")]
        self.cards = []
        cw, ch = 400, 300
        for i, (t1, t2) in enumerate(itens):
            c = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            d = ImageDraw.Draw(c)
            d.rounded_rectangle((0, 0, cw - 1, ch - 1), 22, fill=(18, 24, 41, 240), outline=CONTORNO, width=2)
            d.rounded_rectangle((34, 36, 34 + 54, 36 + 54), 14, fill=(79, 140, 255, 40), outline=(79, 140, 255, 160), width=2)
            num = texto(str(i + 1), 28, 600, ESTRELA, mono=True)
            c.alpha_composite(num, (34 + 27 - num.width // 2, 36 + 27 - num.height // 2 - 2))
            c.alpha_composite(texto(t1, 38, 600), (34, 118))
            c.alpha_composite(texto(t2, 25, 350, SUAVE, largura=cw - 68, entrelinha=1.35), (34, 176))
            self.cards.append(c)

    def quadro(self, t, tg):
        f = fundo(tg)
        colar(f, self.rot, (W - self.rot.width) / 2, 230, janela(t, 0.2))
        colar(f, self.tit, (W - self.tit.width) / 2, 275, janela(t, 0.4))
        n = len(self.cards)
        gap = 36
        tot = n * self.cards[0].width + (n - 1) * gap
        x0 = (W - tot) / 2
        for i, c in enumerate(self.cards):
            a = janela(t, 0.9 + 0.35 * i, 0.7)
            colar(f, c, x0 + i * (c.width + gap), 470 + 50 * (1 - a), a)
        return f


class Fecho(Cena):
    dur = 7.0

    def __init__(self):
        self.logo = logo(M / "Sidera/Logo-completo/sidera-logo-completo-fundo-escuro-2x.png", 860)
        self.t1 = texto("Seu desktop, do seu jeito.", 48, 500)
        self.um = texto("UM PRODUTO", 22, 500, INDIGO, mono=True, espaco=0.35)
        self.edu = logo(M / "EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro-2x.png", 330)

    def quadro(self, t, tg):
        f = fundo(tg)
        a = janela(t, 0.2, 1.0)
        colar(f, self.logo, (W - self.logo.width) / 2, 180 + 30 * (1 - a), a)
        colar(f, self.t1, (W - self.t1.width) / 2, 560, janela(t, 0.9))
        colar(f, self.um, (W - self.um.width) / 2, 760, janela(t, 1.6))
        colar(f, self.edu, (W - self.edu.width) / 2, 800, janela(t, 1.8))
        fim = clamp((t - (self.dur - 1.2)) / 1.2)
        if fim > 0:
            f.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * fim))))
        return f


class Ecossistema(Cena):
    """As peças do Sidera em cartões (o que cada uma faz)."""
    dur = 9.0

    def __init__(self):
        self.rot = texto("ECOSSISTEMA", 24, 500, ESTRELA, mono=True, espaco=0.32)
        self.tit = texto("Peças livres, uma identidade só", 70, 650)
        self.sub = texto("O Sidera junta e configura tudo; você ajusta pelo app.", 32, 350, SUAVE)
        itens = [("Umbriel", "compositor Wayland: janelas, áreas, efeitos, atalhos"),
                 ("Noctalia", "barra, Central de controle, notificações, widgets, bloqueio"),
                 ("rofi", "launcher: apps, arquivos, área de transferência, música"),
                 ("Kitty + zsh", "terminal com starship e fastfetch"),
                 ("Luciole", "arquivos, miniaturas e envio para o celular"),
                 ("Firefox", "nova aba do Sidera: relógio, busca, atalhos, notas"),
                 ("App + menu", "Super+I e Super+Shift+Enter: todos os ajustes"),
                 ("Instalador", "Fedora ou Arch, detecta o hardware sozinho")]
        self.cards = []
        cw, ch = 400, 210
        for i, (t1, t2) in enumerate(itens):
            c = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            d = ImageDraw.Draw(c)
            d.rounded_rectangle((0, 0, cw - 1, ch - 1), 22, fill=(18, 24, 41, 240), outline=CONTORNO, width=2)
            d.ellipse((32, 38, 44, 50), fill=AZUL + (255,))
            c.alpha_composite(texto(t1, 36, 600), (58, 24))
            c.alpha_composite(texto(t2, 25, 350, SUAVE, largura=cw - 64, entrelinha=1.35), (32, 86))
            self.cards.append(c)

    def quadro(self, t, tg):
        f = fundo(tg)
        colar(f, self.rot, (W - self.rot.width) / 2, 150, janela(t, 0.2))
        colar(f, self.tit, (W - self.tit.width) / 2, 195, janela(t, 0.4))
        colar(f, self.sub, (W - self.sub.width) / 2, 300, janela(t, 0.7))
        gap = 30
        cw, ch = self.cards[0].size
        x0 = (W - (4 * cw + 3 * gap)) / 2
        for i, c in enumerate(self.cards):
            a = janela(t, 1.0 + 0.25 * i, 0.6)
            colar(f, c, x0 + (i % 4) * (cw + gap), 410 + (i // 4) * (ch + gap) + 40 * (1 - a), a)
        return f


class Instalacao(Cena):
    """Terminal com os comandos aparecendo, e o que o instalador faz ao lado."""
    dur = 8.5

    def __init__(self):
        self.rot = texto("INSTALAÇÃO", 24, 500, ESTRELA, mono=True, espaco=0.32)
        self.tit = texto("Três comandos,\nqualquer PC", 70, 650, entrelinha=1.1)
        self.itens = [texto("• " + s, 31, 380, SUAVE, largura=640) for s in (
            "Fedora ou Arch; pacotes que faltam são instalados",
            "Detecta tela e escala, bateria, digital, Btrfs e placa de vídeo",
            "Backup de tudo o que substituir",
            "Desfazer: ./desinstalar.sh")]
        self.linhas = [("$ ", "git clone https://github.com/sideralinux/sidera.git"), ("$ ", "cd sidera"),
                       ("$ ", "./instalar.sh"), ("", "→ pacotes · configurações · Firefox · tela de login"),
                       ("", "→ pronto: saia e entre na sessão Umbriel")]
        self.term = Image.new("RGBA", (900, 460), (0, 0, 0, 0))
        d = ImageDraw.Draw(self.term)
        d.rounded_rectangle((0, 0, 899, 459), 20, fill=(8, 11, 20, 250), outline=(58, 76, 120), width=2)
        for i, c in enumerate(((255, 95, 87), (255, 189, 46), (40, 200, 64))):
            d.ellipse((26 + i * 30, 24, 42 + i * 30, 40), fill=c + (255,))

    def quadro(self, t, tg):
        f = fundo(tg)
        a = janela(t, 0.2, 0.7)
        tx, ty = 120, 300
        colar(f, self.rot, tx, ty - 60, janela(t, 0.2))
        colar(f, self.tit, tx - 25 * (1 - janela(t, 0.4)), ty, janela(t, 0.4))
        y = ty + self.tit.height + 40
        for i, it in enumerate(self.itens):
            colar(f, it, tx, y, janela(t, 2.0 + 0.5 * i))
            y += it.height + 14
        term = self.term.copy()
        y = 80
        for i, (pr, cmd) in enumerate(self.linhas):
            ini = 0.8 + 1.1 * i
            n = int(len(cmd) * clamp((t - ini) / 0.8))
            if n <= 0:
                break
            cor = NEVOA if pr else ESTRELA
            s = texto(pr + cmd[:n], 27, 450, cor, mono=True)
            term.alpha_composite(s, (34, y))
            y += 62
        colar(f, term, 880 + 60 * (1 - a), (H - term.height) / 2, a)
        return f


def montar(completo=False):
    R_ = [  # (rótulo, título, subtítulo, print, escala, tecla, crop/extra)
        ("Papel de parede", "Clique, e o papel de parede muda", "Transição suave. Importe qualquer foto: o Sidera faz uma cópia e não mexe no original.",
         "2026-12-19-guia-papel.png", 1.15, None),
        ("Tela de bloqueio", "Bloqueio com prévia e relógio", "Escolha o fundo, veja como fica e aperte Usar esta.",
         "2026-12-19-guia-bloqueio.png", 1.15, "Super+L"),
        ("Aparência", "Uma paleta, tudo combinando", "Sidera, Sidera Rosa ou gerada do papel de parede: bordas, terminal, launcher e o app acompanham.",
         "2026-12-19-guia-aparencia.png", 1.15, None),
        ("Tela e escala", "Escala com rede de proteção", "Testar e Manter. Não confirmou em 15 segundos? Volta sozinho ao que era.",
         "2026-12-19-guia-tela.png", 1.15, None),
        ("Barra", "A barra do seu jeito", "Altura, posição, itens e ordem. Tudo vale na hora.",
         "2026-12-19-guia-barra.png", 1.15, None),
        ("Launcher", "Apps, arquivos, área de transferência e música", "Um launcher só, com os modos na ordem que você escolher.",
         "2026-12-19-guia-launcher.png", 1.15, "Ctrl+Espaço"),
        ("Janelas", "Bordas, brilho, cantos e animações", "E encaixe: arraste até a borda ou use o teclado para metades e quartos.",
         "2026-12-19-guia-janelas.png", 1.15, None),
        ("Widgets", "Widgets que ficam no lugar", "Sistema, Música, Frase e GIF. Arraste na tela: a posição vale em qualquer resolução.",
         "2026-12-19-guia-widgets.png", 1.15, "Super+D"),
        ("Atalhos", "Qualquer atalho, com prévia", "Clique, aperte a combinação nova e confirme. Conflitos são recusados.",
         "2026-12-19-D-depois-app-atalho-15s.png", 0.86, "Super+?"),
        ("Capturas e gravação", "Print, anotação e gravação de tela", "Região, tela, janela, ou grave com áudio do sistema e do microfone.",
         "2026-12-19-G-depois-gravacao-menu.png", 1.6, "Print"),
        ("Teclado", "ABNT2 pronto, teclado novo lembrado", "Conectou um teclado diferente? O Sidera pergunta o layout uma vez e acende a luz dele.",
         "2026-12-19-guia-sistema.png", 1.15, None),
        ("Menu de terminal", "As mesmas opções no terminal", "Para quando a tela ficar estranha: tudo pelo teclado, com busca.",
         "2026-12-19-teclado-depois-tui-teclados.png", 0.66, "Super+Shift+Enter"),
        ("Diagnóstico", "Restaurar último funcionando", "Valida tudo no login, guarda perfis por notebook e volta ao último estado bom com um clique.",
         "2026-12-19-guia-sobre.png", 1.15, None),
    ]
    if completo:
        extras = {  # entra depois do item de mesmo rótulo
            "Widgets": [("Central de controle", "Wi-Fi, som, brilho e música num painel", "Atalhos rápidos e abas escolhidos por você, com o visual do Sidera.",
                         "2026-12-19-G-tela-central-de-controle.png", 0.55, None),
                        ("Notificações", "Avisos discretos, onde você quiser", "Posição, tempo, tamanho e som ajustáveis.",
                         "2026-12-19-guia-notificacoes.png", 1.15, None)],
            "Janelas": [("Visão geral", "Todas as áreas de uma vez", "Super mostra as janelas da área; o canto da tela, todas as áreas.",
                         "2026-12-19-G-tela-visao-geral-todas-as-areas.png", 0.55, "Super")],
            "Capturas e gravação": [("Captura", "Tela congelada, escolha e pronto", "Área, tela ou janela; foto ou vídeo, numa barra de vidro.",
                                     "2026-12-19-captura-depois-tela.png", 0.55, "Super+Print")],
            "Teclado": [("Digital", "Desbloqueie com o dedo", "Cadastre os dedos clicando no desenho; vale no bloqueio, login, sudo e janelas de administrador.",
                         "2026-12-19-app-digital-maos.png", 0.82, None),
                        ("Terminal e shell", "Terminal bonito e rápido", "Kitty com zsh, starship e fastfetch; fonte, opacidade e prompt pelo app.",
                         "2026-12-19-guia-terminal.png", 1.15, None),
                        ("Arquivos", "Miniaturas e envio para o celular", "No Luciole: prévia de fotos, vídeos e PDFs, e botão direito → Enviar para o celular.",
                         "2026-12-19-luciole-depois.png", 0.55, None),
                        ("Firefox", "Uma nova aba com a cara do Sidera", "Relógio, busca, atalhos, tarefas e notas sobre a sua imagem; estilo Elegante ou Minimalista.",
                         "2026-12-20-nova-aba-colorida.png", 0.55, "Ctrl+T")],
            "Diagnóstico": [("Ajuda e documentação", "Tudo explicado, dentro do app", "Guias na Ajuda, manual técnico em PDF e uma colinha de atalhos.",
                             "2026-12-19-E-depois-app-ajuda-guia-de-uso.png", 0.78, "Super+F1")],
        }
        novo = []
        for item in R_:
            novo.append(item)
            novo += extras.get(item[0], [])
        R_ = novo
    cenas = [Abertura(), Desktop()] + ([Ecossistema()] if completo else [])
    app = Recurso(0, 0, "", "", "", P / "2026-12-19-D-depois-app-busca.png", 0.86)
    app.num = texto("", 10)
    app.rot = texto("UM APP PARA TUDO", 24, 500, ESTRELA, mono=True, espaco=0.32)
    app.tit = texto("Todos os ajustes num lugar só", 64, 650, largura=620, entrelinha=1.12)
    app.sub = texto("15 seções, busca em tudo e uma explicação curta em cada opção. Sem editar arquivo.", 31, 350, SUAVE,
                    largura=600, entrelinha=1.35)
    app.tecla = chip("Super+I")
    app.dur = 5.5
    cenas.append(app)
    pergunta = cartao(P / "2026-12-19-teclado-depois-pergunta-teclado-novo.png", 1.35)
    minimal = cartao(P / "2026-12-20-nova-aba-minimalista.png", 0.28) if completo else None
    for i, (rot, tit, sub, arq, esc, tecla) in enumerate(R_):
        extra = (pergunta, -300, 250) if rot == "Teclado" else (minimal, 215, 240) if rot == "Firefox" else None
        cenas.append(Recurso(i + 1, len(R_), rot, tit, sub, P / arq, esc, "d" if i % 2 == 0 else "e", tecla, extra=extra))
    cenas += ([Promessas(), Instalacao(), Fecho()] if completo else [Promessas(), Fecho()])
    return cenas


def progresso(f, tg, total):
    x = int(W * clamp(tg / total))
    d = ImageDraw.Draw(f)
    d.rectangle((0, H - 4, W, H), fill=(18, 24, 41, 255))
    d.rectangle((0, H - 4, x, H), fill=AZUL + (255,))


def linha_do_tempo(cenas):
    ini, t = [], 0.0
    for c in cenas:
        ini.append(t)
        t += c.dur - FADE
    return ini, t + FADE


def quadro(cenas, ini, total, tg):
    ativos = [(i, tg - ini[i]) for i in range(len(cenas)) if ini[i] <= tg < ini[i] + cenas[i].dur]
    imgs = []
    for i, t in ativos:
        imgs.append((cenas[i].quadro(t, tg).convert("RGB"), t, i))
    if len(imgs) == 1:
        f = imgs[0][0]
    else:
        (a, _, _), (b, tb, _) = imgs[0], imgs[1]
        f = Image.blend(a, b, ease(tb / FADE))
    f = f.convert("RGBA")
    if 6.0 < tg < total - 7.0:
        progresso(f, tg - 6.0, total - 13.0)
    return f.convert("RGB")


def pasta_videos() -> Path:
    try:
        d = subprocess.run(["xdg-user-dir", "VIDEOS"], capture_output=True, text=True).stdout.strip()
    except OSError:
        d = ""
    return Path(d) if d and d != str(Path.home()) else Path.home() / "Vídeos"


def codificador():
    """Argumentos de vídeo para o ffmpeg: VA-API se funcionar, senão um codificador de software."""
    teste = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=s=256x256:d=0.1"]
    if Path("/dev/dri/renderD128").exists():
        va = ["-vaapi_device", "/dev/dri/renderD128"]
        if subprocess.run(teste[:4] + va + teste[4:] + ["-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi",
                                                        "-f", "null", "-"], capture_output=True).returncode == 0:
            return va, ["-vf", "format=nv12,hwupload", "-c:v", "h264_vaapi", "-qp", "18"]
    for c, q in (("libx264", ["-crf", "18", "-preset", "medium"]), ("libopenh264", ["-b:v", "8M"])):
        if subprocess.run(teste + ["-c:v", c, "-f", "null", "-"], capture_output=True).returncode == 0:
            return [], ["-pix_fmt", "yuv420p", "-c:v", c] + q
    sys.exit("nenhum codificador H.264 no ffmpeg (h264_vaapi, libx264 ou libopenh264)")


def main():
    global FUNDO
    args = sys.argv[1:]
    FUNDO = fundo_base()
    completo = "--completo" in args
    args = [a for a in args if a != "--completo"]
    cenas = montar(completo)
    ini, total = linha_do_tempo(cenas)
    print(f"duração {total:.1f} s, {len(cenas)} cenas", flush=True)
    if "--amostra" in args:
        pasta = Path(args[args.index("--amostra") + 1])
        pasta.mkdir(parents=True, exist_ok=True)
        marcas = [3.5, 9, 16, 21, 33, 52, 60, total - 12, total - 4]
        if completo:
            marcas = [3.5, 15, 20, 40, 60, 80, 95, 110, total - 22, total - 13, total - 4]
        for k, tg in enumerate(marcas):
            quadro(cenas, ini, total, tg).save(pasta / f"q{k:02d}-{tg:05.1f}.png")
        return
    nome = "Sidera — ecossistema e funcionalidades.mp4" if completo else "Sidera — pitch.mp4"
    saida = Path(args[0]).resolve() if args else pasta_videos() / nome
    saida.parent.mkdir(parents=True, exist_ok=True)
    pre, vid = codificador()
    n = int(total * FPS)
    fx = total - 3.5
    audio = ("aevalsrc='0.05*(sin(2*PI*110*t)+0.8*sin(2*PI*164.81*t)+0.55*sin(2*PI*220.6*t)"
             "+0.35*sin(2*PI*277.18*t)+0.22*sin(2*PI*329.63*t*(1+0.003*sin(2*PI*0.13*t))))"
             "*(0.75+0.25*sin(2*PI*0.07*t))|0.05*(sin(2*PI*110.4*t)+0.8*sin(2*PI*164.6*t)+0.55*sin(2*PI*220*t)"
             "+0.35*sin(2*PI*277.6*t)+0.22*sin(2*PI*330.2*t))*(0.75+0.25*sin(2*PI*0.09*t+1))'"
             f":s=48000:d={total:.2f},lowpass=f=1400,aecho=0.8:0.7:120|240:0.35|0.25,"
             f"afade=t=in:d=2.5,afade=t=out:st={fx:.2f}:d=3.5,volume=3.6")
    cmd = (["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + pre +
           ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-f", "lavfi", "-i", audio] + vid +
           ["-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(saida)])
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for k in range(n):
        pr.stdin.write(quadro(cenas, ini, total, k / FPS).tobytes())
        if k % (FPS * 10) == 0:
            print(f"{k / FPS:.0f} s", flush=True)
    pr.stdin.close()
    if pr.wait() == 0:
        print(saida)
    sys.exit(pr.returncode)


if __name__ == "__main__":
    main()
