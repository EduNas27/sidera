#!/usr/bin/env python3
"""Desenha todas as telas do terminal em cada língua e lista o que ainda sai em português."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
tmp = tempfile.mkdtemp(prefix="constelacao-lingua.")
os.environ.update(XDG_CONFIG_HOME=tmp + "/cfg", XDG_STATE_HOME=tmp + "/est")
from constelacao import historico as hi, lingua, nucleo as n  # noqa: E402

faltam, dics = {}, {c: json.loads((RAIZ / f"constelacao/idiomas/{c}.json").read_text()) for c, _ in lingua.linguas() if c != "pt"}
for c, d in dics.items():
    for k, v in d.items():
        a, b = (sorted(set(re.findall(r"\{\d\}", x))) for x in (k, v))
        assert a == b, (c, k, v)
    assert d.keys() == next(iter(dics.values())).keys(), f"{c}: dicionários com chaves diferentes"
    lingua.usar(c)
    for k, v in d.items():
        if "{" not in k and "§" not in k and not k.startswith("_") and lingua.tr(v) != v:
            print(f"{c}: traduz duas vezes: {k!r} → {v!r} → {lingua.tr(v)!r}")
            faltam.setdefault(c, set()).add(k)
    for nome, linhas in n.hardware(n.Leitor().ler(), hi.Historico().picos_hoje()):
        for s in (nome, *(x for par in linhas for x in par)):
            t = lingua.tr(s)
            if re.search(r"[ãõ]|ção|\b(não|uso|livres|ligado|desligado|nenhum|sem|com|sinal)\b", t) and not (c in ("es", "it") and re.search(r"\buso\b", t)):
                faltam.setdefault(c, set()).add(s)
for c, f in faltam.items():
    print(c, sorted(f))
print("línguas certas" if not faltam else "há textos por acertar")
sys.exit(bool(faltam))
