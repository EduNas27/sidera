#!/usr/bin/env python3
"""Abre todas as telas do app e da TUI na sessão isolada e usa os controles. Uso: sessao.sh python3 telas.py app|papeis|movimento|video|monitores|idioma|tui [PASTA dos prints]
papeis = a seção Papéis da Vésper do app; movimento = animação e troca automática; video = vídeo na área de trabalho (precisa do mpvpaper no PATH); monitores = dois, um em pé; as partes não dependem uma da outra e podem rodar ao mesmo tempo."""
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
import sidera_papeis_livre as spl  # noqa: E402
import sidera_papeis_troca as spt  # noqa: E402
import sidera_papeis_vivo as spv  # noqa: E402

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


def abrir_app(pasta, secao):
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
    j = m.Janela(a, secao)
    j.present()
    girar(1)
    return m, j, girar, foto


def papeis(pasta):
    m, j, girar, foto = abrir_app(pasta, "aparencia")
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
    confere("papéis: troca guardada", v == {"roupa": "nerd", "cabelo": "longo", "expressao": "feliz", "texto": "Oi"} and s.restaurar_modelo.get_visible(), v)
    confere("papéis: a roupa traz os óculos", sp.acessorios_da(sp._camada(sp.modelo("luar")["camadas"], "vesper"), sp.catalogo()) == ["oculos_redondos"])
    s.trocar(cabelo="curto")
    girar(1.2)
    v = sp.modelo("luar")
    confere("papéis: cabelo curto", sp.corpo_da(sp._camada(v["camadas"], "vesper"), sp.catalogo()) == "corpos/curto_nerd.webp")
    foto("papeis-trocado")
    bloq = sp._bloqueio_agora()
    s.usar_bloqueio()
    girar(3)
    agora = sp._bloqueio_agora()
    confere("bloqueio: usa o modelo", Path(agora["wallpaper"]).name.startswith("bloqueio-luar-") and sc.tamanho_imagem(Path(agora["wallpaper"])) == sp.telas()[0][1:], agora)
    confere("bloqueio: área de trabalho não muda", sc.nmsg("wallpaper-get")[1] == antes)
    confere("bloqueio: estilo não muda", "constelacao_hora" in str(sc._noctalia_tabela("lockscreen_widgets")["widget_order"]) or sc.bloqueio_conf()["estilo"] == "atual")
    s.usar()
    girar(3)
    confere("bloqueio: trocar a área de trabalho não apaga o fundo dele", Path(agora["wallpaper"]).is_file())
    s.voltar()
    girar(2)
    s.voltar_bloqueio()
    girar(2)
    confere("bloqueio: volta ao de antes", sp._bloqueio_agora() == bloq, sp._bloqueio_agora())
    s.original()
    confere("papéis: volta ao original", not sp.mudou("luar"))
    livre(m, j, s, girar, foto)


def monitores(pasta):
    """Papel e animação com um segundo monitor em pé, ligado e desligado no meio."""
    import json
    confere("monitores: liga o segundo", subprocess.run(["umbriel", "output-create", "EM-PE", "1080x1920"], check=False).returncode == 0)
    time.sleep(2)
    um, dois = "HEADLESS-1", "EM-PE"
    papel = lambda n: Path(sc.nmsg("wallpaper-get", n)[1]).name  # noqa: E731
    confere("monitores: os dois aparecem", {n: (w, h) for n, w, h in sp.telas()} == {um: (1920, 1080), dois: (1080, 1920)}, sp.telas())
    confere("monitores: usar em todos", sp.usar("moldura")[0] and papel(um).startswith("moldura-1920x1080") and papel(dois).startswith("moldura-1080x1920"), papel(dois))
    fica = papel(um)
    confere("monitores: usar só em um", sp.usar("luar", dois)[0] and papel(dois).startswith("luar-1080x1920") and papel(um) == fica)
    confere("monitores: voltar", sp.voltar()[0] and papel(dois).startswith("moldura-1080x1920"))
    sp.usar("luar", dois)
    spv.mudar(nivel="completa")
    time.sleep(5)
    camadas = lambda: {c["output"] for c in json.loads(sc.run("umbriel", "layers", "--json")[1]) if c["namespace"] == "sidera-papel-vivo" and c["mapped"]}  # noqa: E731
    confere("monitores: anima nos dois", camadas() == {um, dois} and spv.estado() == "Animando agora.", camadas())
    if pasta:
        for n in (um, dois):
            subprocess.run(["grim", "-o", n, str(pasta / f"monitor-{n}.png")], check=False)
    m, j, girar, _ = abrir_app(None, "papeis_vesper")
    s = j.secoes["papeis_vesper"]
    confere("monitores: o app deixa escolher", s.monitor is not None and s.monitor.get_model().get_n_items() == 3)
    j.close()
    girar(.5)
    subprocess.run(["umbriel", "output-destroy", dois], check=False)
    time.sleep(2)
    p = spv._processos["vivo"]
    confere("monitores: desligar um não derruba", p.poll() is None and camadas() == {um}, camadas())
    subprocess.run(["umbriel", "output-create", "EM-PE", "1080x1920"], check=False)
    time.sleep(1)
    sp.usar("luar", dois)
    time.sleep(6)
    confere("monitores: ligado no meio também anima", camadas() == {um, dois}, camadas())
    subprocess.run(["umbriel", "output-destroy", dois], check=False)
    time.sleep(1.5)
    confere("monitores: voltar sem o segundo", sp.voltar()[0] and papel(um) == fica)
    spv.mudar(nivel="parado")


def movimento(pasta):
    """Animação e troca automática, pela aba Movimento."""
    import datetime as dt
    teste = Path(os.environ["SIDERA_TESTE"])
    bateria = teste / "bateria"
    os.environ["SIDERA_VIVO_BATERIA"] = str(bateria)
    sp.usar("moldura")
    m, j, girar, foto = abrir_app(pasta, "papeis_vesper")
    s = j.secoes["papeis_vesper"]
    s.rolar_ate("papeis_movimento")
    girar(.5)
    confere("movimento: a busca abre a aba", s.aba == "movimento")
    confere("movimento: de fábrica, nenhum processo", not spv._processos and spv.conf()["nivel"] == "parado" and not spt.ligada())

    def linhas(tipo, w=None):
        w = w or s.folha
        r, f = [w] if isinstance(w, tipo) else [], w.get_first_child()
        while f:
            r += linhas(tipo, f)
            f = f.get_next_sibling()
        return r

    def cpu(pid):
        f = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return (int(f[11]) + int(f[12])) / os.sysconf("SC_CLK_TCK")

    def uso(pid, t=2.5):
        a = cpu(pid)
        girar(t)
        return round((cpu(pid) - a) / t * 100, 1)
    nivel = next(x for x in linhas(m.Adw.ComboRow) if x.get_title() == "Movimento")
    nivel.set_selected(2)
    girar(5)
    j.set_visible(False)
    girar(1)
    foto("movimento-a")
    girar(1.5)
    foto("movimento-b")
    pid = spv._processos["vivo"].pid
    confere("movimento: anima", spv.estado() == "Animando agora.", spv.estado())
    u = uso(pid)
    confere("movimento: gasta pouco", 0 < u < 15, f"{u}% de um núcleo")
    bateria.write_text("x")
    girar(1)
    confere("movimento: para na bateria", "bateria" in spv.estado() and uso(pid) < .5, spv.estado())
    bateria.unlink()
    girar(1)
    k = subprocess.Popen(["kitty", "--start-as=fullscreen", "sleep", "60"], stderr=subprocess.DEVNULL)
    girar(2.5)
    confere("movimento: para em tela cheia", "janela" in spv.estado() and uso(pid) < .5, spv.estado())
    k.terminate()
    k.wait()
    k = subprocess.Popen(["kitty", "sleep", "60"], stderr=subprocess.DEVNULL)
    girar(2)
    confere("movimento: janela pequena não para", spv.estado() == "Animando agora.", spv.estado())
    subprocess.run(["umbriel", "msg", "window-toggle-maximize"], check=False)
    girar(1.5)
    confere("movimento: para com a tela coberta", "janela" in spv.estado(), spv.estado())
    k.terminate()
    k.wait()
    j.set_visible(True)
    girar(1)
    foto("movimento-aba")
    # troca automática, pela tela
    antes = sc.nmsg("wallpaper-get")[1]
    data = next(x for x in linhas(m.Adw.ExpanderRow) if x.get_title() == spt.NOMES["data"])
    hoje = f"{dt.date.today():%d/%m}"
    s.regra("data", regras=[{"de": hoje, "ate": hoje, "qual": "duas"}], refazer=True)
    girar(2)
    data = next(x for x in linhas(m.Adw.ExpanderRow) if x.get_title() == spt.NOMES["data"])
    data.set_enable_expansion(True)
    girar(4)
    agora = lambda: Path(sc.nmsg("wallpaper-get")[1]).name  # noqa: E731
    confere("troca: por data aplica", agora().startswith("duas-"), agora())
    sp.usar("lado_b")
    spt.aplicar()
    confere("troca: a escolha à mão fica", agora().startswith("lado_b-"), agora())
    sp.voltar()
    amanha = dt.datetime.now() + dt.timedelta(days=1)
    spt.aplicar(amanha)
    confere("troca: no fim volta o de antes", sc.nmsg("wallpaper-get")[1] == antes, agora())
    s.rolar_ate("papeis_vesper")
    girar(.5)
    s.rolar_ate("papeis_movimento")
    girar(1)
    s.get_vadjustment().set_value(9999)
    foto("movimento-troca")
    spt.mudar("data", ligada=False)
    sc.nmsg("session", "lock")
    girar(3)
    confere("movimento: para com a tela bloqueada", "bloqueada" in spv.estado(), spv.estado())
    ok, _ = spv.mudar(nivel="parado")
    confere("movimento: desligar encerra o processo", ok and not spv._processos and not Path(f"/proc/{pid}").exists())


def linhas_de(w, tipo):
    r, f = [w] if isinstance(w, tipo) else [], w.get_first_child()
    while f:
        r += linhas_de(f, tipo)
        f = f.get_next_sibling()
    return r


def video(pasta):
    """Vídeo na área de trabalho: guardar, tocar, pausar, trocar, som, segundo monitor e desligar."""
    import json
    import socket
    teste = Path(os.environ["SIDERA_TESTE"])
    bateria = teste / "bateria"
    os.environ["SIDERA_VIVO_BATERIA"] = str(bateria)
    if not spv.tem_mpvpaper():
        return confere("vídeo: mpvpaper no PATH", False)
    for n, cor in (("um", "red"), ("dois", "blue")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={cor}:s=640x360:r=30:d=4", "-f", "lavfi", "-i", "anullsrc=d=4", "-shortest", str(teste / f"{n}.mp4")], check=True)
    (teste / "falso.mp4").write_text("x")
    confere("vídeo: recusa o que não é vídeo", not spv.importar_video(teste / "falso.mp4")[0] and not spv.importar_video(teste / "nada.mp4")[0])
    confere("vídeo: guarda", spv.importar_video(teste / "um.mp4")[0] and spv.importar_video(teste / "dois.mp4")[0] and spv.importar_video(teste / "um.mp4")[0])
    lista = {n: a for a, n in spv.videos()}
    confere("vídeo: nome repetido não apaga o outro", {"um", "dois", "um 2"} <= set(lista), list(lista))
    m, j, girar, foto = abrir_app(pasta, "papeis_animados")
    s = j.secoes["papeis_animados"]
    girar(1.5)
    barra = next(r for r in linhas_de(j, m.Gtk.ListBoxRow) if getattr(r, "chave", "") == "terminal")
    barra.grab_focus()
    foto("video-aba")
    s.get_vadjustment().set_value(9999)
    foto("video-aba-fim")
    def nomes():
        mod = next(r for r in linhas_de(s, m.Adw.ComboRow) if r.get_title() == "Vídeo").get_model()
        return [mod.get_string(i) for i in range(mod.get_n_items())]
    subprocess.run(["cp", str(teste / "um.mp4"), str(teste / "novo.mp4")], check=True)
    s.executar(lambda: spv.importar_video(teste / "novo.mp4"))
    girar(2)
    confere("vídeo: o adicionado aparece na lista", "novo" in nomes(), nomes())
    subprocess.run(["cp", str(teste / "um.mp4"), str(spv.VIDEOS / "copiado.mp4")], check=True)
    girar(2)
    confere("vídeo: o copiado para a pasta aparece", "copiado" in nomes() and "copiado" in [p.get_alternative_text() for p in linhas_de(s, m.Gtk.Picture)], nomes())
    (spv.VIDEOS / "copiado.mp4").unlink()
    girar(2)
    confere("vídeo: o que sai some da lista", "copiado" not in nomes(), nomes())
    s.executar(lambda: spv.mudar(video=lista["um"]))
    girar(5)

    def pergunta(o, tela="HEADLESS-1"):
        with socket.socket(socket.AF_UNIX) as c:
            c.settimeout(2)
            c.connect(str(next(spv.ESTADO.parent.glob(f"sidera-video-{tela}-*.sock"))))
            c.sendall(json.dumps({"command": ["get_property", o]}).encode() + b"\n")
            return next(d["data"] for d in map(json.loads, c.makefile()) if "error" in d)

    def cor():
        from PIL import Image
        subprocess.run(["grim", "-g", "900,500 8x8", str(teste / "c.png")], check=False)
        return Image.open(teste / "c.png").convert("RGB").getpixel((4, 4))
    camadas = lambda: [c["output"] for c in json.loads(sc.run("umbriel", "layers", "--json")[1]) if c["namespace"] == "mpvpaper"]  # noqa: E731
    j.set_visible(False)
    girar(1)
    c = cor()
    confere("vídeo: aparece na tela", c[0] > 200 and c[2] < 60, c)
    confere("vídeo: toca", spv.estado() == "Tocando o vídeo agora." and pergunta("pause") is False, spv.estado())
    confere("vídeo: mudo de fábrica", not pergunta("aid"))
    bateria.write_text("x")
    girar(1)
    confere("vídeo: pausa na bateria", "bateria" in spv.estado() and pergunta("pause") is True, spv.estado())
    bateria.unlink()
    girar(1)
    confere("vídeo: volta na tomada", pergunta("pause") is False)
    k = subprocess.Popen(["kitty", "--start-as=fullscreen", "sleep", "60"], stderr=subprocess.DEVNULL)
    girar(2.5)
    confere("vídeo: pausa em tela cheia", pergunta("pause") is True, spv.estado())
    spv.mudar(janelas="sempre")
    girar(1.5)
    confere("vídeo: continuar sempre vale em tela cheia", pergunta("pause") is False, spv.estado())
    spv.mudar(janelas="manter")
    girar(1.5)
    confere("vídeo: continuar menos em tela cheia", pergunta("pause") is True, spv.estado())
    k.terminate()
    k.wait()
    girar(1)
    confere("vídeo: volta sem a janela", pergunta("pause") is False)
    k = subprocess.Popen(["kitty", "sleep", "60"], stderr=subprocess.DEVNULL)
    girar(2)
    subprocess.run(["umbriel", "msg", "window-toggle-maximize"], check=False)
    girar(1.5)
    confere("vídeo: continua com janela cobrindo", pergunta("pause") is False, spv.estado())
    spv.mudar(janelas="parar")
    girar(1.5)
    confere("vídeo: parar volta a pausar", pergunta("pause") is True, spv.estado())
    k.terminate()
    k.wait()
    girar(1)
    sc.nmsg("wallpaper-set", sc.nmsg("wallpaper-get")[1])
    spv.mudar(video=lista["dois"])
    girar(3)
    c = cor()
    confere("vídeo: troca sem sobrar o antigo", c[2] > 200 and c[0] < 60 and len(camadas()) == 1, (c, camadas()))
    spv.mudar(som=True)
    girar(3)
    confere("vídeo: liga o som", bool(pergunta("aid")) and len(camadas()) == 1)
    subprocess.run(["umbriel", "output-create", "EM-PE", "1080x1920"], check=False)
    girar(5.5)
    confere("vídeo: dois monitores, um som", sorted(camadas()) == ["EM-PE", "HEADLESS-1"] and bool(pergunta("aid")) and not pergunta("aid", "EM-PE"), camadas())
    subprocess.run(["umbriel", "output-destroy", "EM-PE"], check=False)
    girar(2)
    confere("vídeo: tirar um monitor não derruba", camadas() == ["HEADLESS-1"] and spv._processos["vivo"].poll() is None, camadas())
    real = sc.run
    sc.run = lambda *a, **k: (Path(a[2]).unlink(), (True, ""))[1] if a[:2] == ("gio", "trash") else real(*a, **k)      # /tmp não tem lixeira
    ok, _ = spv.apagar_video(lista["dois"])
    sc.run = real
    girar(1.5)
    confere("vídeo: apagar o que está em uso desliga", ok and not spv.conf()["video"] and not camadas() and not Path(lista["dois"]).exists() and not spv._processos, camadas())
    ruim = spv.VIDEOS / "ruim.mp4"
    ruim.write_text("x")
    spv.mudar(video=str(ruim))
    girar(6)
    confere("vídeo: arquivo estragado tem aviso", "não consegui abrir" in spv.estado() and not camadas(), spv.estado())
    girar(1)
    confere("vídeo: nenhum mpvpaper esquecido", not sc.run("pgrep", "-f", f"mpvpaper.*{teste}")[0])
    spv.mudar(video="")
    girar(1)
    confere("vídeo: desligar encerra tudo", not camadas() and not spv._processos)


def livre(m, j, s, girar, foto):
    tela = sp.telas()[0][0]
    s.abrir_livre(spl.de_modelo("luar"))
    girar(2)
    L = s.livre
    e, P = L.e, L.palco
    confere("livre: abre com prévia", s.aba == "livre" and P.tex is not None and e.atual["tipo"] == "vesper", (P.get_width(), P.get_height()))
    confere("livre: marca a barra", any(n == "barra" for n, _ in L.cobertas), [n for n, _ in L.cobertas])
    foto("livre")
    L.b_areas.set_selected(1)
    girar(1)
    confere("livre: mostra o que o bloqueio cobre", {"relógio", "senha"} <= {n for n, _ in L.cobertas}, [n for n, _ in L.cobertas])
    foto("livre-bloqueio")
    L.b_areas.set_selected(0)
    girar(.5)
    x, y, w, h = e.caixa()
    cx, cy = (x + w / 2) / P.m, (y + h * .3) / P.m
    passos = len(e.antes)
    P.comeca(None, cx, cy)
    for d in range(1, 13):
        P.arrasta(None, -d * 5, 0)
        girar(.02)
    P.solta()
    nx, ny, *_ = e.caixa()
    confere("livre: arrastar move na escala do monitor", abs(nx - x + 60 * P.m) <= 8 * P.m and ny == y, (x, nx, round(P.m, 2)))
    confere("livre: um arraste = um desfazer", len(e.antes) == passos + 1)
    W2 = e.W / 2 / P.m
    P.comeca(None, (nx + w / 2) / P.m, cy)
    P.arrasta(None, W2 - (nx + w / 2) / P.m + 3, 0)
    girar(.2)
    confere("livre: gruda no centro com guia", any(g[0] == "v" for g in P.guias) and abs(e.caixa()[0] + w / 2 - e.W / 2) <= 1, P.guias)
    foto("livre-guia")
    P.solta()
    antes = e.caixa()
    ax, ay = P.alcas()[0]
    P.comeca(None, ax, ay)
    P.arrasta(None, 40, 60)
    P.solta()
    agora = e.caixa()
    confere("livre: canto muda o tamanho e o oposto fica", agora[2] < antes[2] and abs(agora[0] + agora[2] - antes[0] - antes[2]) <= 2 and abs(agora[1] + agora[3] - antes[1] - antes[3]) <= 2, (antes, agora))
    x = e.caixa()[0]
    P.tecla("Right", m.Gdk.ModifierType(0))
    um = e.caixa()[0]
    P.tecla("Right", m.Gdk.ModifierType.SHIFT_MASK)
    confere("livre: setas andam 1 e 10", (um - x, e.caixa()[0] - um) == (1, 10), (x, um, e.caixa()[0]))
    L.fazer(lambda: e.mover(0, -400))
    girar(1.2)
    r = L.recados.get_first_child()
    confere("livre: avisa que está solta", r is not None and e.solta())
    foto("livre-solta")
    L.fazer(e.encostar)
    girar(.8)
    confere("livre: encostar resolve", not e.solta() and L.recados.get_first_child() is None)
    for t, nome in spl.tipos():
        if t != "imagem":
            L.adicionar(t)
            girar(.15)
            confere(f"livre: adiciona {nome}", e.atual["tipo"] == ("vesper" if t == "chibi" else t) and L.controles.get_first_child() is not None)
    girar(1)
    confere("livre: lista acompanha", L.lista.get_selected_row() is not None and L.lista.get_selected_row().indice == e.sel)
    while e.antes:
        L.passo(e.desfazer)
    girar(1)
    confere("livre: desfaz tudo", not e.sujo and [c["tipo"] for c in e.camadas] == [c["tipo"] for c in sp.modelo("luar")["camadas"]])
    L.selecionar(next(i for i, c in enumerate(e.camadas) if c["tipo"] == "texto"))
    L.mudar("texto", "Boa noite")
    L.mudar("giro", -8)
    L.selecionar(0)
    girar(.8)
    foto("livre-ceu")
    j.set_default_size(1500, 860)
    girar(1)
    foto("livre-grande")
    j.set_default_size(1040, 680)
    L.selecionar(next(i for i, c in enumerate(e.camadas) if c["tipo"] == "vesper"))
    s.get_vadjustment().set_value(9999)
    foto("livre-controles")
    L.mudar("roupa", "natal", refaz=True)
    L.nome.set_text("Teste livre")
    L.guardar()
    girar(.5)
    confere("livre: guarda em Meus", [n for _, n in spl.meus()] == ["Teste livre"] and not e.sujo)
    antes = sc.nmsg("wallpaper-get", tela)[1]
    s.usar()
    girar(3)
    agora = Path(sc.nmsg("wallpaper-get", tela)[1])
    confere("livre: usa na resolução do monitor", agora.name.startswith(e.ident) and sc.tamanho_imagem(agora) == (e.W, e.H), agora.name)
    j.set_visible(False)
    foto("area-livre")
    j.set_visible(True)
    s.voltar()
    girar(2)
    confere("livre: volta ao de antes", sc.nmsg("wallpaper-get", tela)[1] == antes)
    s.nos_meus(spl.duplicar, e.ident)
    girar(2)
    confere("meus: mostra os dois", len(s.quadros) == 2 and all(q.get_paintable() for q in s.quadros.values()))
    foto("meus")
    s.nos_meus(spl.renomear, e.ident, "Outro nome")
    confere("meus: renomeia", "Outro nome" in dict(spl.meus()).values())
    copia = next(i for i, n in spl.meus() if n != "Outro nome")
    type(s).edicao = None                                 # como fechar e abrir o app
    s.abrir_aba("livre")
    girar(1)
    confere("livre: reabre o que estava aberto", s.edicao.p["nome"] == "Outro nome" and not s.edicao.sujo and any(c.get("roupa") == "natal" for c in s.edicao.camadas))
    d = spl.abrir(copia)
    d["camadas"].insert(1, {"tipo": "imagem", "arquivo": "/nao/existe.png"})
    spl.gravar(d, copia)
    s.abrir_meu(copia)
    girar(1.5)
    confere("livre: arquivo que sumiu só avisa", s.edicao.ident == copia and s.livre.palco.tex is not None and s.livre.recados.get_first_child() is not None)
    s.nos_meus(spl.apagar, copia)
    confere("meus: apaga", copia not in dict(spl.meus()))
    j.buscar("nebulosa")
    confere("busca acha o Livre", any(i["ancora"] == "papeis_livre" for i in j.res_itens))
    j.ir_para("papeis_vesper", "papeis_meus")
    girar(.5)
    confere("busca abre a aba certa", s.aba == "meus")
    s.usar_bloqueio(e.ident)
    girar(3)
    confere("meus: usa no bloqueio", Path(sc.cfg_get("lockscreen.wallpaper")).name.startswith(f"bloqueio-{e.ident}"))
    sc.nmsg("session", "lock")                            # por último: com a tela bloqueada, o app não desenha mais
    girar(2.5)
    foto("bloqueado")


def app(pasta):
    m, j, girar, foto = abrir_app(pasta, "aparencia")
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


def idioma(pasta):
    """Escolhe uma língua pelos ajustes (inglês, ou a de SIDERA_LINGUA) e abre todas as seções: os textos trocam e nenhuma tela quebra."""
    sl, cod = sc.sl, os.environ.get("SIDERA_LINGUA", "en")
    confere("idioma: nasce em português", sl.escolhida() == "pt" or sc.aplicar_ajustes("idioma", {"idioma": "pt"})[0])
    confere("idioma: língua que não existe é recusada", not sl.definir("xx"))
    ok, msg = sc.aplicar_ajustes("idioma", {"idioma": cod})
    sc._LIDO.clear()
    confere("idioma: grava", ok and sl.escolhida() == cod and sc.ajustes_atuais("idioma")["idioma"] == cod, msg)
    sl._lingua = None
    m, j, girar, foto = abrir_app(pasta, "aparencia")
    Gtk = m.Gtk

    def textos(w):
        r = [w.get_label()] if isinstance(w, Gtk.Label) else []
        f = w.get_first_child()
        while f:
            r += textos(f)
            f = f.get_next_sibling()
        return [t for t in r if t]
    for k, cls in m.SECOES:
        try:
            j.selecionar(k)
            j.mostrar(k)
            girar(.7)
            t = textos(j.secoes[k])
            confere(f"idioma: {k}", sl.tr(cls.TITULO) in " ".join(t) or len(t) > 3, f"{len(t)} textos")
            (Path(os.environ["SIDERA_TESTE"]).parent / "sidera-idioma.txt").open("a").write("\n".join(t) + "\n") if os.environ.get("SIDERA_LISTAR") else None
        except Exception as e:                           # noqa: BLE001
            confere(f"idioma: {k}", False, repr(e)[:200])
        if k in ("aparencia", "janelas", "sistema", "ajuda", "barra", "digital"):
            foto("idioma-" + k)
    j.busca.set_text(sl.tr("Papel de parede").lower())
    j.buscar(sl.tr("Papel de parede").lower())
    girar(.5)
    confere("idioma: busca na língua escolhida", len(j.res_itens) > 2, len(j.res_itens))
    j.buscar("papel de parede")
    confere("idioma: busca em português também", len(j.res_itens) > 2, len(j.res_itens))
    foto("idioma-busca")
    confere("idioma: atalhos na Ajuda", any(g == sl.tr("Janelas") != "Janelas" for g, _, _ in sc.lista_ajuda()))
    sc.aplicar_ajustes("idioma", {"idioma": "pt"})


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
        arq = Path(os.environ["SIDERA_TESTE"]) / "tui.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=64x36:d=1", str(arq)], check=True)
        a.push_screen(m.PapeisAnimados())
        await p.pause()
        t = a.screen
        t.query_one("#pa-arquivo").value = str(arq)
        t.query_one("#pa-importar").press()
        await p.pause()
        await p.pause()
        confere("tui vídeo: guarda e lista", "tui" in dict((n, a) for a, n in spv.videos()) and t.query_one("#pa-arquivo").value == "")
        t.query_one("#pa-som").press()
        await p.pause()
        await p.pause()
        confere("tui vídeo: aparece na lista", "tui" in [n for n, _ in t.lista])
        t.query_one("#pa-janelas").value = "manter"
        await p.pause()
        await p.pause()
        confere("tui vídeo: janela na frente", spv.conf()["janelas"] == "manter")
        confere("tui vídeo: som", spv.conf()["som"] and sc.sl.tr("Som: ligado").split()[-1] in str(t.query_one("#pa-som").label))
        a.pop_screen()
        await p.pause()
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
        fundo = sc.cfg_get("lockscreen.wallpaper")
        t.query_one("#pv-cabelo").value = "curto"
        t.bloqueio()
        confere("tui papéis: usa no bloqueio, cabelo curto", "bloqueio-natal-" in sc.cfg_get("lockscreen.wallpaper") and sp.escolhas("natal")["cabelo"] == "curto")
        t.volta_bloqueio()
        confere("tui papéis: volta o bloqueio", sc.cfg_get("lockscreen.wallpaper") == fundo)
        t.voltar()
        confere("tui papéis: volta", sc.nmsg("wallpaper-get")[1] == antes)
        if pasta:
            a.save_screenshot(str(pasta / "tui-papeis.svg"))
        t.query_one("#pv-original").press()
        t.livre()
        await p.pause()
        await p.pause()
        t = a.screen
        e = t.e
        confere("tui livre: abre o modelo", isinstance(t, m.PapelLivre) and len(t.query_one("#lista")) == len(e.camadas) and e.atual["tipo"] == "vesper")
        for chave, valor, espera in (("largura", "50%", 512), ("giro", "40", 40)):
            t.query_one("#pl-campo").value = chave
            await p.pause()
            t.query_one("#pl-valor").value = valor
            await t.mudar()
            await p.pause()
            confere(f"tui livre: muda {chave}", abs(e.atual[chave] - espera) < 1, e.atual[chave])
        confere("tui livre: avisa que está solta", sc.sl.tr("A Vésper está solta: o corte de baixo do desenho aparece.") in str(t.query_one("#status").render()), t.query_one("#status").render())
        t.query_one("#pl-campo").value = "roupa"
        await p.pause()
        t.query_one("#pl-opcao").value = "sueter"
        await t.mudar()
        confere("tui livre: muda a roupa", e.atual["roupa"] == "sueter")
        t.query_one("#pl-novo").value = "poeira"
        await p.pause()
        await p.pause()
        confere("tui livre: adiciona", e.atual["tipo"] == "poeira" and len(t.query_one("#lista")) == len(e.camadas))
        await t.action_passo("desfazer")
        confere("tui livre: desfaz", all(c["tipo"] != "poeira" for c in e.camadas))
        await p.pause(.3)
        if pasta:
            a.save_screenshot(str(pasta / "tui-livre.svg"))
        t.query_one("#pl-nome").value = "Do terminal"
        t.guardar()
        confere("tui livre: guarda", "Do terminal" in dict(spl.meus()).values())
        a.pop_screen()
        await p.pause()
        a.push_screen(m.MovimentoPapeis())
        await p.pause()
        await p.pause()
        t = a.screen
        t.query_one("#mv-comeco").value, t.query_one("#mv-qual").value = "9h", "natal"
        t.query_one("#mv-adicionar").press()
        await p.pause(.5)
        confere("tui movimento: adiciona horário", any("09:00" in x[2] for x in t.regras) and len(t.query_one("#lista")) == len(t.regras), t.regras)
        t.query_one("#mv-comeco").value = "99"
        t.query_one("#mv-adicionar").press()
        await p.pause(.3)
        confere("tui movimento: recusa hora errada", "18:30" in str(t.query_one("#status").render()))
        if pasta:
            a.save_screenshot(str(pasta / "tui-movimento.svg"))
        n = len(t.regras)
        t.query_one("#mv-tirar").press()
        await p.pause()
        await p.pause(.5)
        confere("tui movimento: tira regra", len(t.regras) == n - 1)
        a.pop_screen()
        await p.pause()
        a.push_screen(m.MeusPapeis())
        await p.pause()
        await p.pause()
        t = a.screen
        confere("tui meus: lista", len(t.query_one("#lista")) == 1)
        for ident in ("mp-duplicar", "mp-apagar", "mp-apagar"):
            t.query_one(f"#{ident}").press()
            await p.pause()
            await p.pause()
        confere("tui meus: duplica e apaga com confirmação", len(spl.meus()) == 1, spl.meus())
        a.pop_screen()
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
        confere("tui banner livre: recusa fora da faixa", sc.sl.tr("Posição livre: posições de 0 a 100% e largura de 8 a 100%.") in str(t.query_one("#status").render()))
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


if __name__ == "__main__":
    pasta = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    spv.mudar(nivel="parado", video="", som=False, bateria="parar", janelas="parar")        # a cópia das opções pode vir com a animação ou o vídeo ligado
    if sys.argv[1] in ("app", "papeis", "movimento", "video", "monitores", "idioma"):
        {"app": app, "papeis": papeis, "movimento": movimento, "video": video, "monitores": monitores, "idioma": idioma}[sys.argv[1]](pasta)
    else:
        import asyncio
        asyncio.run(tui())
    print(f"{len(erros)} falhas" + (": " + ", ".join(erros) if erros else ""))
    sys.stdout.flush()
    os._exit(bool(erros))
