"""Pontos de restauração do Sidera: um retrato do sistema (Btrfs) antes de cada atualização, e a volta a ele.

Só quem administra usa, pelo sidera-atualizador. Os retratos ficam no topo do disco, em sidera-pontos/, fora do sistema que volta.
O /boot costuma ficar em outra partição e não entra no retrato. Por isso, antes dele, o /boot é copiado para COPIA, dentro do sistema:
cada ponto leva os kernels com que funcionava, e a volta põe os dois de acordo. A pasta pessoal é outro subvolume e nunca é tocada.
"""
import contextlib
import ctypes
import json
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

PASTA, LIMITE = "sidera-pontos", 5
COPIA = Path("/var/lib/sidera/pontos/boot")
VOLTA = Path("/run/sidera/volta.json")                         # some ao reiniciar: é quando a volta acontece
ATUALIZACOES = "var/lib/sidera/atualizacoes"
BOOT = Path("/boot")
POUCO = 0.10                                                    # com menos que isto livre no disco, os pontos antigos saem


class Erro(Exception):
    def __init__(self, codigo: str, detalhe: str = ""):
        super().__init__(f"{codigo} {detalhe}")
        self.codigo, self.detalhe = codigo, detalhe


def _roda(*cmd: str) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, check=False, env=dict(os.environ, LC_ALL="C"))
    if p.returncode:
        raise Erro("ponto", f"{Path(cmd[0]).name}: {p.stderr.strip()[-300:]}")
    return p.stdout


# ================================================================ dá para usar?
def _montagens() -> dict[str, dict]:
    r = {}
    for linha in Path("/proc/self/mountinfo").read_text().splitlines():
        a, b = linha.split(" - ", 1)
        a, b = a.split(), b.split()
        r[a[4]] = {"raiz": a[3], "tipo": b[0], "fonte": b[1]}
    return r


def _nome_da_raiz() -> str:
    m = re.search(r"\brootflags=\S*?\bsubvol=/?([^,\s]+)", Path("/proc/cmdline").read_text())
    return m[1] if m else ""


def motivo() -> str:
    """"" = dá para criar e voltar. Senão, por que não dá."""
    m = _montagens()
    if m["/"]["tipo"] != "btrfs":
        return "sem_btrfs"
    nome = _nome_da_raiz()
    if not nome or "/" in nome or "/usr" in m or not (VOLTA.exists() or m["/"]["raiz"] == f"/{nome}"):
        return "disco_diferente"
    with contextlib.suppress(OSError):
        if any(x.split()[1:2] == ["/"] and "subvolid=" in x for x in Path("/etc/fstab").read_text().splitlines() if not x.startswith("#")):
            return "disco_diferente"
    if "/boot" in m and not any((BOOT / "loader/entries").glob("*.conf")):
        return "boot_diferente"
    return "" if shutil.which("btrfs") else "disco_diferente"


@contextlib.contextmanager
def _topo():
    """O topo do disco, onde o sistema e os pontos são pastas lado a lado."""
    t = Path(f"/run/sidera/topo-{os.getpid()}-{time.monotonic_ns()}")
    t.mkdir(parents=True, mode=0o700)
    try:
        _roda("mount", "-t", "btrfs", "-o", "subvolid=5,noatime", _montagens()["/"]["fonte"], str(t))
        try:
            yield t
        finally:
            _roda("umount", str(t))
    finally:
        t.rmdir()


# ================================================================ /boot
def _arquivos(d: Path) -> dict[str, Path]:
    """Kernels e entradas do menu. O de resgate não muda e é grande; o grub2/ e o efi/ servem para qualquer kernel."""
    return {str(p.relative_to(d)): p for p in [*d.glob("*"), *d.glob("loader/entries/*.conf")]
            if p.is_file() and not p.is_symlink() and "rescue" not in p.name and not p.name.startswith(".")}


def _igual(a: Path, b: Path) -> bool:
    try:
        x, y = a.stat(), b.stat()
    except OSError:
        return False
    return x.st_size == y.st_size and int(x.st_mtime) == int(y.st_mtime)


def _copiar(de: Path, para: Path) -> None:
    para.parent.mkdir(parents=True, exist_ok=True)
    novo = para.with_name(f".{para.name}.sidera")
    try:
        shutil.copyfile(de, novo)
        shutil.copystat(de, novo)
        os.chown(novo, 0, 0)
        with novo.open("rb") as f:
            os.fsync(f.fileno())
        novo.replace(para)
    finally:
        novo.unlink(missing_ok=True)


def _versao(nome: str) -> str:
    """A versão do kernel a que um arquivo do /boot pertence ("" = a nenhuma)."""
    m = re.match(r"(?:vmlinuz|initramfs|System\.map|config|symvers)-(.+?)(?:\.img|\.xz|\.gz|\.zst)?$", nome)
    return m[1] if m else ""


def _da_versao(arqs: dict[str, Path], v: str) -> list[str]:
    return [n for n in arqs if _versao(n) == v or n.startswith("loader/entries/") and n.endswith(f"-{v}.conf")]


def _separado() -> bool:
    return "/boot" in _montagens()


def _guardar_boot() -> None:
    if not _separado():
        return
    agora = _arquivos(BOOT)
    COPIA.mkdir(parents=True, exist_ok=True)
    COPIA.parent.chmod(0o700)
    for n, p in agora.items():
        if not _igual(p, COPIA / n):
            _copiar(p, COPIA / n)
    for n, p in _arquivos(COPIA).items():
        if n not in agora:
            p.unlink()


def _kernel_padrao() -> str:
    with contextlib.suppress(Erro, OSError):
        return _roda("grubby", "--default-kernel").strip().rsplit("/vmlinuz-", 1)[-1]
    return os.uname().release


def _kernels(arqs: dict[str, Path], sistema: Path) -> list[str]:
    """Os kernels que abrem aquele sistema: têm a imagem, o initramfs, a entrada do menu e os módulos."""
    r = []
    for n in arqs:
        v = _versao(n) if n.startswith("vmlinuz-") else ""
        if v and f"initramfs-{v}.img" in arqs and any(x.startswith("loader/") for x in _da_versao(arqs, v)) and (sistema / "usr/lib/modules" / v / "modules.dep").exists():
            r.append(v)
    return sorted(r, key=lambda v: [int(x) if x.isdigit() else -1 for x in re.split(r"[.\-_]", v)])


# ================================================================ criar, listar e apagar
def _ler(arq: Path) -> dict:
    try:
        d = json.loads(arq.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _gravar(arq: Path, d: dict) -> None:
    novo = arq.with_name(f".{arq.name}.novo")
    novo.write_text(json.dumps(d, ensure_ascii=False))
    novo.replace(arq)


def _lista(t: Path) -> list[dict]:
    return sorted((d for a in (t / PASTA).glob("*.json") if (d := _ler(a)) and d.get("id") == a.stem and (t / PASTA / a.stem).is_dir()), key=lambda d: -d["quando"])


def _apagar(t: Path, ident: str) -> None:
    _roda("btrfs", "subvolume", "delete", str(t / PASTA / ident))
    (t / PASTA / f"{ident}.json").unlink(missing_ok=True)


def _dados(t: Path, porque: str) -> dict:
    base = ident = time.strftime("%Y%m%d-%H%M%S")
    n = 1
    while (t / PASTA / ident).exists():
        n += 1
        ident = f"{base}-{n}"
    m = re.search(r'^VERSION_ID="?(\d+)', Path("/etc/os-release").read_text(), re.M)
    return {"id": ident, "quando": time.time(), "porque": porque, "kernel": _kernel_padrao(), "fedora": int(m[1]) if m else 0}


def _limpar(t: Path, limite: int) -> None:
    todos = _lista(t)
    for d in todos[limite:]:
        _apagar(t, d["id"])
    todos = todos[:limite]
    while len(todos) > 1 and (s := os.statvfs(t)).f_bavail < s.f_blocks * POUCO:
        _apagar(t, todos.pop()["id"])
        _roda("btrfs", "subvolume", "sync", str(t))


def criar(porque: str) -> str:
    if m := motivo():
        raise Erro(m)
    if VOLTA.exists():
        raise Erro("volta_pronta")
    _guardar_boot()
    with _topo() as t:
        (t / PASTA).mkdir(mode=0o700, exist_ok=True)
        d = _dados(t, porque)
        _roda("btrfs", "subvolume", "snapshot", "-r", "/", str(t / PASTA / d["id"]))
        _gravar(t / PASTA / f"{d['id']}.json", d)
        _limpar(t, LIMITE)
    return d["id"]


def listar() -> list[dict]:
    if motivo():
        return []
    with _topo() as t:
        return _lista(t)


def apagar(ident: str) -> None:
    if VOLTA.exists():
        raise Erro("volta_pronta")
    with _topo() as t:
        if not any(d["id"] == ident for d in _lista(t)):
            raise Erro("ponto_sumiu")
        _apagar(t, ident)


# ================================================================ voltar
def _trocar(a: Path, b: Path) -> None:
    """Troca os dois nomes de uma vez só: mesmo que falte luz, o sistema sempre existe no lugar certo."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(a), -100, os.fsencode(b), 2):
        raise Erro("ponto", os.strerror(ctypes.get_errno()))


def _mudar_internos(t: Path, de: Path, para: Path) -> None:
    """Subvolumes dentro do sistema (os do snapper, por exemplo) não entram no retrato: seguem com o sistema que vai abrir."""
    for linha in _roda("btrfs", "subvolume", "list", "-o", str(de)).splitlines():
        p = t / linha.split(" path ", 1)[1]
        with contextlib.suppress(ValueError, OSError):
            novo = para / p.relative_to(de)
            if novo.is_dir() and not any(novo.iterdir()):
                novo.rmdir()
                try:
                    p.rename(novo)
                except OSError:
                    novo.mkdir()


def _por_boot(origem: dict[str, Path], sistema: Path, preferido: str) -> list[str]:
    """Deixa no /boot os kernels daquele sistema, sem tirar os de agora. Devolve os que abrem ele."""
    bons = _kernels(origem, sistema)
    if not bons:
        raise Erro("ponto_boot")
    por = [n for v in bons for n in _da_versao(origem, v) if not _igual(origem[n], BOOT / n)]
    s = os.statvfs(BOOT)
    if sum(origem[n].stat().st_size for n in por) + 20_000_000 > s.f_bavail * s.f_frsize:
        raise Erro("espaco_boot", str(sum(origem[n].stat().st_size for n in por)))
    for n in sorted(por, key=lambda n: n.startswith("loader/")):        # a entrada do menu só depois do kernel dela
        _copiar(origem[n], BOOT / n)
    _roda("grubby", f"--set-default=/boot/vmlinuz-{preferido if preferido in bons else bons[-1]}")
    return bons


def _tirar_do_boot(bons: list[str]) -> None:
    """Tira os kernels sem módulos no sistema que vai abrir. Continuam na cópia do outro sistema."""
    arqs = _arquivos(BOOT)
    for v in {_versao(n) for n in arqs} - {""} - set(bons):
        for n in sorted(_da_versao(arqs, v), key=lambda n: not n.startswith("loader/")):
            arqs[n].unlink()


def voltar(ident: str) -> dict:
    """Prepara a volta. Ela acontece quando o computador reiniciar; até lá, desistir() desfaz."""
    if m := motivo():
        raise Erro(m)
    if VOLTA.exists():
        raise Erro("volta_pronta")
    _guardar_boot()                                             # o sistema de agora também precisa poder voltar
    separado, raiz = _separado(), _nome_da_raiz()
    with _topo() as t:
        alvo = next((d for d in _lista(t) if d["id"] == ident), None)
        if not alvo:
            raise Erro("ponto_sumiu")
        d = _dados(t, "volta")
        novo = t / PASTA / d["id"]
        _roda("btrfs", "subvolume", "snapshot", str(t / PASTA / ident), str(novo))
        try:
            # o que estava baixado entraria de novo no próximo reinício; as escolhas continuam as de agora
            (novo / "system-update").unlink(missing_ok=True)
            shutil.rmtree(novo / "usr/lib/sysimage/libdnf5/offline", ignore_errors=True)
            a = novo / ATUALIZACOES
            a.mkdir(parents=True, exist_ok=True)
            for n in ("preparado.json", "adiado.json", "ultimo.json"):
                (a / n).unlink(missing_ok=True)
            with contextlib.suppress(FileNotFoundError):
                shutil.copy2(Path("/") / ATUALIZACOES / "config.json", a / "config.json")
            _gravar(a / "voltou.json", {"quando": time.time(), "ponto": alvo["quando"]})
            (a / "voltou.json").chmod(0o644)
            if separado:
                bons = _por_boot(_arquivos(novo / COPIA.relative_to("/")), novo, alvo.get("kernel", ""))
            os.sync()
            _trocar(t / raiz, novo)
        except BaseException:
            if separado:
                with contextlib.suppress(Erro):
                    _roda("grubby", f"--set-default=/boot/vmlinuz-{d['kernel']}")
            _roda("btrfs", "subvolume", "delete", str(novo))
            raise
        v = {"ponto": alvo, "antes": d["id"]}
        VOLTA.parent.mkdir(parents=True, exist_ok=True)
        _gravar(VOLTA, v)
        _gravar(t / PASTA / f"{d['id']}.json", d)               # o sistema de agora vira o ponto "antes de voltar"
        _mudar_internos(t, novo, t / raiz)
        if separado:
            _tirar_do_boot(bons)
        os.sync()
    return v


def volta() -> dict | None:
    return _ler(VOLTA) or None


def desistir() -> None:
    """Antes de reiniciar: destroca, e fica tudo como estava."""
    v = volta()
    if not v:
        raise Erro("nada")
    raiz = _nome_da_raiz()
    with _topo() as t:
        agora = t / PASTA / v["antes"]
        if _separado():
            _por_boot(_arquivos(COPIA), agora, _ler(t / PASTA / f"{v['antes']}.json").get("kernel", ""))
        _mudar_internos(t, t / raiz, agora)
        _trocar(t / raiz, agora)
        VOLTA.unlink()
        if _separado():
            _tirar_do_boot(_kernels(_arquivos(BOOT), t / raiz))
        _apagar(t, v["antes"])
        os.sync()
