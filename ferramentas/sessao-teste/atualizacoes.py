#!/usr/bin/env python3
"""Usa a seção Atualizações do app e da TUI com dados reais, sem instalar nada. Uso: sessao.sh python3 atualizacoes.py app|janela|tui|print [PASTA dos prints]
print = a imagem do README e do site: só os grupos, sem a lista do que falta corrigir neste computador."""
import os
import sys
import time
from pathlib import Path

import telas
import sidera_atualizacoes as sa
import sidera_comum as sc
from telas import confere, erros

T = Path(os.environ["SIDERA_TESTE"])
sa.REGISTRO = T / "registro.log"
PASSOS = "[ 1/40] bash-0:5.3 100% | 1 MiB/s | 1 MiB | 00m01s\n[18/40] Instalando kitty-0:0.48 100% | 9 MiB/s | 2 MiB | 00m00s\n"


def espera(girar, pronto, s=150):
    fim = time.monotonic() + s
    while not pronto() and time.monotonic() < fim:
        girar(.3)
    return pronto()


def app(pasta):
    m, j, girar, foto = telas.abrir_app(pasta, "aparencia")
    j.selecionar("atualizacoes")
    s = j.secoes["atualizacoes"]
    girar(.3)
    confere("procura sozinha na primeira vez", s.l_titulo.get_text() == "Procurando…")
    foto("procurando")
    confere("acha as atualizações", espera(girar, lambda: s.dados), s.l_titulo.get_text())
    foto("atualizacoes")
    d = s.dados
    grupos = [e for e in _todos(s.listas, m.Adw.ExpanderRow)]
    confere("um grupo por tipo", len(grupos) == len({i["grupo"] for i in d["itens"]}), [g.get_title() for g in grupos])
    t = time.monotonic()
    grupos[0].set_expanded(True)
    girar(1)
    confere("abre o grupo", grupos[0].cheio, f"{time.monotonic() - t:.1f} s")
    foto("grupo")
    maior = max(grupos, key=lambda g: int(g.get_subtitle().split(" ")[0]))
    t = time.monotonic()
    maior.set_expanded(True)
    girar(.1)
    confere("o maior grupo abre sem travar", time.monotonic() - t < 3, f"{time.monotonic() - t:.1f} s")
    s.detalhes(next(i for i in d["itens"] if i["seguranca"]))
    girar(3)
    foto("notas")
    j.get_visible_dialog().force_close()
    girar(.5)
    s.linhas["atualizacoes"]["at_aviso"].set_selected(2)
    girar(1.5)
    sc._LIDO.clear()
    confere("opção de aviso grava", sa.conf()["AVISO"] == "semana" and sc.ajustes_atuais("atualizacoes")["at_aviso"] == "semana")
    s.linhas["atualizacoes"]["at_modo"].set_selected(1)
    girar(1.5)
    confere("o botão acompanha o modo", s.botoes.get_first_child().get_label() == "Atualizar agora", s.botoes.get_first_child().get_label())
    s.get_vadjustment().set_value(9999)
    girar(.3)
    foto("fim-da-tela")
    s.get_vadjustment().set_value(0)
    sa.REGISTRO.write_text(PASSOS)
    vivo, sa.rodando = sa.rodando, lambda: False
    s.instalar()
    girar(.8)
    sa.rodando = lambda: True
    girar(1.5)
    confere("mostra o andamento", abs(s.barra.get_fraction() - .45) < .01 and "Instalando kitty" in s.l_detalhe.get_text(), s.l_detalhe.get_text())
    foto("andamento")
    s.montar()
    girar(1)
    confere("reabrir continua acompanhando", s.vigia and s.barra.get_visible())
    sa.REGISTRO.write_text(PASSOS + f"Erro: sem espaço em disco\n{sa.FIM} 1\n")
    girar(1.5)
    confere("a falha aparece", s.l_titulo.get_text() == "A atualização não terminou" and "sem espaço" in s.l_detalhe.get_text(), s.l_detalhe.get_text())
    sa.rodando = lambda: False
    s.instalar()
    girar(.5)
    sa.preparado, antes = (lambda: sa.versao_atual()), sa.preparado
    sa.REGISTRO.write_text(PASSOS + f"{sa.FIM} 0\n")
    confere("baixado pede para reiniciar", espera(girar, lambda: s.l_titulo.get_text() == "Tudo baixado, falta reiniciar"), s.l_titulo.get_text())
    foto("reiniciar")
    s.perguntar_reinicio()
    girar(1)
    foto("pergunta")
    confere("pergunta antes de reiniciar", isinstance(j.get_visible_dialog(), m.Adw.AlertDialog))
    j.get_visible_dialog().force_close()
    girar(.5)
    sa.preparado = antes
    novo = dict(d, fedora={"atual": 45, "ate": "2027-12-08", "nova": 46}, apps=[{"id": "org.exemplo.App", "nome": "Exemplo & cia", "versao": "2.0", "origem": "flathub"}])
    s.mostrar(novo)
    girar(.5)
    confere("mostra a versão nova e os apps", any("46" in r.get_title() for r in _todos(s.listas, m.Adw.ActionRow)))
    s.mostrar(dict(d, itens=[], apps=[], firmware=[]))
    confere("tudo em dia", s.l_titulo.get_text() == "Tudo em dia")
    foto("em-dia")
    s.mostrar({"erro": "Sem rede"})
    confere("sem rede avisa", s.l_detalhe.get_text() == "Sem rede")
    j.buscar("atualizar fedora")
    confere("a busca acha", any(i["ancora"] == "atualizacoes_lista" for i in j.res_itens))
    sa.rodando = vivo


def janela(pasta):
    m = telas.carregar("sidera-app")
    from gi.repository import GLib
    ctx = GLib.MainContext.default()

    def girar(s):
        fim = time.monotonic() + s
        while time.monotonic() < fim:
            ctx.iteration(False) or time.sleep(.005)
    m.Adw.StyleManager.get_default().set_color_scheme(m.Adw.ColorScheme.FORCE_DARK)
    m.Gtk.Settings.get_default().set_property("gtk-font-name", "Outfit 11")
    a = m.App(so_sobre="Atualizacoes")
    a.register(None)
    j = m.JanelaSobre(a, m.Atualizacoes)
    j.present()
    s = j.toasts.get_child().get_content()
    confere("janela própria procura", espera(girar, lambda: s.dados), j.get_title())
    girar(1)
    if pasta:
        sc.run("grim", str(pasta / "janela.png"))


def vitrine(pasta):
    sc.nmsg("wallpaper-set", str(sc.REPO / "imagens/Wallpapers/Vesper/vesper-vestido.jpg"))
    m, j, girar, foto = telas.abrir_app(pasta, "aparencia")
    j.set_default_size(1500, 770)
    j.selecionar("atualizacoes")
    s = j.secoes["atualizacoes"]
    confere("print: achou", espera(girar, lambda: s.dados) and s.dados["fedora"]["ate"])
    next(e for e in _todos(s.listas, m.Adw.ExpanderRow) if e.get_title() == sa.GRUPOS["area"]).set_expanded(True)
    girar(3)
    foto("vitrine")


def _todos(w, tipo):
    c = w.get_first_child()
    while c is not None:
        if isinstance(c, tipo):
            yield c
        yield from _todos(c, tipo)
        c = c.get_next_sibling()


def tui(pasta):
    import asyncio
    m = telas.carregar("sidera")

    async def roda():
        a = next(v for v in vars(m).values() if isinstance(v, type) and issubclass(v, m.App) and v is not m.App)()
        async with a.run_test(size=(130, 45)) as p:
            t = m.Atualizacoes()
            await a.push_screen(t)
            for _ in range(500):
                await p.pause(.3)
                if t.dados:
                    break
            confere("TUI: acha as atualizações", bool(t.dados) and "atualizaç" in str(t.query_one("#at-resumo").render()))
            confere("TUI: botões certos", not t.query_one("#at-tudo").disabled and t.query_one("#at-reiniciar").disabled and t.query_one("#at-versao").disabled)
            if pasta:
                (pasta / "tui.svg").write_text(a.export_screenshot())
            sa.preparado = lambda: sa.versao_atual()
            chamou = []
            sa.reiniciar_e_instalar = lambda: (chamou.append(1), (True, "reiniciando"))[1]
            t.mostrar(t.dados)
            t.query_one("#at-reiniciar").press()
            await p.pause(.5)
            confere("TUI: pergunta antes de reiniciar", not chamou and "de novo" in str(t.query_one("#status").render()))
            t.query_one("#at-reiniciar").press()
            await p.pause(.8)
            confere("TUI: o segundo aperto confirma", bool(chamou))
            sa.REGISTRO.write_text(PASSOS)
            sa.rodando = lambda: True
            t.acompanhar()
            await p.pause(1.2)
            confere("TUI: mostra o andamento", "45%" in str(t.query_one("#status").render()), str(t.query_one("#status").render()))
            t.vigia.stop()
            t.query_one("#at-historico").disabled = False
            t.query_one("#at-historico").press()
            await p.pause(3)
            confere("TUI: histórico", "pacotes" in str(t.query_one("#at-lista").render()))
    asyncio.run(roda())


if __name__ == "__main__":
    pasta = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    if pasta:
        pasta.mkdir(parents=True, exist_ok=True)
    {"app": app, "janela": janela, "tui": tui, "print": vitrine}[sys.argv[1]](pasta)
    print("falhas:", erros or "nenhuma")
    sys.exit(bool(erros))
