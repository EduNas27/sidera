#!/usr/bin/env python3
"""Junta os textos de licença das bibliotecas que vão dentro do Sidera Música.
Uso: licencas.py npm|rust <pasta do projeto> <arquivo de saída>.  Falha se alguma não disser a licença nem trouxer o texto dela."""
import json
import subprocess
import sys
from pathlib import Path

tipo, pasta, saida = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
itens, sem = [], []
if tipo == "npm":
    trava = json.loads((pasta / "package-lock.json").read_text())["packages"]
    for k, v in sorted(trava.items()):
        if not k or v.get("dev") or v.get("optional"):
            continue
        d = pasta / k
        pj = json.loads((d / "package.json").read_text())
        lic = pj.get("license") or pj.get("licenses") or v.get("license")
        lic = lic if isinstance(lic, str) else json.dumps(lic) if lic else ""
        itens.append((f"{pj['name']} {pj['version']}", lic, d))
else:
    meta = json.loads(subprocess.run(["cargo", "metadata", "--offline", "--locked", "--format-version", "1", "--filter-platform",
                                      "x86_64-unknown-linux-gnu"], cwd=pasta, capture_output=True, text=True, check=True).stdout)
    for p in sorted(meta["packages"], key=lambda p: p["name"]):
        if p["source"]:
            itens.append((f"{p['name']} {p['version']}", p["license"] or (f"ver {p['license_file']}" if p["license_file"] else ""), Path(p["manifest_path"]).parent))
with saida.open("w") as f:
    for nome, lic, d in itens:
        textos = sorted(x for x in d.iterdir() if x.is_file() and x.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE", "UNLICENSE")))
        if not lic and not textos:
            sem.append(nome)
        f.write(f"{'=' * 78}\n{nome}\nLicença: {lic or 'a do texto abaixo'}\n")
        for t in textos:
            f.write(f"\n--- {t.name}\n{t.read_text(errors='replace').strip()}\n")
        f.write("\n")
print(f"{tipo}: {len(itens)} bibliotecas")
if sem:
    sys.exit("sem licença declarada: " + ", ".join(sem))
