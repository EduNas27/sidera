#!/usr/bin/env python3
"""A seção Navegador com o Zen de verdade aberto, numa pasta pessoal falsa. Uso: sessao.sh python3 zen.py zen|telas [PASTA dos prints]
zen = página, reinício, perfis, exportar, importar e restaurar; telas = os controles do app e da TUI. Podem rodar ao mesmo tempo."""
import asyncio
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh: fora dela, este teste mudaria o seu Zen")
TESTE = Path(os.environ["SIDERA_TESTE"])
CORES_REAIS = Path.home() / ".cache/noctalia/zen-browser"
casa, dados = TESTE / "casa", Path(os.environ["XDG_DATA_HOME"])
(casa / "Documentos").mkdir(parents=True)
os.environ["HOME"] = str(casa)
os.environ.pop("FLATPAK_USER_DIR", None)
(dados / "flatpak").is_symlink() and (dados / "flatpak").unlink()     # permissões e extensão: só as do teste
(dados / "flatpak").mkdir(exist_ok=True)
if CORES_REAIS.is_dir():
    shutil.copytree(CORES_REAIS, Path(os.environ["XDG_CACHE_HOME"]) / "noctalia/zen-browser")
import sidera_comum as sc  # noqa: E402
import sidera_zen as sz  # noqa: E402
import sidera_zen_perfis as szp  # noqa: E402

for p in (sz.CASA, sz.EXTENSAO, sz.PERMISSOES, sz.CORES, sz.CONF, szp.CONF):
    assert p.is_relative_to(TESTE), f"{p} é do sistema de verdade"
sz._modelo_noctalia = lambda ligar: (True, "")        # o gancho do modelo grava no perfil do Zen da pessoa
sc.DOCUMENTOS = casa / "Documentos"
import telas  # noqa: E402
confere, erros = telas.confere, telas.erros
pasta = Path(sys.argv[2]) if len(sys.argv) > 2 else None
pasta and pasta.mkdir(parents=True, exist_ok=True)


def espera(f, t=20):
    fim = time.monotonic() + t
    while time.monotonic() < fim:
        if f():
            return True
        time.sleep(.2)
    return False


def foto(nome):
    pasta and subprocess.run(["grim", str(pasta / f"{nome}.png")], check=False)


def titulos():
    return [j.get("title", "") for j in json.loads(sc.run("umbriel", "windows", "--json")[1]) if j.get("app_id") == sz.APP]


def preparar():
    """Primeira abertura (cria o perfil), configuração e os três perfis."""
    sz.aplicar()
    sc.abrir("flatpak", "run", sz.APP)
    confere("zen: abre e cria o perfil", espera(lambda: sz.perfil() and titulos()), titulos())
    time.sleep(4)
    sc.run("flatpak", "run", sz.APP, "--sidera", "sair")
    confere("zen: fecha pelo pedido do Sidera", espera(lambda: not sz.rodando()))
    ok, msg = sz.aplicar()
    confere("zen: configura fechado", ok and sz.status()["perfil_em_dia"], msg)
    ok, msg = szp.iniciar()
    confere("perfis: pedidos esperam o Zen", ok and len(szp.pendentes()) == 3, msg)
    sc.abrir("flatpak", "run", sz.APP)
    confere("perfis: nascem ao abrir", espera(lambda: [p["nome"] for p in szp.estado().get("perfis", [])] == ["Pessoal", "Trabalho", "Leitura"] and not szp.pendentes()), szp.estado())
    time.sleep(3)


def zen():
    preparar()
    nomes = lambda: [p["nome"] for p in szp.estado().get("perfis", [])]  # noqa: E731
    confere("reinício: nada pendente logo ao abrir", not sz.pendente())
    foto("zen-aberto")
    for tela in ("estilos", "editar", "config-vesper", "config-fundo", "config-busca"):
        ok, msg = sz.abrir_pagina(tela)
        time.sleep(1.8)
        confere(f"página: abre {tela}", ok, msg)
        foto(f"pagina-{tela}")
    for e in ("orbita", "elegante"):
        sz.abrir_pagina(f"usar={e}")
        time.sleep(1.8)
        foto(f"pagina-usar-{e}")
    confere("página: tela inventada é recusada", not sz.abrir_pagina("usar=../../x")[0] and not sz.abrir_pagina("nada")[0])
    ok, msg = sc.aplicar_ajustes("zen", {"z_vidro": 10, "z_lateral": "aberta"})
    confere("opções: gravam e avisam do reinício", ok and "Zen" in msg and sz.conf()["VIDRO"] == "10", msg)
    confere("reinício: agora está pendente", sz.pendente())
    ok, msg = sz.reiniciar()
    confere("reinício: fecha, aplica e abre", ok and espera(titulos) and sz.status()["perfil_em_dia"], msg)
    time.sleep(5)
    confere("reinício: nada mais pendente", not sz.pendente())
    foto("zen-reiniciado")
    ok, msg = sc.aplicar_paleta(next(k for k in sc.PALETAS if k != sc.paleta_atual() and sc.paleta_disponivel(k)))
    confere("tema: avisa que o Zen aberto só muda ao reiniciar", ok and "Zen" in msg and sz.rodando(), msg)
    sc.aplicar_ajustes("zen", {"z_igual": True})
    sc._LIDO.clear()
    raio = lambda: json.loads((sz.EXTENSAO / "sidera.cfg").read_text().split("CFG = ", 1)[1].split(";\n", 1)[0])["prefs"]["zen.theme.border-radius"]  # noqa: E731
    confere("cantos: iguais aos das janelas", raio() == sc.ajustes_atuais("janelas")["cantos"] and sz.pendente(), raio())
    ok, msg = sc.aplicar_ajustes("janelas", {"cantos": 17})
    confere("cantos: acompanham a mudança em Janelas", ok and raio() == 17, (msg, raio()))
    abas = lambda: len([1 for _ in (sz.perfil() / "sessionstore-backups").glob("*")])  # noqa: E731
    confere("reinício: guardou a sessão", abas() > 0)
    ok, msg = szp.criar("Música", "orbita")
    confere("perfis: cria com o Zen aberto", ok and "Música" in nomes(), (msg, nomes()))
    ok, msg = szp.renomear(szp.achar("Música"), "Estudo")
    confere("perfis: renomeia", ok and "Estudo" in nomes() and "Música" not in nomes(), msg)
    szp.trocar("Trabalho")
    confere("perfis: troca", espera(lambda: szp.estado().get("ativo") == szp.achar("Trabalho"), 6))
    szp.mudar(troca="horario", horario=[{"hora": "08:00", "perfil": szp.achar("Trabalho")}], areas={"2": szp.achar("Estudo")})
    ok, msg = sz.exportar()
    f = next(sc.DOCUMENTOS.glob("sidera-zen-*.json"))
    d = json.loads(f.read_text())
    confere("exportar: nomes, sem identificadores", ok and d["perfis"] == nomes() and d["horario"] == [{"hora": "08:00", "perfil": "Trabalho"}] and "ativo" not in f.read_text(), msg)
    ok, msg = szp.apagar(szp.achar("Estudo"))
    confere("perfis: apaga e tira a regra dele", ok and "Estudo" not in nomes() and szp.conf()["areas"] == {}, msg)
    ok, msg = sz.importar(f)
    confere("importar: recria o perfil e as regras", ok and espera(lambda: "Estudo" in nomes(), 8) and szp.achar(szp.conf()["areas"]["2"]) == szp.achar("Estudo"), msg)
    ruim = casa / "ruim.json"
    ruim.write_text('{"sidera_zen": 1, "conf": [], "horario": 3}')
    confere("importar: arquivo estranho é recusado", not sz.importar(ruim)[0])
    confere("restaurar: recusa com o Zen aberto", not sz.restaurar()[0])
    sc.run("flatpak", "run", sz.APP, "--sidera", "sair")
    espera(lambda: not sz.rodando())
    ok, msg = sz.restaurar()
    confere("restaurar: tira tudo o que é nosso", ok and not (sz.EXTENSAO / "sidera.cfg").exists() and not (sz.perfil() / "chrome/sidera.css").exists() and "sidera" not in (sz.perfil() / "prefs.js").read_text(), msg)


def linhas(tipo, w):
    r, f = [w] if isinstance(w, tipo) else [], w.get_first_child()
    while f:
        r += linhas(tipo, f)
        f = f.get_next_sibling()
    return r


def telas_():
    preparar()
    szp.trocar("Pessoal")
    m, j, girar, foto_ = telas.abrir_app(pasta, "navegador")
    girar(2)
    s = lambda: j.secoes["navegador"]  # noqa: E731
    acha = lambda tipo, titulo: next(x for x in linhas(tipo, s().corpo) if x.get_title() == titulo)  # noqa: E731
    confere("app: seção montada", {"zen", "zen_padrao", "zen_pagina", "zen_perfis", "zen_manter", "navegador"} <= set(s().ancoras) and not s().aviso_zen.get_visible())
    subprocess.run(["umbriel", "msg", "window-toggle-maximize"], check=False)
    for a in ("zen_padrao", "zen", "zen_pagina", "zen_perfis", "zen_manter", "navegador"):
        s().rolar_ate(a)
        girar(2)
        foto_(f"app-{a}")
    antes = sc.navegador_padrao()[0]
    r = acha(m.Adw.ComboRow, "Navegador padrão")
    if r.get_model().get_n_items() > 1:
        r.set_selected(1 - r.get_selected())
        girar(2.5)
        confere("app: troca o navegador padrão (no teste)", sc.navegador_padrao()[0] != antes, sc.navegador_padrao()[0])
    s().linhas["zen"]["z_cantos"].set_value(20)
    girar(4)
    confere("app: muda uma opção e mostra o Reiniciar", sz.conf()["CANTOS"] == "20" and s().aviso_zen.get_visible())
    s().rolar_ate("zen_padrao")
    girar(2)
    foto_("app-pendente")
    s().linhas["zen"]["z_cores"].set_active(False)
    girar(2)
    confere("app: sem cores, o vidro fica apagado", not s().linhas["zen"]["z_vidro"].get_sensitive())
    acha(m.Adw.ComboRow, "Troca de perfil").set_selected(1)
    girar(2)
    acha(m.Adw.ActionRow, "Novo horário").get_last_child()
    botoes = lambda texto: [b for b in linhas(m.Gtk.Button, s().corpo) if b.get_label() == texto]  # noqa: E731
    botoes("Pôr")[0].emit("clicked")
    girar(2)
    botoes("Pôr")[0].emit("clicked")
    girar(2)
    confere("app: horários", szp.conf()["troca"] == "horario" and [h["hora"] for h in szp.conf()["horario"]] == ["08:00", "18:00"], szp.conf())
    s().rolar_ate("zen_perfis")
    girar(2)
    foto_("app-horarios")
    acha(m.Adw.ComboRow, "Troca de perfil").set_selected(2)
    girar(2)
    acha(m.Adw.ComboRow, "Área 2").set_selected(2)
    girar(1.5)
    confere("app: áreas", szp.conf()["areas"] == {"2": szp.achar("Trabalho")}, szp.conf())
    s().rolar_ate("zen_perfis")
    girar(2)
    foto_("app-areas")
    s().novo_perfil()
    girar(1)
    foto_("app-novo-perfil")
    s().janela.get_visible_dialog().close()
    girar(.5)
    s().apagar_perfil(szp.estado()["perfis"][2])
    girar(1)
    foto_("app-apagar-perfil")
    s().janela.get_visible_dialog().close()
    girar(.5)
    for termo, ancora in (("perfis do zen", "zen_perfis"), ("transparência do vidro", "z_vidro"), ("navegador padrão", "zen_padrao")):
        j.buscar(termo)
        confere(f"app: a busca acha “{termo}”", any(i["ancora"] == ancora for i in j.res_itens))
    j.close()
    girar(.5)
    asyncio.run(tui())
    sc.run("flatpak", "run", sz.APP, "--sidera", "sair")
    espera(lambda: not sz.rodando())


async def tui():
    m = telas.carregar("sidera")
    a = m.Sidera()
    async with a.run_test(size=(130, 50)) as p:
        async def abre(t):
            a.push_screen(t)
            await p.pause()
            await p.pause()
            return a.screen
        t = await abre(m.Zen())
        pasta and a.save_screenshot(str(pasta / "tui-zen.svg"))
        confere("tui: tela do Zen", t.query_one("#zen-padrao").value == sc.navegador_padrao()[0])
        t.query_one("#zen-exportar").press()
        await p.pause(1)
        confere("tui: exporta", "Guardado" in str(t.query_one("#status").render()), str(t.query_one("#status").render()))
        t.query_one("#zen-restaurar").press()
        await p.pause(.3)
        confere("tui: restaurar pede confirmação", (sz.EXTENSAO / "sidera.cfg").exists() and "confirmar" in str(t.query_one("#status").render()))
        t = await abre(m.ZenPerfis())
        pasta and a.save_screenshot(str(pasta / "tui-perfis.svg"))
        confere("tui: lista os perfis", len(t.query_one("#lista")) == 3)
        t.query_one("#zf-horas").value = "07:30=Trabalho, 19:00=Leitura"
        t.query_one("#zf-troca").value = "horario"
        t.query_one("#zf-regras").press()
        await p.pause(.5)
        confere("tui: regras", [h["hora"] for h in szp.conf()["horario"]] == ["07:30", "19:00"], str(t.query_one("#status").render()))
        t.query_one("#zf-horas").value = "25:99=Trabalho"
        t.query_one("#zf-regras").press()
        await p.pause(.5)
        confere("tui: hora inválida é recusada", [h["hora"] for h in szp.conf()["horario"]] == ["07:30", "19:00"], str(t.query_one("#status").render()))
        t.query_one("#zf-nome").value = "Estudo"
        t.query_one("#zf-criar").press()
        for _ in range(40):
            await p.pause(.25)
            if len(t.query_one("#lista")) == 4:
                break
        confere("tui: cria perfil", len(t.query_one("#lista")) == 4)


try:
    {"zen": zen, "telas": telas_}[sys.argv[1]]()
finally:
    if sz.rodando():
        subprocess.run(["flatpak", "kill", sz.APP], check=False)
print("\nTUDO CERTO" if not erros else f"\n{len(erros)} FALHA(S): " + "; ".join(erros))
sys.exit(bool(erros))
