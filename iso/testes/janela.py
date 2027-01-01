#!/usr/bin/env python3
"""Usa a janela de verdade numa sessão isolada, sem gerar nem enviar nada para fora. Uso:
../ferramentas/sessao-teste/sessao.sh python3 -B testes/janela.py [PASTA dos prints]"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh: fora dela, este teste mudaria as suas escolhas")
T, FOTOS = Path(os.environ["SIDERA_TESTE"]), Path(sys.argv[1]) if len(sys.argv) > 1 else None
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ferramentas"))
import montador as m  # noqa: E402
m.CONF, m.SAIDA = T / "iso/escolhas.json", T / "saida"
m.ISO, m.ANDAMENTO = m.SAIDA / "Sidera.iso", m.SAIDA / "andamento.json"
m.SAIDA.mkdir()
import janela  # noqa: E402
import nuvem as nv  # noqa: E402
from gi.repository import Adw, GLib, Gtk  # noqa: E402

erros, ctx = [], GLib.MainContext.default()


def confere(nome, ok, extra=""):
    print(("ok    " if ok else "FALHA ") + nome, extra)
    ok or erros.append(nome)


def girar(s, pronto=lambda: False):
    fim = time.monotonic() + s
    while time.monotonic() < fim and not pronto():
        ctx.iteration(False) or time.sleep(.005)
    return pronto()


def foto(nome):
    girar(.5)
    if FOTOS:
        subprocess.run(["grim", str(FOTOS / f"{nome}.png")], check=False)


def todos(w, tipo):
    f = w.get_first_child()
    while f:
        if isinstance(f, tipo):
            yield f
        yield from todos(f, tipo)
        f = f.get_next_sibling()


for n, quando in ((1, "2026-12-26T07:33"), (2, "2026-12-27T10:00")):
    a = m.SAIDA / f"geracao-{n}.iso"
    a.write_bytes(os.urandom(30_000_000))
    subprocess.run(f"sha256sum {a.name} > {a.name}.sha256", shell=True, cwd=m.SAIDA)
    a.with_suffix(".pacotes.txt").write_text(f"a|(none)|{n}|1|x|\n")
    a.with_suffix(".json").write_text(json.dumps({"quando": quando, "nota": f"prova {n}", "receita": m.PADRAO | {"edicao": "Pégaso", "desligadas": ["btop"]}}))
Adw.init()
Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
Gtk.Settings.get_default().set_property("gtk-font-name", "Outfit 11")
app = janela.App()
app.register(None)
app.activate()
j = app.get_active_window()
girar(3)
foto("montar")

j.pilha.set_visible_child_name("editar")
foto("editar-1")
papel = str(m.SIDERA / "imagens/Wallpapers/Vesper/azul-16-estrela-nas-maos.jpg")
j.mudar_papel(papel)
confere("papel de parede", m.escolhas()["papel"] == papel)
j.mudar_papel("/etc/fstab")
confere("arquivo que não é imagem não entra", m.escolhas()["papel"] == papel)
combos = {r.get_title(): r for r in todos(j.caixa_editar, Adw.ComboRow)}
combos["Teclado"].set_selected(2)
combos["Fuso horário"].set_selected(7)
confere("teclado e fuso", (m.escolhas()["teclado"], m.escolhas()["fuso"]) == ("us", "America/Manaus"))
nome = next(r for r in todos(j.caixa_editar, Adw.EntryRow) if r.get_title() == "Nome da edição")
nome.set_text("Pégaso Azul")
nome.emit("apply")
confere("nome da edição", m.escolhas()["edicao"] == "Pégaso Azul" and "Pegaso-Azul" in j.l_nome.get_subtitle(), j.l_nome.get_subtitle())
nome.set_text("a/b")
nome.emit("apply")
confere("nome ruim não entra", m.escolhas()["edicao"] == "Pégaso Azul")
j.texto.get_buffer().set_text("if true; then")
girar(1.5)
confere("comando errado avisa", j.l_comandos.get_visible(), j.l_comandos.get_label())
girar(3, lambda: not j.b_gerar.get_sensitive())
confere("e não deixa gerar", not j.b_gerar.get_sensitive())
j.texto.get_buffer().set_text("systemctl enable fstrim.timer")
girar(1.5)
confere("comando certo libera", not j.l_comandos.get_visible())
foto("editar-2")
rolar = j.caixa_editar.get_ancestor(Gtk.ScrolledWindow).get_vadjustment()
rolar.set_value(rolar.get_upper())
foto("editar-3")
j.guardar_receita("Pégaso leve")
girar(.5)
confere("receita guardada aparece", any(r.get_title() == "Pégaso leve" for r in todos(j.caixa_editar, Adw.ActionRow)))
j.usar_receita(m.PADRAO | {"desligadas": ["btop"]})
girar(.5)
confere("usar outra receita", m.escolhas()["edicao"] == "Andrômeda" and not j.chaves["btop"].get_active())
j.usar_receita(m.perfis()["Pégaso leve"])
girar(.5)
confere("voltar para a guardada", m.escolhas()["teclado"] == "us" and j.chaves["btop"].get_active() and m.escolhas()["comandos"].startswith("systemctl"))

j.pilha.set_visible_child_name("nuvem")
j.adicionar_destino()
girar(.5)
d, tipos = j.dialogo, list(nv.TIPOS)
for t in tipos:
    d.tipo.set_selected(tipos.index(t))
    girar(.15)
    confere(f"campos de {t}", len(d.campos) == len(nv.TIPOS[t]["campos"]))
    if t in ("drive", "s3"):
        foto(f"nuvem-{t}")
hd = T / "HD externo"
hd.mkdir()
d.nome.set_text("HD externo")
d.ok.emit("clicked")
girar(.3)
confere("sem pasta, avisa", d.frase.get_visible(), d.frase.get_label())
d.campos["pasta"].set_text(str(hd))
d.ok.emit("clicked")
confere("conecta e fecha", girar(5, lambda: bool(nv.destinos()) and j.get_visible_dialog() is None))
j.r_destino.set_selected(1)
confere("enviar depois de gerar", m.escolhas()["destino"] == nv.destinos()[0]["id"])
j.r_limite.set_selected(3)
confere("limite de velocidade", nv.config()["limite"] == 5)
# no lugar do systemd-run, que rodaria fora desta sessão
prog = "import sys; sys.path.insert(0, sys.argv[1]); import montador as m, nuvem; from pathlib import Path; m.CONF, m.SAIDA = Path(sys.argv[2]), Path(sys.argv[3]); m.avisar = lambda *a: None; sys.exit(nuvem.enviar(int(sys.argv[4]), sys.argv[5]))"
filhos = []


def ao_fundo(_u, _p, _c, n, ident):
    filhos.append(subprocess.Popen([sys.executable, "-c", prog, str(m.RAIZ / "ferramentas"), str(m.CONF), str(m.SAIDA), n, ident, "sidera-iso"]))
    return True, ""


m.ao_fundo = ao_fundo
j.enviar(2, nv.destinos()[0]["id"])
confere("mostra o envio", girar(6, lambda: j.g_envio.get_visible() and nv.andamento().get("pct", 0) > 20))
j.olhar()
foto("nuvem-enviando")
confere("uma ISO em envio não vai para a lixeira", not m.apagar(2)[0])
j.mexer_envio()
confere("cancela", girar(8, lambda: j.estado_envio == "cancelada"))
nv.limitar(0)
j.mexer_envio()
confere("envia de novo até o fim", girar(15, lambda: j.estado_envio == "pronta"), nv.andamento())
confere("chegou inteira", subprocess.run("sha256sum -c --quiet *.sha256", shell=True, cwd=hd).returncode == 0, sorted(x.name for x in hd.iterdir()))
foto("nuvem")
j.pilha.set_visible_child_name("prontas")
girar(.5)
next(r for r in todos(j.prontas, Adw.ExpanderRow)).set_expanded(True)
girar(.5)
confere("a ISO mostra onde está", any(r.get_title() == "Em HD externo" for r in todos(j.prontas, Adw.ActionRow)))
foto("prontas")
next(r for r in todos(j.prontas, Adw.ActionRow) if r.get_title() == "Testar em outro PC").emit("activated")
girar(.5)
confere("opções para outro PC", j.get_visible_dialog() is j.dialogo and any(r.get_title() == "seguro" for r in todos(j.dialogo, Adw.ActionRow)))
foto("outro-pc")
j.dialogo.force_close()

# aba Automático, com novidades de mentira e sem ligar o relógio do systemd
import renovar  # noqa: E402
pedidos = []
renovar.agendar = lambda modo, cada=None: pedidos.append((modo, cada)) or renovar.mudar(modo=modo)
renovar.comecar = lambda: pedidos.append("renovar") or (True, "")
j.pilha.set_visible_child_name("automatico")
foto("automatico-vazio")
renovar.procurar = lambda e: renovar.mudar(buscou=time.time(), novo={"geracao": 2, "base": "45", "marca": "x", "versoes": ["Sidera 1.5.1 → 1.6.0"], "sidera": ["Barra nova", "Conserta <o> relógio"],
    "fedora": {"n": "46", "fim": "2028-05-30", "falta": []}, "pacotes": [{"nome": "noctalia", "de": "5.8.0-1.fc45", "para": "5.9.0-1.fc45", "grupo": "noctalia"}, {"nome": "kernel-core", "de": "7.2.11-300.fc45", "para": "7.3.1-300.fc45", "grupo": "kernel"}]
    + [{"nome": f"pacote{i}", "de": "1-1", "para": "2-1", "grupo": "resto"} for i in range(70)]})
j.b_procurar.emit("clicked")
girar(3, lambda: len(j.linhas_auto) == 5)
confere("mostra as novidades", [r.get_title() for r in j.linhas_auto] == ["Fedora 46", "Sidera", "Noctalia", "Kernel", "Fedora e Terra"], [r.get_title() for r in j.linhas_auto])
foto("automatico-novidades")
j.r_modo.set_selected(2)
girar(1)
confere("liga sozinho", pedidos == [("gerar", "semanal")] and j.r_cada.get_sensitive(), pedidos)
j.r_guardar.set_selected(0)
confere("guardar as últimas", renovar.estado()["guardar"] == 1)
j.b_renovar.emit("clicked")
confere("renovar agora", pedidos[-1] == "renovar")
confere("sem teste do 46, não oferece trocar", not j.b_fedora.get_visible())
a = m.SAIDA / "geracao-2.json"
a.write_text(json.dumps(json.loads(a.read_text()) | {"fedora": "46", "automatica": True, "conferida": True}))
j.mostrar_novo()
confere("oferece passar para o 46", j.b_fedora.get_visible() and j.b_fedora.get_label() == "Passar para o 46")
foto("automatico-fedora")
j.b_fedora.emit("clicked")
girar(.5)
j.dialogo.emit("response", "sim")
confere("passa para o 46", m.escolhas()["fedora"] == "46" and j.e["fedora"] == "46" and j.b_fedora.get_label() == "Voltar ao 45")
j.dialogo.force_close()
[f.wait() for f in filhos]
print(f"{len(erros)} falha(s)")
sys.exit(bool(erros))
