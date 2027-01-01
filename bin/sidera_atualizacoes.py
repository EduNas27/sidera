"""Atualizações do sistema: pacotes do Fedora (dnf), apps Flatpak, firmware e a versão nova do Fedora.

Procurar não pede senha e não muda nada. Instalar passa pelo pkexec e roda num serviço do systemd, fora do app: fechar a janela no meio não
interrompe o dnf. Os dois modos são os do Fedora: baixar e instalar ao reiniciar (o mais seguro) ou instalar com o sistema em uso.
O firmware só é mostrado; quem quiser instala pelo fwupd, que pergunta antes.

Uso: sidera_atualizacoes.py procurar | avisar      (avisar = o que o temporizador chama)
"""
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
import urllib.request
from pathlib import Path

import sidera_comum as sc
import sidera_papeis_vivo as spv

CONF = sc.CFG / "sidera" / "atualizacoes.conf"
GUARDADO = sc.CACHE / "atualizacoes.json"
REGISTRO = Path("/run/sidera-atualizar.log")                  # o serviço escreve; todos leem
REGISTRO_APPS = sc.CACHE / "atualizar-apps.log"
ESTADO_DNF = Path("/usr/lib/sysimage/libdnf5/offline/offline-transaction-state.toml")
BODHI = "https://bodhi.fedoraproject.org/releases/?state=current&rows_per_page=100"
UNIDADE = "sidera-atualizacoes"                               # o aviso (da pessoa)
SERVICO = "sidera-atualizar"                                  # a instalação (do sistema)
FIM = "SIDERA-FIM"
FABRICA = {"AVISO": "nunca", "SO_SEG": "0", "MODO": "reiniciar"}
AVISOS = {"nunca": "Nunca", "dia": "Todo dia", "semana": "Toda semana"}
MODOS = {"reiniciar": "Ao reiniciar (mais seguro)", "agora": "Agora, com o sistema em uso"}
GRUPOS = {"seguranca": "Segurança", "area": "Área de trabalho do Sidera", "nucleo": "Núcleo e drivers", "resto": "Programas e bibliotecas"}
GRAVIDADE = {"Critical": (4, "crítica"), "Important": (3, "importante"), "Moderate": (2, "moderada"), "Low": (1, "baixa")}
_AREA = re.compile(r"(umbriel|noctalia|luciole|kitty|rofi|sidera|constelacao|starship|fastfetch|gpu-screen-recorder|gtk4|libadwaita|xdg-desktop-portal)")
_NUCLEO = re.compile(r"(kernel|mesa|linux-firmware|systemd|glibc|libdrm|dracut|grub2|microcode_ctl|plymouth|NetworkManager|pipewire|bluez)")


def tem_dnf() -> bool:
    return shutil.which("dnf5") is not None


# ================================================================ opções
def conf() -> dict:
    d = sc._ler_conf(CONF)
    c = {k: d.get(k, v) for k, v in FABRICA.items()}
    c["AVISO"] = c["AVISO"] if c["AVISO"] in AVISOS else FABRICA["AVISO"]
    c["MODO"] = c["MODO"] if c["MODO"] in MODOS else FABRICA["MODO"]
    return c


def aplicar(**novo) -> sc.Resultado:
    c = conf() | novo
    CONF.parent.mkdir(parents=True, exist_ok=True)
    CONF.write_text("# Sidera: atualizações (app Sidera → Atualizações)\n" + "".join(f'{k}="{c[k]}"\n' for k in FABRICA))
    if c["AVISO"] == "nunca":
        for n in (f"{UNIDADE}.timer", f"{UNIDADE}.service"):
            spv.unidade(n, None)
        return True, "Atualizações configuradas."
    quando = {"dia": "daily", "semana": "weekly"}[c["AVISO"]]
    ok, out = spv.unidade(f"{UNIDADE}.service", "[Unit]\nDescription=Sidera: procura atualizações e avisa\nAfter=graphical-session.target\n\n[Service]\nType=oneshot\n"
                          f"ExecStart={spv.programa('sidera_atualizacoes.py', 'avisar')}\nNice=10\n", ligar=False)
    if ok:
        arq = spv.UNIDADES / f"{UNIDADE}.timer"
        texto = (f"[Unit]\nDescription=Sidera: quando procurar atualizações\n\n[Timer]\nOnCalendar={quando}\nPersistent=true\nRandomizedDelaySec=20min\n"
                 "\n[Install]\nWantedBy=timers.target\n")
        mudou = arq.exists() and arq.read_text() != texto
        ok, out = spv.unidade(arq.name, texto)
        if ok and mudou and not spv._TESTE:
            ok, out = sc.run("systemctl", "--user", "restart", arq.name)
    return (True, "Atualizações configuradas.") if ok else (False, out)


# ================================================================ procurar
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


def _pacotes(renovar: bool) -> dict:
    """{"itens": [...], "erro": ""}: um item por projeto (ImageMagick e ImageMagick-libs são um só)."""
    # -y: numa conta comum, o dnf só lê um índice assinado depois de aceitar a chave (que veio no pacote do repositório)
    ok, out, err = _saida("dnf", "-y", *(["--refresh"] if renovar else []), "repoquery", "--upgrades", "--queryformat",
                          "%{name}|%{arch}|%{evr}|%{downloadsize}|%{repoid}|%{source_name}|%{summary}\\n", tempo=400)
    if not ok:
        return {"itens": [], "erro": (err.splitlines() or ["o dnf não respondeu"])[-1]}
    novos = [x.split("|", 6) for x in out.splitlines() if x.count("|") >= 6]
    if not novos:
        return {"itens": [], "erro": ""}
    tenho: dict = {}
    for x in _saida("rpm", "-qa", "--qf", "%{name}|%{arch}|%{evr}\n")[1].splitlines():
        n, a, v = x.split("|")
        tenho[(n, a)] = v
    avisos: dict = {}
    for a in _json(_saida("dnf", "-C", "advisory", "list", "--updates", "--json")[1], []):
        avisos.setdefault(a["nevra"], []).append(a)
    itens: dict = {}
    for n, a, v, tam, repo, fonte, resumo in novos:
        i = itens.setdefault(fonte or n, {"nome": fonte or n, "pacotes": [], "tamanho": 0, "avisos": [], "peso": 0, "seguranca": False, "repo": repo, "resumo": resumo})
        i["pacotes"].append({"nome": n, "de": tenho.get((n, a), ""), "para": v})
        i["tamanho"] += int(tam or 0)
        if n == i["nome"]:
            i["resumo"] = resumo
        for av in avisos.get(f"{n}-{v}.{a}", []):
            if av["name"] not in i["avisos"]:
                i["avisos"].append(av["name"])
            if av["type"] == "security":
                i["seguranca"], i["peso"] = True, max(i["peso"], GRAVIDADE.get(av["severity"], (0, ""))[0])
    for i in itens.values():
        i["grupo"] = "seguranca" if i["seguranca"] else "area" if _AREA.match(i["nome"]) else "nucleo" if _NUCLEO.match(i["nome"]) else "resto"
    return {"itens": sorted(itens.values(), key=lambda i: (-i["peso"], i["nome"].lower())), "erro": ""}


def _apps() -> list[dict]:
    if not shutil.which("flatpak"):
        return []
    r = []
    for x in _saida("flatpak", "remote-ls", "--updates", "--columns=application,name,version,origin")[1].splitlines():
        c = (x.split("\t") + [""] * 4)[:4]
        if c[0]:
            r.append({"id": c[0], "nome": c[1] or c[0], "versao": c[2], "origem": c[3]})
    return r


def _firmware() -> list[dict]:
    if not shutil.which("fwupdmgr"):
        return []
    d = _json(_saida("fwupdmgr", "get-updates", "--json", tempo=60)[1], {})
    return [{"nome": x.get("Name", "?"), "de": x.get("Version", ""), "para": x["Releases"][0].get("Version", ""),
             "urgente": x["Releases"][0].get("Urgency") in ("high", "critical")} for x in d.get("Devices", []) if x.get("Releases")]


def versao_atual() -> int:
    m = re.search(r'^VERSION_ID="?(\d+)', sc._ler("/etc/os-release"), re.M)
    return int(m[1]) if m and re.search(r"^ID=\"?fedora", sc._ler("/etc/os-release"), re.M) else 0


def _fedora() -> dict:
    """Até quando esta versão recebe atualizações e qual a próxima já lançada, do calendário do próprio Fedora."""
    eu, r = versao_atual(), {"atual": versao_atual(), "ate": "", "nova": 0}
    if not eu:
        return r
    try:
        with urllib.request.urlopen(BODHI, timeout=20) as f:
            todas = [x for x in json.load(f)["releases"] if x.get("id_prefix") == "FEDORA" and str(x.get("version", "")).isdigit()]
    except (OSError, ValueError, KeyError):                     # sem resposta: vale o que já se sabia desta versão
        velho = _json(sc._ler(GUARDADO), {}).get("fedora", {})
        return velho if velho.get("atual") == eu else r
    r["ate"] = next((x.get("eol") or "" for x in todas if int(x["version"]) == eu), "")
    r["nova"] = min((int(x["version"]) for x in todas if int(x["version"]) > eu), default=0)       # uma versão por vez
    return r


def _reinicio() -> bool:
    d = _json(_saida("dnf", "-C", "needs-restarting", "--json")[1], [])
    return any(x.get("reboot_required") for x in d if isinstance(x, dict))


def procurar(renovar: bool = True) -> dict:
    """Consulta tudo e guarda. Só o primeiro dnf usa a rede: os outros leem o que ele baixou."""
    if not tem_dnf():
        return {"erro": "Esta parte usa o dnf do Fedora, e ele não está neste sistema."}
    with cf.ThreadPoolExecutor(5) as p:
        t = {"p": p.submit(_pacotes, renovar), "apps": p.submit(_apps), "firmware": p.submit(_firmware), "fedora": p.submit(_fedora), "reinicio": p.submit(_reinicio)}
    pac = t["p"].result()
    d = {"quando": time.time(), "itens": pac["itens"], "erro": pac["erro"]} | {k: t[k].result() for k in ("apps", "firmware", "fedora", "reinicio")}
    if not d["erro"]:
        GUARDADO.parent.mkdir(parents=True, exist_ok=True)
        novo = GUARDADO.with_suffix(".novo")
        novo.write_text(json.dumps(d, ensure_ascii=False))
        novo.replace(GUARDADO)
    return d


def guardado() -> dict | None:
    """O que a última procura achou. Se o rpm mudou depois dela, não serve mais."""
    try:
        d = json.loads(GUARDADO.read_text())
        if max(p.stat().st_mtime for p in Path("/usr/lib/sysimage/rpm").glob("rpmdb.sqlite*")) > d["quando"] + 1:
            return None
        return d
    except (OSError, ValueError, KeyError):
        return None


def tamanho(b: float) -> str:
    return sc.sl.decimal(f"{b / 1e9:.1f} GB") if b >= 1e9 else f"{b / 1e6:.0f} MB" if b >= 1e6 else f"{max(1, b / 1e3):.0f} KB"


def _s(n: int, um: str, muitos: str) -> str:
    return f"{n} {um if n == 1 else muitos}"


def resumo(d: dict) -> tuple[str, str]:
    """(título, detalhe) do topo da tela."""
    if d.get("erro"):
        return "Não consegui procurar", d["erro"]
    n, seg = len(d["itens"]), sum(i["seguranca"] for i in d["itens"])
    if not n and not d["apps"]:
        return "Tudo em dia", "Nenhuma atualização do Fedora nem dos apps Flatpak."
    partes = [tamanho(sum(i["tamanho"] for i in d["itens"])) + " para baixar"] if n else []
    partes += [_s(seg, "corrige falha de segurança", "corrigem falhas de segurança")] if seg else []
    partes += [_s(len(d["apps"]), "app Flatpak", "apps Flatpak")] if d["apps"] and n else []
    return (_s(n, "atualização do Fedora", "atualizações do Fedora") if n else _s(len(d["apps"]), "app Flatpak para atualizar", "apps Flatpak para atualizar")), " · ".join(partes)


def quando(t: float) -> str:
    d, h = dt.datetime.fromtimestamp(t), dt.datetime.now()
    return f"hoje às {d:%H:%M}" if d.date() == h.date() else f"ontem às {d:%H:%M}" if (h.date() - d.date()).days == 1 else f"em {d:%d/%m às %H:%M}"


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
    """Versão do Fedora de uma atualização já baixada, esperando reiniciar (0 = nenhuma). Só conta o que veio do dnf: a loja guarda as dela no mesmo lugar."""
    try:
        e = tomllib.loads(ESTADO_DNF.read_text())["offline-transaction-state"]
        return int(e["target_releasever"]) if e["status"] in ("download-complete", "ready") and e["cmd_line"] != "dnf5daemon-server" else 0
    except (OSError, ValueError, KeyError):
        return 0


def ponto_antes() -> bool:
    """O dnf cria um ponto de restauração sozinho?"""
    return sc.tem_snapper() and any(Path("/etc/dnf/libdnf5-plugins/actions.d").glob("snapper.actions"))


def comando(tipo: str, versao: int = 0) -> list[str]:
    """O que roda como administrador. Nada aqui vem de texto digitado."""
    dnf = {"reiniciar": "dnf -y upgrade --offline", "agora": "dnf -y upgrade", "versao": f"dnf -y system-upgrade download --releasever={int(versao)}"}
    base, _, seg = tipo.partition("-")
    linha = dnf[base] + (" --security" if seg == "seguranca" else "")
    return ["systemd-run", f"--unit={SERVICO}", "--collect", "--quiet", "--expand-environment=no", "--description=Sidera: atualização do sistema",
            "--property=Type=exec",                             # só volta depois de abrir o registro novo: senão leríamos o fim do anterior
            f"--property=StandardOutput=truncate:{REGISTRO}", "--property=StandardError=inherit", f"--setenv=LANG={os.environ.get('LANG', 'C.UTF-8')}",
            "systemd-inhibit", "--what=shutdown:sleep", "--who=Sidera", "--why=Atualizando o sistema", "sh", "-c", f'{linha}; echo "{FIM} $?"']


def _admin(*cmd: str, tempo: int = 300) -> sc.Resultado:
    if spv._TESTE:
        return True, "teste: nada foi executado"
    ok, out = sc.run("pkexec", *cmd, timeout=tempo)
    return ok, out if ok else "Cancelado: sem a senha, nada foi feito." if "dismissed" in out or "Not authorized" in out else (out.splitlines() or ["não deu certo"])[-1]


def rodando() -> bool:
    return sc.run("systemctl", "is-active", SERVICO)[1].splitlines()[:1] in (["active"], ["activating"])


def instalar(so_seguranca: bool = False, versao: int = 0) -> sc.Resultado:
    if rodando():
        return False, "Já há uma atualização em andamento."
    ok, out = _admin(*comando("versao" if versao else conf()["MODO"] + ("-seguranca" if so_seguranca else ""), versao))
    return (True, "Começou. Pode fechar esta janela: a atualização continua.") if ok else (False, out)


def progresso() -> dict:
    """Lê o registro: {"fim": None ou o código de saída, "parte": 0 a 1, "linha": o que está fazendo}."""
    t = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", sc._ler(REGISTRO)).replace("\r", "\n")
    fim = re.search(rf"^{FIM} (\d+)$", t, re.M)
    passos = re.findall(r"^\[\s*(\d+)/(\d+)\]\s*(.+?)(?:\s+\d+%.*)?$", t, re.M)
    r = {"fim": int(fim[1]) if fim else None, "parte": 0.0, "linha": ""}
    if passos:
        a, b, nome = passos[-1]
        r["parte"], r["linha"] = min(1.0, int(a) / max(1, int(b))), f"{a} de {b}: {nome.strip()}"
    else:
        r["linha"] = next((x.strip() for x in reversed(t.splitlines()) if x.strip() and not x.startswith(FIM)), "")
    if r["fim"]:
        linhas = [x.strip() for x in t.splitlines() if x.strip() and not x.startswith((FIM, "["))]
        r["linha"] = " ".join(linhas[-4:])[-400:] or f"o dnf parou com o código {r['fim']}"
    return r


def reiniciar_e_instalar() -> sc.Resultado:
    """Reinicia na hora: quem chama já perguntou."""
    return _admin("dnf", "-y", "offline", "reboot")


def descartar() -> sc.Resultado:
    ok, out = _admin("dnf", "-y", "offline", "clean")
    return (True, "O que estava baixado foi descartado.") if ok else (False, out)


def atualizar_apps() -> sc.Resultado:
    """Apps Flatpak: não precisam reiniciar nem de senha."""
    if spv._TESTE:
        return True, "teste: nada foi executado"
    REGISTRO_APPS.parent.mkdir(parents=True, exist_ok=True)
    with REGISTRO_APPS.open("w") as f:
        try:
            rc = subprocess.run(["flatpak", "update", "-y", "--noninteractive"], stdout=f, stderr=f, stdin=subprocess.DEVNULL, start_new_session=True, timeout=3600).returncode
        except (OSError, subprocess.TimeoutExpired) as e:
            return False, str(e)
    if rc:
        return False, (sc._ler(REGISTRO_APPS).splitlines() or ["o Flatpak não terminou"])[-1]
    try:                                                        # a lista guardada já não vale para os apps
        GUARDADO.write_text(json.dumps(json.loads(GUARDADO.read_text()) | {"apps": []}, ensure_ascii=False))
    except (OSError, ValueError):
        pass
    return True, "Apps atualizados. Os que estão abertos mudam ao reabrir."


def abrir_firmware() -> sc.Resultado:
    sc.abrir("kitty", "--hold", "fwupdmgr", "update")
    return True, "O fwupd abriu no terminal e pergunta antes de instalar."


# ================================================================ aviso
def avisar() -> sc.Resultado:
    if rodando() or preparado():
        return True, "já há uma atualização em andamento ou esperando reiniciar"
    d, c = procurar(), conf()
    if d.get("erro"):
        return False, d["erro"]
    seg = [i for i in d["itens"] if i["seguranca"]]
    if not (seg if c["SO_SEG"] == "1" else d["itens"] or d["apps"] or d["fedora"]["nova"]):
        return True, "nada a avisar"
    titulo, corpo = resumo(d)
    if d["fedora"]["nova"]:
        corpo = f"{corpo}\nO Fedora {d['fedora']['nova']} já foi lançado."
    ok, out = sc.run("notify-send", "-a", "Sidera", "-i", "software-update-available", "-A", "ver=" + sc.sl.tr("Ver"), sc.sl.tr(titulo), sc.sl.tr(corpo), timeout=900)
    if ok and out.strip() == "ver":                             # fora deste serviço, senão a janela fecha junto com ele
        sc.run("systemd-run", "--user", "--collect", "--quiet", sys.executable, str(Path(__file__).resolve().with_name("sidera-app")), "--atualizacoes")
    return True, titulo


if __name__ == "__main__":
    fazer = {"procurar": lambda: (lambda d: (not d.get("erro"), " · ".join(resumo(d))))(procurar()), "avisar": avisar}.get(sys.argv[1] if len(sys.argv) == 2 else "")
    if not fazer:
        sys.exit(__doc__)
    _ok, _msg = fazer()
    print(_msg)
    sys.exit(0 if _ok else 1)
