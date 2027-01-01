#!/usr/bin/env python3
"""Passa a conta desta pessoa para o Sidera instalado por pacote (/usr), sem mudar as escolhas dela.

  sidera_migrar.py textos      os atalhos e botões que chamavam ~/.local/bin passam a chamar /usr/libexec/sidera
  sidera_migrar.py precisa     sai com 0 se a conta ainda usa os links do pacote 1.1.0 ou anterior
  sidera_migrar.py migrar      textos + links, atalhos do menu e histórico; guarda o que mudar em ~/backup-sidera-<data>

O "migrar" também serve para quem usava uma pasta clonada: o clone não é alterado. Só muda o que existe no pacote: programas de
outros projetos em ~/.local/bin (o sidera-iso, por exemplo) ficam como estão.
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HOME = Path.home()
CFG = Path(os.environ.get("XDG_CONFIG_HOME") or HOME / ".config")
ESTADO = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local/state")
LOCAL = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
PROG = Path(__file__).resolve().parent
DADOS = Path("/usr/share/sidera")
MENU = ("sidera", "sidera-sobre", "sidera-atualizacoes", "sidera-galeria", "local.sidera.Constelacao", "sidera-musica")
INST = CFG / "sidera/instalacao.conf"
BK = HOME / f"backup-sidera-{time.strftime('%Y-%m-%d-%H%M%S')}"


def repo() -> Path | None:
    m = re.search(r'^REPO="(.*)"$', INST.read_text(), re.M) if INST.exists() else None
    return Path(m[1]) if m else None


def origens() -> list[str]:
    r = repo()
    o = ["$HOME/.local/bin", "~/.local/bin", f"{HOME}/.local/bin", "/usr/share/sidera/bin"]
    return o + ([f"{r}/bin"] if r and (r / "bin").is_dir() else [])


def guarda(p: Path) -> None:
    d = BK / p.relative_to(HOME)
    if not os.path.lexists(d):
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, d, follow_symlinks=False)


def arquivos() -> list[Path]:
    return [p for padrao in (CFG.glob("umbriel/*.toml"), CFG.glob("noctalia/**/*.toml"), ESTADO.glob("noctalia/settings.toml"),
                             CFG.glob("sidera/*.json"), CFG.glob("sidera/perfis/*.json"), CFG.glob("systemd/user/sidera-*"),
                             LOCAL.glob("luciole/scripts/**/*"), CFG.glob("luciole/scripts/**/*"))
            for p in padrao if p.is_file() and not p.is_symlink()]


def textos(copia: bool) -> int:
    pasta = re.compile("(?:" + "|".join(re.escape(o) for o in sorted(origens(), key=len, reverse=True)) + r")/([A-Za-z][\w.-]*)")
    n = 0
    for p in arquivos():
        try:
            velho = p.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        novo = pasta.sub(lambda m: str(PROG / m[1]) if (PROG / m[1]).is_file() else m[0], velho)
        if novo != velho:
            if copia:
                guarda(p)
            tmp = p.with_name(f".{p.name}.novo")
            tmp.write_text(novo)
            shutil.copymode(p, tmp)
            os.replace(tmp, p)
            n += 1
    return n


def links() -> list[Path]:
    """Os do pacote antigo saem todos; os de um clone, só os que o pacote substitui (o resto é ferramenta de desenvolvimento)."""
    r = repo()
    clone = str(r / "bin") if r else ""
    sai = []
    for p in (HOME / ".local/bin").glob("*"):
        pasta = os.path.dirname(os.readlink(p)) if p.is_symlink() else ""
        if pasta == "/usr/share/sidera/bin" or (pasta and pasta == clone and (PROG / p.name).is_file()):
            sai.append(p)
    return sai


def menu() -> None:
    """Os atalhos pessoais ficariam na frente dos do pacote."""
    for n in MENU:
        p = LOCAL / "applications" / f"{n}.desktop"
        if p.is_file() and (Path("/usr/share/applications") / p.name).is_file():
            guarda(p)
            p.unlink()


def historico() -> None:
    """Quem vinha de um clone passa a ter o histórico local, como nas contas novas."""
    r = repo()
    if not r or not (r / "bin").is_dir():
        return
    h = LOCAL / "sidera/historico"
    if not (h / ".git").exists():
        h.mkdir(parents=True, exist_ok=True)
        for d in ("config", "estado", "documentos"):
            shutil.copytree(DADOS / d, h / d, dirs_exist_ok=True)
        subprocess.run(["chmod", "-R", "u+rwX", str(h)], check=True)
        g = ["git", "-C", str(h)]
        for c in (["init", "-q", "-b", "main"], ["config", "user.name", "Sidera"], ["config", "user.email", "sidera@localhost"],
                  ["add", "-A"], ["commit", "-qm", "Configurações de fábrica"]):
            subprocess.run(g + c, check=True)
    guarda(INST)
    INST.write_text(re.sub(r'^REPO=".*"$', lambda _: f'REPO="{h}"', INST.read_text(), flags=re.M))


def migrar() -> None:
    n = textos(True)
    for p in links():
        guarda(p)
        p.unlink()
    menu()
    historico()
    chama = [sys.executable, "-B", "-c", f"import sys; sys.path.insert(0, {str(PROG)!r}); import sidera_comum as sc; "
             "sc.nova_aba_preparar(); print(sc.commit('Sidera pelo pacote do sistema'))"]
    subprocess.run(chama, stdout=subprocess.DEVNULL, check=False)
    print(f"Pronto: {n} arquivo(s) de configuração agora usam o Sidera do sistema. O que mudou está em {BK}" if BK.exists()
          else "Nada a mudar: esta conta já usa o Sidera do sistema.")


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) == 2 else ""
    if acao == "textos":
        textos(False)
    elif acao == "precisa":
        sys.exit(0 if any(os.readlink(p).startswith("/usr/share/sidera/bin/") for p in links()) else 1)
    elif acao == "migrar" and DADOS.joinpath("VERSAO").exists():
        migrar()
    else:
        sys.exit(__doc__)
