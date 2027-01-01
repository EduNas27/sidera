#!/usr/bin/env python3
"""Mostra o que falta traduzir nos programas do Sidera e prepara uma língua nova.

  idiomas.py                 quanto falta em cada língua, por programa
  idiomas.py falta en        lista o que falta no inglês, em JSON, pronto para preencher
  idiomas.py nova fr Français   cria bin/idiomas/fr.json vazio (só com o nome)
  idiomas.py juntar en arq.json acrescenta ao inglês o que foi preenchido no arq.json
  idiomas.py conferir        erro se um dicionário tiver marcação, {0} ou texto vazio fora do lugar

O que varia num texto (f"Apagar {nome}?") aparece como {0}, {1}…, na ordem. A lista sai do código e pode
trazer algum texto interno que nunca vai à tela: esses podem ficar sem tradução.
"""
import ast
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BIN, DIC = RAIZ / "bin", RAIZ / "bin" / "idiomas"
sys.path.insert(0, str(BIN))
import sidera_lingua as sl  # noqa: E402

PALAVRA = re.compile(r"\b(de|do|da|dos|das|o|a|os|as|em|no|na|para|com|sem|não|um|uma|que|por|ao)\b")
CODIGO = re.compile(r"[/$={}<>\\]|::|^\W*[a-z0-9_.-]+\W*$|^[A-Z0-9_]+$|^\s*(@define|\.|#)|\bspawn\b")


def textos(arq: Path) -> set[str]:
    arvore, fora = ast.parse(arq.read_text(encoding="utf-8")), set()
    for n in ast.walk(arvore):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.body \
                and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant):
            fora.add(id(n.body[0].value))                 # docstring
        if isinstance(n, (ast.Call,)) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id == "re":
            fora.update(id(x) for a in n.args for x in ast.walk(a))      # expressão regular
    achados = set()
    for n in ast.walk(arvore):
        if isinstance(n, ast.JoinedStr):
            s, i = "", 0
            for v in n.values:
                if isinstance(v, ast.Constant):
                    s += str(v.value)
                    fora.add(id(v))
                else:
                    s += "{%d}" % i
                    i += 1
            if i < 10 and re.search(r"[^\W\d_]{2}", re.sub(r"\{\d\}", "", s)):
                achados.add(s)
    for n in ast.walk(arvore):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in fora:
            achados.add(n.value)
    return {s.strip() for s in achados if visivel(s.strip())}


def visivel(s: str) -> bool:
    limpo = re.sub(r"\{\d\}|</?\w+>", "", s)
    if len(limpo) > 1500 or not re.search(r"[^\W\d_]{2}", limpo) or "\n\n\n" in s:
        return False
    if CODIGO.search(limpo) and not (" " in limpo and PALAVRA.search(limpo) and not re.search(r"[={};]\s*$|\{\n|^#!", limpo, re.M)):
        return False
    return bool(re.search(r"[à-úÀ-Ú]", limpo) or re.match(r"[A-ZÀ-Ú][a-zà-ú]", limpo) or PALAVRA.search(limpo))


def programas() -> list[Path]:
    return [p for p in sorted(BIN.iterdir()) if p.is_file() and p.name != "sidera_lingua.py"
            and p.read_bytes()[:400].split(b"\n")[0:1] and (p.suffix == ".py" or b"python" in p.read_bytes()[:40])]


def falta(cod: str) -> dict[str, list[str]]:
    sl.usar(cod)
    return {p.name: sorted(s for s in textos(p) if sl._achar(s) is None) for p in programas()}


def marcas(s: str) -> tuple:
    return tuple(sorted(x for x in re.findall(r"</?(?:a|b|i|tt)\b(?: href=\"[^\"]*\")?|\{\w+\}", s)))


def principal(a: list[str]) -> int:
    cods = [c for c, _ in sl.linguas() if c != sl.PADRAO]
    if not a:
        for c in cods:
            f = falta(c)
            tot = {p.name: len(textos(p)) for p in programas()}
            print(f"\n{dict(sl.linguas())[c]} ({c}): {len(json.loads((DIC / f'{c}.json').read_text()))} textos no dicionário")
            for nome, l in f.items():
                if tot[nome]:
                    print(f"  {nome:28}{tot[nome] - len(l):5} de {tot[nome]:5} traduzidos")
        return 0
    if a[0] == "falta" and len(a) == 2 and a[1] in cods:
        print(json.dumps(dict.fromkeys(sorted({s for l in falta(a[1]).values() for s in l}), ""), ensure_ascii=False, indent=1))
        return 0
    if a[0] == "nova" and len(a) == 3 and re.fullmatch(r"[a-z]{2,3}", a[1]) and a[1] != sl.PADRAO:
        alvo = DIC / f"{a[1]}.json"
        if alvo.exists():
            print("já existe:", alvo)
            return 1
        gravar(alvo, {"_nome": a[2]})
        print("criei", alvo)
        return 0
    if a[0] == "juntar" and len(a) == 3 and a[1] in cods:
        alvo = DIC / f"{a[1]}.json"
        d = json.loads(alvo.read_text(encoding="utf-8"))
        novos = {k: v for k, v in json.loads(Path(a[2]).read_text(encoding="utf-8")).items() if v}
        gravar(alvo, {**d, **novos})
        print(len(novos), "textos em", alvo)
        return 0
    if a == ["conferir"]:
        ruins = []
        for c in cods:
            d = json.loads((DIC / f"{c}.json").read_text(encoding="utf-8"))
            ruins += [f"{c}: {k[:70]!r}" for k, v in d.items() if k != "_nome" and (not isinstance(v, str) or not v or marcas(k) != marcas(v))]
            sl.usar(c)
            ruins += [f"{c}, traduzido duas vezes: {k!r} → {v!r} → {sl.tr(v)!r}" for k, v in d.items()
                      if k[0] != "_" and not re.search(r"§|\{\d\}", k) and sl.tr(v) != v]
        print("\n".join(ruins) or "dicionários certos")
        return bool(ruins)
    print(__doc__)
    return 2


def gravar(alvo: Path, d: dict) -> None:
    alvo.parent.mkdir(exist_ok=True)
    alvo.write_text(json.dumps(d, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
