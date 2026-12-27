#!/usr/bin/env python3
"""Desenha os quadros do ASCII (ascii/<roupa>/<estilo>/<tamanho>.xz), com fundo transparente.

Uso: kitty +launch gerar_quadros.py        (só para quem gera o pacote; precisa do numpy)
Cada .xz guarda os 60 quadros em RGBA, linha a linha; o vesper-fetch monta os PNGs na primeira vez que usa.

Cada letra e cada bloco vem do próprio Kitty (render_string), em JetBrains Mono 12 e célula de 12x27 px, e as
cores se misturam em luz linear, como ele faz na tela: o quadro sai igual ao texto que substitui.
"""
import importlib.util
import lzma
import multiprocessing
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("vesper_fetch", AQUI / "__main__.py")
vf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vf)

FONTE, PONTOS, DPI = "JetBrains Mono", 12.0, 120.0
L, A = vf.CEL_L, vf.CEL_A
_c = np.arange(256) / 255
LINEAR = np.where(_c <= .04045, _c / 12.92, ((_c + .055) / 1.055) ** 2.4)
MASCARAS = {}


def srgb(x):
    return np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, 0) ** (1 / 2.4) - .055)


def letras():
    """Opacidade de cada caractere, desenhado sozinho para não virar ligadura."""
    from kitty.fonts.render import render_string
    usados = set("✦+·")
    for chave in vf.ARTE:
        for arte in vf.carregar(*chave.split("/"))[2:]:
            usados |= {c[0] for c in arte}
    for ch in usados - {" "}:
        w, h, cel = render_string(ch, FONTE, PONTOS, DPI)
        assert (w, h) == (L, A), f"célula {w}x{h}: esperava {L}x{A}"
        MASCARAS[ch] = np.frombuffer(cel[0], np.uint8).reshape(A, L, 4)[:, :, 0] / 255


def desenhar(q, cols, lins):
    img = np.zeros((lins * A, cols * L, 4), np.uint8)
    for i, (ch, f, b) in enumerate(q):
        if ch == " " and b is None:
            continue
        y, x = i // cols * A, i % cols * L
        cel = img[y:y + A, x:x + L]
        if b is None:
            m = MASCARAS[ch]
            cel[..., :3] = np.where(m[..., None] > 0, np.array(f, np.uint8), 0)
            cel[..., 3] = np.round(m * 255)
        elif ch == " ":
            cel[:] = (*b, 255)
        else:
            m = MASCARAS[ch][..., None]
            cel[..., :3] = np.round(srgb(LINEAR[list(f)] * m + LINEAR[list(b)] * (1 - m)) * 255)
            cel[..., 3] = 255
    return img


def uma(chave):
    roupa, estilo, tam = chave.split("/")
    cena = vf.Cena({"roupa": roupa, "estilo": estilo, "estrelas": True}, tam, vf.SEMENTE)
    partes = []
    for k in range(vf.QUADROS):
        img = desenhar(cena.ciclo(k), cena.c, cena.l)
        partes.append(np.pad(img.reshape(len(img), -1), ((0, 0), (1, 0))).tobytes())      # byte 0 = PNG sem filtro
    arq = AQUI / "ascii" / f"{chave}.xz"
    arq.parent.mkdir(parents=True, exist_ok=True)
    arq.write_bytes(lzma.compress(b"".join(partes), filters=[{"id": lzma.FILTER_LZMA2, "preset": 6, "dict_size": 1 << 25}]))
    return chave, arq.stat().st_size


if __name__ == "__main__":
    letras()
    total = 0
    with multiprocessing.get_context("fork").Pool(8) as p:
        for chave, n in p.imap_unordered(uma, sorted(vf.ARTE)):
            total += n
            print(f"{chave}: {n / 1e6:.2f} MB", flush=True)
    print(f"{len(vf.ARTE) * vf.QUADROS} quadros, {total / 1e6:.1f} MB")
