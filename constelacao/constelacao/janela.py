"""A janela do Constelação (GTK 4 + libadwaita)."""
from __future__ import annotations

import math
import os
import threading
import time
from collections import deque

import cairo
import gi

os.environ.setdefault("GSK_RENDERER", "cairo")    # 61 MB em vez de 163 MB com Vulkan, pelo mesmo desenho

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import desenho as d, historico as hi, maquina, nucleo as n, vesper  # noqa: E402
from .lingua import ligar_gtk, tr  # noqa: E402
from .programas import Programas, sinal, vivo  # noqa: E402

ligar_gtk()                     # outra língua: troca os textos na hora de mostrar
APP_ID = "local.sidera.Constelacao"
CSS = """
window.constelacao { background: radial-gradient(ellipse 62% 69% at 40% 48%, #14204a 0%, #0a1026 55%, #060914 100%); color: #e6ecff; }
.constelacao, .constelacao label, .constelacao button, .constelacao entry { font-family: 'Outfit', sans-serif; }
.constelacao button { min-height: 0; box-shadow: none; }
.constelacao button:focus-visible, .constelacao row:focus-visible, .constelacao scale:focus-visible { outline: 2px solid #8fb4ff; outline-offset: 1px; }
.marca { font-size: 18px; font-weight: 500; }
button.aba { background: none; color: #a9b9e6; font-size: 15px; font-weight: 400; padding: 10px 14px; border-radius: 22px; }
button.aba:hover { color: #ffffff; background: alpha(#8cb0ff, .10); }
button.aba:checked { color: #ffffff; font-weight: 500; text-shadow: 0 0 14px #8fb4ff; background: none; }
.perfis { padding: 3px; border-radius: 25px; background: alpha(#8caaff, .10); border: 1px solid alpha(#8caaff, .20); }
.perfis button { background: none; color: #c5d0ef; font-size: 14px; font-weight: 400; padding: 9px 16px; border-radius: 20px; }
.perfis button:hover { background: alpha(#8caaff, .16); }
.perfis button:checked { background: #dbe6ff; color: #0a1026; font-weight: 500; }
button.redondo { background: none; color: #c5d0ef; padding: 10px; border-radius: 22px; }
button.redondo:hover { background: alpha(#8caaff, .16); }
button.redondo:checked { color: #ffe7a8; background: none; }
.painel { background: alpha(#0c122a, .93); border: 1px solid alpha(#a0b9ff, .30); border-radius: 18px; }
.nome { background: #1c2a5e; border: 1px solid #e6c36a; border-radius: 18px; color: #ffe7a8; font-size: 16px; font-weight: 500; padding: 6px 20px; }
.fala { font-size: 19px; }
button.claro { background: #dbe6ff; color: #0a1026; border: 1px solid #dbe6ff; border-radius: 23px; font-size: 15px; font-weight: 500; padding: 11px 18px; }
button.claro:hover { background: #ffffff; }
button.vazado { background: none; color: #e6ecff; border: 1px solid alpha(#a0b9ff, .45); border-radius: 23px; font-size: 15px; font-weight: 400; padding: 11px 18px; }
button.vazado:hover { background: alpha(#a0b9ff, .14); }
button.perigo { color: #ffc4a6; border-color: #ffb08a; }
button:disabled { opacity: .45; }
.titulo { font-size: 28px; font-weight: 300; }
.secao { font-size: 20px; font-weight: 500; }
.forte { font-size: 19px; font-weight: 500; }
.fraco { color: #a9b9e6; font-size: 14px; }
.valor { font-size: 22px; font-weight: 300; }
.constelacao list { background: none; }
.constelacao row { border-top: 1px solid alpha(#a0b9ff, .14); padding: 11px 12px; font-size: 15px; border-radius: 0; background: none; color: #e6ecff; }
.constelacao row:hover { background: alpha(#8fb4ff, .07); }
.constelacao row:selected { background: alpha(#8fb4ff, .18); }
.constelacao row.pausado label { color: #93a4d2; }
.num { font-feature-settings: 'tnum'; }
button.coluna { background: none; color: #a9b9e6; font-size: 14px; font-weight: 400; padding: 6px 0; }
button.coluna:hover, button.coluna:checked { color: #ffffff; background: none; }
.constelacao entry { background: none; border: 1px solid alpha(#a0b9ff, .35); border-radius: 22px; padding: 4px 14px; color: #e6ecff; font-size: 15px; outline: none; }
.constelacao entry:focus-within { border-color: #8fb4ff; }
.linha { border-top: 1px solid alpha(#a0b9ff, .16); padding: 9px 0; font-size: 15px; }
.constelacao scale trough { background: alpha(#a0b9ff, .22); min-height: 5px; }
.constelacao scale highlight { background: #8fb4ff; }
.constelacao scale slider { background: #dbe6ff; }
.constelacao dialog { --dialog-bg-color: #101a3d; --dialog-fg-color: #e6ecff; --window-bg-color: #101a3d; --headerbar-bg-color: #101a3d; --card-bg-color: alpha(#a0b9ff, .08); --accent-bg-color: #6f9bff; }
.constelacao switch:checked { background: #6f9bff; }
"""
TECLAS = [("a  s  d  f", "Visão geral, Programas, Histórico, Hardware"), ("j  k  ou  ↑ ↓", "Escolher a peça ou o programa; mudar o dia no Histórico"),
          ("z", "Pausar ou continuar o programa"), ("v", "Encerrar o programa; no Hardware, salvar relatório"), ("x", "Trocar o perfil de energia"),
          ("n", "Procurar programa"), ("b", "Mudar a ordem dos programas; no Histórico, o período"), ("m", "Mostrar ou esconder a Vésper"),
          ("c", "Fechar; no Hardware, copiar tudo"), ("h", "Esta ajuda")]


def rotulo(t="", *classes, **k):
    l = Gtk.Label(label=t, **{"xalign": 0, **k})
    for c in classes:
        l.add_css_class(c)
    return l


def botao(t, acao, *classes, **k):
    b = Gtk.Button(label=t, valign=Gtk.Align.CENTER, **k)
    for c in classes:
        b.add_css_class(c)
    b.connect("clicked", lambda *_: acao())
    return b


class Tela(Gtk.DrawingArea):
    """Desenho em coordenadas da prévia, ajustado ao tamanho da janela. `parado` é refeito só quando o tamanho muda."""

    def __init__(self, w, h, y0, vivo_, parado=None, clique=None, rotulo_=""):
        super().__init__(hexpand=True, vexpand=True)
        self.base, self.vivo, self.parado, self.clique, self._fundo = (w, h, y0), vivo_, parado, clique, None
        self.set_draw_func(self._desenhar)
        self.update_property([Gtk.AccessibleProperty.LABEL], [rotulo_])
        if clique:
            g = Gtk.GestureClick()
            g.connect("pressed", lambda _g, _n, x, y: clique(*self.para_base(x, y)))
            self.add_controller(g)

    def medidas(self, W, H):
        w, h, y0 = self.base
        s = min(W / w, H / h)
        return s, (W - w * s) / 2, (H - h * s) / 2 - y0 * s

    def para_base(self, x, y):
        s, ox, oy = self.medidas(self.get_width(), self.get_height())
        return (x - ox) / s, (y - oy) / s

    def _desenhar(self, _a, c, W, H):
        s, ox, oy = self.medidas(W, H)
        if s <= 0:
            return
        k = self.get_native().get_surface().get_scale() if self.get_native() else 1
        chave = (W, H, k, self.base)
        if not self._fundo or self._fundo[0] != chave:
            sf = cairo.ImageSurface(cairo.FORMAT_ARGB32, math.ceil(W * k), math.ceil(H * k))
            sf.set_device_scale(k, k)
            f = cairo.Context(sf)
            d.ceu(f, W, H, int(W * H / 9000))
            f.translate(ox, oy)
            f.scale(s, s)
            if self.parado:
                self.parado(f)
            self._fundo = (chave, sf)
        c.set_source_surface(self._fundo[1], 0, 0)
        c.paint()
        c.translate(ox, oy)
        c.scale(s, s)
        self.vivo(c, s * k)


class Janela(Adw.ApplicationWindow):
    def __init__(self, app, pagina="geral"):
        super().__init__(application=app, title="Constelação", default_width=1280, default_height=800)
        self.set_size_request(980, 640)
        self.add_css_class("constelacao")
        self.conf = hi.config()
        self.leitor, self.progs = n.Leitor(), Programas()
        self.hist = hi.Historico()
        self.vigia, self.humor = hi.Vigia(self.hist), vesper.Humor(self.hist)
        self.m = self.leitor.ler()
        self.ultimas = deque(maxlen=61)
        self.sel, self.giro, self.escolhido = "cpu", 0.0, None
        self.resposta = None                          # (texto, até quando)
        self.h_ = {"cara": "calma", "fala": "Deixa eu olhar em volta…", "acoes": [], "assunto": ""}
        self.periodo, self.volta, self.hdados, self.hx = "dia", 0, None, None
        self.secoes, self._lendo_hw, self._chaves_acoes = [], False, None
        self.vagas: dict = {}
        self.acorda, self.fim = threading.Event(), False
        self.pag = pagina

        self.pilha = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150)
        for nome, f in (("geral", self._geral), ("programas", self._programas), ("historico", self._historico), ("hardware", self._hardware)):
            self.pilha.add_named(f(), nome)
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cx.append(self._topo())
        cx.append(self.pilha)
        self.avisos = Adw.ToastOverlay(child=cx)
        self.set_content(self.avisos)
        self.ir(pagina)
        t = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        t.connect("key-pressed", self._tecla)
        self.add_controller(t)
        self.connect("close-request", self._fechar)
        self.connect("notify::suspended", lambda *_: self.acorda.set())
        threading.Thread(target=self._ler_sempre, daemon=True).start()
        threading.Thread(target=lambda: GLib.idle_add(self._perfil_mostrar, n.perfil_ler()), daemon=True).start()

    # ------------------------------------------------------------ leitura (outra linha: a janela nunca espera)
    def _ler_sempre(self):
        volta = 0
        self.progs.ler()
        while not self.fim:
            parada = self.is_suspended()
            self.acorda.wait(10 if parada else 1)
            self.acorda.clear()
            if self.fim:
                return
            m = self.leitor.ler()
            lista = None
            volta += 1
            if parada or volta % (2 if self.pag == "programas" else 3) == 0:
                lista = self.progs.ler(rede=self.pag == "programas")
            GLib.idle_add(self._chegou, m, lista)

    def _chegou(self, m, lista):
        if self.fim:
            return False
        self.m = m
        self.ultimas.append(m)
        self.hist.juntar(m)
        culpado = hi.maior(self.progs.lista, "mem" if m.mem_pct >= self.conf["mem"] else "cpu")
        for a in self.vigia.ver(m, self.conf, culpado):
            if self.conf["avisar"] and not self.is_active():
                hi.notificar(hi.remetente(), hi.aviso_txt(*a), a[0] == "bat")
            self.hdados = None
        self.h_ = self.humor.ver(m, self.conf, self.progs.lista)
        if m.ventoinha:
            self.giro += .35
        if self.is_suspended():
            return False
        if self.pag == "geral":
            self._vesper_mostrar()
            self.tela.queue_draw()
        elif self.pag == "programas" and lista is not None:
            self._programas_mostrar()
        elif self.pag == "historico" and (self.hdados is None or time.time() - self.hdados[0] > 60):
            self._historico_ler()
        elif self.pag == "hardware" and int(m.quando) % 10 == 0:
            self._hardware_ler()
        return False

    def _fechar(self, *_):
        self.fim = True
        self.acorda.set()
        return False

    def dizer(self, t):
        self.avisos.add_toast(Adw.Toast(title=t, timeout=4, use_markup=False))

    # ------------------------------------------------------------ topo
    def _topo(self):
        b = Gtk.Box(spacing=6, margin_start=20, margin_end=12, margin_top=8, margin_bottom=4)
        est = Gtk.DrawingArea(content_width=20, content_height=20, valign=Gtk.Align.CENTER)

        def estrela(_a, c, w, h):
            c.scale(w / 24, h / 24)
            d.caminho(c, [(12, 1), (14.6, 9.4), (23, 12), (14.6, 14.6), (12, 23), (9.4, 14.6), (1, 12), (9.4, 9.4)], True)
            d.cor(c, "#ffffff")
            c.fill()
        est.set_draw_func(estrela)
        b.append(est)
        b.append(rotulo("Constelação", "marca", margin_start=4, margin_end=14))
        self.abas, grupo = {}, None
        for k, t in (("geral", "Visão geral"), ("programas", "Programas"), ("historico", "Histórico"), ("hardware", "Hardware")):
            a = Gtk.ToggleButton(label=t, group=grupo, valign=Gtk.Align.CENTER)
            grupo = grupo or a
            a.add_css_class("aba")
            a.connect("toggled", lambda a, k=k: a.get_active() and self.ir(k))
            self.abas[k] = a
            b.append(a)
        b.append(Gtk.Box(hexpand=True))
        self.perfis, cx, grupo = {}, Gtk.Box(valign=Gtk.Align.CENTER), None
        cx.add_css_class("perfis")
        for k, t in n.PERFIS:
            a = Gtk.ToggleButton(label=t, group=grupo, sensitive=False, tooltip_text="Perfil de energia (x troca)")
            grupo = grupo or a
            a.connect("toggled", lambda a, k=k: a.get_active() and self._perfil_trocar(k))
            self.perfis[k] = a
            cx.append(a)
        self.perfil = None
        b.append(cx)
        self.b_vesper = Gtk.ToggleButton(icon_name="starred-symbolic", active=self.conf["vesper"], valign=Gtk.Align.CENTER, margin_start=8,
                                         tooltip_text="Mostrar a Vésper (m)")
        self.b_vesper.connect("toggled", lambda a: self._vesper_ligar(a.get_active()))
        aj = Gtk.Button(icon_name="help-about-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Atalhos (h)")
        aj.connect("clicked", lambda *_: self._ajuda())
        fe = Gtk.Button(icon_name="window-close-symbolic", valign=Gtk.Align.CENTER, tooltip_text="Fechar (c)")
        fe.connect("clicked", lambda *_: self.close())
        self.b_vesper.set_visible(not hi.so_estrela())
        for x in (self.b_vesper, aj, fe):
            x.add_css_class("redondo")
            b.append(x)
        return Gtk.WindowHandle(child=b)

    def ir(self, k):
        self.pag = k
        self.abas[k].set_active(True)
        self.pilha.set_visible_child_name(k)
        if k == "geral":
            self._vesper_mostrar()
        elif k == "programas":
            self._programas_mostrar()
        elif k == "historico":
            self._historico_ler()
        else:
            self._hardware_ler()
        self.acorda.set()

    def _perfil_mostrar(self, p):
        self.perfil = p
        for k, a in self.perfis.items():
            a.set_sensitive(p is not None)
            a.set_active(k == p)
        return False

    def _perfil_trocar(self, k):
        if self.perfil in (None, k):
            return

        def faz():
            r = n.perfil_definir(k)
            GLib.idle_add(self._perfil_mostrar, n.perfil_ler())
            GLib.idle_add(self.dizer, r[1])
        self.perfil = k
        threading.Thread(target=faz, daemon=True).start()

    # ------------------------------------------------------------ visão geral
    def _geral(self):
        self.tela = Tela(1440, 690, 64, self._geral_vivo, d.notebook_fundo, self._geral_clique, "Notebook em raio X com as leituras do sistema")
        self.tela.base = (1440 if self.conf["vesper"] else 1140, 690, 64)
        self.fala = rotulo("", "fala", wrap=True, hexpand=True, lines=3, ellipsize=3)
        self.acoes = Gtk.Box(spacing=10, valign=Gtk.Align.CENTER)
        ln = Gtk.Box(spacing=28, margin_start=26, margin_end=26, margin_top=22, margin_bottom=16)
        ln.append(self.fala)
        ln.append(self.acoes)
        ln.set_size_request(-1, 64)
        p = Gtk.Box()
        p.add_css_class("painel")
        p.append(ln)
        nome = rotulo("Vésper", "nome", halign=Gtk.Align.START, valign=Gtk.Align.START, margin_start=26)
        p.set_margin_top(18)
        self.painel_v = Gtk.Overlay(child=p, margin_start=36, margin_end=36, margin_bottom=24, visible=self.conf["vesper"])
        self.painel_v.add_overlay(nome)
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        cx.append(self.tela)
        cx.append(self.painel_v)
        return cx

    def _valores(self):
        m, br = self.m, n.num
        r = {"cpu": (n.pct(m.cpu), f"{br(m.ghz)} GHz em média" if m.ghz else ""), "gpu": (n.pct(m.gpu), "integrada" if m.gpu is not None else "sem leitura"),
             "temp": (n.graus(m.temp), "ventoinha " + ("a " if m.ventoinha else "") + m.ventoinha_txt()),
             "bat": (n.pct(m.bat), m.bat_txt() + (f" a {br(m.bat_w)} W" if m.descarregando and m.bat_w else "")),
             "mem": (f"{br(m.mem_usada / 1024 ** 3)} GB", f"de {n.mem_instalada(m.mem_total) / 1024 ** 3:.0f} GB"),
             "rede": (n.taxa_txt(m.baixa), "enviando " + n.taxa_txt(m.envia)),
             "disco": (n.taxa_txt((m.le or 0) + (m.grava or 0)), f"{m.disco_pct:.0f}% ocupado")}
        if m.bat is None:
            r.pop("bat")
        return r

    def _tela_note(self, v):
        m, br = self.m, n.num
        u60 = "último minuto"
        return {"cpu": ("Processador, por linha de execução", v["cpu"][0], f"{br(m.ghz)} GHz" if m.ghz else "", n.graus(m.temp), "perfil " + n.perfil_nome(self.perfil)),
                "gpu": ("Placa de vídeo", v["gpu"][0], "integrada ao processador", "divide a memória", u60),
                "temp": ("Temperatura do processador", v["temp"][0], v["temp"][1], f"aviso em {self.conf['calor']} °C", u60),
                "bat": ("Bateria", n.pct(m.bat), m.bat_txt(), f"gastando {br(m.bat_w)} W" if m.descarregando and m.bat_w else "sem gasto", "saúde em Hardware"),
                "mem": ("Memória", v["mem"][0], f"{m.mem_pct:.0f}% em uso", f"livre: {n.bytes_txt(m.mem_total - m.mem_usada)}", f"zram: {n.bytes_txt(m.swap_usada)}"),
                "rede": ("Rede", v["rede"][0], v["rede"][1], m.rede_tipo or "sem conexão", u60),
                "disco": ("Disco", v["disco"][0], "lendo " + n.taxa_txt(m.le), "gravando " + n.taxa_txt(m.grava), f"{n.bytes_txt(m.disco_livre)} livres")}[self.sel]

    def _geral_vivo(self, c, k):
        m, v = self.m, self._valores()
        if self.sel not in v:
            self.sel = "cpu"
        d.notebook_vivo(c, m, self.sel, self.giro, self.conf["calor"], self.conf["bat"])
        d.ligacoes(c, self.sel, v)
        alerta = {"temp": m.temp and m.temp >= self.conf["calor"], "cpu": m.cpu > 90, "mem": m.mem_pct >= self.conf["mem"],
                  "bat": m.bat is not None and m.descarregando and m.bat <= self.conf["bat"]}
        for key, tit, top, lado, *_ in d.PECAS:
            if key not in v:
                continue
            x, al, on = (232, "d", key == self.sel) if lado == "l" else (902, "e", key == self.sel)
            d.texto(c, x, top + 21, tit, 15, "#ffffff" if on else d.FRACO, al, 500 if on else 400)
            d.texto(c, x, top + 55, v[key][0], 32, d.LARANJA if alerta.get(key) else "#ffffff", al, 300)
            d.texto(c, x, top + 78, v[key][1], 14, d.FRACO, al, largura=222)
            d.texto(c, x, top + 97, maquina.modelo(key), 12.5, "#cfdcff", al, 500, largura=222)
        s = self._tela_note(v)
        d.texto(c, 324, 136, s[0], 15, d.FRACO)
        d.texto(c, 324, 180, s[1], 42, "#ffffff", peso=300)
        for i, t in enumerate(s[2:]):
            d.texto(c, 816, 136 + i * 20, t, 14, "#c5d0ef", "d")
        if self.sel == "cpu":
            q = m.linhas
            passo = 456 / max(1, len(q) - 1)
            pts = [(342 + i * passo, 314 - u * 1.0) for i, u in enumerate(q)]
            d.curva(c, pts, 322, topo=214)
            for i, (x, y) in enumerate(pts):
                d.brilho(c, x, y, 14)
                d.ponto(c, x, y, 3.6)
                if len(q) <= 16:
                    d.texto(c, x, y - 11, f"{q[i]:.0f}%", 12, "#cfdcff", "m")
                    d.texto(c, x, 338, f"T{i + 1}", 11.5, "#93a4d2", "m")
        else:
            f = {"gpu": lambda q: q.gpu, "temp": lambda q: q.temp, "bat": lambda q: q.bat, "mem": lambda q: q.mem_pct, "rede": lambda q: q.baixa,
                 "disco": lambda q: (q.le or 0) + (q.grava or 0)}[self.sel]
            z = [(q.quando, f(q)) for q in self.ultimas if f(q) is not None]
            teto = max([100] + [b for _, b in z]) if self.sel not in ("rede", "disco") else max([64 * 1024] + [b for _, b in z]) * 1.1
            d.curva(c, [(max(326, 814 - (m.quando - a) * 8.1), 338 - 130 * min(1, b / teto)) for a, b in z], 338, topo=208)
            if self.sel in ("rede", "disco"):
                d.texto(c, 324, 204, "até " + n.taxa_txt(teto), 12, "#93a4d2")
        if self.conf["vesper"]:
            alt = 660
            sf = d.rosto(self.h_["cara"], max(8, round(alt * k)))
            c.save()
            c.translate(1046, 108)
            c.scale(alt / sf.get_height(), alt / sf.get_height())
            c.set_source_surface(sf, 0, 0)
            c.paint()
            c.restore()

    def _geral_clique(self, x, y):
        v = self._valores()
        for k, _, top, lado, *_ in d.PECAS:
            if k in v and top <= y <= top + 104 and ((18 <= x <= 262) if lado == "l" else (874 <= x <= 1110)):
                return self.escolher(k)
        k = d.peca_em(x, y)                          # clique na própria peça do notebook
        if k in v:
            self.escolher(k)

    def escolher(self, k):
        self.sel = k
        self.tela.queue_draw()

    def _vesper_ligar(self, on):
        self.conf = hi.config_definir(vesper=on)
        self.painel_v.set_visible(on)
        self.tela.base = (1440 if on else 1140, 690, 64)
        self.tela.queue_draw()

    def _vesper_mostrar(self):
        h = self.h_
        if self.resposta and time.time() < self.resposta[1]:
            t, ac = self.resposta[0], []
        else:
            self.resposta, t, ac = None, h["fala"], h["acoes"]
        if self.fala.get_label() != t:
            self.fala.set_label(t)
        ch = [a[0] for a in ac]
        if ch != self._chaves_acoes:                 # só refaz os botões se mudaram: não rouba o foco do teclado
            self._chaves_acoes = ch
            while (f := self.acoes.get_first_child()):
                self.acoes.remove(f)
            for i, (txt, _a, _x) in enumerate(ac):
                self.acoes.append(botao(txt, lambda i=i: self._acao(i), "vazado" if i else "claro"))

    def _acao(self, i):
        if i >= len(self.h_["acoes"]):
            return
        _, ac, alvo = self.h_["acoes"][i]
        if ac == "programas":
            if alvo:
                self.escolhido = alvo.nome
            return self.ir("programas")
        r = vesper.agir(ac, alvo, self.humor, self.h_["assunto"])
        if ac == "lembrar":
            GLib.timeout_add_seconds(600, lambda: (self.m.descarregando and hi.notificar(hi.remetente(), f"Bateria em {self.m.bat:.0f}%. O carregador, lembra?", True)) and False)
            r = True, "Combinado. Eu chamo em 10 minutos, se a janela continuar aberta."
        if ac == "economia":
            self._perfil_mostrar(n.perfil_ler())
        self.resposta = (r[1], time.time() + 6)
        self._vesper_mostrar()

    # ------------------------------------------------------------ programas
    VAGAS = [(300, 190), (480, 330), (160, 90), (290, 410), (150, 690), (130, 330), (470, 90), (340, 620), (110, 520), (470, 530), (480, 710), (560, 200)]

    def _programas(self):
        self.p_ordem, self.p_linhas, self.p_dados = "uso", [], []
        self.p_ceu = Tela(620, 780, 0, self._ceu_vivo, None, self._ceu_clique, "Céu de programas: estrelas maiores ocupam mais memória, mais claras usam mais processador")
        self.p_ceu.set_size_request(360, -1)
        self.p_titulo = rotulo("Programas", "titulo", hexpand=True, ellipsize=3)
        self.p_busca = Gtk.SearchEntry(placeholder_text="Procurar programa", valign=Gtk.Align.CENTER, width_request=210)
        self.p_busca.connect("search-changed", lambda *_: self._programas_mostrar())
        self.p_busca.connect("stop-search", lambda e: (e.set_text(""), self.p_lista.grab_focus()))
        self.p_busca.connect("activate", lambda *_: self.p_lista.grab_focus())
        sis = Gtk.ToggleButton(icon_name="emblem-system-symbolic", active=self.conf["sistema"], valign=Gtk.Align.CENTER, tooltip_text="Mostrar também os serviços do sistema")
        sis.add_css_class("redondo")

        def alterna(b):
            self.conf = hi.config_definir(sistema=b.get_active())
            self._programas_mostrar()
        sis.connect("toggled", alterna)
        cab = Gtk.Box(spacing=12)
        for x in (self.p_titulo, self.p_busca, sis):
            cab.append(x)
        cols, grupo = Gtk.Box(margin_start=12, margin_end=12, margin_top=8), None
        self.p_cols, self.p_larg = {}, [Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL) for _ in range(3)]
        for k, t, dica in (("nome", "Programa", "Ordenar por nome"), ("cpu", "Processador", "Parte do processador inteiro"), ("mem", "Memória", "Só o que é do programa, sem contar o que ele divide com outros"),
                           ("rede", "Rede", "Conexões TCP do seu usuário. Chamadas e vídeos por QUIC não aparecem aqui")):
            b = Gtk.ToggleButton(group=grupo, tooltip_text=dica, hexpand=k == "nome")
            b.set_child(rotulo(t, xalign=0 if k == "nome" else 1, width_chars=-1 if k == "nome" else 11))
            grupo = grupo or b
            b.add_css_class("coluna")
            b.connect("toggled", lambda b, k=k: b.get_active() and self._ordenar(k))
            if self.p_cols:
                self.p_larg[len(self.p_cols) - 1].add_widget(b)
            self.p_cols[k] = b
            cols.append(b)
        self.p_lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.p_lista.connect("row-selected", self._linha_escolhida)
        rol = Gtk.ScrolledWindow(child=self.p_lista, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.p_nome, self.p_det = rotulo("", "forte", ellipsize=3), rotulo("", "fraco", ellipsize=3)
        cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER, spacing=2)
        cx.append(self.p_nome)
        cx.append(self.p_det)
        self.p_pausar, self.p_fechar = botao("Pausar", self._pausar, "vazado"), botao("Encerrar", self._encerrar, "vazado", "perigo")
        pe = Gtk.Box(spacing=12, margin_top=14)
        pe.add_css_class("painel")
        for i, x in enumerate((cx, self.p_pausar, self.p_fechar)):
            x.set_margin_top(20)
            x.set_margin_bottom(20)
            x.set_margin_start(24 if i == 0 else 0)
            x.set_margin_end(24 if i == 2 else 0)
            pe.append(x)
        dir_ = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_start=12, margin_end=36, margin_top=14, margin_bottom=24, hexpand=True)
        for x in (cab, cols, rol, pe):
            dir_.append(x)
        t = Gtk.Box(homogeneous=False)
        self.p_ceu.set_hexpand(True)
        dir_.set_size_request(560, -1)
        t.append(self.p_ceu)
        t.append(dir_)
        return t

    def _ordenar(self, k):
        self.p_ordem = k
        self._programas_mostrar()

    def _programas_mostrar(self):
        busca = self.p_busca.get_text()
        self.p_dados = l = self.progs.arvore(busca, self.p_ordem, self.conf["sistema"])
        qtd = sum(not p.parte for p, _ in l)
        self.p_titulo.set_label("Procurando…" if not self.progs.lista else f"{qtd} programa{'s' * (qtd != 1)}" + (" encontrados"[:12 - (qtd == 1)] if busca else " abertos" if qtd != 1 else " aberto"))
        while len(self.p_linhas) < len(l):
            r = Gtk.ListBoxRow()
            cx = Gtk.Box()
            r.partes = [rotulo("", hexpand=True, ellipsize=3)] + [rotulo("", "num", xalign=1, width_chars=11) for _ in range(3)]
            for x in r.partes:
                cx.append(x)
            for g, x in zip(self.p_larg, r.partes[1:]):
                g.add_widget(x)
            r.set_child(cx)
            self.p_linhas.append(r)
            self.p_lista.append(r)
        self._mexendo = True
        achou = None
        for i, r in enumerate(self.p_linhas):
            r.set_visible(i < len(l))
            if i >= len(l):
                continue
            p, nivel = l[i]
            for lb, t in zip(r.partes, (p.nome + (" (em pausa)" if p.pausado else ""), n.uso_txt(p.cpu), n.bytes_txt(p.mem), n.taxa_txt(p.rede))):
                if lb.get_label() != t:
                    lb.set_label(t)
            r.partes[0].set_margin_start(nivel * 24)
            (r.add_css_class if p.pausado else r.remove_css_class)("pausado")
            if p.nome == self.escolhido:
                achou = r
        if not achou and l and not busca:
            achou, self.escolhido = self.p_linhas[0], l[0][0].nome
        self.p_lista.select_row(achou)
        self._mexendo = False
        self._detalhe()
        self.p_ceu.queue_draw()

    def _atual(self):
        return next((p for p, _ in self.p_dados if p.nome == self.escolhido), None)

    def _linha_escolhida(self, _l, r):
        if r and not self._mexendo and r.get_index() < len(self.p_dados):
            self.escolhido = self.p_dados[r.get_index()][0].nome
            self._detalhe()
            self.p_ceu.queue_draw()

    def _detalhe(self):
        p = self._atual()
        self.p_nome.set_label(p.nome if p else "Nenhum programa escolhido")
        self.p_det.set_label(p.detalhe() if p else "Escolha uma linha ou uma estrela")
        self.p_pausar.set_label("Continuar" if p and p.pausado else "Pausar")
        for b in (self.p_pausar, self.p_fechar):
            b.set_sensitive(bool(p and p.pode))

    def _estrelas(self):
        """[(programa, x, y, raio)]: cada programa guarda o lugar enquanto estiver entre os maiores."""
        g = sorted((p for p, _ in self.p_dados), key=lambda p: -p.mem)[:len(self.VAGAS)]
        nomes = [p.nome for p in g]
        self.vagas = {k: v for k, v in self.vagas.items() if k in nomes}
        livres = [v for v in range(len(self.VAGAS)) if v not in self.vagas.values()]
        for x in nomes:
            if x not in self.vagas:
                self.vagas[x] = livres.pop(0)
        return [(p, *self.VAGAS[self.vagas[p.nome]], min(72, 16 + math.sqrt(p.mem / 2 ** 20) * 1.25)) for p in g]

    def _ceu_vivo(self, c, _k):
        es = self._estrelas()
        lugar = {p.nome: (x, y) for p, x, y, _ in es}
        c.set_dash([2, 5])
        c.set_line_width(1)
        for p, x, y, _ in es:
            if p.pai in lugar:
                d.caminho(c, [(x, y), lugar[p.pai]])
                d.cor(c, d.LINHA, .45)
                c.stroke()
        c.set_dash([])
        for p, x, y, r in es:
            a = .35 if p.pausado else min(1, .62 + p.cpu / 12)
            d.brilho(c, x, y, r, ((0, "#ffffff", a), (.18, "#cfdcff", .85 * a), (.5, "#5b8cff", .28 * a), (1, "#5b8cff", 0)))
            if p.nome == self.escolhido:
                c.arc(x, y, r * .62, 0, math.tau)
                d.cor(c, "#ffffff")
                c.set_line_width(1.5)
                c.stroke()
            d.texto(c, x, y + r * .62 + 18, p.nome, 17 if p.mem > 800 << 20 else 15, d.TEXTO, "m", largura=None)
            d.texto(c, x, y + r * .62 + 35, n.bytes_txt(p.mem), 13, d.FRACO, "m")

    def _ceu_clique(self, x, y):
        l = [(math.hypot(x - a, y - b), p) for p, a, b, r in self._estrelas() if math.hypot(x - a, y - b) < max(34, r)]
        if l:
            self.escolhido = min(l, key=lambda t: t[0])[1].nome
            self._programas_mostrar()

    def _sinal(self, p, q):
        ok, t = sinal(p, q)
        self.dizer(t)
        if ok and q in ("pausar", "continuar"):
            for x in self.progs.lista:
                if x.nome == p.nome or x.parte and x.pai == p.nome:
                    x.pausado = q == "pausar"
        self._programas_mostrar()
        return ok

    def _pausar(self):
        if p := self._atual():
            self._sinal(p, "continuar" if p.pausado else "pausar")

    def _encerrar(self):
        p = self._atual()
        if not p or not p.pode:
            return
        a = Adw.AlertDialog(heading=f"Encerrar o {p.nome}?", body="O que não foi salvo nele pode se perder." + ("" if p.pausado else " Eu só pausaria."))
        a.add_response("cancelar", "Cancelar")
        if not p.pausado:
            a.add_response("pausar", "Só pausar")
        a.add_response("encerrar", "Encerrar")
        a.set_response_appearance("encerrar", Adw.ResponseAppearance.DESTRUCTIVE)
        a.set_default_response("cancelar")
        a.set_close_response("cancelar")
        a.connect("response", lambda _a, r: r != "cancelar" and self._sinal(p, r) and r == "encerrar" and GLib.timeout_add_seconds(5, self._forcar, p))
        a.present(self)

    def _forcar(self, p):
        if self.fim or not vivo(p):
            return False
        a = Adw.AlertDialog(heading=f"O {p.nome} ainda não fechou", body="Ele pode estar salvando alguma coisa ou perguntando algo na janela dele. Forçar fecha na hora, sem salvar.")
        a.add_response("esperar", "Esperar")
        a.add_response("forcar", "Forçar")
        a.set_response_appearance("forcar", Adw.ResponseAppearance.DESTRUCTIVE)
        a.set_default_response("esperar")
        a.set_close_response("esperar")
        a.connect("response", lambda _a, r: r == "forcar" and self._sinal(p, "forcar"))
        a.present(self)
        return False

    # ------------------------------------------------------------ histórico
    def _historico(self):
        self.g_titulo = rotulo("", "titulo", hexpand=True)
        ant = Gtk.Button(icon_name="go-previous-symbolic", tooltip_text="Anterior (k)", valign=Gtk.Align.CENTER)
        self.g_prox = Gtk.Button(icon_name="go-next-symbolic", tooltip_text="Próximo (j)", valign=Gtk.Align.CENTER)
        ant.connect("clicked", lambda *_: self._andar(1))
        self.g_prox.connect("clicked", lambda *_: self._andar(-1))
        cab = Gtk.Box(spacing=8, margin_start=36, margin_end=36, margin_top=14)
        cab.append(self.g_titulo)
        for b in (ant, self.g_prox):
            b.add_css_class("redondo")
            cab.append(b)
        gp, grupo, self.g_per = Gtk.Box(valign=Gtk.Align.CENTER), None, {}
        gp.add_css_class("perfis")
        for k, t, _ in hi.PERIODOS:
            b = Gtk.ToggleButton(label=t, group=grupo, active=k == self.periodo)
            grupo = grupo or b
            b.connect("toggled", lambda b, k=k: b.get_active() and self._periodo_trocar(k))
            self.g_per[k] = b
            gp.append(b)
        cab.append(gp)
        self.g_tela = Tela(1440, 560, 0, self._historico_vivo, None, None, "Processador, temperatura, memória e bateria ao longo do tempo")
        mv = Gtk.EventControllerMotion()

        def moveu(_c, x, y):
            self.hx = self.g_tela.para_base(x, y)[0]
            self.g_tela.queue_draw()
        mv.connect("motion", moveu)
        mv.connect("leave", lambda *_: (setattr(self, "hx", None), self.g_tela.queue_draw()))
        self.g_tela.add_controller(mv)
        pe = Gtk.Box(spacing=36, margin_start=36, margin_end=36, margin_bottom=24)
        pe.add_css_class("painel")
        esq = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER, margin_start=26, margin_top=16, margin_bottom=16)
        esq.append(rotulo("Quando avisar", "forte"))
        self.s_reg = Gtk.Switch(valign=Gtk.Align.CENTER)
        s_av = Gtk.Switch(valign=Gtk.Align.CENTER, active=self.conf["avisar"])
        s_av.connect("notify::active", lambda s, _: setattr(self, "conf", hi.config_definir(avisar=s.get_active())))
        for sw, t, dica in ((s_av, "Avisar pelo Noctalia", "A notificação só aparece quando esta janela não está em foco"),
                            (self.s_reg, "Registrar com a janela fechada", "Liga um serviço leve do seu usuário: uma leitura a cada 10 segundos")):
            ln = Gtk.Box(spacing=10, tooltip_text=dica)
            ln.append(sw)
            lb = rotulo(t, "fraco")
            lb.set_mnemonic_widget(sw)
            sw.update_property([Gtk.AccessibleProperty.LABEL], [t])
            ln.append(lb)
            esq.append(ln)
        pe.append(esq)

        def reg_leu(v):
            self.s_reg.set_active(v)
            self.s_reg.connect("state-set", self._registro)
            return False
        threading.Thread(target=lambda: GLib.idle_add(reg_leu, hi.registro_ligado()), daemon=True).start()
        for k, t, a, b, un in hi.LIMITES:
            cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER, spacing=4)
            ln = Gtk.Box()
            ln.append(rotulo(t, hexpand=True))
            val = rotulo(f"{self.conf[k]}{un}", "valor")
            ln.append(val)
            es = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, a, b, 1)
            es.set_value(self.conf[k])
            es.update_property([Gtk.AccessibleProperty.LABEL], [t])

            def mudou(e, k=k, val=val, un=un):
                v = int(e.get_value())
                val.set_label(f"{v}{un}")
                self.conf = {**self.conf, k: v}
                if getattr(self, "_grava", 0):
                    GLib.source_remove(self._grava)
                self._grava = GLib.timeout_add(500, self._gravar_limites)
            es.connect("value-changed", mudou)
            cx.append(ln)
            cx.append(es)
            pe.append(cx)
        cx.set_margin_end(26)
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for x in (cab, self.g_tela, pe):
            t.append(x)
        return t

    def _gravar_limites(self):
        self._grava = 0
        hi.config_definir(**{k: self.conf[k] for k, *_ in hi.LIMITES})
        return False

    def _registro(self, s, ligar):
        def faz():
            ok, t = hi.registro_definir(ligar)
            GLib.idle_add(self.dizer, t if ok else "Não consegui mudar o registro: " + t)
            GLib.idle_add(lambda: (s.set_state(ligar if ok else not ligar), None)[1])
        threading.Thread(target=faz, daemon=True).start()
        return True

    def _periodo_trocar(self, k):
        self.periodo, self.volta = k, 0
        self._historico_ler()

    def _andar(self, q):
        self.volta = max(0, self.volta + q)
        self._historico_ler()

    def _historico_ler(self):
        a, b = hi.janela(self.periodo, self.volta)
        self.hdados = (time.time(), a, b, self.hist.serie(a, b), self.hist.avisos(a, b))
        self.g_prox.set_sensitive(self.volta > 0)
        self.g_titulo.set_label(hi.periodo_titulo(self.periodo, a, b))
        self.g_tela.queue_draw()

    TRILHAS = [("Processador", 1), ("Temperatura", 2), ("Memória", 3), ("Bateria", 4)]

    def _historico_vivo(self, c, _k):
        if not self.hdados:
            return
        _, a, b, s, av = self.hdados
        X = lambda t: 230 + (t - a) / (b - a) * 1170  # noqa: E731
        c.set_line_width(1)
        for i in range(9):
            t = a + (b - a) * i / 8
            if self.periodo == "semana":
                if i > 7:
                    break
                t = a + 86400 * i
            l = time.localtime(t)
            c.move_to(X(t), 20)
            c.line_to(X(t), 510)
            d.cor(c, d.LINHA, .12)
            c.stroke()
            d.texto(c, X(t), 536, {"hora": time.strftime("%Hh%M", l), "dia": f"{i * 3}h", "semana": tr(hi.DIAS[l.tm_wday]) + f" {l.tm_mday}"}.get(self.periodo, f"{l.tm_mday}/{l.tm_mon}"), 14, d.FRACO, "m")
        # junta em faixas de ~2 px para não desenhar 40 mil pontos
        larg = max(60, (b - a) / 585)
        for i, (nome, col) in enumerate(self.TRILHAS):
            base = 122 + i * 128
            vals = [r[5 if col == 1 else col] for r in s if r[5 if col == 1 else col] is not None]
            if not vals:
                resumo = "sem registro"
            elif col == 1:
                resumo = f"pico de {max(vals):.0f}%"
            elif col == 2:
                resumo = f"de {min(vals):.0f} a {max(vals):.0f} °C"
            elif col == 3:
                resumo = f"pico de {n.num(max(vals) / 100 * self.m.mem_total / 1024 ** 3)} GB"
            else:
                resumo = f"de {min(vals):.0f}% a {max(vals):.0f}%"
            d.texto(c, 40, base - 50, nome, 16)
            d.texto(c, 40, base - 29, resumo, 14, d.FRACO)
            c.move_to(230, base)
            c.line_to(1400, base)
            c.set_line_width(1)
            d.cor(c, d.LINHA, .25)
            c.stroke()
            seg, faixa, ult = [], [], None
            for r in [*s, None]:
                if r is None or ult is not None and r[0] - ult > max(180, larg * 2):       # buraco: o notebook ou o registro estava desligado
                    if faixa:
                        seg.append((X(faixa[0][0]), base - .94 * sum(q[1] for q in faixa) / len(faixa)))
                    if len(seg) == 1:
                        d.ponto(c, *seg[0], 1.6, "#8fb4ff")
                    d.curva(c, seg, base, "#8fb4ff", 2, .4, base - 94)
                    seg, faixa = [], []
                    if r is None:
                        break
                ult = r[0]
                if r[col] is None:
                    continue
                if faixa and r[0] - faixa[0][0] >= larg:
                    seg.append((X(faixa[0][0]), base - .94 * sum(q[1] for q in faixa) / len(faixa)))
                    faixa = []
                faixa.append((r[0], min(100, r[col])))
        if len(s) < 3:
            d.texto(c, 815, 270, "Ainda não há o que mostrar deste período." if self.volta else "Estou começando a anotar agora. Volte daqui a alguns minutos.", 18, d.TEXTO, "m")
        ocup = []
        for q, tipo, v, prog in av:
            col = {"calor": 1, "mem": 2, "bat": 3}[tipo]
            x, y = X(q), 122 + col * 128 - .94 * min(100, v)
            c.move_to(x, y)
            c.line_to(x, 510)
            c.set_dash([2, 5])
            c.set_line_width(1)
            d.cor(c, "#ffd9a0", .5)
            c.stroke()
            c.set_dash([])
            d.brilho(c, x, y, 20, ((0, "#ffffff", 1), (.25, "#ffd9a0", .7), (1, "#ffb08a", 0)))
            if not any(k == col and abs(x - z) < 260 for k, z in ocup):       # rótulos não se atropelam
                ocup.append((col, x))
                esq = x > 1130
                d.texto(c, x + (-24 if esq else 24), y + 5, hi.aviso_txt(tipo, v, prog) + tr(time.strftime(", às %Hh%M", time.localtime(q))), 14, "#ffe2bd", "d" if esq else "e")
        if self.hx and 230 <= self.hx <= 1400 and s:
            t = a + (self.hx - 230) / 1170 * (b - a)
            r = min(s, key=lambda r: abs(r[0] - t))
            if abs(r[0] - t) < max(180, larg * 3):
                x = X(r[0])
                c.move_to(x, 14)
                c.line_to(x, 510)
                c.set_line_width(1)
                d.cor(c, "#ffffff", .5)
                c.stroke()
                e = x > 1250
                d.texto(c, x + (-8 if e else 8), 14, time.strftime("%d/%m %Hh%M" if self.periodo in ("semana", "mes") else "%Hh%M", time.localtime(r[0])), 14, "#ffffff", "d" if e else "e", 500)
                for i, (_, col) in enumerate(self.TRILHAS):
                    if r[col] is not None:
                        d.texto(c, x + (-8 if e else 8), 122 + i * 128 - 98 + (14 if not i else 0), f"{r[col]:.0f}" + (" °C" if col == 2 else "%"), 14, "#ffffff", "d" if e else "e", 500)

    # ------------------------------------------------------------ hardware
    def _hardware(self):
        cab = Gtk.Box(spacing=12, margin_start=36, margin_end=36, margin_top=14, margin_bottom=10)
        cab.append(rotulo(n.aparelho(), "titulo", hexpand=True))
        self.w_copiar, self.w_salvar = botao("Copiar tudo", self._copiar, "vazado", sensitive=False), botao("Salvar relatório", self._salvar, "claro", sensitive=False)
        cab.append(self.w_copiar)
        cab.append(self.w_salvar)
        self.w_cols = Gtk.Box(homogeneous=True, spacing=48, margin_start=36, margin_end=36, margin_bottom=24)
        self.w_cols.append(rotulo("Olhando as peças…", "fraco"))
        self.w_val = None
        t = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t.append(cab)
        t.append(Gtk.ScrolledWindow(child=self.w_cols, vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        return t

    def _hardware_ler(self):
        if self._lendo_hw:
            return
        self._lendo_hw = True
        picos = self.hist.picos_hoje()

        def faz():
            try:
                s = n.hardware(self.m, picos)
            except Exception as e:                      # uma peça estranha não pode travar a página
                s = [("Leitura", [("Erro", str(e))])]
            GLib.idle_add(self._hardware_mostrar, s)
        threading.Thread(target=faz, daemon=True).start()

    def _hardware_mostrar(self, s):
        self._lendo_hw = False
        s = [(t, [(a, self._tela_hz(b) if a == "Tela" else b) for a, b in l]) for t, l in s]
        self.secoes = s
        forma = [(t, len(l)) for t, l in s]
        if not self.w_val or self.w_val[0] != forma:
            while (f := self.w_cols.get_first_child()):
                self.w_cols.remove(f)
            cols = [Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=26) for _ in range(3)]
            vals = []
            for i, (t, l) in enumerate(s):
                cx = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                cx.append(rotulo("✦  " + t, "secao", margin_bottom=10))
                for a, _ in l:
                    ln = Gtk.Box(homogeneous=False, spacing=12)
                    ln.add_css_class("linha")
                    ln.append(rotulo(a, "fraco", width_chars=19, max_width_chars=19, wrap=True, valign=Gtk.Align.START))
                    v = rotulo("", wrap=True, hexpand=True, selectable=True, focusable=False)
                    ln.append(v)
                    vals.append(v)
                    cx.append(ln)
                cols[i % 3].append(cx)
            for c in cols:
                self.w_cols.append(c)
            self.w_val = (forma, vals)
        for v, (_, t) in zip(self.w_val[1], (x for _, l in s for x in l)):
            if v.get_label() != t:
                v.set_label(t)
        self.w_copiar.set_sensitive(True)
        self.w_salvar.set_sensitive(True)
        return False

    def _tela_hz(self, t):
        ms = self.get_display().get_monitors()
        hz = {round(m.get_refresh_rate() / 1000) for m in (ms.get_item(i) for i in range(ms.get_n_items())) if m.get_refresh_rate()}
        return f"{t}, {hz.pop()} Hz" if len(hz) == 1 else t

    def _copiar(self):
        if self.secoes:
            self.get_clipboard().set(n.relatorio(self.secoes))
            self.dizer("Relatório copiado.")

    def _salvar(self):
        if self.secoes:
            try:
                self.dizer(f"Salvo em {n.relatorio_salvar(self.secoes)}")
            except OSError as e:
                self.dizer(f"Não consegui salvar: {e.strerror}")

    # ------------------------------------------------------------ teclado
    def _ajuda(self):
        g = Adw.PreferencesGroup(margin_start=18, margin_end=18, margin_bottom=18)
        for k, t in TECLAS:
            r = Adw.ActionRow(title=t, use_markup=False)
            r.add_suffix(rotulo(k, "fraco"))
            g.add(r)
        v = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=g, propagate_natural_height=True, hscrollbar_policy=Gtk.PolicyType.NEVER))
        v.add_top_bar(Adw.HeaderBar())
        Adw.Dialog(title="Atalhos", child=v, content_width=620).present(self)

    def _tecla(self, _c, val, _cod, est):
        if est & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.ALT_MASK | Gdk.ModifierType.SUPER_MASK) or self.get_visible_dialog():
            return False
        foco = self.get_focus()
        if isinstance(foco, (Gtk.Text, Gtk.Entry)):
            return False
        k = (Gdk.keyval_name(Gdk.keyval_to_lower(val)) or "")
        seta = {"j": 1, "k": -1}.get(k) or ({"Down": 1, "Up": -1}.get(k) if not isinstance(foco, (Gtk.Scale, Gtk.ListBoxRow)) else None)
        pag = {"a": "geral", "s": "programas", "d": "historico", "f": "hardware"}.get(k)
        if pag:
            self.ir(pag)
        elif seta and self.pag == "geral":
            ks = [p[0] for p in d.PECAS if p[0] in self._valores()]
            self.escolher(ks[(ks.index(self.sel) + seta) % len(ks)])
        elif seta and self.pag == "programas" and self.p_dados:
            nomes = [p.nome for p, _ in self.p_dados]
            i = nomes.index(self.escolhido) if self.escolhido in nomes else 0
            r = self.p_linhas[max(0, min(len(nomes) - 1, i + seta))]
            self.p_lista.select_row(r)
            r.grab_focus()
        elif seta and self.pag == "historico":
            self._andar(-seta)
        elif k == "z" and self.pag == "programas":
            self._pausar()
        elif k == "v" and self.pag == "programas":
            self._encerrar()
        elif k == "v" and self.pag == "hardware":
            self._salvar()
        elif k == "c":
            self._copiar() if self.pag == "hardware" else self.close()
        elif k == "x" and self.perfil:
            ks = [p[0] for p in n.PERFIS]
            self.perfis[ks[(ks.index(self.perfil) + 1) % 3]].set_active(True)
        elif k == "n":
            self.ir("programas")
            self.p_busca.grab_focus()
        elif k == "b" and self.pag == "programas":
            ks = list(self.p_cols)
            at = next((i for i, x in enumerate(ks) if self.p_cols[x].get_active()), -1)
            self.p_cols[ks[(at + 1) % len(ks)]].set_active(True)
        elif k == "b" and self.pag == "historico":
            ks = [p[0] for p in hi.PERIODOS]
            self.g_per[ks[(ks.index(self.periodo) + 1) % 4]].set_active(True)
        elif k == "m" and not hi.so_estrela():
            self.b_vesper.set_active(not self.b_vesper.get_active())
        elif k == "h":
            self._ajuda()
        else:
            return False
        return True


class App(Adw.Application):
    def __init__(self, pagina="geral"):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.pagina = pagina

    def do_startup(self):
        Adw.Application.do_startup(self)
        self.get_style_manager().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        p = Gtk.CssProvider()
        p.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        (self.get_active_window() or Janela(self, self.pagina)).present()


def abrir(pagina="geral"):
    return App(pagina).run([])
