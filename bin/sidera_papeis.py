"""Papéis de parede da Vésper montados por camadas (app e TUI só chamam daqui).

Um projeto é {"nome", "camadas": [...]} na base 1600x900 de papeis/modelos.json. `montar` desenha direto no tamanho pedido.
Só usa os DESENHOS dela (pasta de arte): nada do serviço, da IA ou do aplicativo da Vésper.
"""
import copy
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
MODELOS = sc.DADOS / "papeis" / "modelos.json"
CONF = sc.CFG / "sidera" / "papeis.json"                # trocas da pessoa em cada modelo e o papel anterior
_LOCAL = Path(os.environ.get("XDG_DATA_HOME") or sc.HOME / ".local/share")
AREA = _LOCAL / "sidera" / "papeis"                     # imagens aplicadas na área de trabalho
CENARIOS = (sc.DADOS / "papeis" / "cenarios", _LOCAL / "sidera" / "cenarios")
CELULAR = (1080, 2400)
_trava = threading.Lock()


# ================================================================ arte
def pasta_arte() -> Path | None:
    """A arte fica num lugar só: SIDERA_ARTE_VESPER, o pacote sidera-arte-vesper (da pessoa ou do sistema) ou o clone vizinho da Vésper."""
    for p in (os.environ.get("SIDERA_ARTE_VESPER"), _LOCAL / "sidera-arte-vesper", "/usr/share/sidera-arte-vesper",
              sc.REPO.resolve().parent / "sidera-vesper" / "assets"):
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
    d["rostos"] = {"neutra": d["rostos"].get("neutra", {})} | {k: r for k, r in d["rostos"].items() if tem(r.get("base"))}
    d["acessorios"] = {k: a for k, a in d["acessorios"].items() if tem(a.get("arquivo"))}
    d["chibi"] = [p for p in d["chibi"] if (raiz / f"personagem/chibi/{p}.webp").is_file()]
    return d


_NOMES = {"yandere_riso": "Yandere, rindo", "yandere": "Yandere", "envergonhada": "Envergonhada"}


def roupas() -> list[tuple[str, str]]:
    return [(k, r["nome"]) for k, r in catalogo()["roupas"].items()]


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
    pecas = [cat["roupas"][roupa]["corpo"]]
    if cara != "neutra":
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
class Quadro:
    """Leva a base 1600x900 para W×H: o fundo cobre tudo; as figuras não esticam e continuam apoiadas embaixo."""

    def __init__(self, W: int, H: int, camadas: list[dict]):
        self.W, self.H = W, H
        kx, ky = W / BASE[0], H / BASE[1]
        self.fundo = max(kx, ky)
        delas = [c for c in camadas if c["tipo"] == "vesper"]
        self.em_pe = W < H
        if self.em_pe:
            maior = max((c["largura"] for c in delas if c.get("versao") != "chibi"), default=700)
            k = min(W / maior * 0.98, H / BASE[1])
        else:
            k = ky if kx >= ky else math.sqrt(kx * ky)
        self.ideal = k
        for c in delas:                                 # o desenho nunca passa de 100% dos pixels dele
            k = min(k, (1254 if c.get("versao") == "chibi" else 1024) / c["largura"])
        self.k = k
        normais = [c for c in delas if c.get("versao") != "chibi"] or delas
        self.normais = any(c.get("versao") != "chibi" for c in delas)
        self.foco = normais[0]["x"] + normais[0]["largura"] / 2 if normais else BASE[0] / 2

    @property
    def limitado(self) -> bool:
        """O desenho ficou menor que o do modelo, para não borrar."""
        return self.k < self.ideal - 1e-6

    def x(self, cx: float) -> float:
        """Centro horizontal. Em pé, tudo se junta em volta dela; deitado, mantém a fração da tela."""
        return self.W / 2 + (cx - self.foco) * self.k if self.em_pe else cx * self.W / BASE[0]

    def y(self, y: float) -> float:
        return self.H - (BASE[1] - y) * self.k

    def dentro(self, cx: float, meia: float) -> float:
        """Em pé, puxa para dentro da tela o que ficaria cortado de lado."""
        m = meia + self.W * 0.04
        return min(max(cx, m), self.W - m) if self.em_pe and 2 * m <= self.W else cx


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


def _ceu(c: dict, q: Quadro):
    import cairo
    s, cr = _superficie(q.W, q.H)
    _degrade(cr, c["cores"], .6, q.H)
    k = q.fundo
    larg, alt = q.W / k, q.H / k                       # a parte da base que aparece
    cr.scale(k, k)
    cr.translate((larg - BASE[0]) / 2, (alt - BASE[1]) / 2)
    al = random.Random(c.get("semente", 1))
    if c.get("nebulosa"):
        n = _rgb(c["nebulosa"])
        for i in range(7):                              # faixa inclinada, de baixo à esquerda para cima à direita
            cx, cy = 200 + i * 200, 550 - i * 70 + al.uniform(-45, 45)
            cr.save()
            cr.translate(cx, 450)
            cr.rotate(math.radians(-20))
            cr.translate(0, cy - 450)
            cr.scale(al.uniform(220, 380), al.uniform(90, 168))
            g = cairo.RadialGradient(0, 0, 0, 0, 0, 1)
            g.add_color_stop_rgba(0, *n, .5)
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
        cr.set_source_rgba(*_rgb(cor), al.uniform(.3, .95))
        cr.arc(x, y, al.choice((.8, .8, 1, 1, 1.3, 1.3, 1.8, 2.4)), 0, math.tau)
        cr.fill()
    for _ in range(9 if c.get("estrelas", 200) else 0):
        _estrela4(cr, al.uniform(150, 1550), al.uniform(35, 520), al.choice((7, 7, 10, 14)), cor, .9)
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


def _foto(c: dict, q: Quadro):
    from PIL import Image, ImageOps
    if not c.get("arquivo"):
        return _exemplo(q)
    p = Path(c["arquivo"]).expanduser()
    if not p.is_file():
        raise FileNotFoundError(f"a imagem {p.name} não está mais no lugar")
    return ImageOps.fit(sc._abrir_rgb(p), (q.W, q.H), Image.LANCZOS).convert("RGBA")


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


def _constelacao(cr, c: dict, q: Quadro):
    xs = [p[0] for p in c["pontos"]]
    meio = (min(xs) + max(xs)) / 2
    cx = q.dentro(q.x(meio), (max(xs) - min(xs)) / 2 * q.k)
    pts = [(cx + (x - meio) * q.k, q.y(y)) for x, y in c["pontos"]]
    if q.em_pe:                                         # celular: no céu, acima dela
        cx, topo = q.W / 2, min(y for _, y in c["pontos"])
        pts = [(cx + (x - meio) * q.k * .8, q.H * .22 + (y - topo) * q.k * .8) for x, y in c["pontos"]]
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
    pe = q.H + 40 * q.k

    def arco(folga):
        cr.new_path()
        cr.arc(x + r, topo + r, r + folga, math.pi, math.tau)
        cr.line_to(x + larg + folga, pe)
        cr.line_to(x - folga, pe)
        cr.close_path()
    arco(0)
    g = cairo.RadialGradient(x + r, topo + 280 * q.k, 0, x + r, topo + 280 * q.k, 520 * q.k)
    paradas = ((0, "#dfe8ff"), (190 / 520, "#dfe8ff"), (192 / 520, "#4b6fd6"), (1, "#17256b")) if c.get("lua") else ((0, "#4b6fd6"), (1, "#17256b"))
    for p, h in paradas:
        g.add_color_stop_rgb(p, *_rgb(h))
    cr.set_source(g)
    cr.fill()
    arco(-2.5 * q.k)
    cr.set_source_rgb(*cor)
    cr.set_line_width(5 * q.k)
    cr.stroke()
    arco(15 * q.k)
    cr.set_source_rgba(*cor, .53)
    cr.set_line_width(2 * q.k)
    cr.stroke()


@functools.lru_cache(maxsize=16)
def _arquivo_fonte(familia: str) -> str:
    return sc.run("fc-match", "-f", "%{file}", familia)[1].strip()


def _fonte(familia: str, tam: float, peso: int):
    from PIL import ImageFont
    f = ImageFont.truetype(_arquivo_fonte(familia), max(1, tam))
    try:
        f.set_variation_by_axes([peso])
    except (OSError, AttributeError, ValueError):
        pass                                            # fonte sem peso variável
    return f


def _texto(tela, c: dict, q: Quadro):
    from PIL import Image, ImageDraw, ImageFilter
    if not c.get("texto", "").strip():
        return
    k = q.k
    f, espaco = _fonte(c.get("fonte", "Outfit"), c["tamanho"] * k, c.get("peso", 300)), c.get("espaco", 0) * k
    largura = f.getlength(c["texto"]) + espaco * (len(c["texto"]) - 1)
    if q.em_pe:                                         # celular: no alto, longe do rosto dela
        if largura > q.W * .86:
            f = _fonte(c.get("fonte", "Outfit"), c["tamanho"] * k * q.W * .86 / largura, c.get("peso", 300))
            espaco *= q.W * .86 / largura
            largura = q.W * .86
        x, base = (q.W - largura) / 2, q.H * .16
    else:
        x, base = c["x"] * q.W / BASE[0], q.y(c["y"]) + c["tamanho"] * k * 1.07
    m = Image.new("L", tela.size)
    d = ImageDraw.Draw(m)
    if espaco:
        px = x
        for letra in c["texto"]:
            d.text((px, base), letra, 255, f, anchor="ls")
            px += f.getlength(letra) + espaco
    else:
        d.text((x, base), c["texto"], 255, f, anchor="ls")
    if c.get("sombra", True):
        s = Image.new("L", tela.size)
        s.paste(m, (0, round(4 * k)))
        s = s.filter(ImageFilter.GaussianBlur(12 * k)).point(lambda v: v * .53)
        tela.paste((0, 0, 0, 255), (0, 0), s)
    tela.paste(tuple(round(v * 255) for v in _rgb(c.get("cor", "#f4f6ff"))) + (255,), (0, 0), m)


def _vesper(tela, c: dict, q: Quadro):
    from PIL import Image
    ela = figura(c)
    flutua = q.em_pe and c.get("versao") == "chibi" and q.normais
    larg = min(round(c["largura"] * q.k * (.62 if flutua else 1)), ela.width)
    alt = round(ela.height * larg / ela.width)
    cx = q.x(c["x"] + c["largura"] / 2)
    x, y = round(cx - larg / 2), round(q.y(c["y"]))
    if flutua:                                          # celular: a chibi vai para o céu, em vez de cobrir a outra
        x, y = round(q.W * .38 - larg / 2), round(q.H * .3 - alt / 2)
    if (larg, alt) != ela.size:
        ela = ela.resize((larg, alt), Image.LANCZOS)
    x0, y0, x1, y1 = max(0, -x), max(0, -y), min(larg, q.W - x), min(alt, q.H - y)
    if x1 > x0 and y1 > y0:
        tela.alpha_composite(ela.crop((x0, y0, x1, y1)), (x + x0, y + y0))


def montar(projeto: dict, W: int, H: int):
    """A imagem pronta (PIL, RGB) em W×H, desenhada nesse tamanho. Erros saem com a explicação em português."""
    from PIL import Image
    if not (64 <= W <= 16384 and 64 <= H <= 16384):
        raise ValueError("a medida precisa ficar entre 64 e 16384 pixels")
    q = Quadro(W, H, projeto["camadas"])
    tela = Image.new("RGBA", (W, H), "#070b18")
    for c in projeto["camadas"]:
        t = c["tipo"]
        if t == "ceu":
            tela = _ceu(c, q)
        elif t in ("imagem", "cenario"):
            tela = _foto(c, q)
        elif t in ("lua", "constelacao", "moldura"):
            s, cr = _superficie(W, H)
            {"lua": _lua, "constelacao": _constelacao, "moldura": _moldura}[t](cr, c, q)
            tela.alpha_composite(_pil(s))
        elif t == "vesper":
            _vesper(tela, c, q)
        elif t == "texto":
            _texto(tela, c, q)
    return tela.convert("RGB")


def avisos(projeto: dict, W: int, H: int) -> list[str]:
    """O que a pessoa precisa saber antes de usar nesse tamanho."""
    q, r = Quadro(W, H, projeto["camadas"]), []
    if q.limitado:
        r.append("A Vésper está no tamanho máximo sem borrar.")
    for c in projeto["camadas"]:
        if c["tipo"] in ("imagem", "cenario") and c.get("arquivo"):
            try:
                w, h = sc.tamanho_imagem(Path(c["arquivo"]).expanduser())
            except OSError:
                continue
            if w < W or h < H:
                r.append(f"Sua imagem ({w}×{h}) é menor que a tela ({W}×{H}) e será ampliada: pode ficar borrada.")
    return r


# ================================================================ modelos
def _conf() -> dict:
    try:
        d = json.loads(CONF.read_text())
    except (OSError, json.JSONDecodeError):
        d = {}
    return {"trocas": {}, "anterior": {}} | (d if isinstance(d, dict) else {})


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
    troca = {} if original else _conf()["trocas"].get(ident, {})
    cat = catalogo()
    ela, texto, foto = (_camada(p["camadas"], t) for t in ("vesper", "texto", "imagem"))
    if ela and troca.get("roupa") in cat["roupas"] and troca["roupa"] != ela["roupa"]:
        ela["roupa"] = troca["roupa"]
        ela.pop("acessorios", None)                     # passam a valer os que a roupa nova pede
    if ela and troca.get("expressao") in cat["rostos"]:
        ela["expressao"] = troca["expressao"]
    if texto and "texto" in troca:
        texto["texto"] = troca["texto"]
    if foto and troca.get("imagem"):
        foto["arquivo"] = troca["imagem"]
    return p


def escolhas(ident: str) -> dict:
    """O que dá para trocar neste modelo e o valor de agora: roupa, expressao, texto, imagem."""
    cs = modelo(ident)["camadas"]
    ela, texto, foto = (_camada(cs, t) for t in ("vesper", "texto", "imagem"))
    return (({"roupa": ela["roupa"], "expressao": ela.get("expressao", "neutra")} if ela else {})
            | ({"texto": texto["texto"]} if texto else {}) | ({"imagem": foto.get("arquivo")} if foto else {}))


def trocar(ident: str, **novos) -> None:
    """Guarda a troca num modelo. O modelo original não muda."""
    with _trava:
        d = _conf()
        d["trocas"].setdefault(ident, {}).update(novos)
        _gravar(d)


def restaurar(ident: str) -> None:
    with _trava:
        d = _conf()
        d["trocas"].pop(ident, None)
        _gravar(d)


def mudou(ident: str) -> bool:
    return modelo(ident) != modelo(ident, original=True)


def _marca(projeto: dict, W: int, H: int) -> str:
    """Impressão digital do que entra na imagem: projeto, tamanho e a data dos arquivos usados."""
    raiz, cat, datas = pasta_arte(), catalogo(), []
    for c in projeto["camadas"]:
        if c.get("arquivo"):
            datas.append(Path(c["arquivo"]).expanduser())
        if c["tipo"] == "vesper" and raiz:
            datas += [raiz / "camadas" / x for x in (cat["roupas"].get(c.get("roupa"), {}).get("corpo"), cat["rostos"].get(c.get("expressao"), {}).get("base")) if x]
    vistos = [p.stat().st_mtime_ns if p.is_file() else 0 for p in datas]
    codigo = Path(__file__).stat().st_mtime_ns
    return hashlib.sha1(json.dumps([projeto["camadas"], W, H, str(raiz), vistos, codigo], sort_keys=True).encode()).hexdigest()[:12]


def miniatura(ident: str, largura: int = 480) -> Path:
    """Miniatura do modelo como ele está agora, montada de verdade e guardada em cache."""
    p = modelo(ident)
    alt = round(largura * 9 / 16)
    dst = sc.CACHE / "papeis" / f"{ident}-{_marca(p, largura, alt)}.png"
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        for velho in dst.parent.glob(f"{ident}-*.png"):
            velho.unlink(missing_ok=True)
        _salvar(montar(p, largura, alt), dst)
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
    for p in AREA.glob("*.png"):
        if str(p) not in usados:
            p.unlink(missing_ok=True)


def usar(ident: str, saida: str = "") -> sc.Resultado:
    """Monta na resolução de cada monitor e aplica pelo Noctalia. saida "" = todos."""
    ligadas = telas()
    alvo = [t for t in ligadas if not saida or t[0] == saida]
    if not alvo:
        return False, f"o monitor {saida} não está ligado"
    p, prontos = modelo(ident), {}
    try:
        for nome, W, H in alvo:
            arq = AREA / f"{ident}-{W}x{H}-{_marca(p, W, H)}.png"
            if not arq.exists():
                _salvar(montar(p, W, H), arq)
            prontos[nome] = str(arq)
    except (OSError, ValueError, ImportError) as e:
        return False, f"não consegui montar: {e}"
    with _trava:
        antes = _papeis_agora([n for n, *_ in ligadas])
        if not antes:
            return False, "não consegui ler o papel de parede atual; nada foi mudado"
        ordem = ([] if saida else [("", prontos[alvo[0][0]])]) + list(prontos.items())
        for nome, arq in ordem:                         # o geral primeiro: vale para um monitor que for ligado depois
            ok, out = _por(nome, arq)
            if not ok:
                _repor(antes)
                return False, f"o Noctalia recusou: {out}. Voltei ao que estava."
        if any(antes.get(n) != a for n, a in prontos.items()):
            d = _conf()
            d["anterior"] = antes
            _gravar(d)
            _limpar(d)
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
    with _trava:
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


def nome_sugerido(ident: str, W: int, H: int) -> str:
    return f"Vésper — {dict(modelos())[ident]} {W}x{H}.png"


def salvar(ident: str, destino: Path, W: int, H: int) -> sc.Resultado:
    """Só grava o arquivo; não muda a área de trabalho."""
    destino = destino.expanduser()
    if destino.suffix.lower() != ".png":
        destino = destino.with_name(destino.name + ".png")
    try:
        if shutil.disk_usage(next(p for p in destino.parents if p.exists())).free < W * H * 4:
            return False, "não há espaço no disco para salvar a imagem"
        _salvar(montar(modelo(ident), W, H), destino)
    except (OSError, ValueError, ImportError) as e:
        return False, f"não consegui salvar: {e}"
    return True, f"Imagem salva: {sc.curto(destino)} ({W}×{H})"
