#!/usr/bin/env python3
"""Gera THIRD_PARTY_NOTICES.md: o que vai dentro do Sidera e os programas que ele instala, com licença e link.
Uso: ferramentas/licencas.py   (num Fedora com os pacotes instalados: a licença vem do próprio RPM)"""
import subprocess
from pathlib import Path

R = Path(__file__).resolve().parent.parent
FORA = {"terra": "Terra", "rpm fusion": "RPM Fusion"}
deps = {"kitty", "mpvpaper", "flatpak"}
for l in (R / "pacotes.conf").read_text().splitlines():
    if l.strip() and l[0] != "#":
        deps |= set(l.split()[1].split(",")) - {"-"}
linhas, faltam = [], []
for p in sorted(deps):
    r = subprocess.run(["rpm", "-q", "--qf", "%{name}|%{license}|%{url}|%{vendor}\n", "--whatprovides", p], capture_output=True, text=True).stdout.split("\n")[0]
    if r.count("|") < 3:
        faltam.append(p); continue
    n, lic, url, quem = r.split("|")
    lic = lic if len(lic) <= 110 else "várias: `rpm -q --qf '%{license}' " + n + "`"
    linhas.append(f"| [{n}]({url}) | {lic} | {FORA.get(quem.lower(), 'Fedora Linux')} |")
ofl = {n: (R / f"assets/marca/Fontes/{n}/OFL.txt").read_text().strip() for n in ("Outfit", "JetBrains-Mono")}
(R / "THIRD_PARTY_NOTICES.md").write_text("\n".join([
    "# Projetos de terceiros", "",
    "O código do Sidera é MIT. A arte da Vésper e a marca ficam fora dela: veja `LICENCA-ARTE`. Gerado por `ferramentas/licencas.py`.", "",
    "## Dentro do Sidera", "",
    "| Projeto | Autor | Licença |", "|---|---|---|",
    "| [Outfit](https://github.com/Outfitio/Outfit-Fonts) | The Outfit Project Authors | OFL-1.1 |",
    "| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) | The JetBrains Mono Project Authors | OFL-1.1 |", "",
    "## Instalados junto, de outros repositórios", "",
    "Estes programas não estão neste repositório. Cada um vem do próprio pacote, com a licença e o código-fonte de quem o distribui.", "",
    "| Projeto | Licença | Origem |", "|---|---|---|", *linhas, "",
    *(["Sem conferência neste computador: " + ", ".join(f"`{x}`" for x in faltam) + ".", ""] if faltam else []),
    "## Marcas", "",
    "Fedora and Fedora Remix are trademarks or registered trademarks of Red Hat, Inc., or its subsidiaries in the United States and other countries.",
    "As outras marcas pertencem aos seus donos e aparecem só para identificar cada produto.", "",
    "## Textos das licenças", "", *(x for n, t in ofl.items() for x in (f"### {n}", "", "```text", t, "```", ""))]))
print(len(linhas), "programas; sem conferência:", faltam)
