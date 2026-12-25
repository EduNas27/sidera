#!/usr/bin/env python3
"""Prints do README com a Vésper de papel de parede. Uso: sessao.sh python3 vitrine.py PASTA"""
import os
import subprocess
import sys
import time
from pathlib import Path

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh")
import sidera_comum as sc  # noqa: E402

pasta = Path(sys.argv[1])
pasta.mkdir(parents=True, exist_ok=True)
conf = sc.CFG / "sidera/instalacao.conf"                  # só as imagens do Sidera: nada pessoal no print
linhas = [x for x in conf.read_text().splitlines() if not x.startswith("IMAGENS=")] if conf.exists() else []
conf.write_text("\n".join([*linhas, f"IMAGENS={sc.REPO / 'imagens'}"]) + "\n")
papeis = sc.REPO / "imagens/Wallpapers/Vesper"


def foto(nome):
    subprocess.run(["grim", str(pasta / f"{nome}.png")], check=True)


def papel(nome):
    print(nome, sc.nmsg("wallpaper-set", str(papeis / f"vesper-{nome}.jpg")))
    time.sleep(2)


for n in ("vestido", "natal", "yandere", "cabelo-curto"):
    papel(n)
    foto(f"area-{n}")
papel("vestido")
for secao in ("papel", "arquivos"):
    p = subprocess.Popen([sys.executable, str(sc.REPO / "bin/sidera-app"), secao], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(9 if secao == "papel" else 5)              # a primeira vez cria as miniaturas
    foto(f"app-{secao}")
    p.terminate()
    p.wait(10)
    time.sleep(.6)
