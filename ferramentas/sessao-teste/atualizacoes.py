#!/usr/bin/env python3
"""Usa a tela de Atualizações, o pop-up, o ícone da barra e a TUI numa sessão sem monitor, com o serviço e o dnf de mentira: nada é instalado.

Uso: sessao.sh python3 atualizacoes.py app|aviso|tui [PASTA das imagens]
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from importlib.machinery import SourceFileLoader
from pathlib import Path

AQUI, O_QUE = Path(__file__).resolve().parent, sys.argv[1] if len(sys.argv) > 1 else "app"
RAIZ = AQUI.parents[1]
FOTOS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
P = Path(tempfile.mkdtemp(prefix="sidera-at."))
shutil.copytree(AQUI / "atualizador-de-mentira", P, dirs_exist_ok=True)
os.environ.update(SIDERA_ATUALIZADOR_PROVA=str(P), PROVA_PAUSA=".15")
sys.path.insert(0, str(RAIZ / "bin"))
import sidera_atualizacoes as sa  # noqa: E402
import sidera_comum as sc  # noqa: E402

falhas = 0


def ok(nome, v, extra=""):
    global falhas
    falhas += not v
    print(("ok    " if v else "FALHA ") + nome + (f"  {extra}" if not v else ""), flush=True)


def foto(nome):
    if FOTOS:
        FOTOS.mkdir(parents=True, exist_ok=True)
        subprocess.run(["grim", str(FOTOS / f"{nome}.png")], check=False)


def item(nome, linha, critico=False, peso=0, tam=9_000_000, resumo=""):
    return {"nome": nome, "pacotes": [{"nome": nome, "de": "1.0-1.fc45", "para": "1.1-1.fc45", "nevra": f"{nome}-0:1.1-1.fc45.x86_64"}], "tamanho": tam, "avisos": [], "peso": peso,
            "seguranca": linha == "seguranca", "critico": critico, "repo": "sidera-stable" if linha in ("sidera", "noctalia") else "updates", "resumo": resumo or f"Resumo do {nome}", "linha": linha}


SISTEMA = ("kernel", "vim", "tar", "sed", "gawk", "less", "nano", "htop", "file", "which", "tree", "zip")
ITENS = [*(item(n, "sistema", n == "kernel") for n in SISTEMA), item("noctalia", "noctalia"), item("sidera", "sidera"), item("constelacao", "sidera")]
(P / "itens.json").write_text(json.dumps(ITENS))
srv = subprocess.Popen([sys.executable, str(RAIZ / "sistema/atualizacoes/sidera-atualizador"), "servico"])
for _ in range(50):
    if "falha" not in sa.servico("Estado"):
        break
    time.sleep(.1)
sa.APPS.parent.mkdir(parents=True, exist_ok=True)
sa.APPS.write_text(json.dumps({"quando": time.time() + 1e6, "apps": []}))
sa.servico("Procurar", "b", True)


def modulo(nome):
    l = SourceFileLoader(nome.replace("-", "_"), str(RAIZ / "bin" / nome))
    m = importlib.util.module_from_spec(importlib.util.spec_from_loader(l.name, l))
    l.exec_module(m)
    return m


def andar(t):
    from gi.repository import GLib
    fim, ctx = time.time() + t, GLib.MainContext.default()
    while time.time() < fim:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(.01)


def ate(cond, t=8):
    fim = time.time() + t
    while time.time() < fim and not cond():
        andar(.1)
    return cond()


def app():
    m = modulo("sidera-app")
    a = m.App(so_sobre="Atualizacoes")
    a.register(None)
    m.Adw.StyleManager.get_default().set_color_scheme(m.Adw.ColorScheme.FORCE_DARK)
    j = m.JanelaSobre(a, m.Atualizacoes)
    j.set_default_size(1000, 980)
    j.present()
    andar(2)

    def achar(w, tipo):
        if isinstance(w, tipo):
            return w
        f = w.get_first_child()
        while f is not None:
            if (r := achar(f, tipo)):
                return r
            f = f.get_next_sibling()
    s = achar(j, m.Atualizacoes)
    ok("15 novidades, como na imagem aprovada", s.l_frase.get_text().startswith("15 novidades esperando por você"), s.l_frase.get_text())
    ok("contas por linha", [s.contas[k].get_text() for k in sa.LINHAS] == ["Em dia", "12 novas", "1 nova", "2 novas", "Em dia"], [x.get_text() for x in s.contas.values()])
    ok("com Btrfs, a chave do ponto aparece", s.chaves["atu_ponto"].get_mapped())
    foto("app")
    s.grupos["sidera"].set_active_name("automatica")
    ok("mudar uma linha grava", ate(lambda: sa.conf()["SIDERA"] == "automatica"))
    s.grupos["seguranca"].set_active_name("desligada")
    andar(.8)
    foto("risco")
    ok("desligar Segurança avisa antes de gravar", sa.conf()["SEGURANCA"] == "automatica" and j.get_visible_dialog() is not None)
    j.get_visible_dialog().close()
    andar(.5)
    ok("desistir volta a escolha", s.grupos["seguranca"].get_active_name() == "automatica")
    s.chaves["atu_vesper"].set_active(True)
    ok("chave grava", ate(lambda: sa.conf()["VESPER"] == "1"))
    s.abrir_linha("sistema")
    andar(1)
    foto("linha")
    j.get_visible_dialog().close()
    andar(.3)
    (P / "puxa.json").write_text(json.dumps({"sidera": ["vim"]}))
    s.instalar(["sidera"])
    ok("puxou outra linha: mostra antes", ate(lambda: j.get_visible_dialog() is not None))
    andar(.5)
    foto("outra-linha")
    j.get_visible_dialog().close()
    andar(.3)
    ok("desistir não instala", not (P / "pedidos.log").exists())
    (P / "puxa.json").unlink()
    s.instalar_tudo()
    ok("mostra o andamento", ate(lambda: s.barra.get_visible() and s.barra.get_fraction() > .2))
    foto("andamento")
    ok("no fim, falta só reiniciar", ate(lambda: s.espera.get_visible() and not s.fase, 25), s.l_frase.get_text())
    andar(.5)
    foto("reiniciar")
    (P / "falha").write_text("sem_internet")
    s.procurar()
    ok("sem internet: mensagem clara e Tentar de novo", ate(lambda: "Sem internet" in s.l_frase.get_text() and s.botoes.get_first_child().get_label() == "Tentar de novo"), s.l_frase.get_text())
    andar(.3)
    foto("sem-internet")
    s.corpo.get_parent()
    s.get_vadjustment().set_value(9999)
    andar(.5)
    foto("mais")
    (P / "falha").unlink()
    (P / "estrago.json").write_text(json.dumps({"sidera-tema": ["missing     /usr/share/sidera/assets/estrela.png"]}))
    s.verificar()
    ok("verificar acha e pergunta antes de consertar", ate(lambda: j.get_visible_dialog() is not None))
    andar(.5)
    foto("reparar")
    j.get_visible_dialog().emit("response", "sim")
    j.get_visible_dialog().close()
    ok("conserta", ate(lambda: s.l_reparo.get_subtitle().startswith("Consertado")), s.l_reparo.get_subtitle())
    andar(.5)
    s.abrir_pontos()
    andar(1)
    foto("pontos")
    p = sa.pontos()["pontos"]
    ok("a instalação deixou pontos", len(p) >= 1, p)
    s.perguntar(f"Voltar para {sa.quando(p[0]['quando'])}?", sa.AVISO_VOLTA, "Voltar", lambda: None)
    andar(.7)
    foto("voltar")
    while j.get_visible_dialog():
        j.get_visible_dialog().force_close()
        andar(.3)
    s.executar(sa.voltar, p[0]["id"], depois=s.refazer)
    ok("volta pronta: falta reiniciar", ate(lambda: s.espera.get_visible() and sa.servico("Estado")["volta"]))
    andar(1)
    s.get_vadjustment().set_value(0)
    andar(.4)
    foto("volta-pronta")
    sa.desistir()
    (P / "voltou.json").write_text(json.dumps({"quando": time.time(), "ponto": p[0]["quando"]}))
    (P / "sem-ponto").write_text("sem_btrfs")
    s.refazer()
    andar(1.2)
    foto("voltou")
    ok("sem Btrfs, a chave some", not s.chaves["atu_ponto"].get_mapped())
    s.get_vadjustment().set_value(9999)
    andar(.5)
    foto("sem-btrfs")


def aviso():
    r = sa.icone_na_barra(True)
    ok("ícone entra na barra", r[0] and sa.WIDGET in [w for l in sc.barra_widgets().values() for w in l], r)
    sa.barra()
    p = subprocess.Popen([sys.executable, str(RAIZ / "bin/sidera-aviso-atualizacoes")])
    time.sleep(7)
    foto("aviso")
    ok("pop-up aberto", p.poll() is None)
    p.terminate()
    sa.aplicar(VESPER="1")
    p = subprocess.Popen([sys.executable, str(RAIZ / "bin/sidera-aviso-atualizacoes")])
    time.sleep(2.5)
    foto("aviso-vesper")
    p.terminate()
    ok("ícone sai da barra", sa.icone_na_barra(False)[0] and sa.WIDGET not in [w for l in sc.barra_widgets().values() for w in l])
    ok("os outros itens da barra continuam", len([w for l in sc.barra_widgets().values() for w in l]) >= 5)


def tui():
    import asyncio
    m = modulo("sidera")

    async def usar():
        raiz = next(v for v in vars(m).values() if isinstance(v, type) and issubclass(v, m.App) and v is not m.App)()
        async with raiz.run_test(size=(120, 45)) as pilot:
            await pilot.pause(1)
            tela = m.Atualizacoes()
            raiz.push_screen(tela)
            await pilot.pause(1.5)
            t = str(tela.query_one("#at-lista").content)
            ok("TUI: linhas e escolhas", "Sistema: Avisar, 12 novas" in t and "Segurança: Automática" in t, t[:200])
            (P / "puxa.json").write_text(json.dumps({"sidera": ["noctalia"]}))
            sa.servico("Configurar", "s", '{"noctalia": "desligada"}')
            tela.mostrar(sa.guardado())
            await pilot.click("#at-tudo")
            await pilot.pause(1.5)
            ok("TUI: pede de novo quando puxa linha desligada", tela.extras == ("noctalia",) and not (P / "pedidos.log").exists(), tela.extras)
            await pilot.click("#at-tudo")
            for _ in range(120):
                await pilot.pause(.2)
                if sa.preparado() and not sa.servico("Estado")["fase"]:
                    break
            ok("TUI: instala", bool(sa.preparado()))
            await pilot.pause(1.5)
            (P / "estrago.json").write_text(json.dumps({"sidera-tema": ["missing     /usr/share/sidera/x"]}))
            await pilot.click("#at-reparar")
            await pilot.pause(1.5)
            ok("TUI: verificar mostra antes de consertar", (P / "estrago.json").exists() and tela.extras == ("reparar",))
            await pilot.click("#at-reparar")
            await pilot.pause(1.5)
            ok("TUI: conserta no segundo toque", not (P / "estrago.json").exists())
            await pilot.click("#at-voltar")
            await pilot.pause(1)
            ok("TUI: abre os pontos", isinstance(raiz.screen, m.Pontos))
            for _ in range(2):
                raiz.screen.query_one("#lista").index = 0
                await pilot.click("#po-voltar")
                await pilot.pause(1)
                sa.servico("Estado")["volta"] is None or ok("TUI: volta só no segundo toque", _ == 1)
            ok("TUI: volta preparada", bool(sa.servico("Estado")["volta"]))
    asyncio.run(usar())


try:
    {"app": app, "aviso": aviso, "tui": tui}[O_QUE]()
finally:
    srv.terminate()
    shutil.rmtree(P, ignore_errors=True)
print(f"{falhas} falhas")
sys.stdout.flush()
os._exit(bool(falhas))
