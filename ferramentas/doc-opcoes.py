#!/usr/bin/env python3
"""Escreve docs/opcoes.md a partir de sc.AJUSTES, para a lista nunca ficar diferente do app. Uso: doc-opcoes.py [--ver]"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "bin"))
sys.dont_write_bytecode = True
import sidera_comum as sc  # noqa: E402


def num(tipo, v):
    return f"{v * 100:.0f}%" if tipo == "pct" else f"{v:g}".replace(".", ",")


def valores(i):
    ident, _, tipo, lo, hi, *_ = i
    if ident == "familia_kitty":
        return "fontes monoespaçadas instaladas"
    return {"bool": "liga ou desliga", "texto": "texto"}.get(tipo) or (", ".join(n for _, n in lo) if tipo == "escolha" else f"{num(tipo, lo)} a {num(tipo, hi)}")


def padrao(i):
    ident, _, tipo, lo, *_ = i
    if ident not in sc.PADRAO:
        return "do aparelho"
    v = sc.PADRAO[ident]
    return ("ligado" if v else "desligado") if tipo == "bool" else dict(lo).get(v, str(v)) if tipo == "escolha" else num(tipo, v)


def texto():
    n = sum(len(g["itens"]) for g in sc.AJUSTES.values())
    r = ["# Todas as opções do Sidera", "", f"São {n} opções em {len(sc.AJUSTES)} grupos. Lista gerada por `ferramentas/doc-opcoes.py`: não edite à mão.", "",
         "O sinal + marca o que fica em **Mais opções** no app. No terminal (`sidera`) aparece tudo.", ""]
    for g in sc.AJUSTES.values():
        r += [f"## {g['titulo']}", "", g["dica"], "", "| | Opção | Valores | Padrão | O que faz |", "|---|---|---|---|---|"]
        r += ["| " + " | ".join(x.replace("|", "/") for x in ("+" if i[0] in sc.MAIS else "", i[1], valores(i), padrao(i), sc.explicacao(i[0]))) + " |" for i in g["itens"]] + [""]
    return "\n".join(r)


arq = RAIZ / "docs/opcoes.md"
if "--ver" in sys.argv:
    sys.exit(0 if arq.is_file() and arq.read_text() == texto() else "docs/opcoes.md está diferente do app: rode ferramentas/doc-opcoes.py")
arq.write_text(texto())
