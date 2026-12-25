#!/usr/bin/env python3
"""Abre todas as telas do app e da TUI na sessão isolada e usa os controles. Uso: sessao.sh python3 telas.py app|tui [PASTA dos prints]"""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh: fora dela, este teste mudaria a sua configuração")
BIN = Path(__file__).resolve().parents[2] / "bin"
import sidera_comum as sc  # noqa: E402

erros = []


def confere(nome, ok, extra=""):
    print(("ok    " if ok else "FALHA ") + nome, extra)
    ok or erros.append(nome)


def carregar(arq):
    c = importlib.machinery.SourceFileLoader(arq.replace("-", "_"), str(BIN / arq))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(c.name, c))
    c.exec_module(m)
    return m


def app(pasta):
    m = carregar("sidera-app")
    from gi.repository import GLib
    ctx = GLib.MainContext.default()

    def girar(s):
        fim = time.monotonic() + s
        while time.monotonic() < fim:
            ctx.iteration(False) or time.sleep(.005)

    def foto(nome):
        if pasta:
            girar(.35)
            subprocess.run(["grim", str(pasta / f"{nome}.png")], check=False)
    m.Adw.StyleManager.get_default().set_color_scheme(m.Adw.ColorScheme.FORCE_DARK)      # o do_activate do app faz isso
    m.Gtk.Settings.get_default().set_property("gtk-font-name", "Outfit 11")
    a = m.App()
    a.register(None)
    j = m.Janela(a, "aparencia")
    j.present()
    girar(1)
    foto("aparencia")
    for chave, _ in m.SECOES:
        t = time.monotonic()
        try:
            j.selecionar(chave)
            girar(.15)
            confere(f"seção {chave}", chave in j.secoes, f"{time.monotonic() - t:.2f} s")
        except Exception as e:                           # noqa: BLE001
            confere(f"seção {chave}", False, repr(e))
        if pasta and chave in ("janelas", "animacoes", "barra", "paineis", "ponteiro", "tela", "arquivos"):
            foto(chave)
    for g in sc.AJUSTES:
        confere(f"grupo {g} tem seção", bool(j.secao_do_grupo(g)))
    j.ir_para("janelas", "borda")
    girar(.4)
    s = j.secoes["janelas"]
    r = s.linhas["janelas"]["borda"]
    confere("no padrão, sem botão de voltar", not s.voltas["janelas"].get_visible() and r.volta.get_opacity() == 0)
    r.set_value(5)
    girar(3)
    confere("mudar pelo controle grava", sc.ajustes_atuais("janelas")["borda"] == 5)
    confere("aparece o voltar ao padrão", r.volta.get_opacity() == 1 and s.voltas["janelas"].get_visible())
    foto("mudou")
    r.volta.emit("clicked")
    girar(2.5)
    sc._LIDO.clear()
    confere("voltar ao padrão grava", sc.ajustes_atuais("janelas")["borda"] == sc.PADRAO["borda"] == r.valor)
    r.set_value(6)
    s.linhas["janelas"]["cantos"].set_value(20)
    girar(4)
    s.voltas["janelas"].emit("clicked")
    girar(3)
    sc._LIDO.clear()
    v = sc.ajustes_atuais("janelas")
    confere("voltar o grupo inteiro", (v["borda"], v["cantos"]) == (sc.PADRAO["borda"], sc.PADRAO["cantos"]) and not s.voltas["janelas"].get_visible(), v)
    confere("sem efeito fica apagado", not s.linhas["brilho"]["brilho_int"].get_sensitive())
    j.buscar("animacoes ao mover")
    confere("busca sem acento", any(i["ancora"] == "a_mover" for i in j.res_itens), len(j.res_itens))
    j.ir_para("animacoes", "a_mover")
    girar(1.2)
    confere("a busca abre Mais opções", j.secoes["animacoes"].linhas["animacoes"]["a_mover"].dentro.get_expanded())
    foto("mais-opcoes")
    j.ir_para("aparencia", "estilos")
    j.secoes["aparencia"].usar_estilo("macio")
    girar(9)
    sc._LIDO.clear()
    confere("estilo pronto", sc.estilo_atual() == "macio", sc.estilo_atual())
    confere("outras seções relidas", "janelas" not in j.secoes)
    foto("estilo-macio")
    j.ir_para("arquivos", "arq_visao")
    girar(.5)
    r = j.secoes["arquivos"].linhas["arquivos"]["arq_visao"]
    r.set_selected(0)
    girar(2.5)
    confere("Luciole grava", sc.luciole_conf().get("view_mode") == "list", sc.luciole_conf())
    c = next(c for c in sc.padroes_apps() if c["id"] == "fotos")
    novo = next(a for a, _ in c["opcoes"] if a != c["atual"])
    confere("troca o app padrão", sc.padrao_app_definir("fotos", novo)[0] and next(
        x for x in sc.padroes_apps() if x["id"] == "fotos")["atual"] == novo, novo)


async def tui():
    m = carregar("sidera")
    a = m.Sidera()
    async with a.run_test(size=(120, 50)) as p:
        await p.pause()
        for k, _, tela in m.ITENS:
            if tela is None or k in ("busca",):
                continue
            try:
                a.push_screen(tela())
                await p.pause()
                await p.pause()
                confere(f"tui {k}", isinstance(a.screen, tela))
                a.pop_screen()
                await p.pause()
            except Exception as e:                       # noqa: BLE001
                confere(f"tui {k}", False, repr(e)[:200])
        a.push_screen(m.tela_do_grupo("vidro")())
        await p.pause()
        a.screen.query_one("#aj-v_raio").value = "9"
        a.screen.aplicar()
        await p.pause()
        sc._LIDO.clear()
        confere("tui grava", sc.ajustes_atuais("vidro")["v_raio"] == 9)
        a.screen.preencher_padrao()
        a.screen.aplicar()
        sc._LIDO.clear()
        confere("tui volta ao padrão", sc.ajustes_atuais("vidro")["v_raio"] == sc.PADRAO["v_raio"])


pasta = Path(sys.argv[2]) if len(sys.argv) > 2 else None
if sys.argv[1] == "app":
    app(pasta)
else:
    import asyncio
    asyncio.run(tui())
print(f"{len(erros)} falhas" + (": " + ", ".join(erros) if erros else ""))
sys.stdout.flush()
os._exit(bool(erros))
