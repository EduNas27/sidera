#!/usr/bin/env python3
"""Manual do Sidera Música TUI em PDF, no visual dos outros manuais.

Uso: ferramentas/guia-pdf/musica-tui.py [pasta do sidera-musica] [saida.pdf]
Padrão: ~/Projetos/sidera-musica → "<pasta>/docs/Sidera Música — Manual da versão de terminal.pdf".
O texto e as capturas vêm de docs/manual-sidera-musica-tui.md daquele repositório. PAGINAS diz quais
seções dividem cada página (altura fixa): depois de mudar o texto, `pdftoppm -r 60` e olhar o rodapé.
O CSS, as estrelas e o logo vêm do manual.py. Um PDF de cada vez (limite do imprimir.py).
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
MUSICA = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.home() / "Projetos/sidera-musica"
FONTE = MUSICA / "docs/manual-sidera-musica-tui.md"
GITHUB = "https://github.com/sideralinux/sidera-music/blob/main/docs/"
CODIGO, VERSAO, DATA = "SID-MUS-001", "1.0", "26/12/2026"

_fonte = (AQUI / "manual.py").read_text()
_ns = {"M": M, "random": random}
exec(_fonte[_fonte.index("# ---------------------------------------------------------------- estilo"):
            _fonte.index("def topo(")], _ns)
CSS, estrelas, SIMB = _ns["CSS"], _ns["estrelas"], _ns["SIMB"]
CSS += """
h2 { font-size: 15pt; font-weight: 700; color: #0A0E1A; margin: 7mm 0 2.5mm; line-height: 1.15; }
h2:first-of-type { font-size: 21pt; margin-top: 0; margin-bottom: 4mm; }
p img { display: block; margin: 1mm auto 2mm; max-width: 100%; max-height: 60mm; border-radius: 5px; }
.lado { display: flex; gap: 5mm; align-items: center; justify-content: center; margin: 2mm 0 3mm; }
.lado img { max-height: 66mm; max-width: 115mm; border-radius: 5px; }
.capa .tela { width: 158mm; margin-top: 9mm; border-radius: 8px; border: 1px solid #2A3550; }
.pagina.capa:not(.contra) .logo { width: 30mm; }
"""

texto = FONTE.read_text()
titulo_md = re.match(r"# (.+)", texto).group(1)
versao_app = titulo_md.rsplit(" ", 1)[1]
secoes = {int(m.group(1)): m.group(0) for m in re.finditer(r"^## (\d+)\. .*?(?=^## |\Z)", texto, flags=re.M | re.S)}
layouts = re.split(r"(?=^### Letra)", secoes[5], flags=re.M)
if len(layouts) != 2:
    sys.exit("A seção 5 mudou: confira a divisão dos layouts.")
PAGINAS = [secoes[1] + secoes[2], secoes[3] + secoes[4], layouts[0], layouts[1], secoes[6] + secoes[7],
           secoes[8] + secoes[9], secoes[10] + secoes[11] + secoes[12], secoes[13]]
if len(secoes) != 13:
    sys.exit(f"O manual tem {len(secoes)} seções: atualize PAGINAS.")


def preparar(t):
    t = re.sub(r'<p align="center"><img src="([^"]+)"[^>]*></p>\n<p align="center"><img src="([^"]+)"[^>]*></p>',
               r'<div class="lado"><img src="\1"><img src="\2"></div>', t)
    t = re.sub(r"\.\./assets/", (MUSICA / "assets").as_uri() + "/", t)
    return re.sub(r"\]\((?!https?:|file:|#)([^)]+)\)", rf"]({GITHUB}\1)", t)       # link relativo não abre no PDF


md = MarkdownIt("commonmark").enable("table")
md.validateLink = lambda url: True          # o padrão recusa file:// e as capturas sairiam como texto
edunasc = (M / "EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg").as_uri()
TITULO = "Sidera Música no terminal"
total = len(PAGINAS) + 2
nomes = {n: re.match(r"## \d+\. (.+)", s).group(1) for n, s in secoes.items()}
onde = {n: 3 + next(i for i, p in enumerate(PAGINAS) if f"## {n}. " in p) for n in secoes}


def pagina(n, corpo):
    return (f'<section class="pagina"><div class="topo"><img src="{SIMB}"><span>{TITULO.upper()}</span></div>{corpo}'
            f'<div class="rodape"><span>{CODIGO} · v{VERSAO} · {DATA}</span><span>{n:02d} / {total:02d}</span></div></section>')


partes = [f"""<section class="pagina escura capa">{estrelas(31)}<div class="centro">
<img class="logo" src="{(MUSICA / 'assets/branding/sidera-musica-icone.png').as_uri()}">
<div class="eyebrow">MANUAL DA VERSÃO {versao_app}</div><h1>{TITULO}</h1>
<div class="sub">Tocar, organizar e ouvir as suas músicas sem sair do terminal, passo a passo.</div>
<img class="tela" src="{(MUSICA / 'assets/capturas/tui-layout-centralizado.png').as_uri()}">
<div class="meta"><span>CÓDIGO <b>{CODIGO}</b></span><span>VERSÃO <b>{VERSAO}</b></span><span>DATA <b>{DATA}</b></span></div>
</div><div class="produto"><img src="{edunasc}"></div></section>""",
          pagina(2, '<div class="rotulo">SUMÁRIO</div><h1 class="titulo">Neste manual</h1><div class="toc">' + "".join(
              f'<div class="lin"><span class="n">{n:02d}</span><span class="t">{t}</span><span class="p">{onde[n]:02d}</span></div>'
              for n, t in nomes.items()) + "</div>" + md.render(
              f"\n\nA lista completa de teclas e os detalhes técnicos estão no [guia no GitHub]({GITHUB}sidera-musica-tui.md)."))]
partes += [pagina(n, md.render(preparar(p))) for n, p in enumerate(PAGINAS, start=3)]
html = (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Sidera Música — Manual da versão de terminal</title>'
        f'<style>{CSS}</style></head><body>{"".join(partes)}</body></html>')

saida = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else MUSICA / "docs/Sidera Música — Manual da versão de terminal.pdf"
with tempfile.TemporaryDirectory(prefix="sidera-pdf-") as tmp:
    arq = Path(tmp) / "musica-tui.html"
    arq.write_text(html)
    amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")
    r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida)], env=amb)
sys.exit(r.returncode)
