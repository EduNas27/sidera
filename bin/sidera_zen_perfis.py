"""Perfis do Zen (Pessoal, Trabalho, Leitura…): criar, renomear, apagar e trocar (app e TUI só chamam daqui).

Um perfil é um espaço do Zen com um contêiner só dele. Quem cria e apaga é o próprio Zen (sistema/zen/sidera.cfg): daqui saem
pedidos numerados em sidera-perfis.json, ao lado do autoconfig, e o Zen responde com a lista atual na pasta do perfil dele.
Com o Zen fechado o pedido espera a próxima abertura. A troca automática usa `zen --sidera perfil=<id>`, sem simular teclas.
"""
import datetime as dt
import json
import os
import re
import selectors
import subprocess
import sys
import time

import sidera_comum as sc
import sidera_papeis_vivo as spv
import sidera_zen as sz

CONF = sc.CFG / "sidera" / "zen-perfis.json"
PEDIDOS = sz.EXTENSAO / "sidera-perfis.json"
UNIDADE = "sidera-zen-perfis.service"
TROCAS = {"manual": "Só quando eu trocar", "horario": "Por horário", "area": "Pela área de trabalho"}
AREAS = 7
INICIAIS = (("Pessoal", "elegante", "blue"), ("Trabalho", "minimalista", "orange"), ("Leitura", "minimalista", "green"))


# ================================================================ configuração e estado
def conf() -> dict:
    """{"troca": manual|horario|area, "horario": [{"hora", "perfil"}], "areas": {"1": id}, "pedidos": n}; o que vier estranho é ignorado."""
    try:
        d = json.loads(CONF.read_text())
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    horas = d.get("horario") if isinstance(d.get("horario"), list) else []
    areas = d.get("areas") if isinstance(d.get("areas"), dict) else {}
    return {"troca": d.get("troca") if d.get("troca") in TROCAS else "manual",
            "horario": sorted(({"hora": h["hora"], "perfil": h["perfil"]} for h in horas if isinstance(h, dict) and _hora(h.get("hora")) and isinstance(h.get("perfil"), str)), key=lambda h: h["hora"]),
            "areas": {k: v for k, v in areas.items() if k in map(str, range(1, AREAS + 1)) and isinstance(v, str)},
            "pedidos": d["pedidos"] if isinstance(d.get("pedidos"), int) else 0}


def _hora(h) -> bool:
    return isinstance(h, str) and bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", h))


def _gravar(d: dict) -> None:
    sz._gravar(CONF, json.dumps(d, ensure_ascii=False, indent=1) + "\n")


def estado() -> dict:
    """O que o Zen contou por último: {"feito", "ativo", "perfis": [{"id", "nome", "conta"}], "falhas"}."""
    p = sz.perfil()
    try:
        return json.loads((p / "sidera-perfis.json").read_text()) if p else {}
    except (OSError, ValueError):
        return {}


def _fila() -> list[dict]:
    try:
        return json.loads(PEDIDOS.read_text())["pedidos"]
    except (OSError, ValueError, KeyError):
        return []


def pendentes() -> list[dict]:
    feito = estado().get("feito", 0)
    return [p for p in _fila() if p["n"] > feito]


def pronto() -> bool:
    """O autoconfig instalado já entende os comandos `--sidera`."""
    try:
        return "@sidera/comandos;1" in (sz.EXTENSAO / "sidera.cfg").read_text()
    except OSError:
        return False


# ================================================================ falar com o Zen
def _mandar(cmd: str) -> sc.Resultado:
    """Só para o Zen aberto: fechado, o comando o abriria."""
    return sc.run("flatpak", "run", sz.APP, "--sidera", cmd)


def _pedir(*novos: dict) -> sc.Resultado:
    if not pronto():
        return False, "Aplique antes a configuração do Zen (Navegador → Aplicar)."
    c, feito = conf(), estado().get("feito", 0)
    n = max(c["pedidos"], feito, *(p["n"] for p in _fila()), 0)
    novos = [{"n": n + i, **p} for i, p in enumerate(novos, 1)]
    c["pedidos"] = novos[-1]["n"]
    sz._gravar(PEDIDOS, json.dumps({"pedidos": [p for p in _fila() if p["n"] > feito] + novos}, ensure_ascii=False))
    _gravar(c)
    if not sz.rodando():
        return True, "Vale quando o Zen abrir."
    ok, out = _mandar("sincronizar")
    if not ok:
        return False, f"O Zen não respondeu: {out[-200:]}"
    for _ in range(50):
        e = estado()
        if e.get("feito", 0) >= c["pedidos"]:
            time.sleep(.3)                                    # a resposta sai logo depois da última ação
            minhas = [f["erro"] for f in estado().get("falhas", []) if f["n"] in {p["n"] for p in novos}]
            return (False, "; ".join(minhas)) if minhas else (True, "Pronto.")
        time.sleep(.2)
    return True, "O Zen aberto ainda é o de antes: vale quando ele reiniciar."


def _nome(nome: str) -> str:
    return " ".join(nome.split())[:40]


def criar(nome: str, estilo: str = "elegante", cor: str = "blue") -> sc.Resultado:
    nome = _nome(nome)
    if not nome:
        return False, "Falta o nome do perfil."
    if nome.lower() in {p["nome"].lower() for p in estado().get("perfis", [])} | {p["nome"].lower() for p in pendentes() if p["op"] == "criar"}:
        return False, f"Já existe um perfil “{nome}”."
    return _pedir({"op": "criar", "nome": nome, "estilo": estilo, "cor": cor})


def iniciar() -> sc.Resultado:
    """Os três perfis do começo. O espaço vazio de fábrica do Zen vira o primeiro. Pode repetir: só cria os que faltam."""
    tem = {p["nome"].lower() for p in estado().get("perfis", [])} | {p["nome"].lower() for p in pendentes() if p["op"] == "criar"}
    novos = [{"op": "criar", "nome": n, "estilo": e, "cor": c, "aproveitar": n == INICIAIS[0][0]} for n, e, c in INICIAIS if n.lower() not in tem]
    return _pedir(*novos) if novos else (True, "Os três perfis já existem.")


def renomear(pid: str, nome: str) -> sc.Resultado:
    nome = _nome(nome)
    return _pedir({"op": "renomear", "id": pid, "nome": nome}) if nome else (False, "Falta o nome do perfil.")


def apagar(pid: str) -> sc.Resultado:
    """Perde as abas e os logins do perfil: quem chama confirma antes."""
    if len(estado().get("perfis", [])) < 2:
        return False, "É o único perfil: crie outro antes."
    ok, msg = _pedir({"op": "apagar", "id": pid})
    if ok:
        c = conf()
        c["horario"] = [h for h in c["horario"] if h["perfil"] != pid]
        c["areas"] = {k: v for k, v in c["areas"].items() if v != pid}
        _gravar(c)
    return ok, msg


def achar(quem: str) -> str | None:
    return next((p["id"] for p in estado().get("perfis", []) if quem == p["id"] or quem.lower() == p["nome"].lower()), None)


def trocar(quem: str) -> sc.Resultado:
    pid = achar(quem)
    if not pid:
        return False, f"Não há um perfil “{quem}”."
    return _mandar(f"perfil={pid}") if sz.rodando() else (False, "O Zen está fechado.")


# ================================================================ troca automática
def mudar(**novos) -> sc.Resultado:
    """troca, horario ou areas. Guarda e liga o vigia só quando a troca não é manual."""
    c = conf()
    c.update({k: v for k, v in novos.items() if k in ("troca", "horario", "areas")})
    horas = [h["hora"] for h in c["horario"]]
    if not all(map(_hora, horas)) or len(set(horas)) < len(horas):
        return False, "Cada regra precisa de uma hora válida (HH:MM) e diferente das outras."
    if c["troca"] not in TROCAS:
        return False, "Forma de troca desconhecida."
    _gravar(c)
    if c["troca"] == "manual":
        ok, msg = spv.unidade(UNIDADE, None)
        return ok, "Regras guardadas." if ok else msg
    ok, msg = spv.unidade(UNIDADE, f"""[Unit]
Description=Sidera: troca automática de perfil do Zen
PartOf=graphical-session.target
After=graphical-session.target

[Service]
ExecStart={spv.programa("sidera_zen_perfis.py", "vigia")}
Restart=on-failure
RestartSec=5
Nice=10

[Install]
WantedBy=graphical-session.target
""")
    return ok, "Regras guardadas." if ok else msg


def _pela_hora(c: dict, agora: dt.datetime) -> str:
    """O perfil da última hora que passou; antes da primeira do dia vale a última do dia anterior."""
    if not c["horario"]:
        return ""
    passou = [h for h in c["horario"] if h["hora"] <= agora.strftime("%H:%M")]
    return (passou or c["horario"])[-1]["perfil"]


def _janelas() -> list[dict]:
    ok, out = sc.run("umbriel", "windows", "--json")
    try:
        return [j for j in json.loads(out) if j.get("app_id") == sz.APP] if ok else []
    except ValueError:
        return []


class Vigia:
    """Troca uma vez a cada mudança de área ou de hora; o que a pessoa trocar no Zen depois disso fica."""
    def __init__(self):
        self.antes, self.area, self.contas = None, "", ()

    def decidir(self) -> str:
        c = conf()
        if c["troca"] == "area":
            aqui = any(j["workspace"] == f"ws-{self.area}" for j in _janelas()) if self.area in c["areas"] else False
            chave, quer = ("area", self.area, aqui), c["areas"].get(self.area, "") if aqui else ""
        elif c["troca"] == "horario":
            quer = _pela_hora(c, dt.datetime.now())
            chave = ("horario", quer, bool(_janelas()))
            quer = quer if chave[2] else ""
        else:
            return ""
        mudou, self.antes = chave != self.antes, chave
        return quer if mudou else ""

    def agir(self) -> None:
        quer = achar(self.decidir())                          # a regra importada guarda o nome até o perfil existir
        if not quer:
            return
        for _ in range(20):                                   # a janela aparece antes de o Zen aceitar comandos
            _mandar(f"perfil={quer}")
            time.sleep(.5)
            if estado().get("ativo") == quer:
                return

    def linha(self, texto: str) -> bool:
        """Só interessa trocar de área ou abrir/fechar janela; título piscando não."""
        try:
            d = json.loads(texto)
        except ValueError:
            return False
        d = d.get("data") if isinstance(d, dict) else d
        ativa = next((str(a["index"]) for a in d or [] if a.get("focused")), self.area)
        contas = tuple(a.get("window_count") for a in d or [])
        mudou, self.area, self.contas = (ativa, contas) != (self.area, self.contas), ativa, contas
        return mudou

    def rodar(self) -> None:
        with subprocess.Popen(["umbriel", "subscribe", "workspaces"], stdout=subprocess.PIPE) as p, selectors.DefaultSelector() as s:
            s.register(p.stdout, selectors.EVENT_READ)
            resto = b""
            while p.poll() is None:
                espera = 61 - time.time() % 60 if conf()["troca"] == "horario" else None      # por área, dorme até haver evento
                agir = not s.select(espera)
                if not agir:
                    lido = os.read(p.stdout.fileno(), 1 << 16)
                    if not lido:
                        break
                    *linhas, resto = (resto + lido).split(b"\n")
                    agir = any([self.linha(x.decode()) for x in linhas])
                if agir:
                    self.agir()


if __name__ == "__main__":
    a = sys.argv[1:]
    cmds = {("iniciar", 0): iniciar, ("criar", 1): criar, ("renomear", 2): renomear, ("apagar", 1): apagar, ("trocar", 1): trocar, ("modo", 1): lambda m: mudar(troca=m),
            ("status", 0): lambda: (True, json.dumps({"conf": conf(), "zen": estado(), "pendentes": pendentes()}, ensure_ascii=False, indent=1))}
    if a == ["vigia"]:
        Vigia().rodar()
        sys.exit(1)                                           # o Umbriel saiu: o systemd decide se volta
    f = cmds.get((a[0], len(a) - 1)) if a else None
    if not f:
        sys.exit("uso: sidera_zen_perfis.py iniciar | criar NOME | renomear PERFIL NOVO | apagar PERFIL | trocar PERFIL | modo manual|horario|area | status")
    if a[0] in ("renomear", "apagar"):
        a[1] = achar(a[1]) or a[1]
    _ok, _msg = f(*a[1:])
    print(_msg)
    sys.exit(not _ok)
