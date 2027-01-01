"""O que o programa sidera-iso faz, sem interface: peças, conferência, geração, histórico e teste."""
import base64
import datetime as dt
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import tomllib
import unicodedata
import xml.etree.ElementTree as ET
import zoneinfo
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")

RAIZ = Path(__file__).resolve().parents[1]
SAIDA, PEDIDO = RAIZ / "saida", RAIZ / "saida/pedido"
ANDAMENTO, REGISTRO = SAIDA / "andamento.json", SAIDA / "sidera-iso.log"
ISO = SAIDA / "Sidera-45-Andromeda.iso"                  # a última; em outro Fedora, ver iso_de()
CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sidera-iso" / "escolhas.json"
SIDERA = Path(os.environ.get("SIDERA") or (RAIZ.parent if (RAIZ.parent / "bin/sidera_comum.py").is_file() else Path.home() / "Projetos/sidera-dotfiles"))
MUSICA = SIDERA.parent / "sidera-musica/dist"
UNIDADE, CONTEINER = "sidera-iso-geracao", "sidera-iso-obra"
BAZAAR = "io.github.kolunmi.Bazaar"
IMAGENS = {"localhost/sidera-iso-pacotes": "ARG FEDORA=45\nFROM localhost/sidera-montagem:${FEDORA}-2\nRUN dnf -y install createrepo_c && dnf clean packages\n", "localhost/sidera-iso-ferramentas": ""}      # vazio = ferramentas/Containerfile
COMPACTAR = {"menor": "Menor (demora mais)", "rapida": "Rápida (arquivo maior, boa para testar)"}
# chave: (nome na tela, keytable do console, layout, variante, modelo, layout do desktop, variante do desktop)
TECLADOS = {"brus": ("Português ABNT2 e US Internacional", "br-abnt2", "br", "", "abnt2", "br,us", ",intl"), "br": ("Português ABNT2", "br-abnt2", "br", "", "abnt2", "br", ""),
            "us": ("Inglês dos EUA", "us", "us", "", "pc104", "us", ""), "intl": ("US Internacional", "us-acentos", "us", "intl", "pc104", "us", "intl"),
            "pt": ("Português de Portugal", "pt-latin1", "pt", "", "pc105", "pt", ""), "latam": ("Espanhol da América Latina", "la-latin1", "latam", "", "pc105", "latam", "")}
if (_cargo := Path.home() / ".cargo/bin").is_dir() and str(_cargo) not in os.environ.get("PATH", "").split(":"):      # as licenças do Sidera Música TUI saem do cargo
    os.environ["PATH"] = f"{os.environ.get('PATH', '/usr/bin')}:{_cargo}"
PADRAO = {"desligadas": [], "extras": [], "compactar": "menor", "nota": "", "edicao": "Andrômeda", "papel": "", "teclado": "brus", "fuso": "America/Sao_Paulo",
          "pasta_pessoa": "", "pasta_sistema": "", "comandos": "", "destino": "", "fedora": "45", "fim": "2027-12-08"}      # fim: até quando o Fedora dessa versão tem suporte
PAPEL_NA_ISO = "usr/share/sidera/imagens/Wallpapers/sidera.png"
RAIZES = {"etc", "usr", "opt", "srv", "var"}
SEGREDOS = re.compile(r"^(\.ssh|\.gnupg|\.env.*|\.git-credentials|\.netrc|\.aws|id_(rsa|ed25519|ecdsa).*|.*\.(pem|key|kdbx|p12|pfx)|key4\.db|logins\.json|cookies\.sqlite|rclone\.conf|nuvem\.conf|keyrings)$", re.I)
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
    return limpar(d)


def limpar(d) -> dict:
    """As escolhas com todos os campos, e o que não vale trocado pelo padrão."""
    d = d if isinstance(d, dict) else {}
    d = {k: d[k] if type(d.get(k)) is type(v) else v for k, v in PADRAO.items()}
    d["desligadas"], d["extras"] = list(d["desligadas"]), [x for x in d["extras"] if isinstance(x, str)]
    if d["teclado"] not in TECLADOS:
        d["teclado"] = PADRAO["teclado"]
    if d["fuso"] not in zoneinfo.available_timezones():
        d["fuso"] = PADRAO["fuso"]
    d["desligadas"] = [p["id"] for p in pecas() if p["id"] in d["desligadas"]]
    if not re.fullmatch(r"[4-9]\d", d["fedora"]) or not re.fullmatch(r"\d{4}-\d\d-\d\d", d["fim"]):
        d["fedora"], d["fim"] = PADRAO["fedora"], PADRAO["fim"]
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


# ================================================================ editar: nome, papel, teclado, arquivos, comandos
def sem_acento(t: str) -> str:
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


def nome_edicao(t: str) -> str:
    t = " ".join(t.split())
    if not re.fullmatch(r"[^\W_][^\W_]*(?:[ -][^\W_]+)*", t) or len(t) > 24 or not re.fullmatch(r"[A-Za-z0-9 -]+", sem_acento(t)):
        raise ValueError("o nome da edição usa letras, números, espaço e hífen, com até 24 letras")
    return t


def nome_arquivo(g: dict) -> str:
    """Nome com que a geração sai daqui (nuvem, pasta): Sidera-45-Andromeda-g10."""
    return f"Sidera-{g['dados'].get('fedora', '45')}-{sem_acento(g['dados'].get('receita', {}).get('edicao') or PADRAO['edicao']).replace(' ', '-')}-g{g['n']}"


def conferir_papel(arq) -> str:
    """Caminho da imagem, se ela serve de papel de parede."""
    from gi.repository import GdkPixbuf, GLib
    arq = Path(arq).expanduser().resolve()
    try:
        p = GdkPixbuf.Pixbuf.new_from_file(str(arq))
    except GLib.Error:
        raise ValueError(f"{arq.name}: não consegui abrir como imagem") from None
    if p.get_width() < 1280 or p.get_height() < 720:
        raise ValueError(f"{arq.name}: a imagem tem {p.get_width()} × {p.get_height()}; o mínimo é 1280 × 720")
    return str(arq)


def _papel(arq: str, destino: Path) -> None:
    from gi.repository import GdkPixbuf
    p = GdkPixbuf.Pixbuf.new_from_file(arq)
    f = min(1, 3840 / p.get_width())
    if f < 1:
        p = p.scale_simple(3840, round(p.get_height() * f), GdkPixbuf.InterpType.HYPER)
    destino.parent.mkdir(parents=True, exist_ok=True)
    p.savev(str(destino), "png", [], [])


def conferir_pasta(pasta: str, sistema: bool) -> tuple[list[str], list[str]]:
    """(impedimentos, avisos) de uma pasta que vai inteira para dentro da ISO."""
    p = Path(pasta)
    if not p.is_dir():
        return [f"a pasta {p} não existe mais"], []
    erros, avisos, total, segredos = [], [], 0, []
    if p.resolve() in (Path("/"), Path.home(), Path("/home")):
        return [f"{p}: escolha uma pasta só com o que vai para a ISO"], []
    if sistema:
        ruins = sorted(x.name for x in p.iterdir() if x.name not in RAIZES or not x.is_dir() or x.is_symlink())
        if ruins:
            erros.append(f"arquivos do sistema: dentro de {p.name} só podem estar as pastas {', '.join(sorted(RAIZES))}. Sobrou: {', '.join(ruins[:4])}")
    for raiz, dirs, arqs in os.walk(p):
        for n in dirs + arqs:
            a = Path(raiz) / n
            if SEGREDOS.match(n):
                segredos.append(str(a.relative_to(p)))
            if a.is_symlink() and os.path.isabs(os.readlink(a)) and not sistema:
                avisos.append(f"{a.relative_to(p)} é um atalho para outro lugar deste PC e pode não funcionar na ISO")
            elif a.is_file():
                total += a.stat().st_size
        if total > 2e9:
            erros.append(f"{p.name} passa de 2 GB; a ISO ficaria grande demais")
            break
    if segredos:
        erros.append(f"{p.name} tem arquivo que parece senha ou chave: {', '.join(segredos[:3])}. Tire dali: quem baixar a ISO consegue ler")
    return erros, avisos


def _copiar_pasta(de: str, para: Path) -> None:
    """Copia só o conteúdo e o "pode executar": a permissão de uma pasta sua não pode virar a do /etc."""
    for raiz, dirs, arqs in os.walk(de):
        alvo = para / Path(raiz).relative_to(de)
        alvo.mkdir(parents=True, exist_ok=True)
        alvo.chmod(0o755)
        for n in dirs + arqs:
            a, b = Path(raiz) / n, alvo / n
            if a.is_symlink():
                b.unlink(missing_ok=True)
                b.symlink_to(os.readlink(a))
            elif a.is_file():
                shutil.copyfile(a, b)
                b.chmod(0o755 if os.access(a, os.X_OK) else 0o644)


def conferir_comandos(t: str) -> None:
    p = subprocess.run(["bash", "-n"], input=t, capture_output=True, text=True, env=os.environ | {"LC_ALL": "C"})
    if p.returncode:
        raise ValueError("comandos: " + (p.stderr.strip().splitlines() or ["não consegui ler"])[0].removeprefix("bash: "))


def opcoes(e: dict) -> str:
    """saida/pedido/opcoes.sh: o que a montagem lê das escolhas."""
    _, console, lay, var, mod, dlay, dvar = TECLADOS[e["teclado"]]
    flat = ([BAZAAR] + [x for x in e["extras"] if tipo_extra(x) == "flatpak"]) if "loja" not in e["desligadas"] else []
    nome = nome_edicao(e["edicao"])
    d = {"FLATPAKS": " ".join(flat), "EDICAO": nome, "CODINOME": sem_acento(nome), "CODENOME": sem_acento(nome).lower().replace(" ", "-"), "FUSO": e["fuso"], "KEYTABLE": console, "XKB": lay, "XKB_VARIANTE": var, "XKB_MODELO": mod,
         "FEDORA": e["fedora"], "FIM": e["fim"], "DESKTOP": dlay, "DESKTOP_VARIANTE": dvar, "COMANDOS": base64.b64encode(e["comandos"].encode()).decode() if e["comandos"].strip() else ""}
    return "".join(f"SIDERA_{k}={shlex.quote(v)}\n" for k, v in d.items())


def sobrepor(e: dict, raiz: Path) -> None:
    """Monta em raiz/ o que entra por cima do sistema: arquivos do sistema, da pasta pessoal e o papel de parede."""
    if e["pasta_sistema"]:
        _copiar_pasta(e["pasta_sistema"], raiz)
    if e["pasta_pessoa"]:
        _copiar_pasta(e["pasta_pessoa"], raiz / "etc/skel")
    if e["papel"]:
        _papel(e["papel"], raiz / PAPEL_NA_ISO)
    if raiz.is_dir():
        for p in (raiz, *(x for x in raiz.rglob("*") if x.is_dir() and not x.is_symlink())):
            p.chmod(0o755)


# ================================================================ receitas guardadas
def _perfil(nome: str) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", sem_acento(nome).lower()).strip("-")
    if not slug or len(nome) > 40:
        raise ValueError("dê um nome com letras ou números, de até 40 letras")
    return CONF.parent / "receitas" / f"{slug}.json"


def perfis() -> dict[str, dict]:
    r = {}
    for a in sorted((CONF.parent / "receitas").glob("*.json")):
        try:
            d = json.loads(a.read_text())
            r[str(d["nome"])] = limpar(d["escolhas"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return r


def guardar_perfil(nome: str, e: dict) -> None:
    nome = " ".join(nome.split())
    a = _perfil(nome)
    a.parent.mkdir(parents=True, exist_ok=True)
    a.write_text(json.dumps({"nome": nome, "escolhas": {k: v for k, v in e.items() if k != "nota"}}, indent=1, ensure_ascii=False) + "\n")


def apagar_perfil(nome: str) -> None:
    _perfil(nome).unlink(missing_ok=True)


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
    for nome, pasta in (("Sidera", SIDERA),):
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
        if not all(rodar("podman", "image", "exists", f"{i}:{e['fedora']}")[0] for i in IMAGENS):
            avisos.append("a primeira geração neste PC baixa antes as ferramentas de montagem (uns 2 GB)")
    if not v["sidera"]:
        erros.append(f"não achei o Sidera em {SIDERA}")
    for p in pecas():
        if p["id"] in fora:
            continue
        if p["nosso"] and not v[p["nosso"]]:
            erros.append(f"{p['nome']}: não achei os arquivos dela neste PC. Desligue a peça ou gere o pacote")
        if p["id"] == "arte" and not (SIDERA / "papeis/arte/camadas/catalogo.json").is_file():
            erros.append(f"{p['nome']}: falta a arte dela em {SIDERA}/papeis/arte")
        for x in p["precisa"]:
            if x in fora:
                erros.append(f"{p['nome']} precisa de {next(q['nome'] for q in pecas() if q['id'] == x)}")
    livre = shutil.disk_usage(RAIZ).free
    if livre < 25e9:
        (erros if livre < 15e9 else avisos).append(f"só há {tamanho(livre)} livres no disco; a geração usa uns 15 GB")
    if "loja" in fora and any(tipo_extra(x) == "flatpak" for x in e["extras"]):
        erros.append("há Flatpaks na lista a mais: ligue a Loja de aplicativos")
    try:
        nome_edicao(e["edicao"])
        conferir_comandos(e["comandos"])
        if e["papel"]:
            conferir_papel(e["papel"])
    except ValueError as ex:
        erros.append(str(ex))
    for chave in ("pasta_pessoa", "pasta_sistema"):
        if e[chave]:
            x, y = conferir_pasta(e[chave], chave == "pasta_sistema")
            erros += x
            avisos += y
    if e["destino"]:
        import nuvem
        if not nuvem.destino(e["destino"]):
            erros.append("o destino escolhido para depois de gerar não existe mais: veja a aba Nuvem")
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
        iso, os.environ["SIDERA_FEDORA"] = iso_de(e["fedora"]), e["fedora"]
        REGISTRO.write_text("")
        shutil.rmtree(PEDIDO, ignore_errors=True)
        rpms = PEDIDO / "rpms"
        rpms.mkdir(parents=True)
        ligadas = [p for p in pecas() if p["id"] not in e["desligadas"]]
        nossos = {p["nosso"] for p in ligadas}
        self.entrar("pacotes")
        commit = rodar("git", "rev-parse", "--short", "HEAD", cwd=SIDERA)[1]
        self.passo(SIDERA / "ferramentas/pacotes/gerar.sh", rpms, registro=REGISTRO)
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
        (PEDIDO / "opcoes.sh").write_text(opcoes(e))
        sobrepor(e, PEDIDO / "raiz")
        if e["fedora"] != PADRAO["fedora"]:
            import renovar
            shutil.copyfile(renovar.chave_terra(e["fedora"]), PEDIDO / f"RPM-GPG-KEY-terra{e['fedora']}")
        for imagem, texto in IMAGENS.items():
            imagem += f":{e['fedora']}"
            if not rodar("podman", "image", "exists", imagem)[0]:
                arq = PEDIDO / "Containerfile"
                arq.write_text(texto or (RAIZ / "ferramentas/Containerfile").read_text())
                self.passo("podman", "build", "--build-arg", f"FEDORA={e['fedora']}", "-t", imagem, "-f", arq, PEDIDO, registro=REGISTRO)
        self.entrar("identidade")
        inicio = time.time()
        self.passo("ferramentas/tudo.sh", registro=REGISTRO, olhar=self.onde, SIDERA=SIDERA, SIDERA_NOME=CONTEINER, SIDERA_COMPACTAR=e["compactar"], SIDERA_CONTINUA=1)
        if not iso.is_file() or iso.stat().st_mtime < inicio:
            raise RuntimeError("a geração terminou sem criar a ISO")
        v = versoes()
        dados = {"quando": dt.datetime.now().isoformat(timespec="minutes"), "sidera": commit, "minutos": round((time.time() - self.comeco) / 60), "nota": e["nota"], "fedora": e["fedora"],
                 "versoes": {n: v[n] for n in ("sidera", "constelacao", "musica") if n == "sidera" or n in nossos},
                 "desligadas": e["desligadas"], "extras": e["extras"], "compactar": e["compactar"], "receita": {k: v for k, v in e.items() if k != "nota"}}
        return guardar_atual(dados, iso)


def motivo(registro: Path) -> str:
    """A linha do registro que explica a falha, em vez do registro todo."""
    linhas = registro.read_text(errors="replace").splitlines()[-400:]
    ruins = [x for x in linhas if re.search(r"error:|Error:|Failed|FALHA|nothing provides|conflicting requests|No match", x)]
    return "\n".join(x[:300] for x in (ruins[-6:] or linhas[-4:])) or "sem explicação no registro"


def rodando(arq: Path | None = None) -> bool:
    try:
        d = json.loads((arq or ANDAMENTO).read_text())
        return d["estado"] == "gerando" and "sidera-iso" in Path(f"/proc/{d['pid']}/cmdline").read_text()
    except (OSError, ValueError, KeyError):
        return False


def andamento(arq: Path | None = None) -> dict:
    """{"estado": nada|gerando|pronta|falhou|cancelada|interrompida, "pct", "texto", "erro"…}"""
    try:
        d = json.loads((arq or ANDAMENTO).read_text())
    except (OSError, ValueError):
        return {"estado": "nada", "pct": 0, "texto": ""}
    if d["estado"] == "gerando" and not rodando(arq):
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
    if e["destino"]:
        import nuvem
        ok, msg = nuvem.comecar(d["n"], e["destino"])
        if not ok:
            avisar("A ISO ficou só neste PC", msg)
        print(msg if not ok else "Enviando em segundo plano; acompanhe com: sidera-iso envio")
    return 0


def avisar(titulo: str, texto: str) -> None:
    rodar("notify-send", "-a", "Sidera ISO", titulo, texto)


def comecar(e: dict) -> tuple[bool, str]:
    """Começa em segundo plano: fechar a janela não interrompe, e o PC não suspende até acabar."""
    guardar(e)
    if rodando():
        return False, "já há uma ISO sendo gerada"
    ANDAMENTO.unlink(missing_ok=True)
    return ao_fundo(UNIDADE, "Gerando a ISO", "gerar")


def ao_fundo(unidade: str, porque: str, *args) -> tuple[bool, str]:
    """Roda o sidera-iso solto da janela, sem deixar o PC suspender."""
    rodar("systemctl", "--user", "reset-failed", unidade)
    passar = {"PATH": os.environ["PATH"], "SIDERA": str(SIDERA), "XDG_CONFIG_HOME": str(CONF.parents[1])} | {k: os.environ[k] for k in ("SSH_AUTH_SOCK", "XDG_DATA_HOME") if k in os.environ}
    return rodar("systemd-run", "--user", f"--unit={unidade}", "--collect", "-p", "KillMode=mixed", "-p", "TimeoutStopSec=40", *(f"--setenv={k}={v}" for k, v in passar.items()),
                 "systemd-inhibit", "--what=idle:sleep:handle-lid-switch", "--who=Sidera ISO", f"--why={porque}", sys.executable, RAIZ / "sidera-iso", *args)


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


def iso_de(fedora: str) -> Path:
    return ISO if fedora == PADRAO["fedora"] else SAIDA / f"Sidera-{fedora}-Andromeda.iso"


def guardar_atual(dados: dict | None = None, iso: Path | None = None) -> dict:
    """Guarda a última ISO como geracao-N (no Btrfs, sem gastar espaço a mais). Se ela já está guardada, não repete."""
    lista, iso = historico(), iso or ISO
    if not iso.is_file():
        return {}
    soma = lambda a: (a.read_text().split() or [""])[0] if a.is_file() else ""  # noqa: E731
    atual = soma(iso.with_suffix(".iso.sha256"))
    igual = next((g for g in lista if atual and soma(SAIDA / f"{g['arquivo']}.sha256") == atual), None)
    if igual:
        return igual
    n = lista[0]["n"] + 1 if lista else 1
    while (SAIDA / f"geracao-{n}.pacotes.txt").exists():      # número de uma que já foi apagada
        n += 1
    novo = SAIDA / f"geracao-{n}.iso"
    tmp = novo.with_suffix(".parcial")
    subprocess.run(["cp", "--reflink=auto", "--preserve=timestamps", iso, tmp], check=True)
    tmp.replace(novo)
    novo.with_name(f"{novo.name}.sha256").write_text(f"{atual}  {novo.name}\n")
    pac = iso.with_suffix(".pacotes.txt")
    if pac.is_file():
        shutil.copyfile(pac, novo.with_suffix(".pacotes.txt"))
    fon = iso.with_suffix(".fontes.txt")                       # de qual código-fonte saiu cada pacote
    if fon.exists() and fon.stat().st_mtime >= iso.stat().st_mtime - 60:      # não a de uma ISO anterior
        shutil.copyfile(fon, novo.with_suffix(".fontes.txt"))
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
    import nuvem
    if nuvem.enviando().get("n") == n:
        return False, "esta ISO está sendo enviada; espere ou cancele o envio"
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


def outro_pc(n: int, pasta: str | Path) -> tuple[bool, str]:
    """Prepara uma pasta para testar a ISO em outro PC: a ISO, a soma, as máquinas virtuais prontas e o guia."""
    a, onde = SAIDA / f"geracao-{n}.iso", Path(pasta).expanduser()
    if not a.is_file():
        return False, f"não há geração {n}"
    if not onde.is_dir():
        return False, f"a pasta não existe: {onde}"
    alvo = onde / f"Sidera-teste-g{n}"
    if shutil.disk_usage(onde).free < a.stat().st_size + 2**20:
        return False, f"sem espaço em {onde}: a ISO tem {tamanho(a.stat().st_size)}"
    alvo.mkdir(exist_ok=True)
    nome = f"Sidera-g{n}.iso"
    ok, out = rodar("cp", "--reflink=auto", a, alvo / f"{nome}.parcial")
    if not ok:
        (alvo / f"{nome}.parcial").unlink(missing_ok=True)
        return False, out
    (alvo / f"{nome}.parcial").replace(alvo / nome)
    if (soma := a.with_name(f"{a.name}.sha256")).is_file():
        (alvo / f"{nome}.sha256").write_text(f"{soma.read_text().split()[0]}  {nome}\n")
    shutil.copyfile(RAIZ / "ferramentas/sidera-vm.sh", alvo / "sidera-vm.sh")
    shutil.copyfile(RAIZ / "docs/testar-em-outro-pc.md", alvo / "LEIA.md")
    return True, str(alvo)
