#!/usr/bin/env python3
"""Testa a aparência Nanquim na sessão isolada. Uso: sessao.sh python3 nanquim.py troca|opcoes|app [PASTA dos prints]"""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh: fora dela, este teste mudaria a sua configuração")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "bin"), str(Path(__file__).resolve().parent)]
import sidera_comum as sc  # noqa: E402
import sidera_mascote as sm  # noqa: E402
import sidera_nanquim as sn  # noqa: E402
import telas  # noqa: E402

confere = telas.confere
CONFIG = Path.home() / ".local/state/noctalia/settings.toml"
CONFIG = Path(os.environ.get("XDG_STATE_HOME", CONFIG.parents[1])) / "noctalia/settings.toml"


def marcas() -> dict:
    """O que a aparência do Sidera é: cada arquivo e a soma dele."""
    r = {}
    for raiz in [sc.CFG / x for x in ("noctalia", "umbriel", "rofi", "kitty")] + [CONFIG]:
        for p in [raiz] if raiz.is_file() else sorted(raiz.rglob("*")):
            if p.is_file() and p.name != f"{sn.PALETA}.json":
                r[str(p)] = hashlib.sha1(p.read_bytes()).hexdigest()
    return r


def foto(pasta, nome):
    if pasta:
        time.sleep(1.5)
        subprocess.run(["grim", str(pasta / f"{nome}.png")], check=False)


def igual(nome, antes):
    for _ in range(12):
        time.sleep(.5)
        depois = marcas()
        if depois == antes:
            break
    confere(nome, antes == depois, str([k for k in antes.keys() | depois.keys() if antes.get(k) != depois.get(k)] or ""))


def troca(pasta):
    """Ida e volta sem deixar rastro, e cada estilo com os próprios ajustes."""
    sn.usar("sidera")
    sn.padrao()
    antes, papel_antes = marcas(), sc.papel_atual()
    t = time.monotonic()
    confere("troca: Nanquim aplicado", sn.usar("nanquim")[0] and sn.estilo() == "nanquim", f"{time.monotonic() - t:.1f} s")
    time.sleep(1.5)
    confere("troca: papel do Nanquim", "lua-de-nanquim-preto" in str(sc.papel_atual()), str(sc.papel_atual()))
    confere("troca: barra do Nanquim", "nanquim" in sc.nmsg("config-get", "bar.order")[1])
    confere("troca: umbriel aceita", subprocess.run(["umbriel", "config", "validate"], capture_output=True).returncode == 0)
    foto(pasta, "pb")
    sn.definir(versao="cor")
    time.sleep(1)
    confere("troca: papel da Colorida", "lua-de-nanquim-colorida" in str(sc.papel_atual()))
    foto(pasta, "cor")
    outro = next(p for p in sc.imagens() if "nanquim" not in p.name and p != papel_antes)
    sc.aplicar_papel(outro)
    time.sleep(1)
    sn.usar("sidera")
    igual("troca: volta ao Sidera idêntica", antes)
    confere("troca: papel do Sidera de volta", sc.papel_atual() == papel_antes)
    sn.usar("nanquim")
    time.sleep(1)
    confere("troca: o Nanquim lembra a versão e o papel escolhido", sn.opcoes()["versao"] == "cor" and sc.papel_atual() == outro, str(sc.papel_atual()))
    sn.padrao()
    time.sleep(1)
    confere("troca: Restaurar padrão", sn.opcoes() == sn.OPCOES and "lua-de-nanquim-preto" in str(sc.papel_atual()) and sn.estilo() == "nanquim")
    sn.usar("sidera")
    igual("troca: de novo idêntica", antes)
    for q in ("nanquim", "sidera") * 3:                    # cliques seguidos
        sn.usar(q)
    igual("troca: seis trocas seguidas", antes)


def opcoes(pasta):
    """Cada controle, pela mesma porta que o app e a TUI usam."""
    sn.usar("sidera")
    sn.padrao()
    antes = marcas()
    sn.usar("nanquim")
    for ident, _r, tipo, lo, *_ , (_o, alvo) in sc.AJUSTES["nanquim"]["itens"]:
        for v in [o for o, _ in lo] if tipo == "escolha" else (False, True):
            ok, msg = sc.aplicar_ajustes("nanquim", {ident: v})
            leu = sc.ajustes_atuais("nanquim")[ident]
            confere(f"opções: {ident} = {v}", ok and leu == v and sn.opcoes()[alvo] == v, msg if not ok else "")
        sc.aplicar_ajustes("nanquim", {ident: sc.PADRAO[ident]})
    sn.definir(versao="cor")
    for chave in [k for k in sc.PALETAS if sc.paleta_disponivel(k)]:
        ok, msg = sc.aplicar_paleta(chave)
        time.sleep(1)
        c = sn.cores()
        pares = [("texto", "fundo", 7), ("sobre_bloco", "bloco", 4.5), ("sobre_ativo", "ativo", 4.5), ("apoio", "fundo", 4.5), ("ativo", "fundo", 3)]
        ruins = [f"{a}/{b} {sn.contraste(c[a], c[b]):.1f}" for a, b, m in pares if sn.contraste(c[a], c[b]) < m]
        confere(f"opções: paleta {chave} legível", ok and not ruins, str(ruins or c["bloco"]))
        if chave in ("gruvbox", "catppuccin"):
            foto(pasta, f"paleta-{chave}")
    sn.definir(versao="pb")
    ok, msg = sc.aplicar_paleta("sidera")
    time.sleep(1)
    confere("opções: paleta escolhida no preto e branco fica guardada", ok and sn.PALETA in CONFIG.read_text(), msg)
    sn.definir(reticula="suave", cantos="leves", barra="reta", contorno=True)
    foto(pasta, "opcoes")
    for m in ("estrela", "todo"):
        confere(f"opções: mascote {m}", sm.definir(m)[0])
        time.sleep(1)
        confere(f"opções: papel {'sem' if m == 'estrela' else 'com'} a Vésper", ("sem-vesper" in str(sc.papel_atual())) == (m == "estrela"), str(sc.papel_atual()))
        foto(pasta, f"mascote-{m}")
    sn.padrao()
    sn.usar("sidera")
    depois = marcas()
    so = [k for k in antes.keys() | depois.keys() if antes.get(k) != depois.get(k)]
    print("mudou (paleta e mascote foram trocadas de propósito):", so)


def app(pasta):
    """A tela Aparência: cartões, controles só com o Nanquim, Destaque só na Colorida."""
    sn.usar("sidera")
    sn.padrao()
    m, j, girar, tirar = telas.abrir_app(pasta, "aparencia")
    s = j.secoes["aparencia"]
    confere("app: Estilo é o primeiro", next(f for f in s.corpo if isinstance(f, m.Adw.PreferencesGroup)) is s.ancoras["estilo"])
    confere("app: sem controles do Nanquim no Sidera", "nanquim" not in s.linhas)
    tirar("app-sidera")
    s.trocar_aparencia("nanquim")
    girar(5)
    s = j.secoes["aparencia"]
    confere("app: Nanquim em uso", sn.estilo() == "nanquim" and "nanquim" in s.linhas)
    L = s.linhas["nanquim"]
    confere("app: dez controles", len(L) == 10)
    confere("app: Destaque apagado no preto e branco", not L["nq_destaque"].get_sensitive())
    tirar("app-nanquim-pb")
    L["nq_versao"].set_selected(1)
    girar(5)
    L = j.secoes["aparencia"].linhas["nanquim"]
    confere("app: Destaque aceso na Colorida", sn.opcoes()["versao"] == "cor" and L["nq_destaque"].get_sensitive())
    tirar("app-nanquim-cor")
    j.secoes["aparencia"].padrao_nanquim()
    girar(4)
    confere("app: Restaurar padrão do Nanquim", sn.opcoes() == sn.OPCOES)
    j.secoes["aparencia"].trocar_aparencia("sidera")
    girar(4)
    confere("app: volta ao Sidera", sn.estilo() == "sidera" and "nanquim" not in j.secoes["aparencia"].linhas)


if __name__ == "__main__":
    quais = [x for x in sys.argv[1:] if x in ("troca", "opcoes", "app")]
    pasta = next((Path(x) for x in sys.argv[1:] if x not in quais), None)
    pasta and pasta.mkdir(parents=True, exist_ok=True)
    for q in quais or ("troca", "opcoes", "app"):
        globals()[q](pasta)
    sys.exit(f"{len(telas.erros)} falha(s): " + "; ".join(telas.erros) if telas.erros else 0)
