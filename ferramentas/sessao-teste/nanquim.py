#!/usr/bin/env python3
"""Testa a aparência Nanquim na sessão isolada. Uso: sessao.sh python3 nanquim.py troca|opcoes|app|lados [PASTA dos prints]"""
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
import sidera_nanquim_bloqueio as sb  # noqa: E402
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
    for t in ("notification", "osd"):                      # os avisos seguem o estilo, como os painéis
        confere(f"troca: {t} com o traço do Nanquim", float(sc.cfg_get(f"{t}.border_width") or 0) == 3 and sc.cfg_get(f"{t}.border_color") == "secondary")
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
    sc.aplicar_papel(outro)                                # agora o último a gravar o arquivo é o Noctalia, como no uso real
    time.sleep(1.5)
    sn.usar("nanquim")
    time.sleep(1)
    sn.usar("sidera")
    time.sleep(1)
    barra = sc.nmsg("config-get", "bar.order")[1]
    confere("troca: o Noctalia também volta, e não só o arquivo", sc.papel_atual() == outro and "nanquim" not in barra, f"{sc.papel_atual()} {barra}")


def opcoes(pasta):
    """Cada controle, pela mesma porta que o app e a TUI usam."""
    sn.usar("sidera")
    sn.padrao()
    antes = marcas()
    sn.usar("nanquim")
    for g in ("nanquim", "bloqueio_nanquim"):
        for ident, _r, tipo, lo, *_ , (_o, alvo) in sc.AJUSTES[g]["itens"]:
            for v in [o for o, _ in lo] if tipo == "escolha" else (False, True):
                ok, msg = sc.aplicar_ajustes(g, {ident: v})
                leu = sc.ajustes_atuais(g)[ident]
                confere(f"opções: {ident} = {v}", ok and leu == v and sn.opcoes()[alvo] == v, msg if not ok else "")
                if g == "bloqueio_nanquim" and alvo in (*sn.QUADROS, "bl_hora", "bl_data"):
                    ordem = sn.tomllib.loads(sn.SETTINGS.read_text())["lockscreen_widgets"]["widget_order"]
                    op = sn.opcoes()
                    quero = {n for n, k in (("nq_hora", "bl_hora"), ("nq_data", "bl_data")) if op[k]}
                    quero |= {n for n, que in sb.DONO.items() if sb.onde(op, que) and (que != "clima" or sb.tem_clima())}
                    confere(f"opções: widgets certos com {ident} = {v}", {i for i in ordem if i.startswith("nq_")} == quero)
            sc.aplicar_ajustes(g, {ident: sc.PADRAO[ident]})
    sn.usar("sidera")
    igual("opções: volta ao Sidera idêntica", antes)


def paletas(pasta):
    """Todas as paletas na Colorida, a mascote ligada e desligada."""
    sn.usar("sidera")
    sn.padrao()
    antes = marcas()
    sn.usar("nanquim")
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


def lados(pasta):
    """A barra nos quatro lados, nos dois estilos, pela opção Posição de Barra e dock. Cada estilo lembra o seu."""
    sn.usar("sidera")
    sn.padrao()
    antes = marcas()
    sn.usar("nanquim")
    do_sidera = sc.cfg_get("bar.default.position")
    for p in ("bottom", "left", "right", "top"):
        ok, msg = sc.aplicar_ajustes("barra", {"b_pos": p})
        time.sleep(1)
        real = sc.nmsg("config-get", "bar.nanquim.position")[1]
        confere(f"lados: Nanquim em {p}", ok and p in real and sc.ajustes_atuais("barra")["b_pos"] == sc.ajustes_atuais("nanquim")["nq_pos"] == p, f"{msg} {real}")
        confere(f"lados: a do Sidera não muda com {p}", sc.cfg_get("bar.default.position") == do_sidera)
        foto(pasta, f"lado-nanquim-{p}")
    sc.aplicar_ajustes("barra", {"b_pos": "left"})
    sn.usar("sidera")
    sn.usar("nanquim")
    confere("lados: o Nanquim lembra o lado", sc.ajustes_atuais("barra")["b_pos"] == "left")
    sn.padrao()
    sn.usar("sidera")
    igual("lados: volta ao Sidera idêntica", antes)
    for p in ("left", "right", "bottom", "top"):
        ok, msg = sc.aplicar_ajustes("barra", {"b_pos": p})
        confere(f"lados: Sidera em {p}", ok and sc.ajustes_atuais("barra")["b_pos"] == p and sn.opcoes()["pos"] == "top", msg)
        foto(pasta, f"lado-sidera-{p}")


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
    confere("app: dezenove controles", len(L) == 19)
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
    j.ir_para("bloqueio", "bloqueio_nanquim")
    girar(1)
    L = j.secoes["bloqueio"].linhas["bloqueio_nanquim"]
    L["nq_bl_q1"].set_selected(3)
    girar(5)
    confere("app: bloqueio, a troca aparece nos dois quadros", (L["nq_bl_q1"].valor, L["nq_bl_q4"].valor, sn.opcoes()["bl_q4"]) == ("musica", "clima", "clima"))
    tirar("app-bloqueio")
    j.ir_para("aparencia", "estilo")
    girar(1)
    j.secoes["aparencia"].trocar_aparencia("sidera")
    girar(6)
    confere("app: volta ao Sidera", sn.estilo() == "sidera" and "nanquim" not in j.secoes["aparencia"].linhas)
    import sidera_som as ss
    j.ir_para("som", "equalizador")
    girar(1)
    s = j.secoes["som"]
    s.liga.set_active(True)
    girar(.5)
    s.qual.set_selected(1)
    girar(.5)
    confere("app: Som, ligar e escolher Graves", ss.estado()["ligado"] and ss.estado()["ajuste"] == "graves" and s.faixas[1].get_value() == 6.5)
    tirar("app-som")
    s.faixas[0].set_value(-4)
    girar(.8)
    confere("app: Som, mexer numa faixa", ss.estado()["ajuste"] == "meu" and ss.ganhos()[0] == -4, str(ss.ganhos()))
    ss.salvar("Meu fone")
    s.montar()
    confere("app: Som, ajuste salvo na lista", s.apaga.get_sensitive() and s.nomes[-1][1] == "Meu fone")
    s.apagar()
    girar(.8)
    confere("app: Som, apagar mantém as faixas", "Meu fone" not in ss.estado()["meus"] and ss.ganhos()[0] == -4)
    ss.mudar(ligado=False)


def abrir_janela(qual):
    """A janela de verdade, no processo do teste."""
    import sidera_nanquim_janelas as sj
    from gi.repository import Gdk, GLib
    a = sj.Gtk.Application(application_id=f"io.github.sidera.teste.{qual}{time.monotonic_ns()}".replace(f"{qual}", f"{qual}.n"))
    a.register(None)
    if qual == "papeis":
        j = sj.Papeis(a)
    else:
        import sidera_nanquim_musica
        j = sidera_nanquim_musica.Musica(a)
    j.present()
    ctx = GLib.MainContext.default()

    def girar(s):
        fim = time.monotonic() + s
        while time.monotonic() < fim:
            ctx.iteration(False) or time.sleep(.005)

    def tecla(nome, ctrl=False):
        v = Gdk.keyval_from_name(nome)
        j._tecla(Gdk.keyval_name(v), v, Gdk.ModifierType.CONTROL_MASK if ctrl else Gdk.ModifierType(0))
        girar(.05)
    return j, girar, tecla


def papeis(pasta):
    """O seletor em faixas: miniaturas, teclas, filtros, busca, favoritos e aplicar."""
    sm.definir("todo")
    sn.padrao()
    sn.usar("nanquim")
    j, girar, tecla = abrir_janela("papeis")
    t = time.monotonic()
    while (not j.minis or any(v is None for v in j.minis.values())) and time.monotonic() - t < 40:
        girar(.2)
    confere("papéis: miniaturas prontas", all(j.minis.values()), f"{len(j.minis)} em {time.monotonic() - t:.1f} s; faltou: {[Path(k).name for k, v in j.minis.items() if not v]}")
    confere("papéis: começa no papel em uso", j.atual.chave == "lua")
    foto(pasta, "seletor")
    tecla("Right")
    tecla("Right")
    girar(.6)
    confere("papéis: seta anda", j.i == 2 and j.pos == 2.0)
    tecla("Left")
    tecla("Left")
    tecla("Left")
    girar(.6)
    confere("papéis: dá a volta", j.atual is j.vistos[-1])
    foto(pasta, "seletor-volta")
    for f, _n in j.FILTROS[1:]:
        j.filtrar(filtro=f)
        girar(.1)
        confere(f"papéis: filtro {f}", all(getattr(i, {"vesper": "vesper", "animados": "animado"}.get(f, "nome")) for i in j.vistos), f"{len(j.vistos)}")
    foto(pasta, "seletor-vazio")
    j.filtrar(filtro="todos")
    for nome, _h in __import__("sidera_nanquim_papeis").CORES:
        j.filtrar(cor=nome)
        print("      cor", nome, len(j.vistos), [i.nome for i in j.vistos][:5])
        j.filtrar(cor=nome)
    confere("papéis: clicar de novo na cor desliga", len(j.vistos) == len(j.todos))
    for k in "AURORA":
        tecla(k.lower())
    confere("papéis: busca pelo nome", j.buscando and j.atual and "Aurora" in j.atual.nome, str([i.nome for i in j.vistos]))
    girar(.3)
    foto(pasta, "seletor-busca")
    tecla("d", ctrl=True)
    escolhido = j.atual
    confere("papéis: Ctrl+D favorita", escolhido.chave in __import__("sidera_nanquim_papeis").favoritos())
    tecla("Escape")
    confere("papéis: Esc sai da busca sem fechar", not j.buscando and j.get_visible())
    j.filtrar(filtro="favoritos")
    confere("papéis: filtro Favoritos", [i.chave for i in j.vistos] == [escolhido.chave])
    tecla("Return")
    girar(2)
    confere("papéis: Enter aplica e fecha", sc.papel_atual() == escolhido.arq and not j.get_visible(), str(sc.papel_atual()))
    import sidera_nanquim_papeis as sp
    lua = {i.chave: i for i in sp.lista()}
    confere("papéis: Lua sem a Vésper", sp.aplicar(lua["lua-sem"])[0] and "sem-vesper" in str(sc.papel_atual()))
    sn.definir(versao="cor")
    time.sleep(.5)
    confere("papéis: a Lua segue a versão", "colorida-sem-vesper" in str(sc.papel_atual()), str(sc.papel_atual()))
    sp.aplicar(lua["lua"])
    time.sleep(.5)
    confere("papéis: Lua com a Vésper de volta", str(sc.papel_atual()).endswith("colorida.png"), str(sc.papel_atual()))
    sn.padrao()
    sn.usar("sidera")


PLAYER = """
import sys, time
from gi.repository import Gio, GLib
nome, titulo, estado = sys.argv[1:4]
X = '<node><interface name="org.mpris.MediaPlayer2"><property name="Identity" type="s" access="read"/></interface><interface name="org.mpris.MediaPlayer2.Player"><method name="PlayPause"/><method name="Next"/><method name="Previous"/><method name="SetPosition"><arg type="o" direction="in"/><arg type="x" direction="in"/></method>' + "".join(f'<property name="{n}" type="{t}" access="read"/>' for n, t in (("PlaybackStatus", "s"), ("Metadata", "a{sv}"), ("Position", "x"), ("CanSeek", "b"), ("CanGoNext", "b"), ("CanGoPrevious", "b"), ("Rate", "d"))) + "</interface></node>"
e = {"s": estado, "p": 72_000_000, "n": 1}
V = GLib.Variant
def ler(c, q, o, i, p):
    return {"Identity": lambda: V("s", nome.capitalize()), "PlaybackStatus": lambda: V("s", e["s"]), "Position": lambda: V("x", e["p"]), "Rate": lambda: V("d", 1.0),
            "Metadata": lambda: V("a{sv}", {"xesam:title": V("s", titulo if e["n"] == 1 else "Outra faixa"), "xesam:artist": V("as", ["Banda de Teste"]), "xesam:album": V("s", "Álbum"),
                                            "mpris:length": V("x", 188_000_000), "mpris:trackid": V("o", "/t/1"), "mpris:artUrl": V("s", sys.argv[4])})}.get(p, lambda: V("b", True))()
def chamar(c, q, o, i, m, a, inv):
    if m == "PlayPause": e["s"] = "Paused" if e["s"] == "Playing" else "Playing"
    if m == "Next": e["n"] += 1
    if m == "SetPosition": e["p"] = a.unpack()[1]
    inv.return_value(None)
    c.emit_signal(None, o, "org.freedesktop.DBus.Properties", "PropertiesChanged", V("(sa{sv}as)", ("org.mpris.MediaPlayer2.Player", {}, [])))
n = Gio.DBusNodeInfo.new_for_xml(X)
def pronto(c, _n):
    for i in n.interfaces: c.register_object("/org/mpris/MediaPlayer2", i, chamar, ler, None)
Gio.bus_own_name(Gio.BusType.SESSION, "org.mpris.MediaPlayer2." + nome, 0, pronto, None, None)
GLib.MainLoop().run()
"""


def musica(pasta):
    """A janela de música com um player de mentira, o equalizador e as teclas."""
    import sidera_som as ss
    sn.padrao()
    sn.usar("nanquim")
    j, girar, tecla = abrir_janela("musica")
    girar(1)
    foto(pasta, "musica-vazia")
    confere("música: sem player, sem erro", not j.p.atual and not j.tique)
    capa = Path(os.environ["SIDERA_TESTE"]) / "capa.png"
    subprocess.run(["magick", "-size", "300x300", "gradient:#ff9f3e-#a06bff", str(capa)], check=False)
    a = subprocess.Popen([sys.executable, "-c", PLAYER, "tocador", "Nome da música", "Playing", f"file://{capa}"])
    try:
        girar(1.5)
        confere("música: achou o player", j.p.atual.get("Metadata", {}).get("xesam:title") == "Nome da música")
        confere("música: posição e disco girando", 72 < j.p.agora() < 76 and j.tique and j.angulo > 0, f"{j.p.agora():.1f}")
        confere("música: capa no disco", j.capa is not None or not capa.exists())
        foto(pasta, "musica-pb")
        tecla("space")
        girar(.6)
        an = j.angulo
        girar(.3)
        confere("música: pausa para o disco", j.p.atual["PlaybackStatus"] == "Paused" and not j.tique and j.angulo == an)
        tecla("Right")
        girar(.6)
        confere("música: próxima", j.p.atual["Metadata"]["xesam:title"] == "Outra faixa")
        b = subprocess.Popen([sys.executable, "-c", PLAYER, "outro", "Segundo player", "Playing", ""])
        girar(1.2)
        confere("música: o que toca tem a vez", j.p.nome.endswith("outro") and len(j.p.todos) == 2)
        j.p.proximo_player()
        confere("música: trocar de player", j.p.nome.endswith("tocador"))
        b.kill()
        b.wait()
        girar(.5)
        confere("música: player que some sai da lista", len(j.p.todos) == 1)
        j.ajuste("graves")
        girar(.5)
        confere("música: ajuste pronto", ss.estado()["ajuste"] == "graves" and j.faixas[1] == 6.5)
        j.ligar()
        girar(.5)
        confere("música: liga o equalizador", ss.estado()["ligado"])
        foto(pasta, "musica-graves")
        for x in range(12):
            j.por_faixa(3, x)
            girar(.01)
        girar(.6)
        confere("música: arrastar vira o Meu ajuste", ss.estado()["ajuste"] == "meu" and ss.ganhos()[3] == 11 and ss.ganhos()[1] == 6.5, str(ss.ganhos()))
        j.foco = "b9"
        tecla("Up")
        girar(.4)
        confere("música: seta muda a faixa", ss.ganhos()[9] == 3.5)
        j.ligar()
        girar(.4)
        tecla("Escape")
        confere("música: Esc fecha", not j.get_visible())
    finally:
        a.kill()
    sn.definir(versao="cor")
    a = subprocess.Popen([sys.executable, "-c", PLAYER, "tocador", "Um nome de música bem comprido para caber na janela", "Playing", ""])
    ss.mudar(ajuste="graves", ligado=True)
    j, girar, tecla = abrir_janela("musica")
    girar(1.5)
    foto(pasta, "musica-cor")
    a.kill()
    ss.mudar(ligado=False)
    sn.usar("sidera")


def modular(pasta):
    """Quadros que trocam de lugar e o que se faz no editor do Noctalia."""
    sn.usar("sidera")
    sn.padrao()
    antes = marcas()
    sn.usar("nanquim")
    sc.nmsg("config-set", "location.address", '"São Paulo"')
    time.sleep(1)
    sn.atualizar()

    def lidos():
        return sn.tomllib.loads(sn.SETTINGS.read_text())["lockscreen_widgets"]

    def por(caminho, v):
        ok = sc.nmsg("config-set", "lockscreen_widgets." + caminho, v)[0]
        time.sleep(.6)
        return ok
    sn.definir(bl_q1="musica")
    op = sn.opcoes()
    confere("modular: trocam de lugar", (op["bl_q1"], op["bl_q4"]) == ("musica", "clima"), str(op))
    confere("modular: recusa repetido", not sn.definir(bl_q2="avisos", bl_q3="avisos")[0] and sn.opcoes() == op)
    W = lidos()["widget"]
    confere("modular: a música foi para a esquerda e o clima para a direita", W["nq_disco"]["cx"] < 600 < W["nq_clima"]["cx"])
    sn.definir(bl_q1="clima", bl_q4="musica")
    pag = sc.cfg_get("lockscreen.wallpaper")
    confere("modular: o editor mexe na hora", por("widget.nq_hora.cx", "500.0") and por("widget.nq_sistema.cy", "300.0"))
    sn.atualizar()
    time.sleep(.5)
    W = lidos()["widget"]
    confere("modular: a posição fica", (W["nq_hora"]["cx"], W["nq_sistema"]["cy"]) == (500, 300))
    confere("modular: a página acompanha", sc.cfg_get("lockscreen.wallpaper") != pag)
    sn.definir(versao="cor")
    sn.usar("sidera")
    sn.usar("nanquim")
    W = lidos()["widget"]
    confere("modular: a posição sobrevive à outra versão e à ida ao Sidera", (W["nq_hora"]["cx"], W["nq_sistema"]["cy"]) == (500, 300))
    por("widget_order", json.dumps([i for i in lidos()["widget_order"] if i not in ("nq_data", "nq_avisos")]))
    sn.atualizar()
    op = sn.opcoes()
    confere("modular: apagar no editor desliga a opção", op["bl_data"] is False and op["bl_q3"] == "nada", str(op))
    sn.definir(bl_q3="sistema")
    confere("modular: mudou de quadro, esquece a posição antiga", lidos()["widget"]["nq_sistema"]["cy"] != 300 and lidos()["widget"]["nq_hora"]["cx"] == 500)
    confere("modular: voltar às posições", sn.bloqueio_posicoes()[0] and lidos()["widget"]["nq_hora"]["cx"] != 500 and sn.opcoes()["bl_q3"] == "sistema")
    sn.definir(bl_centro="papel", bl_q1="citacao")
    foto_pag = sc.cfg_get("lockscreen.wallpaper")
    confere("modular: papel de parede no centro", Path(foto_pag).is_file())
    if pasta:
        import shutil
        shutil.copy(foto_pag, pasta / "modular.png")
    p = subprocess.Popen([str(RAIZ / "bin/sidera-nanquim"), "editar-bloqueio"])
    time.sleep(3)
    cam = subprocess.run(["umbriel", "layers"], capture_output=True, text=True).stdout
    confere("modular: o editor abre", "lockscreen-widgets-editor" in cam and p.poll() is None, cam if "editor" not in cam else "")
    sc.nmsg("lockscreen-widgets-exit")
    try:
        confere("modular: o ajudante do editor termina", p.wait(12) == 0)
    except subprocess.TimeoutExpired:
        p.kill()
        confere("modular: o ajudante do editor termina", False)
    sc.nmsg("config-unset", "location.address")
    sn.usar("sidera")
    sn.padrao()
    d = [k for k, v in marcas().items() if antes.get(k) != v]
    print("arquivos diferentes:", d)
    antes_w = sn.tomllib.loads(sn.SETTINGS.read_text())
    confere("modular: nada do Nanquim fica no Sidera", "nq_" not in json.dumps(antes_w) and "nanquim" not in json.dumps(antes_w).lower())


def separar(pasta):
    """Cada parte liga sozinha e tem a própria versão; Janelas do app vale com o Nanquim em uso."""
    sn.usar("sidera")
    sn.padrao()
    antes = marcas()
    partes = ("barra", "paineis", "launcher", "janelas", "musica", "papeis", "bloqueio")

    def sinais():
        d = sn.tomllib.loads(sn.SETTINGS.read_text())
        u = sn.UMB_ARQ.read_text() if sn.UMB_ARQ.exists() else ""
        return {"barra": d.get("bar", {}).get("order") == ["nanquim"], "paineis": d.get("shell", {}).get("panel", {}).get("border_width") == 3,
                "launcher": sn.ROFI.exists(), "janelas": "corner_radius = 0" in u, "musica": "nanquim musica" in u,
                "papeis": "lua-de-nanquim" in json.dumps(d.get("wallpaper", {})), "bloqueio": "nq_" in json.dumps(d.get("lockscreen_widgets", {}))}
    sn.usar("nanquim")
    for so in partes:
        ok = sn.definir(**{f"usar_{p}": p == so for p in partes})[0]
        s = sinais()
        confere(f"separar: só {so}", ok and s == {p: p == so for p in partes}, str([p for p in partes if s[p] != (p == so)] or ""))
        confere(f"separar: umbriel aceita com só {so}", subprocess.run(["umbriel", "config", "validate"], capture_output=True).returncode == 0)
    sn.definir(**{f"usar_{p}": True for p in partes})
    r = sc.aplicar_ajustes("janelas", {"cantos": 14, "espaco": 20})
    raio = subprocess.run(["umbriel", "config", "get", "appearance.corner_radius"], capture_output=True, text=True).stdout.strip()
    confere("separar: Janelas do app vale no Nanquim", r[0] and raio == "14" and sc.ajustes_atuais("janelas")["cantos"] == 14, f"{r} {raio}")
    sn.definir(versao="cor")
    confere("separar: e fica ao trocar de versão", sc.ajustes_atuais("janelas")["cantos"] == 14)
    sn.definir(cantos="leves")
    confere("separar: escolher os cantos do estilo vale para as janelas", sc.ajustes_atuais("janelas")["cantos"] == 6)
    sc.aplicar_ajustes("janelas", {"espaco": 12})
    sn.definir(versao="pb", v_launcher="cor", v_papeis="cor", v_bloqueio="cor", v_musica="cor", cantos="retos")
    time.sleep(1)
    tema = subprocess.run(["rofi", "-theme", str(sc.CFG / "rofi/sidera.rasi"), *sc.rofi_do_estilo(), "-dump-theme"], capture_output=True, text=True)
    confere("separar: launcher na Colorida com a barra em Preto e branco", sn.cores(sn.opcoes() | {"versao": "cor"})["fundo"].lower() in sn.ROFI.read_text().lower()
            and sn.tema_pb() and tema.returncode == 0 and not tema.stderr.strip(), tema.stderr[:200])
    confere("separar: papel na Colorida", "colorida" in str(sc.papel_atual()), str(sc.papel_atual()))
    foto(pasta, "separar-misto")
    sn.definir(widgets=True)
    confere("separar: widgets da área de trabalho voltam", sn.tomllib.loads(sn.SETTINGS.read_text()).get("desktop_widgets", {}).get("enabled") is not False)
    sn.padrao()
    sn.usar("sidera")
    igual("separar: volta ao Sidera idêntica", antes)


def bloqueio(pasta):
    """Trava, erra a senha, acerta a senha, com os quadros vivos trocando no meio. Chamado pela bloqueio.sh (PAM de mentira)."""
    import teclado
    if "certa" not in "".join(p.read_text() for p in Path("/etc/pam.d").glob("login")) and "confere" not in Path("/etc/pam.d/login").read_text():
        sys.exit("rode pela bloqueio.sh: fora dela, a senha errada contaria na sua conta")

    def travada():
        return json.loads(sc.nmsg("status")[1])["locked"]

    def espera(v, s=6):
        fim = time.monotonic() + s
        while travada() != v and time.monotonic() < fim:
            time.sleep(.1)
        return travada() == v

    def vivo(nome):
        return sc._noctalia_tabela("lockscreen_widgets")["widget"][f"nq_{nome}"]["settings"]["image_path"]
    sn.usar("sidera")
    sn.padrao()
    antes = marcas()
    sm.em("bloqueio")
    for versao in [v for v in ("pb", "cor") if os.environ.get("VERSAO", v) == v]:      # uma de cada vez, para rodar em paralelo
        sn.usar("nanquim")
        if versao == "cor":                                 # uma cidade qualquer, só na sessão isolada, para ver a previsão
            sc.nmsg("config-set", "location.address", '"São Paulo"')
            time.sleep(4)
        sn.definir(versao=versao, bl_oculto=versao == "pb")
        time.sleep(1)
        k = teclado.Teclado()
        sc.nmsg("session", "lock")
        confere(f"bloqueio {versao}: trava", espera(True))
        time.sleep(2)
        confere(f"bloqueio {versao}: quadros vivos", "sistema-" in vivo("sistema") and "avisos-" in vivo("avisos") and "disco-" in vivo("disco"), vivo("sistema"))
        foto(pasta, f"bloqueio-{versao}")
        k.digita("cer")
        v = vivo("avisos")
        subprocess.run(["notify-send", "-a", "AyuGram", "Ana", "Você vem hoje?"], check=False)
        time.sleep(1.5)
        confere(f"bloqueio {versao}: aviso aparece com a tela travada", vivo("avisos") != v)
        foto(pasta, f"bloqueio-{versao}-digitando")
        k.digita("ta\n")
        confere(f"bloqueio {versao}: a senha digitada sobrevive à troca dos quadros e abre", espera(False))
        time.sleep(1.5)
        confere(f"bloqueio {versao}: figuras apagadas ao abrir", vivo("avisos").endswith("vazio.png") and not list((Path(os.environ["XDG_RUNTIME_DIR"]) / "sidera-nanquim-bloqueio").glob("*.png")))
        sc.nmsg("session", "lock")
        espera(True)
        time.sleep(1.5)
        k.tecla("CAPS")
        foto(pasta, f"bloqueio-{versao}-caps")
        k.tecla("CAPS")
        k.digita("errada\n")
        confere(f"bloqueio {versao}: recusa a senha errada", not espera(False, 2.5))
        foto(pasta, f"bloqueio-{versao}-errada")
        k.digita("certa\n")
        confere(f"bloqueio {versao}: abre depois do erro", espera(False))
    sn.definir(bl_q1="musica", bl_q2="avisos", bl_q3="citacao", bl_centro="papel")
    time.sleep(1)
    sc.nmsg("session", "lock")
    espera(True)
    time.sleep(2.5)
    foto(pasta, f"bloqueio-trocado-{os.environ.get('VERSAO', '')}")
    k.digita("certa\n")
    confere("bloqueio: com os quadros trocados, a senha abre", espera(False))
    # os quadros falham por inteiro: a senha tem de funcionar
    sn.definir(bl_q1="nada")
    subprocess.run(["chmod", "000", str(Path(os.environ["XDG_RUNTIME_DIR"]) / "sidera-nanquim-bloqueio")], check=False)
    sc.nmsg("session", "lock")
    espera(True)
    time.sleep(1.5)
    foto(pasta, "bloqueio-sem-ajudante")
    k.digita("certa\n")
    confere("bloqueio: sem os quadros vivos, a senha abre igual", espera(False))
    subprocess.run(["chmod", "700", str(Path(os.environ["XDG_RUNTIME_DIR"]) / "sidera-nanquim-bloqueio")], check=False)
    sn.usar("sidera")
    sc.nmsg("config-set", "location.address", '""')
    for _ in range(1):
        igual("bloqueio: volta ao Sidera idêntica", {k: v for k, v in antes.items() if "settings.toml" not in k} | {k: v for k, v in marcas().items() if "settings.toml" in k})


def boot(pasta):
    """A opção Tela de boot, com Plymouth e pkexec de mentira: nada daqui chega ao boot do computador."""
    d = Path(os.environ["XDG_RUNTIME_DIR"]) / "boot-falso"
    d.mkdir(exist_ok=True)
    tema, pedidos, resposta = d / "tema", d / "pedidos", d / "resposta"
    tema.write_text("bgrt")
    pedidos.write_text("")
    resposta.write_text("0")
    falsos = {"plymouth-set-default-theme": f'cat "{tema}"', "dracut": "exit 9", "dnf": "exit 9",
              "pkexec": f'echo "$3 $4" >> "{pedidos}"; r=$(cat "{resposta}"); [ "$r" = 0 ] || exit "$r"; [ "$3" = voltar ] && printf bgrt > "{tema}" || printf %s "$4" > "{tema}"'}
    for n, c in falsos.items():
        (d / n).write_text(f"#!/bin/bash\n{c}\n")
        (d / n).chmod(0o755)
    os.environ["PATH"] = f"{d}:{os.environ['PATH']}"
    import shutil
    if shutil.which("pkexec") != str(d / "pkexec"):
        sys.exit("o pkexec de mentira não entrou no lugar: parei")

    def pediu():
        r = pedidos.read_text().split("\n")[:-1]
        pedidos.write_text("")
        return [x.strip() for x in r]
    sn.usar("sidera")
    sn.padrao()
    s = sc.boot_status()
    confere("boot: sem escolha, vale a que está em uso", s["escolha"] == "sistema" and not s["pendente"], str(s))
    for k in ("nanquim-pb", "nanquim-cor", "sidera", "sistema"):
        ok, msg = sc.boot_aplicar(k)
        quer = {"sistema": "voltar", "sidera": f"aplicar {sc.boot_alvo('sidera')}"}.get(k, f"aplicar sidera-{k}")
        confere(f"boot: {k}", ok and pediu() == [quer] and sc.boot_status()["escolha"] == k and not sc.boot_status()["pendente"], msg)
    sc.boot_aplicar("tema")
    confere("boot: acompanhar, com o Sidera em uso", tema.read_text() == sc.boot_alvo("sidera"))
    pediu()
    ok, msg = sn.usar("nanquim")
    confere("boot: trocar o estilo avisa e não mexe no boot", ok and "Tela de boot" in msg and not pediu() and sc.boot_status()["pendente"], msg)
    resposta.write_text("126")
    confere("boot: senha cancelada, nada muda", not sc.boot_aplicar("nanquim-pb")[0] and sc.boot_status()["escolha"] == "tema")
    resposta.write_text("1")
    confere("boot: falhou, a escolha de antes continua", not sc.boot_aplicar("sistema")[0] and sc.boot_status()["escolha"] == "tema")
    resposta.write_text("0")
    pediu()
    sc.boot_aplicar("tema")
    confere("boot: acompanha o Nanquim", pediu() == ["aplicar sidera-nanquim-" + ("pb" if sn.tema_pb() else "cor")] and not sc.boot_status()["pendente"])
    ok, msg = sn.definir(versao="cor" if sn.tema_pb() else "pb")
    confere("boot: trocar a versão avisa", ok and "Tela de boot" in msg and not pediu(), msg)
    sc.boot_aplicar("tema")
    pediu()
    ok, msg = sc.boot_aplicar("tema")
    confere("boot: já é essa, não pede senha", ok and not pediu(), msg)
    sc.boot_aplicar("sidera")
    confere("boot: escolha fixa não avisa ao trocar o tema", "Tela de boot" not in sn.usar("sidera")[1] + sn.usar("nanquim")[1])
    sn.usar("sidera")


if __name__ == "__main__":
    quais = [x for x in sys.argv[1:] if x in ("troca", "opcoes", "app", "papeis", "musica", "bloqueio", "paletas", "modular", "separar", "boot", "lados")]
    if {"papeis", "musica"} & set(quais) and "layer-shell" not in os.environ.get("LD_PRELOAD", ""):
        os.execve(sys.executable, [sys.executable, *sys.argv], dict(os.environ, LD_PRELOAD="/usr/lib64/libgtk4-layer-shell.so.0"))
    pasta = next((Path(x) for x in sys.argv[1:] if x not in quais), None)
    pasta and pasta.mkdir(parents=True, exist_ok=True)
    for q in quais or ("troca", "opcoes", "app"):
        globals()[q](pasta)
    sys.exit(f"{len(telas.erros)} falha(s): " + "; ".join(telas.erros) if telas.erros else 0)
