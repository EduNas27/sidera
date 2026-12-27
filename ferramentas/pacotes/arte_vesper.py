#!/usr/bin/env python3
"""Atualiza papeis/arte quando a arte da Vésper muda: copia só o que os Papéis da Vésper usam.

Uso: arte_vesper.py <assets da Vésper> <destino>
"""
import json
import shutil
import sys
from pathlib import Path

origem, destino = map(Path, sys.argv[1:])
cat = json.loads((origem / "camadas/catalogo.json").read_text())


def imagens(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from imagens(v)
    elif isinstance(x, list):
        for v in x:
            yield from imagens(v)
    elif isinstance(x, str) and x.endswith(".webp"):
        yield x


usa = {f"camadas/{x}" for x in imagens(cat)} | {f"camadas/rostos/{c}__piscando.webp" for c in cat["rostos"]}
usa |= {str(p.relative_to(origem)) for p in (origem / "personagem/chibi").glob("*.webp")}
usa = {x for x in usa if (origem / x).is_file()} | {"camadas/catalogo.json"}
for x in sorted(usa):
    (destino / x).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(origem / x, destino / x)
    (destino / x).chmod(0o644)
print(f"{len(usa)} arquivos, {sum((destino / x).stat().st_size for x in usa) / 1e6:.1f} MB")
