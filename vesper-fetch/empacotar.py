#!/usr/bin/env python3
"""Junta tudo em um arquivo só. Uso: empacotar.py [saida.pyz]   (padrão: build/vesper-fetch.pyz)

Datas fixas: o mesmo código gera sempre o mesmo sha256.
"""
import hashlib
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
saida = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "build/vesper-fetch.pyz"
arquivos = [AQUI / "__main__.py", *sorted((AQUI / "hd").rglob("*.png")), *sorted((AQUI / "ascii").rglob("*.xz"))]
if len(arquivos) != 1 + 2 * 2 * 60 + 18:
    sys.exit(f"faltam quadros: achei {len(arquivos) - 1}. Gere os do ASCII com: kitty +launch gerar_quadros.py")
saida.parent.mkdir(parents=True, exist_ok=True)
with open(saida, "wb") as f:
    f.write(b"#!/usr/bin/env python3\n")
    with zipfile.ZipFile(f, "w") as z:
        for a in arquivos:
            i = zipfile.ZipInfo(str(a.relative_to(AQUI)), (2026, 1, 1, 0, 0, 0))
            i.external_attr = 0o644 << 16
            z.writestr(i, a.read_bytes(), zipfile.ZIP_DEFLATED if a.suffix == ".py" else zipfile.ZIP_STORED)
saida.chmod(0o755)
print(f"{saida}\n{saida.stat().st_size} bytes\nsha256 {hashlib.sha256(saida.read_bytes()).hexdigest()}")
