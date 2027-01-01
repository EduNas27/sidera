"""Preferências, histórico (SQLite, um registro por minuto) e avisos."""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import time
from pathlib import Path

from .lingua import tr
from .nucleo import Medida, rodar

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sidera/constelacao.json"
BANCO = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "constelacao/historico.db"
PADRAO = {"calor": 85, "mem": 90, "bat": 15, "avisar": True, "vesper": True, "sistema": False}
LIMITES = [("calor", "Calor acima de", 60, 100, " °C"), ("mem", "Memória acima de", 50, 100, "%"), ("bat", "Bateria abaixo de", 5, 50, "%")]
PERIODOS = [("hora", "Última hora", 3600), ("dia", "Dia", 86400), ("semana", "Semana", 7 * 86400), ("mes", "Mês", 30 * 86400)]
DIAS = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"]
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
GUARDAR = 35 * 86400
SERVICO = "constelacao-registro.service"


def so_estrela() -> bool:
    """App Sidera, Mascote: a Vésper não aparece em lugar nenhum."""
    try:
        return json.loads((CONFIG.parent / "mascote.json").read_text()).get("modo") == "estrela"
    except (OSError, ValueError, AttributeError):
        return False


def remetente() -> str:
    return "Vésper" if config()["vesper"] else "Constelação"


def config() -> dict:
    try:
        d = json.loads(CONFIG.read_text())
    except (OSError, ValueError):
        d = {}
    c = {k: d[k] if type(d.get(k)) is type(v) else v for k, v in PADRAO.items()}
    return {**c, "vesper": False} if so_estrela() else c


def config_definir(**k) -> dict:
    c = {**config(), **k}
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG.with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(c, ensure_ascii=False, indent=1))
    tmp.replace(CONFIG)
    return c


class Historico:
    """A janela, o terminal e o serviço podem gravar ao mesmo tempo: o minuto é a chave, então ninguém duplica."""

    def __init__(self, caminho: Path | None = None):
        p = caminho or BANCO
        p.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(p, timeout=5, check_same_thread=False)
        self.db.executescript("""PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;
            CREATE TABLE IF NOT EXISTS amostras(minuto INTEGER PRIMARY KEY, cpu REAL, cpu_max REAL, temp REAL, mem REAL, bat REAL, carregando INT,
                                                rx REAL, tx REAL);
            CREATE TABLE IF NOT EXISTS avisos(quando INTEGER, tipo TEXT, valor REAL, programa TEXT);
            CREATE INDEX IF NOT EXISTS avisos_q ON avisos(quando);""")
        self._ac: list[Medida] = []
        self._min = 0

    def juntar(self, m: Medida):
        """Recebe cada leitura e grava uma linha quando o minuto vira."""
        mi = int(m.quando // 60)
        if self._ac and mi != self._min:
            self._gravar()
        self._min = mi
        self._ac.append(m)

    def _gravar(self):
        l, self._ac = self._ac, []
        med = lambda v: (sum(v) / len(v)) if (v := [x for x in v if x is not None]) else None  # noqa: E731
        u = l[-1]
        temps = [x.temp for x in l if x.temp is not None]
        try:
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO amostras VALUES(?,?,?,?,?,?,?,?,?)", (
                    self._min, med([x.cpu for x in l]), max(x.cpu for x in l), max(temps) if temps else None, med([x.mem_pct for x in l]),
                    u.bat, int(u.bat_estado == "Charging"), med([x.baixa for x in l]), med([x.envia for x in l])))
                if self._min % 60 == 0:
                    lim = time.time() - GUARDAR
                    self.db.execute("DELETE FROM amostras WHERE minuto<?", (lim // 60,))
                    self.db.execute("DELETE FROM avisos WHERE quando<?", (lim,))
        except sqlite3.OperationalError:
            pass                                    # banco ocupado: perde um minuto, não a janela

    def serie(self, ini: float, fim: float) -> list:
        return self.db.execute("SELECT minuto*60, cpu, temp, mem, bat, cpu_max, carregando FROM amostras WHERE minuto BETWEEN ? AND ? ORDER BY minuto",
                               (ini // 60, fim // 60)).fetchall()

    def avisos(self, ini: float, fim: float) -> list:
        return self.db.execute("SELECT quando, tipo, valor, programa FROM avisos WHERE quando BETWEEN ? AND ? ORDER BY quando", (ini, fim)).fetchall()

    def picos_hoje(self) -> dict:
        h = inicio_do_dia(time.time())
        t = self.db.execute("SELECT max(temp) FROM amostras WHERE minuto>=?", (h // 60,)).fetchone()[0]
        n = self.db.execute("SELECT count(*) FROM avisos WHERE quando>=? AND tipo='calor'", (h,)).fetchone()[0]
        return {"temp": t, "calor": n}

    def avisar_se_novo(self, tipo, valor, programa, intervalo=600) -> bool:
        """Grava o aviso; False se outro processo do Constelação já avisou há pouco."""
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                if self.db.execute("SELECT 1 FROM avisos WHERE tipo=? AND quando>?", (tipo, time.time() - intervalo)).fetchone():
                    return False
                self.db.execute("INSERT INTO avisos VALUES(?,?,?,?)", (int(time.time()), tipo, valor, programa))
            return True
        except sqlite3.OperationalError:
            return False

    def reincidente(self, programa) -> int:
        return self.db.execute("SELECT count(*) FROM avisos WHERE programa=? AND tipo IN('calor','mem') AND quando>?",
                               (programa, time.time() - 86400)).fetchone()[0]


def inicio_do_dia(t: float) -> float:
    l = time.localtime(t)
    return time.mktime((l.tm_year, l.tm_mon, l.tm_mday, 0, 0, 0, 0, 0, -1))


def janela(periodo: str, volta: int = 0) -> tuple[float, float]:
    """Começo e fim do período; volta = quantos períodos para trás."""
    agora = time.time()
    if periodo == "hora":
        return agora - 3600 * (volta + 1), agora - 3600 * volta
    dias = {"dia": 1, "semana": 7, "mes": 30}[periodo]
    l = time.localtime(agora)
    ini = time.mktime((l.tm_year, l.tm_mon, l.tm_mday - dias * (volta + 1) + 1, 0, 0, 0, 0, 0, -1))
    l = time.localtime(ini)
    return ini, time.mktime((l.tm_year, l.tm_mon, l.tm_mday + dias, 0, 0, 0, 0, 0, -1))


def periodo_titulo(periodo, a, b) -> str:
    x, y = time.localtime(a), time.localtime(b - 1)
    dia = lambda t: tr(f"{t.tm_mday} de {MESES[t.tm_mon - 1]}")  # noqa: E731
    if periodo == "hora":
        return f"Das {time.strftime('%Hh%M', x)} às {time.strftime('%Hh%M', y)}"
    return f"{tr(DIAS[x.tm_wday])}, {dia(x)}" if periodo == "dia" else f"{dia(x)} {tr('a', 'datas')} {dia(y)}"


class Vigia:
    """Compara as leituras com os limites. Só avisa se passar do limite por alguns segundos seguidos, e rearma com folga."""

    def __init__(self, hist: Historico):
        self.h, self.desde, self.armado = hist, {}, {"calor": True, "mem": True, "bat": True}

    def ver(self, m: Medida, c: dict, culpado: str | None = None) -> list:
        novos = []
        for tipo, valor, passou, folga in (
                ("calor", m.temp, m.temp is not None and m.temp >= c["calor"], m.temp is None or m.temp < c["calor"] - 5),
                ("mem", m.mem_pct, m.mem_pct >= c["mem"], m.mem_pct < c["mem"] - 4),
                ("bat", m.bat, m.bat is not None and m.descarregando and m.bat <= c["bat"], m.bat is None or not m.descarregando or m.bat > c["bat"] + 2)):
            if not passou:
                self.desde.pop(tipo, None)
                if folga:
                    self.armado[tipo] = True
                continue
            if self.armado[tipo] and m.quando - self.desde.setdefault(tipo, m.quando) >= (0 if tipo == "bat" else 8):
                self.armado[tipo] = False
                q = culpado if tipo != "bat" else None
                if self.h.avisar_se_novo(tipo, valor, q):
                    novos.append((tipo, valor, q))
        return novos


def aviso_txt(tipo, valor, programa) -> str:
    com = tr(f", com o {programa}") if programa else ""
    return {"calor": f"{valor:.0f} °C{com}", "mem": tr(f"Memória em {valor:.0f}%") + com, "bat": tr(f"Bateria em {valor:.0f}%")}[tipo]


def notificar(titulo: str, texto: str, urgente=False):
    if shutil.which("notify-send"):
        subprocess.Popen(["notify-send", "-a", "Constelação", "-i", "local.sidera.Constelacao", "-u", "critical" if urgente else "normal", tr(titulo), tr(texto)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- registro com a janela fechada (serviço do usuário)
def registro_ligado() -> bool:
    return rodar("systemctl", "--user", "is-enabled", SERVICO).strip() == "enabled"


def registro_definir(ligar: bool) -> tuple[bool, str]:
    u = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd/user" / SERVICO
    if ligar:
        raiz = Path(__file__).resolve().parent.parent
        u.parent.mkdir(parents=True, exist_ok=True)
        u.write_text(f"[Unit]\nDescription=Constelação: histórico e avisos\nPartOf=graphical-session.target\nAfter=graphical-session.target\n\n"
                     f"[Service]\nExecStart=/usr/bin/python3 \"{raiz}/constelacao.py\" registrar\nRestart=on-failure\nRestartSec=30\nNice=10\n\n"
                     f"[Install]\nWantedBy=graphical-session.target\n")
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
    r = subprocess.run(["systemctl", "--user", "enable" if ligar else "disable", "--now", SERVICO], capture_output=True, text=True)
    if r.returncode:
        return False, (r.stderr.strip() or "o systemd recusou").splitlines()[-1]
    if not ligar:
        u.unlink(missing_ok=True)
        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True)
    return True, "Registro com a janela fechada " + ("ligado." if ligar else "desligado.")


def registrar(passo=10):
    """O serviço: uma leitura a cada 10 s; só procura o culpado quando algo passa do limite."""
    from .nucleo import Leitor
    from .programas import Programas
    leitor, h = Leitor(), Historico()
    vigia, progs = Vigia(h), None
    while True:
        time.sleep(passo)
        m, c = leitor.ler(), config()
        h.juntar(m)
        culpado = None
        if m.temp and m.temp >= c["calor"] or m.mem_pct >= c["mem"]:
            if progs is None:
                progs = Programas()
                progs.ler(rede=False)
                time.sleep(2)
            progs.ler(rede=False)
            culpado = maior(progs.lista, "mem" if m.mem_pct >= c["mem"] else "cpu")
        else:
            progs = None
        for a in vigia.ver(m, c, culpado):
            if c["avisar"]:
                notificar(remetente(), aviso_txt(*a), a[0] == "bat")


def maior(lista, campo) -> str | None:
    l = [p for p in lista if not p.parte and p.nome not in ("Constelação",)]
    p = max(l, key=lambda p: getattr(p, campo), default=None)
    return p.nome if p and (campo == "mem" or p.cpu > 5) else None
