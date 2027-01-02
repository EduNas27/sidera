#!/usr/bin/env python3
"""O Sidera de quem usa a pasta clonada do GitHub: que versões existem e como passar para uma delas, sem RPM.

As versões são as etiquetas sidera-v* do repositório. Trocar de versão troca só o código; config/, estado/ e a colinha, onde ficam as escolhas
desta pessoa, continuam como estão (como no pacote). Cada troca é um commit, e a anterior fica em refs/sidera/antes.
Numa pasta com código mudado por ela mesma, nada é tocado: o git é de quem desenvolve.

Uso: sidera_pasta.py versoes | trocar <versão>
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import sidera_comum as sc

PASTA = sc.DADOS
CACHE = sc.CACHE / "atualizacoes-pasta.json"
NOTAS = "ferramentas/pacotes/novidades/sidera.md"
CODIGO = (".", *(f":(exclude){p}" for p in sc.CONFIG_NO_REPO))
LIGAR = PASTA / "sistema/atualizacoes/ligar.sh"
MOTIVOS = {
    "sem_git": "Esta pasta do Sidera não veio do git, então não sei de onde atualizar. Baixe de novo com git clone, ou instale o pacote.",
    "sua": "Esta pasta do Sidera tem código mudado por você. Para não perder nada, atualize pelo git.",
    "no_meio": "Há uma operação do git pela metade na pasta do Sidera. Termine ou cancele antes de atualizar.",
}


class Erro(Exception):
    """O texto é para a pessoa."""


def usa() -> bool:
    """Este Sidera roda de uma pasta, e não do pacote?"""
    return not sc.PACOTE.exists() and (PASTA / "instalar.sh").is_file()


def _git(*args: str, tempo: int = 60, **env) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", "-C", str(PASTA), *args], capture_output=True, text=True, timeout=tempo, stdin=subprocess.DEVNULL,
                              env=dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C.UTF-8", **env))
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(args, 1, "", str(e))


def _faz(*args: str, **env) -> str:
    p = _git(*args, **env)
    if p.returncode:
        raise Erro((p.stderr.strip().splitlines() or ["git"])[-1][:200])
    return p.stdout.strip()


def numero(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v))


def etiquetas() -> list[dict]:
    r = []
    for l in _git("for-each-ref", "--format=%(refname:short)\t%(creatordate:unix)", "refs/tags/sidera-v*").stdout.splitlines():
        t, q = l.split("\t")
        if re.fullmatch(r"sidera-v\d+(\.\d+)+", t):
            r.append({"tag": t, "versao": t.removeprefix("sidera-v"), "quando": int(q or 0)})
    return sorted(r, key=lambda x: numero(x["versao"]), reverse=True)


def _igual(a: str) -> bool:
    return _git("diff", "--quiet", a, "HEAD", "--", *CODIGO).returncode == 0


def olhar() -> dict:
    """{"versao": a desta pasta, "motivo": "" ou por que não dá para trocar}. Não usa a internet."""
    if not (PASTA / ".git").exists() or not shutil.which("git") or _git("remote", "get-url", "origin").returncode:
        return {"versao": "", "motivo": "sem_git"}
    tags = etiquetas()
    base = next((t["versao"] for t in tags if _igual(t["tag"])), "")
    limpa = bool(base)
    if not base:                                                # clonada entre uma versão e outra: vale a última antes dela
        tronco = _git("merge-base", "HEAD", "refs/remotes/origin/main").stdout.strip()
        limpa = bool(tronco) and _igual(tronco)
        base = _git("describe", "--tags", "--abbrev=0", "--match", "sidera-v*", tronco or "HEAD").stdout.strip().removeprefix("sidera-v")
    pasta_git = Path(_git("rev-parse", "--absolute-git-dir").stdout.strip())
    if any((pasta_git / x).exists() for x in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply")):
        return {"versao": base, "motivo": "no_meio"}
    mudado = _git("status", "--porcelain", "--untracked-files=no", "--", *CODIGO).stdout.strip()
    return {"versao": base, "motivo": "sua" if mudado or not limpa else ""}


def buscar() -> None:
    """Traz as etiquetas novas. Nada na pasta muda."""
    raso = ["--unshallow"] if _git("rev-parse", "--is-shallow-repository").stdout.strip() == "true" else []
    p = _git("fetch", "-q", *raso, "origin", "+refs/heads/main:refs/remotes/origin/main", "refs/tags/sidera-v*:refs/tags/sidera-v*", tempo=600)
    if p.returncode:
        rede = re.search(r"resolve|connect|network|timed? ?out|unable to access", p.stderr + p.stdout, re.I)
        raise Erro("Sem internet, ou o servidor não respondeu. Confira a rede e tente de novo." if rede or not p.stderr.strip() else p.stderr.strip().splitlines()[-1][:200])


def ver(renovar: bool) -> dict:
    """{"quando", "versao", "motivo", "nova", "erro"}. Sem renovar, usa a última busca."""
    try:
        d = json.loads(CACHE.read_text())
    except (OSError, ValueError):
        d = {"quando": 0}
    erro = ""
    o = olhar()
    if renovar and o["motivo"] != "sem_git":
        try:
            buscar()
            d["quando"], o = time.time(), olhar()
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps({"quando": d["quando"]}))
        except Erro as e:
            erro = str(e)
    tags = etiquetas() if o["motivo"] != "sem_git" else []
    nova = tags[0]["versao"] if tags and not o["motivo"] and numero(tags[0]["versao"]) > numero(o["versao"]) else ""
    return o | {"quando": d["quando"], "nova": nova, "erro": erro}


def item(d: dict) -> dict:
    """A versão nova no formato dos itens do serviço, para entrar na mesma lista."""
    return {"nome": "sidera", "pacotes": [{"nome": "sidera", "de": d["versao"], "para": d["nova"], "nevra": ""}], "tamanho": 0, "avisos": [], "peso": 0, "seguranca": False,
            "critico": False, "repo": "GitHub", "resumo": "Temas, apps e novidades do projeto", "linha": "sidera", "pasta": True}


def notas(de: str, para: str) -> str:
    """As novidades, em português, das versões depois de `de` até `para`."""
    texto = _git("show", f"sidera-v{para}:{NOTAS}").stdout
    r = []
    for v, corpo in re.findall(r"^## (\d[\d.]*)\S* \([^)]*\)\n(.*?)(?=^## |\Z)", texto, re.M | re.S):
        if numero(de) < numero(v) <= numero(para):
            r.append(v + "\n" + "\n".join("• " + l[2:] for l in corpo.splitlines() if l.startswith("- ")))
    return "\n\n".join(r)


def sem_volta(versao: str) -> bool:
    """Essa versão é de antes desta tela: de lá, só se volta pelo terminal."""
    return _git("cat-file", "-e", f"sidera-v{versao}:bin/sidera_pasta.py").returncode != 0


def comando_volta() -> str:
    return f'git -C "{PASTA}" reset --keep refs/sidera/antes && "{PASTA}/instalar.sh" --ferramentas'


def trocar(versao: str) -> sc.Resultado:
    """Passa o código para a versão escolhida, mais nova ou mais antiga. Se algo falhar, volta tudo."""
    tag = f"sidera-v{versao}"
    with sc._commit_lock:
        o = olhar()
        if o["motivo"]:
            return False, MOTIVOS[o["motivo"]]
        if tag not in [t["tag"] for t in etiquetas()]:
            return False, "Não achei essa versão. Busque de novo."
        if _igual(tag):
            return True, f"O Sidera já está na versão {versao}."
        antes = _git("rev-parse", "HEAD").stdout.strip()
        try:
            tem = set(_faz("ls-files", "-z").split("\0"))
            dela = [x for x in _faz("ls-tree", "-r", "-z", "--name-only", tag).split("\0") if x]
            conf = [x for x in dela if any(x == c or x.startswith(c + "/") for c in sc.CONFIG_NO_REPO)]
            if solto := [x for x in dela if x not in tem and x not in conf and os.path.lexists(PASTA / x)]:
                return False, f"Há um arquivo seu no lugar de um da versão nova: {solto[0]}. Mude o nome dele e tente de novo."
        except Erro as e:
            return False, str(e)
        try:
            _faz("restore", f"--source={tag}", "--staged", "--worktree", "--", *CODIGO)
            if novos := [x for x in conf if x not in tem and not os.path.lexists(PASTA / x)]:       # padrões que só existem na outra versão
                _faz("restore", f"--source={tag}", "--staged", "--worktree", "--", *(f":(literal){x}" for x in novos))
            pais = ["-p", antes] + (["-p", f"{tag}^{{commit}}"] if _git("merge-base", "--is-ancestor", tag, "HEAD").returncode else [])
            eu = {} if _git("config", "user.email").stdout.strip() else {f"GIT_{q}_{c}": v for q in ("AUTHOR", "COMMITTER") for c, v in (("NAME", "Sidera"), ("EMAIL", "sidera@localhost"))}
            feito = _faz("commit-tree", _faz("write-tree"), *pais, "-m", f"Sidera {versao}", **eu)
            _faz("update-ref", "refs/sidera/antes", antes)
            _faz("update-ref", "-m", f"Sidera {versao}", "HEAD", feito, antes)
        except Erro as e:
            _git("restore", f"--source={antes}", "--staged", "--worktree", "--", *CODIGO)
            return False, f"Não consegui trocar a versão, e tudo ficou como estava: {e}"
    ok, out = sc.run(str(PASTA / "instalar.sh"), "--ferramentas", timeout=300)
    if not ok:
        return False, f"O Sidera foi para a versão {versao}, mas falta ligar os programas. Rode no terminal: {PASTA}/instalar.sh --ferramentas"
    return True, f"Sidera {versao} pronto. Feche e abra o app para usar."


if __name__ == "__main__":
    if not usa():
        sys.exit("este Sidera é o do pacote: use o dnf")
    if sys.argv[1:] == ["versoes"]:
        d = ver(True)
        print(f"nesta pasta: {d['versao'] or '?'}  {MOTIVOS.get(d['motivo'], '')}{d['erro']}")
        print("\n".join(t["versao"] for t in etiquetas()))
    elif len(sys.argv) == 3 and sys.argv[1] == "trocar":
        ok, msg = trocar(sys.argv[2].removeprefix("sidera-v"))
        print(msg)
        sys.exit(not ok)
    else:
        sys.exit(__doc__)
