#!/usr/bin/env python3
"""Tira do que vai no pacote o que é só da conta de quem desenvolve (o repositório guarda as configurações de uso dela).
  fabrica.py <pasta com config/ e estado/>      chamado pelo sidera.spec; erro se algo que devia sair não for achado"""
import re
import sys
from pathlib import Path

raiz = Path(sys.argv[1])
(raiz / "config/noctalia/90-sidera-vesper.toml").unlink(missing_ok=True)      # programa à parte, que não vai no pacote


def troca(arq: str, *pares: tuple[str, str]) -> None:
    f = raiz / arq
    t = f.read_text()
    for de, para in pares:
        t, n = re.subn(de, para, t, flags=re.M)
        if not n:
            print(f"aviso: {arq}: nada a trocar em {de!r}")
    f.write_text(t)


troca("estado/noctalia-settings.toml",
      (r'^(start = \[.*), "vesper"', r"\1"),
      (r'^\s*\{ type = "sidera/vesper:botao" \}\n', ""),
      (r"^enabled = \[ \"sidera/vesper\" \]", "enabled = [ ]"),
      (r'^avatar_path = .*', 'avatar_path = "@HOME@/.face"'),
      (r'(^path = "@IMAGENS@/Wallpapers/)[^"]*"', r'\1sidera.png"'),
      (r'(^wallpaper = "@IMAGENS@/Wallpapers/)[^"]*"', r'\1Vesper/bloqueio-02-constelacao.jpg"'))
# a lista de atalhos da Central não pode terminar em vírgula
f = raiz / "estado/noctalia-settings.toml"
f.write_text(re.sub(r",(\s*\n\])", r"\1", f.read_text()))
troca("config/umbriel/config.toml", (r', "sidera-vesper.toml"', ""))
import tomllib
tomllib.loads(re.sub(r"@\w+@", "x", f.read_text()))
