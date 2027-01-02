"""sidera_login — a tela de login no estilo em uso: a do Sidera ou uma página de mangá do Nanquim.

Quem pede a senha é o Noctalia Greeter, como sempre: ele só aceita cores, cantos, relógio e uma imagem de fundo. Os quadros do Nanquim
são desenhados nessa imagem, em volta do cartão da senha. Vale para o computador inteiro: quem grava é o sidera-login-root, com a senha
de administrador. A escolha é de cada conta, em ~/.config/sidera/login.json.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import shutil
import subprocess
from pathlib import Path

import sidera_comum as sc

CONF = sc.CFG / "sidera" / "login.json"
PC = Path(os.environ.get("SIDERA_LOGIN_PC") or "/etc/sidera/login.conf")      # o que está aplicado; outra pasta só nos testes
TELAS = {"tema": ("Acompanhar o tema", "Sidera ou Nanquim, conforme o estilo em uso"),
         "sidera": ("Sempre Sidera", "A que estava antes do Nanquim"),
         "nanquim-pb": ("Sempre Nanquim, preto e branco", "Uma página de mangá, com a lua e a cidade"),
         "nanquim-cor": ("Sempre Nanquim, colorida", "Uma página de mangá, nas cores da paleta")}
NOMES = {"sidera": "Sidera", "nanquim-pb": "Nanquim, preto e branco", "nanquim-cor": "Nanquim, colorida"}
VERSAO_ARTE = 1
#        o contorno de cada quadro, numa página de 1920x1080. O relógio fica no primeiro e os botões de energia no último
#        os quadros vão até a borda da tela: o greeter põe o relógio e os botões rente a ela
QUADROS = {"hora": [(0, 0), (563, 0), (530, 300), (0, 342)], "baixo": [(0, 366), (527, 324), (446, 1080), (0, 1080)],
           "alto": [(1406, 0), (1920, 0), (1920, 762), (1364, 720)], "energia": [(1363, 742), (1920, 786), (1920, 1080), (1342, 1080)]}
CENTRO = [(587, 0), (1382, 0), (1318, 1080), (470, 1080)]


# ================================================================ o desenho
def pagina(W: int, H: int, op: dict, c: dict, com_vesper: bool):
    """A página inteira. O cartão do greeter cobre o meio, então a lua fica mais alta e a estrela aparece por cima dele."""
    import cairo
    import sidera_nanquim_arte as arte
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(s)
    sx, sy = W / 1920, H / 1080
    k, nivel = min(sx, sy), op["reticula"]
    arte.cor(cr, c["texto"] if op["versao"] == "pb" else c["bloco"])
    cr.paint()

    def quadro(pts, cor="fundo"):
        arte.poligono(cr, [(x * sx, y * sy) for x, y in pts])
        cr.clip()
        arte.cor(cr, c[cor])
        cr.paint()
    cr.save()
    quadro(QUADROS["hora"])
    arte.pontinhos(cr, 290 * sx, 0, 280 * sx, 346 * sy, 12 * k, (1, .9), (.1, .3), c["reticula"], nivel, .8)
    cr.restore()

    cr.save()                                                # ela, ou só a estrela
    quadro(QUADROS["baixo"], "papel")
    arte.pontinhos(cr, 0, 322 * sy, 530 * sx, 760 * sy, 11 * k, (1, 0), (.1, .9), c["fundo"], nivel, .6)
    im = arte.vesper(round(706 * k), c["texto"] if op["contorno"] else "") if com_vesper else None
    if im:
        arte.por_imagem(cr, im, 232 * sx - im.width / 2, 1090 * sy - im.height)
    else:
        for x, y, r in ((236, 690, 170), (392, 470, 46), (96, 930, 34)):
            arte.estrela(cr, x * sx, y * sy, r * k)
            arte.cor(cr, c["fundo"])
            cr.fill()
    cr.restore()

    cr.save()
    quadro(CENTRO)
    x0, w = 470 * sx, 912 * sx
    cr.translate(x0, 0)
    arte.cena(cr, w, H, c, 5, (960 - 470) / 912, .275, .26 * min(1, W / H * .75), nivel)
    cr.restore()

    cr.save()                                                # linhas de velocidade, a partir do cartão
    quadro(QUADROS["alto"])
    import math
    import random
    R = random.Random(11)
    arte.cor(cr, c["raio"])
    for _ in range(70):
        a, d, e = R.uniform(-1.15, .75), R.uniform(330, 560), R.uniform(.0015, .008)
        ox, oy = 1180, 560
        arte.poligono(cr, [((ox + math.cos(a + z) * r) * sx, (oy + math.sin(a + z) * r) * sy) for r, z in ((d, 0), (1500, -e), (1500, e))])
        cr.fill()
    cr.restore()

    cr.save()
    quadro(QUADROS["energia"])
    arte.pontinhos(cr, 1342 * sx, 742 * sy, 360 * sx, 340 * sy, 12 * k, (0, .4), (.9, .6), c["reticula"], nivel, .8)
    cr.restore()
    return s


def cores_do_login(op: dict, c: dict) -> dict[str, str]:
    """As cores do desenho nos nomes que o greeter usa."""
    erro = "#FF6B6B" if op["versao"] == "pb" else c["erro"]  # senha errada precisa chamar a atenção também no preto e branco
    return {"primary": c["ativo"], "on_primary": c["sobre_ativo"], "secondary": c["bloco"], "on_secondary": c["sobre_bloco"],
            "tertiary": c["apoio"], "on_tertiary": c["fundo"], "error": erro, "on_error": c["fundo"], "surface": c["fundo"], "on_surface": c["texto"],
            "surface_variant": c["fundo"], "on_surface_variant": c["apoio"], "outline": c["bloco"], "shadow": c["fundo"],
            "hover": c["bloco"], "on_hover": c["sobre_bloco"]}


# ================================================================ estado
def _ajudante() -> Path | None:
    aqui = Path(__file__).resolve().parent
    return next((p for p in (aqui / "sidera-login-root", aqui.parent / "sistema/sidera-login-root") if p.is_file()), None)


def _usa_greeter() -> bool:
    try:
        return "noctalia-greeter" in Path("/etc/greetd/config.toml").read_text()
    except OSError:
        return False


def _com_vesper() -> bool:
    """A escolha de Mascote para o login; quem nunca escolheu lá segue a presença dela na conta."""
    import sidera_mascote as sm
    return sm.pc()["login"] if sm.PC.is_file() else not sm.so_estrela()


def alvo(escolha: str) -> str:
    import sidera_nanquim as sn
    if escolha == "tema":
        return ("nanquim-pb" if sn.opcoes()["versao"] == "pb" else "nanquim-cor") if sn.estilo() == "nanquim" else "sidera"
    return escolha


def _desenho(tela: str) -> tuple[dict, dict, bool, str]:
    """(opções, cores, com ela?, chave): a chave muda quando a imagem ou as cores mudariam."""
    import sidera_nanquim as sn
    import sidera_nanquim_arte as arte
    op = sn.opcoes() | {"versao": tela.removeprefix("nanquim-")}
    c = sn.cores(op) if sn._tema()[0] == "custom" else arte.padrao(op["versao"], op)      # paleta tirada do papel muda a toda hora
    v = _com_vesper()
    resumo = json.dumps([VERSAO_ARTE, arte.VERSAO_ARTE, cores_do_login(op, c), c, op["reticula"], v and op["contorno"], v], sort_keys=True)
    return op, c, v, hashlib.sha1(resumo.encode()).hexdigest()[:12]


def status() -> dict:
    """{'pode', 'texto', 'atual', 'escolha', 'pendente'}"""
    if not (shutil.which("noctalia-greeter") and _usa_greeter()):
        return {"pode": False, "atual": "", "escolha": "sidera", "pendente": False, "texto": "Este computador usa outra tela de login: ela fica como está."}
    try:
        d = dict(x.split("=", 1) for x in PC.read_text().splitlines() if "=" in x and not x.startswith("#"))
    except OSError:                                          # nunca trocou: é a do Sidera
        d = {}
    atual = d.get("TELA") if d.get("TELA") in NOMES else "sidera"
    try:
        escolha = json.loads(CONF.read_text()).get("tela")
    except (OSError, ValueError, AttributeError):
        escolha = None
    if escolha not in TELAS:
        escolha = atual
    quer = alvo(escolha)
    return {"pode": _ajudante() is not None, "atual": atual, "escolha": escolha, "texto": NOMES[atual],
            "pendente": _ajudante() is not None and (quer != atual or quer != "sidera" and _desenho(quer)[3] != d.get("CHAVE"))}


def lembrete() -> str:
    """Boot e login são do computador inteiro e pedem senha: quem escolheu acompanhar o tema é avisado, e nada muda sozinho."""
    b, s = sc.boot_status(), status()
    boot, login = (x["pode"] and x["escolha"] == "tema" and x["pendente"] for x in (b, s))
    if boot and login:
        return " " + sc.sl.tr("As telas de boot e de login ainda são as anteriores: aplique em Sistema, Tela de boot e Tela de login.")
    if login:
        return " " + sc.sl.tr("A tela de login ainda é a anterior: aplique em Sistema, Tela de login.")
    return sc.boot_lembrete()


def aplicar(escolha: str) -> sc.Resultado:
    """Troca a tela de login, com a senha de administrador. Só guarda a escolha se der certo."""
    if escolha not in TELAS:
        return False, "tela de login desconhecida"
    s = status()
    if not s["pode"]:
        return False, s["texto"] if _ajudante() else "Falta uma parte do Sidera para mudar o login."
    quer, pedido = alvo(escolha), b""
    igual = quer == s["atual"] == "sidera"
    if quer != "sidera":
        op, c, v, chave = _desenho(quer)
        igual = quer == s["atual"] and f"CHAVE={chave}\n" in PC.read_text()
        if not igual:
            b = io.BytesIO()
            try:
                pagina(*sc.resolucao_tela(), op, c, v).write_to_png(b)
            except Exception as e:                           # noqa: BLE001  sem cairo, sem espaço…: o login fica como está
                return False, f"Não consegui desenhar a tela de login: {e}"
            pedido = json.dumps({"tela": quer, "chave": chave, "cores": cores_do_login(op, c), "imagem": base64.b64encode(b.getvalue()).decode()}).encode()
    if not igual:
        if not shutil.which("pkexec"):
            return False, "Falta o pkexec (pacote polkit)."
        try:
            r = subprocess.run(["pkexec", str(_ajudante()), "sidera" if quer == "sidera" else "nanquim"], input=pedido, capture_output=True)
        except OSError as e:
            return False, str(e)
        if r.returncode in (126, 127):
            return False, "Senha de administrador cancelada."
        if r.returncode != 0:
            linhas = [x for x in r.stderr.decode(errors="replace").splitlines() if x.strip()]
            return False, linhas[-1] if linhas else "Não deu certo. O login continua como estava."
    try:
        CONF.parent.mkdir(parents=True, exist_ok=True)
        CONF.write_text(json.dumps({"tela": escolha}) + "\n")
    except OSError as e:
        return False, str(e)
    return True, "Escolha guardada. A tela de login já é essa." if igual else "Tela de login trocada: aparece na próxima vez que você sair ou ligar."
