#!/usr/bin/env python3
"""sidera_som — o equalizador do sistema: dez faixas no PipeWire, sem programa extra.

Ligado, um filtro do próprio PipeWire (module-filter-chain) entra entre os programas e a saída em uso. O WirePlumber o trata como
"filtro esperto": ele segue a saída padrão quando se troca de alto-falante para fone ou Bluetooth, e o volume continua sendo o da
saída. Desligado, o filtro não existe e o som passa direto.

  sidera_som.py status | ligar | desligar | usar AJUSTE | faixa FREQUENCIA dB | salvar NOME | apagar NOME | acordada sim|nao
"""
from __future__ import annotations

import cmath
import fcntl
import json
import math
import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import sidera_comum as sc

FAIXAS = (32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
LIMITE = 12.0
Q = 1.41                                                    # uma oitava por faixa
PRONTOS = {
    "plano": ("Plano", [0.0] * 10),
    "graves": ("Graves", [5, 6.5, 4.5, 2, 0, -1, 0, 1.5, 3, 2.5]),
    "vocal": ("Vocal", [-3, -3, -2, 0, 2, 4, 4, 3, 1, 0]),
    "rock": ("Rock", [5, 4, 3, 1, -1, -1, 1, 3, 4, 4.5]),
    "noite": ("Noite", [-6, -5, -3, -1, 0, 1, 1.5, 0, -2, -4]),
    "meu": ("Meu ajuste", [0.0] * 10),                      # o que a pessoa fizer nas faixas
}
CONF = sc.CFG / "sidera" / "equalizador.json"
PW_CONF = sc.CFG / "sidera" / "equalizador-pipewire.conf"
UNIDADE = "sidera-equalizador.service"
NO = "sidera_equalizador"
WP_CONF = sc.CFG / "wireplumber" / "wireplumber.conf.d" / "60-sidera-som.conf"
DIRETO = os.environ.get("SIDERA_SOM_DIRETO") == "1"         # teste: sem systemd, no PipeWire do próprio teste


def nome_faixa(f: int) -> str:
    return f"{f // 1000}k" if f >= 1000 else str(f)


# ================================================================ estado
def estado() -> dict:
    try:
        d = json.loads(CONF.read_text())
    except (OSError, ValueError):
        d = {}
    meus = {n: _limpar(v) for n, v in d.get("meus", {}).items() if isinstance(v, list)} if isinstance(d.get("meus"), dict) else {}
    aj = d.get("ajuste", "plano")
    return {"ligado": d.get("ligado") is True, "ajuste": aj if aj in PRONTOS or aj in meus else "plano", "meu": _limpar(d.get("meu", [])), "meus": meus}


def _limpar(v) -> list[float]:
    try:
        r = [max(-LIMITE, min(LIMITE, round(float(x), 1))) for x in v][:10]
    except (TypeError, ValueError):
        r = []
    return [0.0 if x != x else x for x in r] + [0.0] * (10 - len(r))


def ganhos(d: dict | None = None) -> list[float]:
    d = d or estado()
    return list(d["meus"].get(d["ajuste"]) or (d["meu"] if d["ajuste"] == "meu" else [float(x) for x in PRONTOS[d["ajuste"]][1]]))


def ajustes() -> list[tuple[str, str]]:
    return [(k, n) for k, (n, _) in PRONTOS.items()] + [(n, n) for n in estado()["meus"]]


@contextmanager
def _trava():
    CONF.parent.mkdir(parents=True, exist_ok=True)
    with open(CONF.parent / ".equalizador.trava", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def _gravar(d: dict) -> None:
    tmp = CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(CONF)


# ================================================================ o filtro
def resposta(g: list[float], f: float, taxa: float = 48000) -> float:
    """Ganho total em dB na frequência f: as faixas vizinhas se somam."""
    total, w = 0.0, 2 * math.pi * f / taxa
    z = cmath.exp(-1j * w)
    for f0, db in zip(FAIXAS, g):
        if db:
            a, w0 = 10 ** (db / 40), 2 * math.pi * f0 / taxa
            al, c = math.sin(w0) / (2 * Q), math.cos(w0)
            h = ((1 + al * a) - 2 * c * z + (1 - al * a) * z * z) / ((1 + al / a) - 2 * c * z + (1 - al / a) * z * z)
            total += 20 * math.log10(abs(h))
    return total


def ganho_geral(g: list[float]) -> float:
    """dB a descer antes das faixas para o ponto mais alto da curva ficar em 0 dB: nada passa do máximo e distorce."""
    pico = max(resposta(g, 20 * (1000 ** (i / 160))) for i in range(161))
    return -round(max(0.0, pico), 2)


def _controles(g: list[float]) -> dict[str, float]:
    return {"geral:Mult": round(10 ** (ganho_geral(g) / 20), 5)} | {f"f{f}:Gain": float(x) for f, x in zip(FAIXAS, g)}


def _conf_pipewire(g: list[float]) -> str:
    nos = [f'{{ type = builtin name = geral label = linear control = {{ "Mult" = {_controles(g)["geral:Mult"]} "Add" = 0.0 }} }}']
    nos += [f'{{ type = builtin name = f{f} label = bq_peaking control = {{ "Freq" = {float(f)} "Q" = {Q} "Gain" = {float(x)} }} }}' for f, x in zip(FAIXAS, g)]
    nomes = ["geral", *(f"f{f}" for f in FAIXAS)]
    elos = [f'{{ output = "{a}:Out" input = "{b}:In" }}' for a, b in zip(nomes, nomes[1:])]
    junta = "\n          ".join
    return f"""# Equalizador do Sidera. Criado por sidera_som.py: mude em app Sidera → Som, não aqui.
context.properties = {{ log.level = 0 }}
context.spa-libs = {{ audio.convert.* = audioconvert/libspa-audioconvert support.* = support/libspa-support }}
context.modules = [
  {{ name = libpipewire-module-rt args = {{ }} flags = [ ifexists nofail ] }}
  {{ name = libpipewire-module-protocol-native }}
  {{ name = libpipewire-module-client-node }}
  {{ name = libpipewire-module-adapter }}
  {{ name = libpipewire-module-filter-chain
    args = {{
      node.description = "Equalizador do Sidera"
      media.name = "Equalizador do Sidera"
      audio.channels = 2
      audio.position = [ FL FR ]
      filter.graph = {{
        nodes = [
          {junta(nos)}
        ]
        links = [
          {junta(elos)}
        ]
      }}
      capture.props = {{
        node.name = "{NO}"
        media.class = Audio/Sink
        filter.smart = true
        filter.smart.name = "sidera-equalizador"
        state.restore-props = false
        priority.session = 1
      }}
      playback.props = {{
        node.name = "{NO}_saida"
        node.passive = true
        state.restore-props = false
      }}
    }}
  }}
]
"""


_proc: subprocess.Popen | None = None


def _no_vivo() -> str:
    """O número do filtro no PipeWire, ou vazio."""
    ok, out = sc.run("pw-dump", timeout=5)
    if ok:
        try:
            for o in json.loads(out):
                if o.get("type", "").endswith(":Node") and o.get("info", {}).get("props", {}).get("node.name") == NO:
                    return str(o["id"])
        except (ValueError, AttributeError):
            pass
    return ""


def tem_pipewire() -> bool:
    return bool(shutil.which("pipewire") and shutil.which("pw-cli") and shutil.which("pw-dump"))


def _ligar(g: list[float]) -> sc.Resultado:
    global _proc
    import sidera_papeis_vivo as spv
    if not tem_pipewire():
        return False, "o equalizador precisa do PipeWire (pacote pipewire-utils)"
    PW_CONF.write_text(_conf_pipewire(g))
    if DIRETO:
        _proc = subprocess.Popen([shutil.which("pipewire"), "-c", str(PW_CONF)], start_new_session=True)
    elif os.environ.get("SIDERA_TESTE"):
        return True, ""                                     # a sessão isolada usa o som de verdade: não mexer nele
    else:
        ativo = sc.run("systemctl", "--user", "is-active", UNIDADE)[0]
        ok, out = spv.unidade(UNIDADE, f"""[Unit]
Description=Equalizador do Sidera (filtro do PipeWire)
After=pipewire.service wireplumber.service
BindsTo=pipewire.service

[Service]
ExecStart={shutil.which("pipewire")} -c "{PW_CONF}"
Restart=on-failure
RestartSec=2
NoNewPrivileges=yes
Slice=session.slice

[Install]
WantedBy=pipewire.service
""")
        if not ok:
            return False, f"o equalizador não ligou: {out}"
        if ativo:                                           # já rodava com o arquivo antigo; recém-ligado não precisa
            sc.run("systemctl", "--user", "restart", UNIDADE)
    fim = time.monotonic() + 4
    while time.monotonic() < fim:
        if _no_vivo():
            return True, ""
        time.sleep(.15)
    _desligar()
    return False, "o PipeWire não aceitou o equalizador; o som continua passando direto"


def _sair_do_caminho() -> str:
    """Antes de encerrar o filtro, o WirePlumber passa os programas para a saída. Sem isto, o que estivesse tocando ficava mudo
    até outro som começar. Devolve o número do filtro."""
    no = _no_vivo()
    if no and shutil.which("pw-metadata") and sc.run("pw-metadata", "-n", "filters", no, "filter.smart.disabled", "true", "Spa:String:JSON", timeout=5)[0]:
        fim = time.monotonic() + 1
        while time.monotonic() < fim:
            ok, out = sc.run("pw-link", "-l", timeout=5)
            if not ok or f"|-> {NO}:" not in out:
                break
            time.sleep(.05)
        time.sleep(.1)
    return no


def _esquecer(no: str) -> None:
    """O número pode ser reaproveitado: a marca de "fora do caminho" não pode sobrar para o próximo."""
    if no:
        sc.run("pw-metadata", "-n", "filters", "-d", no, timeout=5)


def _desligar() -> sc.Resultado:
    global _proc
    import sidera_papeis_vivo as spv
    if DIRETO or not os.environ.get("SIDERA_TESTE"):
        no = _sair_do_caminho()
    if DIRETO:
        if _proc:
            _proc.terminate()
            _proc.wait()
            _proc = None
        _esquecer(no)
        return True, ""
    if os.environ.get("SIDERA_TESTE"):
        return True, ""
    r = spv.unidade(UNIDADE, None)
    PW_CONF.unlink(missing_ok=True)
    _esquecer(no)
    return r


def _ao_vivo(g: list[float]) -> sc.Resultado:
    """Muda as faixas sem cortar o som. O arquivo fica igual, para a próxima sessão."""
    if os.environ.get("SIDERA_TESTE") and not DIRETO:
        return True, ""
    PW_CONF.write_text(_conf_pipewire(g))
    no = _no_vivo()
    if not no:
        return _ligar(g)
    itens = " ".join(f'"{k}" {v}' for k, v in _controles(g).items())
    return sc.run("pw-cli", "set-param", no, "Props", f"{{ params = [ {itens} ] }}", timeout=5)


# ================================================================ o que o app, a TUI e a janela chamam
def mudar(**novos) -> sc.Resultado:
    """ligado, ajuste e/ou faixas (dez valores: viram o "Meu ajuste")."""
    with _trava():
        d = estado()
        antes = dict(d)
        if "faixas" in novos:
            d["meu"], d["ajuste"] = _limpar(novos["faixas"]), "meu"
        if "ajuste" in novos:
            if novos["ajuste"] not in PRONTOS and novos["ajuste"] not in d["meus"]:
                return False, "esse ajuste não existe"
            d["ajuste"] = novos["ajuste"]
        if "ligado" in novos:
            d["ligado"] = bool(novos["ligado"])
        r = (True, "")
        if d["ligado"]:
            r = _ao_vivo(ganhos(d)) if antes["ligado"] else _ligar(ganhos(d))
        elif antes["ligado"]:
            r = _desligar()
        if not r[0]:
            return False, r[1]
        _gravar(d)
    nome = PRONTOS.get(d["ajuste"], (d["ajuste"],))[0]
    return True, f"Equalizador: {nome}" if d["ligado"] else "Equalizador desligado: o som passa direto."


def mudar_faixa(f: int, db: float) -> sc.Resultado:
    g = ganhos()
    g[FAIXAS.index(f)] = db
    return mudar(faixas=g)


def salvar(nome: str) -> sc.Resultado:
    nome = " ".join(nome.split())[:24]
    if not nome:
        return False, "dê um nome ao ajuste"
    if nome.lower() in PRONTOS or nome.lower() in (n.lower() for n, _ in PRONTOS.values()):
        return False, "esse nome é de um ajuste pronto"
    with _trava():
        d = estado()
        d["meus"][nome] = ganhos(d)
        d["ajuste"] = nome
        _gravar(d)
    return True, f"Ajuste “{nome}” salvo."


def apagar(nome: str) -> sc.Resultado:
    with _trava():
        d = estado()
        if nome not in d["meus"]:
            return False, "só dá para apagar os ajustes que você salvou"
        g = d["meus"].pop(nome)
        if d["ajuste"] == nome:                             # o som não muda: as faixas dele viram o Meu ajuste
            d["ajuste"], d["meu"] = "meu", g
        _gravar(d)
    return True, f"Ajuste “{nome}” apagado."


def acordada() -> bool:
    return WP_CONF.is_file()


def manter_acordada(sim: bool) -> sc.Resultado:
    """As saídas de som ficam ativas desde que são conectadas. De fábrica, o WirePlumber desliga o aparelho depois de 5 s sem som,
    e muitos fones USB e placas demoram a acordar. O WirePlumber só lê isto ao iniciar: o som para por um instante."""
    with _trava():
        if sim == acordada():
            return True, "Nada mudou."
        if not sim:
            WP_CONF.unlink()
        else:
            WP_CONF.parent.mkdir(parents=True, exist_ok=True)
            WP_CONF.write_text("""# Criado pelo Sidera (sidera_som.py): mude em app Sidera → Som, não aqui.
monitor.alsa.rules = [
  {
    matches = [ { node.name = "~alsa_output.*" } ]
    actions = { update-props = { session.suspend-timeout-seconds = 0, node.always-process = true } }
  }
]
""")
        if not DIRETO and not os.environ.get("SIDERA_TESTE"):
            ok, out = sc.run("systemctl", "--user", "restart", "wireplumber.service")
            if not ok:
                return False, f"guardado, mas só vale na próxima sessão: {out}"
    return True, "As saídas de som ficam sempre prontas." if sim else "As saídas de som voltam a dormir sem uso."


def main(a: list[str]) -> int:
    if not a or a[0] == "status":
        d = estado()
        print("ligado" if d["ligado"] else "desligado", "·", PRONTOS.get(d["ajuste"], (d["ajuste"],))[0], "·",
              " ".join(f"{nome_faixa(f)}:{g:+g}" for f, g in zip(FAIXAS, ganhos(d))))
        return 0
    try:
        r = {"ligar": lambda: mudar(ligado=True), "desligar": lambda: mudar(ligado=False), "usar": lambda: mudar(ajuste=a[1]),
             "faixa": lambda: mudar_faixa(int(a[1]), float(a[2])), "salvar": lambda: salvar(a[1]), "apagar": lambda: apagar(a[1]),
             "acordada": lambda: manter_acordada({"sim": True, "nao": False}[a[1]])}[a[0]]()
    except (KeyError, IndexError, ValueError):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    print(r[1] if r[0] else f"erro: {r[1]}")
    return 0 if r[0] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
