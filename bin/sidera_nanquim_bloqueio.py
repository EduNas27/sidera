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
#         quadro: (x, y, largura, altura) da figura viva, nas medidas da prévia
FIGURAS = {"sistema": (60, 606, 344, 398), "avisos": (1446, 64, 408, 470), "disco": (1416, 636, 440, 312)}
LIGA = {"sistema": "bl_sistema", "avisos": "bl_avisos", "disco": "bl_musica"}
ALTURA_AVISO = 100


# ================================================================ a página
def tem_clima() -> bool:
    """O Noctalia sabe de que lugar é o clima? Sem isso, o widget dele só diria "Sem lo…"."""
    c, l = sc._noctalia_tabela("weather") or {}, sc._noctalia_tabela("location") or {}
    return c.get("enabled", True) and bool(l.get("auto_locate") or l.get("address") or l.get("latitude") or l.get("longitude"))


def pagina(W: int, H: int, op: dict, c: dict, com_vesper: bool, com_clima: bool = True) -> cairo.ImageSurface:
    s = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(s)
    sx, sy = W / 1920, H / 1080
    k = min(sx, sy)
    arte.cor(cr, c["texto"] if op["versao"] == "pb" else c["bloco"])
    cr.paint()

    def area(pts):
        arte.poligono(cr, [(x * sx, y * sy) for x, y in pts])

    def dentro(pts, fundo):
        cr.save()
        area(pts)
        cr.clip()
        arte.cor(cr, c[fundo])
        cr.paint()

    nivel = op["reticula"]
    dentro([(24, 24), (560, 24), (500, 500), (24, 540)], "fundo")                                   # clima
    if not op["bl_clima"]:
        arte.pontinhos(cr, 24 * sx, 24 * sy, 540 * sx, 520 * sy, 14 * k, (0, 0), (1, 1), c["reticula"], nivel, .8)
    elif not com_clima:
        arte.estrela(cr, 86 * sx, 104 * sy, 26 * k)
        arte.cor(cr, c["ativo"])
        cr.fill()
        arte.texto(cr, sc.sl.tr("Clima"), 130 * sx, 116 * sy, 34 * k, 700, c["texto"])
        arte.texto(cr, sc.sl.tr("Escolha a cidade nas Configurações"), 70 * sx, 176 * sy, 21 * k, 400, c["apoio"])
        arte.texto(cr, sc.sl.tr("do Noctalia, em Localização."), 70 * sx, 206 * sy, 21 * k, 400, c["apoio"])
    cr.restore()
    dentro([(24, 562), (497, 522), (430, 1056), (24, 1056)], "papel")                               # sistema
    arte.pontinhos(cr, 24 * sx, 522 * sy, 474 * sx, 534 * sy, 10 * k, (1, 0), (.1, .9), c["fundo"], nivel, .6)
    cr.restore()
    dentro([(1404, 24), (1896, 24), (1896, 600), (1377, 566)], "fundo")                             # avisos
    if not op["bl_avisos"]:
        arte.pontinhos(cr, 1377 * sx, 24 * sy, 520 * sx, 576 * sy, 14 * k, (1, 0), (0, 1), c["reticula"], nivel, .8)
    cr.restore()
    dentro([(1376, 588), (1896, 622), (1896, 1056), (1354, 1056)], "fundo")                         # música
    arte.pontinhos(cr, 1640 * sx, 640 * sy, 256 * sx, 416 * sy, 11 * k, (1, 1), (.15, .1), c["reticula"], nivel, .8)
    cr.restore()

    cr.save()                                                                                       # o centro
    area([(584, 24), (1380, 24), (1330, 1056), (454, 1056)])
    cr.clip()
    x0, w = 454 * sx, 926 * sx
    cr.save()
    cr.translate(x0, 24 * sy)
    arte.cena(cr, w, H - 48 * sy, c, 7, .5, .5, .38 * min(1, w / (H * .8)), nivel)
    cr.restore()
    if com_vesper and (im := arte.vesper(round(720 * k), c["texto"] if op["contorno"] else "")):
        arte.por_imagem(cr, im, 890 * sx - im.width / 2, 1056 * sy - im.height)
    cr.restore()

    def caixa(x, y, w, h):
        x, w = x * sx, w * sx
        y, h = y * sy, h * sy
        for d, cor in ((0, "fundo"), (4, "texto"), (8, "fundo")):
            arte.cor(cr, c[cor])
            cr.rectangle(x + d * k, y + d * k, w - 2 * d * k, h - 2 * d * k)
            cr.fill()
    caixa(776, 62, 412, 190)
    caixa(CX, CY, CW, CH)
    return s


def fundo(op: dict) -> Path:
    import sidera_mascote as sm
    c, com, clima = sn.cores(op), sm.em("bloqueio"), tem_clima()
    W, H = sc.resolucao_tela()
    chave = hashlib.sha1(json.dumps([arte.VERSAO_ARTE, 3, c, [op[k] for k in ("versao", "reticula", "contorno", "bl_clima", "bl_avisos")], com, clima, W, H], sort_keys=True).encode()).hexdigest()[:10]
    p = arte.PASTA / f"bloqueio-{chave}.png"
    if not p.exists():
        arte.PASTA.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".parte")
        pagina(W, H, op, c, com, clima).write_to_png(str(tmp))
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
    r = {"nq_hora": w("clock", 790, 70, 384, 130, format="{:%H:%M}", font_family="Outfit", **hora),
         "nq_data": w("clock", 800, 200, 364, 34, format=data, font_family="Outfit", **hora)}
    if op["bl_clima"] and tem_clima():
        r["nq_clima"] = w("weather", 56, 70, 400, 330, show_forecast=True, forecast_days=4, color="on_surface", font_family="Outfit", shadow=False)
    for nome, (x, y, l, a) in FIGURAS.items():
        if op[LIGA[nome]]:
            r[f"nq_{nome}"] = w("sticker", x, y, l, a, image_path=str(VAZIO), opacity=1.0)
    if op["bl_musica"]:
        for i, (ident, glifo, acao) in enumerate((("antes", "player-track-prev", "previous"), ("tocar", "player-pause", "toggle"), ("depois", "player-track-next", "next"))):
            r[f"nq_{ident}"] = w("button", 1420 + i * 80, 960, 66, 54, glyph=glifo, label="", command=f"noctalia msg media {acao}", variant="primary")
            r[f"nq_{ident}"]["settings"]["background"] = True
            r[f"nq_{ident}"]["settings"]["background_radius"] = 0.0
    r[f"lockscreen-login-box@{tela}"] = w("login_box", CX + 24, CY + 80, CW - 48, 60, layout="compact", background_opacity=0.0, input_opacity=0.0,
                                          background_color="surface", background_radius=0.0, input_radius=6.0 if op["cantos"] == "leves" else 0.0,
                                          center_password_text=True, show_caps_lock=True, show_password_reveal=True, show_login_button=True,
                                          show_session_buttons=False, show_keyboard_layout=False, show_media=False, show_media_controls=False,
                                          show_weather=False, show_unlock_hint=True)
    del r[f"lockscreen-login-box@{tela}"]["settings"]["background"]
    return r


def alvo(op: dict, doc: dict) -> dict:
    """O pedaço do settings.toml desta tela (ver sidera_nanquim.alvo)."""
    try:
        p = fundo(op)
    except Exception as e:                                  # noqa: BLE001  sem a página, o bloqueio fica como está
        print(f"bloqueio do Nanquim: {e}", file=sys.stderr)
        return {}
    tela, W, H = sc._tela_widgets()
    ws = widgets(op, tela, W, H)
    ordem = sn._pegar(doc, ("lockscreen_widgets", "widget_order"))
    outras = [i for i in (ordem if isinstance(ordem, list) else []) if i.startswith("lockscreen-login-box@") and i not in ws]
    r = {("lockscreen", "wallpaper"): str(p), ("lockscreen", "blur_intensity"): 0.0, ("lockscreen", "blurred_desktop"): False,
         ("lockscreen", "tint_intensity"): 0.0, ("lockscreen_widgets", "enabled"): True, ("lockscreen_widgets", "widget_order"): [*ws, *outras]}
    r |= {("lockscreen_widgets", "widget", i): w for i, w in ws.items()}
    if any(op[x] for x in LIGA.values()):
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
def _tela(nome: str, e: float):
    _x, _y, w, h = FIGURAS[nome]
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
        self.op, self.c = sn.opcoes(), sn.cores()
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
        if self.op["bl_avisos"]:
            threading.Thread(target=self.ouvir, daemon=True).start()
        medir()
        time.sleep(.25)
        volta = 0
        while not self.fim.is_set():
            for nome, faz in (("avisos", lambda: avisos(self.c, self.e, self.lista, self.op["bl_oculto"])),
                              ("disco", lambda: disco(self.c, self.e, self.musica(), self.capa)),
                              ("sistema", lambda: sistema(self.c, self.e, medir()))):
                if self.op[LIGA[nome]] and (nome != "sistema" or volta % 3 == 0):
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
        for nome in FIGURAS:
            if self.op[LIGA[nome]]:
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
    if a.op["bl_clima"] and tem_clima() != ("nq_clima" in ((sc._noctalia_tabela("lockscreen_widgets") or {}).get("widget_order") or [])):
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
