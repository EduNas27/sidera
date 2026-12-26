"""O computador de verdade: marca e modelo de cada peça, e onde cada uma fica por dentro.

Plantas: vista de cima, tela ao fundo. u de -1 (esquerda) a 1 (direita), t de 0 (dobradiça) a 1 (frente).
A do ThinkPad L14 Gen 1 foi medida nas figuras do manual de manutenção da Lenovo (Hardware Maintenance Manual,
5ª edição, págs. 59, 72, 77, 81, 83 e 99), que mostram o aparelho por baixo: aqui está espelhada.
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

from . import nucleo as n

LOGOS = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sidera/logos"
# fabricante do pente pelo código JEDEC (banco, byte), para quando o nome vem "Unknown"
JEDEC = {(1, "CE"): "Samsung", (1, "AD"): "SK hynix", (1, "2C"): "Micron", (2, "98"): "Kingston", (2, "94"): "SMART Modular",
         (3, "9E"): "Corsair", (4, "0B"): "Nanya", (5, "CB"): "ADATA", (5, "CD"): "G.Skill", (6, "9B"): "Crucial"}


def _placa(x, y):
    """Ponto da figura da placa-mãe (pág. 59) para (u, t). 0,57 mm por ponto; aparelho de 331 × 235 mm."""
    return 1 - 2 * (.598 + (x - 775) * .57 / 331), .18 + (y - 233) * .57 / 235


L14 = {
    "nome": "ThinkPad L14 Gen 1", "real": True,
    "cpu": (-.302, .125, -.196, .245), "gpu": (-.196, .125, -.09, .245),
    "mem": [(-.084, .262, .324, .39), (-.568, .262, -.16, .39)],
    "rede": (-.585, .065, -.445, .195), "vaga": (-.775, .06, -.605, .235), "disco": (.39, .6, .87, .695),
    "bat": (-.73, .41, .28, .885), "ventoinha": (.64, .262, .2, .15), "aletas": (.9, .08, .97, .4),
    "tubo": [(.93, .085), (.8, .06), (.66, .07), (.5, .1), (.35, .145), (.2, .178), (.05, .185), (-.09, .185)],
    "placa": [_placa(*p) for p in [(533, 150), (895, 148), (897, 161), (985, 163), (985, 415), (965, 422), (942, 410), (942, 340), (650, 340),
                                   (640, 375), (586, 377), (634, 386), (634, 450), (474, 450), (474, 390), (497, 388), (497, 375), (482, 375),
                                   (482, 325), (545, 325), (580, 312), (602, 285), (606, 262), (602, 238), (580, 211), (545, 198), (533, 198)]],
    "portas": [(.045, .095), (.115, .195), (.26, .315), (.335, .39), (.43, .49), (.555, .63)],      # USB-C, USB-C/base, USB-A, HDMI, microSD, rede
}
COMUM = {
    "nome": "", "real": False,
    "cpu": (-.3, .12, -.16, .32), "gpu": (-.16, .12, -.02, .32), "mem": [(.06, .1, .46, .23), (.06, .28, .46, .41)],
    "rede": (.62, .08, .82, .24), "vaga": None, "disco": (.5, .3, .92, .42), "bat": (-.88, .56, .88, .93),
    "ventoinha": (-.66, .27, .17, .19), "aletas": (-.6, .02, -.4, .06), "tubo": [(-.5, .06), (-.42, .14), (-.3, .2)],
    "placa": [(-.92, .04), (.92, .04), (.92, .5), (-.92, .5)], "portas": [],
}


@lru_cache(maxsize=1)
def planta() -> dict:
    if os.environ.get("CONSTELACAO_PLANTA") == "comum":
        return COMUM
    fam = n.ler(n.SYS / "class/dmi/id/product_family", "") + " " + n.ler(n.SYS / "class/dmi/id/product_version", "")
    return L14 if "ThinkPad L14 Gen 1" in fam else COMUM


def fabricante_mem(p: dict, i: int) -> str:
    nome = p.get(f"MEMORY_DEVICE_{i}_MANUFACTURER", "").strip()
    if nome and nome.lower() not in ("unknown", "not specified", "undefined"):
        return nome
    m = re.match(r"Bank (\d+), Hex 0x(\w\w)", p.get(f"MEMORY_DEVICE_{i}_MODULE_MANUFACTURER_ID", ""))
    return JEDEC.get((int(m[1]), m[2].upper()), "") if m else ""


def pentes(texto: str) -> list[dict]:
    """Um por módulo encaixado, do texto do udev."""
    p = dict(l.split("=", 1) for l in texto.splitlines() if "=" in l)
    r = []
    for i in range(16):
        tam = p.get(f"MEMORY_DEVICE_{i}_SIZE", "")
        if tam.isdigit() and int(tam):
            marca, peca = fabricante_mem(p, i), p.get(f"MEMORY_DEVICE_{i}_PART_NUMBER", "").strip()
            if marca == "Kingston" and peca.startswith("KF"):
                marca = "Kingston Fury"
            r.append({"marca": marca, "peca": peca, "gb": round(int(tam) / 1024 ** 3), "tipo": p.get(f"MEMORY_DEVICE_{i}_TYPE", ""),
                      "vel": p.get(f"MEMORY_DEVICE_{i}_CONFIGURED_SPEED_MTS", "")})
    return r


def _disco() -> tuple[str, str]:
    base = os.path.basename(os.path.realpath("/dev/" + n._disco_raiz()))
    modelo = " ".join((n.ler(n.SYS / f"block/{base}/device/model", "") or "").split())
    setores = n.ler_int(n.SYS / f"block/{base}/size")
    gb = (setores or 0) * 512 / 1e9
    tam = "" if not gb else f"{gb / 1000:.0f} TB" if gb >= 950 else f"{gb:.0f} GB"
    marca = modelo.split()[0].title() if " " in modelo else ""
    if base.startswith("nvme"):                       # o nome de venda (NV2, 980 PRO…) só aparece no lspci
        for l in n.rodar("lspci").splitlines():
            m = re.search(r"Non-Volatile memory controller: .*?(?:Inc\.|Ltd\.?|Corp\w*|Corporation|Company)\s+(.+?) NVMe", l)
            if m and marca and marca.lower() in l.lower():
                return f"{marca} {m[1]}", tam
    return modelo.replace(modelo.split()[0], marca, 1) if marca else modelo or "Disco", tam


@lru_cache(maxsize=1)
def pecas() -> dict:
    """{peça: (marca e modelo, detalhe)}; "mem" traz também a lista dos pentes."""
    cpu = re.search(r"model name\s*: (.*)", n.ler("/proc/cpuinfo", "") or "")
    nome = re.sub(r"\(R\)|\(TM\)| CPU.*| with .*| Processor|\d+-Core", "", cpu[1]).strip() if cpu else "Processador"
    ms = pentes(n.rodar("udevadm", "info", "-q", "property", "/sys/devices/virtual/dmi/id"))
    b = next((p for p in (n.SYS / "class/power_supply").glob("*") if n.ler(p / "type") == "Battery" and n.ler(p / "scope") != "Device"), None)
    bat, wh = "", ""
    if b:
        bat = " ".join(x for x in ((n.ler(b / "manufacturer") or "").strip(), (n.ler(b / "model_name") or "").strip()) if x)
        e = n.ler_int(b / "energy_full_design")
        wh = f"{n.num(e / 1e6)} Wh" if e else ""
    wifi = re.sub(r" 802\.11\w+.*", "", n._pci(r"network controller|wireless"))
    return {"cpu": (" ".join(nome.split()), ""), "gpu": (n._pci(r"vga|3d controller|display"), ""), "pentes": ms,
            "mem": (" e ".join(f"{(m['marca'] or 'módulo').split()[0]} {m['gb']} GB" for m in ms), ""),
            "rede": (wifi, ""), "disco": _disco(), "bat": (bat, wh), "temp": ("", "")}


def modelo(k: str) -> str:
    a, b = pecas().get(k, ("", ""))
    return " ".join(x for x in (a if a != "—" else "", b) if x)


@lru_cache(maxsize=16)
def logo(vaga: str):
    """O logo que a pessoa escolheu em App Sidera → Sobre o sistema → Logos…, ou None. O Constelação não traz logos."""
    if os.environ.get("CONSTELACAO_LOGOS") == "0":
        return None
    try:
        conf = json.loads((LOGOS.parent / "sobre-logos.json").read_text())
    except (OSError, ValueError):
        conf = {}
    if not conf.get(vaga, {}).get("ligado", True):
        return None
    return next((str(f) for e in ("svg", "png") if (f := LOGOS / f"{vaga}.{e}").is_file()), None)
