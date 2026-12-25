#!/usr/bin/env python3
"""Papéis de parede das outras roupas da Vésper sobre cenários prontos (2560x1440).

Uso: cenarios.py REPO_DA_VESPER PASTA_DOS_FUNDOS SAIDA
O sprite (1024x1536) nunca é ampliado: canto superior esquerdo em x 1420, y 66, com um brilho suave em volta.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image

import gerar

# nome final: (cenário, roupa, opções da Vésper, estado, cor do brilho)
CENARIOS = {
    "natal-01-noite-de-natal": ("natal", "natal", {}, "carinhosa", "#ffe2a0"),
    "roupa-01-sueter": ("sueter-outono", "sueter", {}, "feliz", "#ffc48a"),
    "roupa-02-moletom": ("moletom-quarto", "moletom_caneca", {}, "carinhosa", "#ffcf8f"),
    "roupa-03-formal": ("formal-cidade", "formal", {}, "carinhosa", "#8FB8FF"),
    "roupa-04-pijama": ("pijama-nuvens", "pijama", {}, "sonolenta", "#b9c8ff"),
    "roupa-05-perolas": ("perolas-gala", "perolas", {"oculos": "sempre"}, "carinhosa", "#ffe9bd"),
    "roupa-06-nerd": ("nerd-biblioteca", "nerd", {}, "carinhosa", "#ffcf8f"),
    "roupa-07-cabelo-curto": ("cabelo-curto-por-do-sol", "vestido", {"cabelo": "curto"}, "carinhosa", "#ffb3c8"),
    "roupa-08-ano-novo": ("ano-novo-fogos", "ano_novo", {}, "feliz", "#ffe2a0"),
    "roupa-09-festa-junina": ("festa-junina", "festa_junina", {}, "feliz", "#ffb870"),
    "roupa-10-aniversario": ("aniversario", "aniversario", {}, "carinhosa", "#ffc3e4"),
}


def fazer(nome):
    import gi
    gi.require_version("Gdk", "4.0")
    sys.path.insert(0, str(gerar.VESPER))
    fundo, roupa, extra, estado, cor = CENARIOS[nome]
    tela = Image.open(Path(sys.argv[2]) / f"fundo-{fundo}.jpg").convert("RGBA")
    ela = gerar.figura(gerar.opcoes_dela(roupa=roupa, **extra), estado)
    if ela.size != (1024, 1536) or tela.size != (gerar.L, gerar.A):
        return f"{nome}: tamanho inesperado {ela.size} {tela.size}"
    gerar.por(tela, ela, 1420, 66, cor)
    tela.convert("RGB").save(Path(sys.argv[3]) / f"{nome}.jpg", quality=92, optimize=True, progressive=True)
    return f"{nome}: ok"


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    Path(sys.argv[3]).mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(4) as p:
        print("\n".join(p.map(fazer, CENARIOS)))
