"""ISO em dia sem ninguém mandar: procura o que saiu de novo (Fedora, Noctalia, Sidera e o resto), gera, confere e avisa. Sem interface.

Nada sai deste PC: a ISO automática nunca é enviada, mesmo com um destino escolhido na aba Nuvem.
Um Fedora novo vira uma ISO de teste à parte. A principal só passa para ele quando a pessoa manda (adotar).
"""
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import montador as m

MODOS = {"desligado": "Desligado", "avisar": "Só avisar", "gerar": "Gerar sozinho"}
CADA = {"diario": ("Todo dia", 1), "semanal": ("Toda semana", 7), "mensal": ("Todo mês", 30)}
GUARDAR = (1, 2, 3, 5, 10)
PADRAO = {"modo": "desligado", "cada": "semanal", "guardar": 3, "buscou": 0.0, "passou": 0.0, "novo": {}, "tentou": {}, "resultado": ""}
GRUPOS = (("noctalia", "Noctalia", re.compile(r"noctalia|umbriel|luciole")), ("kernel", "Kernel", re.compile(r"kernel(-core)?$")), ("resto", "Fedora e Terra", re.compile("")))
ESPELHO = os.environ.get("ESPELHO") or "https://fedora.c3sl.ufpr.br/linux"            # o mesmo de iso.sh: o que ele ainda não tem não entra
TERRA = "https://repos.fyralabs.com/terra"
BODHI = "https://bodhi.fedoraproject.org/releases/?state=current&rows_per_page=50"
RECEITA = "https://forge.fedoraproject.org/releng/kiwi-descriptions"
UNIDADE = "sidera-iso-renovar"
NAO_MUDA_A_ISO = (".", ":!docs", ":!README*.md", ":!iso/*.md", ":!iso/testes", ":!iso/ferramentas/*.py", ":!iso/sidera-iso")      # commit só nisto não pede ISO nova
ESSENCIAIS = ("sidera", "sidera-app", "sidera-tema", "sidera-boot", "sidera-release", "noctalia", "noctalia-greeter", "umbriel", "kernel-core", "greetd", "anaconda-core")


# ================================================================ o que fica guardado
def _arq() -> Path:
    return m.CONF.parent / "renovar.json"


def estado() -> dict:
    try:
        d = json.loads(_arq().read_text())
    except (OSError, ValueError):
        d = {}
    d = {k: d[k] if isinstance(d, dict) and isinstance(d.get(k), (int, float) if type(v) is float else type(v)) else v for k, v in PADRAO.items()}
    for k, vale in (("modo", MODOS), ("cada", CADA), ("guardar", GUARDAR)):
        if d[k] not in vale:
            d[k] = PADRAO[k]
    return d


def mudar(**novo) -> dict:
    d = estado() | novo
    _arq().parent.mkdir(parents=True, exist_ok=True)
    tmp = _arq().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(_arq())
    return d


# ================================================================ procurar
def _baixar(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sidera-iso"}), timeout=25) as r:
        return r.read()


def _existe(url: str) -> bool:
    try:
        return bool(_baixar(url))
    except OSError:
        return False


def chave_terra(fedora: str) -> Path:
    """A chave do Terra para esse Fedora. Vem do pacote terra-gpg-keys, assinado pela chave que já está na receita."""
    nome = f"RPM-GPG-KEY-terra{fedora}"
    base = m.PADRAO["fedora"]
    if fedora == base:
        return m.RAIZ / "receita" / nome
    guardada = m.CONF.parent / nome
    if guardada.is_file():
        return guardada
    with tempfile.TemporaryDirectory() as t:
        ok, out = m.rodar("dnf", "-q", "download", "--destdir", t, "--disablerepo=*", f"--repofrompath=sidera-iso-terra,{TERRA}{base}", "--setopt=sidera-iso-terra.gpgcheck=0", f"--setopt=cachedir={_cache()}",
                          "--arch=noarch", "terra-gpg-keys", timeout=120)
        rpm = next(Path(t).glob("*.rpm"), None)
        if not ok or not rpm:
            raise ValueError("não consegui baixar as chaves do Terra: " + out[-200:])
        db = ("--dbpath", f"{t}/db")
        m.rodar("rpmkeys", *db, "--import", m.RAIZ / "receita" / f"RPM-GPG-KEY-terra{base}")
        ok, out = m.rodar("rpmkeys", *db, "--define", "_pkgverify_level signature", "--checksig", rpm)
        if not ok:
            raise ValueError("a assinatura das chaves do Terra não confere")
        with rpm.open("rb") as f:
            a = subprocess.run(["rpm2cpio"], stdin=f, capture_output=True, check=True).stdout
        subprocess.run(["cpio", "-idm", "--quiet", "--no-absolute-filenames"], input=a, cwd=t, check=True, stderr=subprocess.DEVNULL)
        achada = next((x for x in Path(t).rglob(nome) if x.is_file()), None)
        if not achada:
            raise ValueError(f"o Terra ainda não tem a chave do Fedora {fedora}")
        guardada.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(achada, guardada)
    return guardada


def _cache() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "sidera-iso/dnf"


def fedora_novo(atual: str) -> dict:
    """{"n", "fim", "falta": [...]} do Fedora estável mais novo que o da ISO, ou {}. falta = o que ainda impede uma ISO com ele."""
    lancados = {int(r["version"]): r.get("eol") or "" for r in json.loads(_baixar(BODHI))["releases"] if r.get("id_prefix") == "FEDORA" and r.get("state") == "current" and str(r.get("version")).isdigit()}
    n = max(lancados, default=0)
    if n <= int(atual):
        return {}
    falta = []
    ok, out = m.rodar("git", "ls-remote", "--heads", RECEITA, f"refs/heads/f{n}")
    if not ok or not out.strip():
        falta.append("a receita oficial da ISO")
    if not _existe(f"{ESPELHO}/releases/{n}/Everything/x86_64/os/repodata/repomd.xml"):
        falta.append("os pacotes no espelho")
    if not _existe(f"{TERRA}{n}/repodata/repomd.xml"):
        falta.append("o repositório Terra")
    else:
        try:
            chave_terra(str(n))
        except ValueError:
            falta.append("a chave do Terra")
    return {"n": str(n), "fim": lancados[n] or m.PADRAO["fim"], "falta": falta}


def _evr(a: tuple, b: tuple) -> int:
    import rpm
    return rpm.labelCompare(a, b)


def na_iso(fedora: str) -> tuple[int, dict]:
    """(geração, {nome: (época, versão, revisão)}) da última ISO com esse Fedora."""
    for g in m.historico():
        if g["dados"].get("fedora", m.PADRAO["fedora"]) != fedora:
            continue
        try:
            linhas = (m.SAIDA / f"geracao-{g['n']}.pacotes.txt").read_text().splitlines()
        except OSError:
            continue
        return g["n"], {c[0]: ("0" if c[1] == "(none)" else c[1], c[2], c[3]) for x in linhas if len(c := x.split("|")) > 4}
    return 0, {}


def pacotes_novos(fedora: str, tem: dict) -> list[dict]:
    """O que está mais novo nos repositórios do que na ISO. O Fedora vale sobre o Terra, como na receita."""
    if not tem:
        return []
    repos = {"sf": f"{ESPELHO}/releases/{fedora}/Everything/x86_64/os/", "su": f"{ESPELHO}/updates/{fedora}/Everything/x86_64/", "st": f"{TERRA}{fedora}"}
    ok, out = m.rodar("dnf", "-q", "repoquery", "--refresh", f"--setopt=cachedir={_cache()}", "--setopt=excludepkgs=", "--disablerepo=*", *(f"--repofrompath={k},{u}" for k, u in repos.items()),
                      *(f"--setopt={k}.skip_if_unavailable=0" for k in repos), *(f"--setopt={k}.gpgcheck=0" for k in repos), "--arch=x86_64,noarch", "--qf", "%{name}|%{epoch}|%{version}|%{release}|%{repoid}\n", *tem, timeout=300)
    if not ok:
        raise ValueError("não consegui consultar os repositórios; veja a internet")
    melhor: dict[str, dict] = {}
    for linha in out.splitlines():
        c = linha.split("|")
        if len(c) != 5 or c[0] not in tem:
            continue
        lado = "terra" if c[4] == "st" else "fedora"
        v, antes = tuple(c[1:4]), melhor.setdefault(c[0], {}).get(lado)
        if not antes or _evr(v, antes) > 0:
            melhor[c[0]][lado] = v
    r = []
    for nome, lados in sorted(melhor.items()):
        v = lados.get("fedora") or lados["terra"]
        if _evr(v, tem[nome]) > 0:
            r.append({"nome": nome, "de": "-".join(tem[nome][1:]), "para": "-".join(v[1:]), "grupo": next(g for g, _, rx in GRUPOS if rx.match(nome))})
    return r


def marca(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:16]


def procurar(e: dict | None = None) -> dict:
    """Consulta tudo e guarda. ValueError ou OSError se não der para saber."""
    e = e or m.escolhas()
    geracao, tem = na_iso(e["fedora"])
    fed = fedora_novo(e["fedora"])
    nosso = m.novidades()
    d = next((g["dados"] for g in m.historico() if g["n"] == geracao), {})
    antes, agora = d.get("versoes", {}), m.versoes()
    commits = []
    if d.get("sidera") and d["sidera"] != nosso["commit"]:
        ok, lista = m.rodar("git", "log", "--no-merges", "--format=%s", f"{d['sidera']}..HEAD", "--", *NAO_MUDA_A_ISO, cwd=m.SIDERA)
        commits = lista.splitlines() if ok else ["O código do Sidera mudou"]
    versoes = [f"{nome} {antes[k]} → {agora[k]}" for k, nome in (("sidera", "Sidera"), ("constelacao", "Constelação"), ("musica", "Sidera Música")) if antes.get(k) and agora[k] and antes[k] != agora[k]]
    n = {"geracao": geracao, "base": e["fedora"], "fedora": fed, "pacotes": pacotes_novos(e["fedora"], tem), "sidera": commits, "versoes": versoes}
    n["marca"] = marca([n["base"], n["pacotes"], commits, agora])
    mudar(novo=n, buscou=time.time())
    return n


def tem_novo(n: dict) -> bool:
    return bool(n and (not n["geracao"] or n["pacotes"] or n["sidera"] or n["versoes"]))


def resumo(n: dict) -> str:
    """Uma linha: o que há de novo."""
    if not n:
        return "Ainda não procurei."
    p = []
    if n["fedora"]:
        p.append(f"Fedora {n['fedora']['n']}")
    p += n["versoes"] or (["Sidera"] if n["sidera"] else [])
    for g, nome, _ in GRUPOS[:2]:
        if x := next((y for y in n["pacotes"] if y["grupo"] == g), None):
            p.append(f"{nome} {x['para'].rsplit('-', 1)[0]}" if x["nome"] in ("noctalia", "kernel-core", "kernel") else nome)
    resto = sum(x["grupo"] == "resto" for x in n["pacotes"])
    if resto:
        p.append(f"{resto} pacote{'s' if resto > 1 else ''} do Fedora ou do Terra")
    return ", ".join(p) or ("Tudo em dia." if n["geracao"] else "Ainda não há ISO para comparar.")


# ================================================================ gerar e conferir
def conferir_iso(n: int, e: dict) -> list[str]:
    """Os problemas de uma ISO pronta; [] = passou. Não liga a ISO: isso só um PC prova."""
    iso, ruins = m.SAIDA / f"geracao-{n}.iso", []
    if not m.rodar("sha256sum", "-c", "--quiet", f"{iso.name}.sha256", cwd=m.SAIDA, timeout=300)[0]:
        ruins.append("a soma do arquivo não confere")
    try:
        linhas = (m.SAIDA / f"geracao-{n}.pacotes.txt").read_text().splitlines()
    except OSError:
        linhas = []
    tem = {c[0]: c[2] for x in linhas if len(c := x.split("|")) > 4}
    if falta := [x for x in ESSENCIAIS if x not in tem]:
        ruins.append("faltam pacotes: " + ", ".join(falta))
    if tem.get("sidera") and tem["sidera"] != m.versoes()["sidera"]:
        ruins.append(f"traz o Sidera {tem['sidera']}, e não o {m.versoes()['sidera']}")
    if tem.get("sidera-release") and tem["sidera-release"] != e["fedora"]:
        ruins.append(f"diz que é o Fedora {tem['sidera-release']}, e não o {e['fedora']}")
    ok, out = m.rodar("podman", "run", "--rm", "--network=none", "--security-opt", "label=disable", "-v", f"{m.SAIDA}:/s:ro", "-v", f"{m.RAIZ}/ferramentas/conferir-iso.sh:/c.sh:ro",
                      f"localhost/sidera-iso-ferramentas:{e['fedora']}", "bash", "/c.sh", f"/s/{iso.name}", timeout=900)
    if not ok:
        ruins.append(([x for x in out.splitlines() if x.startswith("RUIM")] or ["a imagem do sistema está estragada"])[0].removeprefix("RUIM: "))
    return ruins


def _anotar(n: int, **mais) -> None:
    a = m.SAIDA / f"geracao-{n}.json"
    a.write_text(json.dumps(json.loads(a.read_text()) | mais, indent=1, ensure_ascii=False) + "\n")


def limpar_antigas(guardar: int) -> list[int]:
    """Apaga de vez as ISOs automáticas que passam do limite. As que a pessoa gerou e a última que passou na conferência ficam."""
    import nuvem
    minhas = [g for g in m.historico() if g["dados"].get("automatica")]
    boa = next((g["n"] for g in minhas if g["dados"].get("conferida")), 0)
    fora = []
    for g in minhas[guardar:]:
        if g["n"] in (boa, nuvem.enviando().get("n")):
            continue
        for a in (m.SAIDA / g["arquivo"], m.SAIDA / f"{g['arquivo']}.sha256"):
            a.unlink(missing_ok=True)
        fora.append(g["n"])
    return fora


def _uma(e: dict, nota: str, chave: str, mrc: str) -> tuple[bool, str]:
    """Gera uma ISO e confere. Guarda a tentativa: o que falhou só é tentado de novo quando algo mudar."""
    mudar(tentou=estado()["tentou"] | {chave: mrc})
    antes = {g["n"] for g in m.historico()}
    r = m.gerar(e | {"destino": "", "nota": nota[:120]})
    if r == 2:
        return False, "Geração cancelada."
    nova = next((g["n"] for g in m.historico() if g["n"] not in antes), 0)
    if r or not nova:
        return False, f"Não consegui gerar ({nota}): " + (m.andamento().get("erro") or "veja o registro").splitlines()[0][:200]
    ruins = conferir_iso(nova, e)
    _anotar(nova, automatica=True, conferida=not ruins, problemas=ruins)
    return not ruins, f"Geração {nova}, com o Fedora {e['fedora']}: " + ("conferida. Falta ligar num PC." if not ruins else "NÃO use. " + "; ".join(ruins))


def impedimento() -> str:
    """Por que não gerar agora sozinho, ou ""."""
    if m.rodando():
        return "já há uma ISO sendo gerada"
    if any(Path("/sys/class/power_supply").glob("BAT*")) and not any(a.read_text().strip() == "1" for a in Path("/sys/class/power_supply").glob("*/online")):
        return "o notebook está na bateria"
    from gi.repository import Gio
    if Gio.NetworkMonitor.get_default().get_network_metered():
        return "a internet está marcada como limitada"
    if shutil.disk_usage(m.RAIZ).free < 25e9:
        return "há menos de 25 GB livres no disco"
    return ""


def pela_metade() -> bool:
    """Há mudança do Sidera já no git add e sem commit? Ela entraria na ISO."""
    return not m.rodar("git", "diff", "--cached", "--quiet", cwd=m.SIDERA)[0]


def passar(agendado: bool = False) -> int:
    """Procura e, conforme o modo, avisa ou gera. Na mão (agendado=False), gera sempre que há novidade."""
    est = estado()
    if agendado and (est["modo"] == "desligado" or time.time() - est["passou"] < CADA[est["cada"]][1] * 86400 - 7200):
        return 0
    gerar = not agendado or est["modo"] == "gerar"
    if gerar and (porque := impedimento()) and (agendado or "bateria" not in porque and "limitada" not in porque):
        print(f"Agora não: {porque}.")                       # agendado: tenta de novo na próxima vez que o relógio chamar
        return 0 if agendado else 1
    try:
        e = m.escolhas()
        n = procurar(e)
    except (OSError, ValueError, KeyError) as ex:
        print(f"Não consegui procurar: {ex}", file=sys.stderr)
        return 0 if agendado else 1
    print("Novidades: " + resumo(n))
    fed = n["fedora"]
    if fed and fed["falta"]:
        print(f"Fedora {fed['n']} já saiu, mas ainda falta: {', '.join(fed['falta'])}.")
    if not gerar:
        m_ = marca([n["marca"], fed])
        if (tem_novo(n) or fed) and est["tentou"].get("aviso") != m_:
            m.avisar("Há novidades para a ISO do Sidera", resumo(n) + ". Abra o Sidera ISO, em Automático.")
            mudar(tentou=est["tentou"] | {"aviso": m_})
        mudar(passou=time.time())
        return 0
    if pela_metade():
        msg = "Há mudanças do Sidera preparadas e sem commit. Termine o commit para gerar."
        mudar(resultado=msg)
        print(msg)
        return 0 if agendado else 1
    fez, certo = [], True
    novo_marca = marca([fed.get("n"), n["marca"]]) if fed else ""
    # a principal
    if tem_novo(n) and (not agendado or est["tentou"].get("base") != n["marca"]):
        ok, msg = _uma(e, "Automática: " + (resumo(n | {"fedora": {}}) if n["geracao"] else "primeira"), "base", n["marca"])
        fez.append(msg)
        certo &= ok
    # o Fedora novo, à parte
    if fed and not fed["falta"] and "cancelada" not in "".join(fez) and (est["tentou"].get("fedora") != novo_marca):
        ok, msg = _uma(e | {"fedora": fed["n"], "fim": fed["fim"]}, f"Teste com o Fedora {fed['n']}", "fedora", novo_marca)
        fez.append(msg)
        certo &= ok
    fora = limpar_antigas(est["guardar"])
    if fora:
        print("Apaguei as automáticas antigas: " + ", ".join(map(str, fora)))
    texto = " ".join(fez) or "Nada novo desde a última tentativa."
    mudar(passou=time.time(), resultado=f"{dt.datetime.now():%d/%m %H:%M} · {texto}")
    print(texto)
    if fez:
        m.avisar("ISO do Sidera renovada" if certo else "A ISO automática precisa de atenção", texto)
    return 0 if certo else 1


def adotar(fedora: str) -> dict:
    """A ISO principal passa a usar esse Fedora. Só vale para um que já gerou aqui uma ISO conferida, ou para voltar ao de antes."""
    if fedora != m.PADRAO["fedora"] and not any(g["dados"].get("fedora") == fedora and g["dados"].get("conferida") for g in m.historico()):
        raise ValueError(f"gere antes uma ISO de teste com o Fedora {fedora}, e veja se ela liga num PC")
    fed = estado()["novo"].get("fedora") or {}
    fim = m.PADRAO["fim"] if fedora == m.PADRAO["fedora"] else fed.get("fim") if fed.get("n") == fedora else next(g["dados"]["receita"].get("fim") for g in m.historico() if g["dados"].get("fedora") == fedora)
    e = m.escolhas() | {"fedora": fedora, "fim": fim or m.PADRAO["fim"]}
    m.guardar(e)
    mudar(novo={})
    return e


def de_teste(e: dict) -> str:
    """O Fedora mais novo que já tem aqui uma ISO conferida, além do da principal. "" se não há."""
    r = [g["dados"]["fedora"] for g in m.historico() if g["dados"].get("conferida") and g["dados"].get("fedora", "0") > e["fedora"]]
    return max(r, default="")


# ================================================================ relógio
def _unidades() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "systemd/user"


def agendar(modo: str, cada: str | None = None) -> None:
    """Liga ou desliga o relógio do systemd, na conta da pessoa. Ele acorda a cada 3 h; quem decide se está na hora é passar()."""
    if modo not in MODOS or cada and cada not in CADA:
        raise ValueError(f"use: {' | '.join(MODOS)}, e {' | '.join(CADA)}")
    u = _unidades()
    servico, relogio = u / f"{UNIDADE}.service", u / f"{UNIDADE}.timer"
    if modo == "desligado":
        m.rodar("systemctl", "--user", "disable", "--now", relogio.name)
        servico.unlink(missing_ok=True)
        relogio.unlink(missing_ok=True)
        m.rodar("systemctl", "--user", "daemon-reload")
    else:
        u.mkdir(parents=True, exist_ok=True)
        q = lambda x: '"' + str(x).replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'  # noqa: E731
        servico.write_text(f"""[Unit]
Description=Sidera ISO: procura novidades e renova a ISO

[Service]
Type=oneshot
Environment={q("PATH=" + os.environ.get("PATH", "/usr/bin"))} {q(f"SIDERA={m.SIDERA}")}
ExecStart=/usr/bin/systemd-inhibit --what=idle:sleep "--who=Sidera ISO" "--why=Renovando a ISO" /usr/bin/python3 -B {q(m.RAIZ / "sidera-iso")} renovar --agendado
Nice=10
IOSchedulingClass=idle
KillMode=mixed
TimeoutStartSec=4h
TimeoutStopSec=40
""")
        relogio.write_text("""[Unit]
Description=Sidera ISO: hora de ver se há novidades

[Timer]
OnCalendar=*-*-* 00/3:20
RandomizedDelaySec=10min
Persistent=true

[Install]
WantedBy=timers.target
""")
        m.rodar("systemctl", "--user", "daemon-reload")
        ok, out = m.rodar("systemctl", "--user", "enable", "--now", relogio.name)
        if not ok:
            raise ValueError("não consegui ligar o relógio: " + out[-200:])
    mudar(modo=modo, **({"cada": cada} if cada else {}))


def comecar() -> tuple[bool, str]:
    """Renova já, em segundo plano: fechar a janela não interrompe."""
    if m.rodando():
        return False, "já há uma ISO sendo gerada"
    m.ANDAMENTO.unlink(missing_ok=True)
    return m.ao_fundo(f"{UNIDADE}-agora", "Renovando a ISO", "renovar")
