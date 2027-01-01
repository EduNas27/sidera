"""O Constelação no terminal: células, pontos braille e a Vésper pelo protocolo gráfico do Kitty."""
from __future__ import annotations

import base64
import io
import math
import os
import re
import select
import shutil
import signal
import sys
import termios
import threading
import time
import tty
import unicodedata
from collections import deque

from . import historico as hi, maquina, nucleo as n, vesper
from .lingua import tr
from .programas import Programas, sinal, vivo

A, L, T, D, B, V, G, O, C, R = "#7ea6ff", "#cfdcff", "#e6ecff", "#93a3d3", "#34447a", "#b69cff", "#ffdf9a", "#ffb08a", "#62d2de", "#ff4a5f"
FUNDO, APAGADO, NOITE, SELECAO = "#070b18", "#26335f", "#0a1026", "#24387a"
IC = dict(cpu=0xf4bc, temp=0xe350, bat=0xf0079, raio=0xf0241, mem=0xefc5, wifi=0xf05a9, disco=0xf02ca, fan=0xf0210, relogio=0xf0150, blue=0xf00af,
          usb=0xf0553, digital=0xf0237, cadeado=0xf033e, monitor=0xf0379, down=0xf01da, up=0xf0552, fedora=0xf30a, star=0xf0ae2, painel=0xf056e,
          camadas=0xf0328, pulso=0xf0430, hist=0xf02da, pacote=0xf03d3, fogo=0xf0238, lista=0xf003b, laptop=0xf0322, perfil=0xf04c5, sino=0xf009a,
          chip=0xf061a, video=0xf08ae, kernel=0xf0ec0, tune=0xf066a, pausa=0xf03e4, fechar=0xf0156)
GRANDES = {"0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111", "4": "101101111001001", "5": "111100111001111",
           "6": "111100111101111", "7": "111001001010010", "8": "111101111101111", "9": "111101111001111"}
TELAS = [("a", "geral", "Visão geral", "painel"), ("s", "programas", "Programas", "lista"), ("d", "historico", "Histórico", "hist"), ("f", "hardware", "Hardware", "laptop")]
ORDENS = [("uso", "uso"), ("cpu", "processador"), ("mem", "memória"), ("rede", "rede"), ("nome", "nome")]
AJUDA = [("a s d f", "trocar de tela"), ("j k  ou  ↑ ↓", "escolher; no Histórico, mudar o dia"), (",  .  ;", "responder à Vésper"), ("z", "pausar ou continuar o programa"),
         ("v", "encerrar o programa; no Hardware, salvar relatório"), ("x", "trocar o perfil de energia"), ("espaço", "abrir ou fechar o ramo"), ("n", "procurar programa"),
         ("b", "ordem dos programas; no Histórico, limites e avisos"), ("l", "serviços do sistema; no Histórico, o período"), ("m", "mostrar ou esconder a Vésper"),
         ("c", "sair; no Hardware, copiar tudo"), ("q", "sair de qualquer tela")]


def mistura(a, b, t):
    p, q = ([int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(p, q))


def limpo(s):
    """Nome de processo pode trazer qualquer coisa: nada de controle nem de acento solto chega ao terminal."""
    return "".join(ch if ch.isprintable() and not unicodedata.combining(ch) else "?" for ch in str(s))


def larga(ch):
    return unicodedata.east_asian_width(ch) in "WF"


def larg(s):
    """Colunas que o texto ocupa: as letras do chinês e do japonês valem duas."""
    return len(s) if s.isascii() else sum(2 if larga(ch) else 1 for ch in s)


def corta(s, w):
    s = limpo(tr(s))
    if larg(s) <= w:
        return s
    while s and larg(s) > max(0, w - 1):
        s = s[:-1]
    return s + "…"


class Quadro:
    def __init__(self, w, h, icones=True):
        self.w, self.h, self.icones = w, h, icones
        self.t = [[None] * w for _ in range(h)]          # (letra, cor, negrito)
        self.f = [[FUNDO] * w for _ in range(h)]
        self.p = {}                                       # pontos braille

    def poe(self, x, y, s, cor=T, neg=False):
        s = tr(s)
        if 0 <= y < self.h:
            i = x
            for ch in limpo(s):
                q = 2 if larga(ch) else 1
                if 0 <= i <= self.w - q and ch != " ":
                    self.t[y][i] = (ch, cor, neg)
                    if q == 2:
                        self.t[y][i + 1] = ("", cor, neg)     # a outra metade da letra larga
                i += q
        return x + larg(s)

    def dir(self, x, y, s, cor=T, neg=False):
        s = tr(s)
        self.poe(x - larg(s) + 1, y, s, cor, neg)

    def icone(self, x, y, nome, cor=A):
        if 0 <= y < self.h and 0 <= x < self.w:
            self.t[y][x] = (chr(IC[nome]) if self.icones else "•", cor, False)

    def pinta(self, x, y, w, h, cor):
        for j in range(max(0, y), min(self.h, y + h)):
            for i in range(max(0, x), min(self.w, x + w)):
                self.f[j][i] = cor

    def limpa(self, x, y, w, h):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.p.pop((i, j), None)
                if 0 <= j < self.h and 0 <= i < self.w:
                    self.t[j][i] = None

    def ponto(self, x, y, cor):
        x, y = round(x), round(y)
        if 0 <= x < self.w * 2 and 0 <= y < self.h * 4:
            k = (x >> 1, y >> 2)
            self.p[k] = (self.p.get(k, (0,))[0] | ((1, 2, 4, 64), (8, 16, 32, 128))[x & 1][y & 3], cor)

    def reta(self, x1, y1, x2, y2, cor):
        q = math.ceil(max(abs(x2 - x1), abs(y2 - y1))) or 1
        for i in range(q + 1):
            self.ponto(x1 + (x2 - x1) * i / q, y1 + (y2 - y1) * i / q, cor)

    def barra(self, x, y, w, pct, a="#4f7df0", b=V):
        q = max(1 if pct > 0 else 0, round(w * min(100, pct) / 100))
        for i in range(w):
            self.poe(x + i, y, "━" if i < q else "─", mistura(a, b, round(i / w * 6) / 6) if i < q else APAGADO)

    def area(self, x, y, w, h, vals, a, b):
        """vals: um número de 0 a 100 (ou None) por meia coluna, da esquerda para a direita."""
        for i, v in enumerate(vals[-w * 2:]):
            if v is None:
                continue
            for j in range(max(1, round(min(100, v) / 100 * h * 4))):
                yy = (y + h) * 4 - 1 - j
                self.ponto(x * 2 + i, yy, mistura(b, a, round(((yy >> 2) - y) / max(1, h - 1) * 6) / 6))

    def moldura(self, x, y, w, h, ic, titulo, extra="", cor=A):
        for i in range(1, w - 1):
            self.poe(x + i, y, "─", mistura(cor, B, round(min(1, i / w * 1.5) * 6) / 6))
            self.poe(x + i, y + h - 1, "─", APAGADO)
        for i in range(1, h - 1):
            self.poe(x, y + i, "│", mistura(cor, APAGADO, round(min(1, i / h * 1.6) * 4) / 4))
            self.poe(x + w - 1, y + i, "│", APAGADO)
        for i, j, ch, k in ((0, 0, "╭", cor), (w - 1, 0, "╮", B), (0, h - 1, "╰", APAGADO), (w - 1, h - 1, "╯", APAGADO)):
            self.poe(x + i, y + j, ch, k)
        titulo, extra = corta(titulo, w - 9), tr(extra)
        self.limpa(x + 2, y, larg(titulo) + 5, 1)
        self.icone(x + 3, y, ic, cor)
        self.poe(x + 6, y, titulo, L, True)
        if extra and larg(titulo) + larg(extra) + 12 < w:
            self.limpa(x + w - larg(extra) - 4, y, larg(extra) + 2, 1)
            self.dir(x + w - 4, y, extra)

    def linha(self, x, y, w, a, b, ic=None, cor=D):
        a, b = tr(a), tr(b)
        if ic:
            self.icone(x, y, ic, cor)
        x2 = x + (3 if ic else 0)
        self.poe(x2, y, corta(a, w - 3), D)
        self.dir(x + w - 1, y, corta(b, w - larg(a) - (4 if ic else 1)))

    def grande(self, x, y, s, a, b):
        for k, ch in enumerate(s):
            if ch not in GRANDES:
                self.poe(x + k * 4, y + 2, ch, b, True)
                continue
            m = GRANDES[ch] + "000"
            for j in range(3):
                for i in range(3):
                    u, l = m[j * 6 + i] == "1", m[j * 6 + 3 + i] == "1"
                    if u or l:
                        self.poe(x + k * 4 + i, y + j, "█" if u and l else "▀" if u else "▄", mistura(a, b, j / 2))

    def linhas(self):
        rgb = lambda h: f"{int(h[1:3], 16)};{int(h[3:5], 16)};{int(h[5:7], 16)}"  # noqa: E731
        r = []
        for y in range(self.h):
            s, ant = [], None
            for x in range(self.w):
                c = self.t[y][x]
                if not c and (p := self.p.get((x, y))):
                    c = (chr(0x2800 + p[0]), p[1], False)
                ch, cor, neg = c or (" ", None, False)
                if ch and larga(ch) and not (x + 1 < self.w and (self.t[y][x + 1] or " ")[0] == "") or ch == "" and not (x and larga((self.t[y][x - 1] or " ")[0] or " ")):
                    ch = " "                                  # letra larga cortada ao meio por outra coisa
                est = (cor or (ant[0] if ant else T), self.f[y][x], neg if c else (ant[2] if ant else False))
                if est != ant:
                    s.append(f"\x1b[{'1' if est[2] else '22'};38;2;{rgb(est[0])};48;2;{rgb(est[1])}m")
                    ant = est
                s.append(ch)
            r.append("".join(s))
        return r


class Terminal:
    def __init__(self, tela="geral"):
        amb = os.environ
        self.tela = tela
        self.grafico = not amb.get("TMUX") and ("kitty" in amb.get("TERM", "") or "KITTY_WINDOW_ID" in amb or amb.get("TERM_PROGRAM") in ("ghostty", "WezTerm"))
        self.icones = self.grafico
        self.conf = hi.config()
        self.leitor, self.progs, self.hist = n.Leitor(), Programas(), hi.Historico()
        self.vigia, self.humor = hi.Vigia(self.hist), vesper.Humor(self.hist)
        self.ultimas = deque(maxlen=240)
        self.m = self.leitor.ler()
        self.progs.ler()
        self.perfil = n.perfil_ler()
        self.h_ = {"cara": "calma", "fala": "Deixa eu olhar em volta…", "acoes": [], "assunto": ""}
        self.recado = None
        self.ordem, self.busca, self.digitando, self.fechados = "uso", "", False, set()
        self.escolhido, self.topo, self.lista = None, 0, []
        self.pergunta = None                              # (programa, "encerrar" | "forcar")
        self.conferir = None                              # (programa, quando)
        self.lembrete = 0
        self.periodo, self.volta, self.dados = "dia", 0, None
        self.limites, self.lim = False, 0
        self.registro = None
        self.secoes, self.rolar, self.lendo = [], 0, False
        self.ajuda, self.fim = False, False
        self.ant, self.img, self.toques = [], None, []

    # ------------------------------------------------------------ laço principal
    def rodar(self):
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            print(tr("O Constelação no terminal precisa de um terminal interativo."), file=sys.stderr)
            return 2
        fd = sys.stdin.fileno()
        velho = termios.tcgetattr(fd)
        r, w = os.pipe()
        os.set_blocking(w, False)
        self.pipe = w
        signal.signal(signal.SIGWINCH, lambda *_: self.acordar())
        for s in (signal.SIGTERM, signal.SIGHUP):
            signal.signal(s, lambda *_: (setattr(self, "fim", True), self.acordar()))
        try:
            tty.setraw(fd)
            self.sai("\x1b[?1049h\x1b[?25l\x1b[?1000h\x1b[?1006h\x1b[2J")
            prox, volta = 0.0, 0
            while not self.fim:
                if time.monotonic() >= prox:
                    prox = time.monotonic() + 1
                    volta += 1
                    self.medir(volta)
                self.desenhar()
                pronto = select.select([fd, r], [], [], max(0, prox - time.monotonic()))[0]
                if r in pronto:
                    os.read(r, 1024)
                if fd in pronto:
                    b = os.read(fd, 4096)
                    if not b:
                        break
                    self.entrada(b.decode(errors="ignore"))
        finally:
            self.sai(("\x1b_Ga=d,d=A,q=2\x1b\\" if self.grafico else "") + "\x1b[0m\x1b[?1006l\x1b[?1000l\x1b[?25h\x1b[?1049l")
            termios.tcsetattr(fd, termios.TCSADRAIN, velho)
        return 0

    def acordar(self):
        try:
            os.write(self.pipe, b"x")
        except (OSError, AttributeError):
            pass

    @staticmethod
    def sai(s):
        sys.stdout.write(s)
        sys.stdout.flush()

    def medir(self, volta):
        self.m = m = self.leitor.ler()
        self.ultimas.append(m)
        self.hist.juntar(m)
        if volta % 2 == 0:
            self.progs.ler(rede=self.tela in ("programas", "geral"))
        for a in self.vigia.ver(m, self.conf, hi.maior(self.progs.lista, "mem" if m.mem_pct >= self.conf["mem"] else "cpu")):
            self.dados = None
            if self.conf["avisar"]:
                hi.notificar(hi.remetente(), hi.aviso_txt(*a), a[0] == "bat")
        self.h_ = self.humor.ver(m, self.conf, self.progs.lista)
        if self.conferir and time.time() > self.conferir[1]:
            p, self.conferir = self.conferir[0], None
            if vivo(p):
                self.pergunta = (p, "forcar")
        if self.lembrete and time.time() > self.lembrete:
            self.lembrete = 0
            if m.descarregando:
                hi.notificar(hi.remetente(), f"Bateria em {m.bat:.0f}%. O carregador, lembra?", True)
        if self.tela == "historico" and (not self.dados or time.time() - self.dados[0] > 60):
            self.ler_historico()
        if self.tela == "hardware" and (not self.secoes or volta % 10 == 0):
            self.ler_hardware()

    def ler_historico(self):
        a, b = hi.janela(self.periodo, self.volta)
        self.dados = (time.time(), a, b, self.hist.serie(a, b), self.hist.avisos(a, b))
        if self.registro is None:
            self.registro = hi.registro_ligado()

    def ler_hardware(self):
        if self.lendo:
            return
        self.lendo = True
        picos = self.hist.picos_hoje()

        def faz():
            try:
                self.secoes = n.hardware(self.m, picos)
            finally:
                self.lendo = False
                self.acordar()
        threading.Thread(target=faz, daemon=True).start()

    def dizer(self, t, seg=6):
        self.recado = (t, time.time() + seg)

    # ------------------------------------------------------------ teclado e mouse
    def entrada(self, s):
        for m in re.finditer(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])|\x1b\[([ABCDHF])|\x1bO([AB])|\x1b\[[\d;]*[~a-zA-Z]|\x1b|[^\x1b]", s):
            if m[1]:
                self.mouse(int(m[1]), int(m[2]) - 1, int(m[3]) - 1, m[4] == "M")
            else:
                g = m[5] or m[6]
                self.tecla({"A": "k", "B": "j", "C": "dir", "D": "esq"}.get(g, "") if g else "esc" if m[0] == "\x1b" else m[0] if len(m[0]) == 1 else "", bool(g))

    def mouse(self, b, x, y, desce):
        if not desce:
            return
        if b in (64, 65):
            return self.andar(1 if b == 65 else -1)
        if b == 0:
            for (x1, y1, x2, y2), f in reversed(self.toques):
                if x1 <= x < x2 and y1 <= y < y2:
                    return f()

    def tecla(self, k, seta=False):
        if k == "\x03":
            self.fim = True
        elif self.ajuda:
            self.ajuda = False
        elif self.pergunta:
            p, q = self.pergunta
            acao = {"z": "pausar", "v": q, "\r": None, "c": None, "esc": None}.get(k, 0)
            if acao != 0:
                self.responder(acao if not (q == "forcar" and k == "z") else None)
        elif self.digitando:
            if k in ("\r", "esc") or seta:
                self.digitando = False
                if k == "esc":
                    self.busca = ""
            elif k in ("\x7f", "\x08"):
                self.busca = self.busca[:-1]
            elif len(k) == 1 and k.isprintable():
                self.busca += k
        elif self.limites and k in ("j", "k", ",", ".", "esq", "dir", "\r", " ", "esc", "b"):
            if k in ("j", "k"):
                self.lim = (self.lim + (1 if k == "j" else -1)) % 5
            elif k in ("esc", "b"):
                self.limites = False
            else:
                self.mudar_limite(-1 if k in (",", "esq") else 1)
        else:
            self.comando(k.lower() if len(k) == 1 else k)

    def comando(self, k):
        tela = next((t[1] for t in TELAS if t[0] == k), None)
        if tela:
            self.ir(tela)
        elif k == "q" or k == "c" and self.tela != "hardware":
            self.fim = True
        elif k in "jk" and k:
            self.andar(1 if k == "j" else -1)
        elif k in (",", ".", ";"):
            self.acao(",.;".index(k))
        elif k == "x" and self.perfil:
            ks = [p[0] for p in n.PERFIS]
            ok, t = n.perfil_definir(ks[(ks.index(self.perfil) + 1) % 3])
            self.perfil = n.perfil_ler()
            self.dizer(t)
        elif k == "m" and not hi.so_estrela():
            self.conf = hi.config_definir(vesper=not self.conf["vesper"])
        elif k == "h":
            self.ajuda = True
        elif k == "n":
            self.ir("programas")
            self.digitando = True
        elif k == "z" and self.tela in ("geral", "programas"):
            if p := self.atual():
                self.fazer(p, "continuar" if p.pausado else "pausar")
        elif k == "v" and self.tela in ("geral", "programas"):
            if p := self.atual():
                if p.pode:
                    self.pergunta = (p, "encerrar")
                else:
                    self.dizer(sinal(p, "encerrar")[1])
        elif k == " " and (p := self.atual()):
            self.fechados ^= {p.nome}
        elif k == "b":
            if self.tela == "historico":
                self.limites = True
            elif self.tela == "geral":
                self.ir("historico")
                self.limites = True
            elif self.tela == "programas":
                ks = [o[0] for o in ORDENS]
                self.ordem = ks[(ks.index(self.ordem) + 1) % len(ks)]
        elif k == "l" and self.tela == "historico":
            ks = [p[0] for p in hi.PERIODOS]
            self.periodo, self.volta = ks[(ks.index(self.periodo) + 1) % 4], 0
            self.ler_historico()
        elif k == "l":
            self.conf = hi.config_definir(sistema=not self.conf["sistema"])
        elif k == "v" and self.tela == "hardware" and self.secoes:
            try:
                self.dizer(f"Salvei em {n.relatorio_salvar(self.secoes)}")
            except OSError as e:
                self.dizer(f"Não consegui salvar: {e.strerror}")
        elif k == "c" and self.secoes:
            self.sai(f"\x1b]52;c;{base64.b64encode(n.relatorio(self.secoes).encode()).decode()}\x07")
            self.dizer("Relatório copiado.")

    def ir(self, tela):
        self.tela, self.limites = tela, False
        if tela == "historico":
            self.ler_historico()
        elif tela == "hardware":
            self.ler_hardware()

    def andar(self, q):
        if self.tela == "historico":
            self.volta = max(0, self.volta - q)
            self.ler_historico()
        elif self.tela == "hardware":
            self.rolar = max(0, self.rolar + q * 2)
        elif self.lista:
            nomes = [p.nome for p, _ in self.lista]
            i = nomes.index(self.escolhido) if self.escolhido in nomes else 0
            self.escolhido = nomes[max(0, min(len(nomes) - 1, i + q))]

    def atual(self):
        return next((p for p, _ in self.lista if p.nome == self.escolhido), None)

    def fazer(self, p, q):
        ok, t = sinal(p, q)
        self.dizer(t)
        if ok and q == "encerrar":
            self.conferir = (p, time.time() + 5)
        self.progs.ler()

    def responder(self, acao):
        p, self.pergunta = self.pergunta[0], None
        if acao:
            self.fazer(p, acao)

    def acao(self, i):
        if i >= len(self.h_["acoes"]) or self.recado and time.time() < self.recado[1]:
            return
        _, ac, alvo = self.h_["acoes"][i]
        if ac == "programas":
            self.escolhido = alvo.nome if alvo else self.escolhido
            return self.ir("programas")
        r = vesper.agir(ac, alvo, self.humor, self.h_["assunto"])
        if ac == "lembrar":
            self.lembrete = time.time() + 600
            r = True, "Combinado. Eu chamo em 10 minutos, se eu continuar aberta."
        self.perfil = n.perfil_ler()
        self.dizer(r[1])

    def mudar_limite(self, q):
        if self.lim < 3:
            k, _, a, b, _ = hi.LIMITES[self.lim]
            self.conf = hi.config_definir(**{k: max(a, min(b, self.conf[k] + q))})
        elif self.lim == 3:
            self.conf = hi.config_definir(avisar=not self.conf["avisar"])
        else:
            ok, t = hi.registro_definir(not self.registro)
            self.registro = hi.registro_ligado()
            self.dizer(t)

    # ------------------------------------------------------------ desenho
    def desenhar(self):
        w, h = shutil.get_terminal_size()
        q = self.montar(w, h)
        ls = q.linhas()
        if len(ls) != len(self.ant) or getattr(self, "_w", 0) != w:
            self.ant, self._w, self.img = [None] * len(ls), w, None
            self.sai("\x1b[0m\x1b[2J")
        s = "".join(f"\x1b[{i + 1};1H{l}" for i, l in enumerate(ls) if l != self.ant[i])
        self.ant = ls
        s = s + self.imagem()
        if s:
            self.sai("\x1b[?2026h" + s + "\x1b[?2026l")

    def montar(self, w, h) -> Quadro:
        self.q = q = Quadro(w, h, self.icones)
        self.toques, self.foto = [], None
        self.lista = []
        for p, nv in self.progs.arvore(self.busca, self.ordem, self.conf["sistema"]):
            x, some = p.pai, False
            while x:                                      # ramo fechado esconde os filhos
                some |= x in self.fechados
                x = next((y.pai for y in self.progs.lista if y.nome == x and not y.parte), None)
            if not some:
                self.lista.append((p, nv))
        if self.lista and self.escolhido not in [p.nome for p, _ in self.lista]:
            self.escolhido = self.lista[0][0].nome
        if w < 44 or h < 12:
            q.poe(0, 0, "Constelação", "#ffffff", True)
            for i, (a, b) in enumerate((("processador", n.pct(self.m.cpu)), ("temperatura", n.graus(self.m.temp)), ("memória", n.pct(self.m.mem_pct)), ("bateria", n.pct(self.m.bat)))):
                q.linha(0, i + 1, min(w, 30), a, b)
            return q
        self.barra_topo()
        lado = 40 if self.conf["vesper"] and w >= 110 and h >= 28 else 0
        getattr(self, "t_" + self.tela)(w - lado, h - 2)
        if lado:
            self.vesper(w - 39, 39, h)
        elif self.pergunta or self.recado and time.time() < self.recado[1]:
            self.caixa_meio()
        self.rodape()
        if self.ajuda:
            self.caixa_ajuda()
        return q

    def barra_topo(self):
        q, m = self.q, self.m
        q.pinta(0, 0, q.w, 1, "#101a3d")
        q.icone(1, 0, "star", "#ffffff")
        x = 4
        if q.w >= 92:
            x = q.poe(4, 0, "CONSTELAÇÃO", "#ffffff", True) + 3
        for k, id_, nome, ic in TELAS:
            on = id_ == self.tela
            nm = tr(nome) if q.w >= 70 else tr(nome)[:4]
            w = larg(nm) + 8
            if on:
                q.pinta(x, 0, w, 1, L)
            q.icone(x + 1, 0, ic, NOITE if on else A)
            q.poe(x + 4, 0, nm, NOITE if on else L, on)
            q.poe(x + 5 + larg(nm), 0, k, "#3a55a8" if on else A, True)
            self.toques.append(((x, 0, x + w, 1), lambda t=id_: self.ir(t)))
            x += w + 1
        d = q.w - 2
        for t, ic, cor in ((time.strftime("%H:%M"), None, "#ffffff"), (n.taxa_txt(m.baixa), "wifi", C), (n.pct(m.bat) if m.bat is not None else None, "bat", C),
                           (n.perfil_nome(self.perfil) if self.perfil else None, "perfil", A)):
            t = tr(t)
            if t is None or d - larg(t) - 4 < x:
                continue
            q.dir(d, 0, t, "#ffffff" if not ic else T, not ic)
            if ic:
                q.icone(d - larg(t) - 2, 0, ic, cor)
            d -= larg(t) + (5 if ic else 3)

    def rodape(self):
        q = self.q
        sair = ([("m", "esconder a Vésper" if self.conf["vesper"] else "mostrar a Vésper")] if q.w >= 110 and q.h >= 28 and not hi.so_estrela() else []) + [("h", "ajuda")]
        ks = {"geral": [("j k", "escolher"), ("z", "pausar"), ("v", "encerrar"), ("x", "perfil"), ("b", "avisos"), ("n", "procurar"), *sair, ("c", "sair")],
              "programas": [("j k", "escolher"), ("z", "pausar"), ("v", "encerrar"), ("espaço", "ramo"), ("b", "ordenar"), ("n", "procurar"), ("l", "serviços"), *sair, ("c", "sair")],
              "historico": [("j k", "mudar o dia"), ("l", "período"), ("b", "limites e avisos"), *sair, ("c", "sair")],
              "hardware": [("j k", "rolar"), ("v", "salvar relatório"), ("c", "copiar tudo"), *sair, ("q", "sair")]}[self.tela]
        if self.limites:
            ks = [("j k", "escolher"), (", .", "mudar"), ("b", "pronto")]
        if self.digitando:
            ks = [("enter", "ficar com o resultado"), ("esc", "limpar")]
        x = 1
        for k, t in ks:
            k, t = tr(k), tr(t)
            if x + larg(k) + larg(t) + 3 >= q.w:
                break
            q.pinta(x, q.h - 1, larg(k) + 2, 1, SELECAO)
            q.poe(x + 1, q.h - 1, k, "#ffffff", True)
            q.poe(x + larg(k) + 3, q.h - 1, t, D)
            x += larg(k) + larg(t) + 6

    def serie(self, f, teto=100):
        return [None if f(m) is None else 100 * f(m) / teto for m in self.ultimas]

    # -- visão geral
    def t_geral(self, w, h):
        q, m = self.q, self.m
        lin = len(m.linhas)
        cheio = w >= 118 and h >= 42
        col = 36 if w >= 100 else max(30, w // 2 - 1)
        duas = lin > (14 if cheio else max(4, h - 19))      # muitas linhas de execução: duas por fileira
        hc = min((lin + 1) // 2 if duas else lin, max(2, h - 17)) + 2
        q.moldura(0, 2, col, hc, "cpu", "Processador", n.pct(m.cpu))
        for i, u in enumerate(m.linhas):
            a, b = (i % 2, i // 2) if duas else (0, i)
            if b >= hc - 2:
                break
            lw = (col - 5) // 2 if duas else col - 5
            x = 3 + a * lw
            q.poe(x, 3 + b, f"T{i + 1}", D)
            q.barra(x + 4, 3 + b, lw - 10, u)
            q.dir(x + lw - 2, 3 + b, f"{u:.0f}%")
        y = 2 + hc
        q.moldura(0, y, col, 5, "temp", "Temperatura", n.graus(m.temp), O if m.temp and m.temp >= self.conf["calor"] else C)
        for i, (ic, nm, v) in enumerate((("cpu", "processador", m.temp), ("disco", "disco", m.disco_temp))):
            q.icone(3, y + 1 + i, ic, D)
            q.poe(6, y + 1 + i, nm, D)
            q.barra(18, y + 1 + i, col - 27, v or 0, C, O)
            q.dir(col - 4, y + 1 + i, n.graus(v))
        q.linha(3, y + 3, col - 6, "ventoinha", m.ventoinha_txt(), "fan")
        y += 5
        if m.bat is not None:
            q.moldura(0, y, col, 8 if cheio else 6, "bat", "Bateria", m.bat_txt(), V)
            q.grande(3, y + 1, n.pct(m.bat), "#a9c4ff", "#7a86f5")
            q.linha(17, y + 1, col - 20, "gasto", f"{n.num(m.bat_w)} W" if m.bat_w else "—", "raio", G)
            q.linha(17, y + 2, col - 20, "tensão", f"{n.num(m.bat_v)} V" if m.bat_v else "—", "tune")
            q.linha(17, y + 3, col - 20, "tomada", "sim" if m.tomada else "não", "pulso", C)
            q.barra(3, y + (6 if cheio else 4), col - 6, m.bat)
            y += 8 if cheio else 6
        medidores = [("mem", "Memória", f"{n.num(m.mem_usada / 1024 ** 3)} GB", V, "#5a43b8", "#cdbbff", self.serie(lambda k: k.mem_pct),
                      [("livre", n.bytes_txt(m.mem_total - m.mem_usada), None, D), ("zram", n.bytes_txt(m.swap_usada), None, D)]),
                     ("wifi", "Rede", m.rede_tipo, C, "#1c6a80", "#8ff0f5", self.serie(lambda k: k.baixa, max([65536] + [k.baixa or 0 for k in self.ultimas]) * 1.1),
                      [("baixando", n.taxa_txt(m.baixa), "down", C), ("enviando", n.taxa_txt(m.envia), "up", V)]),
                     ("disco", "Disco", f"{m.disco_pct:.0f}%", A, "#2c4fae", "#b8ceff",
                      self.serie(lambda k: (k.le or 0) + (k.grava or 0), max([65536] + [(k.le or 0) + (k.grava or 0) for k in self.ultimas]) * 1.1),
                      [("lendo", n.taxa_txt(m.le), "down", C), ("gravando", n.taxa_txt(m.grava), "up", V)])]
        if cheio:
            topo = max(31, y)
            meio = (w - 38) // 2 + 37
            self.notebook(meio)
            hb = h - topo + 1
            med = max(24, w // 6)
            lst = w - (2 if w < 150 else 3) * (med + 1)
            q.moldura(0, topo, lst, hb, "lista", "Programas", f"{sum(not p.parte for p, _ in self.lista)} abertos")
            self.tabela(3, topo + 1, lst - 6, hb - 2, False)
            for i, md in enumerate(medidores[:-1] if w < 150 else medidores):
                self.medidor(lst + 1 + i * (med + 1), topo, med, hb, md)
        else:
            x = col + 1
            lw = w - x
            hm = 7 if h >= 30 else 5
            if lw >= 60:
                cw = lw // 3
                for i, md in enumerate(medidores):
                    self.medidor(x + i * cw, 2, cw if i < 2 else lw - 2 * cw, hm, md)
                yl = 2 + hm
            else:
                for i, (ic, nm, ex, cor, *_r) in enumerate(medidores):
                    q.linha(x + 1, 2 + i, lw - 2, tr(nm).lower(), ex if ic == "mem" else n.taxa_txt(m.baixa) if ic == "wifi" else ex, ic, cor)
                yl = 5
            q.moldura(x, yl, lw, h - yl + 1, "lista", "Programas", f"{sum(not p.parte for p, _ in self.lista)} abertos")
            self.tabela(x + 3, yl + 1, lw - 6, h - yl - 1, False)

    def medidor(self, x, y, w, h, md):
        ic, nome, ex, cor, a, b, vals, ls = md
        self.q.moldura(x, y, w, h, ic, nome, ex, cor)
        if h > 5:
            self.q.area(x + 2, y + 1, w - 4, h - 4, vals, a, b)
        for i, (r, v, i2, c2) in enumerate(ls):
            self.q.linha(x + 3, y + h - 3 + i, w - 6, r, v, i2, c2)

    def notebook(self, cx):
        """O raio X da prévia. cx = coluna do centro."""
        q, m = self.q, self.m
        e = cx - 78
        for i in range(110):                                 # céu, sempre igual
            q.ponto((37 + (i * 37.7) % 83 + e) * 2, (1 + (i * 17.3) % 29) * 4, "#42538c" if i % 5 else "#9db4f0")
        q.limpa(47 + e, 2, 62, 15)
        q.pinta(47 + e, 2, 62, 15, "#1b2547")
        q.pinta(49 + e, 3, 58, 13, "#050916")
        q.icone(51 + e, 4, "cpu", A)
        q.poe(54 + e, 4, "Processador, por linha", L)
        q.dir(104 + e, 4, f"{n.num(m.ghz)} GHz" if m.ghz else "")
        q.dir(104 + e, 5, n.graus(m.temp), O if m.temp and m.temp >= self.conf["calor"] else C)
        q.dir(104 + e, 6, n.perfil_nome(self.perfil) if self.perfil else "", D)
        q.grande(51 + e, 6, n.pct(m.cpu), "#ffffff", "#8fb0ff")
        u = m.linhas
        passo = 98 / max(1, len(u) - 1)
        pts = [((52 + e) * 2 + 3 + i * passo, 57 - v * .17) for i, v in enumerate(u)]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            for x in range(round(x1), round(x2)):
                yy = y1 + (y2 - y1) * (x - x1) / (x2 - x1)
                for y in range(math.ceil(yy) + 2, 60, 2):
                    if (x + y) % 4 == 0:
                        q.ponto(x, y, "#2f4690")
        for a, b in zip(pts, pts[1:]):
            q.reta(*a, *b, A)
        for i, (x, y) in enumerate(pts):
            c, l = round(x / 2), int(y // 4)
            q.poe(c, l, "●", "#ffffff")
            if len(u) <= 16:
                t = f"{u[i]:.0f}"
                q.limpa(c - 1, l - 1, 3, 1)
                q.poe(c - (len(t) > 1), l - 1, t, L)
                q.poe(c, 15, str(i + 1), D)
        # base em raio X, com as peças onde ficam no aparelho (a mesma planta da janela)
        ctr, pl, info = cx * 2, maquina.planta(), maquina.pecas()
        meia = lambda y: 62 + 20 * (y - 70) / 46  # noqa: E731
        for y in range(17, 29):
            w = int(meia(y * 4 + 2)) - 1
            q.limpa((ctr - w) // 2, y, w, 1)
            q.pinta((ctr - w) // 2, y, w, 1, mistura("#121b3b", "#1e2a58", (y - 17) / 11))
        for a, b in (((-62, 70), (62, 70)), ((62, 70), (82, 116)), ((82, 116), (-82, 116)), ((-82, 116), (-62, 70)), ((-82, 118), (82, 118))):
            q.reta(ctr + a[0], a[1], ctr + b[0], b[1], "#8ea9ee" if a[1] != 118 else "#4a5fa3")

        def lugar(u, t):
            """(coluna, linha) com casas decimais, para um ponto da planta."""
            y = 71 + 44 * t
            return (ctr + u * (meia(y) - 3)) / 2, y / 4

        def peca(b, cor, alt=None, lin=None):
            (x1, y1), (x2, y2) = lugar(b[0], b[1]), lugar(b[2], b[3])
            x1 = min(x1, lugar(b[0], b[3])[0]) if b[0] > 0 else x1
            x, y = round(x1), lin or int(y1)
            w, h = max(3, round(x2 - x1)), alt or max(1, round(y2 - y1))
            q.limpa(x, y, w, h)
            q.pinta(x, y, w, h, cor)
            return x, y, w, h
        if m.bat is not None:
            x, y, w, h = peca(pl["bat"], "#0c1430", 5 if pl["real"] else 4)
            for j in range(round(w * max(0, min(100, m.bat)) / 100)):
                q.pinta(x + j, y, 1, h, "#c9683f" if m.descarregando and m.bat <= self.conf["bat"] else mistura("#3d62cc", "#7a70d8", j / w))
            q.icone(x + 2, y + h // 2, "bat", "#ffffff")
            q.poe(x + 5, y + h // 2, n.pct(m.bat), "#ffffff", True)
            t = corta(info["bat"][0], w - 13)
            q.poe(x + 11, y + h // 2, t, "#dbe6ff")
        quente = mistura("#5b86f5", "#ff6a4d", max(0, min(1, ((m.temp or 40) - 50) / max(1, self.conf["calor"] - 50))))
        u, t, *_ = pl["ventoinha"]
        fx, fy = (v * k for v, k in zip(lugar(u, t), (2, 4)))
        giro = time.time() * 1.3 if m.ventoinha else 0
        tubo = [tuple(v * k for v, k in zip(lugar(*p), (2, 4))) for p in pl["tubo"]]
        for a, b in zip(tubo, tubo[1:]):
            q.reta(*a, *b, quente)
            q.reta(a[0], a[1] + 1, b[0], b[1] + 1, quente)
        for i in range(90):
            a = i / 90 * math.tau
            q.ponto(fx + math.cos(a) * 12, fy + math.sin(a) * 8, L)
        for i in range(5):
            a = i / 5 * math.tau - 1.57 + giro
            for k in range(7, 20):
                k /= 2
                q.ponto(fx + math.cos(a + k * .07) * k, fy + math.sin(a + k * .07) * k * .68, A)
        x, y, w, h = peca((pl["cpu"][0] - .03, pl["cpu"][1], pl["gpu"][2] + .03, pl["cpu"][3]), "#2b3d80", 2, 18)
        nome = info["cpu"][0].split()
        q.poe(x + 1, y, corta(nome[0], w - 2), "#ffffff", True)
        q.poe(x + 1, y + 1, corta(nome[1] if len(nome) > 1 else "", w - 2), "#ffffff")
        for i, b in enumerate(pl["mem"]):
            p = info["pentes"][i] if i < len(info["pentes"]) else None
            if p or not (info["pentes"] or i):
                x, y, w, h = peca(b, "#17605c", 1)
                gb = f"{p['gb']} GB" if p else f"{m.mem_total / 1024 ** 3:.0f} GB"
                q.poe(x, y, corta((p["marca"].split() or ["RAM"])[0] if p else "RAM", w - len(gb) - 1), "#ffffff", True)
                q.dir(x + w - 1, y, gb, "#dbe6ff")
        x, y, w, h = peca(pl["rede"], "#1f7486", 1)
        w = max(w, 7)
        q.limpa(x, y, w, 1)
        q.pinta(x, y, w, 1, "#1f7486")
        q.poe(x, y, corta(info["rede"][0].split()[0], w), "#ffffff", True)
        x, y, w, h = peca(pl["disco"], "#5b46a8", 1)
        q.poe(x + 1, y, corta(" ".join(info["disco"]), w - 1), "#ffffff", True)
        if pl["real"]:
            q.dir(cx + 38, 27, pl["nome"], D)

    # -- programas
    def tabela(self, x, y, w, h, rede):
        q, l = self.q, self.lista
        cr, cm = x + w - 1, x + w - (12 if rede else 1)
        cc = cm - 10
        bx = x + 26
        bw = cc - 7 - bx
        q.poe(x + 3, y, "programa", D)
        q.dir(cc, y, "process." if bw < 4 else "processador", D)
        q.dir(cm, y, "memória", D)
        if rede:
            q.dir(cr, y, "rede", D)
        ver = h - 1
        i = next((i for i, (p, _) in enumerate(l) if p.nome == self.escolhido), 0)
        self.topo = max(0, min(max(self.topo, i - ver + 1), i, max(0, len(l) - ver)))
        for k, (p, nv) in enumerate(l[self.topo:self.topo + ver]):
            yy, on = y + 1 + k, p.nome == self.escolhido
            if on:
                q.pinta(x - 1, yy, w + 2, 1, SELECAO)
            nv = min(nv, 4)
            if nv:
                q.poe(x + nv * 2 - 1, yy, "╰─", "#5a6ca8")
            xx = x + nv * 2 + 1
            q.poe(xx, yy, "✦" if p.cpu >= 1 else "·", G if p.nome == "Vésper" else A)
            tem = p.nome in self.fechados and any(f.pai == p.nome for f in self.progs.lista)
            fim = (bx if bw >= 4 else cc - 6) - xx - 3
            q.poe(xx + 2, yy, corta(p.nome + (" ⏸" if p.pausado else " +" if tem else ""), fim), "#93a4d2" if p.pausado else "#ffffff" if on else L if nv else T, not nv)
            if bw >= 4:
                q.barra(bx, yy, bw, min(100, p.cpu * 4))
            q.dir(cc, yy, n.uso_txt(p.cpu))
            q.dir(cm, yy, n.bytes_txt(p.mem))
            if rede:
                q.dir(cr, yy, n.taxa_txt(p.rede), "#7182b5" if p.rede < 512 else C)
            self.toques.append(((x - 1, yy, x + w + 1, yy + 1), lambda nm=p.nome: setattr(self, "escolhido", nm)))
        if not l:
            q.poe(x + 3, y + 2, "Nenhum programa com esse nome." if self.busca else "Procurando…", D)

    def t_programas(self, w, h):
        q = self.q
        det = 9 if h >= 26 else 0
        hl = h - 1 - det
        ex = tr("por " + dict(ORDENS)[self.ordem])
        q.moldura(0, 2, w, hl, "lista", f"{tr('Programas')}: {tr('procurar')} “{self.busca}{'▏' if self.digitando else ''}”" if self.digitando or self.busca else "Programas",
                  f"{sum(not p.parte for p, _ in self.lista)}, {ex}" + (tr(", com serviços") if self.conf["sistema"] else ""))
        self.tabela(3, 3, w - 6, hl - 2, w >= 72)
        p = self.atual()
        if not det or not p:
            return
        y, meio = 2 + hl, w // 2 if w >= 90 else w
        q.moldura(0, y, meio, det, "pulso", p.nome, "em pausa" if p.pausado else "")
        q.poe(3, y + 2, corta(p.detalhe(), meio - 6), T)
        for i, (ic, a, b, c) in enumerate((("cpu", "processador", n.uso_txt(p.cpu), A), ("mem", "memória", n.bytes_txt(p.mem), V), ("wifi", "rede (TCP)", n.taxa_txt(p.rede), C),
                                           ("lista", "processos", str(len(p.pids)), D))):
            q.linha(3, y + 4 + i, meio - 6, a, b, ic, c)
        if meio < w:
            q.moldura(meio + 1, y, w - meio - 1, det, "mem", "Quem ocupa mais memória", "", V)
            g = sorted((x for x, _ in self.lista if not x.parte), key=lambda x: -x.mem)[:det - 4]
            for i, x in enumerate(g):
                lw = w - meio - 7
                q.poe(meio + 4, y + 2 + i, corta(x.nome, 16), T)
                q.barra(meio + 21, y + 2 + i, max(1, lw - 28), 100 * x.mem / max(1, g[0].mem), "#5a43b8", "#cdbbff")
                q.dir(meio + 3 + lw, y + 2 + i, n.bytes_txt(x.mem))

    # -- histórico
    def t_historico(self, w, h):
        q = self.q
        if not self.dados:
            self.ler_historico()
        _, a, b, s, av = self.dados
        pe = 9 if not self.conf["vesper"] or w == q.w else 0          # sem a Vésper, os limites ficam embaixo
        q.poe(2, 1, hi.periodo_titulo(self.periodo, a, b), "#ffffff", True)
        x = w - 2
        for k, t, _ in reversed(hi.PERIODOS):
            on, t = k == self.periodo, tr(t)
            q.dir(x, 1, t, "#ffffff" if on else D, on)
            self.toques.append(((x - larg(t), 1, x + 1, 2), lambda k=k: (setattr(self, "periodo", k), setattr(self, "volta", 0), self.ler_historico())))
            x -= larg(t) + 3
        util = h - 2 - pe
        alt = max(3, util // 4)
        lw = w - 6
        faixa = (b - a) / (lw * 2)
        for i, (ic, nome, col, cor, k1, k2) in enumerate((("cpu", "Processador", 1, A, "#2c4fae", "#b8ceff"), ("temp", "Temperatura", 2, O, "#1c6a80", "#ffb08a"),
                                                          ("mem", "Memória", 3, V, "#5a43b8", "#cdbbff"), ("bat", "Bateria", 4, C, "#1c6a80", "#8ff0f5"))):
            y = 2 + i * alt
            vals = [r[5 if col == 1 else col] for r in s if r[5 if col == 1 else col] is not None]
            res = "sem registro" if not vals else f"de {min(vals):.0f} a {max(vals):.0f} °C" if col == 2 else f"pico de {max(vals):.0f}%" if col != 4 else f"de {min(vals):.0f}% a {max(vals):.0f}%"
            q.moldura(0, y, w, alt, ic, nome, res, cor)
            soma = [[0, 0] for _ in range(lw * 2)]
            for r in s:
                c = int((r[0] - a) / faixa)
                if r[col] is not None and 0 <= c < lw * 2:
                    for d in range(max(1, math.ceil(60 / faixa))):    # período curto: cada minuto ocupa mais de um ponto
                        if c + d < lw * 2:
                            soma[c + d][0] += r[col]
                            soma[c + d][1] += 1
            q.area(3, y + 1, lw, alt - 2, [t / k if k else None for t, k in soma], k1, k2)
            ocup = []
            for quando, tipo, v, prog in av:
                if {"calor": 2, "mem": 3, "bat": 4}[tipo] == col and alt > 3:
                    t = tr(hi.aviso_txt(tipo, v, prog)) + time.strftime(", %Hh%M", time.localtime(quando))
                    x = min(3 + int((quando - a) / faixa / 2), w - larg(t) - 5)
                    if all(abs(x - z) > larg(t) + 5 for z in ocup):
                        ocup.append(x)
                        q.limpa(x - 1, y + 1, larg(t) + 5, 1)
                        q.icone(x, y + 1, "fogo" if tipo == "calor" else "sino", O if tipo == "calor" else G)
                        q.poe(x + 3, y + 1, t, O if tipo == "calor" else G)
        yh = 2 + 4 * alt
        cor = 8 if w >= 70 else 4
        for i in range(cor + 1):
            t = time.localtime(a + (b - a) * i / cor - (1 if i == cor and self.periodo != "hora" else 0))
            r = "24h" if self.periodo == "dia" and i == cor else time.strftime({"hora": "%Hh%M", "dia": "%-Hh"}.get(self.periodo, "%-d/%-m"), t)
            q.poe(min(3 + round(i / cor * lw), w - len(r) - 1), yh, r, D)
        if len(s) < 3:
            t = "Ainda não há o que mostrar deste período." if self.volta else "Estou começando a anotar agora."
            t = tr(t)
            q.poe((w - larg(t)) // 2, 2 + alt + alt // 2, t, T)
        if pe:
            self.caixa_limites(0, h - 8 + 1, w)

    def caixa_limites(self, x, y, w):
        q = self.q
        q.moldura(x, y, w, 8, "sino", "Quando avisar", "mudando" if self.limites else "", G)
        ls = [(ic, tr(nm).lower(), f"{self.conf[k]}{un}", 100 * (self.conf[k] - a) / (b - a), c) for (k, nm, a, b, un), ic, c in zip(hi.LIMITES, ("fogo", "mem", "bat"), (O, V, C))]
        ls += [("sino", "avisar pelo Noctalia", "sim" if self.conf["avisar"] else "não", None, G), ("hist", "anotar com ele fechado", "sim" if self.registro else "não", None, A)]
        for i, (ic, a, b, v, c) in enumerate(ls):
            yy = y + 1 + i
            if self.limites and i == self.lim:
                q.pinta(x + 1, yy, w - 2, 1, SELECAO)
            q.linha(x + 3, yy, w - 6, a, b, ic, c)
            if v is not None and w > 60:
                q.barra(x + 26, yy, w - 38, v)
            self.toques.append(((x, yy, x + w, yy + 1), lambda i=i: (setattr(self, "limites", True), setattr(self, "lim", i))))

    # -- hardware
    ICH = {"Sistema": ("fedora", A), "Processador": ("cpu", A), "Memória": ("mem", V), "Bateria": ("bat", C), "Disco": ("disco", A), "Vídeo, rede e aparelhos": ("monitor", O)}

    def t_hardware(self, w, h):
        q = self.q
        if not self.secoes:
            q.poe(3, 4, "Olhando as peças…", D)
            return
        cols = 2 if w >= 84 else 1
        cw = w // cols
        ys, blocos = [0] * cols, []
        for i, (t, l) in enumerate(self.secoes):
            c = ys.index(min(ys))
            blocos.append((c, ys[c], t, l))
            ys[c] += len(l) + 4 if max(ys) + 4 < h * 1.2 else len(l) + 3
        util = h - 1
        self.rolar = max(0, min(self.rolar, max(ys) - util))
        # desenha num quadro alto e copia só a parte visível
        alto = Quadro(w, max(max(ys), util), self.icones)
        for c, y, t, l in blocos:
            ic, cor = self.ICH.get(t, ("chip", A))
            alto.moldura(c * cw, y, cw - 1, len(l) + 3, ic, t, "", cor)
            for j, (a, b) in enumerate(l):
                alto.linha(c * cw + 3, y + 1 + j, cw - 7, tr(a).lower() if a not in ("USB", "Wi-Fi", "Bluetooth") else a, b)
        for y in range(util):
            q.t[2 + y][:w] = alto.t[y + self.rolar]
        if max(ys) > util:
            q.dir(w - 2, 1, f"{n.aparelho()}  ·  j k rolam", D)
        else:
            q.dir(w - 2, 1, n.aparelho(), D)

    # -- Vésper
    def vesper(self, x, w, h):
        q = self.q
        ac, cara = [], self.h_["cara"]
        if self.pergunta:
            p, k = self.pergunta
            cara = "preocupada"
            fala = f"Encerrar o {p.nome}? O que não foi salvo pode se perder. Eu só pausaria." if k == "encerrar" else f"O {p.nome} ainda não fechou. Forçar fecha na hora, sem salvar nada."
            ac = ([("z", "só pausar", lambda: self.responder("pausar"))] if k == "encerrar" else []) + [
                ("v", "encerrar" if k == "encerrar" else "forçar", lambda: self.responder(k)), ("c", "cancelar", lambda: self.responder(None))]
        elif self.recado and time.time() < self.recado[1]:
            fala = self.recado[0]
        else:
            fala = self.h_["fala"]
            ac = [(",.;"[i], tr(t[0].upper() + t[1:]), lambda i=i: self.acao(i)) for i, (t, *_ ) in enumerate(self.h_["acoes"])]
        ls = quebra(fala, w - 6)
        hf = len(ls) + 3 + (len(ac) + 1 if ac else 0)
        lim = 8 if self.tela == "historico" else 0
        y = h - 2 - lim - hf
        if lim:
            self.caixa_limites(x, h - 2 - lim + 1, w)
        self.foto = (cara, x, 1, w, y - 1)
        q.pinta(x, y, w, hf, "#0f1938")
        bd = "#a98f55"
        q.poe(x, y, "╭" + "─" * (w - 2) + "╮", bd)
        for j in range(1, hf - 1):
            q.poe(x, y + j, "│", bd)
            q.poe(x + w - 1, y + j, "│", bd)
        q.poe(x, y + hf - 1, "╰" + "─" * (w - 2) + "╯", bd)
        q.limpa(x + 2, y, 11, 1)
        q.icone(x + 3, y, "star", G)
        q.poe(x + 6, y, "Vésper", G, True)
        for i, l in enumerate(ls):
            q.poe(x + 3, y + 1 + i, l)
        for i, (k, t, f) in enumerate(ac):
            yy = y + len(ls) + 2 + i
            if i == 0:
                q.pinta(x + 2, yy, w - 4, 1, L)
            q.poe(x + 4, yy, corta(t, w - 10), NOITE if i == 0 else T, i == 0)
            q.poe(x + w - 5, yy, k, "#3a55a8" if i == 0 else A, True)
            self.toques.append(((x, yy, x + w, yy + 1), f))

    def imagem(self) -> str:
        """Manda a Vésper só quando a cara, o lugar ou o tamanho mudam."""
        alvo = self.foto if self.grafico and self.foto and self.foto[4] >= 8 and not self.ajuda else None
        if alvo == self.img:
            return ""
        self.img = alvo
        s = "\x1b_Ga=d,d=I,i=77,q=2\x1b\\"
        if not alvo:
            return s
        from PIL import Image, ImageChops
        cara, x, y, w, h = alvo
        try:
            import fcntl
            import struct
            lin, col, px, py = struct.unpack("HHHH", fcntl.ioctl(1, termios.TIOCGWINSZ, b"\0" * 8))
            cw, ch = (px / col, py / lin) if px and py else (9, 20)
        except OSError:
            cw, ch = 9, 20
        pw, ph = round(w * cw), round(h * ch)
        im = Image.open(vesper.ARTE / f"{cara}.webp").convert("RGBA")
        k = max(pw / im.width, min(pw * 1.25 / im.width, ph / im.height))
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        if im.height < ph:                                   # sobra altura: encosta a Vésper na fala
            lin_ = max(1, math.ceil(im.height / ch))
            y, h, ph = y + h - lin_, lin_, round(lin_ * ch)
        fim = min(ph, im.height)
        im = im.crop(((im.width - pw) // 2, 0, (im.width - pw) // 2 + pw, ph))      # o que passar embaixo some no degradê
        m = Image.new("L", (1, ph), 255)
        ini = int(fim * .82)
        for j in range(ini, ph):
            m.putpixel((0, j), max(0, round(255 * (1 - (j - ini) / (fim - ini)))))
        im.putalpha(ImageChops.multiply(im.getchannel("A"), m.resize((pw, ph))))
        b = io.BytesIO()
        im.save(b, "PNG", compress_level=3)
        d = base64.b64encode(b.getvalue()).decode()
        ps = [d[i:i + 4096] for i in range(0, len(d), 4096)]
        s += f"\x1b[{y + 1};{x + 1}H"
        for i, p in enumerate(ps):
            s += f"\x1b_G{f'a=T,f=100,i=77,q=2,C=1,z=-1,c={w},r={h},' if i == 0 else ''}m={int(i < len(ps) - 1)};{p}\x1b\\"
        return s

    def caixa_meio(self):
        q, w = self.q, min(60, self.q.w - 4)
        if self.pergunta:
            p, k = self.pergunta
            ls = quebra(f"Encerrar o {p.nome}? O que não foi salvo pode se perder." if k == "encerrar" else f"O {p.nome} ainda não fechou. Forçar fecha na hora, sem salvar.", w - 6)
            ls += ["", "z só pausar   v encerrar   c cancelar" if k == "encerrar" else "v forçar   c cancelar"]
        else:
            ls = quebra(self.recado[0], w - 6)
        self.caixa(w, ls, "Vésper")

    def caixa(self, w, ls, titulo):
        q, h = self.q, len(ls) + 2
        x, y = (q.w - w) // 2, max(1, (q.h - h) // 2)
        q.limpa(x, y, w, h)
        q.pinta(x, y, w, h, "#0f1938")
        q.moldura(x, y, w, h, "star", titulo, "", G)
        for i, l in enumerate(ls[:q.h - 4]):
            q.poe(x + 3, y + 1 + i, l)

    def caixa_ajuda(self):
        self.caixa(min(74, self.q.w - 2), [tr(k) + " " * (14 - larg(tr(k))) + tr(t) for k, t in AJUDA] + ["", "Qualquer tecla fecha."], "Ajuda")


_PEDACOS = re.compile(r"\s+|[\u2e80-\u9fff\uf900-\ufaff\uff00-\uff60]|[^\s\u2e80-\u9fff\uf900-\ufaff\uff00-\uff60]+")


def quebra(t, w):
    """Linhas de até w colunas. Chinês e japonês não têm espaço: quebram entre as letras, sem pontuação no começo da linha."""
    r, l, esp = [], "", ""
    for p in _PEDACOS.findall(limpo(tr(t))):
        if p.isspace():
            esp = " "
            continue
        if l and larg(l + esp + p) > w and p not in "，。！？：；、）」』ー”":
            r.append(l)
            l, esp = "", ""
        l, esp = l + (esp if l else "") + p, ""
        while larg(l) > w + 2:                             # caminho de arquivo sem espaço
            r.append(l[:w])
            l = l[w:]
    return r + ([l] if l else [])



def abrir(tela="geral"):
    return Terminal(tela).rodar()
