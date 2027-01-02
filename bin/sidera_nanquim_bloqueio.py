"""sidera_nanquim_bloqueio — a tela de bloqueio do Nanquim: uma página de mangá em cinco quadros.

Quem bloqueia, pede a senha e lê a digital é o Noctalia, como sempre. Aqui só se desenha:
  - a página, que é a imagem de fundo;
  - os widgets do próprio Noctalia em cima dela (hora, data, clima, botões da música e o campo da senha);
  - sistema, avisos e disco, que o Noctalia não tem neste formato: figuras feitas por um ajudante que só existe com a tela bloqueada
    (ganchos session_locked e session_unlocked). Se ele falhar, ficam os quadros sem essas figuras, e a senha funciona igual.

As figuras ficam na memória ($XDG_RUNTIME_DIR): o texto dos avisos não vai para o disco.
"""
from __future__ import annotations

import fcntl
import hashlib
import html
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import cairo

import sidera_comum as sc
import sidera_nanquim as sn
import sidera_nanquim_arte as arte

VIVAS = Path(os.environ.get("XDG_RUNTIME_DIR") or "/tmp") / "sidera-nanquim-bloqueio"
VAZIO = sn.ARTE / "vazio.png"
CX, CY, CW, CH = 637, 838, 506, 158                         # a caixa da senha, com lugar para os recados do Noctalia em cima do campo
#         figura viva: (largura, altura) nas medidas da prévia
FIGURAS = {"sistema": (344, 398), "avisos": (408, 470), "disco": (440, 312)}
TAMANHO = {"clima": (400, 330), "sistema": (344, 398), "avisos": (408, 470), "musica": (440, 378)}
#         quadro: contorno na página e o lugar livre dentro dele (x, y, largura, altura)
AREAS = {"bl_q1": ([(24, 24), (560, 24), (500, 500), (24, 540)], (56, 68, 400, 430)),
         "bl_q2": ([(24, 562), (497, 522), (430, 1056), (24, 1056)], (60, 606, 370, 420)),
         "bl_q3": ([(1404, 24), (1896, 24), (1896, 600), (1377, 566)], (1446, 64, 408, 470)),
         "bl_q4": ([(1376, 588), (1896, 622), (1896, 1056), (1354, 1056)], (1416, 636, 440, 400))}
DONO = {"nq_clima": "clima", "nq_sistema": "sistema", "nq_avisos": "avisos", "nq_disco": "musica", "nq_antes": "musica", "nq_tocar": "musica",
        "nq_depois": "musica"}
ALTURA_AVISO = 100


# ================================================================ a página
def tem_clima() -> bool:
    """O Noctalia sabe de que lugar é o clima? Sem isso, o widget dele só diria "Sem lo…"."""
    c, l = sc._noctalia_tabela("weather") or {}, sc._noctalia_tabela("location") or {}
    return c.get("enabled", True) and bool(l.get("auto_locate") or l.get("address") or l.get("latitude") or l.get("longitude"))


def onde(op: dict, conteudo: str) -> str:
    return next((q for q in sn.QUADROS if op[q] == conteudo), "")


def lugar(q: str, conteudo: str) -> tuple[float, float, float]:
    """(x, y, escala) do conteúdo dentro do quadro. Só diminui, quando o quadro é menor que o original dele."""
    x, y, l, a = AREAS[q][1]
    w, h = TAMANHO[conteudo]
    return x, y, min(1, l / w, a / h)


def _citacao(cr, c: dict, x: float, y: float, w: float, h: float) -> None:
    """A citação da área de trabalho, do maior tamanho que couber."""
    import gi
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import Pango, PangoCairo
    frase, autor = sc.frase_atual()
    arte.estrela(cr, x + 20, y + 20, 20)
    arte.cor(cr, c["ativo"])
    cr.fill()
    if not frase.strip():
        arte.texto(cr, sc.sl.tr("Escreva a citação em Widgets"), x, y + 84, 21, 400, c["apoio"], largura=w)
        return
    for tam in range(34, 15, -2):
        lay = PangoCairo.create_layout(cr)
        f = Pango.FontDescription()
        f.set_family("Outfit")
        f.set_weight(Pango.Weight(600))
        f.set_absolute_size(tam * Pango.SCALE)
        lay.set_font_description(f)
        lay.set_width(int(w * Pango.SCALE))
        lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        lay.set_text(frase.strip(), -1)
        if lay.get_pixel_size()[1] <= h - 120:
            break
    else:
        lay.set_height(int((h - 120) * Pango.SCALE))
        lay.set_ellipsize(Pango.EllipsizeMode.END)
    arte.cor(cr, c["texto"])
    cr.move_to(x, y + 62)
    PangoCairo.show_layout(cr, lay)
    if autor.strip():
        arte.texto(cr, "— " + autor.strip(), x, y + 62 + lay.get_pixel_size()[1] + 38, 21, 400, c["apoio"], largura=w)


def _dentro(x: float, y: float, pts) -> bool:
    r = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            r = not r
    return r


def molduras(ws: dict, mex: dict) -> list[tuple[float, float, float, float]]:
    """As caixas desenhadas atrás dos widgets do centro e dos que a pessoa tirou do quadro, nas medidas da prévia."""
    def ret(i):
        w = ws[i]
        kx, ky, e = 1920 / w["placement_width"], 1080 / w["placement_height"], min(w["placement_width"] / 1920, w["placement_height"] / 1080)
        l, a = w["box_width"] / e, w["box_height"] / e
        return w["cx"] * kx - l / 2, w["cy"] * ky - a / 2, l, a

    def folga(r, e, c, d, b):
        return tuple(round(v, 1) for v in (r[0] - e, r[1] - c, r[2] + e + d, r[3] + c + b))
    r = []
    h, d = (folga(ret(i), 14, 8, 14, b) if i in ws else None for i, b in (("nq_hora", 18), ("nq_data", 18)))
    if h and d and h[0] < d[0] + d[2] and d[0] < h[0] + h[2] and h[1] < d[1] + d[3] and d[1] < h[1] + h[3]:      # juntas: uma caixa só
        x, y = min(h[0], d[0]), min(h[1], d[1])
        r.append((x, y, round(max(h[0] + h[2], d[0] + d[2]) - x, 1), round(max(h[1] + h[3], d[1] + d[3]) - y, 1)))
    else:
        r += [x for x in (h, d) if x]
    for i, w in ws.items():
        if w["type"] == "login_box":
            r.append(folga(ret(i), 24, 80, 24, 18))
        elif i in mex and i in ("nq_clima", "nq_sistema", "nq_avisos", "nq_disco"):
            x, y, l, a = ret(i)
            if not any(_dentro(x + l / 2, y + a / 2, pts) for pts, _ in AREAS.values()):
                r.append(folga((x, y, l, a), 18, 18, 18, 18))
    return r


def pagina(W: int, H: int, op: dict, c: dict, com_vesper: bool, com_clima: bool = True, caixas=((776, 62, 412, 190), (CX, CY, CW, CH)), foto=None) -> cairo.ImageSurface:
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(s)
    sx, sy = W / 1920, H / 1080
    k = min(sx, sy)
    arte.cor(cr, c["texto"] if op["versao"] == "pb" else c["bloco"])
    cr.paint()

    def area(pts):
        arte.poligono(cr, [(x * sx, y * sy) for x, y in pts])
    nivel = op["reticula"]
    for q, (pts, (lx, ly, ll, la)) in AREAS.items():
        que = op[q]
        x0, y0 = min(x for x, _ in pts), min(y for _, y in pts)
        w, h = max(x for x, _ in pts) - x0, max(y for _, y in pts) - y0
        esq = x0 < 960
        cr.save()
        area(pts)
        cr.clip()
        arte.cor(cr, c["papel" if que == "sistema" else "fundo"])
        cr.paint()
        if que == "sistema":
            arte.pontinhos(cr, x0 * sx, y0 * sy, (w + 1) * sx, h * sy, 10 * k, (1, 0), (.1, .9), c["fundo"], nivel, .6)
        elif que == "musica":
            arte.pontinhos(cr, (x0 + w - 256) * sx, (y0 + 52) * sy, 256 * sx, (h - 52) * sy, 11 * k, (1, 1), (.15, .1), c["reticula"], nivel, .8)
        elif que == "nada":
            arte.pontinhos(cr, x0 * sx, y0 * sy, (w + 4) * sx, (h + 4) * sy, 14 * k, (0, 0) if esq else (1, 0), (1, 1) if esq else (0, 1), c["reticula"], nivel, .8)
        elif que == "citacao" or que == "clima" and not com_clima:
            cr.translate(lx * sx, ly * sy)
            cr.scale(k, k)
            if que == "citacao":
                _citacao(cr, c, 0, 0, ll - 10, la)
            else:
                arte.estrela(cr, 30, 36, 26)
                arte.cor(cr, c["ativo"])
                cr.fill()
                arte.texto(cr, sc.sl.tr("Clima"), 74, 48, 34, 700, c["texto"])
                arte.texto(cr, sc.sl.tr("Escolha a cidade nas Configurações"), 14, 108, 21, 400, c["apoio"], largura=ll - 14)
                arte.texto(cr, sc.sl.tr("do Noctalia, em Localização."), 14, 138, 21, 400, c["apoio"], largura=ll - 14)
        cr.restore()

    cr.save()                                                                                       # o centro
    area([(584, 24), (1380, 24), (1330, 1056), (454, 1056)])
    cr.clip()
    x0, w = 454 * sx, 926 * sx
    if foto is not None:
        z = max(w / foto.width, (H - 48 * sy) / foto.height)
        im = foto.resize((math.ceil(foto.width * z), math.ceil(foto.height * z)))
        arte.por_imagem(cr, im, x0 + (w - im.width) / 2, 24 * sy + (H - 48 * sy - im.height) / 2)
    else:
        cr.save()
        cr.translate(x0, 24 * sy)
        arte.cena(cr, w, H - 48 * sy, c, 7, .5, .5, .38 * min(1, w / (H * .8)), nivel)
        cr.restore()
        if com_vesper and (im := arte.vesper(round(720 * k), c["texto"] if op["contorno"] else "")):
            arte.por_imagem(cr, im, 890 * sx - im.width / 2, 1056 * sy - im.height)
    cr.restore()
    for x, y, l, a in caixas:
        x, l, y, a = x * sx, l * sx, y * sy, a * sy
        for d, cor in ((0, "fundo"), (4, "texto"), (8, "fundo")):
            arte.cor(cr, c[cor])
            cr.rectangle(x + d * k, y + d * k, l - 2 * d * k, a - 2 * d * k)
            cr.fill()
    return s


def _papel_da_pessoa(doc: dict, tela: str) -> Path | None:
    """O papel de parede da aparência Sidera. doc = as configurações nela."""
    for cam in (("wallpaper", "monitors", tela, "path"), ("wallpaper", "default", "path")):
        p = sn._pegar(doc, cam)
        if isinstance(p, str) and (p := Path(p).expanduser()).is_file():
            return p
    return None


def fundo(op: dict, doc: dict | None = None, ws: dict | None = None, mex: dict | None = None) -> Path:
    import sidera_mascote as sm
    c, com, clima = sn.cores(op), sm.em("bloqueio"), tem_clima()
    W, H = sc.resolucao_tela()
    tela, LW, LH = sc._tela_widgets()
    caixas = molduras(ws if ws is not None else widgets(op, tela, LW, LH), mex or {})
    de = _papel_da_pessoa(doc or {}, tela) if op["bl_centro"] == "papel" else None
    frase = sc.frase_atual() if onde(op, "citacao") else ""
    chave = hashlib.sha1(json.dumps([arte.VERSAO_ARTE, 4, c, [op[k] for k in ("versao", "reticula", "contorno", *sn.QUADROS)], com, clima, W, H, caixas, frase,
                                     [str(de), de.stat().st_mtime] if de else "", sc.sl.tr("Clima")], sort_keys=True).encode()).hexdigest()[:10]
    p = arte.PASTA / f"bloqueio-{chave}.png"
    if not p.exists():
        foto = None
        if de:
            try:
                from PIL import Image
                with Image.open(de) as im:
                    foto = im.convert("RGB")
                if op["versao"] == "pb":
                    foto = foto.convert("L")
                foto = foto.convert("RGBA")
            except Exception as e:                          # noqa: BLE001  imagem que não abre: fica a lua
                print(f"papel do centro: {e}", file=sys.stderr)
        arte.PASTA.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".parte")
        pagina(W, H, op, c, com, clima, caixas, foto).write_to_png(str(tmp))
        tmp.replace(p)
        for velho in sorted(arte.PASTA.glob("bloqueio-*.png"), key=lambda x: x.stat().st_mtime)[:-6]:
            velho.unlink()
    return p


# ================================================================ os widgets do Noctalia
def widgets(op: dict, tela: str, W: int, H: int) -> dict:
    e = min(W / 1920, H / 1080)

    def w(tipo, x, y, larg, alt, **ajustes):                # x, y = canto, nas medidas da prévia
        return {"type": tipo, "enabled": True, "output": tela, "rotation": 0.0, "cx": round((x + larg / 2) * W / 1920, 2),
                "cy": round((y + alt / 2) * H / 1080, 2), "box_width": round(larg * e, 2), "box_height": round(alt * e, 2),
                "placement_width": float(W), "placement_height": float(H), "settings": {"background": False} | ajustes}
    lingua = (os.environ.get("LC_TIME") or os.environ.get("LANG") or "pt")[:2]
    data = "{:%A, %d de %B}" if lingua in ("pt", "es") else "{:%A, %d %B}"
    hora = {"clock_style": "digital", "shadow": False, "center_text": True, "color": "on_surface"}
    r = {}
    if op["bl_hora"]:
        r["nq_hora"] = w("clock", 790, 70, 384, 130, format="{:%H:%M}", font_family="Outfit", **hora)
    if op["bl_data"]:
        r["nq_data"] = w("clock", 800, 200, 364, 34, format=data, font_family="Outfit", **hora)
    for q in sn.QUADROS:
        que = op[q]
        if que not in TAMANHO or que == "clima" and not tem_clima():
            continue
        x, y, z = lugar(q, que)
        if que == "clima":
            r["nq_clima"] = w("weather", x, y, 400 * z, 330 * z, show_forecast=True, forecast_days=4, color="on_surface", font_family="Outfit", shadow=False)
            continue
        fig = "disco" if que == "musica" else que
        r[f"nq_{fig}"] = w("sticker", x, y, FIGURAS[fig][0] * z, FIGURAS[fig][1] * z, image_path=str(VAZIO), opacity=1.0)
        if que == "musica":
            for i, (ident, glifo, acao) in enumerate((("antes", "player-track-prev", "previous"), ("tocar", "player-pause", "toggle"), ("depois", "player-track-next", "next"))):
                r[f"nq_{ident}"] = w("button", x + (4 + i * 80) * z, y + 324 * z, 66 * z, 54 * z, glyph=glifo, label="", command=f"noctalia msg media {acao}", variant="primary")
                r[f"nq_{ident}"]["settings"]["background"] = True
                r[f"nq_{ident}"]["settings"]["background_radius"] = 0.0
    r[f"lockscreen-login-box@{tela}"] = w("login_box", CX + 24, CY + 80, CW - 48, 60, layout="compact", background_opacity=0.0, input_opacity=0.0,
                                          background_color="surface", background_radius=0.0, input_radius=6.0 if op["cantos"] == "leves" else 0.0,
                                          center_password_text=True, show_caps_lock=True, show_password_reveal=True, show_login_button=True,
                                          show_session_buttons=False, show_keyboard_layout=False, show_media=False, show_media_controls=False,
                                          show_weather=False, show_unlock_hint=True)
    del r[f"lockscreen-login-box@{tela}"]["settings"]["background"]
    return r


# ================================================================ o que a pessoa mexe no editor do Noctalia
ORDEM = ("lockscreen_widgets", "widget_order")
LUGAR = ("cx", "cy", "box_width", "box_height")


def _meu(ident: str) -> bool:
    return ident.startswith(("nq_", "lockscreen-login-box@"))


def guardar_edicao(pessoais: dict, c: tuple, agora, posto) -> None:
    """Chamado por sidera_nanquim._devolver: anota a diferença entre o widget de agora e o que o Nanquim pôs."""
    if c == ORDEM:
        novos = [i for i in agora if not _meu(i)] if isinstance(agora, list) else []
        pessoais.pop(c, None)
        if novos:
            pessoais[c] = novos                             # só os que ela acrescentou
        return
    if len(c) != 3 or c[1] != "widget" or not isinstance(agora, dict):
        return
    dif = dict(pessoais.get(c, {}))
    for k in (*LUGAR, "rotation"):
        if k in agora and not sn._igual(agora[k], posto.get(k)):
            dif[k] = agora[k]
            if k in LUGAR:
                dif["de"] = [agora.get("placement_width", posto["placement_width"]), agora.get("placement_height", posto["placement_height"])]
    aj = {k: v for k, v in agora.get("settings", {}).items() if k != "image_path" and not sn._igual(v, posto.get("settings", {}).get(k))}
    if aj:
        dif["settings"] = dif.get("settings", {}) | aj
    if dif:
        pessoais[c] = dif


def com_edicao(w: dict, dif: dict) -> dict:
    """O widget do Nanquim com o que a pessoa mudou; a posição acompanha se a escala ou a resolução mudar."""
    kx, ky = (w["placement_width"] / dif["de"][0], w["placement_height"] / dif["de"][1]) if dif.get("de") else (1, 1)
    k = {"cx": kx, "cy": ky, "box_width": min(kx, ky), "box_height": min(kx, ky), "rotation": 1}
    return w | {a: round(dif[a] * z, 2) for a, z in k.items() if a in dif} | {"settings": w["settings"] | dif.get("settings", {})}


def tirados_no_editor(op: dict, velhas: dict, doc: dict, posto: dict) -> dict:
    """Apagar um widget no editor é o mesmo que desligá-lo nas opções."""
    havia, ha = posto.get(sn._txt(ORDEM)), sn._pegar(doc, ORDEM)
    if not isinstance(havia, list) or not isinstance(ha, list):
        return op
    op = dict(op)
    for i in set(havia) - set(ha):
        k = {"nq_hora": "bl_hora", "nq_data": "bl_data"}.get(i)
        if k and op[k] == velhas[k]:
            op[k] = False
        elif i in ("nq_clima", "nq_sistema", "nq_avisos", "nq_disco") and (q := onde(velhas, DONO[i])) and op[q] == velhas[q]:
            op[q] = "nada"
    return op


def esquecer_posicoes(pessoais: dict, op: dict, velhas: dict, todas: bool) -> None:
    """Mudou de quadro: a posição antiga não vale mais para esse conteúdo."""
    foram = {v for q in sn.QUADROS if op[q] != velhas[q] for v in (op[q], velhas[q])}
    for c in [c for c in pessoais if c[0] == "lockscreen_widgets"]:
        if todas or len(c) == 3 and DONO.get(c[2]) in foram:
            del pessoais[c]


def editar() -> int:
    """Abre o editor do Noctalia e, quando ele fecha, refaz a página: as caixas acompanham os widgets."""
    if not sc.nmsg("lockscreen-widgets-edit")[0]:
        return 1

    def aberto():
        ok, out = sc.run("umbriel", "layers")
        return ok and "lockscreen-widgets-editor" in out
    fim = time.monotonic() + 5
    while not aberto():
        if time.monotonic() > fim:
            return 1
        time.sleep(.2)
    while aberto():
        time.sleep(.5)
    time.sleep(.6)                                          # o Noctalia grava ao fechar
    sn.atualizar()
    return 0


def alvo(op: dict, doc: dict, pessoais: dict) -> dict:
    """O pedaço do settings.toml desta tela (ver sidera_nanquim.alvo)."""
    tela, W, H = sc._tela_widgets()
    mex = {c[2]: v for c, v in pessoais.items() if c[:2] == ("lockscreen_widgets", "widget")}
    ws = {i: com_edicao(w, mex[i]) if i in mex else w for i, w in widgets(op, tela, W, H).items()}
    try:
        p = fundo(op, doc, ws, mex)
    except Exception as e:                                  # noqa: BLE001  sem a página, o bloqueio fica como está
        print(f"bloqueio do Nanquim: {e}", file=sys.stderr)
        return {}
    ordem = sn._pegar(doc, ("lockscreen_widgets", "widget_order"))
    outras = [i for i in (ordem if isinstance(ordem, list) else []) if i.startswith("lockscreen-login-box@") and i not in ws]
    outras += [i for i in pessoais.get(ORDEM, []) if i not in outras]
    r = {("lockscreen", "wallpaper"): str(p), ("lockscreen", "blur_intensity"): 0.0, ("lockscreen", "blurred_desktop"): False,
         ("lockscreen", "tint_intensity"): 0.0, ("lockscreen_widgets", "enabled"): True, ("lockscreen_widgets", "widget_order"): [*ws, *outras]}
    r |= {("lockscreen_widgets", "widget", i): w for i, w in ws.items()}
    if figuras(op):
        prog = str(Path(__file__).resolve().parent / "sidera-nanquim")
        if (Path.home() / ".local/bin/sidera-nanquim").exists():
            prog = "~/.local/bin/sidera-nanquim"            # a pasta do projeto pode mudar de lugar; o atalho não
        for gancho, cmd in (("session_locked", "bloqueou"), ("session_unlocked", "desbloqueou")):
            tem = sn._pegar(doc, ("hooks", gancho))
            if tem is sn.AUSENTE:
                tem = (sc._noctalia_tabela("hooks") or {}).get(gancho, [])
            tem = [tem] if isinstance(tem, str) else list(tem)
            r[("hooks", gancho)] = [*(x for x in tem if "sidera-nanquim" not in x), f"{prog} {cmd}"]
    return r


# ================================================================ as figuras vivas
def figuras(op: dict) -> list[str]:
    """As que têm quadro agora."""
    return [f for f, que in (("sistema", "sistema"), ("avisos", "avisos"), ("disco", "musica")) if onde(op, que)]


def _tela(nome: str, e: float):
    w, h = FIGURAS[nome]
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, round(w * e), round(h * e))
    cr = cairo.Context(s)
    cr.scale(e, e)
    return s, cr, w, h


_cpu = (0, 0)


def medir() -> list[tuple[str, str, float]]:
    """(nome, valor escrito, 0 a 1) de CPU, memória, temperatura e disco. O que não der para ler fica com um traço."""
    global _cpu
    r = []
    try:
        v = [int(x) for x in Path("/proc/stat").read_text().split("\n", 1)[0].split()[1:9]]
        tot, par = sum(v), v[3] + v[4]
        dt, dp = tot - _cpu[0], par - _cpu[1]
        _cpu = (tot, par)
        u = 1 - dp / dt if dt else 0
        r.append(("CPU", f"{u * 100:.0f}%", u))
    except (OSError, ValueError, IndexError):
        r.append(("CPU", "–", 0))
    try:
        m = dict(re.findall(r"(\w+):\s+(\d+)", Path("/proc/meminfo").read_text()))
        t, d = int(m["MemTotal"]), int(m["MemAvailable"])
        r.append(("Memória", f"{(t - d) / 1048576:.1f} GB".replace(".", ","), 1 - d / t))
    except (OSError, KeyError, ValueError):
        r.append(("Memória", "–", 0))
    g = _temperatura()
    r.append(("Temp.", f"{g:.0f}°" if g else "–", min(1, g / 100)))
    try:
        v = os.statvfs(Path.home())
        u = 1 - v.f_bavail / v.f_blocks
        r.append(("Disco", f"{u * 100:.0f}%", u))
    except (OSError, ZeroDivisionError):
        r.append(("Disco", "–", 0))
    return r


def _temperatura() -> float:
    for h in sorted(Path("/sys/class/hwmon").glob("hwmon*")):
        try:
            if (h / "name").read_text().strip() in ("coretemp", "k10temp", "zenpower", "cpu_thermal"):
                return int((h / "temp1_input").read_text()) / 1000
        except (OSError, ValueError):
            continue
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    except (OSError, ValueError):
        return 0


def sistema(c: dict, e: float, dados) -> cairo.ImageSurface:
    s, cr, _w, _h = _tela("sistema", e)
    for i, (nome, valor, u) in enumerate(dados):
        x, y = 2 + i % 2 * 177, 2 + i // 2 * 204
        arte.cor(cr, c["papel"])
        cr.rectangle(x, y, 163, 190)
        cr.fill()
        h = 184 * max(.03, min(1, u))
        topo = y + 187 - h
        cr.save()
        cr.rectangle(x + 3, y + 3, 157, 184)
        cr.clip()
        cheio = [(x, topo + 5), (x + 163, topo - 5), (x + 163, y + 190), (x, y + 190)]
        arte.poligono(cr, cheio)
        arte.cor(cr, c["nivel"])
        cr.fill()
        # o texto muda de tinta exatamente na linha do nível: lê-se nos dois lados
        for dentro in (False, True):
            cr.save()
            if dentro:
                arte.poligono(cr, cheio)
            else:
                arte.poligono(cr, [(x, y), (x + 163, y), (x + 163, topo - 5), (x, topo + 5)])
            cr.clip()
            tinta = sn.sobre(c["nivel"], "#0A0A0A", "#FFFFFF") if dentro else sn.sobre(c["papel"], c["fundo"], c["texto"])
            arte.texto(cr, valor, x + 17, topo - 18 if u < .3 else y + 170, 33, 700, tinta, largura=140)
            cr.restore()
        # o nome fica numa etiqueta de papel: o nível nunca corta as letras
        rot, tinta = sc.sl.tr(nome), sn.sobre(c["papel"], c["fundo"], c["texto"])
        l = arte.texto(cr, rot, -9999, 0, 20, 500, tinta)
        arte.cor(cr, c["papel"])
        cr.rectangle(x, y, l + 28, 46)
        cr.fill()
        arte.texto(cr, rot, x + 17, y + 33, 20, 500, tinta)
        cr.restore()
        arte.cor(cr, sn.sobre(c["papel"], c["fundo"], c["texto"]))
        cr.set_line_width(3)
        cr.rectangle(x + 1.5, y + 1.5, 160, 187)
        cr.stroke()
    return s


def avisos(c: dict, e: float, lista: list, ocultar: bool) -> cairo.ImageSurface:
    s, cr, w, _h = _tela("avisos", e)
    tr = sc.sl.tr
    arte.texto(cr, tr("Notificações"), 4, 34, 30, 700, c["texto"])
    if lista:
        t = str(sum(n["n"] for n in lista))
        l = max(34, arte.texto(cr, t, -999, 0, 19, 600, c["texto"]) + 20)
        arte.cor(cr, c["ativo"])
        cr.rectangle(w - 4 - l, 8, l, 32)
        cr.fill()
        arte.texto(cr, t, w - 4 - l / 2, 31, 19, 600, c["sobre_ativo"], "c")

    def linha(y):
        arte.cor(cr, c["texto"])
        cr.rectangle(4, y, w - 8, 3)
        cr.fill()
    linha(62)
    if not lista:
        arte.texto(cr, tr("Nada novo desde o bloqueio"), 4, 104, 21, 400, c["apoio"])
    for i, n in enumerate(lista[:4]):
        y = 62 + i * ALTURA_AVISO
        if i:
            linha(y)
        h = arte.texto(cr, n["hora"], w - 4, y + 40, 20, 400, c["texto"], "d")
        arte.texto(cr, n["app"], 4, y + 40, 22, 600, c["texto"], largura=w - h - 24)
        sub = tr("1 nova" if n["n"] == 1 else f"{n['n']} novas") if ocultar or not n["texto"] else n["texto"]
        arte.texto(cr, sub, 4, y + 73, 21, 400, c["apoio"], largura=w - 8)
    return s


def disco(c: dict, e: float, d: dict, capa) -> cairo.ImageSurface:
    s, cr, w, _h = _tela("disco", e)
    arte.vinil(cr, 104, 104, 100, c, 0, capa)
    titulo, artista = (d.get("title") or "", d.get("artist") or "") if d else (sc.sl.tr("Nada tocando"), "")
    for txt, y, tam, peso, cor in ((titulo, 262, 36, 700, "texto"), (artista, 298, 22, 400, "apoio")):
        l = arte.texto(cr, txt, -9999, 0, tam, peso, c[cor])
        arte.cor(cr, c["fundo"])                            # fundo liso: a retícula não passa atrás do texto
        cr.rectangle(0, y - tam, min(w, l + 12), tam * 1.34)
        cr.fill() if txt else cr.new_path()
        arte.texto(cr, txt, 4, y, tam, peso, c[cor], largura=w - 8)
    return s


# ================================================================ o ajudante
def _limpo(t: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", t)).split())[:160]


class Ajudante:
    def __init__(self):
        self.op = sn.op_de("bloqueio")
        self.c = sn.cores(self.op)
        W, H = sc.resolucao_tela()
        self.e = min(W / 1920, H / 1080)
        self.lista: list[dict] = []
        self.fim = threading.Event()
        self.novo = threading.Event()
        self.vistos: dict[str, str] = {}
        self.capa_url, self.capa = None, None
        self.p: subprocess.Popen | None = None

    def ouvir(self):
        """Os avisos que chegam enquanto a tela está bloqueada. Ninguém precisa ficar ouvindo antes disso."""
        try:
            self.p = subprocess.Popen(["busctl", "--user", "--json=short", "--match=type='method_call',interface='org.freedesktop.Notifications',member='Notify'", "monitor"],
                                      stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            for l in self.p.stdout:
                try:
                    d = json.loads(l)
                    if d.get("member") != "Notify":
                        continue
                    app, _id, _ic, titulo, corpo, *_ = d["payload"]["data"]
                except (ValueError, KeyError, TypeError):
                    continue
                self.chegou(_limpo(app), _limpo(titulo), _limpo(corpo))
        except OSError:
            pass

    def chegou(self, app: str, titulo: str, corpo: str):
        app = app or titulo or "Aviso"
        velho = next((n for n in self.lista if n["app"] == app), None)
        if velho:
            self.lista.remove(velho)
        t = "" if self.op["bl_oculto"] else ": ".join(x for x in (titulo if titulo != app else "", corpo) if x)
        self.lista.insert(0, {"app": app[:1].upper() + app[1:], "texto": t, "hora": time.strftime("%H:%M"), "n": (velho or {"n": 0})["n"] + 1} | {"chave": app})
        self.novo.set()

    def por(self, nome: str, s: cairo.ImageSurface):
        """Guarda com nome novo (o Noctalia só relê a figura quando o caminho muda) e troca o caminho."""
        soma = hashlib.sha1(bytes(s.get_data())).hexdigest()[:12]
        if self.vistos.get(nome) == soma:
            return
        p = VIVAS / f"{nome}-{soma}.png"
        s.write_to_png(str(p))
        if sc.nmsg("config-set", f"lockscreen_widgets.widget.nq_{nome}.settings.image_path", json.dumps(str(p)))[0]:
            self.vistos[nome] = soma
        for velho in VIVAS.glob(f"{nome}-*.png"):
            if velho != p:
                velho.unlink(missing_ok=True)

    def musica(self) -> dict:
        ok, out = sc.run("playerctl", "metadata", "--format", "{{title}}\t{{artist}}\t{{mpris:artUrl}}", timeout=2)
        if not ok or "\t" not in out:
            return {}
        t, a, u = (out.split("\t") + ["", ""])[:3]
        if u != self.capa_url:
            self.capa_url, self.capa = u, None
            try:
                self.capa = arte.capa(u.strip())
            except Exception:                               # noqa: BLE001  sem internet: fica a estrela
                pass
        return {"title": t.strip(), "artist": a.strip()}

    def rodar(self):
        VIVAS.mkdir(mode=0o700, parents=True, exist_ok=True)
        if onde(self.op, "avisos"):
            threading.Thread(target=self.ouvir, daemon=True).start()
        medir()
        time.sleep(.25)
        volta = 0
        while not self.fim.is_set():
            for nome, faz in (("avisos", lambda: avisos(self.c, self.e, self.lista, self.op["bl_oculto"])),
                              ("disco", lambda: disco(self.c, self.e, self.musica(), self.capa)),
                              ("sistema", lambda: sistema(self.c, self.e, medir()))):
                if nome in figuras(self.op) and (nome != "sistema" or volta % 3 == 0):
                    try:
                        self.por(nome, faz())
                    except Exception as e:                  # noqa: BLE001  um quadro com problema não derruba os outros
                        print(f"{nome}: {e}", file=sys.stderr)
            volta += 1
            if volta % 6 == 0 and not bloqueada():
                break                                       # o aviso de desbloqueio não veio
            self.novo.wait(5 if na_tomada() else 15)
            self.novo.clear()

    def sair(self, *_):
        self.fim.set()
        self.novo.set()

    def arrumar(self):
        if self.p:
            self.p.terminate()
        for nome in figuras(self.op):
            sc.nmsg("config-set", f"lockscreen_widgets.widget.nq_{nome}.settings.image_path", json.dumps(str(VAZIO)))
        for p in VIVAS.glob("*.png"):
            p.unlink(missing_ok=True)


def na_tomada() -> bool:
    fontes = [p.read_text().strip() for p in Path("/sys/class/power_supply").glob("A*/online")]
    return not fontes or "1" in fontes


def bloqueada() -> bool:
    ok, out = sc.nmsg("status")
    m = re.search(r'"(?:session_)?locked"\s*:\s*(true|false)', out) if ok else None
    return m is None or m.group(1) == "true"


def bloqueou() -> int:
    if not sn.ativo("bloqueio"):
        return 0
    VIVAS.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(VIVAS / "trava", "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0                                        # já tem um
        f.write(str(os.getpid()))
        f.flush()
        a = Ajudante()
        signal.signal(signal.SIGTERM, a.sair)
        try:
            a.rodar()
        finally:
            a.arrumar()
    if onde(a.op, "clima") and tem_clima() != ("nq_clima" in ((sc._noctalia_tabela("lockscreen_widgets") or {}).get("widget_order") or [])):
        sn.atualizar()                                      # a cidade foi escolhida (ou apagada) depois: vale no próximo bloqueio
    return 0


def desbloqueou() -> int:
    arq = VIVAS / "trava"
    try:
        with open(arq) as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)   # conseguiu: não há ajudante
    except OSError:
        try:
            os.kill(int(arq.read_text()), signal.SIGTERM)
        except (OSError, ValueError):
            pass
    return 0
