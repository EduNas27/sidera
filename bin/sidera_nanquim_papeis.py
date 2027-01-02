"""sidera_nanquim_papeis — o que o seletor em faixas mostra: a lista, os favoritos e a cor de cada papel."""
from __future__ import annotations

import colorsys
import json
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import sidera_comum as sc
import sidera_mascote as sm
import sidera_nanquim as sn

FAVORITOS = sc.CFG / "sidera" / "papeis-favoritos.json"
CORES_ARQ = sc.CACHE / "papeis-cores.json"
TAM = (1280, 720)                                           # uma miniatura só, boa para a faixa e para o centro
CORES = [("vermelho", "#FF4B3E"), ("laranja", "#FF9F3E"), ("amarelo", "#FFDF8A"), ("verde", "#7FE3A6"), ("azul", "#5A8CFF"),
         ("roxo", "#A06BFF"), ("rosa", "#FF9ACB"), ("claro", "#E6EDFF")]


@dataclass
class Item:
    chave: str                                              # caminho, ou "lua" e "lua-sem": os do próprio estilo
    nome: str
    arq: Path                                               # de onde sai a miniatura
    vesper: bool = False
    animado: bool = False


def sem_acento(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))


def _titulo(p: Path) -> str:
    n = sc.nome_imagem(p)
    return n if p.parent == sc.PAPEIS_VESPER else Path(n).stem.replace("-", " ").replace("_", " ").strip().capitalize()


def lista() -> list[Item]:
    import sidera_nanquim_arte as arte
    import sidera_papeis_vivo as spv
    op, itens = sn.op_de("papeis"), []
    com = sm.em("papel")
    for sem in (False, True) if com else (True,):
        try:
            itens.append(Item("lua-sem" if sem and com else "lua", "Lua de nanquim" + (", sem a Vésper" if sem and com else ""), arte.papel(op, not sem), not sem))
        except Exception:                                   # noqa: BLE001  sem ela, o resto da lista continua
            pass
    for p in sc.imagens():
        itens.append(Item(str(p), _titulo(p), p, p.parent == sc.PAPEIS_VESPER))
    for arq, nome in spv.videos():
        itens.append(Item(arq, nome, Path(arq), animado=True))
    return itens


def em_uso(itens: list[Item]) -> int:
    import sidera_papeis_vivo as spv
    video = spv.conf().get("video")
    agora = sc.papel_atual()
    for i, it in enumerate(itens):
        if it.animado and video == it.chave or not video and agora and it.arq == agora:
            return i
    return 0


def miniatura(it: Item) -> Path | None:
    import sidera_papeis_vivo as spv
    try:
        arq = spv.miniatura(it.chave) if it.animado else it.arq
        return sc.miniatura(arq, *TAM) if arq else None
    except Exception:                                       # noqa: BLE001  arquivo estragado: fica o quadro com a retícula
        return None


# ================================================================ cor
def cores_de(mini: Path) -> list[str]:
    """Até duas cores que mandam na imagem, pelo matiz. Pouca cor: "claro", se for clara."""
    from PIL import Image
    with Image.open(mini) as im:
        px = list(im.convert("RGB").resize((48, 27)).get_flattened_data() if hasattr(im, "get_flattened_data") else im.convert("RGB").resize((48, 27)).getdata())
    peso, claros = dict.fromkeys((n for n, _ in CORES), 0.0), 0
    for r, g, b in px:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        h *= 360
        if s < .18:
            claros += v > .72
            continue
        nome = ("vermelho" if h < 14 or h >= 346 else "laranja" if h < 40 else "amarelo" if h < 66 else "verde" if h < 168
                else "azul" if h < 250 else "roxo" if h < 290 else "rosa")
        if nome == "vermelho" and v > .8 and s < .5:
            nome = "rosa"
        peso[nome] += s * v
    total = sum(peso.values())
    r = [n for n, p in sorted(peso.items(), key=lambda x: -x[1])[:2] if total > len(px) * .015 and p > total * .22]
    return r + (["claro"] if claros > len(px) * .3 else [])


_cores: dict | None = None


def cores_do(it: Item, mini: Path | None) -> list[str]:
    global _cores
    if _cores is None:
        try:
            _cores = json.loads(CORES_ARQ.read_text())
        except (OSError, ValueError):
            _cores = {}
    if mini is None:
        return []
    if mini.name not in _cores:
        _cores[mini.name] = cores_de(mini)
    return _cores[mini.name]


def guardar_cores() -> None:
    if _cores:
        sn._gravar(CORES_ARQ, json.dumps(dict(_cores)))


# ================================================================ favoritos e escolha
def favoritos() -> list[str]:
    try:
        return [x for x in json.loads(FAVORITOS.read_text()) if isinstance(x, str)]
    except (OSError, ValueError):
        return []


def favoritar(chave: str) -> bool:
    """Liga ou desliga; devolve como ficou."""
    f = favoritos()
    novo = [x for x in f if x != chave] if chave in f else [*f, chave]
    sn._gravar(FAVORITOS, json.dumps(novo, ensure_ascii=False, indent=1) + "\n")
    return chave in novo


def aplicar(it: Item) -> sc.Resultado:
    import sidera_papeis_vivo as spv
    if it.animado:
        return spv.mudar(video=it.chave)
    if spv.conf().get("video"):
        spv.mudar(video="")                                 # senão o vídeo cobriria a imagem
    return sn.usar_lua(it.chave == "lua") if it.chave.startswith("lua") else sc.aplicar_papel(it.arq)


def aquecer() -> None:
    """Deixa as miniaturas e as cores prontas, sem pressa."""
    import os
    os.nice(15)
    for it in lista():
        cores_do(it, miniatura(it))
    guardar_cores()
