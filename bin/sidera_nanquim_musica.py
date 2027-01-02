"""sidera_nanquim_musica — a janela de música do Nanquim: o que toca em qualquer player (MPRIS) e o equalizador do sistema."""
from __future__ import annotations

import hashlib
import math
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import unquote, urlparse

import cairo
from gi.repository import Gio, GLib

import sidera_comum as sc
import sidera_nanquim as sn
import sidera_nanquim_arte as arte
import sidera_som as ss
from sidera_nanquim_janelas import Janela, quadro, texto, tr

MP = "org.mpris.MediaPlayer2"
CAPAS = sc.CACHE / "capas"


class Player:
    """Acompanha os players do sistema sem nunca esperar por eles: tudo por sinais e chamadas com prazo."""

    def __init__(self, mudou):
        self.mudou, self.bus, self.todos, self.fixo = mudou, Gio.bus_get_sync(Gio.BusType.SESSION), {}, ""
        self.bus.signal_subscribe(None, "org.freedesktop.DBus.Properties", "PropertiesChanged", "/org/mpris/MediaPlayer2", None, 0, self._prop)
        self.bus.signal_subscribe(None, f"{MP}.Player", "Seeked", "/org/mpris/MediaPlayer2", None, 0, lambda *_: self.posicao())
        self.bus.signal_subscribe("org.freedesktop.DBus", "org.freedesktop.DBus", "NameOwnerChanged", "/org/freedesktop/DBus", None, 0, self._dono)
        self._chama("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", "ListNames", None,
                    lambda r: [self._novo(n) for n in r[0] if n.startswith(MP + ".")])

    def _chama(self, nome, caminho, iface, metodo, args, depois=None):
        def fim(b, res):
            try:
                r = b.call_finish(res).unpack()
            except GLib.Error:
                return
            if depois:
                depois(r)
        self.bus.call(nome, caminho, iface, metodo, args, None, 0, 1500, None, fim)

    def _novo(self, n):
        self.bus.call(n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "GetAll", GLib.Variant("(s)", (f"{MP}.Player",)), None, 0, 1500, None,
                      lambda b, r: self._recebe(n, b, r))
        self._chama(n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (MP, "Identity")),
                    lambda r: (self.todos.setdefault(n, {}).update(nome=r[0]), self.mudou()))

    def _recebe(self, n, b, r):
        try:
            d = b.call_finish(r).unpack()[0]
        except GLib.Error:
            return
        self.todos.setdefault(n, {}).update(d, quando=time.monotonic())
        self.posicao()
        self.mudou()

    def _dono(self, _b, _s, _p, _i, _n, args):
        n, _antes, agora = args.unpack()
        if n.startswith(MP + "."):
            if agora:
                self._novo(n)
            else:
                self.todos.pop(n, None)
                self.mudou()

    def _prop(self, _b, _quem, _p, _i, _n, args):
        if args.unpack()[0] == f"{MP}.Player":                # quem manda é o nome único: relê todos, são poucos
            for n in list(self.todos):
                self._novo(n)

    @property
    def nome(self) -> str:
        if self.fixo in self.todos:
            return self.fixo
        ordem = {"Playing": 0, "Paused": 1}
        return min(self.todos, key=lambda n: ordem.get(self.todos[n].get("PlaybackStatus"), 2), default="")

    @property
    def atual(self) -> dict:
        d = self.todos.get(self.nome, {})
        return d if d.get("PlaybackStatus") in ("Playing", "Paused") or d.get("Metadata", {}).get("xesam:title") else {}

    def posicao(self):
        n = self.nome
        if n:
            self._chama(n, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get", GLib.Variant("(ss)", (f"{MP}.Player", "Position")),
                        lambda r: self.todos.get(n, {}).update(pos=r[0], quando=time.monotonic()))

    def agora(self) -> float:
        """Posição em segundos, contando o tempo desde a última leitura."""
        d = self.atual
        p = d.get("pos", d.get("Position", 0)) / 1e6
        return p + (time.monotonic() - d.get("quando", 0)) * (d.get("Rate") or 1) if d.get("PlaybackStatus") == "Playing" else p

    def manda(self, metodo, args=None):
        if self.nome:
            self._chama(self.nome, "/org/mpris/MediaPlayer2", f"{MP}.Player", metodo, args, lambda _r: GLib.timeout_add(150, lambda: self._novo(self.nome)))

    def ir_para(self, seg: float):
        m = self.atual.get("Metadata", {})
        if self.atual.get("CanSeek") and m.get("mpris:trackid"):
            self.todos[self.nome].update(pos=seg * 1e6, quando=time.monotonic())
            self.manda("SetPosition", GLib.Variant("(ox)", (m["mpris:trackid"], int(seg * 1e6))))

    def proximo_player(self):
        nomes = list(self.todos)
        if len(nomes) > 1:
            self.fixo = nomes[(nomes.index(self.nome) + 1) % len(nomes)]
            self.posicao()
            self.mudou()


def capa(url: str):
    """A capa do álbum em 256 px, guardada em cache; None se não houver."""
    from PIL import Image, ImageOps
    if not url:
        return None
    dst = CAPAS / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".png")
    u = urlparse(url)
    if u.scheme == "file":
        p = Path(unquote(u.path))
        with Image.open(p) as im:                           # arquivos locais costumam ser temporários e reaproveitados: lê sempre
            return arte.superficie(ImageOps.fit(im.convert("RGB"), (256, 256)))
    if not dst.exists():
        if u.scheme not in ("http", "https"):
            return None
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=6) as r:
            dados = r.read(6_000_000)
        CAPAS.mkdir(parents=True, exist_ok=True)
        import io
        with Image.open(io.BytesIO(dados)) as im:
            ImageOps.fit(im.convert("RGB"), (256, 256)).save(dst)
        for velha in sorted(CAPAS.glob("*.png"), key=lambda x: x.stat().st_mtime)[:-60]:
            velha.unlink(missing_ok=True)
    with Image.open(dst) as im:
        return arte.superficie(im)


def minutos(s: float) -> str:
    s = max(0, int(s))
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60}:{s % 60:02}"


class Musica(Janela):
    NOME = "sidera-nanquim-musica"

    def __init__(self, app):
        super().__init__(app)
        self.angulo, self.tique, self.url, self.capa, self.msg = 0.0, 0, None, None, ""
        self.eq, self.enviar, self.enviando = ss.estado(), None, False
        self.faixas = ss.ganhos(self.eq)
        self.p = Player(self.mudou)
        GLib.timeout_add(500, self._segundo)

    # ---------------------------------------------------------------- player
    def mudou(self):
        url = self.p.atual.get("Metadata", {}).get("mpris:artUrl", "")
        if url != self.url:
            self.url, self.capa = url, None
            threading.Thread(target=self._capa, args=(url,), daemon=True).start()
        self.girar()
        self.area.queue_draw()

    def _capa(self, url):
        try:
            s = capa(url)
        except Exception:                                   # noqa: BLE001  sem internet ou imagem estranha: fica a estrela
            s = None
        GLib.idle_add(lambda: self.url == url and (setattr(self, "capa", s), self.area.queue_draw()) and False)

    def _segundo(self):
        if not self.get_visible():
            return False
        self._n = getattr(self, "_n", 0) + 1
        if self._n % 10 == 0:
            self.p.posicao()
        self.area.queue_draw()
        return True

    def girar(self):
        toca = self.p.atual.get("PlaybackStatus") == "Playing"
        if toca and self.anima and not self.tique:
            self.quando = time.monotonic()
            self.tique = self.area.add_tick_callback(self._gira)
        elif self.tique and not (toca and self.anima):
            self.area.remove_tick_callback(self.tique)
            self.tique = 0

    def _gira(self, *_):
        agora = time.monotonic()
        if agora - self.quando >= 1 / 32:                   # 30 quadros por segundo bastam para um disco
            self.angulo = (self.angulo + (agora - self.quando) * 1.3) % math.tau
            self.quando = agora
            self.area.queue_draw()
        return True

    # ---------------------------------------------------------------- equalizador
    def manda_eq(self, **novos):
        """Uma escrita por vez; enquanto ela anda, só o pedido mais novo espera."""
        self.enviar = (self.enviar or {}) | novos
        if "ajuste" in novos:
            self.enviar.pop("faixas", None)
        if not self.enviando:
            self.enviando = True
            threading.Thread(target=self._envia, daemon=True).start()

    def _envia(self):
        while self.enviar:
            n, self.enviar = self.enviar, None
            try:
                r = ss.mudar(**n)
            except Exception as e:                          # noqa: BLE001
                r = False, str(e)
            GLib.idle_add(self._enviou, r)
            time.sleep(.03)
        self.enviando = False

    def _enviou(self, r):
        self.msg = "" if r[0] else r[1]
        if not self.arrasto and not self.enviar:
            self.eq = ss.estado()
            self.faixas = ss.ganhos(self.eq)
        self.area.queue_draw()

    def por_faixa(self, i, db):
        self.faixas[i] = max(-ss.LIMITE, min(ss.LIMITE, round(db * 2) / 2))
        self.eq["ajuste"] = "meu"
        self.manda_eq(faixas=list(self.faixas))

    def ajuste(self, k):
        self.eq["ajuste"] = k
        self.faixas = ss.ganhos(self.eq)
        self.manda_eq(ajuste=k)

    def ligar(self):
        self.eq["ligado"] = not self.eq["ligado"]
        self.manda_eq(ligado=self.eq["ligado"])

    # ---------------------------------------------------------------- teclas
    def tecla(self, nome, val, mods):
        faixa = int(self.foco[1:]) if self.foco[:1] == "b" and self.foco[1:].isdigit() else None
        if nome == "Escape":
            self.close()
        elif faixa is not None and nome in ("Up", "Down"):
            self.por_faixa(faixa, self.faixas[faixa] + (1 if nome == "Up" else -1))
        elif nome == "space":
            self.p.manda("PlayPause")
        elif nome in ("Left", "Right"):
            self.p.manda("Previous" if nome == "Left" else "Next")
        else:
            return False
        self.area.queue_draw()
        return True

    def rola(self, passo):
        if (self.sobre or "")[:1] == "b" and self.sobre[1:].isdigit():
            i = int(self.sobre[1:])
            self.por_faixa(i, self.faixas[i] - (1 if passo > 0 else -1))

    # ---------------------------------------------------------------- desenho
    def pinta(self, cr, W, H):
        c, X, Y = self.c, 70, 52
        self.zona("painel", X, Y, 830, 800, None, tab=False)
        quadro(cr, X, Y, 830, 800, c["fundo"], raio=self.raio)
        cr.save()
        arte.poligono(cr, [(X, Y), (X + 830, Y), (X + 830, Y + 256), (X, Y + 326)])
        arte.cor(cr, c["bloco"])
        cr.fill_preserve()
        cr.clip()
        arte.pontinhos(cr, X + 530, Y + 4, 300, 260, 10, (1, 0), (0, .9), c["sobre_bloco"], self.op["reticula"], .55)
        cr.restore()
        quadro(cr, X, Y, 830, 800, None, c["bloco"], 4, self.raio)
        self.disco(cr, 253, Y + 179)
        self.faixa_de_cima(cr, Y)
        self.equalizador(cr, Y)

    def disco(self, cr, x, y):
        c, r = self.c, 145
        for raio, k in ((r, "texto"), (r - 6, "fundo")):
            arte.cor(cr, c[k])
            cr.arc(x, y, raio, 0, math.tau)
            cr.fill()
        arte.cor(cr, c["traco2"])
        cr.set_line_width(1.6)
        for g in (82, 96, 110, 124):
            cr.arc(x, y, g, 0, math.tau)
            cr.stroke()
        cr.save()
        cr.translate(x, y)
        cr.rotate(self.angulo)
        arte.cor(cr, c["bloco"])
        for a in (-1.83, 1.31):                             # os dois brilhos do vinil, que mostram o giro
            cr.move_to(0, 0)
            cr.arc(0, 0, r - 7, a, a + .27)
            cr.close_path()
        cr.fill()
        cr.arc(0, 0, 61, 0, math.tau)
        arte.cor(cr, c["ativo"])
        cr.fill()
        if self.capa:
            cr.save()
            cr.arc(0, 0, 58, 0, math.tau)
            cr.clip()
            cr.scale(116 / 256, 116 / 256)
            cr.set_source_surface(self.capa, -128, -128)
            cr.get_source().set_filter(cairo.FILTER_GOOD)
            cr.paint()
            cr.restore()
            arte.cor(cr, c["fundo"])
            cr.arc(0, 0, 11, 0, math.tau)
            cr.fill()
        else:
            arte.estrela(cr, 0, 0, 46)
            arte.cor(cr, c["sobre_ativo"])
            cr.fill()
        arte.cor(cr, c["texto"])
        cr.arc(0, 0, 5, 0, math.tau)
        cr.fill()
        cr.restore()

    def faixa_de_cima(self, cr, Y):
        c, d = self.c, self.p.atual
        m = d.get("Metadata", {})
        artista = m.get("xesam:artist") or []
        artista = ", ".join(artista) if isinstance(artista, (list, tuple)) else str(artista)
        sub = ", ".join(x for x in (artista, m.get("xesam:album", "")) if x)
        titulo = m.get("xesam:title") or Path(unquote(urlparse(m.get("xesam:url", "")).path)).stem or d.get("nome", "")
        if not d:
            titulo, sub = tr("Nada tocando"), tr("Toque algo em qualquer player")
        tam = 46
        while tam > 30 and texto(cr, titulo, -9999, 0, tam, 700, c["fundo"]) > 424:
            tam -= 4
        # o fundo liso atrás do nome: a retícula nunca fica sob o texto
        largo = max(texto(cr, titulo, -9999, 0, tam, 700, c["fundo"]), texto(cr, sub, -9999, 0, 24, 400, c["fundo"]))
        arte.cor(cr, c["bloco"])
        cr.rectangle(428, Y + 50, min(430, largo + 14), 96)
        cr.fill()
        texto(cr, titulo, 434, Y + 98, tam, 700, c["sobre_bloco"], largura=424)
        texto(cr, sub, 434, Y + 136, 24, 400, c["sobre_bloco"], largura=424)
        toca = d.get("PlaybackStatus") == "Playing"
        for nome, x, w, metodo, dica, pode in (("antes", 434, 62, "Previous", "Anterior", d.get("CanGoPrevious")),
                                               ("tocar", 512, 84, "PlayPause", "Pausar" if toca else "Tocar", d),
                                               ("depois", 612, 62, "Next", "Próxima", d.get("CanGoNext"))):
            y = Y + 190
            quadro(cr, x, y, w, 62, c["fundo"], raio=self.raio)
            arte.cor(cr, c["texto"], 1 if pode else .4)
            cr.set_line_width(2.6)
            cx, cy = x + w / 2, y + 31
            if nome == "tocar" and toca:
                for dx in (-9, 3):
                    cr.rectangle(cx + dx, cy - 11, 6.5, 22)
            elif nome == "tocar":
                arte.poligono(cr, [(cx - 8, cy - 12), (cx + 12, cy), (cx - 8, cy + 12)])
            else:
                s = -1 if nome == "antes" else 1
                arte.poligono(cr, [(cx - 9 * s, cy - 10), (cx + 7 * s, cy), (cx - 9 * s, cy + 10)])
                cr.move_to(cx + 11 * s, cy - 10)
                cr.line_to(cx + 11 * s, cy + 10)
            cr.stroke()
            if pode:
                self.zona(nome, x, y, w, 62, lambda m=metodo: self.p.manda(m), dica)
        if len(self.p.todos) > 1 and d:
            nome = d.get("nome", "")
            w = texto(cr, nome, 694, Y + 228, 19, 500, c["sobre_bloco"], largura=150)
            arte.cor(cr, c["sobre_bloco"])
            cr.rectangle(694, Y + 234, w, 2)
            cr.fill()
            self.zona("player", 690, Y + 204, w + 8, 36, self.p.proximo_player, "Trocar de player")
        total = (m.get("mpris:length") or 0) / 1e6
        agora = min(self.p.agora(), total) if total else 0
        arte.poligono(cr, [(428, Y + 300), (866, Y + 300), (866, Y + 336), (428, Y + 336)])
        arte.cor(cr, c["fundo"])
        cr.fill()
        texto(cr, minutos(agora) if d else "", 434, Y + 324, 20, 500, c["texto"])
        texto(cr, minutos(total) if total else "", 856, Y + 324, 20, 500, c["texto"], "d")
        folga = 24 if total >= 3600 or agora >= 3600 else 0
        x, w = 480 + folga, 322 - 2 * folga
        quadro(cr, x, Y + 311, w, 10, None, c["texto"], 2)
        if total:
            arte.cor(cr, c["ativo"])
            cr.rectangle(x + 2, Y + 313, (w - 4) * agora / total, 6)
            cr.fill()
            if d.get("CanSeek"):
                self.zona("tempo", x, Y + 298, w, 36, lambda px, _y: self.p.ir_para(max(0, min(1, (px - x) / w)) * total), "", arrasta=True, tab=False)

    def equalizador(self, cr, Y):
        c, lig = self.c, self.eq["ligado"]
        texto(cr, tr("Equalizador"), 114, Y + 404, 30, 700, c["texto"])
        if self.msg:
            texto(cr, tr(self.msg), 290, Y + 402, 17, 400, c["erro"], largura=390)
        texto(cr, tr("Ligado" if lig else "Desligado"), 790, Y + 401, 20, 400, c["texto"], "d")
        quadro(cr, 802, Y + 380, 54, 28, None, c["texto"], 3, self.raio)
        arte.cor(cr, c["ativo"] if lig else c["traco2"])
        cr.rectangle(830 if lig else 808, Y + 386, 20, 16)
        cr.fill()
        self.zona("ligar", 700, Y + 372, 160, 44, self.ligar, "Liga ou desliga para o som do sistema todo")
        topo, alto, baixo = Y + 434, 198, Y + 632
        forca = 1 if lig else .38
        for i, (f, g) in enumerate(zip(ss.FAIXAS, self.faixas)):
            x = 114 + i * 76.45
            h = max(8, (g + ss.LIMITE) / (2 * ss.LIMITE) * (alto - 8))
            if self.op["reticula"] != "nao":
                arte.cor(cr, c["reticula"], forca * (.3 if self.op["reticula"] == "suave" else .55))
                for a in range(6):
                    for b in range(int((alto - h - 12) / 9) + 1):
                        cr.arc(x + 4.5 + a * 9, topo + 4 + b * 9, 1.7, 0, math.tau)
                        cr.close_path()
                cr.fill()
            arte.poligono(cr, [(x, baixo - h + 6), (x + 54, baixo - h - 6), (x + 54, baixo), (x, baixo)])
            grad = cairo.LinearGradient(0, topo, 0, baixo)
            grad.add_color_stop_rgba(0, *sn._rgb(sn.mistura(c["bloco"], c["texto"], .5)), forca)
            grad.add_color_stop_rgba(1, *sn._rgb(c["reticula"]), forca)
            cr.set_source(grad)
            cr.fill()
            arte.cor(cr, c["texto"], forca)
            cr.rectangle(x, baixo - 3, 54, 3)
            cr.fill()
            perto = self.sobre == f"b{i}" or self.foco == f"b{i}" or self.arrasto and self.arrasto[0] == f"b{i}"
            texto(cr, f"{g:+g} dB".replace("+0 ", "0 ") if perto else ss.nome_faixa(f), x + 27, Y + 660, 18, 500 if perto else 400, c["ativo"] if perto else c["texto"], "c")
            self.zona(f"b{i}", x - 8, topo - 10, 70, alto + 46,
                      lambda _x, y, i=i: self.por_faixa(i, ((baixo - y) / (alto - 8)) * 2 * ss.LIMITE - ss.LIMITE), "", arrasta=True)
        nomes = [(k, n) for k, (n, _) in ss.PRONTOS.items()]
        if self.eq["ajuste"] not in ss.PRONTOS:                # um ajuste salvo pela pessoa fica no lugar do "Meu ajuste"
            nomes[-1] = (self.eq["ajuste"], self.eq["ajuste"])
        for i, (k, n) in enumerate(nomes):
            x, at = 114 + i * 125.6, self.eq["ajuste"] == k
            quadro(cr, x, Y + 713, 114, 53, c["ativo"] if at else c["fundo"], None if at else c["traco2"], 2, self.raio)
            texto(cr, tr(n) if k in ss.PRONTOS else n, x + 57, Y + 746, 19, 600 if at else 500, c["sobre_ativo"] if at else c["texto"], "c", 106)
            self.zona(f"a{i}", x, Y + 713, 114, 53, lambda k=k: self.ajuste(k))

    def solta(self):
        self.area.queue_draw()
