#!/usr/bin/env python3
"""Guia "Vésper no terminal" em PDF, no visual dos outros manuais.

Uso: ferramentas/guia-pdf/vesper-fetch.py [saida.pdf]
Sem argumento, grava em "<repositório>/docs/Sidera — Vésper no terminal.pdf".
O texto vem de docs/vesper-fetch.md: cada "## " vira uma página. O CSS, as estrelas e o logo vêm do
manual.py. Páginas de altura fixa: depois de mudar o texto, `pdftoppm -r 60` e olhar o rodapé.
"""
import os
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

AQUI = Path(__file__).resolve().parent
R = AQUI.parents[1]
M = R / "assets/marca"
PR = R / "docs/prints"
TITULO = "Vésper no terminal"
CODIGO, VERSAO, DATA = "SID-VSP-001", "1.2", "26/12/2026"

_fonte = (AQUI / "manual.py").read_text()
_ns = {"M": M, "random": random}
exec(_fonte[_fonte.index("# ---------------------------------------------------------------- estilo"):
            _fonte.index("def topo(")], _ns)
CSS, estrelas, SIMB = _ns["CSS"], _ns["estrelas"], _ns["SIMB"]
CSS += """
.capa .arte { width: 92mm; margin-top: 8mm; }
.capa .logo { width: 84mm; }
.capa .eyebrow { margin-top: 7mm; }
"""

md = MarkdownIt("commonmark").enable("table")
secoes = re.split(r"^## ", (R / "docs/vesper-fetch.md").read_text(), flags=re.M)[1:]
total = len(secoes) + 1
edunasc = (M / "EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg").as_uri()

partes = [f"""<section class="pagina escura capa">{estrelas(23)}<div class="centro">
<img class="logo" src="{(M / 'Sidera/Logo-completo/sidera-logo-completo-fundo-escuro.svg').as_uri()}">
<img class="arte" src="{(PR / '2026-12-26-vesper-fetch-azul.png').as_uri()}">
<div class="eyebrow">GUIA DO VESPER-FETCH</div><h1>{TITULO}</h1>
<div class="sub">Como ativar, desativar e mudar a Vésper ao abrir o terminal e no Ctrl+L.</div>
<div class="meta"><span>CÓDIGO <b>{CODIGO}</b></span><span>VERSÃO <b>{VERSAO}</b></span><span>DATA <b>{DATA}</b></span></div>
</div><div class="produto"><img src="{edunasc}"></div></section>"""]
for n, s in enumerate(secoes, start=2):
    titulo, corpo = s.split("\n", 1)
    corpo = re.sub(r"^\[[^\]]+\]\(prints/[^)]+\)\.\n", "", corpo, flags=re.M)      # link relativo não abre no PDF
    partes.append(f"""<section class="pagina"><div class="topo"><img src="{SIMB}"><span>{TITULO.upper()}</span></div>
<div class="rotulo">{n - 1:02d}</div><h1 class="titulo">{titulo}</h1>{md.render(corpo)}
<div class="rodape"><span>{CODIGO} · v{VERSAO} · {DATA}</span><span>{n:02d} / {total:02d}</span></div></section>""")
html = (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Sidera — {TITULO}</title>'
        f'<style>{CSS}</style></head><body>{"".join(partes)}</body></html>')

saida = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "docs" / f"Sidera — {TITULO}.pdf"
with tempfile.TemporaryDirectory(prefix="sidera-pdf-") as tmp:
    arq = Path(tmp) / "vesper-fetch.html"
    arq.write_text(html)
    amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")   # nome da impressora do GTK é traduzido
    r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida)], env=amb)
sys.exit(r.returncode)
