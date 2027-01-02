#!/usr/bin/env python3
"""sidera_nanquim — a aparência Nanquim: cores, ajustes e a troca entre ela e a do Sidera.

  sidera_nanquim.py status             estilo em uso e opções, em JSON
  sidera_nanquim.py usar sidera|nanquim
  sidera_nanquim.py definir versao=cor reticula=suave …
  sidera_nanquim.py padrao             volta as opções do Nanquim ao padrão
  sidera_nanquim.py sem ARQUIVO        o settings.toml como fica na aparência do Sidera (usado pelo sincronizar.sh)

Como a troca funciona: o Nanquim só escreve nas chaves de alvo(). Antes de escrever, guarda em nanquim.json o que havia em cada
uma ("guardado") e o que pôs ("posto"). Ao sair, devolve o guardado e apaga o que criou. O que a pessoa mudou nessas chaves
enquanto usava o Nanquim vai para "pessoais" e volta na próxima vez: assim cada estilo tem os próprios ajustes, e o que não é
de estilo (Wi-Fi, avatar, notificações…) continua sendo um só. O Noctalia lê o settings.toml de novo sozinho.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import sys
import time
import tomllib
from contextlib import contextmanager
from pathlib import Path

import sidera_comum as sc

CONF = sc.CFG / "sidera" / "nanquim.json"
SETTINGS = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "noctalia" / "settings.toml"
LOCAL = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
ARTE = sc.DADOS / "nanquim"                              # no RPM: /usr/share/sidera/nanquim
PLUGIN, LINK = "sidera/nanquim", LOCAL / "noctalia" / "plugins" / "sidera-nanquim"
UMBRIEL, UMB_ARQ = sc.CFG / "umbriel" / "config.toml", sc.CFG / "umbriel" / "sidera-nanquim.toml"
ROFI = sc.CFG / "sidera" / "nanquim-launcher.rasi"
PALETA = "Sidera Nanquim"
DOURADO = "#FFDF8A"

OPCOES = {"versao": "pb", "destaque": "dourado", "reticula": "forte", "cantos": "retos", "barra": "inclinada", "pos": "top", "contorno": False,
          "usar_barra": True, "usar_paineis": True, "usar_launcher": True, "usar_janelas": True, "usar_musica": True, "usar_papeis": True, "usar_bloqueio": True,
          "widgets": False, "v_launcher": "igual", "v_musica": "igual", "v_papeis": "igual", "v_bloqueio": "igual",
          "bl_q1": "clima", "bl_q2": "sistema", "bl_q3": "avisos", "bl_q4": "musica", "bl_centro": "lua", "bl_hora": True, "bl_data": True, "bl_oculto": True}
QUADROS = ("bl_q1", "bl_q2", "bl_q3", "bl_q4")
CONTEUDOS = sc.NQ_QUADRO
JANELAS = ("appearance.corner_radius", "appearance.border_width", "appearance.shadow.enabled", "appearance.blur.enabled")      # do Umbriel, com valor próprio no Nanquim
VALORES = {"versao": [("pb", "Preto e branco"), ("cor", "Colorida")], "destaque": [("dourado", "Dourado"), ("paleta", "Cor da paleta")],
           "reticula": [("nao", "Desligada"), ("suave", "Suave"), ("forte", "Forte")],
           "cantos": [("retos", "Retos"), ("leves", "Levemente arredondados")],
           "barra": [("inclinada", "Pontas inclinadas"), ("reta", "Retas")],
           "pos": sc.BARRA_POS_OPCOES,
           "bl_centro": [("lua", "Lua de nanquim"), ("papel", "Seu papel de parede")], **{q: CONTEUDOS for q in QUADROS},
           **{f"v_{p}": sc.NQ_VERSAO_DE for p in ("launcher", "musica", "papeis", "bloqueio")}}
ESTILOS = {"sidera": ("Sidera", "Vidro, cápsulas e a paleta azul-noite."), "nanquim": ("Nanquim", "Página de mangá: traço, retícula e cantos retos.")}


# ================================================================ cores, uma vez só e por função
def _rgb(h: str) -> tuple[float, ...]:
    return tuple(int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _hex(c) -> str:
    return "#" + "".join(f"{round(max(0, min(1, x)) * 255):02X}" for x in c)


def mistura(a: str, b: str, t: float) -> str:
    return _hex(x + (y - x) * t for x, y in zip(_rgb(a), _rgb(b)))


def _luz(h: str) -> float:
    r, g, b = (x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in _rgb(h))
    return .2126 * r + .7152 * g + .0722 * b


def contraste(a: str, b: str) -> float:
    x, y = sorted((_luz(a), _luz(b)), reverse=True)
    return (x + .05) / (y + .05)


def legivel(cor: str, fundo: str, minimo: float) -> str:
    """A mesma cor, clareada ou escurecida só até dar para ler sobre o fundo."""
    fim = "#FFFFFF" if contraste("#FFFFFF", fundo) > contraste("#000000", fundo) else "#000000"
    for i in range(21):
        c = mistura(cor, fim, i / 20)
        if contraste(c, fundo) >= minimo:
            return c
    return fim


def sobre(fundo: str, escuro: str, claro: str) -> str:
    """Texto em cima de um bloco: a tinta escura ou a clara da própria paleta, a que se lê melhor."""
    return legivel(max((escuro, claro), key=lambda c: contraste(c, fundo)), fundo, 4.5)


PB = {"fundo": "#0A0A0A", "texto": "#F6F5F1", "bloco": "#F6F5F1", "sobre_bloco": "#0A0A0A", "ativo": "#F6F5F1", "sobre_ativo": "#0A0A0A",
      "traco2": "#8D8C89", "reticula": "#F6F5F1", "apoio": "#C9C8C4", "ceu_alto": "#0A0A0A", "ceu_baixo": "#0A0A0A", "raio": "#F6F5F1",
      "halo": "#0A0A0A", "predio": "#0A0A0A", "predio_traco": "#F6F5F1", "frente": "#0A0A0A", "frente_traco": "#F6F5F1", "janela": "#F6F5F1",
      "lua": "#F6F5F1", "lua_ponto": "#0A0A0A", "papel": "#E8E7E2", "nivel": "#0A0A0A", "quadro2": "#0A0A0A", "erro": "#F6F5F1"}


_NOMES = {"sd-primaria": "primary", "sd-secundaria": "secondary", "sd-fundo": "surface", "sd-texto": "on_surface", "sd-erro": "error"}


def _tema() -> tuple[str, str]:
    """(origem, nome) da paleta do Sidera, mesmo com o Preto e branco por cima dela."""
    try:
        doc = tomllib.loads(SETTINGS.read_text())
    except (OSError, tomllib.TOMLDecodeError):
        doc = {}
    d = _ler_conf()
    if d.get("estilo") == "nanquim":
        _devolver(doc, d)
    o, n = (_pegar(doc, ("theme", k)) for k in ("source", "custom_palette"))
    return "custom" if o is AUSENTE else o, "Sidera" if n is AUSENTE else n


def _paleta_custom(nome: str) -> dict | None:
    """Cores de uma paleta própria, lidas do arquivo dela: as geradas pelo Noctalia chegam um pouco depois da troca."""
    try:
        d = json.loads((sc.PALETAS_DIR / f"{nome}.json").read_text())["dark"]
        return {k: d[v] for k, v in _NOMES.items()}
    except (OSError, ValueError, KeyError):
        return None


def _em_preto_e_branco(c: dict) -> bool:
    return (c["sd-fundo"].upper(), c["sd-primaria"].upper()) == (PB["fundo"], PB["bloco"])


def _paleta() -> dict:
    origem, nome = _tema()
    c = (_paleta_custom(nome) if origem == "custom" else None) or sc.cores()
    return sc.CORES_PADRAO if _em_preto_e_branco(c) else c


def _confirmar_cores(espera: dict | None) -> None:
    """Launcher, terminal e bordas recebem as cores pelo Noctalia. Em trocas seguidas ele pode pular uma: aqui se confere e se pede de novo."""
    for vez in (1, 2):
        fim = time.monotonic() + 2
        while time.monotonic() < fim:
            c = sc.cores()
            if all(c[k].upper() == v.upper() for k, v in espera.items() if k in c) if espera else not _em_preto_e_branco(c):
                return
            time.sleep(.1)
        if vez == 1 and not sc.nmsg("templates-apply")[0]:
            return


def cores(op: dict | None = None) -> dict[str, str]:
    """Cores por função. Na Colorida, todas saem da paleta que estiver em uso no Sidera; só o dourado é fixo."""
    op = op or opcoes()
    if op["versao"] == "pb":
        return dict(PB)
    c = _paleta()
    fundo, prim, sec = c["sd-fundo"], c["sd-primaria"], c["sd-secundaria"]
    texto = legivel(c["sd-texto"], fundo, 7)
    bloco = legivel(sec, fundo, 4.5)
    ativo = DOURADO if op["destaque"] == "dourado" else legivel(prim, fundo, 4.5)
    claro = mistura(texto, "#FFFFFF", .15)
    return {"fundo": fundo, "texto": texto, "bloco": bloco, "sobre_bloco": sobre(bloco, fundo, texto), "ativo": ativo,
            "sobre_ativo": sobre(ativo, fundo, texto), "traco2": legivel(mistura(prim, fundo, .35), fundo, 3), "reticula": prim,
            "apoio": legivel(mistura(texto, prim, .25), fundo, 4.5), "ceu_alto": mistura(fundo, "#000000", .2),
            "ceu_baixo": mistura(fundo, prim, .42), "raio": mistura(prim, fundo, .25), "halo": mistura(fundo, prim, .2),
            "predio": mistura(fundo, prim, .22), "predio_traco": prim, "frente": fundo, "frente_traco": mistura(prim, sec, .6), "janela": ativo,
            "lua": claro, "lua_ponto": prim, "papel": mistura(bloco, "#FFFFFF", .45), "nivel": legivel(mistura(prim, fundo, .35), claro, 4.5),
            "quadro2": mistura(fundo, prim, .18), "erro": legivel(c.get("sd-erro", "#FF5C7A"), fundo, 4.5)}


# ================================================================ estado
def _ler_conf() -> dict:
    try:
        d = json.loads(CONF.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar(arq: Path, texto: str) -> None:
    arq = arq.resolve()
    arq.parent.mkdir(parents=True, exist_ok=True)
    tmp = arq.with_name(f".{arq.name}.nanquim")
    tmp.write_text(texto)
    if arq.exists():
        tmp.chmod(arq.stat().st_mode & 0o777)
    os.replace(tmp, arq)


def _gravar_conf(d: dict) -> None:
    _gravar(CONF, json.dumps(d, indent=1, ensure_ascii=False) + "\n")


@contextmanager
def _trava():
    CONF.parent.mkdir(parents=True, exist_ok=True)
    with open(CONF.with_suffix(".trava"), "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def opcoes() -> dict:
    d = _ler_conf().get("opcoes", {})
    for q, velha in zip(QUADROS, ("bl_clima", "bl_sistema", "bl_avisos", "bl_musica")):      # antes, cada quadro só ligava e desligava
        if d.get(velha) is False:
            d.setdefault(q, "nada")
    if "usar_barra" in d:                                   # antes, a barra levava estas três junto
        for p in ("usar_paineis", "usar_launcher", "usar_janelas"):
            d.setdefault(p, d["usar_barra"])
    return {k: d[k] if k in d and (k not in VALORES or d[k] in dict(VALORES[k])) else v for k, v in OPCOES.items()}


def op_de(parte: str, op: dict | None = None) -> dict:
    """As opções com a versão daquela parte: launcher, musica, papeis ou bloqueio."""
    op = op or opcoes()
    v = op[f"v_{parte}"]
    return op if v == "igual" else op | {"versao": v}


def tema_pb(op: dict | None = None) -> bool:
    """A paleta do Noctalia (barra, painéis, terminal, bordas) está no Preto e branco do Nanquim?"""
    op = op or opcoes()
    return op["versao"] == "pb" and (op["usar_barra"] or op["usar_paineis"])


def janelas(op: dict | None = None) -> dict:
    """Cantos, borda, sombra e desfoque das janelas no Nanquim: o do estilo e, por cima, o que a pessoa mudou em Janelas."""
    op = op or opcoes()
    meus = _ler_conf().get("janelas", {})
    return dict(zip(JANELAS, (6 if op["cantos"] == "leves" else 0, 3, False, False))) | {k: v for k, v in meus.items() if k in JANELAS}


def estilo() -> str:
    return "nanquim" if _ler_conf().get("estilo") == "nanquim" else "sidera"


def ativo(parte: str = "") -> bool:
    """O Nanquim está em uso? Com parte (barra, musica, papeis, bloqueio): e vale para ela?"""
    return estilo() == "nanquim" and (not parte or bool(opcoes()[f"usar_{parte}"]))


# ================================================================ TOML (o settings.toml é escrito pelo Noctalia: sem comentários)
_SIMPLES = re.compile(r"[A-Za-z0-9_-]+")


def _chave(k: str) -> str:
    return k if _SIMPLES.fullmatch(k) else json.dumps(k, ensure_ascii=False)


def _valor(v) -> str:
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_chave(k)} = {_valor(x)}" for k, x in v.items()) + " }" if v else "{}"
    if isinstance(v, list):
        return "[ " + ", ".join(map(_valor, v)) + " ]" if v else "[]"
    return sc.literal_toml(v)


def _escrever_toml(d: dict, caminho: tuple = ()) -> str:
    simples = [f"{_chave(k)} = {_valor(v)}" for k, v in d.items() if not isinstance(v, dict)]
    partes = []
    if caminho and (simples or not d):
        partes.append(f"[{'.'.join(map(_chave, caminho))}]")
    partes += simples
    txt = "\n".join(partes) + ("\n\n" if partes else "")
    return txt + "".join(_escrever_toml(v, (*caminho, k)) for k, v in d.items() if isinstance(v, dict))


AUSENTE = object()


def _pegar(d: dict, c: tuple):
    for p in c:
        if not isinstance(d, dict) or p not in d:
            return AUSENTE
        d = d[p]
    return d


def _por(d: dict, c: tuple, v) -> None:
    for p in c[:-1]:
        if not isinstance(d.get(p), dict):
            d[p] = {}
        d = d[p]
    d[c[-1]] = v


def _tirar(d: dict, c: tuple) -> None:
    trilha = [d]
    for p in c[:-1]:
        if not isinstance(trilha[-1].get(p), dict):
            return
        trilha.append(trilha[-1][p])
    trilha[-1].pop(c[-1], None)
    for i in range(len(trilha) - 1, 0, -1):                 # tabela que ficou vazia sai junto
        if trilha[i]:
            break
        trilha[i - 1].pop(c[i - 1], None)


def _igual(a, b) -> bool:
    """O Noctalia regrava 0.86 como 0.86000001…"""
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-4
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_igual(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(_igual, a, b))
    return a == b


def _txt(c: tuple) -> str:
    return json.dumps(c, ensure_ascii=False)


def _cam(s: str) -> tuple:
    return tuple(json.loads(s))


# ================================================================ o que o Nanquim põe
MINHAS = (("bar", "nanquim"),)                           # tabelas inteiras dele: o que aparecer a mais ali é ajuste da pessoa no Nanquim


def _barra(op: dict, doc: dict) -> dict:
    cor = op["versao"] == "cor"
    inclinada = op["barra"] == "inclinada"
    destaque = DOURADO if cor and op["destaque"] == "dourado" else "primary"
    antes = _pegar(doc, ("bar", "default", "start"))
    tem_vesper = isinstance(antes, list) and "vesper" in antes
    raio = 6 if op["cantos"] == "leves" else 0
    em_pe = op["pos"] in ("left", "right")
    b = {"position": op["pos"], "thickness": 40, "margin_edge": 0, "margin_ends": 0, "margin_opposite_edge": 3, "padding": 0, "radius": 0, "background_opacity": 1.0,
         "compositor_blur": False, "shadow": False, "contact_shadow": False, "concave_edge_corners": False, "border_width": 0.0,
         "reserve_space": True, "layer": "top", "font_weight": 500, "widget_spacing": 0, "capsule": False, "capsule_thickness": 1.0,
         "capsule_radius": 0.0, "capsule_padding": 0, "panel_overlap": 0, "hover_highlight": False,
         "start": ["nq_marca", "nq_areas", *(["vesper"] if tem_vesper else [])], "center": ["nq_hora"],
         "end": ["nq_musica", "nq_bandeja", "nq_ponta", "group:nq_estado"],
         "capsule_group": [{"id": "nq_estado", "members": ["nq_rede", "nq_bluetooth", "nq_volume", "nq_bateria"], "fill": "secondary",
                            "foreground": "on_secondary", "border_width": 0.0, "radius": 0.0, "padding": 14.0, "opacity": 1.0, "widget_spacing": 14}]}
    r = {("bar", "nanquim", k): v for k, v in b.items()} | {("bar", "order"): ["nanquim"], ("bar", "default", "enabled"): False}
    w = {"nq_marca": {"type": f"{PLUGIN}:marca", "inclinada": inclinada}, "nq_ponta": {"type": f"{PLUGIN}:ponta", "inclinada": inclinada},
         "nq_hora": {"type": f"{PLUGIN}:hora"}, "nq_musica": {"type": f"{PLUGIN}:musica", "janela": op["usar_musica"]},
         "nq_areas": {"type": f"{PLUGIN}:areas", "destaque": destaque},
         "nq_bandeja": {"type": "tray", "capsule": True, "capsule_opacity": 0.0, "capsule_padding": 8},
         "nq_rede": {"type": "network", "show_label": False}, "nq_bluetooth": {"type": "bluetooth"},
         "nq_volume": {"type": "volume", "show_label": False}, "nq_bateria": {"type": "battery"}}
    for n in ("nq_marca", "nq_ponta", "nq_hora", "nq_musica", "nq_areas"):
        w[n]["lado"] = op["pos"]
    if em_pe:                                               # não cabe em 40 px; a porcentagem continua ao parar o mouse
        w["nq_bateria"]["show_label"] = False
    r |= {("widget", n, k): v for n, t in w.items() for k, v in t.items()}
    r[("dock", "enabled")] = False
    return r


def _paineis(op: dict) -> dict:
    """Central, painéis e avisos."""
    raio = 6 if op["cantos"] == "leves" else 0
    return {("shell", "font_family"): "Outfit", ("shell", "corner_radius_scale"): raio / 12, ("shell", "popup_shadows"): False,
            ("shell", "panel", "transparency_mode"): "solid", ("shell", "panel", "borders"): True, ("shell", "panel", "border_color"): "secondary",
            ("shell", "panel", "border_width"): 3.0, ("shell", "panel", "shadow"): False,
            ("shell", "panel", "control_center_placement"): "floating", ("shell", "panel", "session_placement"): "floating",
            ("notification", "background_opacity"): 1.0, ("notification", "border_color"): "secondary", ("notification", "border_width"): 3.0,
            ("osd", "background_opacity"): 1.0, ("osd", "border_color"): "secondary", ("osd", "border_width"): 3.0}


def papel(op: dict) -> Path | None:
    """O papel "Lua de nanquim" que combina com a versão, com ou sem a Vésper."""
    import sidera_mascote as sm
    import sidera_nanquim_arte as arte
    try:
        return arte.papel(op, sm.em("papel") and _ler_conf().get("lua") != "sem")
    except Exception as e:                                  # noqa: BLE001  sem espaço, sem Pillow…: o papel fica como está
        print(f"papel do Nanquim: {e}", file=sys.stderr)
        return None


def _papeis(op: dict, doc: dict) -> dict:
    p = papel(op)
    if not p:
        return {}
    telas = _pegar(doc, ("wallpaper", "monitors"))
    nomes = {*(telas if isinstance(telas, dict) else {}), sc.SAIDA}
    return {("wallpaper", "default", "path"): str(p), ("wallpaper", "last", "path"): str(p),
            ("wallpaper", "monitors"): {n: {"path": str(p)} for n in sorted(nomes)}}


def alvo(op: dict, doc: dict, pessoais: dict | None = None) -> dict:
    """{caminho no settings.toml: valor} para estas opções. doc = as configurações na aparência do Sidera."""
    r = {}
    if op["usar_barra"]:
        r |= _barra(op, doc)
    if op["usar_paineis"]:
        r |= _paineis(op)
    if tema_pb(op):                                         # na Colorida o tema não muda: as cores acompanham a paleta em uso
        r |= {("theme", "source"): "custom", ("theme", "custom_palette"): PALETA, ("theme", "mode"): "dark"}
    if not op["widgets"]:
        r[("desktop_widgets", "enabled")] = False
    if op["usar_papeis"]:
        r |= _papeis(op_de("papeis", op), doc)
    if op["usar_bloqueio"]:
        import sidera_nanquim_bloqueio
        r |= sidera_nanquim_bloqueio.alvo(op_de("bloqueio", op), doc, pessoais or {})
    return r


# ================================================================ a troca
def _devolver(doc: dict, d: dict) -> dict:
    """Tira o Nanquim de doc (muda doc) e devolve os ajustes que a pessoa fez nele."""
    posto = {_cam(k): v for k, v in d.get("posto", {}).items()}
    pessoais = {_cam(k): v for k, v in d.get("pessoais", {}).items()}
    guardado = {_cam(k): v for k, v in d.get("guardado", {}).items()}
    for c, v in posto.items():
        agora = _pegar(doc, c)
        if agora is AUSENTE or _igual(agora, v) or c[0] == "hooks":
            continue
        if c[0] == "lockscreen_widgets":                    # editor do bloqueio: guarda só o que mudou em cada widget
            import sidera_nanquim_bloqueio as bl
            bl.guardar_edicao(pessoais, c, agora, v)
            continue
        if c[0] == "theme":                                 # trocou a paleta com o Preto e branco ligado: vale para o Sidera e a Colorida
            for t in (("theme", "source"), ("theme", "custom_palette")):
                x = _pegar(doc, t)
                guardado[t] = None if x is AUSENTE else {"v": x}
        elif c[0] == "wallpaper" and "lua-de-nanquim" in json.dumps(agora):
            pessoais.pop(c, None)                           # voltou ao papel do estilo
        else:
            pessoais[c] = agora
    for t in MINHAS:
        for k, v in (_pegar(doc, t) if isinstance(_pegar(doc, t), dict) else {}).items():
            if (*t, k) not in posto:
                pessoais[(*t, k)] = v
        _tirar(doc, t)
    for c, v in guardado.items():
        _tirar(doc, c) if v is None else _por(doc, c, v["v"])
    lista = _pegar(doc, ("plugins", "enabled"))
    if isinstance(lista, list) and PLUGIN in lista and not d.get("plugin_antes"):
        novos = [x for x in lista if x != PLUGIN]
        _por(doc, ("plugins", "enabled"), novos) if novos or d.get("plugins_havia", True) else _tirar(doc, ("plugins", "enabled"))
    return pessoais


def _carregou(doc: dict) -> bool:
    """O Noctalia em execução já está com o que doc diz? (barra, quadros do bloqueio e papel)"""
    for c, marca in ((("bar", "order"), "nanquim"), (("lockscreen_widgets", "widget_order"), "nq_")):
        ok, out = sc.nmsg("config-get", ".".join(c))
        if ok and (marca in out) != (marca in json.dumps(_pegar(doc, c) if _pegar(doc, c) is not AUSENTE else "")):
            return False
    quer = _pegar(doc, ("wallpaper", "monitors", sc.SAIDA, "path"))
    return quer is AUSENTE or not Path(str(quer)).expanduser().exists() or sc.papel_atual() == Path(str(quer)).expanduser()


def _confirmar_config(texto: str) -> None:
    """O Noctalia ignora o arquivo idêntico ao último que ele mesmo gravou, e a volta ao Sidera devolve justamente esse.
    Se não releu, recebe o mesmo conteúdo com uma linha vazia a mais e, depois de ler, o arquivo exato."""
    doc = tomllib.loads(texto)

    def espera(seg: float) -> bool:
        fim = time.monotonic() + seg
        while not (leu := _carregou(doc)) and time.monotonic() < fim:
            time.sleep(.1)
        return leu
    if not espera(1):
        _gravar(SETTINGS, texto + "\n")
        espera(3)
        if SETTINGS.read_text() == texto + "\n":            # se o Noctalia gravou algo nesse meio-tempo, fica o dele
            _gravar(SETTINGS, texto)


def _aplicar(op: dict, ligar: bool, limpar: bool = False, sem_posicoes: bool = False) -> sc.Resultado:
    """Chamado com a trava. Escreve tudo de uma vez; se o Noctalia recusar, volta o arquivo de antes."""
    d = _ler_conf()
    try:
        antes = SETTINGS.read_text()
    except FileNotFoundError:
        antes = ""
    try:
        doc = tomllib.loads(antes)
    except tomllib.TOMLDecodeError as e:
        return False, f"não consegui ler as configurações do Noctalia; nada mudou ({e})"
    estava = d.get("estilo") == "nanquim"
    import sidera_nanquim_bloqueio as bl
    velhas = opcoes()
    if estava and velhas["usar_bloqueio"] and not limpar:
        op = bl.tirados_no_editor(op, velhas, doc, d.get("posto", {}))
    pessoais = _devolver(doc, d) if estava else {_cam(k): v for k, v in d.get("pessoais", {}).items()}
    if limpar:
        pessoais = {}
    if op["pos"] != velhas["pos"]:                          # escolha nova de posição vale mais que a feita antes no Noctalia
        pessoais.pop(("bar", "nanquim", "position"), None)
    bl.esquecer_posicoes(pessoais, op, velhas, sem_posicoes)
    origem = d.get("original") if estava else antes
    novo = {"estilo": "nanquim" if ligar else "sidera", "opcoes": op, "pessoais": {_txt(k): v for k, v in pessoais.items()}}
    if d.get("lua") and not limpar:
        novo["lua"] = d["lua"]
    if d.get("janelas") and not limpar:
        novo["janelas"] = d["janelas"]
    if ligar:
        poe = alvo(op, doc, pessoais)
        soltos = {c: v for c, v in pessoais.items() if c[0] != "lockscreen_widgets"}      # os do bloqueio já entraram em alvo()
        if op["usar_barra"]:
            poe |= {c: v for c, v in soltos.items() if c in poe or any(c[:len(t)] == t for t in MINHAS)}
        poe |= {c: v for c, v in soltos.items() if c in poe}
        novo["original"] = origem
        novo["guardado"] = {_txt(c): None if (v := _pegar(doc, c)) is AUSENTE else {"v": v} for c in poe if not any(c[:len(t)] == t for t in MINHAS)}
        novo["posto"] = {_txt(c): v for c, v in poe.items()}
        lista = _pegar(doc, ("plugins", "enabled"))
        novo["plugins_havia"], lista = lista is not AUSENTE, list(lista) if isinstance(lista, list) else []
        novo["plugin_antes"] = PLUGIN in lista
        for c, v in poe.items():
            _por(doc, c, v)
        if op["usar_barra"]:
            _ligar_plugin()
            _por(doc, ("plugins", "enabled"), [*[x for x in lista if x != PLUGIN], PLUGIN])
        if tema_pb(op):
            _paleta_garantir()
        texto = _escrever_toml(doc)
    else:
        texto = _escrever_toml(doc)
        if origem:                                          # nada mais mudou: volta o arquivo idêntico, byte por byte
            try:
                texto = origem if _igual(tomllib.loads(origem), doc) else texto
            except tomllib.TOMLDecodeError:
                pass
    some = estava and velhas["usar_barra"] and not (ligar and op["usar_barra"])
    if some:
        sc.nmsg("plugin", f"{PLUGIN}:marca", "all", "sair")
        time.sleep(.15)
    _gravar_conf(novo)                                      # antes do arquivo: se faltar luz aqui, ainda dá para voltar
    if texto != antes:
        _gravar(SETTINGS, texto)
        ok, out = sc.nmsg("config-reload")
        if not ok and "not running" not in out and "connect" not in out.lower():
            _gravar(SETTINGS, antes)
            _gravar_conf(d)
            sc.nmsg("config-reload")
            if some:
                sc.nmsg("plugin", f"{PLUGIN}:marca", "all", "voltar")
            return False, f"o Noctalia recusou: {out}. Voltei ao que estava."
        if ok:
            _confirmar_config(texto)
    _umbriel(op if ligar else None)
    _launcher(op_de("launcher", op) if ligar and op["usar_launcher"] else None)
    if texto != antes:
        pb = ligar and tema_pb(op)
        origem_cor, nome = _tema()
        _confirmar_cores(_paleta_custom(PALETA if pb else nome) if pb or origem_cor == "custom" else None)
    return True, ""


def _ligar_plugin() -> None:
    LINK.parent.mkdir(parents=True, exist_ok=True)
    destino = ARTE / "noctalia"
    if LINK.is_symlink() and LINK.resolve() == destino.resolve():
        return
    if LINK.is_symlink() or LINK.is_file():
        LINK.unlink()
    if not LINK.exists():
        LINK.symlink_to(destino)


def _paleta_garantir() -> None:
    p, origem = sc.PALETAS_DIR / f"{PALETA}.json", sc.DADOS / "config/noctalia/palettes" / f"{PALETA}.json"
    if origem.exists() and (not p.exists() or p.read_text() != origem.read_text()):
        _gravar(p, origem.read_text())


def _launcher(op: dict | None) -> None:
    """Cantos e traço das janelas do rofi (launcher, ações rápidas e ajuda): lido com -theme-str, sem tocar no tema delas."""
    if op is None:
        ROFI.unlink(missing_ok=True)
        return
    r = 6 if op["cantos"] == "leves" else 0
    c = cores(op)
    # o rofi lê as cores geradas pelo Noctalia; estas entram por cima, para o launcher poder ter a própria versão
    sd = {"fundo": c["fundo"], "superficie": mistura(c["fundo"], c["texto"], .055), "variante": mistura(c["fundo"], c["texto"], .14), "primaria": c["ativo"],
          "on-primaria": c["sobre_ativo"], "secundaria": c["bloco"], "texto": c["texto"], "texto2": c["apoio"], "contorno": c["traco2"], "erro": c["erro"]}
    _gravar(ROFI, "* { " + " ".join(f"sd-{k}: {v};" for k, v in sd.items()) + " } "
                  f"window {{ border: 3px; border-color: {c['bloco']}; border-radius: {r}px; background-color: {c['fundo']}; }} "
                  f"mode-switcher, banner, button, inputbar, listview, element, entry {{ border-radius: {r}px; }} icon-energia {{ border-radius: {r}px; }}\n")


def _umbriel(op: dict | None) -> None:
    """Janelas: cantos, sem desfoque nem sombra, e os atalhos das telas do estilo. Um arquivo só dele, incluído por último; ao sair, somem os dois."""
    try:
        t = UMBRIEL.read_text()
    except OSError:
        return
    sem = re.sub(r',\s*"sidera-nanquim\.toml"', "", t)
    if op is None or not any(op[f"usar_{p}"] for p in ("janelas", "papeis", "musica")):
        if sem != t:
            _gravar(UMBRIEL, sem)
        UMB_ARQ.unlink(missing_ok=True)
        return
    # tecla que a pessoa já usa continua dela
    ocupados = re.findall(r'^\s*"([^"]+)"\s*=', "\n".join(p.read_text(errors="ignore") for p in UMBRIEL.parent.glob("*.toml") if p != UMB_ARQ), re.M)
    j = janelas(op)
    raio, borda, sombra, vidro = (j[k] for k in JANELAS)
    # bordas: seguem a paleta do Noctalia; se ele ficou na do Sidera, o Preto e branco pinta só elas
    regras = "".join(f'\n[[window_rule]]\n{"match.is_focused = false" + chr(10) if k == "unfocused" else ""}border_color_{k} = "{c}FF"\n'
                     for k, c in (("focused", PB["bloco"]), ("unfocused", PB["traco2"]))) if op["versao"] == "pb" and not tema_pb(op) else ""
    _gravar(UMB_ARQ, "# Aparência Nanquim (app Sidera → Aparência → Estilo). Criado e apagado por sidera_nanquim.py.\n"
                     + (f"[appearance]\ncorner_radius = {raio}\nborder_width = {borda}\n\n[appearance.shadow]\nenabled = {str(sombra).lower()}\n\n"
                        f"[appearance.blur]\nenabled = {str(vidro).lower()}\n{regras}" if op["usar_janelas"] else "")
                     + "\n[keybinds]\n" + "".join(f'"{k}" = {{ action = "spawn sh -c \'{sc.CHAMA}/sidera-nanquim {t_}\'", repeat = false }}\n'
                                                  for p, k, t_ in (("papeis", "Mod+Shift+W", "papeis"), ("musica", "Mod+Shift+M", "musica")) if op[f"usar_{p}"] and k not in ocupados))
    com, n = re.subn(r'(\[include\.optional\]\s*files\s*=\s*\[[^\]]*?)(,?\s*)\]', r'\1, "sidera-nanquim.toml"]', sem, count=1)
    if n and com != t:
        _gravar(UMBRIEL, com)
    elif n:
        os.utime(UMBRIEL)                                    # mesma lista, conteúdo novo: faz o Umbriel ler de novo


def _lembrete() -> str:
    import sidera_login
    return sidera_login.lembrete()


def usar(qual: str) -> sc.Resultado:
    if qual not in ESTILOS:
        return False, "estilo desconhecido"
    with _trava():
        if qual == estilo():
            return True, f"{ESTILOS[qual][0]} já está em uso."
        r = _aplicar(opcoes(), qual == "nanquim")
    if r[0] and qual == "sidera":                           # a presença da Vésper mudou enquanto o Nanquim estava em uso
        import sidera_mascote as sm
        b, f = sc.bloqueio_conf(), sc.bloqueio_atual()
        if b["estilo"] == "constelacao" and f and f.name in {Path(x).name for x in sm.FUNDO.values()} and f.name != Path(sm.FUNDO[b["vesper"]]).name:
            sc.bloqueio_estilo({"vesper": b["vesper"]})
    if r[0] and ativo("papeis"):                            # miniaturas do seletor prontas antes de abrir
        prog = Path(__file__).resolve().parent / "sidera-nanquim"
        if prog.exists():
            subprocess.Popen([str(prog), "aquecer"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return (True, sc.sl.tr(f"Estilo {ESTILOS[qual][0]} em uso.") + _lembrete()) if r[0] else r


def definir(**novos) -> sc.Resultado:
    for k, v in novos.items():
        if k not in OPCOES or (k in VALORES and v not in dict(VALORES[k])) or (k not in VALORES and not isinstance(v, bool)):
            return False, f"opção inválida: {k}={v}"
    with _trava():
        op = opcoes()
        for q in [k for k in novos if k in QUADROS and novos[k] != "nada"]:      # já estava em outro quadro: os dois trocam de lugar
            for outro in QUADROS:
                if outro not in novos and op[outro] == novos[q]:
                    op[outro] = op[q]
        op |= novos
        if "cantos" in novos:                               # escolha nova de cantos vale também para as janelas
            d = _ler_conf()
            d.get("janelas", {}).pop(JANELAS[0], None)
            _gravar_conf(d)
        usados = [op[q] for q in QUADROS if op[q] != "nada"]
        if len(usados) != len(set(usados)):
            return False, "cada conteúdo só pode estar em um quadro"
        if estilo() == "nanquim":
            r = _aplicar(op, True)
            return (True, sc.sl.tr("Nanquim atualizado.") + (_lembrete() if "versao" in novos else "")) if r[0] else r
        _gravar_conf(_ler_conf() | {"opcoes": op})
    return True, "Guardado. Vale quando você escolher o Nanquim."


def definir_janelas(novos: dict) -> sc.Resultado:
    """Ajustes de Janelas mudados com o Nanquim em uso: ficam com ele, e os do Sidera não mudam."""
    with _trava():
        d = _ler_conf()
        d["janelas"] = d.get("janelas", {}) | {k: v for k, v in novos.items() if k in JANELAS}
        _gravar_conf(d)
        r = _aplicar(opcoes(), True)
    return (True, "Janelas do Nanquim atualizadas.") if r[0] else r


def atualizar() -> None:
    """Refaz o que depende de fora do estilo: a paleta ou a presença da Vésper mudou."""
    with _trava():
        if estilo() == "nanquim":
            _aplicar(opcoes(), True)


def usar_lua(com_vesper: bool) -> sc.Resultado:
    """Volta ao papel do próprio estilo, com ou sem ela. Ele acompanha a versão e a paleta."""
    with _trava():
        d = _ler_conf()
        d["lua"] = "" if com_vesper else "sem"
        d["pessoais"] = {k: v for k, v in d.get("pessoais", {}).items() if _cam(k)[0] != "wallpaper"}
        _gravar_conf(d)
        if estilo() != "nanquim":
            return True, "Guardado para quando o Nanquim estiver em uso."
        p = papel(op_de("papeis"))
        if p:
            sc.nmsg("wallpaper-set", str(p))
            time.sleep(.3)                                  # o Noctalia grava a escolha; _aplicar lê de lá
        r = _aplicar(opcoes(), True)
    return (True, "Papel de parede: Lua de nanquim") if r[0] else r


def abrir_seletor() -> sc.Resultado:
    subprocess.Popen([str(Path(__file__).resolve().parent / "sidera-nanquim"), "papeis"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return True, "Seletor de papéis aberto."


def movimento() -> bool:
    """Animar? Não, se a pessoa desligou as animações ou se a economia de energia está ligada."""
    ok, v = sc.nmsg("config-get", "shell.animation.enabled")
    if ok and v.strip() == "false":
        return False
    return sc.run("powerprofilesctl", "get", timeout=2)[1].strip() != "power-saver"


def acompanhar_paleta() -> None:
    """Depois de trocar a paleta no app: o papel da Colorida muda junto. Paleta tirada do próprio papel não entra, para não girar em círculo."""
    op = opcoes()
    if estilo() == "nanquim" and "cor" in [op["versao"]] + [op[f"v_{p}"] for p in ("launcher", "papeis", "bloqueio")] and sc.paleta_atual().split(" ")[0] != "wallpaper":
        atualizar()


def bloqueio_posicoes() -> sc.Resultado:
    """Posição e tamanho dos widgets do bloqueio voltam aos do Nanquim; o que está em cada quadro não muda."""
    with _trava():
        if not ativo("bloqueio"):
            return False, "o bloqueio do Nanquim não está em uso"
        r = _aplicar(opcoes(), True, sem_posicoes=True)
    return (True, "Posições do bloqueio de volta às do Nanquim.") if r[0] else r


def padrao() -> sc.Resultado:
    """As opções e os ajustes feitos no Nanquim voltam ao que vem de fábrica. O estilo em uso não muda."""
    with _trava():
        if estilo() == "nanquim":
            r = _aplicar(dict(OPCOES), True, limpar=True)
            return (True, "Nanquim de volta ao padrão.") if r[0] else r
        _gravar_conf(_ler_conf() | {"opcoes": dict(OPCOES), "pessoais": {}, "janelas": {}})
    return True, "Nanquim de volta ao padrão."


def aplicar_paleta_guardada(origem: str, nome: str) -> None:
    """Paleta escolhida no app com o Preto e branco em uso: fica para a Colorida e para o Sidera."""
    with _trava():
        d = _ler_conf()
        g = d.get("guardado", {})
        g[_txt(("theme", "source"))] = {"v": origem}
        if origem == "custom":
            g[_txt(("theme", "custom_palette"))] = {"v": nome}
        _gravar_conf(d | {"guardado": g})


def sem(arq: Path) -> str:
    texto, d = Path(arq).read_text(), _ler_conf()
    if d.get("estilo") != "nanquim":
        return texto
    doc = tomllib.loads(texto)
    _devolver(doc, d)
    return _escrever_toml(doc)


def main(a: list[str]) -> int:
    if a[:1] == ["status"] or not a:
        print(json.dumps({"estilo": estilo(), "opcoes": opcoes(), "cores": cores()}, indent=1, ensure_ascii=False))
        return 0
    if a[0] == "sem" and len(a) == 2:
        sys.stdout.write(sem(Path(a[1])))
        return 0
    if a[0] == "usar" and len(a) == 2:
        r = usar(a[1])
    elif a[0] == "padrao":
        r = padrao()
    elif a[0] == "definir" and len(a) > 1 and all("=" in x for x in a[1:]):
        r = definir(**{k: {"sim": True, "nao": False}.get(v, v) if k not in VALORES else v for k, v in (x.split("=", 1) for x in a[1:])})
    else:
        print(__doc__.strip())
        return 2
    print(r[1])
    return 0 if r[0] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
