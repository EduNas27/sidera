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
import sidera_papeis as sp  # noqa: E402

erros = []
sc.BANNER = Path(os.environ["SIDERA_TESTE"]) / "launcher-banner.png"      # a pasta de imagens é a de verdade
sp.AREA = Path(os.environ["SIDERA_TESTE"]) / "papeis"                       # idem: aqui se apagam as imagens que saíram de uso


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
    j.selecionar("papeis_vesper")
    girar(4)
    s = j.secoes["papeis_vesper"]
    confere("papéis: seis miniaturas", len(s.quadros) == 6 and all(q.get_paintable() for q in s.quadros.values()))
    foto("papeis-vesper")
    antes = sc.nmsg("wallpaper-get")[1]
    for ident, nome in sp.modelos():
        s.escolher(ident)
        s.usar()
        girar(3.5)
        agora = Path(sc.nmsg("wallpaper-get", sp.telas()[0][0])[1])
        confere(f"papéis: {nome} aplicado", agora.name.startswith(ident + "-") and sc.tamanho_imagem(agora) == sp.telas()[0][1:], agora.name)
        if pasta:
            j.set_visible(False)
            foto(f"area-{ident}")
            j.set_visible(True)
    s.voltar()
    girar(2)
    confere("papéis: volta ao de antes", Path(sc.nmsg("wallpaper-get", sp.telas()[0][0])[1]).name.startswith("moldura-"))
    s.voltar()
    girar(2)
    confere("papéis: voltar de novo desfaz", Path(sc.nmsg("wallpaper-get", sp.telas()[0][0])[1]).name.startswith("minha_imagem-"))
    sc.nmsg("wallpaper-set", antes)
    girar(1)
    s.escolher("luar")
    s.usar()
    girar(3)
    s.voltar()
    girar(2)
    confere("papéis: devolve o papel da pessoa", sc.nmsg("wallpaper-get", sp.telas()[0][0])[1] == antes and sc.nmsg("wallpaper-get")[1] == antes, antes)
    confere("papéis: pasta limpa", len(list(sp.AREA.glob("*.png"))) <= 2, len(list(sp.AREA.glob("*.png"))))
    s.trocar(roupa="nerd", expressao="feliz", texto="Oi")
    girar(1)
    v = sp.escolhas("luar")
    confere("papéis: troca guardada", v == {"roupa": "nerd", "expressao": "feliz", "texto": "Oi"} and s.restaurar_modelo.get_visible(), v)
    confere("papéis: a roupa traz os óculos", sp.acessorios_da(sp._camada(sp.modelo("luar")["camadas"], "vesper"), sp.catalogo()) == ["oculos_redondos"])
    foto("papeis-trocado")
    s.original()
    confere("papéis: volta ao original", not sp.mudou("luar"))
    j.selecionar("banner")
    girar(.5)
    b = j.secoes["banner"]
    b.modo.set_active_name("livre")
    b.ver(next((i for i in sc.imagens_banner() if i.name.startswith("azul-")), b.src))
    girar(.5)
    x, y, w, h = b.area.ret
    b.area.comeca(None, *b.area.para_tela(x + w / 2, y + h / 2))
    b.area.arrasta(None, -60, -20)
    e = b.area.escala()[0]
    confere("banner livre: arrastar move", abs(b.area.ret[0] - max(x - 60 / e, 0)) < 1 and b.area.ret[2] == w, b.area.ret)
    for _ in range(40):
        b.area.tecla("Left")
        b.area.tecla("plus")
    x, y, w, h = b.area.ret
    confere("banner livre: teclado respeita a borda", min(x, y) >= 0 and x + w <= b.area.W + .01 and y + h <= b.area.H + .01, b.area.ret)
    for _ in range(12):
        b.area.tecla("minus")
    b.area.tecla("Right")
    foto("banner-livre")
    b.aplicar()
    girar(3)
    from PIL import Image, ImageChops, ImageStat
    real = b.area.caixa_real(b.largura_real)
    certo = sc._abrir_rgb(b.src).crop((real[0], real[1], real[0] + real[2], real[1] + real[3])).resize(sc.BANNER_TAM)
    feito = Image.open(sc.BANNER) if sc.BANNER.exists() else None
    confere("banner livre: grava o pedaço escolhido", bool(feito) and max(ImageStat.Stat(ImageChops.difference(feito, certo)).mean) < 1, real)
    b.modo.set_active_name("prontas")
    girar(.4)
    confere("banner: volta às posições prontas", b.pilha.get_visible_child_name() == "prontas")
    foto("banner-prontas")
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
        a.push_screen(m.PapeisVesper())
        await p.pause()
        t = a.screen
        t.query_one("#lista").index = 1
        await p.pause()
        confere("tui papéis: campos do modelo", t.atual == "natal" and t.query_one("#pv-texto").value == "Boas festas" and t.query_one("#pv-imagem").disabled)
        t.query_one("#pv-roupa").value = "sueter"
        t.query_one("#pv-medida").value = "celular"
        t.query_one("#pv-destino").value = str(Path(os.environ["SIDERA_TESTE"]) / "celular.png")
        t.salvar()
        confere("tui papéis: salva no celular", sc.tamanho_imagem(Path(os.environ["SIDERA_TESTE"]) / "celular.png") == sp.CELULAR)
        confere("tui papéis: guarda a troca", sp.escolhas("natal")["roupa"] == "sueter")
        antes = sc.nmsg("wallpaper-get")[1]
        t.usar()
        confere("tui papéis: usa", "natal-" in sc.nmsg("wallpaper-get")[1], str(t.query_one("#status").render()))
        t.voltar()
        confere("tui papéis: volta", sc.nmsg("wallpaper-get")[1] == antes)
        if pasta:
            a.save_screenshot(str(pasta / "tui-papeis.svg"))
        a.pop_screen()
        await p.pause()
        a.push_screen(m.Banner())
        await p.pause()
        t = a.screen
        t.query_one("#lista").index = 0
        t.query_one("#livre").value = True
        await p.pause()
        t.query_one("#livre-h").value, t.query_one("#livre-z").value = "33,5", "45%"
        confere("tui banner livre: lê os campos", t.valores() == (.335, .5, .45) and t.query_one("#hx").disabled, t.valores())
        t.ok()
        confere("tui banner livre: grava", sc.BANNER.exists())
        t.query_one("#livre-h").value = "140"
        t.ok()
        confere("tui banner livre: recusa fora da faixa", "0 a 100" in str(t.query_one("#status").render()))
        if pasta:
            a.save_screenshot(str(pasta / "tui-banner.svg"))
        a.pop_screen()
        await p.pause()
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
