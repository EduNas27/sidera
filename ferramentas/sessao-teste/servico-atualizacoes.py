#!/usr/bin/env python3
"""Prova a lógica do serviço de atualizações, no barramento de uma sessão vazia e com um dnf de mentira. Nada do sistema muda.

Uso: dbus-run-session -- python3 servico-atualizacoes.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
P = Path(tempfile.mkdtemp(prefix="sidera-at."))
shutil.copytree(AQUI / "atualizador-de-mentira", P, dirs_exist_ok=True)
os.environ.update(SIDERA_ATUALIZADOR_PROVA=str(P), XDG_CONFIG_HOME=str(P / "cfg"), XDG_CACHE_HOME=str(P / "cache"), XDG_DATA_HOME=str(P / "dados"), SIDERA_SEM_COMMIT="1")
sys.path.insert(0, str(RAIZ / "bin"))
import sidera_atualizacoes as sa  # noqa: E402

falhas = 0


def ok(nome: str, v, extra=""):
    global falhas
    falhas += not v
    print(("ok    " if v else "FALHA ") + nome + (f"  {extra}" if not v else ""))


def item(nome, linha, critico=False, peso=0, tam=5_000_000, resumo=""):
    return {"nome": nome, "pacotes": [{"nome": nome, "de": "1.0-1.fc45", "para": "2.0-1.fc45", "nevra": f"{nome}-0:2.0-1.fc45.x86_64"}], "tamanho": tam, "avisos": [], "peso": peso,
            "seguranca": linha == "seguranca", "critico": critico, "repo": "updates", "resumo": resumo or nome, "linha": linha}


def por(*itens):
    (P / "itens.json").write_text(json.dumps(itens))


def arq(nome, texto=None):
    (P / nome).unlink(missing_ok=True) if texto is None else (P / nome).write_text(texto)


def esperar(t=10):
    fim = time.time() + t
    while time.time() < fim and sa.servico("Estado").get("fase"):
        time.sleep(.05)
    return sa.servico("Estado")


def pedidos():
    t = (P / "pedidos.log").read_text().splitlines() if (P / "pedidos.log").exists() else []
    arq("pedidos.log")
    return t


def bateria(nivel, tomada=False):
    for n, d in (("BAT0", {"type": "Battery", "status": "Full" if tomada else "Discharging", "capacity": str(nivel), "present": "1"}), ("AC", {"type": "Mains", "online": "1" if tomada else "0"})):
        (P / "power_supply" / n).mkdir(parents=True, exist_ok=True)
        for k, v in d.items():
            (P / "power_supply" / n / k).write_text(v + "\n")


def envelhecer():
    l = json.loads((P / "lista.json").read_text())
    (P / "lista.json").write_text(json.dumps(l | {"quando": 0}))


por()
srv = subprocess.Popen([sys.executable, str(RAIZ / "sistema/atualizacoes/sidera-atualizador"), "servico"])
try:
    for _ in range(50):
        if "falha" not in sa.servico("Estado"):
            break
        time.sleep(.1)
    c = sa.conf()
    ok("padrões do pedido", [c[k] for k in ("SEGURANCA", "SISTEMA", "NOCTALIA", "SIDERA", "APPS", "PONTO", "ICONE", "VESPER")] == ["automatica"] + ["avisar"] * 4 + ["1", "1", "0"], c)
    ok("escolha desconhecida é recusada", "falha" in sa.servico("Configurar", "s", '{"sistema": "xyz"}') and "falha" in sa.servico("Configurar", "s", '{"outra": "avisar"}'))
    ok("escolha grava", sa.aplicar(NOCTALIA="desligada", APPS="desligada")[0] and sa.conf()["NOCTALIA"] == "desligada" and sa.conf()["APPS"] == "desligada")
    ok("ponto de restauração grava", sa.aplicar(PONTO="0")[0] and sa.conf()["PONTO"] == "0")

    por(item("openssh", "seguranca", peso=3), item("nss", "seguranca", peso=2), item("vim", "sistema"), item("kernel", "sistema", True), item("noctalia", "noctalia"), item("sidera", "sidera"))
    arq("puxa.json", json.dumps({"nss": ["vim"], "sidera": ["noctalia"]}))
    d = sa.procurar()
    ok("lista por linha; a desligada não conta", sa.total(d) == 5 and "noctalia" not in sa.ativas(d), sa.frase(d))
    ok("plano diz o que vem de outra linha", sa.planejar(["seguranca"]).get("extras") == {"sistema": ["vim"]})
    p = sa.planejar(["sidera"])
    ok("linha desligada pede confirmação", p["confirmar"] == ["noctalia"] and "Desligada" in sa.plano_texto(p, ["sidera"])[1])
    ok("sem confirmar, não instala", "confirmar" in sa.instalar(["sidera"]) and not pedidos())
    bateria(12)
    ok("bateria baixa recusa, com mensagem", "abaixo de 30%" in sa.texto_erro(sa.instalar(["sistema"]).get("falha", {})) and not pedidos())
    bateria(12, tomada=True)
    ok("na tomada, instala", sa.instalar(["sistema"]) == {"comecou": True})
    ok("duas ao mesmo tempo, não", sa.instalar(["sistema"]).get("falha", {}).get("codigo") == "ocupado")
    e, x = esperar(), pedidos()
    ok("o comum entra agora e o kernel espera reiniciar", len(x) == 2 and "--offline" not in x[0] and "vim-" in x[0] and "--offline kernel-" in x[1] and e["preparado"] == 45, x)
    ok("sem ponto de restauração, o dnf não cria", all("--disable-plugin=actions" in y for y in x))
    d = sa.guardado()
    ok("o que já foi baixado não conta como novidade", [i["nome"] for i in d["baixadas"]] == ["kernel"] and not d["novas"]["sistema"] and sa.conta(d, "sistema") == "Falta reiniciar")
    sa.instalar(["sidera"], ["noctalia"])
    esperar()
    x = pedidos()
    ok("instalar outra coisa refaz o que esperava reiniciar", ["offline clean" in x[0], "sidera-" in x[1], "--offline kernel-" in x[2]] == [True] * 3, x)
    arq("vencido", "")
    sa.servico("Automatico")
    esperar()
    x = pedidos()
    ok("mexeram no dnf depois do download: refaz o preparo, e só ele", len(x) == 1 and "--offline kernel-" in x[0], x)
    arq("vencido")
    ok("descartar limpa", sa.descartar()[0] and not sa.preparado() and len(sa.guardado()["novas"]["sistema"]) == 1)

    sa.aplicar(PONTO="1")
    pedidos(), envelhecer(), arq("limitada", "")
    por(item("openssh", "seguranca", peso=3), item("nss", "seguranca", peso=2), item("vim", "sistema"))
    ok("rede limitada: sozinho, não baixa", sa.servico("Automatico") == {"motivo": "limitada"} and not pedidos())
    arq("limitada")
    bateria(12)
    ok("bateria baixa: sozinho, adia", sa.servico("Automatico") == {"motivo": "bateria"} and not pedidos())
    bateria(80)
    ok("adiado: tenta na hora seguinte", sa.servico("Automatico") == {"comecou": True})
    esperar()
    x = pedidos()
    ok("segurança entra sozinha; a que puxa outra linha espera o ok", len(x) == 1 and "openssh-" in x[0] and " nss-" not in x[0], x)
    d = sa.guardado()
    ok("e o aviso pede esse ok", d["espera_ok"] == ["nss"] and sa.a_mostrar(d)[0] == "seguranca" and "1 correção precisa" in sa.frases_aviso(d)[0][1], d["espera_ok"])
    envelhecer()
    ok("não insiste a cada hora no que espera ok", sa.servico("Automatico") == {"motivo": "em dia"})
    ok("sem nada para fazer, não procura de novo", sa.servico("Automatico") == {"motivo": "recente"})
    [sa.servico("Configurar", "s", json.dumps({k: "desligada"})) for k in sa.DO_SERVICO]
    envelhecer()
    ok("tudo desligado: nem procura", sa.servico("Automatico") == {"motivo": "desligado"} and sa.total(sa.guardado()) == 0)
    sa.servico("Configurar", "s", json.dumps({"seguranca": "automatica", "sistema": "avisar", "sidera": "avisar", "noctalia": "avisar"}))

    sa.procurar()
    d = sa.guardado()
    ok("aviso novo aparece", sa.pode_mostrar(d))
    sa.marcar(d)
    ok("a mesma lista não repete no mesmo dia", not sa.pode_mostrar(d))
    ok("no dia seguinte, volta", sa.pode_mostrar(d, "2099-01-01"))
    por(item("vim", "sistema"), item("tar", "sistema"))
    d2 = sa.procurar()
    ok("lista nova no mesmo dia aparece", sa.pode_mostrar(d2))
    sa.marcar(d2, depois=True)
    por(item("vim", "sistema"), item("tar", "sistema"), item("sed", "sistema"))
    d3 = sa.procurar()
    ok("Depois: silêncio até amanhã, mesmo com lista nova", not sa.pode_mostrar(d3) and sa.pode_mostrar(d3, "2099-01-01"))

    for c, trecho in (("sem_internet", "Sem internet"), ("espaco 734003200", "libere pelo menos 734 MB"), ("conflito", "não combinam"), ("chave", "assinatura")):
        arq("falha", c)
        d = sa.procurar()
        ok(f"erro claro: {c.split()[0]}", trecho in d.get("erro", ""), d.get("erro"))
        ok("  e a lista anterior continua lá", len(d["novas"]["sistema"]) == 3)
    arq("falha")
    for t, cod in (("Curl error (6): Could not resolve hostname for https://x", "sem_internet"), ("Error: No space left on device", "espaco"), ("nothing provides libx needed by y", "conflito"),
                   ("Signature verification failed", "chave"), ("segfault", "outro")):
        arq("falha-dnf", t)
        sa.instalar(["sistema"])
        esperar()
        ok(f"o dnf para no meio: {cod}", json.loads((P / "ultimo.json").read_text()).get("falha", {}).get("codigo") == cod)
    arq("falha-dnf")
    por(item("kernel", "sistema", True))
    sa.procurar(), sa.instalar(["sistema"]), esperar()
    (P / "preparado.json").write_text((P / "preparado.json").read_text().replace(Path("/proc/sys/kernel/random/boot_id").read_text().strip(), "outro-boot"))
    arq("offline-transaction-state.toml")
    sa.procurar()
    ok("se não entrou ao reiniciar, avisa", sa.guardado()["ultimo"]["falha"]["codigo"] == "ao_reiniciar")
    ok("Fedora novo não aparece sem ser liberado", not sa.guardado()["fedora_novo"] and not sa.baixar_fedora()[0])
    ok("sem o repositório do Sidera, não há canal de testes", sa.servico("Estado")["testes"] is None and not sa.testes(True)[0])
    arq("sidera.repo", "")
    ok("canal de testes liga e desliga", sa.testes(True)[0] and "[sidera-testing]\nenabled=1" in (P / "60-sidera-testes.repo").read_text() and sa.servico("Estado")["testes"] is True
       and sa.testes(False)[0] and sa.servico("Estado")["testes"] is False)
    sa.barra()
    ok("número para a barra", json.loads(sa.BARRA.read_text())["n"] == 1)
finally:
    srv.terminate()
    srv.wait(5)
    shutil.rmtree(P)
print(f"{falhas} falhas")
sys.exit(bool(falhas))
