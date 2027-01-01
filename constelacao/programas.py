"""Programas abertos: junta os processos em programas, com pausar, continuar e encerrar.

Memória = páginas só do programa (residente menos compartilhada), para não contar a mesma biblioteca várias vezes.
Rede = conexões TCP do seu usuário, lidas do `ss`; o que passa por UDP (QUIC, chamadas) não aparece ali.
"""
from __future__ import annotations

import os
import re
import signal
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .lingua import tr
from .nucleo import ler, rodar, tempo_txt

EU = os.getuid()
HZ, PAG = os.sysconf("SC_CLK_TCK"), os.sysconf("SC_PAGE_SIZE")
NOMES = {"umbriel": "Umbriel", "noctalia": "Noctalia", "claude": "Claude Code", "codex": "Codex", "kitty": "Kitty", "kitten": "Kitty",
         "sidera-app": "Sidera", "sidera_comum": "Sidera", "sidera-widgets": "Sidera", "sidera": "Sidera", "sidera-musica-tui": "Sidera Música", "ollama": "Ollama", "vesper": "Vésper", "sidera-vesper": "Vésper",
         "pipewire": "PipeWire", "pipewire-pulse": "PipeWire", "wireplumber": "PipeWire", "Xwayland": "Xwayland", "constelacao": "Constelação",
         "gnome-software": "Programas (GNOME)", "kdeconnectd": "KDE Connect", "soffice.bin": "LibreOffice", "oosplash": "LibreOffice"}
# encerrar ou pausar qualquer um destes derruba a sessão, o som ou as senhas
ESSENCIAIS = {"Umbriel": "compositor do sistema", "Noctalia": "barra e painéis", "PipeWire": "som do sistema", "systemd": "base do sistema",
              "Xwayland": "janelas X11", "dbus-broker": "base do sistema", "dbus-broker-launch": "base do sistema", "dbus-daemon": "base do sistema",
              "gnome-keyring-daemon": "chaveiro de senhas", "start-umbriel": "sessão do sistema", "(sd-pam)": "base do sistema",
              "xdg-desktop-portal": "ponte dos programas com o sistema", "Constelação": "este monitor"}
CASCAS = {"bash", "zsh", "sh", "fish", "dash"}
INTERPRETES = re.compile(r"^(python[\d.]*|node|perl|ruby|bash|sh|zsh|electron[\d]*|gjs(-console)?)$")
AJUDANTES = {"bwrap", "glycin-image-rs", "xdg-dbus-proxy", "wl-copy", "wl-paste", "catatonit", "timeout", "cat", "sleep", "p11-kit-server", "udevadm"}


@dataclass
class Programa:
    nome: str
    cpu: float = 0                        # % do computador inteiro
    mem: int = 0
    rede: float = 0
    pids: list = field(default_factory=list)      # [(pid, início)]: o início evita acertar um pid reaproveitado
    desde: float = 0
    pai: str | None = None
    parte: bool = False                   # parte do pai (páginas do navegador): já somado nele
    sistema: bool = False
    pausado: bool = False
    meu: bool = True
    sessao: bool = False                  # faz parte do login: encerrar derruba tudo

    @property
    def pode(self) -> bool:
        return self.meu and not self.sessao and self.nome not in ESSENCIAIS and not self.parte

    def detalhe(self) -> str:
        if self.parte:
            return tr(f"parte do {self.pai}")
        t = tr(f"aberto há {tempo_txt(max(0, time.time() - self.desde))}")
        if self.nome in ESSENCIAIS:
            return tr(ESSENCIAIS[self.nome]) + (tr(", melhor não encerrar") if self.nome != "Constelação" else f", {t}")
        if self.sessao:
            return "parte do seu login, melhor não encerrar"
        if not self.meu:
            return "serviço do sistema, só leitura"
        n = len(self.pids)
        return (tr("em pausa") + ", " if self.pausado else "") + (tr(f"rodando no {self.pai}") + ", " if self.pai else "") + t + (f", {n} " + tr("processos") if n > 1 else "")


def _nomes_desktop() -> dict:
    """executável e id do Flatpak → nome do lançador."""
    r = {}
    dados = [os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share"),
             *(os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"),
             "/var/lib/flatpak/exports/share", str(Path.home() / ".local/share/flatpak/exports/share")]
    for d in reversed(dados):
        for f in Path(d, "applications").glob("*.desktop"):
            t = (ler(f) or "").split("\n[Desktop Action")[0]
            g = lambda k: (re.search(rf"^{k}=(.*)$", t, re.M) or [None, ""])[1].strip()  # noqa: E731
            nome, cmd = g(r"Name\[pt_BR\]") or g("Name"), g("Exec")
            if not nome or not cmd or g("NoDisplay") == "true" or g("Terminal") == "true":
                continue
            r[f.stem] = nome
            exe = os.path.basename(cmd.split()[0].strip('"'))
            if not INTERPRETES.match(exe) and exe not in ("env", "flatpak", "gapplication", "gtk-launch"):
                r.setdefault(exe, nome)
    return r


class Programas:
    def __init__(self):
        self.lancadores = _nomes_desktop()
        self._ant: dict = {}
        self._quem: dict = {}
        self._t = 0.0
        self._ss: dict = {}
        self._ss_t = 0.0
        self._net: dict = {}
        self.nucleos = os.cpu_count() or 1
        self.lista: list[Programa] = []

    def _identidade(self, pid, comm):
        """(nome, é de serviço, é página de navegador). Fica guardado: só muda se o pid for outro."""
        cg = (ler(f"/proc/{pid}/cgroup") or "").rsplit(":", 1)[-1]
        try:
            exe = os.path.basename(os.readlink(f"/proc/{pid}/exe")).removesuffix(" (deleted)")
        except OSError:
            exe = ""
        arg = (ler(f"/proc/{pid}/cmdline") or "").split("\0")
        if "/session-" in cg:
            return NOMES.get(comm) or exe or comm, "sessao", False
        serv = "/app.slice/app-" not in cg and "/app.slice/kitty-" not in cg
        if (m := re.search(r"app-flatpak-(.+?)-\d+\.scope", cg)):
            i = m[1].replace("\\x2d", "-")
            return self.lancadores.get(i, i.split(".")[-1]), False, False
        nome = exe or comm
        if INTERPRETES.match(nome) and nome not in CASCAS:
            alvo = next((os.path.basename(a) for a in arg[1:] if a and not a.startswith("-") and "/" in a), "")
            modulo = arg[arg.index("-m") + 1] if "-m" in arg[:-1] else ""
            nome = modulo.split(".")[0] or alvo.removesuffix(".py") or comm
            if "sidera-vesper" in " ".join(arg[:4]) or "sidera-vesper" in cg:
                nome = "vesper"
        if comm == "claude" or "/claude/" in arg[0]:
            nome = "claude"
        pagina = comm.startswith(("Isolated Web", "Isolated Serv", "Web Content", "WebExtensions", "Privileged Cont")) or "--type=renderer" in arg
        if nome == "firefox-bin":
            nome = "firefox"
        return NOMES.get(nome) or self.lancadores.get(nome) or NOMES.get(comm) or nome, serv, pagina

    def _rede(self) -> dict:
        """bytes por segundo por pid, pela diferença entre duas leituras do ss."""
        agora = time.monotonic()
        if agora - self._ss_t < 1.8:
            return self._net
        atual, dono, pids = {}, {}, []
        chave = None
        for l in rodar("ss", "-tinpH").splitlines():
            if l and not l[0].isspace():
                p = l.split()
                chave, pids = (p[3], p[4]) if len(p) > 4 else None, re.findall(r"pid=(\d+)", l)
            elif chave and pids:
                b = sum(int(x) for x in re.findall(r"bytes_(?:sent|received):(\d+)", l))
                atual[chave], dono[chave] = b, int(pids[0])
        dt, r = agora - self._ss_t, defaultdict(float)
        if self._ss_t:
            for k, b in atual.items():
                r[dono[k]] += max(0, b - self._ss.get(k, 0 if dt < 10 else b)) / dt
        self._ss, self._ss_t, self._net = atual, agora, r
        return r

    def ler(self, rede=True) -> list[Programa]:
        agora = time.monotonic()
        dt = agora - self._t
        boot = time.time() - float(Path("/proc/uptime").read_text().split()[0])
        procs, novo = {}, {}
        for d in os.scandir("/proc"):
            if not d.name.isdigit():
                continue
            try:
                st = Path(d.path, "stat").read_text(errors="replace")
                mm = Path(d.path, "statm").read_text().split()
                uid = d.stat().st_uid
            except OSError:
                continue
            a, b = st.index("("), st.rindex(")")
            f = st[b + 2:].split()
            if mm[0] == "0":                              # thread do kernel ou zumbi
                continue
            pid, ini, uso = int(d.name), int(f[19]), int(f[11]) + int(f[12])
            comm = st[a + 1:b]
            quem = self._quem.get((pid, ini))
            if not quem or quem[3] != comm:               # o nome muda depois do exec
                quem = self._quem[(pid, ini)] = (*self._identidade(pid, comm), comm)
            novo[(pid, ini)] = uso
            antes = self._ant.get((pid, ini))
            cpu = 100 * (uso - antes) / HZ / dt / self.nucleos if antes is not None and dt > 0 else 0
            procs[pid] = dict(ini=ini, pai=int(f[1]), mem=max(0, int(mm[1]) - int(mm[2])) * PAG, cpu=cpu, uid=uid, quem=quem,
                              par=f[0] == "T")
        self._quem = {k: v for k, v in self._quem.items() if k in novo}
        self._ant, self._t = novo, agora
        net = self._rede() if rede else {}

        # ajudantes sem nome próprio contam no programa que os abriu
        def nome_de(pid, volta=0):
            p = procs[pid]
            n = p["quem"][0]
            if p["quem"][3] in AJUDANTES and p["pai"] in procs and p["pai"] > 2 and volta < 12 and procs[p["pai"]]["quem"][0] != "systemd":
                return nome_de(p["pai"], volta + 1)
            return n
        g: dict[str, Programa] = {}
        serv = defaultdict(lambda: True)
        for pid, p in procs.items():
            n = p["nome"] = nome_de(pid)
            q = g.setdefault(n, Programa(n, meu=False, pausado=True, desde=time.time()))
            q.cpu += p["cpu"]
            q.mem += p["mem"]
            q.rede += net.get(pid, 0)
            q.pids.append((pid, p["ini"]))
            q.desde = min(q.desde, boot + p["ini"] / HZ)
            q.pausado &= p["par"]
            q.meu |= p["uid"] == EU
            serv[n] &= bool(p["quem"][1]) or p["uid"] != EU
            q.sessao |= p["quem"][1] == "sessao"
            if p["quem"][2]:
                f = g.setdefault("Páginas da web · " + n, Programa("Páginas da web" if n == "Firefox" else f"Páginas do {n}", pai=n, parte=True,
                                                                  desde=time.time()))
                f.cpu, f.mem, f.rede = f.cpu + p["cpu"], f.mem + p["mem"], f.rede + net.get(pid, 0)
                f.pids.append((pid, p["ini"]))
        for n, q in g.items():
            if q.parte:
                q.pausado = g[q.pai].pausado
                continue
            q.sistema = serv[n] and n not in ("Umbriel", "Noctalia", "Vésper") or q.mem < 5 << 20 and q.nome not in CASCAS and q.cpu < 1
            # quem abriu: o primeiro programa diferente subindo na árvore
            x = procs[min(q.pids, key=lambda t: t[1])[0]]["pai"]        # vale quem abriu o processo mais antigo
            while x in procs and x > 2 and procs[x]["nome"] == n:
                x = procs[x]["pai"]
            pai = procs[x]["nome"] if x in procs else None
            q.pai = pai if pai in g and pai not in ("systemd", "Umbriel", "Noctalia", "start-umbriel") else None
        # cascas (zsh → claude → zsh…) podem apontar uma para a outra: corta o laço
        for q in g.values():
            visto, x = {q.nome}, q
            while x and x.pai:
                if x.pai in visto:
                    q.pai = None
                    break
                visto.add(x.pai)
                x = g.get(x.pai)
        self.lista = list(g.values())
        return self.lista

    def arvore(self, busca="", ordem="uso", sistema=False) -> list[tuple[Programa, int]]:
        """[(programa, nível)] pronta para mostrar, com os filhos logo abaixo de quem os abriu."""
        ch = {"uso": lambda p: -(p.cpu * 4 + p.mem / 2 ** 28), "cpu": lambda p: -p.cpu, "mem": lambda p: -p.mem,
              "rede": lambda p: (-p.rede, -p.mem), "nome": lambda p: p.nome.lower()}[ordem]
        l = [p for p in self.lista if (sistema or not p.sistema or p.pausado and p.meu) and busca.lower() in p.nome.lower()]
        nomes = {p.nome for p in l if not p.parte}
        filhos = defaultdict(list)
        for p in l:
            filhos[p.pai if p.pai in nomes else None].append(p)
        r = []

        def desce(pai, nivel):
            for p in sorted(filhos[pai], key=ch):
                r.append((p, nivel))
                if not p.parte:
                    desce(p.nome, nivel + 1)
        desce(None, 0)
        return r


def _ancestrais() -> set:
    r, p = set(), os.getpid()
    while p > 1:
        r.add(p)
        try:
            p = int(Path(f"/proc/{p}/stat").read_text().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError):
            break
    return r


def sinal(p: Programa, qual: str) -> tuple[bool, str]:
    """qual: pausar, continuar, encerrar, forcar. Só age no que é do usuário e não derruba a sessão."""
    if not p.pode:
        return False, f"{p.nome}: melhor não mexer nele por aqui."
    s = {"pausar": signal.SIGSTOP, "continuar": signal.SIGCONT, "encerrar": signal.SIGTERM, "forcar": signal.SIGKILL}[qual]
    meus = _ancestrais()
    if any(pid in meus for pid, _ in p.pids) and qual != "continuar":
        return False, f"O Constelação está rodando dentro do {p.nome}: isso fecharia ou travaria ele também."
    n = erro = 0
    for pid, ini in p.pids:
        try:
            fd = os.pidfd_open(pid)
        except OSError:
            continue
        try:
            st = Path(f"/proc/{pid}/stat").read_text(errors="replace")
            if int(st[st.rindex(")") + 2:].split()[19]) != ini or os.stat(f"/proc/{pid}").st_uid != EU:
                continue
            signal.pidfd_send_signal(fd, s)
            if qual == "encerrar":
                signal.pidfd_send_signal(fd, signal.SIGCONT)     # pausado não recebe o pedido de saída
            n += 1
        except (OSError, ValueError):
            erro += 1
        finally:
            os.close(fd)
    if not n:
        return False, f"{p.nome} já tinha fechado." if not erro else f"O sistema não deixou mexer no {p.nome}."
    return True, {"pausar": f"{p.nome} em pausa.", "continuar": f"{p.nome} voltou.", "encerrar": f"Pedi para o {p.nome} fechar.",
                  "forcar": f"{p.nome} encerrado à força."}[qual]


def vivo(p: Programa) -> bool:
    for pid, ini in p.pids:
        st = ler(f"/proc/{pid}/stat")
        if st and int(st[st.rindex(")") + 2:].split()[19]) == ini and st[st.rindex(")") + 2] != "Z":
            return True
    return False
