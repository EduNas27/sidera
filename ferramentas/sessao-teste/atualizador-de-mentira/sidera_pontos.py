"""Faz o papel dos pontos de restauração para as provas: guarda tudo em pontos.json. O arquivo "ponto-falha" força um erro; "sem-ponto" diz por que não dá."""
import json
import os
import time
from pathlib import Path

P = Path(os.environ["SIDERA_ATUALIZADOR_PROVA"])


class Erro(Exception):
    def __init__(self, codigo, detalhe=""):
        super().__init__(codigo)
        self.codigo, self.detalhe = codigo, detalhe


def _le(n, vazio):
    return json.loads((P / n).read_text()) if (P / n).exists() else vazio


def motivo():
    return (P / "sem-ponto").read_text().strip() if (P / "sem-ponto").exists() else ""


def volta():
    return _le("volta.json", None)


def listar():
    return _le("pontos.json", [])


def criar(porque):
    if (P / "ponto-falha").exists():
        raise Erro("ponto")
    with (P / "pedidos.log").open("a") as f:
        f.write(f"PONTO {porque}\n")
    d = {"id": str(time.time_ns()), "quando": time.time(), "porque": porque, "kernel": "7.3.11-300.fc45.x86_64", "fedora": 45}
    (P / "pontos.json").write_text(json.dumps([d, *listar()][:5]))
    return d["id"]


def voltar(ident):
    p = next((x for x in listar() if x["id"] == ident), None)
    if not p:
        raise Erro("ponto_sumiu")
    (P / "volta.json").write_text(json.dumps({"ponto": p, "antes": "x"}))


def desistir():
    (P / "volta.json").unlink()


def apagar(ident):
    (P / "pontos.json").write_text(json.dumps([x for x in listar() if x["id"] != ident]))
