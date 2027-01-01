#!/usr/bin/env python3
"""A mascote: troca os três modos na sessão isolada e confere cada lugar; em "Só a estrela", abre todas as telas do app e da TUI
procurando a Vésper. Uso: sessao.sh python3 mascote.py lugares|app|tui [PASTA dos prints]"""
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh: fora dela, este teste mudaria a sua configuração")
T = Path(os.environ["SIDERA_TESTE"])
CFG = Path(os.environ["XDG_CONFIG_HOME"])
for n in ("fastfetch", "vesper-fetch", "zen"):               # a sessão liga estas à pasta de verdade: aqui são cópias
    p = CFG / n
    if p.is_symlink():
        o = p.resolve()
        p.unlink()
        shutil.copytree(o, p, dirs_exist_ok=True) if n != "zen" else p.mkdir()
os.environ["SIDERA_MASCOTE_PC"] = str(T / "mascote.conf")
BIN = Path(__file__).resolve().parents[2] / "bin"
import sidera_atualizacoes as sa  # noqa: E402
import sidera_comum as sc  # noqa: E402
import sidera_mascote as sm  # noqa: E402

sc.BANNER = T / "launcher-banner.png"                        # a pasta de imagens é a de verdade
shutil.copy(sc.DADOS / "imagens/Wallpapers/launcher-banner.png", sc.BANNER)
sc.VESPER_FETCH = T / "nao-tem"
(CFG / "sidera/mascote.json").unlink(missing_ok=True)
PASTA = Path(sys.argv[2]) if len(sys.argv) > 2 else None
PASTA and PASTA.mkdir(parents=True, exist_ok=True)
falhas = 0


def ok(nome, certo, extra=""):
    global falhas
    falhas += not certo
    print(("ok    " if certo else "FALHA ") + nome, "" if certo else extra)


def pagina():
    return json.loads((sc.NOVA_ABA_DADOS / "vesper.js").read_text().split(" = ", 1)[1].rstrip(";\n"))


def lugares():
    ff = CFG / "fastfetch/config.jsonc"
    ff.write_text(re.sub(r'("source": )"[^"]*"', r'\1"auto"', re.sub(r'("type": )"kitty-direct"', r'\1"auto"', ff.read_text(), count=1), count=1))
    dela, ceu = sc.WALLS / sm.PAPEL[True], sc.WALLS / sm.PAPEL[False]
    meu = sc.WALLS / "Vesper/azul-08-neve.jpg"
    sc.aplicar_papel(meu)
    time.sleep(.5)
    antes = (sc.bloqueio_conf(), sa.conf(), ff.read_text())
    sm.chaves(), sm.em("papel"), sm.modo()
    ok("ler não grava nada", not sm.escolheu() and antes == (sc.bloqueio_conf(), sa.conf(), ff.read_text()))
    r = sm.definir("estrela")
    ok("só a estrela", r[0] and sm.so_estrela(), r)
    ok("papel escolhido pela pessoa fica", sc.papel_atual() == meu, sc.papel_atual())
    ok("bloqueio com a estrela", sc.bloqueio_conf()["vesper"] is False and sc.bloqueio_atual().name.startswith("bloqueio-02"), sc.bloqueio_atual())
    ok("avisos sem ela", sa.conf()["VESPER"] == "0" and not sm.apps())
    ok("página com a estrela", pagina() == {"poses": [], "escondida": True})
    ok("galeria de papéis sem ela", not [p for p in sc.imagens() if "Vesper" in p.parts])
    ok("chave dos avisos indisponível", not sc.aplicar_ajustes("atualizacoes", {"atu_vesper": True})[0] and sa.conf()["VESPER"] == "0")
    sc.aplicar_papel(ceu)
    time.sleep(.5)
    r = sm.definir("todo")
    ok("em todo lugar", r[0], r)
    time.sleep(.7)
    ok("papel padrão com ela", sc.papel_atual() == dela, sc.papel_atual())
    ok("bloqueio com ela", sc.bloqueio_atual().name.startswith("bloqueio-01"), sc.bloqueio_atual())
    ok("avisos com ela", sa.conf()["VESPER"] == "1")
    ok("banner com ela", sc.BANNER.read_bytes() == sm.banner_dela().read_bytes())
    ok("fastfetch com ela", str(sc.MASCOTE) in ff.read_text())
    ok("fastfetch aceita o arquivo", subprocess.run(["fastfetch", "-c", str(ff), "--logo", "none"], capture_output=True).returncode == 0)
    ok("página com ela", "escondida" not in pagina() and (bool(pagina()["poses"]) or not any(__import__("sidera_papeis").pasta_arte().glob("personagem/normal/*.webp"))))
    sm.definir("onde", "launcher", False)
    sm.definir("onde", "navegador", False)
    guardado = sm.chaves()
    ok("uma chave só mexe no lugar dela", sm.em("papel") and sm.em("avisos") and not sm.em("launcher"), guardado)
    sm.definir("estrela")
    sm.definir("onde")
    ok("ao voltar, as chaves estão como ficaram", sm.chaves() == guardado and sc.papel_atual() == dela, sm.chaves())
    sm.definir("todo")
    sc.aplicar_ajustes("atualizacoes", {"atu_vesper": False})
    ok("desligar nos avisos vira Escolher onde, com o resto ligado", sm.modo() == "onde" and [k for k, v in sm.chaves().items() if not v] == ["avisos"], sm.chaves())
    sc.BANNER.write_bytes(b"meu banner")
    sm.definir("estrela")
    ok("banner da pessoa fica", sc.BANNER.read_bytes() == b"meu banner")
    sc.MASCOTE = T / "sem-arte/x.png"                        # sem o pacote da arte: a estrela, sem erro
    shutil.copy(sc.DADOS / "imagens/Wallpapers/launcher-banner.png", sc.BANNER)
    r = sm.definir("todo")
    ok("sem a arte, a estrela e nenhum erro", r[0] and "sem-arte" not in ff.read_text() and sc.BANNER.read_bytes() == (sc.DADOS / "imagens/Wallpapers/launcher-banner.png").read_bytes(), r)
    (CFG / "sidera/mascote.json").write_text("{estragado")
    ok("arquivo estragado: usa o que está em uso", sm.modo() == "onde" and not sm.escolheu())


def carregar(arq):
    c = importlib.machinery.SourceFileLoader(arq.replace("-", "_"), str(BIN / arq))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(c.name, c))
    c.exec_module(m)
    return m


def app():
    m = carregar("sidera-app")
    GLib, Gtk = m.GLib, m.Gtk
    ctx = GLib.MainContext.default()

    def girar(s):
        fim = time.monotonic() + s
        while time.monotonic() < fim:
            ctx.iteration(False) or time.sleep(.005)

    def foto(nome):
        if PASTA:
            girar(.5)
            subprocess.run(["grim", str(PASTA / f"{nome}.png")], check=False)

    def textos(w):
        for p in ("label", "title", "subtitle", "description", "tooltip-text"):
            if w.find_property(p) and isinstance(v := w.get_property(p), str):
                yield v
        f = w.get_first_child()
        while f is not None:
            yield from textos(f)
            f = f.get_next_sibling()
    m.Adw.StyleManager.get_default().set_color_scheme(m.Adw.ColorScheme.FORCE_DARK)
    Gtk.Settings.get_default().set_property("gtk-font-name", "Outfit 11")
    a = m.App()
    a.register(None)
    j = m.Janela(a, "mascote")
    j.set_default_size(1180, 960)
    j.present()
    girar(1)
    foto("mascote-onde")
    s = j.secoes["mascote"]
    s.trocar("todo")
    girar(3)
    foto("mascote-todo")
    ok("app: em todo lugar", sm.modo() == "todo")
    s.trocar("estrela")
    girar(3)
    foto("mascote-estrela")
    ok("app: só a estrela", sm.so_estrela())
    for k, _ in m.SECOES:
        if k in m.fora_do_menu() or k == "mascote":
            continue
        j.selecionar(k)
        girar(.6)
        achou = {t for t in textos(j.secoes[k]) if re.search("v[ée]sper", t, re.I)} - {"Vésper nos avisos", "vesper", "Outro: sidera/vesper:botao"}
        if k == "papeis_animados":                           # nomes dos vídeos da pessoa
            achou -= {x.stem for x in sc.WALLS.rglob("*")} | {t for t in achou if t.startswith("Vésper ")}
        ok(f"app: {k} sem citar", not achou, achou)
        if k in ("sobre", "atualizacoes", "bloqueio"):
            foto(f"estrela-{k}")
    ok("app: Papéis da Vésper fora do menu", "papeis_vesper" in m.fora_do_menu())
    j.selecionar("papeis_vesper")
    ok("app: pedir a tela dela leva à Mascote", j.atual == "mascote", j.atual)
    j.buscar("boot")
    ok("app: busca sem citar", not {t for t in textos(j.resultados) if "Vésper" in t and "aparece no sistema" not in t and "nos avisos" not in t}, set(textos(j.resultados)))
    s = j.secoes["mascote"]
    s.trocar("onde")
    girar(3)
    ok("app: tudo volta", "papeis_vesper" not in m.fora_do_menu() and not sc.sl._trocas)


def tui():
    import asyncio
    m = carregar("sidera")
    sm.definir("estrela")
    sc.sl.trocar(sm.textos())

    async def usar():
        raiz = next(v for v in vars(m).values() if isinstance(v, type) and issubclass(v, m.App) and v is not m.App)()
        async with raiz.run_test(size=(120, 60)) as pilot:
            await pilot.pause(1)

            def texto():
                return " | ".join(str(w.render()) for w in raiz.screen.query("Label, Static, Button") if hasattr(w, "render"))
            menu = texto()
            ok("TUI: menu sem citar", not re.search("vésper", re.sub(r"Mascote: [^|]*", "", menu), re.I), re.findall(r"[^|]*ésper[^|]*", menu))
            for k, _, tela in m.ITENS:
                if not tela or k in ("busca", "papeis_vesper", "ajuda", "mascote", "gif", "widgets_pos"):
                    continue
                raiz.push_screen(tela())
                await pilot.pause(.25)
                achou = {x for x in re.findall(r"[^|]*[Vv]ésper[^|]*", texto()) if "Vésper nos avisos" not in x}
                achou and ok(f"TUI: {k} sem citar", False, achou)
                raiz.pop_screen()
                await pilot.pause(.05)
            ok("TUI: todas as telas abertas", True)
            tela = m.Mascote()
            raiz.push_screen(tela)
            await pilot.pause(.5)
            tela.query_one("#ms-modo").value = "onde"
            await pilot.pause(3)
            ok("TUI: troca o modo", sm.modo() == "onde")
            tela.query_one("#ms-launcher").value = False
            await pilot.pause(2)
            ok("TUI: troca uma chave", not sm.em("launcher"))
    asyncio.run(usar())


try:
    {"lugares": lugares, "app": app, "tui": tui}[sys.argv[1]]()
except Exception:
    import traceback
    traceback.print_exc()
    falhas += 1
print(f"{falhas} falhas")
sys.stdout.flush()
os._exit(bool(falhas))
