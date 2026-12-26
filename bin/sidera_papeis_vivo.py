"""Animação dos Papéis da Vésper: a cena em partes, as escolhas e o serviço. Sem GTK: quem desenha é o `sidera-papel-vivo`."""
import json
import os
import random
import subprocess
from pathlib import Path

import sidera_comum as sc
import sidera_papeis as sp

NIVEIS = [("parado", "Parado"), ("leve", "Leve: estrelas piscando"), ("completa", "Completa: estrelas e Vésper")]
BATERIA = [("parar", "Parar"), ("manter", "Manter")]
QUADROS = {"leve": 12, "completa": 24}                  # por segundo; o limite do pedido é 30
UNIDADES = sc.CFG / "systemd" / "user"
SERVICO = "sidera-papel-vivo.service"
ESTADO = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "sidera-papel-vivo.json"
_TESTE = "SIDERA_TESTE" in os.environ                   # na sessão de teste nada vai para o systemd de verdade
_processos: dict[str, subprocess.Popen] = {}


# ================================================================ cena
def _estrela(tipo, x, y, r, cor, a):
    """Desenho pequeno de uma estrela, no lugar exato que ela teria na imagem parada."""
    x0, y0 = int(x - r) - 2, int(y - r) - 2
    lado = int(2 * r) + 6
    s, cr = sp._superficie(lado, lado)
    if tipo == "estrela":
        sp._estrela4(cr, x - x0, y - y0, r, cor, a)
    else:
        cr.set_source_rgba(*sp._rgb(cor), a)
        cr.arc(x - x0, y - y0, r, 0, 6.2832)
        cr.fill()
    return sp._pil(s), x0, y0


def _grao(cor: str, forte: float):
    """Um ponto de luz macio de 64 pixels, usado em todos os tamanhos."""
    import cairo
    s, cr = sp._superficie(64, 64)
    g = cairo.RadialGradient(32, 32, 0, 32, 32, 32)
    for p, a in ((0, 1), (.35, forte), (1, 0)):
        g.add_color_stop_rgba(p, *sp._rgb(cor), a)
    cr.set_source(g)
    cr.paint()
    return sp._pil(s)


def cena(projeto: dict, W: int, H: int, nivel: str) -> list[dict]:
    """O papel em partes, de baixo para cima. Paradas juntas viram uma imagem só; no instante zero, tudo somado é o papel parado.
    {"parte": "parada"|"estrelas"|"vesper"|"poeira", …}"""
    from PIL import Image
    q = sp.quadro(projeto, W, H)
    camadas = [c for c in projeto["camadas"] if not c.get("oculta")]
    cobre = [i for i, c in enumerate(camadas) if sp.inteira(c) and c["tipo"] != "poeira" and c.get("opacidade", 1) >= 1]
    camadas = camadas[cobre[-1] if cobre else 0:]        # o que está debaixo de um fundo opaco não aparece
    partes, junta = [], Image.new("RGBA", (W, H), "#070b18")
    al = random.Random(7)

    def fecha():
        nonlocal junta
        if junta is None:
            return
        cx = junta.getbbox()
        if cx:
            partes.append({"parte": "parada", "im": junta.crop(cx), "x": cx[0], "y": cx[1]})
        junta = None

    def por(im, x, y):
        nonlocal junta
        junta = junta or Image.new("RGBA", (W, H))
        x0, y0, x1, y1 = max(0, -x), max(0, -y), min(im.width, W - x), min(im.height, H - y)
        if x1 > x0 and y1 > y0:
            junta.alpha_composite(im.crop((x0, y0, x1, y1)), (x + x0, y + y0))

    def poeira(c, nova):
        fecha()
        op, k = c.get("opacidade", 1), q.fundo
        partes.append({"parte": "poeira", "nova": nova, "graos": {g: _grao(c["cor"], .8 if g else .45) for g in (True, False)},
                       "lista": [(x * W / sp.BASE[0], y * H / sp.BASE[1], r * k, a * op, g, al.uniform(5, 14) * k, al.uniform(4, 16) * k, al.uniform(7, 13), al.uniform(0, 6.28))
                                 for x, y, r, a, g in sp.graos(c)]})

    for c in camadas:
        op = c.get("opacidade", 1)
        if c["tipo"] == "ceu":
            piscam: list = []
            im = sp._ceu(c, q, piscam)
            if op < 1:
                im.putalpha(round(255 * op))
            por(im, 0, 0)
            fecha()
            partes.append({"parte": "estrelas", "lista": [(*_estrela(t, x, y, r, cor, a * op), al.uniform(2.2, 6), al.uniform(.45, .85), al.uniform(0, 5))
                                                          for t, x, y, r, cor, a in piscam if -r < x < W + r and -r < y < H + r]})
        elif c["tipo"] == "vesper" and nivel == "completa":
            aberta = sp._pronta(c, q)
            fecha()
            fechada = sp._pronta(c | {"pisca": True}, q) if sp.piscada(c) else None
            im, x, y = aberta
            x0, y0, x1, y1 = max(0, -x - 8), max(0, -y - 8), min(im.width, W - x + 8), min(im.height, H - y + 8)     # só o que aparece, com folga para respirar
            if x1 > x0 and y1 > y0:
                corte = (x0, y0, x1, y1)
                partes.append({"parte": "vesper", "im": im.crop(corte), "pisca": fechada and fechada[0].crop(corte), "x": x + x0, "y": y + y0,
                               "apoio": (x + im.width / 2, min(y + im.height, H)), "fase": al.uniform(0, 4)})
        elif c["tipo"] == "poeira" and nivel == "completa":
            poeira(c, False)
        else:
            r = sp._pronta(c, q)
            if r:
                por(*r)
    if nivel == "completa" and not any(p["parte"] == "poeira" for p in partes):
        poeira({"cor": "#ffe3a3", "quantidade": 26, "semente": 4, "opacidade": .55}, True)
    fecha()
    sp._guardadas.clear()
    return partes


# ================================================================ escolhas e serviço
def conf() -> dict:
    d = sp._conf()
    return {"nivel": d["animacao"] if d["animacao"] in dict(NIVEIS) else "parado", "bateria": d["bateria"]}


def animavel(saida: str) -> dict | None:
    """O projeto do papel que está neste monitor, se foi montado aqui. Outro papel de parede não anima."""
    ok, arq = sc.nmsg("wallpaper-get", saida)
    return sp._conf()["projetos"].get(arq.strip()) if ok else None


def estado() -> str:
    """O que a animação está fazendo agora, em uma frase."""
    if conf()["nivel"] == "parado":
        return "Desligada: nenhum processo rodando."
    try:
        return json.loads(ESTADO.read_text())["frase"]
    except (OSError, ValueError, KeyError):
        return "Começando…"


def unidade(nome: str, texto: str | None, ligar: bool = True) -> sc.Resultado:
    """Cria e liga (texto) ou desliga e apaga (None) uma unidade do systemd da pessoa."""
    arq = UNIDADES / nome
    if _TESTE:
        return True, ""
    if texto is None:
        if arq.exists():
            sc.run("systemctl", "--user", "disable", "--now", nome)
            arq.unlink(missing_ok=True)
            sc.run("systemctl", "--user", "daemon-reload")
        return True, ""
    if not arq.exists() or arq.read_text() != texto:
        arq.parent.mkdir(parents=True, exist_ok=True)
        arq.write_text(texto)
        sc.run("systemctl", "--user", "daemon-reload")
    return sc.run("systemctl", "--user", "enable", "--now", nome) if ligar else (True, "")


def programa(arq: str, *args: str) -> str:
    return " ".join([f'/usr/bin/python3 "{Path(__file__).resolve().with_name(arq)}"', *args])


def _servico(ligado: bool) -> sc.Resultado:
    if _TESTE:
        p = _processos.pop("vivo", None)
        if p and p.poll() is None:
            if ligado:
                _processos["vivo"] = p
                return True, ""
            p.terminate()
            p.wait(5)
        if ligado:
            _processos["vivo"] = subprocess.Popen(["/usr/bin/python3", str(Path(__file__).resolve().with_name("sidera-papel-vivo"))])
        return True, ""
    return unidade(SERVICO, f"""[Unit]
Description=Sidera: papel de parede animado da Vésper
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart={programa("sidera-papel-vivo")}
Restart=on-failure
RestartSec=5
Nice=10

[Install]
WantedBy=graphical-session.target
""" if ligado else None)


def mudar(**novos) -> sc.Resultado:
    """nivel e/ou bateria. O processo só existe com a animação ligada; ligado, ele relê as escolhas sozinho."""
    if novos.get("nivel", "parado") not in dict(NIVEIS) or novos.get("bateria", "parar") not in dict(BATERIA):
        return False, "opção desconhecida"
    if novos.get("nivel", "parado") != "parado" and not sc.run("python3", "-c", "import gi; gi.require_version('Gtk4LayerShell', '1.0')")[0]:
        return False, "falta o pacote gtk4-layer-shell"
    with sp._trava():
        d = sp._conf()
        d["animacao"], d["bateria"] = novos.get("nivel", d["animacao"]), novos.get("bateria", d["bateria"])
        sp._gravar(d)
    ligada = d["animacao"] != "parado"
    if not ligada:
        ESTADO.unlink(missing_ok=True)
    ok, out = _servico(ligada)
    if not ok:
        return False, f"não consegui ligar a animação: {out}"
    if not ligada:
        return True, "Animação desligada."
    if not any(animavel(n) for n, *_ in sp.telas()):
        return True, "Ligada. O papel de agora não é um dos montados aqui: use um Papel da Vésper para ele ganhar vida."
    return True, f"Animação: {dict(NIVEIS)[d['animacao']].split(':')[0].lower()}."
