"""Papéis de parede da Vésper montados por camadas (app e TUI só chamam daqui).

Um projeto é {"nome", "camadas": [...]} na base 1600x900 de papeis/modelos.json. `montar` desenha direto no tamanho pedido.
Só usa os DESENHOS dela (pasta de arte): nada do serviço, da IA ou do aplicativo da Vésper.
"""
import collections
import contextlib
import copy
import fcntl
import functools
import hashlib
import json
import math
import os
import random
import shutil
import threading
from pathlib import Path

import sidera_comum as sc

BASE = (1600, 900)
BASE_EM_PE = (900, 1600)                                # projeto montado à mão num monitor em pé
MODELOS = sc.DADOS / "papeis" / "modelos.json"
CONF = sc.CFG / "sidera" / "papeis.json"                # trocas da pessoa em cada modelo e o fundo anterior (área de trabalho e bloqueio)
_LOCAL = Path(os.environ.get("XDG_DATA_HOME") or sc.HOME / ".local/share")
AREA = _LOCAL / "sidera" / "papeis"                     # imagens aplicadas na área de trabalho
CENARIOS = (sc.DADOS / "papeis" / "cenarios", _LOCAL / "sidera" / "cenarios")
CELULAR = (1080, 2400)
MARCAS = {"completa": "Símbolo e nome", "simbolo": "Só o símbolo"}        # papeis/marca/*.webp: o SVG oficial sem o fundo
_so_um = threading.Lock()


@contextlib.contextmanager
def _trava():
    """Uma escrita por vez em papeis.json, entre as linhas de execução e entre os processos (app, terminal, troca automática)."""
    with _so_um:
        CONF.parent.mkdir(parents=True, exist_ok=True)
        with open(CONF.with_suffix(".trava"), "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield


_guardadas: collections.OrderedDict = collections.OrderedDict()   # camadas já desenhadas, só em tamanho de prévia


# ================================================================ arte
def pasta_arte() -> Path | None:
    """A arte fica num lugar só: SIDERA_ARTE_VESPER, o pacote sidera-arte-vesper (da pessoa ou do sistema) ou papeis/arte, no repositório."""
    for p in (os.environ.get("SIDERA_ARTE_VESPER"), _LOCAL / "sidera-arte-vesper", "/usr/share/sidera-arte-vesper",
              sc.DADOS / "papeis" / "arte"):
        if p and (Path(p) / "camadas" / "catalogo.json").is_file():
            return Path(p)
    return None


def catalogo() -> dict:
    """O que dá para escolher. Só entra o que tem imagem no disco."""
    vazio = {"tela": [1024, 1536], "roupas": {}, "rostos": {"neutra": {}}, "acessorios": {}, "chibi": []}
    raiz = pasta_arte()
    if not raiz:
        return vazio
    try:
        d = vazio | json.loads((raiz / "camadas/catalogo.json").read_text())
    except (OSError, json.JSONDecodeError):
        return vazio
    tem = lambda rel: bool(rel) and (raiz / "camadas" / rel).is_file()  # noqa: E731
    d["roupas"] = {k: r for k, r in d["roupas"].items() if tem(r.get("corpo"))}
    for r in d["roupas"].values():
        if not tem(r.get("curto")):
            r.pop("curto", None)                        # sem desenho, a escolha de cabelo não aparece
    d["rostos"] = {"neutra": d["rostos"].get("neutra", {})} | {k: r for k, r in d["rostos"].items() if tem(r.get("base"))}
    d["acessorios"] = {k: a for k, a in d["acessorios"].items() if tem(a.get("arquivo"))}
    d["chibi"] = [p for p in d["chibi"] if (raiz / f"personagem/chibi/{p}.webp").is_file()]
    return d


_NOMES = {"yandere_riso": "Yandere, rindo", "yandere": "Yandere", "envergonhada": "Envergonhada"}


def roupas() -> list[tuple[str, str]]:
    return [(k, r["nome"]) for k, r in catalogo()["roupas"].items()]


CABELOS = [("longo", "Longo"), ("curto", "Curto")]


def cabelos(roupa: str, cat: dict | None = None) -> list[tuple[str, str]]:
    """Os cabelos desenhados para a roupa; vazio se só existe um."""
    return CABELOS if (cat or catalogo())["roupas"].get(roupa, {}).get("curto") else []


def corpo_da(c: dict, cat: dict) -> str:
    """O desenho do corpo com o cabelo escolhido. Roupa que só tem o longo fica com ele."""
    r = cat["roupas"][c["roupa"]]
    return r.get("curto") or r["corpo"] if c.get("cabelo") == "curto" else r["corpo"]


def atualizar(c: dict) -> dict:
    """Antes, "cabelo_curto" era uma roupa; agora é o vestido com o cabelo curto."""
    return c | {"roupa": "vestido", "cabelo": "curto"} if c.get("roupa") == "cabelo_curto" else c


def expressoes() -> list[tuple[str, str]]:
    return [(k, _NOMES.get(k, k.replace("_", " ").capitalize())) for k in catalogo()["rostos"]]


def cenarios() -> list[tuple[str, Path]]:
    """(nome, imagem) de cada cenário pronto. Um cenarios.json ao lado ({arquivo sem extensão: nome}) dá o nome bonito."""
    achados = []
    for pasta in CENARIOS:
        if not pasta.is_dir():
            continue
        try:
            nomes = json.loads((pasta / "cenarios.json").read_text())
        except (OSError, json.JSONDecodeError):
            nomes = {}
        achados += [(nomes.get(p.stem, p.stem.replace("_", " ").capitalize()), p) for p in sorted(pasta.iterdir()) if p.suffix.lower() in sc.IMG_EXT]
    return achados


def acessorios_da(camada: dict, cat: dict) -> list[str]:
    """Os escolhidos ou, se a pessoa não mexeu, os que a roupa pede. Respeita o `evita` do catálogo."""
    roupa = camada.get("roupa")
    lista = camada.get("acessorios")
    if lista is None:
        lista = cat["roupas"].get(roupa, {}).get("acessorios", [])
    return [a for a in lista if a in cat["acessorios"] and roupa not in cat["acessorios"][a].get("evita", [])]


@functools.lru_cache(maxsize=12)
def _abrir(arq: str, _data: int):
    from PIL import Image
    with Image.open(arq) as im:
        return im.convert("RGBA")


def _img(p: Path):
    return _abrir(str(p), p.stat().st_mtime_ns)


def piscada(camada: dict) -> str | None:
    """O rosto de olhos fechados da expressão, se foi desenhado."""
    cara, raiz = camada.get("expressao", "neutra"), pasta_arte()
    r = catalogo()["rostos"].get(cara)
    if r is None or camada.get("versao") == "chibi":
        return None
    rel = r.get("piscando") or (f"rostos/{cara}__piscando.webp" if Path(r.get("base", "")).stem == cara else "")
    return rel if rel and (raiz / "camadas" / rel).is_file() else None


def figura(camada: dict):
    """A Vésper da camada no tamanho original: corpo, UM rosto e acessórios, sem deslocar nada."""
    raiz, cat = pasta_arte(), catalogo()
    if not raiz:
        raise FileNotFoundError("não achei a arte da Vésper (sidera-arte-vesper)")
    if camada.get("versao") == "chibi":
        pose = camada.get("pose", "parada")
        if pose not in cat["chibi"]:
            raise FileNotFoundError(f"a pose “{pose}” não está na arte da Vésper")
        return _img(raiz / f"personagem/chibi/{pose}.webp").copy()
    roupa, cara = camada.get("roupa", "vestido"), camada.get("expressao", "neutra")
    if roupa not in cat["roupas"]:
        raise FileNotFoundError(f"a roupa “{roupa}” não está na arte da Vésper")
    if cara not in cat["rostos"]:
        raise FileNotFoundError(f"a expressão “{cara}” não está na arte da Vésper")
    pecas = [corpo_da({"roupa": roupa, "cabelo": camada.get("cabelo")}, cat)]
    if camada.get("pisca"):                             # olhos fechados, só na animação
        pecas.append(piscada(camada))
    elif cara != "neutra":
        pecas.append(cat["rostos"][cara]["base"])
    pecas += [cat["acessorios"][a]["arquivo"] for a in acessorios_da(camada, cat)]
    ela = _img(raiz / "camadas" / pecas[0]).copy()
    for rel in pecas[1:]:
        c = _img(raiz / "camadas" / rel)
        if c.size != ela.size:
            raise ValueError(f"{rel} não tem o tamanho do corpo")
        ela.alpha_composite(c)
    return ela


# ================================================================ geometria
def inteira(c: dict) -> bool:
    """Camada que cobre a tela toda (não tem posição nem tamanho)."""
    return c["tipo"] in ("ceu", "cenario", "poeira") or (c["tipo"] == "imagem" and not c.get("solta"))


def original(c: dict) -> tuple[int, int]:
    """Tamanho do desenho ou da imagem no arquivo."""
    if c["tipo"] == "vesper":
        return (1254, 1254) if c.get("versao") == "chibi" else (1024, 1536)
    if c["tipo"] == "marca":
        return _img(_marca_arquivo(c)).size
    if not c.get("arquivo"):
        return BASE
    return sc.tamanho_imagem(_arquivo_da(c))


class Quadro:
    """Leva a base (1600x900) para W×H: o fundo cobre tudo; as figuras não esticam e continuam apoiadas embaixo.
    `real` = resolução de verdade quando W×H é só a prévia dela: os limites de tamanho saem de lá."""

    def __init__(self, W: int, H: int, camadas: list[dict], base=None, real: tuple[int, int] | None = None):
        self.W, self.H = W, H
        self.base = tuple(base or BASE)
        w, h = real or (W, H)
        kx, ky = w / self.base[0], h / self.base[1]
        self.fundo = max(W / BASE[0], H / BASE[1])
        delas = [c for c in camadas if c["tipo"] == "vesper" and not c.get("oculta")]
        self.em_pe = w < h and self.base[0] > self.base[1]
        if self.em_pe:
            maior = max((c["largura"] for c in delas if c.get("versao") != "chibi"), default=700)
            k = min(w / maior * 0.98, h / self.base[1])
        else:
            k = ky if kx >= ky else math.sqrt(kx * ky)
        self.ideal = k
        for c in delas:                                 # o desenho nunca passa de 100% dos pixels dele
            k = min(k, original(c)[0] / c["largura"])
        self.k, self.ideal = k * W / w, self.ideal * W / w
        normais = [c for c in delas if c.get("versao") != "chibi"] or delas
        self.normais = any(c.get("versao") != "chibi" for c in delas)
        self.foco = normais[0]["x"] + normais[0]["largura"] / 2 if normais else self.base[0] / 2

    @property
    def limitado(self) -> bool:
        """O desenho ficou menor que o do modelo, para não borrar."""
        return self.k < self.ideal * (1 - 1e-6)

    def x(self, cx: float) -> float:
        """Centro horizontal. No celular, tudo se junta em volta dela; no resto, mantém a fração da tela."""
        return self.W / 2 + (cx - self.foco) * self.k if self.em_pe else cx * self.W / self.base[0]

    def y(self, y: float) -> float:
        return self.H - (self.base[1] - y) * self.k

    def dentro(self, cx: float, meia: float) -> float:
        """No celular, puxa para dentro da tela o que ficaria cortado de lado."""
        m = meia + self.W * 0.04
        return min(max(cx, m), self.W - m) if self.em_pe and 2 * m <= self.W else cx


def quadro(projeto: dict, W: int, H: int, real=None) -> Quadro:
    return Quadro(W, H, projeto["camadas"], projeto.get("base"), real)


def caixa(c: dict, q: Quadro) -> tuple[float, float, float, float]:
    """(x, y, largura, altura) da camada em pixels da tela, antes do giro. As que cobrem tudo ocupam a tela."""
    t = c["tipo"]
    if inteira(c):
        return 0, 0, q.W, q.H
    if t == "lua":
        r = c["raio"] * q.k
        return q.dentro(q.x(c["x"]), r) - r, q.y(c["y"]) - r, 2 * r, 2 * r
    if t == "constelacao":
        pts = _pontos(c, q)
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        m = 16 * q.k
        return min(xs) - m, min(ys) - m, max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m
    if t == "moldura":
        larg = c["largura"] * q.k
        topo = q.y(c["y"])
        return q.x(c["x"] + c["largura"] / 2) - larg / 2, topo, larg, max(larg / 2, q.H - topo)
    if t == "texto":
        _, _, x, base, larg = _medir_texto(c, q)
        alto = c["tamanho"] * q.k
        return x, base - alto * 1.07, max(larg, 8), alto * 1.4
    w, h = original(c)                                  # vesper, marca e imagem solta
    flutua = t == "vesper" and _flutua(c, q)
    larg = round(c["largura"] * q.k * (.62 if flutua else 1))
    if t != "imagem":
        larg = min(larg, w)
    alt = round(h * larg / w)
    if flutua:                                          # celular: a chibi vai para o céu, em vez de cobrir a outra
        return round(q.W * .38 - larg / 2), round(q.H * .3 - alt / 2), larg, alt
    return round(q.x(c["x"] + c["largura"] / 2) - larg / 2), round(q.y(c["y"])), larg, alt


def _flutua(c: dict, q: Quadro) -> bool:
    return q.em_pe and c.get("versao") == "chibi" and q.normais


# ================================================================ desenho
def _rgb(h: str) -> tuple[float, float, float]:
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def _superficie(W, H):
    import cairo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    return s, cairo.Context(s)


def _pil(s):
    """Superfície do cairo (alfa pré-multiplicado) → PIL."""
    from PIL import Image
    s.flush()
    return Image.frombuffer("RGBa", (s.get_width(), s.get_height()), bytes(s.get_data()), "raw", "BGRa", s.get_stride(), 1).convert("RGBA")


def _estrela4(cr, x, y, r, cor, a):
    cr.move_to(x, y - r)
    d = r * .22
    for px, py in ((d, -d), (r, 0), (d, d), (0, r), (-d, d), (-r, 0), (-d, -d)):
        cr.line_to(x + px, y + py)
    cr.close_path()
    cr.set_source_rgba(*_rgb(cor), a)
    cr.fill()


def _granular(im, semente: int):
    """Grão de um nível de cor: tira as faixas que um degradê escuro mostra em 8 bits."""
    from PIL import Image, ImageChops
    g = Image.frombytes("L", im.size, random.Random(semente).randbytes(im.width * im.height)).point([127] * 80 + [128] * 96 + [129] * 80)
    return ImageChops.add(im, Image.merge("RGB", (g, g, g)), 1, -128)


def _degrade(cr, cores, meio, H):
    import cairo
    g = cairo.LinearGradient(0, 0, 0, H)
    for p, c in zip((0, meio, 1), cores):
        g.add_color_stop_rgb(p, *_rgb(c))
    cr.set_source(g)
    cr.paint()


def _ceu(c: dict, q: Quadro, piscam: list | None = None):
    """Com `piscam`, as estrelas mais vivas não são pintadas: vão para a lista, em pixels da tela, para a animação."""
    import cairo
    s, cr = _superficie(q.W, q.H)
    _degrade(cr, c["cores"], .6, q.H)
    k = q.fundo
    larg, alt = q.W / k, q.H / k                       # a parte da base que aparece
    cr.scale(k, k)
    cr.translate((larg - BASE[0]) / 2, (alt - BASE[1]) / 2)
    al = random.Random(c.get("semente", 1))
    if c.get("nebulosa") and c.get("forca_nebulosa", 1) > 0:
        n = _rgb(c["nebulosa"])
        for i in range(7):                              # faixa inclinada, de baixo à esquerda para cima à direita
            cx, cy = 200 + i * 200, 550 - i * 70 + al.uniform(-45, 45)
            cr.save()
            cr.translate(cx, 450)
            cr.rotate(math.radians(-20))
            cr.translate(0, cy - 450)
            cr.scale(al.uniform(220, 380), al.uniform(90, 168))
            g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
            g.add_color_stop_rgba(0, *n, .5 * c.get("forca_nebulosa", 1))
            g.add_color_stop_rgba(1, *n, 0)
            cr.set_source(g)
            cr.arc(0, 0, 1, 0, math.tau)
            cr.fill()
            cr.restore()
    cor = c.get("cor_estrelas", "#e6eeff")
    folga_x, folga_y = max(0, (larg - BASE[0]) / 2), max(0, (alt - BASE[1]) / 2)
    cheio = (1 + 2 * folga_x / BASE[0]) * (1 + 2 * folga_y / BASE[1])
    for _ in range(round(c.get("estrelas", 200) * cheio)):
        x, y = al.uniform(-folga_x, BASE[0] + folga_x), al.uniform(-folga_y, BASE[1] + folga_y)
        a, r = al.uniform(.3, .95), al.choice((.8, .8, 1, 1, 1.3, 1.3, 1.8, 2.4))
        if piscam is not None and r >= 1.8 and len(piscam) < 60:
            piscam.append(("ponto", *cr.user_to_device(x, y), r * k, cor, a))
            continue
        cr.set_source_rgba(*_rgb(cor), a)
        cr.arc(x, y, r, 0, math.tau)
        cr.fill()
    for _ in range(9 if c.get("estrelas", 200) else 0):
        x, y, r = al.uniform(150, 1550), al.uniform(35, 520), al.choice((7, 7, 10, 14))
        if piscam is not None:
            piscam.append(("estrela", *cr.user_to_device(x, y), r * k, cor, .9))
            continue
        _estrela4(cr, x, y, r, cor, .9)
    return _granular(_pil(s).convert("RGB"), c.get("semente", 1)).convert("RGBA")


def _exemplo(q: Quadro):
    """Paisagem do modelo "Minha imagem" enquanto a pessoa não escolhe a dela."""
    s, cr = _superficie(q.W, q.H)
    _degrade(cr, ("#f6b28d", "#d96f8c", "#4c3a7c"), .55, q.H)
    cr.scale(q.fundo, q.fundo)
    cr.translate((q.W / q.fundo - BASE[0]) / 2, (q.H / q.fundo - BASE[1]) / 2)
    cr.set_source_rgb(*_rgb("#ffe9c0"))
    cr.arc(430, 430, 95, 0, math.tau)
    cr.fill()
    for cor, pontos in (("#6a4a86", ((0, 620), (260, 450), (470, 590), (760, 400), (1050, 600), (1300, 470), (1600, 610))),
                        ("#2f2559", ((0, 740), (330, 600), (700, 750), (1080, 640), (1600, 760)))):
        cr.move_to(0, BASE[1])
        for p in pontos:
            cr.line_to(*p)
        cr.line_to(*BASE)
        cr.close_path()
        cr.set_source_rgb(*_rgb(cor))
        cr.fill()
    return _granular(_pil(s).convert("RGB"), 1).convert("RGBA")


def _arquivo_da(c: dict) -> Path:
    p = Path(c["arquivo"]).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"a imagem {p.name} não está mais no lugar")
    return p


def _foto(c: dict, q: Quadro):
    from PIL import Image, ImageOps
    im = ImageOps.fit(sc._abrir_rgb(_arquivo_da(c)), (q.W, q.H), Image.LANCZOS).convert("RGBA") if c.get("arquivo") else _exemplo(q)
    return ImageOps.mirror(im) if c.get("espelhar") else im


def _marca_arquivo(c: dict) -> Path:
    p = sc.DADOS / "papeis/marca" / f"{c['arte'] if c.get('arte') in MARCAS else 'completa'}.webp"
    if not p.is_file():
        raise FileNotFoundError("não achei a marca do Sidera")
    return p


def graos(c: dict) -> list[tuple[float, float, float, float, bool]]:
    """(x, y, raio, força, grande) de cada ponto da poeira, na base 1600x900."""
    al, n, r = random.Random(c.get("semente", 1)), c.get("quantidade", 70), []
    for i in range(n):
        grande = i < n // 9
        x, y = al.uniform(0, BASE[0]), BASE[1] * (1 - al.random() ** 1.5)       # mais embaixo que em cima
        r.append((x, y, *((al.uniform(28, 70), al.uniform(.05, .14)) if grande else (al.uniform(2, 7), al.uniform(.35, .9))), grande))
    return r


def _poeira(c: dict, q: Quadro):
    """Pontos de luz macios e alguns brilhos grandes e fracos, espalhados pela tela."""
    import cairo
    s, cr = _superficie(q.W, q.H)
    cr.scale(q.W / BASE[0], q.H / BASE[1])
    ax, ay = q.fundo * BASE[0] / q.W, q.fundo * BASE[1] / q.H       # desfaz o esticado: os pontos continuam redondos
    cor = _rgb(c.get("cor", "#ffe3a3"))
    for x, y, r, a, grande in graos(c):
        cr.save()
        cr.translate(x, y)
        cr.scale(r * ax, r * ay)
        g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
        g.add_color_stop_rgba(0, *cor, a)
        g.add_color_stop_rgba(.35, *cor, a * (.8 if grande else .45))
        g.add_color_stop_rgba(1, *cor, 0)
        cr.set_source(g)
        cr.arc(0, 0, 1, 0, math.tau)
        cr.fill()
        cr.restore()
    return _pil(s)


def _lua(cr, c: dict, q: Quadro):
    import cairo
    r = c["raio"] * q.k
    x, y, cor = q.dentro(q.x(c["x"]), r), q.y(c["y"]), _rgb(c.get("cor", "#e6eeff"))
    g = cairo.RadialGradient(x, y, 0, x, y, r * 2.1)
    g.add_color_stop_rgba(.45, *cor, .45)
    g.add_color_stop_rgba(1, *cor, 0)
    cr.set_source(g)
    cr.arc(x, y, r * 2.1, 0, math.tau)
    cr.fill()
    cr.set_source_rgb(*cor)
    cr.arc(x, y, r, 0, math.tau)
    cr.fill()
    for dx, dy, raio, a in ((-.3, -.25, .17, .4), (.35, .3, .24, .32)):
        cr.set_source_rgba(*_rgb("#a9b8e6"), a)
        cr.arc(x + dx * r, y + dy * r, raio * r, 0, math.tau)
        cr.fill()


def _pontos(c: dict, q: Quadro) -> list[tuple[float, float]]:
    xs = [p[0] for p in c["pontos"]]
    meio = (min(xs) + max(xs)) / 2
    if q.em_pe:                                         # celular: no céu, acima dela
        topo = min(y for _, y in c["pontos"])
        return [(q.W / 2 + (x - meio) * q.k * .8, q.H * .22 + (y - topo) * q.k * .8) for x, y in c["pontos"]]
    cx = q.x(meio)
    return [(cx + (x - meio) * q.k, q.y(y)) for x, y in c["pontos"]]


def _constelacao(cr, c: dict, q: Quadro):
    pts = _pontos(c, q)
    cr.move_to(*pts[0])
    for p in pts[1:]:
        cr.line_to(*p)
    cr.set_source_rgba(*_rgb("#e6eeff"), .5)
    cr.set_line_width(2 * q.k)
    cr.set_line_join(1)
    cr.stroke()
    for p in pts:
        _estrela4(cr, *p, 16 * q.k, c.get("cor", "#f2c14e"), 1)


def _moldura(cr, c: dict, q: Quadro):
    """Arco com um céu próprio; o pé dele passa da borda de baixo."""
    import cairo
    larg, cor = c["largura"] * q.k, _rgb(c.get("cor", "#f2c14e"))
    x, topo, r = q.x(c["x"] + c["largura"] / 2) - larg / 2, q.y(c["y"]), larg / 2
    u = larg / 600                                      # lua e traços acompanham o tamanho do arco
    pe = q.H + 40 * u

    def arco(folga):
        cr.new_path()
        cr.arc(x + r, topo + r, r + folga, math.pi, math.tau)
        cr.line_to(x + larg + folga, pe)
        cr.line_to(x - folga, pe)
        cr.close_path()
    arco(0)
    g = cairo.RadialGradient(x + r, topo + 280 * u, 0, x + r, topo + 280 * u, 520 * u)
    paradas = ((0, "#dfe8ff"), (190 / 520, "#dfe8ff"), (192 / 520, "#4b6fd6"), (1, "#17256b")) if c.get("lua") else ((0, "#4b6fd6"), (1, "#17256b"))
    for p, h in paradas:
        g.add_color_stop_rgb(p, *_rgb(h))
    cr.set_source(g)
    cr.fill()
    arco(-2.5 * u)
    cr.set_source_rgb(*cor)
    cr.set_line_width(5 * u)
    cr.stroke()
    arco(15 * u)
    cr.set_source_rgba(*cor, .53)
    cr.set_line_width(2 * u)
    cr.stroke()


_PESOS = {100: 0, 200: 40, 300: 50, 400: 80, 500: 100, 600: 180, 700: 200, 800: 205, 900: 210}      # CSS → fontconfig


@functools.lru_cache(maxsize=32)
def _arquivo_fonte(familia: str, peso: int) -> tuple[str, int]:
    nome = "".join("\\" + x if x in "\\-:,=" else x for x in familia)
    arq, _, indice = sc.run("fc-match", "-f", "%{file}|%{index}", f"{nome}:weight={_PESOS[peso]}")[1].strip().rpartition("|")
    return arq, int(indice or 0) & 0xFFFF               # os bits altos são a variação, que aqui se escolhe pelo eixo


def _fonte(familia: str, tam: float, peso: int):
    from PIL import ImageFont
    arq, indice = _arquivo_fonte(familia, min(max(round(peso / 100) * 100, 100), 900))
    f = ImageFont.truetype(arq, max(1, tam), index=indice)
    try:
        f.set_variation_by_axes([min(max(peso, e["minimum"]), e["maximum"]) if e["name"] == b"Weight" else e["default"] for e in f.get_variation_axes()])
    except (OSError, AttributeError, ValueError):
        pass                                            # fonte sem peso variável
    return f


def fontes() -> list[str]:
    """Famílias instaladas, sem as de ícones."""
    ok, out = sc.run("fc-list", ":scalable=true", "family")
    nomes = {x.split(",")[0].replace("\\", "").strip() for x in out.splitlines()} if ok else set()
    return sorted((n for n in nomes if n and not any(x in n for x in ("Icon", "Emoji", "Symbols", "Awesome", "glyphs"))), key=sc.simples) or ["Outfit"]


def _medir_texto(c: dict, q: Quadro):
    """(fonte, espaço, x, linha de base, largura) do texto na tela."""
    k = q.k
    f, espaco = _fonte(c.get("fonte", "Outfit"), c["tamanho"] * k, c.get("peso", 300)), c.get("espaco", 0) * k
    largura = f.getlength(c["texto"]) + espaco * (len(c["texto"]) - 1)
    if not q.em_pe:
        return f, espaco, c["x"] * q.W / q.base[0], q.y(c["y"]) + c["tamanho"] * k * 1.07, largura
    if largura > q.W * .86:                             # celular: no alto, longe do rosto dela
        f = _fonte(c.get("fonte", "Outfit"), c["tamanho"] * k * q.W * .86 / largura, c.get("peso", 300))
        espaco *= q.W * .86 / largura
        largura = q.W * .86
    return f, espaco, (q.W - largura) / 2, q.H * .16, largura


def _girada(im, c: dict):
    """Espelha e gira em volta do centro; o resultado cresce para caber."""
    from PIL import Image, ImageOps
    if c.get("espelhar"):
        im = ImageOps.mirror(im)
    return im.rotate(-c["giro"], Image.BICUBIC, expand=True) if c.get("giro") else im


def _texto(c: dict, q: Quadro):
    from PIL import Image, ImageDraw, ImageFilter
    if not c.get("texto", "").strip():
        return None
    f, espaco, x, base, largura = _medir_texto(c, q)
    k, folga = q.k, math.ceil(c["tamanho"] * q.k * .7 + 44 * q.k)
    ox, oy = math.floor(x) - folga, math.floor(base - c["tamanho"] * k * 1.07) - folga
    m = Image.new("L", (math.ceil(largura) + 2 * folga, math.ceil(c["tamanho"] * k * 1.4) + 2 * folga))
    d = ImageDraw.Draw(m)
    if espaco:
        px = x - ox
        for letra in c["texto"]:
            d.text((px, base - oy), letra, 255, f, anchor="ls")
            px += f.getlength(letra) + espaco
    else:
        d.text((x - ox, base - oy), c["texto"], 255, f, anchor="ls")
    im = Image.new("RGBA", m.size)
    if c.get("sombra", True):
        s = Image.new("L", m.size)
        s.paste(m, (0, round(4 * k)))
        im.putalpha(s.filter(ImageFilter.GaussianBlur(12 * k)).point(lambda v: v * .53))
    letras = Image.new("RGBA", m.size, tuple(round(v * 255) for v in _rgb(c.get("cor", "#f4f6ff"))) + (255,))
    letras.putalpha(m)
    im.alpha_composite(letras)
    g = _girada(im, c)
    return g, ox + (im.width - g.width) // 2, oy + (im.height - g.height) // 2


def _solta(c: dict, q: Quadro):
    """Vésper, marca ou imagem com posição própria: gira no tamanho original, reduz uma vez só e põe o brilho em volta."""
    from PIL import Image, ImageFilter
    t = c["tipo"]
    x, y, larg, alt = caixa(c, q)
    if t == "vesper":
        im = figura(c)
    elif t == "marca":
        im = _img(_marca_arquivo(c))
    else:
        im = sc._abrir_rgba(_arquivo_da(c)) if c.get("arquivo") else _exemplo(Quadro(*BASE, []))
    ow, oh = im.size
    im = _girada(im, c)
    tam = (larg, alt) if im.size == (ow, oh) else (max(1, round(im.width * larg / ow)), max(1, round(im.height * larg / ow)))
    if tam != im.size:
        im = im.resize(tam, Image.LANCZOS)
    x, y = x + round((larg - im.width) / 2), y + round((alt - im.height) / 2)
    if c.get("brilho"):
        folga = math.ceil(90 * q.k)
        halo = Image.new("L", (im.width + 2 * folga, im.height + 2 * folga))
        halo.paste(im.getchannel("A"), (folga, folga))
        halo = halo.filter(ImageFilter.GaussianBlur(28 * q.k)).point(lambda v: min(255, v * 1.5) * c["brilho"])
        fundo = Image.new("RGBA", halo.size, tuple(round(v * 255) for v in _rgb(c.get("cor_brilho", "#8fb8ff"))) + (255,))
        fundo.putalpha(halo)
        fundo.alpha_composite(im, (folga, folga))
        im, x, y = fundo, x - folga, y - folga
    return im, x, y


def _desenhada(c: dict, q: Quadro):
    """(imagem, x, y) da camada, sem a transparência dela. None = nada a desenhar."""
    t = c["tipo"]
    if t in ("ceu", "poeira"):
        return {"ceu": _ceu, "poeira": _poeira}[t](c, q), 0, 0
    if inteira(c):
        return _foto(c, q), 0, 0
    if t == "texto":
        return _texto(c, q)
    if t in ("vesper", "marca", "imagem"):
        return _solta(c, q)
    s, cr = _superficie(q.W, q.H)
    if c.get("giro") or c.get("espelhar"):
        x, y, w, h = caixa(c, q)
        cr.translate(x + w / 2, y + h / 2)
        cr.rotate(math.radians(c.get("giro", 0)))
        cr.scale(-1 if c.get("espelhar") else 1, 1)
        cr.translate(-x - w / 2, -y - h / 2)
    {"lua": _lua, "constelacao": _constelacao, "moldura": _moldura}[t](cr, c, q)
    return _pil(s), 0, 0


def _pronta(c: dict, q: Quadro):
    """_desenhada com a transparência. Na prévia, guarda o desenho: arrastar uma camada não refaz as outras."""
    if q.W * q.H > 1_500_000:
        r = _desenhada(c, q)
    else:
        movel = c["tipo"] in ("vesper", "marca", "imagem") and not inteira(c)
        fora = ("x", "y", "opacidade", "trancada") if movel else ("opacidade", "trancada")
        data = _arquivo_da(c).stat().st_mtime_ns if c.get("arquivo") else 0
        chave = json.dumps([{k: v for k, v in c.items() if k not in fora}, q.W, q.H, q.k, q.em_pe, q.foco if q.em_pe else 0, q.normais, q.base, data], sort_keys=True)
        r = _guardadas.pop(chave, None)
        aqui = caixa(c, q) if movel else (0, 0)
        if r is None:
            r = _desenhada(c, q)
            r = r and (r[0], r[1] - aqui[0], r[2] - aqui[1])
        _guardadas[chave] = r
        while len(_guardadas) > 40:
            _guardadas.popitem(last=False)
        r = r and (r[0], r[1] + aqui[0], r[2] + aqui[1])
    if r and c.get("opacidade", 1) < 1:
        im = r[0].copy()
        im.putalpha(im.getchannel("A").point(lambda v: v * c["opacidade"]))
        r = im, r[1], r[2]
    return r


def montar(projeto: dict, W: int, H: int, real=None, faltas: list | None = None):
    """A imagem pronta (PIL, RGB) em W×H, desenhada nesse tamanho. Erros saem com a explicação em português.
    Com `faltas`, a camada que não abre é pulada e o motivo vai para a lista."""
    from PIL import Image
    if not (64 <= W <= 16384 and 64 <= H <= 16384):
        raise ValueError("a medida precisa ficar entre 64 e 16384 pixels")
    q = quadro(projeto, W, H, real)
    tela = Image.new("RGBA", (W, H), "#070b18")
    for c in projeto["camadas"]:
        if c.get("oculta"):
            continue
        try:
            r = _pronta(c, q)
        except (OSError, ValueError) as e:
            if faltas is None:
                raise
            faltas.append(str(e))
            continue
        if not r:
            continue
        im, x, y = r
        x0, y0, x1, y1 = max(0, -x), max(0, -y), min(im.width, W - x), min(im.height, H - y)
        if x1 > x0 and y1 > y0:
            tela.alpha_composite(im if (x0, y0, x1, y1) == (0, 0, *im.size) else im.crop((x0, y0, x1, y1)), (x + x0, y + y0))
    return tela.convert("RGB")


def avisos(projeto: dict, W: int, H: int) -> list[str]:
    """O que a pessoa precisa saber antes de usar nesse tamanho."""
    q, r = quadro(projeto, W, H), []
    if q.limitado:
        r.append("A Vésper está no tamanho máximo sem borrar.")
    for c in projeto["camadas"]:
        if c["tipo"] in ("imagem", "cenario") and c.get("arquivo") and not c.get("oculta"):
            try:
                w, h = original(c)
                _, _, larg, alt = caixa(c, q)
            except OSError:
                continue
            if w < larg - 1 or h < alt - 1:
                r.append(f"Sua imagem ({w}×{h}) é menor que o espaço dela ({round(larg)}×{round(alt)}) e será ampliada: pode ficar borrada.")
    return r


# ================================================================ modelos
def _conf() -> dict:
    try:
        d = json.loads(CONF.read_text())
    except (OSError, json.JSONDecodeError):
        d = {}
    return {"trocas": {}, "anterior": {}, "bloqueio_anterior": {}, "projetos": {}, "animacao": "parado", "bateria": "parar", "video": "", "video_som": False, "janelas": "parar", "troca": {}} | (d if isinstance(d, dict) else {})


def _gravar(d: dict) -> None:
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(CONF)


def modelos() -> list[tuple[str, str]]:
    return [(m["id"], m["nome"]) for m in json.loads(MODELOS.read_text())["modelos"]]


def _camada(camadas: list[dict], tipo: str) -> dict | None:
    return next((c for c in camadas if c["tipo"] == tipo and c.get("versao") != "chibi"), None)


def modelo(ident: str, original: bool = False) -> dict:
    """O projeto do modelo, já com a roupa, a expressão, o texto e a imagem que a pessoa trocou."""
    p = copy.deepcopy(next(m for m in json.loads(MODELOS.read_text())["modelos"] if m["id"] == ident))
    troca = {} if original else atualizar(_conf()["trocas"].get(ident, {}))
    cat = catalogo()
    ela, texto, foto = (_camada(p["camadas"], t) for t in ("vesper", "texto", "imagem"))
    if ela and troca.get("roupa") in cat["roupas"] and troca["roupa"] != ela["roupa"]:
        ela["roupa"] = troca["roupa"]
        ela.pop("acessorios", None)                     # passam a valer os que a roupa nova pede
    if ela and troca.get("cabelo") in dict(CABELOS) and troca["cabelo"] != ela.get("cabelo", "longo"):
        ela["cabelo"] = troca["cabelo"]
    if ela and troca.get("expressao") in cat["rostos"]:
        ela["expressao"] = troca["expressao"]
    if texto and "texto" in troca:
        texto["texto"] = troca["texto"]
    if foto and troca.get("imagem"):
        foto["arquivo"] = troca["imagem"]
    return p


def escolhas(ident: str) -> dict:
    """O que dá para trocar neste modelo e o valor de agora: roupa, cabelo, expressao, texto, imagem."""
    cs = modelo(ident)["camadas"]
    ela, texto, foto = (_camada(cs, t) for t in ("vesper", "texto", "imagem"))
    return (({"roupa": ela["roupa"], "cabelo": ela.get("cabelo", "longo"), "expressao": ela.get("expressao", "neutra")} if ela else {})
            | ({"texto": texto["texto"]} if texto else {}) | ({"imagem": foto.get("arquivo")} if foto else {}))


def trocar(ident: str, **novos) -> None:
    """Guarda a troca num modelo. O modelo original não muda."""
    with _trava():
        d = _conf()
        d["trocas"].setdefault(ident, {}).update(novos)
        _gravar(d)


def restaurar(ident: str) -> None:
    with _trava():
        d = _conf()
        d["trocas"].pop(ident, None)
        _gravar(d)


def mudou(ident: str) -> bool:
    return modelo(ident) != modelo(ident, original=True)


def projeto(x) -> dict:
    """Modelo (id), projeto salvo em Meus (id) ou o próprio projeto."""
    if isinstance(x, dict):
        return x
    if x in dict(modelos()):
        return modelo(x)
    import sidera_papeis_livre as livre
    return livre.abrir(x)


def _id(x) -> str:
    return x.get("id") or "livre" if isinstance(x, dict) else x


def _marca(projeto: dict, W: int, H: int) -> str:
    """Impressão digital do que entra na imagem: projeto, tamanho e a data dos arquivos usados."""
    raiz, cat, datas = pasta_arte(), catalogo(), []
    for c in projeto["camadas"]:
        if c.get("arquivo"):
            datas.append(Path(c["arquivo"]).expanduser())
        if c["tipo"] == "vesper" and raiz:
            datas += [raiz / "camadas" / x for x in (cat["roupas"].get(c.get("roupa")) and corpo_da(c, cat), cat["rostos"].get(c.get("expressao"), {}).get("base")) if x]
            datas += [raiz / f"personagem/chibi/{c.get('pose')}.webp"]
    vistos = [p.stat().st_mtime_ns if p.is_file() else 0 for p in datas]
    codigo = Path(__file__).stat().st_mtime_ns
    return hashlib.sha1(json.dumps([projeto["camadas"], projeto.get("base"), W, H, str(raiz), vistos, codigo], sort_keys=True).encode()).hexdigest()[:12]


def miniatura(qual, largura: int = 480) -> Path:
    """Miniatura do modelo ou do projeto como ele está agora, montada de verdade e guardada em cache."""
    p, ident = projeto(qual), _id(qual)
    alt = round(largura * 9 / 16)
    if p.get("base") and p["base"][0] < p["base"][1]:
        largura, alt = alt * 9 // 16, alt
    dst = sc.CACHE / "papeis" / f"{ident}-{_marca(p, largura, alt)}.png"
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        for velho in dst.parent.glob(f"{ident}-*.png"):
            velho.unlink(missing_ok=True)
        _salvar(montar(p, largura, alt, faltas=None if ident in dict(modelos()) else []), dst)
    return dst


def _salvar(im, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f".{dst.stem}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        im.save(tmp, "PNG", compress_level=3)
        tmp.replace(dst)
    finally:
        tmp.unlink(missing_ok=True)


# ================================================================ usar, voltar e salvar
def telas() -> list[tuple[str, int, int]]:
    """(nome, largura, altura) de cada monitor ligado, em pixels de verdade; o que está em foco vem primeiro."""
    ok, out = sc.run("umbriel", "outputs", "--json")
    try:
        saidas = [o for o in json.loads(out) if o.get("enabled")] if ok else []
    except json.JSONDecodeError:
        saidas = []
    r = []
    for o in sorted(saidas, key=lambda o: not o.get("focused")):
        m = next((m for m in o.get("modes", []) if m.get("current")), None)
        if m:
            deitada = o.get("transform", "normal").replace("flipped-", "") not in ("90", "270")
            r.append((o["name"], *((m["width"], m["height"]) if deitada else (m["height"], m["width"]))))
    return r or [(sc.SAIDA, 1920, 1080)]


def _papeis_agora(nomes: list[str]) -> dict[str, str]:
    """O papel de cada monitor e, em "", o geral."""
    r = {}
    for n in ["", *nomes]:
        ok, out = sc.nmsg("wallpaper-get", *([n] if n else []))
        if ok and out.strip():
            r[n] = out.strip()
    return r


def _por(saida: str, arq: str) -> tuple[bool, str]:
    return sc.nmsg("wallpaper-set", *([saida] if saida else []), arq)


def _limpar(d: dict) -> None:
    """Apaga da pasta AREA (só imagens feitas aqui) o que não está em uso nem guardado para voltar."""
    usados = set(d["anterior"].values()) | set(_papeis_agora([n for n, *_ in telas()]).values())
    usados |= {d["bloqueio_anterior"].get("wallpaper"), sc.cfg_get("lockscreen.wallpaper"), *(d["troca"].get("antes") or {}).values()}
    guardados = ""                                      # "Meu atual" do bloqueio e os perfis também podem apontar para cá
    for arq in [sc.BLOQUEIO_CONF, *(p for p in (sc.CFG / "sidera" / "perfis").rglob("*") if p.is_file())]:
        try:
            guardados += arq.read_text(errors="replace")
        except OSError:
            continue
    for p in AREA.glob("*.png"):
        if str(p) not in usados and p.name not in guardados:
            p.unlink(missing_ok=True)
    sobra = [a for a in d["projetos"] if not Path(a).is_file()]
    if sobra:
        d["projetos"] = {a: p for a, p in d["projetos"].items() if a not in sobra}
        _gravar(d)


def usar(qual, saida: str = "", sozinho: bool = False) -> sc.Resultado:
    """Monta na resolução de cada monitor e aplica pelo Noctalia. saida "" = todos. sozinho = troca automática (sem commit)."""
    ligadas = telas()
    alvo = [t for t in ligadas if not saida or t[0] == saida]
    if not alvo:
        return False, f"o monitor {saida} não está ligado"
    prontos = {}
    try:
        p, ident = projeto(qual), _id(qual)
        for nome, W, H in alvo:
            arq = AREA / f"{ident}-{W}x{H}-{_marca(p, W, H)}.png"
            if not arq.exists():
                _salvar(montar(p, W, H), arq)
            prontos[nome] = str(arq)
    except (OSError, ValueError, ImportError) as e:
        return False, f"não consegui montar: {e}"
    with _trava():
        antes = _papeis_agora([n for n, *_ in ligadas])
        if not antes:
            return False, "não consegui ler o papel de parede atual; nada foi mudado"
        ordem = ([] if saida else [("", prontos[alvo[0][0]])]) + list(prontos.items())
        for nome, arq in ordem:                         # o geral primeiro: vale para um monitor que for ligado depois
            ok, out = _por(nome, arq)
            if not ok:
                _repor(antes)
                return False, f"o Noctalia recusou: {out}. Voltei ao que estava."
        d = _conf()
        d["projetos"] |= {a: {k: v for k, v in p.items() if k != "id"} for a in prontos.values()}      # a animação lê daqui
        if any(antes.get(n) != a for n, a in prontos.items()):
            d["anterior"] = antes
        _gravar(d)
        _limpar(d)
    if sozinho:
        return True, p["nome"]
    return True, sc.commit(f"Papel de parede da Vésper: {p['nome']}")


def _repor(papeis: dict[str, str]) -> tuple[bool, str]:
    for nome in sorted(papeis):                         # "" primeiro
        ok, out = _por(nome, papeis[nome])
        if not ok:
            return False, out
    return True, ""


def pode_voltar() -> bool:
    ant = _conf()["anterior"]
    return bool(ant) and all(Path(p).is_file() for p in ant.values())


def voltar() -> sc.Resultado:
    """Devolve o papel que estava antes. Usar de novo desfaz a volta."""
    with _trava():
        d = _conf()
        ligadas = [n for n, *_ in telas()]
        alvo = {n: p for n, p in d["anterior"].items() if not n or n in ligadas}
        if not alvo:
            return False, "não há papel anterior guardado"
        sumiu = next((p for p in alvo.values() if not Path(p).is_file()), None)
        if sumiu:
            return False, f"o papel anterior não está mais no lugar: {Path(sumiu).name}"
        agora = _papeis_agora(ligadas)
        ok, out = _repor(alvo)
        if not ok:
            _repor(agora)
            return False, f"erro: {out}"
        d["anterior"] = agora
        _gravar(d)
    return True, sc.commit("Papel de parede: voltou ao de antes")


# ---- tela de bloqueio: um fundo só, na resolução do monitor em foco. Relógio, senha e estilo não mudam.
_CHAVES_BLOQUEIO = ("wallpaper", "blurred_desktop")


def _bloqueio_agora() -> dict | None:
    r = {"wallpaper": sc.cfg_get("lockscreen.wallpaper"), "blurred_desktop": sc.cfg_get("lockscreen.blurred_desktop") == "true"}
    return r if sc.nmsg("config-get", "lockscreen.blurred_desktop")[0] else None


def _por_bloqueio(d: dict) -> tuple[bool, str]:
    for k in _CHAVES_BLOQUEIO:
        ok, out = sc.cfg_set(f"lockscreen.{k}", d[k])
        if not ok:
            return False, out
    return True, ""


def usar_bloqueio(qual) -> sc.Resultado:
    """Monta e põe como fundo da tela de bloqueio."""
    try:
        p, (_, W, H) = projeto(qual), telas()[0]
        arq = AREA / f"bloqueio-{_id(qual)}-{W}x{H}-{_marca(p, W, H)}.png"
        if not arq.exists():
            _salvar(montar(p, W, H), arq)
    except (OSError, ValueError, ImportError) as e:
        return False, f"não consegui montar: {e}"
    with _trava():
        antes = _bloqueio_agora()
        if antes is None:
            return False, "não consegui ler o fundo do bloqueio; nada foi mudado"
        ok, out = _por_bloqueio({"wallpaper": str(arq), "blurred_desktop": False})      # com as janelas desfocadas, o fundo não apareceria
        if not ok:
            _por_bloqueio(antes)
            return False, f"o Noctalia recusou: {out}. Voltei ao que estava."
        if antes["wallpaper"] != str(arq):
            d = _conf()
            d["bloqueio_anterior"] = antes
            _gravar(d)
            _limpar(d)
    try:
        desfoque = float(sc.cfg_get("lockscreen.blur_intensity") or 0)
    except ValueError:
        desfoque = 0
    dica = f" O bloqueio está com {round(desfoque * 100)}% de desfoque: mude em Tela de bloqueio." if desfoque > 0 else ""
    return True, sc.commit(f"Tela de bloqueio da Vésper: {p['nome']}") + dica


def pode_voltar_bloqueio() -> bool:
    p = _conf()["bloqueio_anterior"]
    return bool(p) and (not p["wallpaper"] or Path(p["wallpaper"]).is_file())


def voltar_bloqueio() -> sc.Resultado:
    """Devolve o fundo que o bloqueio tinha. Usar de novo desfaz a volta."""
    with _trava():
        d = _conf()
        if not d["bloqueio_anterior"]:
            return False, "não há fundo de bloqueio anterior guardado"
        if not pode_voltar_bloqueio():
            return False, f"o fundo anterior não está mais no lugar: {Path(d['bloqueio_anterior']['wallpaper']).name}"
        agora = _bloqueio_agora()
        if agora is None:
            return False, "não consegui ler o fundo do bloqueio; nada foi mudado"
        ok, out = _por_bloqueio(d["bloqueio_anterior"])
        if not ok:
            _por_bloqueio(agora)
            return False, f"erro: {out}"
        d["bloqueio_anterior"] = agora
        _gravar(d)
    return True, sc.commit("Tela de bloqueio: voltou ao fundo de antes")


def medida(texto: str) -> tuple[int, int]:
    """"2560x1440" → (2560, 1440)."""
    partes = texto.lower().replace("×", "x").split("x")
    try:
        w, h = (int(p) for p in partes)
    except ValueError:
        raise ValueError("escreva a medida como 2560x1440") from None
    if not (64 <= w <= 16384 and 64 <= h <= 16384):
        raise ValueError("a medida precisa ficar entre 64 e 16384 pixels")
    return w, h


def nome_sugerido(qual, W: int, H: int) -> str:
    return f"Vésper — {projeto(qual)['nome'].replace('/', '-')} {W}x{H}.png"


def salvar(qual, destino: Path, W: int, H: int) -> sc.Resultado:
    """Só grava o arquivo; não muda a área de trabalho."""
    destino = destino.expanduser()
    if destino.suffix.lower() != ".png":
        destino = destino.with_name(destino.name + ".png")
    try:
        if shutil.disk_usage(next(p for p in destino.parents if p.exists())).free < W * H * 4:
            return False, "não há espaço no disco para salvar a imagem"
        _salvar(montar(projeto(qual), W, H), destino)
    except (OSError, ValueError, ImportError) as e:
        return False, f"não consegui salvar: {e}"
    return True, f"Imagem salva: {sc.curto(destino)} ({W}×{H})"
