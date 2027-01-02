#!/usr/bin/env python3
"""Código-fonte de uma ISO: um SRPM para cada pacote que foi nela. Publique o resultado junto com a ISO.

  fontes.py saida/Sidera-45-Andromeda.fontes.txt                 escreve a lista com os links (.fontes.md)
  fontes.py <arquivo> --conferir                                 testa se cada link existe
  fontes.py <arquivo> --baixar PASTA [--sem-link]                baixa todos os SRPMs (vários GB); --sem-link: só os que não têm link

O .fontes.txt sai da geração da ISO (ferramentas/iso.sh): uma linha "pacote|srpm|fornecedor" por pacote instalado.
Os links do Fedora apontam para o Koji, que guarda cada versão; os outros são procurados pelo dnf no repositório de origem.
O dnf deste PC precisa do Terra. Sem o código-fonte lá, e só se a licença não o exigir (fontes de letra OFL), anote em SEM_FONTE."""
import subprocess
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KOJI = "https://kojipkgs.fedoraproject.org/packages"
NOSSO = {"sidera": "https://github.com/sideralinux/sidera", "constelacao": "https://github.com/sideralinux/sidera/tree/main/constelacao",
         "sidera-musica": "https://github.com/sideralinux/sidera-music"}

SEM_FONTE = {"nerd-fonts": "fonte de letras, licença OFL 1.1; original em https://github.com/ryanoasis/nerd-fonts"}


def nome(srpm: str) -> str:
    return srpm.removesuffix(".src.rpm").rsplit("-", 2)[0]


def link(srpm: str, quem: str) -> str:
    n, v, r = srpm.removesuffix(".src.rpm").rsplit("-", 2)
    if n.startswith(("sidera", "constelacao")):
        return NOSSO.get(n, NOSSO["sidera"])
    return f"{KOJI}/{n}/{v}/{r}/src/{srpm}" if "fedora" in quem.lower() else ""


def existe(u: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=20) as r:
            return r.status == 200
    except (urllib.error.URLError, TimeoutError):
        return False


def ler(arq: Path) -> dict[str, tuple[str, list[str]]]:
    d: dict[str, tuple[str, list[str]]] = {}
    for l in arq.read_text().splitlines():
        p, s, q = l.split("|", 2)
        if s and s != "(none)":
            d.setdefault(s, (q, []))[1].append(p)
    return d


def principal(a: list[str]) -> int:
    if not a or a[0].startswith("-"):
        print(__doc__); return 2
    arq = Path(a[0]); d = ler(arq); links = {s: link(s, q) for s, (q, _) in d.items()}
    if "--conferir" in a:
        com = [s for s in links if links[s]]
        with ThreadPoolExecutor(6) as ex:
            ruins = [s for s, ok in zip(com, ex.map(lambda s: existe(links[s]), com)) if not ok]
        print(f"{len(com) - len(ruins)} de {len(com)} links existem", *ruins, sep="\n  "); return bool(ruins)
    if "--baixar" in a:
        pasta = Path(a[a.index("--baixar") + 1]); pasta.mkdir(parents=True, exist_ok=True); falta = []
        for s, u in links.items():
            if (pasta / s).is_file() or u.startswith("https://github.com/") or nome(s) in SEM_FONTE or (u and "--sem-link" in a):
                continue
            cmd = ["curl", "-fsSL", "--retry", "3", "-o", str(pasta / (s + ".parte")), u] if u else \
                  ["dnf", "-q", "download", "--source", "--enablerepo=terra-source", "--destdir", str(pasta), s.removesuffix(".src.rpm")]
            if subprocess.run(cmd).returncode: falta.append(s)
            elif u: (pasta / (s + ".parte")).rename(pasta / s)
            for f in pasta.glob(f"{nome(s)}-[0-9]*:*.src.rpm"):      # o dnf põe a época no nome do arquivo
                f.rename(pasta / s)
        print("completo" if not falta else "FALTAM (não publique a ISO sem eles):", *falta, sep="\n  "); return bool(falta)
    alvo = arq.with_suffix(".md")
    alvo.write_text("\n".join([f"# Código-fonte de {arq.name.removesuffix('.fontes.txt')}", "",
        "Cada programa segue a própria licença. Este é o código-fonte correspondente aos pacotes desta ISO.", "",
        "| Código-fonte | Pacotes |", "|---|---|",
        *(f"| {f'[{s}]({links[s]})' if links[s] else s + (f' ({SEM_FONTE[nome(s)]})' if nome(s) in SEM_FONTE else ' (arquivo publicado junto)')} | {', '.join(sorted(p))} |" for s, (_, p) in sorted(d.items())), ""]))
    print(len(d), "códigos-fonte em", alvo); return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
