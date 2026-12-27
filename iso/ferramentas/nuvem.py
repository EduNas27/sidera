"""Para onde a ISO vai depois de pronta: serviços de nuvem (pelo rclone), servidor por SSH ou outra pasta. Sem interface."""
import configparser
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import tempfile
import time
from pathlib import Path

import montador as m

UNIDADE = "sidera-iso-envio"
# campo: (chave, nome na tela, tipo)   tipo: texto, senha, pasta, talvez (opcional), ou uma lista de opções
PASTA = ("pasta", "Pasta lá", "texto")
TIPOS = {
    "onedrive": {"nome": "OneDrive", "login": True, "link": True, "campos": [PASTA]},
    "drive": {"nome": "Google Drive", "login": True, "link": True, "campos": [PASTA, ("client_id", "ID do cliente do Google", "talvez"), ("client_secret", "Chave secreta do cliente", "senha-talvez")],
              "dica": "O Google está encerrando o acesso comum que o rclone empresta. Se a entrada for recusada, crie um ID seu, de graça, e cole aqui.", "ajuda": "https://rclone.org/drive/#making-your-own-client-id"},
    "dropbox": {"nome": "Dropbox", "login": True, "link": True, "campos": [PASTA]},
    "pcloud": {"nome": "pCloud", "login": True, "link": True, "campos": [PASTA]},
    "box": {"nome": "Box", "login": True, "link": True, "campos": [PASTA]},
    "mega": {"nome": "MEGA", "link": True, "campos": [("user", "E-mail da conta", "texto"), ("pass", "Senha", "senha"), PASTA], "dica": "Contas com verificação em duas etapas não conectam por aqui."},
    "webdav": {"nome": "Nextcloud ou WebDAV", "campos": [("url", "Endereço WebDAV (https://…)", "texto"), ("user", "Usuário", "texto"), ("pass", "Senha de aplicativo", "senha"), PASTA]},
    "s3": {"nome": "S3 (Cloudflare R2, AWS, Magalu, Wasabi…)", "link": True, "campos": [("provider", "Provedor", ["Cloudflare", "AWS", "Magalu", "Wasabi", "DigitalOcean", "Minio", "Other"]), ("bucket", "Nome do bucket", "texto"),
           ("access_key_id", "Chave de acesso", "texto"), ("secret_access_key", "Chave secreta", "senha"), ("endpoint", "Endpoint (só a AWS dispensa)", "talvez"), ("region", "Região (a AWS precisa)", "talvez"), PASTA]},
    "b2": {"nome": "Backblaze B2", "campos": [("bucket", "Nome do bucket", "texto"), ("account", "ID da chave", "texto"), ("key", "Chave de aplicativo", "senha"), PASTA]},
    "ssh": {"nome": "Servidor por SSH", "campos": [("host", "Servidor (nome do ~/.ssh/config ou usuario@endereco)", "texto"), PASTA], "dica": "Usa a sua chave SSH. Se o envio parar no meio, continua de onde estava."},
    "local": {"nome": "Pasta ou disco externo", "campos": [("pasta", "Pasta", "pasta")]},
}
SEM_RCLONE = ("ssh", "local")
LIMITES = [0, 1, 2, 5, 10, 20]


def _conf() -> Path:
    return m.CONF.parent / "nuvem.conf"          # as chaves de acesso: só a sua conta lê


def _andamento() -> Path:
    return m.SAIDA / "envio.json"


# ================================================================ rclone
def _baixado() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "sidera-iso/rclone"


def rclone() -> str:
    """O do sistema, ou o que este programa baixou para a sua conta. "" se não há nenhum."""
    return shutil.which("rclone") or (str(_baixado()) if os.access(_baixado(), os.X_OK) else "")


def baixar_rclone() -> str:
    """Tira o rclone do pacote oficial do Fedora para a sua conta: não instala nada no sistema."""
    with tempfile.TemporaryDirectory() as t:
        ok, out = m.rodar("dnf", "download", "--repo=fedora,updates", "--arch=x86_64", f"--destdir={t}", "rclone", timeout=600)
        arqs = sorted(Path(t).glob("rclone-*.rpm"))
        if not ok or not arqs:
            raise ValueError("não consegui baixar o rclone do Fedora; veja a internet")
        ok, out = m.rodar("env", "LC_ALL=C", "rpm", "-K", arqs[-1])
        if not ok or "signatures OK" not in out or "NOT OK" in out:
            raise ValueError("o pacote do rclone veio sem a assinatura do Fedora; não usei")
        ok, out = m.rodar("bash", "-c", 'set -o pipefail; cd "$1" && rpm2cpio "$2" | cpio -idm --quiet ./usr/bin/rclone', "-", t, arqs[-1])
        if not ok:
            raise ValueError(f"não consegui abrir o pacote do rclone: {out[-200:]}")
        alvo = _baixado()
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(t) / "usr/bin/rclone", alvo.with_suffix(".novo"))
        alvo.with_suffix(".novo").chmod(0o755)
        alvo.with_suffix(".novo").replace(alvo)
    return rclone()


def _cmd(*args) -> list[str]:
    if not rclone():
        raise ValueError("falta o rclone: baixe pela aba Nuvem")
    return [rclone(), "--config", str(_conf()), *map(str, args)]


def explicar(t: str) -> str:
    """O erro do rclone, do rsync ou do ssh em uma frase."""
    for padrao, frase in (
        (r"QuotaExceeded|quotaLimitReached|insufficient[_ ](storage|space)|over ?quota|No space left|507 ", "não há espaço livre no destino"),
        (r"no such host|Could not resolve|network is unreachable|connection refused|Connection timed out|i/o timeout", "não consegui chegar ao destino; confira a internet e o endereço"),
        (r"invalid_grant|token (has )?expired|empty token|unauthenticated|expired_access_token|invalid_access_token", "a conta foi desconectada; remova o destino e conecte de novo"),
        (r"invalid_client|unauthorized_client|disabled_client|access_denied", "o serviço recusou a entrada"),
        (r"Permission denied|403|401|AccessDenied|InvalidAccessKeyId|SignatureDoesNotMatch|Object \(typically, node or user\) not found|login", "o destino recusou o acesso; confira usuário, senha ou chave"),
        (r"NoSuchBucket|bucket.*not found", "esse bucket não existe"),
        (r"Host key verification failed", "este PC ainda não conhece o servidor: conecte uma vez com ssh no terminal"),
        (r"File too large", "o disco de destino não aceita arquivos desse tamanho (FAT32 vai até 4 GB)")):
        if re.search(padrao, t, re.I):
            return frase
    linhas = [x for x in t.splitlines() if x.strip()]
    return re.sub(r"^\d{4}/\d\d/\d\d \S+ \w+ *: ", "", linhas[-1])[:220] if linhas else "falhou sem explicar"


# ================================================================ destinos
def config() -> dict:
    try:
        d = json.loads((m.CONF.parent / "destinos.json").read_text())
        return {"destinos": [x for x in d["destinos"] if x["tipo"] in TIPOS and x["id"] and x["nome"]], "limite": d.get("limite") if d.get("limite") in LIMITES else 0}
    except (OSError, ValueError, KeyError, TypeError):
        return {"destinos": [], "limite": 0}


def _gravar(d: dict) -> None:
    a = m.CONF.parent / "destinos.json"
    a.parent.mkdir(parents=True, exist_ok=True)
    tmp = a.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(a)


def limitar(mb: int) -> None:
    _gravar(config() | {"limite": mb})


def destinos() -> list[dict]:
    return config()["destinos"]


def destino(ident: str) -> dict | None:
    """Pelo id ou pelo nome."""
    return next((d for d in destinos() if ident in (d["id"], d["nome"])), None)


def _ini() -> configparser.RawConfigParser:
    c = configparser.RawConfigParser()
    c.optionxform = str
    c.read(_conf())
    return c


def _gravar_ini(c) -> None:
    _conf().parent.mkdir(parents=True, exist_ok=True)
    tmp = _conf().with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        c.write(f)
    tmp.replace(_conf())


def _limpar_campos(tipo: str, campos: dict) -> dict:
    r = {}
    for chave, nome, forma in TIPOS[tipo]["campos"]:
        v = str(campos.get(chave) or "").strip()
        if any(ord(c) < 32 for c in v):
            raise ValueError(f"{nome}: há um caractere que não vale")
        if not v and chave != "pasta" and "talvez" not in forma:
            raise ValueError(f"falta preencher: {nome}")
        if isinstance(forma, list) and v not in forma:
            raise ValueError(f"{nome}: escolha uma das opções")
        r[chave] = v
    if tipo == "local":
        if not r["pasta"] or not Path(r["pasta"]).expanduser().is_dir():
            raise ValueError("escolha uma pasta que existe")
        r["pasta"] = str(Path(r["pasta"]).expanduser().resolve())
        if Path(r["pasta"]) == m.SAIDA.resolve():
            raise ValueError("as ISOs já ficam nesta pasta; escolha outra")
    elif tipo == "ssh":
        if not re.fullmatch(r"[A-Za-z0-9_][\w.@-]*", r["host"]):
            raise ValueError("servidor: use o nome que está no ~/.ssh/config ou usuario@endereco")
        if not re.fullmatch(r"[\w./ -]*", r["pasta"]) or r["pasta"].startswith("-"):
            raise ValueError("a pasta usa letras, números, ponto, hífen e barra")
        r["pasta"] = r["pasta"].rstrip("/") or "."
    else:
        r["pasta"] = r["pasta"].strip("/") or "Sidera ISOs"
        if ".." in r["pasta"].split("/"):
            raise ValueError("a pasta não pode ter ..")
    if tipo == "webdav" and not r["url"].startswith("https://") and not re.match(r"http://(localhost|127\.0\.0\.1)[:/]", r["url"]):
        raise ValueError("o endereço precisa começar com https://, para a senha não viajar aberta")
    if tipo == "s3":
        if r["provider"] == "AWS" and not r["region"]:
            raise ValueError("a AWS precisa da região (ex.: sa-east-1)")
        if r["provider"] != "AWS" and not r["endpoint"]:
            raise ValueError("falta preencher: Endpoint")
    return r


def _caminho(d: dict) -> str:
    return f"{d['id']}:{d['bucket'] + '/' if d.get('bucket') else ''}{d['pasta']}"


class Conexao:
    """Conecta um destino. Nos serviços com login, o navegador abre e `cancelar` desiste da espera."""

    def __init__(self, tipo: str, nome: str, campos: dict):
        self.tipo, self.filho, self.desistiu = tipo, None, False
        self.campos = _limpar_campos(tipo, campos)
        self.nome = " ".join(nome.split())[:40] or TIPOS[tipo]["nome"].split(" (")[0]
        if destino(self.nome):
            raise ValueError(f"já existe um destino chamado {self.nome}")
        self.id = f"{tipo}{secrets.token_hex(3)}"

    def cancelar(self):
        self.desistiu = True
        if self.filho and self.filho.poll() is None:
            self.filho.terminate()

    def conectar(self) -> dict:
        f = self.campos
        d = {"id": self.id, "tipo": self.tipo, "nome": self.nome, "pasta": f["pasta"]} | {k: f[k] for k in ("host", "bucket") if f.get(k)}
        if self.tipo not in SEM_RCLONE:
            sec = {"type": self.tipo} | {k: v for k, v in f.items() if v and k not in ("pasta", "bucket")}
            if "pass" in sec:                    # o rclone guarda a senha embaralhada; vai pela entrada, não pela linha de comando
                sec["pass"] = subprocess.run(_cmd("obscure", "-"), input=sec["pass"], capture_output=True, text=True, check=True).stdout.strip()
            if self.tipo == "drive":
                sec["scope"] = "drive.file"      # só enxerga o que o próprio programa enviou
            if self.tipo == "onedrive":
                sec["access_scopes"] = "Files.Read Files.ReadWrite offline_access"
            if self.tipo == "webdav":
                sec["vendor"] = "nextcloud" if "/remote.php/" in sec["url"] else "other"
            if self.tipo == "s3":
                sec["no_check_bucket"] = "true"
                if sec["provider"] == "Cloudflare":
                    sec.setdefault("region", "auto")
            c = _ini()
            c[self.id] = sec
            _gravar_ini(c)
        try:
            if TIPOS[self.tipo].get("login"):
                self.filho = subprocess.Popen(_cmd("config", "update", self.id, "config_refresh_token=true"), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
                err = self.filho.communicate(timeout=600)[1]
                if self.desistiu:
                    raise ValueError("Conexão cancelada")
                if self.filho.returncode or not _ini().get(self.id, "token", fallback=""):
                    raise ValueError(explicar(err))
            experimentar(d)
        except subprocess.TimeoutExpired:
            self.filho.kill()
            _esquecer(self.id)
            raise ValueError("ninguém entrou na conta em 10 minutos") from None
        except BaseException:
            _esquecer(self.id)
            raise
        conf = config()
        conf["destinos"].append(d)
        _gravar(conf)
        return d


def _esquecer(ident: str) -> None:
    c = _ini()
    if c.remove_section(ident):
        _gravar_ini(c)


def remover(ident: str) -> None:
    """Esquece o destino e a chave de acesso. O que já foi enviado continua lá."""
    conf = config()
    conf["destinos"] = [d for d in conf["destinos"] if d["id"] != ident]
    _gravar(conf)
    _esquecer(ident)
    e = m.escolhas()
    if e["destino"] == ident:
        m.guardar(e | {"destino": ""})


def _ssh(d: dict, comando: str, timeout=60) -> tuple[bool, str]:
    return m.rodar("ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", d["host"], comando, timeout=timeout)


def experimentar(d: dict) -> int | None:
    """Confere se dá para gravar no destino. Devolve os bytes livres, ou None se ele não diz. ValueError explica."""
    if d["tipo"] == "local":
        if not os.access(d["pasta"], os.W_OK):
            raise ValueError(f"não consigo gravar em {d['pasta']}; o disco está conectado?")
        return shutil.disk_usage(d["pasta"]).free
    if d["tipo"] == "ssh":
        q = shlex.quote(d["pasta"])
        ok, out = _ssh(d, f"mkdir -p {q} && test -w {q} && command -v rsync >/dev/null && df -Pk {q} | tail -1")
        if not ok:
            raise ValueError(explicar(out) if out else "o servidor precisa do rsync e de uma pasta em que a sua conta grave")
        try:
            return int(out.split()[-3]) * 1024
        except (ValueError, IndexError):
            return None
    passos = [("lsf", "--max-depth", "1", _caminho(d))] if "bucket" in d else [("mkdir", _caminho(d)), ("lsf", "--max-depth", "1", _caminho(d))]
    for p in passos:
        ok, out = m.rodar(*_cmd(*p, "--retries", "1", "--low-level-retries", "2", "--contimeout", "15s"), timeout=120)
        if not ok and not ("bucket" in d and "directory not found" in out):       # no S3, pasta vazia não existe
            raise ValueError(explicar(out))
    ok, out = m.rodar(*_cmd("about", f"{d['id']}:", "--json"), timeout=60)
    try:
        return json.loads(out).get("free") if ok else None
    except ValueError:
        return None


# ================================================================ enviar
class Envio:
    def __init__(self, n: int, d: dict):
        self.g = next((g for g in m.historico() if g["n"] == n), None)
        if not self.g:
            raise ValueError(f"não há geração {n}")
        self.d, self.filho, self.cancelado, self.comeco = d, None, False, time.time()
        self.iso, self.base = m.SAIDA / self.g["arquivo"], m.nome_arquivo(self.g)
        self.limite = config()["limite"]
        for s in (signal.SIGTERM, signal.SIGINT):
            signal.signal(s, self.cancelar)

    def cancelar(self, *_):
        self.cancelado = True
        if self.filho and self.filho.poll() is None:
            self.filho.terminate()

    def anotar(self, estado="gerando", texto="", pct=0.0, **mais):
        d = {"estado": estado, "texto": texto, "pct": round(pct, 1), "n": self.g["n"], "destino": self.d["id"], "nome": self.d["nome"], "comeco": self.comeco, "pid": os.getpid()} | mais
        tmp = _andamento().with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        tmp.replace(_andamento())

    def _rodar(self, cmd, ler) -> None:
        """Roda e passa cada linha da saída a `ler`, que devolve (%, bytes por segundo) ou None."""
        if self.cancelado:
            raise m.Parou
        self.filho = subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=os.environ | {"LC_ALL": "C"})
        resto, fim = b"", []
        while pedaco := self.filho.stdout.read1(65536):
            *linhas, resto = re.split(rb"[\r\n]", resto + pedaco)
            for x in linhas:
                x = x.decode(errors="replace")
                if r := ler(x):
                    self.anotar(texto=f"Enviando para {self.d['nome']}", pct=min(r[0], 99), velocidade=r[1])
                elif x.strip():
                    try:
                        x = json.loads(x)["msg"]          # o rclone fala em JSON
                    except (ValueError, KeyError, TypeError):
                        pass
                    fim = [*fim[-20:], x]
        self.filho.stdout.close()
        cod = self.filho.wait()
        if self.cancelado:
            raise m.Parou
        if cod:
            raise ValueError(explicar("\n".join([*fim, resto.decode(errors="replace")])))

    def _rsync(self, de: Path, para: str) -> None:
        def ler(x):
            r = re.match(r"\s*[\d,]+\s+(\d+)%\s+([\d.]+)([kMG]?)B/s", x)
            return (float(r[1]), float(r[2]) * {"": 1, "k": 1e3, "M": 1e6, "G": 1e9}[r[3]]) if r else None
        self._rodar(["rsync", "--append-verify", "--times", "--chmod=F644", "--info=progress2", *([f"--bwlimit={self.limite}m"] if self.limite else []), "-e", "ssh -o BatchMode=yes -o ConnectTimeout=15 -o ServerAliveInterval=20", de, para], ler)

    def _rclone(self, de: Path, para: str) -> None:
        def ler(x):
            try:
                s = json.loads(x)
            except ValueError:
                return None
            if "stats" not in s:
                return None
            s = s["stats"]
            return (100 * s["bytes"] / s["totalBytes"] if s.get("totalBytes") else 0, s.get("speed") or 0)
        self._rodar(_cmd("copyto", de, para, "--use-json-log", "--stats", "1s", "--stats-log-level", "NOTICE", "--retries", "5", "--low-level-retries", "20", "--timeout", "2m", *(["--bwlimit", f"{self.limite}M"] if self.limite else [])), ler)

    def _soma_la(self, nome: str) -> str:
        if self.d["tipo"] == "ssh":
            ok, out = _ssh(self.d, f"cd {shlex.quote(self.d['pasta'])} && test -f {shlex.quote(nome)} && sha256sum {shlex.quote(nome)}", timeout=1800)
            return out.split()[0] if ok and out else ""
        a = Path(self.d["pasta"]) / nome
        if not a.is_file():
            return ""
        with a.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest()

    def tudo(self) -> str:
        d, nome, tam = self.d, f"{self.base}.iso", self.g["tamanho"]
        self.anotar(texto=f"Conferindo {d['nome']}")
        livre = experimentar(d)
        arq_soma = self.iso.with_name(f"{self.iso.name}.sha256")
        soma = (arq_soma.read_text().split() or [""])[0] if arq_soma.is_file() else ""
        if not re.fullmatch(r"[0-9a-f]{64}", soma):
            self.anotar(texto="Calculando o SHA-256")
            with self.iso.open("rb") as f:
                soma = hashlib.file_digest(f, "sha256").hexdigest()
        with tempfile.TemporaryDirectory() as t:
            peq = [Path(t) / f"{nome}.sha256"]
            peq[0].write_text(f"{soma}  {nome}\n")
            pac = self.iso.with_suffix(".pacotes.txt")
            if pac.is_file():
                peq.append(Path(t) / f"{self.base}.pacotes.txt")
                shutil.copyfile(pac, peq[1])
            if d["tipo"] in SEM_RCLONE:
                prefixo = f"{d['host']}:{d['pasta']}/" if d["tipo"] == "ssh" else f"{d['pasta']}/"
                if self._soma_la(nome) != soma:
                    # chega com outro nome e só vira .iso depois de conferida: ninguém pega uma pela metade
                    ja = self._tamanho_la(f"{nome}.parcial")
                    if ja > tam:
                        self._tirar_parcial(nome)
                        ja = 0
                    if livre is not None and livre < tam - ja:
                        raise ValueError(f"o destino tem só {m.tamanho(livre)} livres; a ISO tem {m.tamanho(tam)}")
                    self._rsync(self.iso, f"{prefixo}{nome}.parcial")
                    self.anotar(texto="Conferindo a cópia", pct=99)
                    if self._soma_la(f"{nome}.parcial") != soma:
                        self._tirar_parcial(nome)
                        raise ValueError("a cópia chegou diferente da original; apaguei, envie de novo")
                    self._renomear(nome)
                for a in peq:
                    self._rsync_pequeno(a, f"{prefixo}{a.name}")
            else:
                ok, out = m.rodar(*_cmd("lsjson", f"{_caminho(d)}/{nome}"), timeout=120)
                ja = ok and any(x.get("Size") == tam for x in json.loads(out or "[]"))
                if livre is not None and livre < tam and not ja:
                    raise ValueError(f"{d['nome']} tem só {m.tamanho(livre)} livres; a ISO tem {m.tamanho(tam)}")
                self._rclone(self.iso, f"{_caminho(d)}/{nome}")
                self.anotar(texto="Conferindo a cópia", pct=99)
                ok, out = m.rodar(*_cmd("lsjson", f"{_caminho(d)}/{nome}"), timeout=300)
                if not ok or not any(x.get("Size") == tam for x in json.loads(out)):
                    raise ValueError("o envio terminou, mas o arquivo não apareceu inteiro no destino")
                for a in peq:
                    self._rclone(a, f"{_caminho(d)}/{a.name}")
        return nome

    def _tamanho_la(self, nome: str) -> int:
        if self.d["tipo"] == "local":
            a = Path(self.d["pasta"]) / nome
            return a.stat().st_size if a.is_file() else 0
        ok, out = _ssh(self.d, f"cd {shlex.quote(self.d['pasta'])} && stat -c %s {shlex.quote(nome)} 2>/dev/null || echo 0")
        return int(out) if ok and out.isdigit() else 0

    def _tirar_parcial(self, nome: str) -> None:
        if self.d["tipo"] == "local":
            (Path(self.d["pasta"]) / f"{nome}.parcial").unlink(missing_ok=True)
        else:
            _ssh(self.d, f"cd {shlex.quote(self.d['pasta'])} && rm -f {shlex.quote(nome + '.parcial')}")

    def _renomear(self, nome: str) -> None:
        if self.d["tipo"] == "local":
            p = Path(self.d["pasta"])
            (p / f"{nome}.parcial").replace(p / nome)
            return
        ok, out = _ssh(self.d, f"cd {shlex.quote(self.d['pasta'])} && mv -f {shlex.quote(nome + '.parcial')} {shlex.quote(nome)}")
        if not ok:
            raise ValueError(explicar(out))

    def _rsync_pequeno(self, de: Path, para: str) -> None:
        self._rodar(["rsync", "--chmod=F644", "-e", "ssh -o BatchMode=yes", de, para], lambda _x: None)


def enviando() -> dict:
    """O envio que está andando agora, ou {}."""
    return m.andamento(_andamento()) if m.rodando(_andamento()) else {}


def andamento() -> dict:
    return m.andamento(_andamento())


def _anotar_envio(n: int, d: dict, nome: str, **mais) -> None:
    a = m.SAIDA / f"geracao-{n}.envios.json"
    r = envios(n)
    r[d["id"]] = r.get(d["id"], {}) | {"nome": d["nome"], "arquivo": nome, "quando": dt.datetime.now().isoformat(timespec="minutes")} | mais
    a.write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n")


def envios(n: int) -> dict[str, dict]:
    """Para onde esta geração já foi."""
    try:
        return json.loads((m.SAIDA / f"geracao-{n}.envios.json").read_text())
    except (OSError, ValueError):
        return {}


def enviar(n: int, ident: str) -> int:
    """Envia aqui mesmo, até o fim. A janela usa `comecar`."""
    d = destino(ident)
    try:
        if enviando():
            raise ValueError("já há uma ISO sendo enviada")
        if not d:
            raise ValueError(f"não há o destino {ident}")
        v = Envio(n, d)
    except ValueError as ex:
        print(ex)
        return 1
    try:
        nome = v.tudo()
    except m.Parou:
        v.anotar("cancelada")
        print("Envio cancelado.")
        return 2
    except (ValueError, OSError, KeyError) as ex:
        v.anotar("falhou", erro=str(ex))
        m.avisar(f"A ISO não foi para {d['nome']}", f"{ex}. Ela continua neste PC.")
        print(ex)
        return 1
    _anotar_envio(n, d, nome)
    v.anotar("pronta", pct=100, texto=nome)
    m.avisar("ISO enviada", f"{nome} está em {d['nome']}")
    print(f"Enviada: {nome} em {d['nome']}")
    return 0


def comecar(n: int, ident: str) -> tuple[bool, str]:
    d = destino(ident)
    if not d:
        return False, "esse destino não existe mais"
    if enviando():
        return False, "já há uma ISO sendo enviada"
    if d["tipo"] not in SEM_RCLONE and not rclone():
        return False, "falta o rclone: baixe pela aba Nuvem"
    _andamento().unlink(missing_ok=True)
    ok, out = m.ao_fundo(UNIDADE, "Enviando a ISO", "enviar", str(n), d["id"])
    return ok, f"Enviando para {d['nome']}" if ok else out


def cancelar() -> tuple[bool, str]:
    v = enviando()
    if not v:
        return False, "nada sendo enviado"
    os.kill(v["pid"], signal.SIGTERM)
    return True, "Cancelando o envio…"


def link(n: int, ident: str) -> str:
    """Cria no serviço um link de download. Quem tiver o link consegue baixar."""
    d, v = destino(ident), None
    v = d and envios(n).get(d["id"])
    if not v:
        raise ValueError("esta ISO ainda não foi enviada para lá")
    if not TIPOS[d["tipo"]].get("link"):
        raise ValueError(f"{TIPOS[d['tipo']]['nome']} não cria link por aqui")
    ok, out = m.rodar(*_cmd("link", f"{_caminho(d)}/{v['arquivo']}", *(["--expire", "7d"] if d["tipo"] == "s3" else [])), timeout=120)
    url = next((x for x in reversed(out.splitlines()) if x.startswith("http")), "")
    if not ok or not url:
        raise ValueError(explicar(out))
    if d["tipo"] != "s3":                        # o do S3 vence em 7 dias: não adianta guardar
        _anotar_envio(n, d, v["arquivo"], link=url, quando=v["quando"])
    return url
