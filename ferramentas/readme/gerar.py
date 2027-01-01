#!/usr/bin/env python3
"""Gera as imagens do README (assets/readme/): banner, divisória e paleta, a partir dos logos da marca.

Uso: ferramentas/readme/gerar.py   (sobrescreve assets/readme/*.svg)
Só SVG com caminhos (o GitHub não carrega fontes nem imagens externas dentro de SVG).
"""
import random
import re
from pathlib import Path

R = Path(__file__).resolve().parents[2]
M = R / "assets/marca"
OUT = R / "assets/readme"
OUT.mkdir(parents=True, exist_ok=True)


def aninhar(arq, pref, x, y, w, sem_fundo=True):
    """Coloca o SVG de um logo dentro de outro, com ids prefixados (evita colisão)."""
    s = Path(arq).read_text()
    vb = re.search(r'viewBox="([^"]+)"', s).group(1)
    corpo = s[s.index(">") + 1: s.rindex("</svg>")]
    if sem_fundo:   # o primeiro <rect> do logo é o cartão de fundo
        corpo = re.sub(r'<rect [^>]*fill="url\(#[^)]+\)"/>', "", corpo, count=1)
    ids = set(re.findall(r'id="([^"]+)"', corpo))
    for i in ids:
        corpo = corpo.replace(f'id="{i}"', f'id="{pref}{i}"').replace(f"url(#{i})", f"url(#{pref}{i})")
    _, _, vw, vh = map(float, vb.split())
    return f'<svg x="{x}" y="{y}" width="{w}" height="{w * vh / vw:.1f}" viewBox="{vb}">{corpo}</svg>'


def estrelas(semente, w, h, n):
    rnd = random.Random(semente)
    return "".join(
        f'<circle cx="{rnd.uniform(0, w):.0f}" cy="{rnd.uniform(0, h):.0f}" r="{rnd.choice([0.6, 0.9, 1.2, 1.6])}" '
        f'fill="#DCE6FF" opacity="{rnd.uniform(0.2, 0.85):.2f}"/>' for _ in range(n))


W, H = 1280, 420
banner = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<defs>
<radialGradient id="ceu" cx="0.5" cy="0.35" r="0.85"><stop offset="0" stop-color="#1b2a66"/><stop offset="0.45" stop-color="#0f1736"/><stop offset="1" stop-color="#0A0E1A"/></radialGradient>
<linearGradient id="linha" x1="0" x2="1"><stop offset="0" stop-color="#4F8CFF" stop-opacity="0"/><stop offset="0.5" stop-color="#8FB8FF"/><stop offset="1" stop-color="#6C7CFF" stop-opacity="0"/></linearGradient>
</defs>
<rect width="{W}" height="{H}" rx="24" fill="url(#ceu)"/>
{estrelas(7, W, H, 170)}
{aninhar(M / "Sidera/Logo-completo/sidera-logo-completo-fundo-escuro.svg", "s_", 290, 40, 700)}
<rect x="440" y="338" width="400" height="1.5" fill="url(#linha)"/>
{aninhar(M / "EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg", "e_", 560, 348, 160)}
</svg>'''
(OUT / "banner.svg").write_text(banner)

div = '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 24" width="1280" height="24">
<defs><linearGradient id="g" x1="0" x2="1"><stop offset="0" stop-color="#4F8CFF" stop-opacity="0"/><stop offset="0.5" stop-color="#8FB8FF"/><stop offset="1" stop-color="#6C7CFF" stop-opacity="0"/></linearGradient></defs>
<rect x="0" y="11" width="1280" height="2" fill="url(#g)"/>
<path d="M640 2 Q642 10 650 12 Q642 14 640 22 Q638 14 630 12 Q638 10 640 2Z" fill="#8FB8FF"/>
</svg>'''
(OUT / "divisoria.svg").write_text(div)

cores = [("Noite", "#0A0E1A"), ("Superfície", "#121829"), ("Azul Sidera", "#4F8CFF"), ("Azul estrela", "#8FB8FF"),
         ("Índigo", "#6C7CFF"), ("Névoa", "#DCE6FF"), ("Contorno", "#2A3550"), ("Rosa", "#E46A9A")]
cw = 150
pal = "".join(f'<rect x="{i * (cw + 10)}" y="0" width="{cw}" height="64" rx="10" fill="{c}" stroke="#2A3550"/>'
              for i, (_, c) in enumerate(cores))
(OUT / "paleta.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {len(cores) * (cw + 10) - 10} 64" '
    f'width="{len(cores) * (cw + 10) - 10}" height="64">{pal}</svg>')
print("ok:", ", ".join(p.name for p in sorted(OUT.glob("*.svg"))))
