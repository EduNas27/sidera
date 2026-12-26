"""O que o programa sidera-iso faz, sem interface: peças, conferência, geração, histórico e teste."""
import datetime as dt
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SAIDA, PEDIDO = RAIZ / "saida", RAIZ / "saida/pedido"
ANDAMENTO, REGISTRO = SAIDA / "andamento.json", SAIDA / "sidera-iso.log"
ISO = SAIDA / "Sidera-45-Andromeda.iso"
CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sidera-iso" / "escolhas.json"
SIDERA = Path(os.environ.get("SIDERA") or (RAIZ.parent if (RAIZ.parent / "bin/sidera_comum.py").is_file() else Path.home() / "Projetos/sidera-dotfiles"))
VESPER, MUSICA = SIDERA.parent / "sidera-vesper", SIDERA.parent / "sidera-musica/dist"
UNIDADE, CONTEINER = "sidera-iso-geracao", "sidera-iso-obra"
BAZAAR = "io.github.kolunmi.Bazaar"
IMAGENS = {"localhost/sidera-iso-pacotes:45": "FROM localhost/sidera-montagem:45\nRUN dnf -y install createrepo_c && dnf clean packages\n", "localhost/sidera-iso-ferramentas:45": ""}      # vazio = ferramentas/Containerfile
COMPACTAR = {"menor": "Menor (demora mais)", "rapida": "Rápida (arquivo maior, boa para testar)"}
# (fase, começo %, fim %, segundos esperados)
FASES = {"pacotes": ("Gerando os pacotes do Sidera", 0, 4, 60), "identidade": ("Montando o repositório", 4, 6, 40), "instalar": ("Instalando os programas", 6, 30, 230),
         "configurar": ("Configurando o sistema", 30, 45, 300), "compactar": ("Compactando a imagem", 45, 97, 710), "fechar": ("Fechando a ISO", 97, 100, 40)}


def rodar(*cmd, cwd=None, timeout=60) -> tuple[bool, str]:
    try:
        p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, cwd=cwd, timeout=timeout)
        return p.returncode == 0, (p.stdout if p.returncode == 0 else p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def tamanho(n: float) -> str:
    return f"{n / 1e9:.1f} GB".replace(".", ",") if n >= 1e9 else f"{n / 1e6:.0f} MB"


# ================================================================ peças e escolhas
def pecas() -> list[dict]:
    return [{"dica": "", "nosso": "", "precisa": []} | p for p in tomllib.loads((RAIZ / "receita/pecas.toml").read_text())["peca"]]


def escolhas() -> dict:
    try:
        d = json.loads(CONF.read_text())
    except (OSError, ValueError):
        d = {}
    d = {"desligadas": [], "extras": [], "compactar": "menor", "nota": ""} | (d if isinstance(d, dict) else {})
    d["desligadas"] = [p["id"] for p in pecas() if p["id"] in d["desligadas"]]
    if d["compactar"] not in COMPACTAR:
        d["compactar"] = "menor"
    return d


def guardar(e: dict) -> None:
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(e, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(CONF)


def ligar(e: dict, ident: str, sim: bool) -> list[str]:
    """Liga ou desliga uma peça e o que depende dela. Devolve os ids que mudaram junto."""
    todas, fora = {p["id"]: p for p in pecas()}, set(e["desligadas"])
    junto = [i for i in todas[ident]["precisa"] if i in fora] if sim else [p["id"] for p in todas.values() if ident in p["precisa"] and p["id"] not in fora]
    fora = fora - {ident, *junto} if sim else fora | {ident, *junto}
    e["desligadas"] = [i for i in todas if i in fora]
    return junto


def tipo_extra(x: str) -> str:
    """"rpm" (arquivo), "flatpak" (org.nome.App) ou "pacote". ValueError se não for nenhum."""
    if x.endswith(".rpm"):
        return "rpm"
    if re.fullmatch(r"[A-Za-z][\w-]*(\.[A-Za-z_][\w-]*){2,}", x):
        return "flatpak"
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+-]*", x):
        return "pacote"
    raise ValueError(f"“{x}” não é nome de pacote, id de Flatpak nem arquivo .rpm")


def conferir_extra(x: str) -> str:
    """Confere se existe onde a ISO vai buscar. Devolve o nome certo; ValueError explica o problema."""
    x = x.strip()
    tipo = tipo_extra(x)
    if tipo == "rpm":
        arq = Path(x).expanduser().resolve()
        ok, nome = rodar("rpm", "-qp", "--qf", "%{name} %{arch}", arq)
        if not ok or nome.rpartition(" ")[2] not in ("x86_64", "noarch"):
            raise ValueError(f"{arq.name}: não é um RPM para este tipo de PC")
        return str(arq)
    if tipo == "flatpak":
        if not rodar("flatpak", "remote-info", "flathub", x)[0]:
            raise ValueError(f"não achei {x} no Flathub")
        return x
    if x in {n for p in pecas() for n in p["pacotes"]}:
        raise ValueError(f"{x} já está na lista de peças")
    if f'name="{x}"' in (RAIZ / "receita/sidera.xml").read_text():
        raise ValueError(f"{x} já faz parte da base: entra sempre ou foi deixado de fora de propósito")
    ok, out = rodar("dnf", "-q", "repoquery", "--repo=fedora,updates,terra", "--arch=x86_64,noarch", "--qf", "%{name}\n", x, timeout=120)
    if not ok:
        raise ValueError("não consegui consultar os repositórios; veja a internet")
    if x not in out.split():
        raise ValueError(f"não achei o pacote {x} no Fedora nem no Terra")
    return x


# ================================================================ o que vai entrar
def musica() -> Path | None:
    arqs = [a for a in MUSICA.glob("Sidera-Musica-*-x86_64.rpm")]
    return max(arqs, key=lambda a: [int(n) for n in re.findall(r"\d+", a.name.split("-")[2])]) if arqs else None


def versoes() -> dict[str, str]:
    """A versão de cada peça nossa, como está agora nas pastas."""
    r = {}
    for nome, arq, padrao in (("sidera", SIDERA / "ferramentas/pacotes/gerar.sh", r"^VERSAO=(\S+)"), ("constelacao", SIDERA / "constelacao/constelacao/__init__.py", r'^VERSAO = "(.+)"')):
        try:
            m = re.search(padrao, arq.read_text(), re.M)
        except OSError:
            m = None
        r[nome] = m[1] if m else ""
    m = musica()
    r["musica"] = m.name.split("-")[2] if m else ""
    return r


def novidades() -> dict:
    """O que o Sidera ganhou desde a última ISO e o que está sem commit (fica de fora)."""
    ok, agora = rodar("git", "rev-parse", "--short", "HEAD", cwd=SIDERA)
    antes = next((g["dados"].get("sidera") for g in historico() if g["dados"].get("sidera")), "")
    ok2, lista = rodar("git", "log", "--no-merges", "--format=%s", f"{antes}..HEAD", cwd=SIDERA) if antes else (False, "")
    soltos = {}
    for nome, pasta in (("Sidera", SIDERA), ("Vésper", VESPER)):
        ok3, out = rodar("git", "status", "--porcelain", cwd=pasta)
        if ok3 and out:
            soltos[nome] = len(out.splitlines())
    return {"commit": agora if ok else "", "antes": antes, "mudancas": lista.splitlines() if ok2 and lista else [], "soltos": soltos}


def conferir(e: dict, completa: bool = True) -> tuple[list[str], list[str]]:
    """(impedimentos, avisos) antes de gerar. completa = também consulta a internet pelos pacotes a mais."""
    erros, avisos, fora, v = [], [], set(e["desligadas"]), versoes()
    if rodando():
        erros.append("já há uma ISO sendo gerada")
    if not shutil.which("podman"):
        erros.append("falta o podman")
    else:
        if not all(rodar("podman", "image", "exists", i)[0] for i in IMAGENS):
            avisos.append("a primeira geração neste PC baixa antes as ferramentas de montagem (uns 2 GB)")
    if not v["sidera"]:
        erros.append(f"não achei o Sidera em {SIDERA}")
    for p in pecas():
        if p["id"] in fora:
            continue
        if p["nosso"] and not v[p["nosso"]]:
            erros.append(f"{p['nome']}: não achei os arquivos dela neste PC. Desligue a peça ou gere o pacote")
        if p["id"] == "arte" and not (VESPER / "assets/camadas/catalogo.json").is_file():
            erros.append(f"{p['nome']}: falta o repositório da Vésper em {VESPER}")
        for x in p["precisa"]:
            if x in fora:
                erros.append(f"{p['nome']} precisa de {next(q['nome'] for q in pecas() if q['id'] == x)}")
    livre = shutil.disk_usage(RAIZ).free
    if livre < 25e9:
        (erros if livre < 15e9 else avisos).append(f"só há {tamanho(livre)} livres no disco; a geração usa uns 15 GB")
    if "loja" in fora and any(tipo_extra(x) == "flatpak" for x in e["extras"]):
        erros.append("há Flatpaks na lista a mais: ligue a Loja de aplicativos")
    if completa:
        for x in e["extras"]:
            try:
                conferir_extra(x)
            except ValueError as ex:
                erros.append(str(ex))
    for nome, n in novidades()["soltos"].items():
        avisos.append(f"{nome}: {n} arquivo{'s' if n > 1 else ''} sem commit. Só entra o que já foi para o git")
    if any(Path("/sys/class/power_supply").glob("BAT*")) and not any(a.read_text().strip() == "1" for a in Path("/sys/class/power_supply").glob("*/online")):
        avisos.append("o notebook está na bateria")
    return erros, avisos


# ================================================================ gerar
def receita(e: dict, nomes_rpm: list[str]) -> str:
    """receita/sidera.xml com as peças desligadas de fora (e proibidas de voltar por recomendação) e as a mais."""
    t = (RAIZ / "receita/sidera.xml").read_text()
    fora = [n for p in pecas() if p["id"] in e["desligadas"] for n in p["pacotes"]]
    for p in pecas():
        for n in p["pacotes"]:
            linha = f'\t\t<package name="{n}"/>\n'
            if n in fora:
                t = t.replace(linha, "")
            elif linha not in t:
                nomes_rpm = [*nomes_rpm, n]
    mais = "".join(f'\t\t<package name="{n}"/>\n' for n in dict.fromkeys(nomes_rpm)) + "".join(f'\t\t<ignore name="{n}"/>\n' for n in fora)
    marca = "\t\t<!-- não entram -->\n"
    if marca not in t:
        raise ValueError("receita/sidera.xml mudou: falta a linha <!-- não entram -->")
    t = t.replace(marca, mais + marca)
    ET.fromstring(t)
    return t


class Parou(Exception):
    pass


class Geracao:
    def __init__(self):
        self.comeco, self.filho, self.fase, self.cancelada = time.time(), None, "", False
        self.vez, self.maior = 0.0, 0.0
        signal.signal(signal.SIGTERM, self.cancelar)
        signal.signal(signal.SIGINT, self.cancelar)

    def cancelar(self, *_):
        self.cancelada = True
        if self.filho and self.filho.poll() is None:
            subprocess.Popen(["podman", "stop", "-t", "5", CONTEINER], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.filho.terminate()

    def anotar(self, estado="gerando", pct=None, **mais):
        texto, a, b, espera = FASES.get(self.fase, ("", 0, 100, 1))
        if pct is None:                                 # sem conta exata: pelo tempo que a fase costuma levar
            pct = min((time.time() - self.vez) / espera, .96)
        self.maior = max(self.maior, a + (b - a) * pct)           # o dnf conta em etapas: a barra não volta
        d = {"estado": estado, "fase": self.fase, "texto": texto, "pct": round(self.maior, 1), "comeco": self.comeco, "pid": os.getpid()} | mais
        tmp = ANDAMENTO.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        tmp.replace(ANDAMENTO)

    def entrar(self, fase):
        self.fase, self.vez = fase, time.time()
        self.anotar(pct=0)
        if not sys.stdout.isatty():
            print(FASES[fase][0], flush=True)

    def passo(self, *cmd, registro: Path, olhar=None, **env):
        """Roda um comando com a saída no registro. olhar(linha) devolve (fase, fração) quando a linha diz onde está."""
        if self.cancelada:
            raise Parou
        with registro.open("ab") as f:
            f.write(f"\n==== {' '.join(map(str, cmd))[:200]}\n".encode())
        inicio = registro.stat().st_size
        with registro.open("ab") as f:
            self.filho = subprocess.Popen([str(c) for c in cmd], cwd=RAIZ, stdout=f, stderr=subprocess.STDOUT, env=os.environ | {k: str(v) for k, v in env.items()})
        pct = None
        with registro.open(errors="replace") as f:
            f.seek(inicio)
            while True:
                acabou = self.filho.poll() is not None
                for linha in f.readlines():
                    r = olhar(linha) if olhar else None
                    if r:
                        if r[0] != self.fase:
                            self.entrar(r[0])
                        pct = r[1]
                self.anotar(pct=pct)
                if acabou:
                    break
                time.sleep(1)
        if self.cancelada:
            raise Parou
        if self.filho.returncode:
            raise RuntimeError(motivo(registro))

    @staticmethod
    def onde(linha: str):
        if m := re.search(r"system: \[ *(\d+)/(\d+)\] (?:Installing|Upgrading)", linha):
            n, total = int(m[1]), int(m[2])
            return ("instalar", n / total) if n < total - 2 else ("configurar", None)      # os ajustes finais do dnf levam minutos sem contar
        if "EXEC: [mkfs.erofs" in linha:
            return "compactar", None
        if "xorriso" in linha and "EXEC" in linha:
            return "fechar", None
        return None

    def tudo(self, e: dict) -> dict:
        SAIDA.mkdir(exist_ok=True)
        guardar_atual()
        REGISTRO.write_text("")
        shutil.rmtree(PEDIDO, ignore_errors=True)
        rpms = PEDIDO / "rpms"
        rpms.mkdir(parents=True)
        ligadas = [p for p in pecas() if p["id"] not in e["desligadas"]]
        nossos = {p["nosso"] for p in ligadas}
        self.entrar("pacotes")
        commit = rodar("git", "rev-parse", "--short", "HEAD", cwd=SIDERA)[1]
        self.passo(SIDERA / "ferramentas/pacotes/gerar.sh", rpms, registro=REGISTRO, VESPER=VESPER)
        if "constelacao" in nossos:
            self.passo(SIDERA / "constelacao/ferramentas/gerar-rpm.sh", rpms, registro=REGISTRO)
        if "musica" in nossos:
            shutil.copyfile(musica(), rpms / musica().name)
        nomes = []
        for x in e["extras"]:
            if tipo_extra(x) == "rpm":
                shutil.copyfile(x, rpms / Path(x).name)
                nomes.append(rodar("rpm", "-qp", "--qf", "%{name}", x)[1])
            elif tipo_extra(x) == "pacote":
                nomes.append(x)
        fora = {n for p in pecas() if p["id"] in e["desligadas"] for n in p["pacotes"]} | {"sidera-snapshots"}      # esse é só para quem já usa snapper
        for a in rpms.glob("*.rpm"):
            if rodar("rpm", "-qp", "--qf", "%{name}", a)[1] in fora:
                a.unlink()
        (PEDIDO / "sidera.xml").write_text(receita(e, nomes))
        flat = ([BAZAAR] + [x for x in e["extras"] if tipo_extra(x) == "flatpak"]) if "loja" not in e["desligadas"] else []
        (PEDIDO / "opcoes.sh").write_text(f"SIDERA_FLATPAKS={' '.join(flat)!r}\n")
        for imagem, texto in IMAGENS.items():
            if not rodar("podman", "image", "exists", imagem)[0]:
                arq = PEDIDO / "Containerfile"
                arq.write_text(texto or (RAIZ / "ferramentas/Containerfile").read_text())
                self.passo("podman", "build", "-t", imagem, "-f", arq, PEDIDO, registro=REGISTRO)
        self.entrar("identidade")
        inicio = time.time()
        self.passo("ferramentas/tudo.sh", registro=REGISTRO, olhar=self.onde, SIDERA=SIDERA, SIDERA_NOME=CONTEINER, SIDERA_COMPACTAR=e["compactar"], SIDERA_CONTINUA=1)
        if not ISO.is_file() or ISO.stat().st_mtime < inicio:
            raise RuntimeError("a geração terminou sem criar a ISO")
        v = versoes()
        dados = {"quando": dt.datetime.now().isoformat(timespec="minutes"), "sidera": commit, "minutos": round((time.time() - self.comeco) / 60), "nota": e["nota"],
                 "versoes": {n: v[n] for n in ("sidera", "constelacao", "musica") if n == "sidera" or n in nossos},
                 "desligadas": e["desligadas"], "extras": e["extras"], "compactar": e["compactar"]}
        return guardar_atual(dados)


def motivo(registro: Path) -> str:
    """A linha do registro que explica a falha, em vez do registro todo."""
    linhas = registro.read_text(errors="replace").splitlines()[-400:]
    ruins = [x for x in linhas if re.search(r"error:|Error:|Failed|FALHA|nothing provides|conflicting requests|No match", x)]
    return "\n".join(x[:300] for x in (ruins[-6:] or linhas[-4:])) or "sem explicação no registro"


def rodando() -> bool:
    try:
        d = json.loads(ANDAMENTO.read_text())
        return d["estado"] == "gerando" and "sidera-iso" in Path(f"/proc/{d['pid']}/cmdline").read_text()
    except (OSError, ValueError, KeyError):
        return False


def andamento() -> dict:
    """{"estado": nada|gerando|pronta|falhou|cancelada|interrompida, "pct", "texto", "erro"…}"""
    try:
        d = json.loads(ANDAMENTO.read_text())
    except (OSError, ValueError):
        return {"estado": "nada", "pct": 0, "texto": ""}
    if d["estado"] == "gerando" and not rodando():
        d["estado"] = "interrompida"
    return d


def gerar(e: dict) -> int:
    """Roda aqui mesmo, até o fim. Quem chama pela janela usa `comecar`."""
    erros, _ = conferir(e)
    if erros:
        print("\n".join(erros), file=sys.stderr)
        if not rodando():
            SAIDA.mkdir(exist_ok=True)
            ANDAMENTO.write_text(json.dumps({"estado": "falhou", "pct": 0, "texto": "", "erro": "\n".join(erros), "comeco": time.time(), "pid": 0}, ensure_ascii=False))
        return 1
    g = Geracao()
    try:
        d = g.tudo(e)
    except Parou:
        g.anotar("cancelada", pct=0)
        print("Cancelada. A ISO anterior continua no lugar.")
        return 2
    except (RuntimeError, OSError, ValueError) as ex:
        g.anotar("falhou", pct=0, erro=str(ex))
        avisar("A ISO não foi gerada", str(ex).splitlines()[0][:200])
        print(ex, file=sys.stderr)
        return 1
    g.anotar("pronta", pct=1, iso=d["arquivo"])
    avisar("ISO do Sidera pronta", f"{d['arquivo']}, {tamanho((SAIDA / d['arquivo']).stat().st_size)}, em {d['dados']['minutos']} min")
    print(f"Pronta: {SAIDA / d['arquivo']}")
    return 0


def avisar(titulo: str, texto: str) -> None:
    rodar("notify-send", "-a", "Sidera ISO", titulo, texto)


def comecar(e: dict) -> tuple[bool, str]:
    """Começa em segundo plano: fechar a janela não interrompe, e o PC não suspende até acabar."""
    guardar(e)
    if rodando():
        return False, "já há uma ISO sendo gerada"
    ANDAMENTO.unlink(missing_ok=True)
    rodar("systemctl", "--user", "reset-failed", UNIDADE)
    return rodar("systemd-run", "--user", f"--unit={UNIDADE}", "--collect", "-p", "KillMode=mixed", "-p", "TimeoutStopSec=40", f"--setenv=PATH={os.environ['PATH']}", f"--setenv=SIDERA={SIDERA}", f"--setenv=XDG_CONFIG_HOME={CONF.parents[1]}",
                 "systemd-inhibit", "--what=idle:sleep:handle-lid-switch", "--who=Sidera ISO", "--why=Gerando a ISO", sys.executable, RAIZ / "sidera-iso", "gerar")


def cancelar() -> tuple[bool, str]:
    if not rodando():
        return False, "nada sendo gerado"
    os.kill(json.loads(ANDAMENTO.read_text())["pid"], signal.SIGTERM)
    return True, "Cancelando…"


# ================================================================ histórico
def _n(p: Path) -> int:
    m = re.fullmatch(r"geracao-(\d+)", p.stem)
    return int(m[1]) if m else 0


def historico() -> list[dict]:
    """As ISOs guardadas, a mais nova primeiro."""
    r = []
    for a in sorted((a for a in SAIDA.glob("geracao-*.iso") if _n(a)), key=_n, reverse=True):
        try:
            dados = json.loads(a.with_suffix(".json").read_text())
        except (OSError, ValueError):
            dados = {}
        r.append({"n": _n(a), "arquivo": a.name, "tamanho": a.stat().st_size, "dados": {"quando": dt.datetime.fromtimestamp(a.stat().st_mtime).isoformat(timespec="minutes")} | dados})
    return r


def guardar_atual(dados: dict | None = None) -> dict:
    """Guarda a última ISO como geracao-N (no Btrfs, sem gastar espaço a mais). Se ela já está guardada, não repete."""
    lista = historico()
    if not ISO.is_file():
        return {}
    soma = lambda a: (a.read_text().split() or [""])[0] if a.is_file() else ""  # noqa: E731
    atual = soma(ISO.with_suffix(".iso.sha256"))
    igual = next((g for g in lista if atual and soma(SAIDA / f"{g['arquivo']}.sha256") == atual), None)
    if igual:
        return igual
    n = lista[0]["n"] + 1 if lista else 1
    while (SAIDA / f"geracao-{n}.pacotes.txt").exists():      # número de uma que já foi apagada
        n += 1
    novo = SAIDA / f"geracao-{n}.iso"
    tmp = novo.with_suffix(".parcial")
    subprocess.run(["cp", "--reflink=auto", "--preserve=timestamps", ISO, tmp], check=True)
    tmp.replace(novo)
    novo.with_name(f"{novo.name}.sha256").write_text(f"{atual}  {novo.name}\n")
    pac = ISO.with_suffix(".pacotes.txt")
    if pac.is_file():
        shutil.copyfile(pac, novo.with_suffix(".pacotes.txt"))
    if dados:
        novo.with_suffix(".json").write_text(json.dumps(dados, indent=1, ensure_ascii=False) + "\n")
    return next(g for g in historico() if g["n"] == n)


def _pacotes(n: int) -> dict[str, str]:
    try:
        linhas = (SAIDA / f"geracao-{n}.pacotes.txt").read_text().splitlines()
    except OSError:
        return {}
    return {c[0]: f"{c[2]}-{c[3]}" for x in linhas if len(c := x.split("|")) > 4}


def mudou(n: int, antes: int | None = None) -> dict[str, list[str]]:
    """O que mudou de uma ISO para a outra: entrou, saiu e atualizou."""
    if antes is None:
        antes = next((g["n"] for g in historico() if g["n"] < n and _pacotes(g["n"])), 0)
    a, b = _pacotes(antes), _pacotes(n)
    if not a or not b:
        return {}
    return {"antes": antes, "entrou": sorted(b.keys() - a.keys()), "saiu": sorted(a.keys() - b.keys()), "atualizou": sorted(f"{k} {a[k]} → {b[k]}" for k in a.keys() & b.keys() if a[k] != b[k])}


def apagar(n: int) -> tuple[bool, str]:
    """Manda a ISO para a lixeira. A lista de pacotes e as escolhas ficam, para comparar depois."""
    a = SAIDA / f"geracao-{n}.iso"
    if n not in [g["n"] for g in historico()]:
        return False, f"não há geração {n}"
    ok, out = rodar("gio", "trash", a, a.with_name(f"{a.name}.sha256")) if a.with_name(f"{a.name}.sha256").exists() else rodar("gio", "trash", a)
    return ok, f"Geração {n} foi para a lixeira." if ok else out


def testar(n: int) -> tuple[bool, str]:
    """Abre a ISO numa máquina virtual com janela. Nada é gravado neste PC."""
    a, vars_ = SAIDA / f"geracao-{n}.iso", Path("/usr/share/edk2/ovmf/OVMF_VARS_4M.qcow2")
    if not shutil.which("qemu-system-x86_64") or not vars_.is_file():
        return False, "faltam o qemu-system-x86 e o edk2-ovmf"
    kvm = os.access("/dev/kvm", os.W_OK)
    subprocess.Popen(["qemu-system-x86_64", "-name", f"Sidera, geração {n}", "-m", "4096", "-smp", "4", "-machine", "q35", *(("-accel", "kvm", "-cpu", "host") if kvm else ("-accel", "tcg,thread=multi,tb-size=1024", "-cpu", "Nehalem")),
                      "-drive", "if=pflash,format=qcow2,readonly=on,file=/usr/share/edk2/ovmf/OVMF_CODE_4M.qcow2", "-drive", f"if=pflash,format=qcow2,snapshot=on,file={vars_}",
                      "-drive", f"file={a},media=cdrom,readonly=on,if=none,id=cd", "-device", "ide-cd,drive=cd", "-device", "virtio-vga,xres=1280,yres=800", "-display", "gtk",
                      "-device", "qemu-xhci", "-device", "usb-tablet", "-device", "virtio-rng-pci", "-nic", "user,model=virtio-net-pci"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, "Máquina virtual aberta." if kvm else "Máquina virtual aberta. Sem a virtualização ligada na BIOS, leva uns 15 minutos para iniciar."
