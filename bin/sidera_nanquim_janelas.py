"""sidera_nanquim_janelas — a base das janelas do Nanquim e o seletor de papéis. Coordenadas das prévias (1920 × 1080)."""
from __future__ import annotations

import math
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import cairo
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Gtk4LayerShell", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango, PangoCairo  # noqa: E402
from gi.repository import Gtk4LayerShell as LS  # noqa: E402

import sidera_comum as sc  # noqa: E402
import sidera_nanquim as sn  # noqa: E402
import sidera_nanquim_arte as arte  # noqa: E402
import sidera_nanquim_papeis as sp  # noqa: E402

tr = sc.sl.tr
PESOS = {400: Pango.Weight.NORMAL, 500: Pango.Weight.MEDIUM, 600: Pango.Weight.SEMIBOLD, 700: Pango.Weight.BOLD}


def texto(cr, s: str, x: float, y: float, tam: float, peso: int, cor: str, onde: str = "e", largura: float = 0, a: float = 1) -> float:
    """Escreve com a linha de base em y; onde = e(squerda), c(entro), d(ireita). Devolve a largura. Comprido demais: termina em …"""
    lay = PangoCairo.create_layout(cr)
    f = Pango.FontDescription()
    f.set_family("Outfit")
    f.set_absolute_size(tam * Pango.SCALE)
    f.set_weight(PESOS[peso])
    lay.set_font_description(f)
    lay.set_text(s, -1)
    lay.set_single_paragraph_mode(True)
    if largura and lay.get_pixel_size()[0] > largura:
        lay.set_width(int(largura * Pango.SCALE))
        lay.set_ellipsize(Pango.EllipsizeMode.END)
    w = lay.get_pixel_size()[0]
    arte.cor(cr, cor, a)
    cr.move_to(x - (w / 2 if onde == "c" else w if onde == "d" else 0), y - lay.get_baseline() / Pango.SCALE)
    PangoCairo.show_layout(cr, lay)
    return w


def quadro(cr, x, y, w, h, fundo: str | None, borda: str | None = None, e: float = 3, raio: float = 0) -> None:
    """Retângulo de cantos do estilo, com o traço para dentro."""
    def forma(d):
        r = max(0, raio - d)
        if r:
            cr.new_sub_path()
            for i, (cx, cy) in enumerate(((x + w - d - r, y + d + r), (x + w - d - r, y + h - d - r), (x + d + r, y + h - d - r), (x + d + r, y + d + r))):
                cr.arc(cx, cy, r, (i - 1) * math.pi / 2, i * math.pi / 2)
            cr.close_path()
        else:
            cr.rectangle(x + d, y + d, w - 2 * d, h - 2 * d)
    if fundo:
        forma(0)
        arte.cor(cr, fundo)
        cr.fill()
    if borda:
        forma(e / 2)
        arte.cor(cr, borda)
        cr.set_line_width(e)
        cr.stroke()


class Janela(Gtk.ApplicationWindow):
    """Cobre a tela abaixo da barra. As filhas desenham em `pinta` e dizem onde se clica com `zona`."""
    NOME = "sidera-nanquim"
    ALTURA = 1036                                           # da prévia, sem a barra

    def __init__(self, app):
        super().__init__(application=app)
        LS.init_for_window(self)
        LS.set_namespace(self, self.NOME)
        LS.set_layer(self, LS.Layer.OVERLAY)
        LS.set_keyboard_mode(self, LS.KeyboardMode.EXCLUSIVE)
        for b in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
            LS.set_anchor(self, b, True)
        self.op = sn.opcoes()
        self.c = sn.cores(self.op)
        self.raio = 6 if self.op["cantos"] == "leves" else 0
        self.anima = True
        threading.Thread(target=self._ver_movimento, daemon=True).start()
        self.zonas: list = []
        self.sobre = None
        self.foco = ""                                      # zona escolhida pelo teclado (Tab)
        self.area = Gtk.DrawingArea(hexpand=True, vexpand=True)
        self.area.set_draw_func(self._desenha)
        self.set_child(self.area)
        self.add_css_class("nanquim")
        css = Gtk.CssProvider()
        css.load_from_string("window.nanquim { background: transparent; }")
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 800)
        t = Gtk.EventControllerKey()
        t.connect("key-pressed", lambda _c, v, _k, m: bool(self._tecla(Gdk.keyval_name(v) or "", v, m)))
        self.add_controller(t)
        m = Gtk.EventControllerMotion()
        m.connect("motion", self._move)
        self.area.add_controller(m)
        g = Gtk.GestureDrag()
        g.connect("drag-begin", self._aperta)
        g.connect("drag-update", self._arrasta)
        g.connect("drag-end", lambda *_: self._solta())
        self.area.add_controller(g)
        r = Gtk.EventControllerScroll(flags=Gtk.EventControllerScrollFlags.BOTH_AXES)
        r.connect("scroll", lambda _c, dx, dy: self.rola(dx or dy) or True)
        self.area.add_controller(r)
        self.arrasto = None

    def _ver_movimento(self):
        self.anima = sn.movimento()

    def medidas(self) -> tuple[float, float, float, float]:
        """(escala, sobra em x, largura útil, altura útil) nas medidas da prévia."""
        W, H = max(1, self.area.get_width()), max(1, self.area.get_height())
        k = min(W / 1920, H / self.ALTURA)
        k = max(k, min(.62, W / 960, H / 900))              # tela pequena ou em pé: não encolher até ficar ilegível
        return k, 0, W / k, H / k

    def _desenha(self, _a, cr, _w, _h):
        k, _, W, H = self.medidas()
        cr.scale(k, k)
        self.zonas = []
        self.pinta(cr, W, H)
        alvo = next((z for z in self.zonas if z[0] == self.foco), None)
        if alvo:
            x, y, w, h = alvo[1]
            arte.cor(cr, self.c["ativo"])
            cr.set_line_width(3)
            cr.set_dash([9, 5])
            cr.rectangle(x - 6, y - 6, w + 12, h + 12)
            cr.stroke()
            cr.set_dash([])

    def zona(self, nome: str, x, y, w, h, clique, dica: str = "", arrasta: bool = False, tab: bool = True):
        self.zonas.append((nome, (x, y, w, h), clique, dica, arrasta, tab))

    def em(self, x, y):
        k = self.medidas()[0]
        x, y = x / k, y / k
        return next((z for z in reversed(self.zonas) if z[1][0] <= x <= z[1][0] + z[1][2] and z[1][1] <= y <= z[1][1] + z[1][3]), None), x, y

    def _move(self, _c, x, y):
        z, _x, _y = self.em(x, y)
        nome = z[0] if z else None
        if nome != self.sobre:
            self.sobre = nome
            self.area.set_tooltip_text(tr(z[3]) if z and z[3] else None)
            self.area.set_cursor_from_name("pointer" if z and z[2] else None)

    def _aperta(self, _g, x, y):
        z, px, py = self.em(x, y)
        self.foco = ""
        self.inicio = (x, y)
        if z is None:
            self.fora(px, py)
        elif z[4]:
            self.arrasto = z
            z[2](px, py)
        elif z[2]:
            z[2]()
        self.area.queue_draw()

    def _arrasta(self, _g, dx, dy):
        if self.arrasto:
            k = self.medidas()[0]
            self.arrasto[2]((self.inicio[0] + dx) / k, (self.inicio[1] + dy) / k)
            self.area.queue_draw()

    def _solta(self):
        if self.arrasto:
            self.arrasto = None
            self.solta()

    def _tecla(self, nome, val, mods):
        if nome in ("Tab", "ISO_Left_Tab"):
            nomes = [z[0] for z in self.zonas if z[5]]
            if nomes:
                i = nomes.index(self.foco) if self.foco in nomes else (-1 if nome == "Tab" else 0)
                self.foco = nomes[(i + (1 if nome == "Tab" else -1)) % len(nomes)]
                self.area.queue_draw()
            return True
        if self.foco and nome in ("Return", "KP_Enter", "space"):
            z = next((z for z in self.zonas if z[0] == self.foco), None)
            if z and z[2] and not z[4]:
                z[2]()
                self.area.queue_draw()
                return True
        return self.tecla(nome, val, mods)

    # ---- as filhas mudam o que precisarem
    def pinta(self, cr, W, H): ...
    def tecla(self, nome, val, mods): ...
    def rola(self, passo): ...
    def solta(self): ...
    def fora(self, x, y):
        self.close()


def degraus(d: float, valores: list[float]) -> float:
    """Valor entre os da lista para uma distância fracionada."""
    d = abs(d)
    i = min(int(d), len(valores) - 1)
    j = min(i + 1, len(valores) - 1)
    return valores[i] + (valores[j] - valores[i]) * (d - int(d) if i != j else 0)


class Papeis(Janela):
    """O seletor: faixas inclinadas, a escolhida maior no centro."""
    NOME = "sidera-nanquim-papeis"
    LARG, ALT, INCL = [759, 195, 170, 150, 138], [658, 570, 520, 470, 430], [70, 70, 68, 66, 62]
    VAO = 13
    FILTROS = [("todos", "Todos"), ("vesper", "Vésper"), ("animados", "Animados"), ("favoritos", "Favoritos")]

    def __init__(self, app):
        super().__init__(app)
        self.todos: list = []
        self.vistos: list = []
        self.minis: dict = {}                               # chave: superfície, ou None enquanto não chega
        self.cores: dict = {}
        self.favoritos = set(sp.favoritos())
        self.filtro, self.cor_f, self.busca, self.buscando = "todos", "", "", False
        self.i, self.pos, self.tique, self.msg, self.ocupado = 0, 0.0, 0, "", False
        self.fila = ThreadPoolExecutor(3)
        self.connect("close-request", lambda *_: self.fila.shutdown(wait=False, cancel_futures=True))
        threading.Thread(target=self._listar, daemon=True).start()

    def _listar(self):
        itens = sp.lista()
        i = sp.em_uso(itens)
        GLib.idle_add(self._chegou, itens, i)

    def _chegou(self, itens, i):
        self.todos = self.vistos = itens
        self.i, self.pos = i, float(i)
        for it in sorted(itens, key=lambda x: abs(itens.index(x) - i)):
            self.minis[it.chave] = None
            self.fila.submit(self._mini, it)
        self.area.queue_draw()

    def _mini(self, it):
        from PIL import Image
        arq = sp.miniatura(it)
        cores, sup = [], False
        if arq:
            try:
                cores = sp.cores_do(it, arq)
                with Image.open(arq) as im:
                    sup = arte.superficie(im)
            except Exception:                               # noqa: BLE001
                sup = False
        GLib.idle_add(self._pronta, it.chave, sup, cores)

    def _pronta(self, chave, sup, cores):
        self.minis[chave], self.cores[chave] = sup, cores
        if all(v is not None for v in self.minis.values()):
            sp.guardar_cores()
        if self.cor_f:
            self.filtrar()
        self.area.queue_draw()

    # ---------------------------------------------------------------- filtros
    def filtrar(self, filtro=None, cor=None, busca=None):
        atual = self.atual.chave if self.vistos else ""
        self.filtro = filtro if filtro is not None else self.filtro
        self.cor_f = ("" if cor == self.cor_f else cor) if cor is not None else self.cor_f
        self.busca = busca if busca is not None else self.busca
        b = sp.sem_acento(self.busca.strip())
        self.vistos = [it for it in self.todos
                       if (self.filtro == "todos" or self.filtro == "vesper" and it.vesper or self.filtro == "animados" and it.animado
                           or self.filtro == "favoritos" and it.chave in self.favoritos)
                       and (not self.cor_f or self.cor_f in self.cores.get(it.chave, []))
                       and (not b or b in sp.sem_acento(tr(it.nome)))]
        self.i = next((i for i, it in enumerate(self.vistos) if it.chave == atual), 0)
        self.pos, self.msg = float(self.i), ""
        self.area.queue_draw()

    def favoritar(self):
        if self.vistos:
            ch = self.atual.chave
            (self.favoritos.add if sp.favoritar(ch) else self.favoritos.discard)(ch)
            self.area.queue_draw()

    # ---------------------------------------------------------------- andar e aplicar
    @property
    def atual(self):
        return self.vistos[self.i % len(self.vistos)] if self.vistos else None

    @property
    def volta(self) -> bool:
        """Com papéis de sobra, a faixa dá a volta: depois do último vem o primeiro."""
        return len(self.vistos) >= 10

    def ir(self, i: int):
        if not self.vistos:
            return
        self.i, self.msg = i if self.volta else max(0, min(len(self.vistos) - 1, i)), ""
        if not self.anima:
            self.pos = float(self.i)
        elif not self.tique:
            self.quando = time.monotonic()
            self.tique = self.area.add_tick_callback(self._anda)
        self.area.queue_draw()

    def _anda(self, *_):
        agora = time.monotonic()
        dt, self.quando = min(.05, agora - self.quando), agora
        self.pos += (self.i - self.pos) * (1 - math.exp(-dt * 16))
        if abs(self.i - self.pos) < .004:
            self.pos, self.tique = float(self.i), 0
        self.area.queue_draw()
        return bool(self.tique)

    def aplicar(self):
        if not self.vistos or self.ocupado:
            return
        it, self.ocupado, self.msg = self.atual, True, "Aplicando…"

        def faz():
            try:
                r = sp.aplicar(it)
            except Exception as e:                          # noqa: BLE001
                r = False, str(e)
            GLib.idle_add(self._aplicou, r)
        threading.Thread(target=faz, daemon=True).start()
        self.area.queue_draw()

    def _aplicou(self, r):
        self.ocupado = False
        if r[0]:
            self.close()
        else:
            self.msg = f"Não deu certo: {r[1]}"
            self.area.queue_draw()

    def rola(self, passo):
        self._acum = getattr(self, "_acum", 0) + passo
        if abs(self._acum) >= 1:
            self.ir(self.i + int(self._acum))
            self._acum -= int(self._acum)

    def fora(self, x, y):
        pass                                                # entre as faixas é fácil errar: fecha só com Esc

    def tecla(self, nome, val, mods):
        ctrl = mods & Gdk.ModifierType.CONTROL_MASK
        u = Gdk.keyval_to_unicode(val)
        if nome == "Escape":
            if self.buscando:
                self.buscando = False
                self.filtrar(busca="")
            else:
                self.close()
        elif nome in ("Left", "Up"):
            self.ir(self.i - 1)
        elif nome in ("Right", "Down"):
            self.ir(self.i + 1)
        elif nome in ("Page_Up", "Page_Down"):
            self.ir(self.i + (-5 if nome == "Page_Up" else 5))
        elif nome in ("Home", "End"):
            self.ir(self.i - self.i % len(self.vistos) + (0 if nome == "Home" else len(self.vistos) - 1)) if self.vistos else None
        elif nome in ("Return", "KP_Enter"):
            self.aplicar()
        elif ctrl and nome.lower() == "d":
            self.favoritar()
        elif nome == "BackSpace" and self.buscando:
            self.filtrar(busca=self.busca[:-1])
        elif ctrl and nome.lower() == "f" or nome == "slash" and not self.buscando:
            self.abrir_busca()
        elif u >= 32 and not ctrl and not mods & Gdk.ModifierType.ALT_MASK:
            self.buscando = True
            self.filtrar(busca=self.busca + chr(u))
        else:
            return False
        return True

    def abrir_busca(self):
        self.buscando = not self.buscando
        if not self.buscando:
            self.filtrar(busca="")
        self.area.queue_draw()

    # ---------------------------------------------------------------- desenho
    def pinta(self, cr, W, H):
        c = self.c
        arte.cor(cr, c["fundo"], .84)
        cr.paint()
        self.pinta_faixas(cr, W, H)
        self.pinta_barra(cr, W)
        if not self.todos:
            return
        meio = W / 2
        if not self.vistos:
            texto(cr, tr("Nenhum papel com esse filtro"), meio, H * .5, 30, 600, c["texto"], "c")
            vazio = {"favoritos": "Ctrl+D marca o papel do centro como favorito", "animados": "Guarde um vídeo em app Sidera → Papéis animados"}.get(self.filtro, "Mude o filtro ou a busca")
            texto(cr, tr(vazio), meio, H * .5 + 42, 22, 400, c["apoio"], "c")
            return
        it = self.atual
        texto(cr, tr(it.nome), meio, 916, 40, 700, c["texto"], "c", W * .7)
        texto(cr, tr(self.msg or "Setas para passar, Enter para aplicar, Ctrl+D para favoritar"), meio, 955, 22, 400, c["apoio"], "c", W * .9)

    def pinta_faixas(self, cr, W, H):
        if not self.vistos:
            return
        # a posição de cada uma: a largura muda com a distância do centro, e o vão é fixo
        x0 = math.floor(self.pos)
        alcance = range(x0 - 12, x0 + 14) if self.volta else range(len(self.vistos))
        larg = {i: degraus(i - self.pos, self.LARG) for i in alcance}
        centro = W / 2 - 3
        desvio = (self.pos - x0) * (larg[x0] / 2 + self.VAO + larg.get(x0 + 1, 0) / 2)
        xs = {x0: centro - desvio}
        for i in range(x0 + 1, alcance.stop):
            xs[i] = xs[i - 1] + larg[i - 1] / 2 + self.VAO + larg[i] / 2
            if xs[i] - larg[i] > W:
                break
        for i in range(x0 - 1, alcance.start - 1, -1):
            xs[i] = xs[i + 1] - larg[i + 1] / 2 - self.VAO - larg[i] / 2
            if xs[i] + larg[i] < 0:
                break
        meio_y = 516
        for i in sorted(xs, key=lambda i: -abs(i - self.pos)):
            self.faixa(cr, i, xs[i], meio_y, larg[i], degraus(i - self.pos, self.ALT), degraus(i - self.pos, self.INCL), abs(i - self.pos))

    def faixa(self, cr, i, x, y, w, h, incl, longe):
        it, c = self.vistos[i % len(self.vistos)], self.c
        e = 6 if longe < .5 else 3
        cima, baixo = y - h / 2, y + h / 2
        pts = [(x - w / 2 + incl / 2, cima), (x + w / 2 + incl / 2, cima), (x + w / 2 - incl / 2, baixo), (x - w / 2 - incl / 2, baixo)]
        cr.save()
        arte.poligono(cr, pts)
        cr.clip_preserve()
        arte.cor(cr, c["quadro2"])
        cr.fill()
        sup = self.minis.get(it.chave)
        L = w + incl
        if sup:
            k = max(L / sup.get_width(), h / sup.get_height())
            cr.save()
            # na Lua de nanquim ela fica à direita: o corte vai até lá; nos outros, o meio
            onde = .84 - .1 * max(0, 1 - longe) if it.chave == "lua" and it.vesper else .5
            cr.translate(x - L / 2 - (sup.get_width() * k - L) * onde, y - sup.get_height() * k / 2)
            cr.scale(k, k)
            cr.set_source_surface(sup, 0, 0)
            cr.get_source().set_filter(cairo.FILTER_GOOD)
            cr.paint()
            cr.restore()
        else:
            arte.pontinhos(cr, x - L / 2, cima, L, h, 14, (1, 1), (0, 0), c["reticula"], self.op["reticula"])
        cr.restore()
        arte.poligono(cr, pts)
        arte.cor(cr, c["texto"])
        cr.set_line_width(e)
        cr.set_line_join(cairo.LINE_JOIN_MITER)
        cr.stroke()
        if it.chave in self.favoritos or longe < .5:
            r = 20 if longe < .5 else 13
            ex, ey = x + w / 2 + incl / 2 - r * 2.1, cima + r * 1.9
            arte.cor(cr, c["fundo"])
            cr.arc(ex, ey, r * 1.35, 0, math.tau)
            cr.fill()
            arte.estrela(cr, ex, ey, r)
            arte.cor(cr, c["ativo"] if it.chave in self.favoritos else c["texto"])
            if it.chave in self.favoritos:
                cr.fill()
            else:
                cr.set_line_width(2)
                cr.stroke()
        if it.animado:
            px, py = x - w / 2 - incl / 2 + 44, baixo - 36
            quadro(cr, px - 20, py - 18, 40, 36, c["bloco"])
            arte.poligono(cr, [(px - 7, py - 10), (px + 11, py), (px - 7, py + 10)])
            arte.cor(cr, c["sobre_bloco"])
            cr.fill()
        if longe < .5:
            self.zona("centro", x - w / 2, cima, w, h, self.aplicar, "Aplicar", tab=False)
            self.zona("favorito", ex - 27, ey - 27, 54, 54, self.favoritar, "Favoritar (Ctrl+D)")
        else:
            self.zona(f"faixa{i}", x - w / 2, cima, w, h, lambda i=i: self.ir(i), it.nome, tab=False)

    def pinta_barra(self, cr, W):
        c, x = self.c, W / 2 - 452
        quadro(cr, x, 52, 904, 71, c["fundo"], c["bloco"], 4, self.raio)
        if self.buscando:
            self.lupa(cr, x + 42, 87, c["ativo"])
            w = texto(cr, self.busca or tr("Nome do papel"), x + 74, 95, 21, 500, c["texto"] if self.busca else c["apoio"], largura=640)
            if self.busca:
                arte.cor(cr, c["ativo"])
                cr.rectangle(x + 74 + w + 3, 74, 3, 28)
                cr.fill()
            texto(cr, f"{len(self.vistos)}", x + 800, 95, 20, 500, c["apoio"], "d")
            self.zona("fechar-busca", x + 830, 62, 60, 50, self.abrir_busca, "Fechar a busca (Esc)")
            arte.cor(cr, c["texto"])
            cr.set_line_width(2.6)
            for a, b in ((-8, 8), (8, -8)):
                cr.move_to(x + 860 - 8, 87 + a)
                cr.line_to(x + 860 + 8, 87 + b)
            cr.stroke()
            return
        px = x + 24
        medidas = [texto(cr, tr(n), -9999, 0, 20, 500, c["texto"]) for _, n in self.FILTROS]
        folga = max(8, (452 - sum(medidas)) / 8)
        for (k, n), w in zip(self.FILTROS, medidas):
            lig = self.filtro == k
            if lig:
                quadro(cr, px, 68, w + folga * 2 - 6, 39, c["ativo"], raio=self.raio)
            texto(cr, tr(n), px + folga - 3, 95, 20, 600 if lig else 500, c["sobre_ativo"] if lig else c["texto"])
            self.zona(f"f-{k}", px, 64, w + folga * 2 - 6, 46, lambda k=k: self.filtrar(filtro=k), n)
            px += w + folga * 2
        arte.cor(cr, c["traco2"])
        cr.rectangle(x + 478, 73, 2, 30)
        cr.fill()
        for j, (nome, h) in enumerate(sp.CORES):
            bx = x + 492 + j * 44
            arte.poligono(cr, [(bx + 7, 73), (bx + 36, 73), (bx + 29, 103), (bx, 103)])
            arte.cor(cr, h)
            if self.cor_f == nome:
                cr.fill_preserve()
                arte.cor(cr, c["texto"])
                cr.set_line_width(4)
                cr.stroke()
                arte.estrela(cr, bx + 18, 88, 9)
                arte.cor(cr, c["fundo"])
            cr.fill()
            self.zona(f"c-{nome}", bx, 68, 38, 40, lambda n=nome: self.filtrar(cor=n), f"Cor: {nome}")
        self.lupa(cr, x + 866, 87, c["texto"])
        self.zona("busca", x + 846, 64, 42, 46, self.abrir_busca, "Buscar (é só digitar)")

    @staticmethod
    def lupa(cr, x, y, h):
        arte.cor(cr, h)
        cr.set_line_width(2.4)
        cr.arc(x - 2, y - 2, 8.5, 0, math.tau)
        cr.stroke()
        cr.move_to(x + 4.4, y + 4.4)
        cr.line_to(x + 11, y + 11)
        cr.stroke()


def abrir(qual: str) -> int:
    """Um processo por janela; chamar de novo fecha a que está aberta."""
    app = Gtk.Application(application_id=f"io.github.sidera.nanquim.{qual}", flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def ativa(a):
        if j := a.get_active_window():
            j.close()
            return
        if qual == "musica":
            import sidera_nanquim_musica
            sidera_nanquim_musica.Musica(a).present()
        else:
            Papeis(a).present()
    app.connect("activate", ativa)
    return app.run([])
