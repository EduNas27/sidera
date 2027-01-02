"""Atualizações: segurança, sistema, Noctalia, Sidera e aplicativos do Flathub, cada uma Automática, Avisar ou Desligada.

Quem procura e instala os pacotes é o serviço do sistema (sidera-atualizador, pelo D-Bus); o polkit decide quem pode. Aqui, nada roda como
administrador: só se lê o que o serviço achou, se pede e se mostra. Os apps do Flathub são da própria pessoa e não passam pelo serviço.

Uso: sidera_atualizacoes.py procurar | avisar | barra
       avisar = o que o temporizador da sessão chama    barra = só refaz o número do ícone da barra
"""
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import sidera_comum as sc
import sidera_pasta as sp
import sidera_papeis_vivo as spv

NOME, OBJETO = "org.sidera.Atualizacoes1", "/org/sidera/Atualizacoes1"
_PROVA = os.environ.get("SIDERA_ATUALIZADOR_PROVA", "")         # provas: o serviço de mentira, no barramento da sessão
ESTADO = Path(_PROVA or "/var/lib/sidera/atualizacoes")
CONF = sc.CFG / "sidera" / "atualizacoes.conf"                  # as escolhas desta pessoa
FIXADA = sc.DADOS_USUARIO / "sidera" / "versao-fixada"          # o que a linha Sidera era antes de ficar numa versão antiga
AVISOS = sc.DADOS_USUARIO / "sidera" / "avisos-atualizacoes.json"      # o que já foi mostrado hoje
APPS = sc.CACHE / "atualizacoes-apps.json"
BARRA = sc.CACHE / "atualizacoes-barra.json"                    # o que o ícone da barra lê
REGISTRO_APPS = sc.CACHE / "atualizar-apps.log"
BODHI = "https://bodhi.fedoraproject.org/releases/?state=current&rows_per_page=100"
PLUGIN, FONTE_PLUGIN = "sidera/atualizacoes", "sidera"
WIDGET = "sidera_atualizacoes"

ESCOLHAS = [("automatica", "Automática"), ("avisar", "Avisar"), ("desligada", "Desligada")]
LINHAS = {"seguranca": ("Segurança", "Correções urgentes do Fedora"),
          "sistema": ("Sistema", "Pacotes e kernel do Fedora"),
          "noctalia": ("Noctalia", "Barra, painéis e menus, já testados no Sidera"),
          "sidera": ("Sidera", "Temas, apps e novidades do projeto"),
          "apps": ("Aplicativos", "Programas instalados pelo Flathub")}
DO_SERVICO = ("seguranca", "sistema", "noctalia", "sidera")
FABRICA = {"SEGURANCA": "automatica", "SISTEMA": "avisar", "NOCTALIA": "avisar", "SIDERA": "avisar", "APPS": "avisar", "PONTO": "1", "ICONE": "1", "VESPER": "0"}
DA_PESSOA = ("APPS", "ICONE", "VESPER")
ESPERA_APPS = 6 * 3600
GRAVIDADE = {"Critical": (4, "crítica"), "Important": (3, "importante"), "Moderate": (2, "moderada"), "Low": (1, "baixa")}


def tem_servico() -> bool:
    return bool(_PROVA) or Path(f"/usr/share/dbus-1/system-services/{NOME}.service").exists()


def pode_servico() -> bool:
    """Falta o serviço, mas ele pode ser ligado aqui? No Sidera por pasta, num Fedora que usa o dnf."""
    return not tem_servico() and sp.usa() and sp.LIGAR.exists() and bool(versao_atual() and shutil.which("dnf5")) and not Path("/run/ostree-booted").exists()


def servico_velho() -> bool:
    """O serviço foi ligado a partir da pasta, e ela já tem outro mais novo?"""
    if _PROVA or not sp.usa() or not tem_servico():
        return False
    try:
        return any((Path("/usr/libexec/sidera") / n).read_bytes() != (sp.LIGAR.parent / n).read_bytes() for n in ("sidera-atualizador", "sidera_pontos.py"))
    except OSError:
        return False


def linhas() -> list[str]:
    """As linhas que este computador consegue atualizar por aqui."""
    return list(LINHAS) if tem_servico() else ["sidera", "apps"] if sp.usa() else []


def do_servico(d: dict, quais: list[str]) -> list[str]:
    """Destas linhas, as que têm algo para o serviço instalar. A pasta do Sidera e os apps não passam por ele."""
    return [k for k in quais if k in DO_SERVICO and any(not i.get("pasta") for i in d["novas"][k])]


def da_pasta(d: dict, quais: list[str]) -> str:
    """A versão para a qual a pasta do Sidera vai, se estiver nestas linhas."""
    return next((i["pacotes"][0]["para"] for i in d["novas"]["sidera"] if i.get("pasta")), "") if "sidera" in quais else ""


def ligar_servico() -> sc.Resultado:
    """Põe no sistema o serviço que o pacote traria. Pede a senha de administrador."""
    if not shutil.which("pkexec"):
        return False, "Falta o pkexec (pacote polkit)."
    r = subprocess.run(["pkexec", "/usr/bin/bash", str(sp.LIGAR)], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if r.returncode in (126, 127):
        return False, "Senha de administrador cancelada."
    if r.returncode or not tem_servico():
        return False, sc.sl.tr("Não consegui ligar as atualizações do Fedora.") + "\n" + (r.stderr.strip().splitlines() or [""])[-1][:200]
    avisos_da_pasta()
    return True, "Pronto: as atualizações do Fedora estão ligadas."


def avisos_da_pasta() -> None:
    """Sem o pacote, os avisos de meia em meia hora são unidades desta pessoa."""
    if not sp.usa():
        return
    eu, alvo = f'/usr/bin/python3 "{Path(__file__).resolve()}"', "\n[Install]\nWantedBy=graphical-session.target\n"
    spv.unidade("sidera-avisos.service", f"[Unit]\nDescription=Sidera: avisa quando há atualizações\n\n[Service]\nType=oneshot\nExecStart={eu} avisar\nNice=10\n", False)
    spv.unidade("sidera-avisos.timer", "[Unit]\nDescription=Sidera: de meia em meia hora, vê se há o que avisar\nPartOf=graphical-session.target\n\n[Timer]\nOnActiveSec=2min\nOnUnitActiveSec=30min\n" + alvo)
    if tem_servico():
        spv.unidade("sidera-avisos-barra.service", f"[Unit]\nDescription=Sidera: refaz o número do ícone de atualizações\n\n[Service]\nType=oneshot\nExecStart={eu} barra\n", False)
        spv.unidade("sidera-avisos-barra.path", "[Unit]\nDescription=Sidera: o número do ícone de atualizações acompanha a lista\nPartOf=graphical-session.target\n\n[Path]\nPathChanged=/var/lib/sidera/atualizacoes/lista.json\n" + alvo)


# ================================================================ conversa com o serviço
ERROS = {
    "sem_internet": "Sem internet, ou o servidor não respondeu. Confira a rede e tente de novo.",
    "espaco": "Falta espaço no disco: libere pelo menos {0} e tente de novo.",
    "espaco_boot": "Falta espaço na área de boot para o kernel novo ({0}). Nada foi mudado.",
    "bateria": "A bateria está abaixo de {0}%. Ligue o carregador e tente de novo.",
    "ocupado": "Outra atualização está em andamento. Espere ela terminar e tente de novo.",
    "conflito": "Os pacotes novos não combinam entre si agora. Costuma se resolver sozinho em um ou dois dias. Nada foi mudado.",
    "chave": "A assinatura de um pacote não confere, então nada foi instalado. Tente mais tarde.",
    "sem_permissao": "Sem a autorização, nada foi feito.",
    "sem_lista": "Procure as atualizações primeiro.",
    "versao_pronta": "O Fedora novo já está baixado. Reinicie para instalar, ou descarte, antes de atualizar o resto.",
    "ao_reiniciar": "A última atualização não entrou ao reiniciar. O sistema continua como estava. Tente de novo.",
    "nada": "Não há nada para instalar.",
    "ponto": "Não consegui guardar o ponto de restauração, então nada foi mudado. Tente de novo.",
    "ponto_sumiu": "Este ponto de restauração não existe mais.",
    "ponto_boot": "Este ponto não tem um kernel que abra aquele sistema, então nada foi mudado. Escolha outro.",
    "volta_pronta": "A volta a um ponto de restauração está pronta. Reinicie, ou desista dela, antes de mudar o sistema.",
    "reparo_repo": "Há arquivos para consertar, mas o repositório já não tem esta versão do pacote. Atualize o Sidera e verifique de novo.",
    "ja_baixado": "Já há algo baixado esperando reiniciar. Reinicie, ou descarte, antes de trocar a versão.",
    "versao_sumiu": "Essa versão não está mais no repositório. Busque de novo.",
    "sem_servico": "O serviço de atualizações do Sidera não respondeu. Reinicie o computador e tente de novo.",
    "outro": "A atualização não terminou. Tente de novo.",
}


def texto_erro(f: dict) -> str:
    """A mensagem para a pessoa. O detalhe do dnf, em inglês, só aparece quando não há explicação melhor."""
    c, d = f.get("codigo", "outro"), f.get("detalhe", "")
    if c in ("espaco", "espaco_boot"):
        d = tamanho(int(d)) if d.isdigit() else "1 GB"
    m = sc.sl.tr(ERROS.get(c, ERROS["outro"])).replace("{0}", d)
    return m + (f"\n{d.splitlines()[-1][:200]}" if c == "outro" and d else "")


def servico(metodo: str, assinatura: str = "", *args) -> dict:
    """Chama o serviço e espera. Devolve a resposta; erro vem em {"falha": {...}}."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    try:
        con = Gio.bus_get_sync(Gio.BusType.SESSION if _PROVA else Gio.BusType.SYSTEM, None)
        r = con.call_sync(NOME, OBJETO, NOME, metodo, GLib.Variant(f"({assinatura})", args) if assinatura else None, None,
                          Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 2**31 - 1, None)
        return json.loads(r.unpack()[0])
    except GLib.Error as e:
        return {"falha": {"codigo": "sem_servico", "detalhe": e.message}}


def ouvir(ao_mudar):
    """Chama ao_mudar({"fase", "parte", "texto"}) a cada novidade do serviço. Devolve a função que para de ouvir."""
    from gi.repository import Gio
    con = Gio.bus_get_sync(Gio.BusType.SESSION if _PROVA else Gio.BusType.SYSTEM, None)
    n = con.signal_subscribe(NOME, NOME, "Mudou", OBJETO, None, 0, lambda *a: ao_mudar(json.loads(a[5].unpack()[0])))
    return lambda: con.signal_unsubscribe(n)


def _arq(nome: str, vazio):
    return _json(sc._ler(ESTADO / nome), vazio)


# ================================================================ escolhas
def conf() -> dict:
    d, s = sc._ler_conf(CONF), _arq("config.json", {})
    c = dict(FABRICA)
    for k in DA_PESSOA:
        c[k] = d.get(k, c[k])
    for k in DO_SERVICO:
        c[k.upper()] = s.get(k, c[k.upper()])
    if sp.usa():                                                # a pasta é da pessoa; o serviço só cuida dos pacotes
        c["SIDERA"] = d.get("SIDERA", c["SIDERA"])
    c["PONTO"] = "1" if s.get("ponto", True) else "0"
    for k in LINHAS:
        if c[k.upper()] not in dict(ESCOLHAS):
            c[k.upper()] = FABRICA[k.upper()]
    return c


def aplicar(**novo) -> sc.Resultado:
    antes = conf()
    muda = {k: v for k, v in novo.items() if k in FABRICA and v != antes[k]}
    minhas = (*DA_PESSOA, "SIDERA") if sp.usa() else DA_PESSOA
    doservico = {k.lower(): (v == "1" if k == "PONTO" else v) for k, v in muda.items() if k not in DA_PESSOA} if tem_servico() or not sp.usa() else {}
    if doservico:
        r = servico("Configurar", "s", json.dumps(doservico))
        if "falha" in r:
            return False, texto_erro(r["falha"])
    if any(k in minhas for k in muda):
        c = antes | muda
        CONF.parent.mkdir(parents=True, exist_ok=True)
        CONF.write_text("# Sidera: atualizações, escolhas desta pessoa (app Sidera → Atualizações)\n" + "".join(f'{k}="{c[k]}"\n' for k in minhas))
        avisos_da_pasta()
    if "ICONE" in muda and not spv._TESTE:
        ok, out = icone_na_barra(muda["ICONE"] == "1")
        if not ok:
            return False, out
    barra()
    return True, "Atualizações configuradas."


SEM_PONTO = {
    "sem_btrfs": "Este computador não tem: o disco não usa Btrfs, o formato que consegue guardar o sistema inteiro num instante.",
    "disco_diferente": "Este computador não tem: o disco foi dividido de um jeito que o Sidera não sabe voltar com segurança.",
    "boot_diferente": "Este computador não tem: a área de boot é diferente da do Fedora, e o kernel poderia ficar fora de acordo com o sistema.",
}


def ponto_pode() -> bool:
    """Dá para criar o ponto de restauração neste computador?"""
    return servico("Estado").get("ponto_motivo", "x") == "" if tem_servico() else False


def pontos() -> dict:
    return servico("Pontos")


def nome_ponto(p: dict) -> str:
    return "Antes de voltar no tempo" if p["porque"] == "volta" else "Antes de atualizar"


AVISO_VOLTA = ("Voltam: os programas, o kernel e as configurações do sistema, incluindo senhas de contas e redes Wi-Fi mudadas depois desse dia.\n\n"
               "Não volta: a sua pasta pessoal. Documentos, fotos e as escolhas do seu Sidera ficam como estão agora.\n\n"
               "O sistema de hoje fica guardado como um ponto, para você desfazer.")


def _pedir(metodo: str, certo: str, *args) -> sc.Resultado:
    r = servico(metodo, "s" * len(args), *args)
    return (False, texto_erro(r["falha"])) if "falha" in r else (True, certo)


def voltar(ident: str) -> sc.Resultado:
    return _pedir("Voltar", "Pronto. Falta reiniciar para voltar.", ident)


def desistir() -> sc.Resultado:
    return _pedir("Desistir", "Tudo continua como estava.")


def apagar_ponto(ident: str) -> sc.Resultado:
    return _pedir("ApagarPonto", "Ponto apagado.", ident)


def retomar() -> sc.Resultado:
    return _pedir("Retomar", "As atualizações automáticas voltaram.")


def verificar(r: dict | None = None) -> dict:
    """{"total", "pacotes": {nome: {"faltando", "alterados"}}} ou {"falha"}. Sem `r`, pergunta ao serviço."""
    r = r or servico("Verificar")
    return r if "falha" in r else r | {"total": sum(len(x) for p in r["pacotes"].values() for x in p.values())}


def frase_verificar(r: dict) -> str:
    n, f = r["total"], sum(len(p["faltando"]) for p in r["pacotes"].values())
    if not n:
        return "Está tudo certo com os arquivos do Sidera."
    return f"{f} faltando e {n - f} alterados, em: {', '.join(r['pacotes'])}."


def reparar() -> sc.Resultado:
    r = verificar(servico("Reparar"))
    if "falha" in r:
        return False, texto_erro(r["falha"])
    return (False, "Alguns arquivos continuam diferentes. Atualize o Sidera e verifique de novo.") if r["total"] else (True, "Consertado. Suas escolhas não mudaram.")


# ================================================================ o que há de novo
def _saida(*cmd: str, tempo: int = 180) -> tuple[bool, str, str]:
    """Separa a resposta do que o programa comenta, senão o JSON não abre."""
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=tempo, stdin=subprocess.DEVNULL)
        return p.returncode == 0, p.stdout, p.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "", str(e)

def _json(texto: str, vazio):
    try:
        return json.loads(texto)
    except ValueError:
        return vazio

def _apps() -> list[dict] | None:
    """None = o Flathub não respondeu."""
    if not shutil.which("flatpak"):
        return []
    r = []
    ok, out, _ = _saida("flatpak", "remote-ls", "--updates", "--columns=application,name,version,origin")
    if not ok:
        return None
    for x in out.splitlines():
        c = (x.split("\t") + [""] * 4)[:4]
        if c[0]:
            r.append({"id": c[0], "nome": c[1] or c[0], "versao": c[2], "origem": c[3]})
    return r


def _apps_guardados() -> dict:
    return _json(sc._ler(APPS), {"quando": 0, "apps": []})


def apps_velhos() -> bool:
    """A lista dos apps nunca foi buscada, ou já passou da hora?"""
    return conf()["APPS"] != "desligada" and time.time() - _apps_guardados()["quando"] > ESPERA_APPS


def _ver_apps(renovar: bool) -> dict:
    """Usa a internet: nunca na linha principal de uma janela."""
    d = _apps_guardados()
    if (renovar or time.time() - d["quando"] > ESPERA_APPS) and (novos := _apps()) is not None:
        d = {"quando": time.time(), "apps": novos}
        APPS.parent.mkdir(parents=True, exist_ok=True)
        APPS.write_text(json.dumps(d, ensure_ascii=False))
    return d


def _firmware() -> list[dict]:
    if not shutil.which("fwupdmgr"):
        return []
    d = _json(_saida("fwupdmgr", "get-updates", "--json", tempo=60)[1], {})
    return [{"nome": x.get("Name", "?"), "de": x.get("Version", ""), "para": x["Releases"][0].get("Version", ""),
             "urgente": x["Releases"][0].get("Urgency") in ("high", "critical")} for x in d.get("Devices", []) if x.get("Releases")]

def versao_atual() -> int:
    m = re.search(r'^VERSION_ID="?(\d+)', sc._ler("/etc/os-release"), re.M)
    return int(m[1]) if m and re.search(r"^ID=\"?(fedora|sidera)\b", sc._ler("/etc/os-release"), re.M) else 0


def suporte() -> str:
    """Até quando esta versão do Fedora recebe atualizações, do calendário do próprio Fedora ("" = não deu para saber)."""
    if not versao_atual():
        return ""
    try:
        with urllib.request.urlopen(BODHI, timeout=20) as f:
            return next((x.get("eol") or "" for x in json.load(f)["releases"] if x.get("id_prefix") == "FEDORA" and x.get("version") == str(versao_atual())), "")
    except (OSError, ValueError, KeyError):
        return ""


def _montar(apps: list[dict]) -> dict:
    """Junta o que o serviço guardou com os apps da pessoa. "novas" não conta o que já foi baixado e só espera reiniciar."""
    l = _arq("lista.json", None) or {"quando": 0, "itens": [], "fedora_novo": 0, "reinicio": False, "espera_ok": []}
    u = _arq("ultimo.json", None)
    d = l | {"apps": apps, "ultimo": u, "conf": conf()}
    d["pasta"] = p = sp.ver(False) if sp.usa() else None
    d["novas"] = {k: [i for i in l["itens"] if i["linha"] == k and not i.get("baixado")] for k in DO_SERVICO} | {"apps": apps}
    d["baixadas"] = [i for i in l["itens"] if i.get("baixado")]
    if p and p["nova"]:
        d["novas"]["sidera"].append(sp.item(p))
    d["apps_quando"] = _apps_guardados()["quando"]
    if not tem_servico():                                       # a data é a da parte buscada há mais tempo: só olhar as versões não conta como busca
        d["quando"] = min([p["quando"] if p else 0] + ([d["apps_quando"]] if d["conf"]["APPS"] != "desligada" else []))
    return d


def guardado() -> dict | None:
    """O que já se sabe, sem usar a internet. Quem mostra pede os apps de novo à parte, se apps_velhos()."""
    tem = _arq("lista.json", None) if tem_servico() else sp.CACHE.exists()
    return _montar(_apps_guardados()["apps"]) if tem else None


def procurar() -> dict:
    """Procura tudo de novo, nas três partes ao mesmo tempo."""
    with cf.ThreadPoolExecutor(3) as p:
        s, a = p.submit(servico, "Procurar", "b", True) if tem_servico() else p.submit(dict), p.submit(_ver_apps, True)
        g = p.submit(sp.ver, True) if sp.usa() else p.submit(dict)
    d = _montar(a.result()["apps"])
    if "falha" in s.result():
        d["erro"] = texto_erro(s.result()["falha"])
    elif g.result().get("erro"):
        d["erro"] = g.result()["erro"]
    barra(d)
    return d


def ativas(d: dict) -> list[str]:
    """As linhas com novidade que entram no "Instalar tudo" e nos avisos."""
    return [k for k in LINHAS if d["conf"][k.upper()] != "desligada" and d["novas"][k]]


def total(d: dict) -> int:
    return sum(len(d["novas"][k]) for k in ativas(d))


def tamanho(b: float) -> str:
    return sc.sl.decimal(f"{b / 1e9:.1f} GB") if b >= 1e9 else f"{b / 1e6:.0f} MB" if b >= 1e6 else f"{max(1, b / 1e3):.0f} KB"

def _s(n: int, um: str, muitos: str) -> str:
    return f"{n} {um if n == 1 else muitos}"


def quando(t: float) -> str:
    d, h = dt.datetime.fromtimestamp(t), dt.datetime.now()
    return f"hoje às {d:%H:%M}" if d.date() == h.date() else f"ontem às {d:%H:%M}" if (h.date() - d.date()).days == 1 else f"em {d:%d/%m às %H:%M}"


def faz(t: float) -> str:
    """há quanto tempo foi a última busca"""
    m = int((time.time() - t) / 60)
    return ("Última busca agora há pouco." if m < 2 else f"Última busca há {m} minutos." if m < 60 else "Última busca há 1 hora." if m < 120
            else f"Última busca há {m // 60} horas." if m < 1440 else f"Última busca {quando(t)}.")


def frase(d: dict) -> str:
    """A linha embaixo do título."""
    n = total(d)
    if not d["quando"]:
        return "Ainda não procurei neste computador."
    return (f"{n} novidades esperando por você." if n > 1 else "1 novidade esperando por você." if n else "Falta só reiniciar." if d["baixadas"] else "Tudo em dia.") + " " + faz(d["quando"])


def conta(d: dict, k: str) -> str:
    n = len(d["novas"][k])
    if d["conf"][k.upper()] == "desligada":
        return ""
    if not n and k != "apps" and any(i["linha"] == k for i in d["baixadas"]):
        return "Falta reiniciar"
    if not n and k == "apps" and not d.get("apps_quando"):
        return ""                                               # ainda não se sabe
    if not n and k == "sidera" and d.get("pasta") and d["pasta"]["motivo"]:
        return "Pelo git"
    return f"{n} novas" if n > 1 else "1 nova" if n else "Em dia"


def versoes(i: dict) -> str:
    p = next((p for p in i["pacotes"] if p["nome"] == i["nome"]), i["pacotes"][0])
    curta = lambda v: re.sub(r"^\d+:|\.fc\d+.*$", "", v)  # noqa: E731
    mais = f" · {len(i['pacotes'])} pacotes" if len(i["pacotes"]) > 1 else ""
    return (f"{curta(p['de'])} → {curta(p['para'])}" if p["de"] else curta(p["para"])) + mais

def gravidade(i: dict) -> str:
    return next((n for p, n in GRAVIDADE.values() if p == i["peso"]), "sem nota") if i["seguranca"] else ""

def _novidades(i: dict) -> str:
    """Os resumos do Sidera, em português, só das versões depois da instalada. Não usa a data: duas podem sair no mesmo dia."""
    p = next((p for p in i["pacotes"] if p["nome"] == i["nome"]), i["pacotes"][0])
    sem_dist = lambda v: re.sub(r"^\d+:|\.fc\d+.*$", "", v)  # noqa: E731
    r: list[str] = []
    for l in _saida("dnf", "-y", f"--repo={i['repo']}", "repoquery", "--upgrades", "--changelogs", p["nome"])[1].splitlines():
        if l.startswith("* "):
            v = l.rsplit(" - ", 1)[-1].strip()
            if v == sem_dist(p["de"]):
                break
            r.append(("\n" if r else "") + v.rsplit("-", 1)[0])
        elif l.startswith("- ") and r:
            r.append("• " + l[2:])
    return "\n".join(r)

def notas(i: dict) -> str:
    """O que mudou, escrito por quem fez o pacote (em inglês, como o Fedora publica); o que é do Sidera vem em português."""
    if i.get("pasta"):
        return sp.notas(i["pacotes"][0]["de"], i["pacotes"][0]["para"]) or "Esta versão não trouxe notas."
    if i["repo"].startswith("sidera") and (n := _novidades(i)):
        return n
    r = []
    for a in i["avisos"][:4]:
        for x in _json(_saida("dnf", "-C", "advisory", "info", a, "--json")[1], []):
            r.append((x.get("Description") or x.get("Title", "")).strip()[:3000])
    return "\n\n".join(filter(None, r)) or "O Fedora não publicou notas para esta atualização."

def historico(n: int = 10) -> list[dict]:
    """As últimas vezes em que o dnf atualizou algo."""
    r = []
    for x in _json(_saida("dnf", "-C", "history", "list", "--json")[1], []):
        if "Upgrade" in x.get("actions", []):
            r.append({"id": x["id"], "quando": x["start_time"], "pacotes": x["altered_count"], "ok": x["status"] == "Ok", "comando": Path(x["command_line"].split(" ")[0]).name + " " + " ".join(
                w if "/" not in w else Path(w).name for w in x["command_line"].split(" ")[1:])})
    return r[:n]


# ================================================================ instalar
def preparado() -> int:
    return int(servico("Estado").get("preparado", 0))


def planejar(linhas: list[str]) -> dict:
    return servico("Planejar", "as", [x for x in linhas if x in DO_SERVICO])


def plano_texto(p: dict, linhas: list[str]) -> tuple[str, str] | None:
    """(título, explicação) do que vem junto de outra linha, ou None se nada vem."""
    if not p.get("extras"):
        return None
    partes = [f"{LINHAS[k][0]}: {', '.join(v[:6])}" + (f" e mais {len(v) - 6}" if len(v) > 6 else "") for k, v in p["extras"].items()]
    fim = "Uma dessas linhas está Desligada. Instalar mesmo assim?" if p.get("confirmar") else "Eles entram juntos."
    return "Isto precisa de pacotes de outra linha", "\n".join(partes) + "\n\n" + fim


def versoes_sidera() -> dict:
    """{"atual", "motivo", "versoes": [{"id", "versao", "quando", "mais_nova", "ultima", "sem_volta"}]} ou {"falha"}. Do git ou do repositório de pacotes."""
    if sp.usa():
        d = sp.ver(True)
        if d["erro"]:
            return {"falha": {"codigo": "pasta", "detalhe": d["erro"]}}
        t = sp.etiquetas() if d["motivo"] != "sem_git" else []
        return {"atual": d["versao"], "motivo": sp.MOTIVOS.get(d["motivo"], ""),
                "versoes": [{"id": x["versao"], "versao": x["versao"], "quando": x["quando"], "mais_nova": sp.numero(x["versao"]) > sp.numero(d["versao"]),
                             "ultima": x is t[0], "sem_volta": sp.sem_volta(x["versao"])} for x in t]}
    r = servico("Versoes")
    return r if "falha" in r else {"atual": re.sub(r"^\d+:|-[^-]*$", "", r["atual"]), "motivo": "", "versoes": [x | {"sem_volta": False} for x in r["versoes"]]}


def trocar_versao(v: dict) -> sc.Resultado:
    """Passa para a versão escolhida. Numa antiga, a linha Sidera fica desligada, para a nova não entrar de volta."""
    if not sp.usa():
        r = servico("TrocarVersao", "s", v["id"])
        return (False, texto_erro(r["falha"])) if "falha" in r else (True, "Começou. A versão escolhida entra quando você reiniciar.")
    ok, msg = sp.trocar(v["versao"])
    if ok:
        c, era = conf()["SIDERA"], sc._ler(FIXADA).strip()
        if not v["ultima"] and c != "desligada":
            FIXADA.parent.mkdir(parents=True, exist_ok=True)
            FIXADA.write_text(c)
            aplicar(SIDERA="desligada")
        elif v["ultima"]:
            if c == "desligada" and era in dict(ESCOLHAS):
                aplicar(SIDERA=era)
            FIXADA.unlink(missing_ok=True)
    barra()
    return ok, msg


def aviso_troca(v: dict) -> str:
    """O que a pessoa precisa saber antes de trocar."""
    t = ["Suas escolhas continuam como estão."]
    if not sp.usa():
        t.append("Os pacotes são baixados agora e entram quando você reiniciar.")
    if not v["ultima"]:
        t.append("A linha Sidera fica Desligada, para a versão mais nova não entrar de volta. Para voltar às novas, escolha a última aqui.")
    r = "\n\n".join(sc.sl.tr(x) for x in t)
    return r + ("\n\n" + sc.sl.tr("Esta versão é de antes desta tela. Para voltar, rode no terminal:") + "\n" + sp.comando_volta() if v["sem_volta"] else "")


def atualizar_pasta(d: dict, quais: list[str]) -> sc.Resultado:
    """A parte do "Instalar" que é da pasta do Sidera."""
    r = sp.trocar(da_pasta(d, quais))
    barra()
    return r


DISTROS = {"pacman": "sudo pacman -Syu", "zypper": "sudo zypper update", "apt": "sudo apt update && sudo apt upgrade"}


def da_distro() -> str:
    """Fora do Fedora, o comando que atualiza o sistema e o Noctalia. "" = o serviço cuida disso."""
    if versao_atual():
        return ""
    aur = next((x for x in ("paru", "yay") if shutil.which(x)), "")
    return f"{aur} -Syu" if aur and shutil.which("pacman") else next((c for p, c in DISTROS.items() if shutil.which(p)), "")


def abrir_distro() -> sc.Resultado:
    sc.abrir("kitty", "--hold", "sh", "-c", da_distro())
    return True, "Abri no terminal. Ele pergunta antes de instalar."


def instalar(linhas: list[str], confirmadas: list[str] = ()) -> dict:
    """Pede ao serviço. {"comecou": True}, {"confirmar": plano} ou {"falha": ...}."""
    return servico("Instalar", "asas", [x for x in linhas if x in DO_SERVICO], list(confirmadas))


def reiniciar_e_instalar() -> sc.Resultado:
    """Reinicia na hora: quem chama já perguntou."""
    r = servico("Reiniciar")
    return (False, texto_erro(r["falha"])) if "falha" in r else (True, "Reiniciando…")


def testes(ligar: bool) -> sc.Resultado:
    r = servico("Testes", "b", ligar)
    return (False, texto_erro(r["falha"])) if "falha" in r else (True, "Versões de teste ligadas." if ligar else "Versões de teste desligadas.")


def descartar() -> sc.Resultado:
    r = servico("Descartar")
    return (False, texto_erro(r["falha"])) if "falha" in r else (True, "O que estava baixado foi descartado.")


def baixar_fedora() -> sc.Resultado:
    r = servico("BaixarFedora")
    return (False, texto_erro(r["falha"])) if "falha" in r else (True, "Começou. Pode fechar esta janela: a atualização continua.")


def atualizar_apps() -> sc.Resultado:
    """Apps do Flathub: não precisam reiniciar nem de senha."""
    if spv._TESTE:
        return True, "teste: nada foi executado"
    REGISTRO_APPS.parent.mkdir(parents=True, exist_ok=True)
    with REGISTRO_APPS.open("w") as f:
        try:
            rc = subprocess.run(["flatpak", "update", "-y", "--noninteractive"], stdout=f, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True, timeout=3600).returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)
    if rc:
        t = sc._ler(REGISTRO_APPS)
        c = "espaco" if re.search(r"No space|not enough", t, re.I) else "sem_internet" if re.search(r"resolve|connect|network|timed? ?out", t, re.I) else "outro"
        return False, texto_erro({"codigo": c, "detalhe": (t.strip().splitlines() or [""])[-1] if c == "outro" else ""})
    _ver_apps(True)
    barra()
    return True, "Apps atualizados. Os que estão abertos mudam ao reabrir."


def abrir_firmware() -> sc.Resultado:
    sc.abrir("kitty", "--hold", "fwupdmgr", "update")
    return True, "O fwupd abriu no terminal e pergunta antes de instalar."


# ================================================================ barra
def barra(d: dict | None = None) -> None:
    """Deixa pronto o que o ícone da barra mostra. Ele só lê este arquivo."""
    d = d or guardado()
    n = total(d) if d and d["conf"]["ICONE"] == "1" else 0
    dica = sc.sl.tr(f"{n} atualizações esperando" if n > 1 else "1 atualização esperando")
    BARRA.parent.mkdir(parents=True, exist_ok=True)
    novo = BARRA.with_suffix(".novo")
    novo.write_text(json.dumps({"n": n, "dica": dica}, ensure_ascii=False))
    novo.replace(BARRA)


def icone_na_barra(ligar: bool) -> sc.Resultado:
    """Põe ou tira o ícone, sem mexer na ordem dos outros itens."""
    lados = sc.barra_widgets()
    onde = next((l for l, w in lados.items() if WIDGET in w), None)
    if ligar:
        passos = []                                             # contas configuradas antes desta versão não têm o 85-atualizacoes.toml
        if PLUGIN not in sc.nmsg("plugins", "list")[1]:
            passos.append(("plugins", "source", "add", FONTE_PLUGIN, "path", str(sc.DADOS / "sistema/noctalia")))
        if PLUGIN not in sc.nmsg("config-get", "plugins.enabled")[1]:
            passos.append(("plugins", "enable", PLUGIN))
        if PLUGIN not in sc.nmsg("config-get", f"widget.{WIDGET}")[1]:
            passos.append(("config-set", f"widget.{WIDGET}.type", json.dumps(f"{PLUGIN}:icone")))
        for x in passos:
            ok, out = sc.nmsg(*x)
            if not ok:
                return False, f"erro no Noctalia: {out}"
        if onde:
            return True, ""
        fim = lados.get("end") or []
        lados["end"] = [*fim[:1], WIDGET, *fim[1:]] if fim[:1] == ["sidera_rapido"] else [WIDGET, *fim]
    else:
        if not onde:
            return True, ""
        lados[onde].remove(WIDGET)
    if not any(lados.values()):                                 # o Noctalia não respondeu: gravar apagaria a barra
        return False, "O Noctalia não respondeu. Tente de novo."
    return sc.barra_definir(lados, "ícone de atualizações")


# ================================================================ aviso
def _hoje() -> str:
    return dt.date.today().isoformat()


def assinatura(d: dict) -> str:
    """Muda quando a lista muda. Serve para não repetir o mesmo aviso no mesmo dia."""
    t = [f"{k}:{i.get('id') or i['nome']}:{i.get('versao') or i['pacotes'][0]['para']}" for k in ativas(d) for i in d["novas"][k]]
    return hashlib.sha256("|".join(sorted(t) + [str(len(d["baixadas"]))]).encode()).hexdigest()[:16]


def _do_aviso(d: dict, k: str) -> list[dict]:
    """O que esta linha tem para avisar. Na automática, só o que puxa algo de outra linha e espera o ok da pessoa."""
    c = d["conf"][k.upper()]
    return d["novas"][k] if c == "avisar" else [i for i in d["novas"][k] if i.get("nome") in d.get("espera_ok", [])] if c == "automatica" and k in DO_SERVICO else []


def a_mostrar(d: dict) -> list[str]:
    """As linhas que pedem um aviso: as marcadas Avisar com novidade, e as automáticas que precisam de um ok."""
    return [k for k in LINHAS if _do_aviso(d, k)]


def pode_mostrar(d: dict, agora: str = "") -> bool:
    if not a_mostrar(d) and not d["baixadas"]:
        return False
    v, hoje = _json(sc._ler(AVISOS), {}), agora or _hoje()
    if v.get("depois") == hoje:                                 # "Depois": silêncio até amanhã
        return False
    return not (v.get("dia") == hoje and v.get("lista") == assinatura(d))


def marcar(d: dict, depois: bool = False) -> None:
    AVISOS.parent.mkdir(parents=True, exist_ok=True)
    velho = {k: v for k, v in _json(sc._ler(AVISOS), {}).items() if k == "icone_posto"}
    AVISOS.write_text(json.dumps(velho | {"dia": _hoje(), "lista": assinatura(d)} | ({"depois": _hoje()} if depois else {})))


def frases_aviso(d: dict) -> list[tuple[str, str]]:
    """[(linha, texto)] do pop-up, como na tela: "Sistema: 12 pacotes, pede reinício"."""
    r = []
    for k in sorted(a_mostrar(d), key=("seguranca", "sidera", "noctalia", "sistema", "apps").index):
        itens = _do_aviso(d, k)
        n = len(itens)
        if k == "seguranca" and d["conf"]["SEGURANCA"] == "automatica":
            fala = f"Segurança: {n} correções precisam do seu ok" if n > 1 else "Segurança: 1 correção precisa do seu ok"
        elif d["conf"][k.upper()] == "automatica":
            fala = f"{LINHAS[k][0]}: {n} pacotes precisam do seu ok" if n > 1 else f"{LINHAS[k][0]}: 1 pacote precisa do seu ok"
        elif k == "sidera":
            fala = f"Sidera: {n} novidades" if n > 1 else "Sidera: 1 novidade"
        elif k == "noctalia":
            fala = "Noctalia: versão nova já testada"
        elif k == "apps":
            fala = f"Aplicativos: {n} novos" if n > 1 else f"Aplicativos: {itens[0]['nome']}"
        else:
            nome = LINHAS[k][0]
            fala = (f"{nome}: {n} pacotes" if n > 1 else f"{nome}: 1 pacote") + (", pede reinício" if any(i["critico"] for i in itens) else "")
        r.append((k, fala))
    if d["baixadas"] and not r:
        r.append(("sistema", "Já baixado, falta só reiniciar"))
    return r


def titulo_aviso(d: dict) -> tuple[str, str]:
    linhas = a_mostrar(d)
    if not linhas:
        return "Falta reiniciar", "As atualizações já foram baixadas."
    n = sum(len(_do_aviso(d, k)) for k in linhas)
    b = sum(i.get("tamanho", 0) for k in linhas for i in _do_aviso(d, k))
    return "Tem novidade no Sidera", (f"{n} atualizações" if n > 1 else "1 atualização") + (f", {tamanho(b)}" if b else "")


def _limitada() -> bool:
    return bool(re.search(r"^(yes|sim|guess-yes|yes \(guessed\))", _saida("nmcli", "-g", "GENERAL.METERED", "device", "show", tempo=10)[1], re.M)) if shutil.which("nmcli") else False


def _arrumar() -> None:
    """Uma vez por conta: tira o temporizador da versão antiga e põe o ícone na barra de quem já tinha o Sidera."""
    for n in ("sidera-atualizacoes.timer", "sidera-atualizacoes.service"):
        spv.unidade(n, None)
    v = _json(sc._ler(AVISOS), {})
    if not v.get("icone_posto") and conf()["ICONE"] == "1" and icone_na_barra(True)[0]:
        AVISOS.parent.mkdir(parents=True, exist_ok=True)
        AVISOS.write_text(json.dumps(v | {"icone_posto": True}))


def avisar() -> sc.Resultado:
    if not linhas():
        return True, "sem o serviço de atualizações"
    _arrumar()
    c = conf()
    if c["APPS"] != "desligada" and not _limitada():
        a = _ver_apps(False)["apps"]
        if a and c["APPS"] == "automatica":
            atualizar_apps()
    if sp.usa() and c["SIDERA"] != "desligada" and not _limitada():
        p = sp.ver(time.time() - sp.ver(False)["quando"] > ESPERA_APPS)
        if p["nova"] and c["SIDERA"] == "automatica":
            sp.trocar(p["nova"])
    d = guardado()
    if not d:
        return True, "ainda não procurei"
    barra(d)
    if servico("Estado").get("fase"):
        return True, "há uma atualização em andamento"
    if not pode_mostrar(d):
        return True, "nada a avisar"
    ok, mudo = sc.nmsg("notification-dnd-status")
    if not ok or "on" in mudo.split():                          # Não perturbe, ou outro desktop: tenta de novo na próxima
        return True, "sem avisos agora"
    marcar(d)
    # fora deste serviço, senão a janela fecha junto com ele
    sc.run("systemd-run", "--user", "--collect", "--quiet", sys.executable, str(Path(__file__).resolve().with_name("sidera-aviso-atualizacoes")))
    return True, "aviso mostrado"


if __name__ == "__main__":
    fazer = {"procurar": lambda: (lambda d: (not d.get("erro"), d.get("erro") or frase(d)))(procurar()), "avisar": avisar,
             "barra": lambda: (barra(), (True, "feito"))[1]}.get(sys.argv[1] if len(sys.argv) == 2 else "")
    if not fazer:
        sys.exit(__doc__)
    _ok, _msg = fazer()
    print(_msg)
    sys.exit(0 if _ok else 1)
