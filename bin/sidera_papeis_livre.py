"""Modo livre e "Meus" dos Papéis da Vésper: a edição de um projeto por camadas (app e TUI só chamam daqui).

As camadas ficam em ordem de baixo para cima. `campos` diz o que dá para mudar em cada uma; as telas só desenham os controles.
"""
import copy
import json
import math
import random
import secrets
import time
from pathlib import Path

import sidera_comum as sc
import sidera_papeis as sp

MEUS = sp.CONF.parent / "papeis"                        # um .json por projeto salvo
RASCUNHO = MEUS / "rascunho.json"                       # o que estava aberto, mesmo sem salvar
TIPOS = {"vesper": "Vésper", "texto": "Texto", "marca": "Marca do Sidera", "lua": "Lua", "constelacao": "Constelação", "poeira": "Brilho e poeira",
         "moldura": "Moldura", "ceu": "Céu", "cenario": "Cenário", "imagem": "Imagem minha"}
PADRAO = {
    "vesper": {"x": 480, "y": 0, "largura": 640, "versao": "normal", "roupa": "vestido", "cabelo": "longo", "expressao": "neutra", "pose": "parada", "brilho": 0, "cor_brilho": "#8fb8ff"},
    "texto": {"texto": "Seu texto", "x": 190, "y": 400, "tamanho": 84, "peso": 300, "cor": "#f4f6ff", "espaco": 0, "fonte": "Outfit", "sombra": True},
    "marca": {"x": 1240, "y": 90, "largura": 260, "arte": "completa"},
    "lua": {"x": 800, "y": 300, "raio": 150, "cor": "#e6eeff"},
    "constelacao": {"pontos": [[190, 250], [330, 180], [470, 260], [610, 210], [730, 330], [600, 440]], "cor": "#f2c14e"},
    "poeira": {"cor": "#ffe3a3", "quantidade": 70, "semente": 1},
    "moldura": {"x": 500, "y": 40, "largura": 600, "cor": "#f2c14e", "lua": True},
    "ceu": {"cores": ["#060a26", "#17256b", "#4a63c4"], "nebulosa": "#6f7dff", "forca_nebulosa": 1, "cor_estrelas": "#e6eeff", "estrelas": 260, "semente": 3},
    "cenario": {"arquivo": ""},
    "imagem": {"arquivo": "", "solta": False, "x": 560, "y": 200, "largura": 480},
}
COMUNS = {"opacidade": 1, "giro": 0, "espelhar": False, "oculta": False, "trancada": False}
TAMANHO = {"vesper": "largura", "texto": "tamanho", "marca": "largura", "lua": "raio", "constelacao": "largura", "moldura": "largura", "imagem": "largura"}
POSES = {"se_abanando": "Se abanando", "musica": "Ouvindo música", "recebendo_carinho": "Recebendo carinho", "ouvindo": "Escutando"}
CORES_CEU = [(["#060a26", "#17256b", "#4a63c4"], "#6f7dff"), (["#0a0f33", "#2a2f7e", "#7a62c0"], "#6f7dff"), (["#12020a", "#4a0c24", "#a3284a"], "#ff3b62"),
             (["#04121a", "#0b3a4a", "#2a8a8c"], "#5fe0d0"), (["#0a0f33", "#1d2f6e", "#5a6fae"], "#8fa8ff"), (["#140a24", "#4a1f5c", "#d0708c"], "#ff9ec4")]


# ================================================================ validar e adaptar
def _cor(v) -> bool:
    return isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(x in "0123456789abcdefABCDEF" for x in v[1:])


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < 1e5


def validar(p) -> dict:
    """Projeto seguro para abrir: tipo desconhecido sai, valor estragado volta ao padrão, o que falta é completado."""
    p = p if isinstance(p, dict) else {}
    r = {"nome": str(p.get("nome") or "Sem nome")[:80], "camadas": []}
    if tuple(p.get("base") or ()) == sp.BASE_EM_PE:
        r["base"] = list(sp.BASE_EM_PE)
    for c in p.get("camadas") if isinstance(p.get("camadas"), list) else []:
        if not isinstance(c, dict) or c.get("tipo") not in PADRAO:
            continue
        c = sp.atualizar(c)
        n = {"tipo": c["tipo"]}
        for k, pad in (PADRAO[c["tipo"]] | COMUNS).items():
            v = c.get(k, pad)
            if isinstance(pad, bool):
                bom = isinstance(v, bool)
            elif isinstance(pad, (int, float)):
                bom = _numero(v) and (k not in ("largura", "raio", "tamanho") or v >= 8) and (k not in ("estrelas", "quantidade") or 0 <= v <= 4000)
            elif isinstance(pad, list):
                bom = isinstance(v, list) and (len(v) == 3 and all(map(_cor, v)) if k == "cores"
                                               else len(v) > 1 and all(isinstance(q, list) and len(q) == 2 and all(map(_numero, q)) for q in v))
            elif pad.startswith("#"):
                bom = _cor(v)
            else:
                bom = isinstance(v, str)
            n[k] = copy.deepcopy(v if bom else pad)
        n["opacidade"] = min(max(n["opacidade"], 0), 1)
        if isinstance(c.get("acessorios"), list):
            n["acessorios"] = [a for a in c["acessorios"] if isinstance(a, str)]
        r["camadas"].append(n)
    return r


def adaptar(p: dict, W: int, H: int) -> dict:
    """Reescreve posições e tamanhos para o monitor da pessoa: o que se vê não muda, e dali em diante cada camada anda sozinha."""
    q = sp.quadro(p, W, H)
    base = sp.BASE_EM_PE if W < H else sp.BASE
    if q.base == base and not q.limitado:
        return p
    novo = sp.Quadro(W, H, [], base)
    p = copy.deepcopy(p)
    kx, k = W / base[0], novo.k
    for c in p["camadas"]:
        if sp.inteira(c):
            continue
        try:
            x, y, w, h = sp.caixa(c, q)
        except OSError:
            continue
        topo = base[1] - (H - y) / k
        if c["tipo"] == "lua":
            c.update(x=(x + w / 2) / kx, y=topo + h / 2 / k, raio=w / 2 / k)
        elif c["tipo"] == "constelacao":
            pts = sp._pontos(c, q)
            c["pontos"] = [[(x + w / 2) / kx + (px - x - w / 2) / k, base[1] - (H - py) / k] for px, py in pts]
        elif c["tipo"] == "texto":
            f = sp._medir_texto(c, q)[0].size / k / c["tamanho"]
            c.update(x=x / kx, tamanho=c["tamanho"] * f, espaco=c["espaco"] * f)
            c["y"] = base[1] - (H - sp._medir_texto(c | {"y": 0}, q)[3]) / k - c["tamanho"] * 1.07 if q.em_pe else topo
        else:
            c.update(largura=w / k, x=(x + w / 2) / kx - w / k / 2, y=topo)
    p.pop("base", None)
    if base != sp.BASE:
        p["base"] = list(base)
    return p


# ================================================================ o que cada camada tem
def tipos() -> list[tuple[str, str]]:
    """O que dá para adicionar. Sem arte ou sem cenários, a opção não aparece."""
    cat = sp.catalogo()
    fora = ({"cenario"} if not sp.cenarios() else set()) | ({"vesper"} if not cat["roupas"] else set())
    r = [(t, n) for t, n in TIPOS.items() if t not in fora]
    return r[:1] + [("chibi", "Vésper chibi")] + r[1:] if cat["chibi"] else r


def descricao(c: dict) -> tuple[str, str]:
    """(nome, detalhe) para a lista de camadas."""
    t = c["tipo"]
    if t == "vesper":
        if c.get("versao") == "chibi":
            return "Vésper chibi", _pose(c.get("pose", "parada")).lower()
        return "Vésper", dict(sp.roupas()).get(c["roupa"], c["roupa"]).lower() + (", cabelo curto" if c.get("cabelo") == "curto" and sp.cabelos(c["roupa"]) else "")
    d = {"texto": c.get("texto"), "marca": sp.MARCAS.get(c.get("arte"), "").lower(), "constelacao": f"{len(c.get('pontos', []))} estrelas",
         "poeira": f"{c.get('quantidade')} pontos", "ceu": f"semente {c.get('semente')}", "moldura": "arco", "lua": "cheia"}.get(t)
    if t in ("imagem", "cenario"):
        d = Path(c["arquivo"]).name if c.get("arquivo") else "paisagem de exemplo"
    return TIPOS[t], d or ""


def _pose(p: str) -> str:
    return POSES.get(p, p.replace("_", " ").capitalize())


def campos(c: dict, W: int, H: int, base=None) -> list[dict]:
    """Os controles da camada: {chave, nome, tipo, valor, …}. tipo: escolha (opcoes), num (min, max, passo, fator, unidade), cor, sim, texto, fonte, arquivo."""
    t, r, k = c["tipo"], [], sp.Quadro(W, H, [], base).k
    base = base or sp.BASE

    def num(chave, nome, lo, hi, passo=1, fator=1, unidade="", **m):
        v = c.get(chave, COMUNS.get(chave, 0)) if "valor" not in m else m.pop("valor")
        r.append({"chave": chave, "nome": nome, "tipo": "num", "min": lo, "max": max(hi, lo + passo), "passo": passo, "fator": fator, "unidade": unidade, "valor": v} | m)

    def escolha(chave, nome, opcoes):
        r.append({"chave": chave, "nome": nome, "tipo": "escolha", "opcoes": opcoes, "valor": c.get(chave)})

    def outro(tipo, chave, nome, **m):
        r.append({"chave": chave, "nome": nome, "tipo": tipo, "valor": c.get(chave, COMUNS.get(chave))} | m)

    if t == "vesper":
        cat, chibi = sp.catalogo(), c["versao"] == "chibi"
        if cat["chibi"]:
            escolha("versao", "Versão", [("normal", "Normal"), ("chibi", "Chibi")])
        if chibi:
            escolha("pose", "Pose", [(p, _pose(p)) for p in cat["chibi"]])
        else:
            escolha("roupa", "Roupa", sp.roupas())
            if sp.cabelos(c["roupa"], cat):
                escolha("cabelo", "Cabelo", sp.CABELOS)
            escolha("expressao", "Expressão", sp.expressoes())
            tem = sp.acessorios_da(c, cat)
            for a, d in cat["acessorios"].items():
                outro("sim", f"acessorio:{a}", d.get("nome", a), impedido=c["roupa"] in d.get("evita", []))
                r[-1]["valor"] = a in tem
        nativo = sp.original(c)[0]
        num("largura", "Tamanho", 80, nativo / k, 1, 100 / nativo, "%")
        num("brilho", "Brilho em volta", 0, 1, .01, 100, "%")
        outro("cor", "cor_brilho", "Cor do brilho")
    elif t == "texto":
        outro("texto", "texto", "Texto")
        outro("fonte", "fonte", "Fonte")
        num("tamanho", "Tamanho", 12, 400)
        num("peso", "Peso", 100, 900, 100)
        num("espaco", "Espaço entre letras", -10, 60)
        outro("cor", "cor", "Cor")
        outro("sim", "sombra", "Sombra")
    elif t == "marca":
        escolha("arte", "Desenho", list(sp.MARCAS.items()))
        num("largura", "Tamanho", 40, sp.original(c)[0] / k)
    elif t == "lua":
        num("raio", "Tamanho", 20, 500)
        outro("cor", "cor", "Cor")
    elif t == "constelacao":
        num("largura", "Tamanho", 80, 1600, valor=_largura(c))
        outro("cor", "cor", "Cor das estrelas")
    elif t == "poeira":
        num("quantidade", "Quantidade", 5, 400, 5)
        outro("cor", "cor", "Cor")
        num("semente", "Semente", 1, 9999)
    elif t == "moldura":
        num("largura", "Tamanho", 160, 1500)
        outro("cor", "cor", "Cor")
        outro("sim", "lua", "Lua dentro")
    elif t == "ceu":
        for i, n in enumerate(("Cor do alto", "Cor do meio", "Cor de baixo")):
            outro("cor", f"cores:{i}", n)
            r[-1]["valor"] = c["cores"][i]
        num("estrelas", "Estrelas", 0, 1500, 10)
        outro("cor", "cor_estrelas", "Cor das estrelas")
        num("forca_nebulosa", "Nebulosa", 0, 1, .01, 100, "%")
        outro("cor", "nebulosa", "Cor da nebulosa")
        num("semente", "Semente", 1, 9999)
    elif t == "cenario":
        escolha("arquivo", "Cenário", [(str(p), n) for n, p in sp.cenarios()])
    else:
        outro("arquivo", "arquivo", "Imagem")
        outro("sim", "solta", "Imagem solta (não cobre a tela)")
        if c["solta"]:
            num("largura", "Tamanho", 40, 3200)
    movel = not sp.inteira(c)
    if movel:
        if t != "moldura":
            num("giro", "Giro", -180, 180, 1, 1, "°")
        x, y = _canto(c, W, H, base)
        num("x", "Posição horizontal", -3000, 4000, valor=x, so_tui=True)
        num("y", "Posição vertical", -3000, 4000, valor=y, so_tui=True)
    if t in ("vesper", "marca", "lua", "constelacao", "imagem", "cenario", "texto"):
        outro("sim", "espelhar", "Espelhar")
    num("opacidade", "Opacidade", 0, 1, .01, 100, "%")
    return r


def mostrar(f: dict) -> str:
    """O valor de um campo como a pessoa lê e escreve."""
    v = f["valor"]
    if f["tipo"] == "num":
        return f"{round(v * f['fator'])}{f['unidade']}"
    if f["tipo"] == "sim":
        return "sim" if v else "não"
    return dict(f["opcoes"]).get(v, str(v or "")) if f["tipo"] == "escolha" else str(v or "")


def ler(f: dict, texto: str):
    """O contrário de `mostrar`. ValueError explica o que era esperado."""
    t = texto.strip()
    if f["tipo"] == "num":
        try:
            return float(t.removesuffix(f["unidade"]).strip().replace(",", ".")) / f["fator"]
        except ValueError:
            raise ValueError(f"escreva um número entre {round(f['min'] * f['fator'])} e {round(f['max'] * f['fator'])}") from None
    if f["tipo"] == "sim":
        return t.lower() in ("sim", "s", "1")
    if f["tipo"] == "cor":
        t = t if t.startswith("#") else f"#{t}"
        if not _cor(t):
            raise ValueError("escreva a cor como #8fb8ff")
    if f["tipo"] == "arquivo" and t:
        p = Path(t).expanduser()
        try:
            sc.tamanho_imagem(p)
        except OSError:
            raise ValueError("não consegui abrir essa imagem") from None
        return str(p)
    if f["tipo"] == "fonte":
        t = next((n for n in sp.fontes() if sc.simples(n) == sc.simples(t)), "")
        if not t:
            raise ValueError("essa fonte não está instalada")
    return texto if f["tipo"] == "texto" else t


def _largura(c: dict) -> float:
    xs = [p[0] for p in c["pontos"]]
    return max(xs) - min(xs)


def _canto(c: dict, W: int, H: int, base) -> tuple[int, int]:
    """Canto de cima à esquerda em pixels do monitor."""
    try:
        x, y, *_ = sp.caixa(c, sp.Quadro(W, H, [], base))
    except OSError:
        return 0, 0
    return round(x), round(y)


# ================================================================ edição
class Edicao:
    """Um projeto aberto: seleção, mudanças, desfazer e refazer. W×H = o monitor em que ele vai aparecer."""

    def __init__(self, projeto: dict, W: int, H: int, ident: str | None = None):
        self.W, self.H, self.ident = W, H, ident
        self.p = adaptar(validar(projeto), W, H)
        cs = self.p["camadas"]
        self.sel = next((i for i in range(len(cs) - 1, -1, -1) if cs[i]["tipo"] == "vesper"), len(cs) - 1)
        self.antes: list = []
        self.depois: list = []
        self._grupo = (None, 0.0)
        self.gravado = self._foto()

    # ---- estado
    @property
    def camadas(self) -> list[dict]:
        return self.p["camadas"]

    @property
    def atual(self) -> dict | None:
        return self.camadas[self.sel] if 0 <= self.sel < len(self.camadas) else None

    @property
    def sujo(self) -> bool:
        return self._foto() != self.gravado

    def _foto(self) -> str:
        return json.dumps(self.p, sort_keys=True)

    def _marco(self, grupo=None):
        """Guarda o passo para desfazer. Mudanças seguidas do mesmo controle (até 1 s) ou do mesmo gesto do mouse viram um passo só."""
        agora = time.monotonic()
        if grupo and self._grupo[0] == grupo and (agora - self._grupo[1] < 1 or str(grupo[0]).startswith("gesto")):
            self._grupo = (grupo, agora)
            return
        self._grupo = (grupo, agora)
        self.antes = [*self.antes[-99:], (copy.deepcopy(self.p), self.sel)]
        self.depois = []

    def _trocar_passo(self, de: list, para: list) -> bool:
        if not de:
            return False
        para.append((copy.deepcopy(self.p), self.sel))
        self.p, self.sel = de.pop()
        self._grupo = (None, 0.0)
        return True

    def desfazer(self) -> bool:
        return self._trocar_passo(self.antes, self.depois)

    def refazer(self) -> bool:
        return self._trocar_passo(self.depois, self.antes)

    # ---- geometria
    def quadro(self, W: int | None = None) -> sp.Quadro:
        """Em pixels do monitor ou de uma prévia com largura W."""
        W = W or self.W
        return sp.quadro(self.p, W, round(W * self.H / self.W), (self.W, self.H))

    def caixa(self, i: int | None = None, W: int | None = None):
        try:
            return sp.caixa(self.camadas[self.sel if i is None else i], self.quadro(W))
        except OSError:
            return 0, 0, 0, 0

    def movel(self, i: int | None = None) -> bool:
        i = self.sel if i is None else i
        return 0 <= i < len(self.camadas) and not sp.inteira(self.camadas[i]) and not self.camadas[i]["trancada"] and not self.camadas[i]["oculta"]

    def em(self, x: float, y: float) -> int | None:
        """A camada móvel mais de cima no ponto (pixels do monitor). Na Vésper e nas imagens conta só onde há desenho."""
        for i in range(len(self.camadas) - 1, -1, -1):
            c = self.camadas[i]
            if not self.movel(i):
                continue
            cx, cy, w, h = self.caixa(i)
            dx, dy, a = x - cx - w / 2, y - cy - h / 2, math.radians(-c["giro"])
            px, py = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
            if abs(px) > w / 2 or abs(py) > h / 2:
                continue
            if c["tipo"] == "vesper":
                try:
                    f = sp.figura(c)
                except (OSError, ValueError):
                    return i
                u = (-px if c["espelhar"] else px) / w + .5
                if f.getpixel((min(int(u * f.width), f.width - 1), min(int((py / h + .5) * f.height), f.height - 1)))[3] < 30:
                    continue
            return i
        return None

    # ---- mudanças
    def _andar(self, c: dict, dx: float, dy: float):
        """dx, dy em pixels do monitor."""
        dx, dy = dx * self.p.get("base", sp.BASE)[0] / self.W, dy / self.quadro().k
        if c["tipo"] == "constelacao":
            c["pontos"] = [[x + dx, y + dy] for x, y in c["pontos"]]
        else:
            c["x"], c["y"] = c["x"] + dx, c["y"] + dy

    def mover(self, dx: float, dy: float, grupo="mover") -> bool:
        if not self.movel():
            return False
        self._marco((grupo, self.sel))
        self._andar(self.atual, dx, dy)
        return True

    def tamanho(self, valor: float, ancora: tuple[float, float] | None = None, grupo="tamanho") -> bool:
        """Muda o tamanho sem mexer no ponto de apoio (fração da caixa). Padrão: os pés da Vésper e da moldura; o centro nas outras."""
        c = self.atual
        chave = c and TAMANHO.get(c["tipo"])
        if not chave or not self.movel():
            return False
        f = next(f for f in campos(c, self.W, self.H, self.p.get("base")) if f["chave"] == chave)
        valor = min(max(valor, f["min"]), f["max"])
        ax, ay = ancora or ((.5, 1) if c["tipo"] in ("vesper", "moldura") else (.5, .5))
        self._marco((grupo, self.sel))
        x, y, w, h = self.caixa()
        if not ancora and c["tipo"] == "vesper" and y < self.H < y + h:
            ay = (self.H - y) / h                       # o que está na borda da tela continua nela
        if c["tipo"] == "constelacao":
            fator, (ox, oy) = valor / max(_largura(c), 1), c["pontos"][0]
            c["pontos"] = [[ox + (px - ox) * fator, oy + (py - oy) * fator] for px, py in c["pontos"]]
        else:
            c[chave] = valor
        x2, y2, w2, h2 = self.caixa()
        self._andar(c, x + w * ax - x2 - w2 * ax, 0 if c["tipo"] == "moldura" else y + h * ay - y2 - h2 * ay)
        return True

    def mudar(self, chave: str, valor) -> bool:
        """Muda um campo de `campos`. Valor que não serve é recusado (False)."""
        c = self.atual
        if not c or (c["trancada"] and chave not in ("trancada", "oculta")):
            return False
        if chave in ("oculta", "trancada"):
            self._marco()
            c[chave] = bool(valor)
            return True
        f = next((f for f in campos(c, self.W, self.H, self.p.get("base")) if f["chave"] == chave), None)
        if not f or f.get("impedido"):
            return False
        t = f["tipo"]
        if t == "num":
            if not _numero(valor):
                return False
            valor = min(max(valor, f["min"]), f["max"])
            if chave == TAMANHO.get(c["tipo"]):
                return self.tamanho(valor)
            if chave in ("x", "y"):
                x, y = _canto(c, self.W, self.H, self.p.get("base"))
                return self.mover(valor - x if chave == "x" else 0, valor - y if chave == "y" else 0)
            if f["passo"] >= 1:
                valor = round(valor)
        elif (t == "cor" and not _cor(valor)) or (t == "escolha" and valor not in dict(f["opcoes"])) or (t in ("texto", "fonte", "arquivo") and not isinstance(valor, str)):
            return False
        self._marco((chave, self.sel))
        nome, _, resto = chave.partition(":")
        if nome == "acessorio":
            tem = [a for a in sp.acessorios_da(c, sp.catalogo()) if a != resto]
            c["acessorios"] = tem + [resto] if valor else tem
        elif nome == "cores":
            c["cores"][int(resto)] = valor
        elif chave == "versao":
            c["versao"] = valor
            c["largura"] = min(c["largura"], sp.original(c)[0] / sp.Quadro(self.W, self.H, [], self.p.get("base")).k)
        else:
            c[chave] = valor
            if chave == "roupa":
                c.pop("acessorios", None)               # passam a valer os que a roupa nova pede
        return True

    def renomear(self, nome: str):
        if nome.strip() and nome.strip() != self.p["nome"]:
            self._marco("nome")
            self.p["nome"] = nome.strip()[:80]

    def adicionar(self, tipo: str, **novos) -> bool:
        t = "vesper" if tipo == "chibi" else tipo
        if tipo not in dict(tipos()):
            return False
        c = copy.deepcopy(PADRAO[t] | COMUNS) | {"tipo": t} | novos
        if tipo == "chibi":
            c.update(versao="chibi", largura=460)
        if t == "cenario" and not c["arquivo"]:
            c["arquivo"] = str(sp.cenarios()[0][1])
        self._marco()
        cs = self.camadas
        i = len(cs)
        if sp.inteira(c) and t != "poeira":             # fundo novo: logo acima do fundo que já existe
            i = max((n + 1 for n, x in enumerate(cs) if sp.inteira(x) and x["tipo"] != "poeira"), default=0)
        elif t == "moldura":
            i = next((n for n, x in enumerate(cs) if x["tipo"] == "vesper"), i)
        cs.insert(i, c)
        self.sel = i
        if not sp.inteira(c):
            q = self.quadro()
            if t == "vesper":
                c["largura"] = min(c["largura"], sp.original(c)[0] / sp.Quadro(self.W, self.H, [], self.p.get("base")).k)
            x, y, w, h = self.caixa()                   # começa no meio; a Vésper normal, apoiada embaixo; repetida, um pouco ao lado
            n = sum(x["tipo"] == t for x in cs) - 1
            self._andar(c, (self.W - w) / 2 - x + (n % 6) * 60 * q.k, (self.H - h if t == "vesper" and c["versao"] == "normal" else 40 * q.k if t == "moldura" else (self.H - h) / 2) - y)
        return True

    def duplicar(self) -> bool:
        if not self.atual:
            return False
        self._marco()
        c = copy.deepcopy(self.atual) | {"trancada": False}
        self.camadas.insert(self.sel + 1, c)
        self.sel += 1
        if not sp.inteira(c):
            self._andar(c, self.W * .04, 0 if c["tipo"] in ("vesper", "moldura") else self.H * .04)
        return True

    def apagar(self) -> bool:
        if not self.atual or self.atual["trancada"]:
            return False
        self._marco()
        del self.camadas[self.sel]
        self.sel = min(self.sel, len(self.camadas) - 1)
        return True

    def ordem(self, passo: int) -> bool:
        """+1 traz para a frente, −1 manda para trás."""
        i = self.sel + passo
        if not self.atual or not 0 <= i < len(self.camadas):
            return False
        self._marco()
        cs = self.camadas
        cs[self.sel], cs[i] = cs[i], cs[self.sel]
        self.sel = i
        return True

    def alinhar(self, onde: str) -> bool:
        """esquerda, centro, direita, topo, meio, base."""
        if not self.movel():
            return False
        x, y, w, h = self.caixa()
        dx = {"esquerda": -x, "centro": (self.W - w) / 2 - x, "direita": self.W - w - x}.get(onde, 0)
        dy = {"topo": -y, "meio": (self.H - h) / 2 - y, "base": self.H - h - y}.get(onde, 0)
        return self.mover(dx, dy, "alinhar")

    def outro_ceu(self) -> bool:
        """Estrelas e nebulosa novas, com outra combinação de cores."""
        c = self.atual
        if not c or c["tipo"] != "ceu" or c["trancada"]:
            return False
        self._marco()
        cores, neb = random.choice([x for x in CORES_CEU if x[0] != c["cores"]])
        c.update(semente=random.randint(1, 9999), cores=list(cores), nebulosa=neb)
        return True

    def solta(self, i: int | None = None) -> bool:
        """A Vésper normal termina embaixo: se a base dela aparece dentro da tela, o corte do desenho fica à mostra."""
        i = self.sel if i is None else i
        c = self.camadas[i]
        if c["tipo"] != "vesper" or c["versao"] == "chibi" or c["oculta"]:
            return False
        x, y, w, h = self.caixa(i)
        a = math.radians(c["giro"])
        return any(y + h / 2 + u * w * math.sin(a) + h / 2 * math.cos(a) < self.H - 1.5 for u in (-.3, .3))

    def encostar(self, i: int | None = None) -> bool:
        """Põe a Vésper de pé na borda de baixo."""
        self.sel = self.sel if i is None else i
        c = self.atual
        if not c or c["tipo"] != "vesper" or not self.movel():
            return False
        self._marco()
        c["giro"] = 0
        _, y, _, h = self.caixa()
        self._andar(c, 0, self.H - h - y)
        return True

    def pendencias(self) -> list[dict]:
        """[{texto, camada, encostar?}]: o que a pessoa precisa saber. Chame fora da interface (mede o contraste)."""
        r = []
        campos_de = lambda c: next((f for f in campos(c, self.W, self.H, self.p.get("base")) if f["chave"] == "largura"), None)  # noqa: E731
        for i, c in enumerate(self.camadas):
            if c["oculta"]:
                continue
            try:
                if c["tipo"] in ("vesper", "marca") and c["largura"] >= campos_de(c)["max"] - .5:
                    r.append({"camada": i, "texto": f"{descricao(c)[0]}: tamanho máximo sem borrar."})
                if self.solta(i):
                    r.append({"camada": i, "texto": "A Vésper está solta: o corte de baixo do desenho aparece.", "encostar": True})
                if c["tipo"] == "vesper":
                    sp.figura(c)
                if c["tipo"] == "texto" and c["texto"].strip() and contraste(self.p, i, self.W, self.H) < 3:
                    r.append({"camada": i, "texto": f"O texto “{c['texto'][:24]}” quase some no fundo: mude a cor ou o lugar."})
                r += [{"camada": i, "texto": a} for a in sp.avisos({"camadas": [c], "base": self.p.get("base")}, self.W, self.H) if c["tipo"] in ("imagem", "cenario")]
                if c["tipo"] in ("imagem", "cenario") and c["arquivo"]:
                    sp._arquivo_da(c)
            except (OSError, ValueError) as e:
                r.append({"camada": i, "texto": str(e)[:1].upper() + str(e)[1:] + ". O resto do papel continua valendo."})
        return r

    def rascunho(self):
        _gravar(RASCUNHO, self.p | {"ident": self.ident})

    def salvar(self) -> sc.Resultado:
        """Guarda em Meus. Continua editável."""
        self.ident = gravar(self.p, self.ident)
        self.gravado = self._foto()
        self.rascunho()
        return True, f"“{self.p['nome']}” guardado em Meus."


def grudar(cx: tuple, W: float, H: float, perto: float) -> tuple[float, float, list[tuple[str, float]]]:
    """(dx, dy, guias) para a caixa encaixar nas bordas e no centro da tela. Guia: ("v", x) ou ("h", y)."""
    x, y, w, h = cx
    r, guias = [], []
    for eixo, a, tam, total in (("v", x, w, W), ("h", y, h, H)):
        d, onde = min(((alvo - (a + tam * f), alvo) for f, alvo in ((0, 0), (.5, total / 2), (1, total))), key=lambda p: abs(p[0]))
        r.append(d if abs(d) <= perto else 0)
        if abs(d) <= perto:
            guias.append((eixo, onde))
    return r[0], r[1], guias


def _luz(rgb) -> float:
    return sum(p * (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for p, v in zip((.2126, .7152, .0722), (x / 255 for x in rgb)))


def contraste(p: dict, i: int, W: int, H: int) -> float:
    """Contraste (1 a 21) do texto da camada i com o que está atrás dele, no pior quarto da área."""
    larg = 480 if W >= H else 270
    alt = round(larg * H / W)
    atras = sp.montar(p | {"camadas": p["camadas"][:i]}, larg, alt, (W, H), [])
    c = p["camadas"][i]
    x, y, w, h = sp.caixa(c, sp.quadro(p, larg, alt, (W, H)))
    x0, y0, x1, y1 = max(0, int(x)), max(0, int(y)), min(larg, math.ceil(x + w)), min(alt, math.ceil(y + h))
    if x1 <= x0 or y1 <= y0:
        return 21
    im = atras.crop((x0, y0, x1, y1)).resize((8, 2))
    letra = _luz(tuple(round(v * 255) for v in sp._rgb(c["cor"])))
    razoes = sorted((max(a, letra) + .05) / (min(a, letra) + .05) for a in (_luz(im.getpixel((u, v))) for u in range(8) for v in range(2)))
    return razoes[3]


def _fracoes(w: dict) -> tuple[float, float, float, float]:
    W, H = w["placement_width"], w["placement_height"]
    return (w["cx"] - w["box_width"] / 2) / W, (w["cy"] - w["box_height"] / 2) / H, w["box_width"] / W, w["box_height"] / H


def cobertas_bloqueio(saida: str) -> list[tuple[str, tuple[float, float, float, float]]]:
    """Como areas_cobertas, com o relógio, a senha e o resto da tela de bloqueio."""
    r, tab = [], sc._noctalia_tabela("lockscreen_widgets") or {}
    nomes = {"clock": "relógio", "login_box": "senha", "media_player": "música", "audio_visualizer": "ondas", "sticker": "imagem", "button": "botão", "label": "texto"}
    for ident in tab.get("widget_order", []):
        w = tab.get("widget", {}).get(ident, {})
        try:
            if w.get("enabled", True) and w.get("output") in (saida, "", None):
                parte = {"data": "data", "pessoa": "sua foto", "marca": "marca"}.get(ident.rpartition("_")[2])
                r.append((parte or nomes.get(w.get("type"), "widget"), _fracoes(w)))
        except (KeyError, TypeError, ZeroDivisionError):
            continue
    return r


def areas_cobertas(saida: str) -> list[tuple[str, tuple[float, float, float, float]]]:
    """(nome, (x, y, largura, altura)) em frações da tela: a barra e os widgets da área de trabalho."""
    r = []
    ok, out = sc.run("umbriel", "outputs", "--json")
    try:
        o = next(o for o in json.loads(out) if o["name"] == saida) if ok else {}
        W, H, u = o["logical_size"]["width"], o["logical_size"]["height"], o["usable_area"]
        for x, y, w, h in ((0, 0, W, u["y"]), (0, u["y"] + u["height"], W, H - u["y"] - u["height"]),
                           (0, u["y"], u["x"], u["height"]), (u["x"] + u["width"], u["y"], W - u["x"] - u["width"], u["height"])):
            if w > 1 and h > 1:
                r.append(("barra", (x / W, y / H, w / W, h / H)))
    except (json.JSONDecodeError, KeyError, StopIteration, TypeError):
        pass
    nomes = {"sidera_citacao": "frase", "sidera_autor": "", "sidera_gif": "figura", "sidera_midia": "música", "sidera_sistema": "sistema"}
    for chave, w in sc._widgets_tabela().items():
        try:
            if w.get("enabled", True) and w.get("output") in (saida, "", None):
                r.append((nomes.get(chave, "widget"), _fracoes(w)))
        except (KeyError, TypeError, ZeroDivisionError):
            continue
    return r


# ================================================================ Meus
def _gravar(arq: Path, p: dict) -> None:
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_suffix(".tmp")
    tmp.write_text(json.dumps(p, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(arq)


def _arq(ident: str) -> Path:
    if not ident.startswith("p-") or not ident[2:].isalnum():
        raise ValueError("projeto desconhecido")
    return MEUS / f"{ident}.json"


def meus() -> list[tuple[str, str]]:
    """(id, nome) dos projetos salvos, o mais novo primeiro. Arquivo ilegível não aparece nem é apagado."""
    r = []
    for a in sorted(MEUS.glob("p-*.json"), key=lambda a: -a.stat().st_mtime):
        try:
            r.append((a.stem, validar(json.loads(a.read_text()))["nome"]))
        except (OSError, ValueError):
            continue
    return r


def abrir(ident: str) -> dict:
    try:
        return validar(json.loads(_arq(ident).read_text())) | {"id": ident}
    except json.JSONDecodeError:
        raise ValueError("o arquivo deste projeto está estragado") from None


def _nome_unico(nome: str, menos: str | None = None) -> str:
    usados, base, n = {v for k, v in meus() if k != menos}, nome, 2
    while nome in usados:
        nome, n = f"{base} {n}", n + 1
    return nome


def gravar(p: dict, ident: str | None = None) -> str:
    ident = ident or f"p-{secrets.token_hex(4)}"
    p["nome"] = _nome_unico(p["nome"], ident)
    _gravar(_arq(ident), {k: v for k, v in p.items() if k != "id"})
    return ident


def renomear(ident: str, nome: str) -> sc.Resultado:
    if not nome.strip():
        return False, "escreva um nome"
    p = abrir(ident)
    p["nome"] = nome.strip()[:80]
    gravar(p, ident)
    try:                                                # se é o que está aberto no Livre, o nome acompanha
        d = json.loads(RASCUNHO.read_text())
        if d.get("ident") == ident:
            _gravar(RASCUNHO, d | {"nome": p["nome"]})
    except (OSError, ValueError, AttributeError):
        pass
    return True, f"Agora se chama “{p['nome']}”."


def duplicar(ident: str) -> sc.Resultado:
    p = abrir(ident)
    gravar(p)
    return True, f"Cópia criada: “{p['nome']}”."


def apagar(ident: str) -> sc.Resultado:
    """Apaga o projeto. A imagem que estiver na área de trabalho continua lá."""
    nome = abrir(ident)["nome"]
    _arq(ident).unlink()
    return True, f"“{nome}” apagado."


def de_modelo(ident: str) -> dict:
    """Cópia do modelo, com as trocas da pessoa, para editar no modo livre."""
    p = sp.modelo(ident)
    ela = sp._camada(p["camadas"], "vesper")
    if ela and "acessorios" not in ela:
        ela["acessorios"] = sp.acessorios_da(ela, sp.catalogo())
    return validar(p | {"nome": _nome_unico(p["nome"])})


def ultimo(W: int, H: int) -> Edicao:
    """O que estava aberto da última vez; na primeira, o modelo Luar."""
    try:
        d = json.loads(RASCUNHO.read_text())
        ident = d.get("ident") if d.get("ident") in dict(meus()) else None
        e = Edicao(d, W, H, ident)
        if e.camadas:
            e.gravado = Edicao(abrir(ident), W, H)._foto() if ident else ""
            return e
    except (OSError, ValueError, AttributeError):
        pass
    return Edicao(de_modelo(sp.modelos()[0][0]), W, H)
