#!/usr/bin/env python3
"""Testa a Sidera Galeria com mídias geradas na hora. Uso: galeria.py exportar | sessao.sh python3 galeria.py tela [PASTA dos prints]"""
import importlib.machinery
import importlib.util
import itertools
import os
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
ARQ = Path(__file__).resolve().parents[2] / "bin/sidera-galeria"
c = importlib.machinery.SourceFileLoader("galeria", str(ARQ))
g = importlib.util.module_from_spec(importlib.util.spec_from_loader("galeria", c))
c.exec_module(g)
erros = []


def confere(nome, ok, extra=""):
    if not ok or "tela" in sys.argv:
        print(("ok    " if ok else "FALHA ") + nome, extra, flush=True)
    ok or erros.append(nome)


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)


def midias(d: Path):
    ff("-f", "lavfi", "-i", "testsrc2=s=640x360:r=25:d=6", "-f", "lavfi", "-i", "sine=440:d=6", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
       str(d / "video.mp4"))
    ff("-display_rotation", "90", "-i", str(d / "video.mp4"), "-c", "copy", str(d / "deitado.mp4"))
    ff("-i", str(d / "video.mp4"), "-an", "-c", "copy", str(d / "mudo.mp4"))
    ff("-f", "lavfi", "-i", "testsrc=s=641x361:d=1", "-frames:v", "1", str(d / "foto.png"))
    ff("-i", str(d / "foto.png"), "-frames:v", "1", str(d / "foto2.jpg"))
    ff("-f", "lavfi", "-i", "testsrc2=s=200x120:r=10:d=3", str(d / "anima.gif"))
    for e in ("mp3", "opus", "flac", "wav", "m4a"):
        ff("-i", str(d / "video.mp4"), "-vn", *g.CODECS_AUDIO[e], str(d / f"som.{e}"))


def medir(arq):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration", "-of", "json", arq],
                       capture_output=True, text=True)
    j = g.json.loads(r.stdout or "{}")
    v = next((f for f in j.get("streams", []) if f["codec_type"] == "video"), {})
    return float(j.get("format", {}).get("duration", 0) or 0), v.get("width"), v.get("height"), any(f["codec_type"] == "audio" for f in j.get("streams", []))


def exportar():
    with tempfile.TemporaryDirectory() as t:
        d = Path(t)
        midias(d)
        casos = []

        def caso(arq, nome, tam=None, som=None, **m):
            casos.append((arq, nome, tam, som, m))
        for arq, (w, h) in (("video.mp4", (640, 360)), ("deitado.mp4", (360, 640)), ("mudo.mp4", (640, 360))):
            som = arq != "mudo.mp4"
            caso(arq, "igual", (w, h), som, formato="mp4")
            caso(arq, "trecho", (w, h), som, formato="mp4", inicio=1.0, fim=3.5)
            caso(arq, "tirar", (w, h), som, formato="mp4", inicio=2.0, fim=4.0, tirar=True)
            caso(arq, "tirar o fim", (w, h), som, formato="mp4", inicio=4.0, fim=6.0, tirar=True)
            caso(arq, "girar", (h, w), som, formato="mp4", giro=1, eh=True)
            caso(arq, "recorte", (w // 2, h // 2), som, formato="mp4", recorte=(.25, .25, .5, .5))
            caso(arq, "tudo", None, som, formato="mp4", inicio=1.0, fim=5.0, giro=3, ev=True, recorte=(.1, .1, .8, .7), brilho=.1, contraste=1.2,
                 saturacao=.5, velocidade=2.0, volume=1.5, normalizar=True, ruido=True, entrada=.5, saida=.5, altura=180, qualidade="menor")
            caso(arq, "mudo", (w, h), False, formato="mp4", mudo=True)
            caso(arq, "gif", None, False, formato="gif", fim=2.0)
            caso(arq, "gif tirando", None, False, formato="gif", inicio=1.0, fim=5.0, tirar=True, giro=2)
        for v in (.25, .5, .75, 1.25, 1.5, 3.0, 4.0):
            caso("video.mp4", f"velocidade {v}", (640, 360), True, formato="mp4", velocidade=v)
        for f in ("mp3", "m4a"):
            caso("video.mp4", f"só som {f}", None, True, formato=f, inicio=1.0, fim=4.0)
        for e, f in itertools.product(("mp3", "opus", "flac", "wav", "m4a"), ("igual", "mp3", "m4a", "opus", "flac", "wav")):
            caso(f"som.{e}", f"para {f}", None, True, formato=f, inicio=1.0, fim=4.0, normalizar=f == "igual", entrada=.5, saida=1.0)
        caso("som.mp3", "tirar e acelerar", None, True, inicio=1.0, fim=3.0, tirar=True, velocidade=1.5, ruido=True)
        caso("som.mp3", "sem reconverter", None, True, inicio=1.0, fim=4.0, sem_reconverter=True)
        caso("anima.gif", "gif cortado", (100, 60), False, inicio=1.0, fim=2.5, recorte=(0, 0, .5, .5))
        caso("anima.gif", "gif para mp4", (200, 120), False, formato="mp4", saturacao=0.0)
        for f in ("igual", "jpg", "png", "webp"):
            caso("foto.png", f"foto {f}", (361, 641), False, formato=f, giro=1, contraste=1.3)
            caso("foto2.jpg", f"foto {f}", None, False, formato=f, recorte=(.3, .2, .3, .3), altura=100)

        def rodar(n_caso):
            n, (arq, nome, tam, som, m) = n_caso
            tipo = g.tipo_de(arq)
            info = {"duracao": 0.0, "som": False} if tipo == g.FOTO else g.ler_midia(str(d / arq))
            e = dict(g.NEUTRO, fim=info["duracao"])
            e.update(m)
            saida = str(d / f"s{n}.{g.extensao(tipo, arq, e['formato'])}")
            r = subprocess.run(g.comando(tipo, str(d / arq), saida, e, info), capture_output=True, text=True)
            if r.returncode or r.stderr.strip():
                return f"{arq}: {nome}", False, r.stderr[-300:]
            dur, w, h, tem = medir(saida)
            falta = []
            if tipo != g.FOTO and abs(dur - g.duracao_final(e, info["duracao"])) > .2:
                falta.append(f"duração {dur} em vez de {g.duracao_final(e, info['duracao']):.2f}")
            if tam and (w, h) != tam:
                falta.append(f"tamanho {w}x{h} em vez de {tam}")
            if som is not None and tem != som:
                falta.append(f"som {tem}")
            return f"{arq}: {nome}", not falta, falta
        with ThreadPoolExecutor(4) as ex:
            for r in ex.map(rodar, enumerate(casos)):
                confere(*r)
        orig = (d / "video.mp4").stat().st_size
        nomes = []
        for _ in range(3):
            p = d / "x.tmp"
            p.write_bytes(b"novo")
            nomes.append(Path(g.guardar(str(p), d, "video", "mp4")).name)
        confere("nunca passa por cima", len(set(nomes)) == 3 and (d / "video.mp4").stat().st_size == orig, nomes)
        print(len(casos), "exportações conferidas")


def tela(pasta):
    from gi.repository import GLib, Gtk
    d = Path(os.environ["SIDERA_TESTE"]) / "midias"
    d.mkdir()
    midias(d)
    conf = Path(os.environ["XDG_CONFIG_HOME"]) / "sidera/galeria.json"
    conf.write_text(g.json.dumps({"mudo": True, "pasta": str(d)}))
    ctx = GLib.MainContext.default()

    def girar(s):
        fim = time.monotonic() + s
        while time.monotonic() < fim:
            ctx.iteration(False) or time.sleep(.003)

    def ate(f, limite=8):
        fim = time.monotonic() + limite
        while time.monotonic() < fim and not f():
            girar(.05)
        return bool(f())

    def foto(nome):
        if pasta:
            girar(.4)
            subprocess.run(["grim", str(pasta / f"{nome}.png")], check=False)
    a = g.App()
    a.register(None)
    Gtk.Settings.get_default().set_property("gtk-font-name", "Outfit 11")
    j = a._janela()
    a.activate()
    confere("lê a pasta", ate(lambda: len(j.itens) == 11), len(j.itens))
    j.maximize()
    girar(1)
    confere("áudio fora do Tudo", j.rolo.modelo.get_n_items() == 6, j.rolo.modelo.get_n_items())
    j.tamanho(230)
    foto("g-grade")
    j.rolo.filtros.set_active_name("audio")
    girar(.3)
    confere("filtro de áudios", j.rolo.modelo.get_n_items() == 5)

    def abrir(nome):
        j.abrir(g.Gio.File.new_for_path(str(d / nome)))
        ate(lambda: j.visor.paginas and j.visor.paginas[j.visor.atual].item.caminho.endswith(nome))
        girar(1)
        return j.visor.paginas[j.visor.atual]
    p = abrir("foto.png")
    confere("abre a foto", p.imagem.pintura is not None)
    j.visor.zoom_em(4)
    girar(.2)
    confere("zoom 400%", j.visor.nivel_zoom.get_label() == "400%", j.visor.nivel_zoom.get_label())
    confere("de perto, o carrossel para", not j.visor.carrossel.get_interactive())
    x0 = p.imagem.area()[0]
    p.imagem.dx += 80
    confere("arrastar move", p.imagem.area()[0] != x0)
    foto("g-zoom")
    j.visor.zoom_em(0)
    confere("ajustar", p.zoom == 1.0 and j.visor.carrossel.get_interactive())
    p = abrir("video.mp4")
    confere("vídeo toca", ate(lambda: j.visor.tocador.posicao()[0] > .5), j.visor.tocador.posicao())
    j.visor.aproximar(2)
    confere("zoom no vídeo", p.zoom == 2.0)
    p = abrir("som.mp3")
    confere("áudio toca", ate(lambda: j.visor.tocador.posicao()[0] > .5), j.visor.tocador.posicao())
    foto("g-audio")
    p = abrir("video.mp4")
    confere("vídeo depois de áudio", ate(lambda: j.visor.tocador.posicao()[0] > .3 and p.imagem.pintura is j.visor.tocador.pintura))
    j.visor.editar()
    e = j.editor
    confere("editor abre o vídeo", ate(lambda: e.info["duracao"] > 5 and e.quadro.pintura is e.tocador.pintura), e.info)
    confere("visor parou", not j.visor.tocador.ligado and len(j.visor.paginas) > 0)
    confere("tira de quadros e onda", ate(lambda: len(e.corte.quadros) == 10 and e.corte.onda), len(e.corte.quadros))
    e._cortar("inicio", 2.0)
    e._cortar("fim", 4.0)
    girar(.5)
    confere("trecho nos números", (e.linhas["inicio"].get_value(), e.linhas["fim"].get_value()) == (2.0, 4.0))
    e.tocador.alternar()
    girar(3.2)
    pos = e.tocador.posicao()[0]
    confere("toca só o trecho", 1.9 <= pos <= 4.1 and e.tocador.tocando, pos)
    e.tocador.alternar()
    e.linhas["velocidade"].set_selected(6)
    e.linhas["saturacao"].set_value(.3)
    e.linhas["recorte"].set_selected(2)
    e.girar(1)
    girar(.6)
    confere("velocidade na prévia", e.tocador.taxa == 2.0)
    foto("g-video-editor")
    n = j.visor.modelo.get_n_items()
    e.salvar()
    confere("salva e volta ao visor", ate(lambda: j.nav.get_visible_page() is j.visor and j.visor.modelo.get_n_items() == n + 1, 20))
    girar(1)
    novo = j.visor.paginas[j.visor.atual].item.caminho
    dur, w, h, _ = medir(novo)
    confere("cópia certa", novo.endswith("video (editado).mp4") and abs(dur - 1) < .15 and w == h == 360, (novo, dur, w, h))
    confere("nada temporário sobrou", not list(d.glob(".sidera*")))
    # A prévia tem de sair igual ao arquivo salvo.
    abrir("foto.png")
    j.visor.editar()
    ate(lambda: e.item.tipo == g.FOTO and e.salvar_b.get_sensitive())
    e.linhas["brilho"].set_value(.1)
    e.linhas["contraste"].set_value(1.2)
    e.linhas["saturacao"].set_value(.4)
    e.girar(1)
    e.espelhar(0)
    girar(.5)
    foto("g-foto-editor")
    foto_previa = g.Gtk.Snapshot()
    q = g.Quadro(ampliar=True)
    q.pintura, q.giro, q.espelhos, q.cor = e.textura, e.quadro.giro, e.quadro.espelhos, e.quadro.cor
    q.get_width, q.get_height = lambda: 361, lambda: 641
    q.do_snapshot(foto_previa)
    tx = j.get_native().get_renderer().render_texture(foto_previa.to_node(), g.Graphene.Rect().init(0, 0, 361, 641))
    tx.save_to_png(str(d / "previa.png"))
    e.salvar()
    confere("foto salva", ate(lambda: j.nav.get_visible_page() is j.visor, 10))
    from PIL import Image, ImageChops, ImageStat
    s = Image.open(j.visor.paginas[j.visor.atual].item.caminho).convert("RGB")
    pr = Image.open(d / "previa.png").convert("RGB")
    dif = sum(ImageStat.Stat(ImageChops.difference(s, pr)).mean) / 3 if s.size == pr.size else 999
    confere("prévia = arquivo", dif < 4, f"diferença média {dif:.2f} de 255, {s.size} {pr.size}")
    abrir("deitado.mp4")
    j.visor.editar()
    ate(lambda: e.item.caminho.endswith("deitado.mp4") and e.quadro.pintura)
    girar(.7)
    confere("vídeo deitado aparece em pé na prévia", e.quadro._medida()[1] > e.quadro._medida()[0], e.quadro._medida())
    j.nav.pop()
    girar(.6)
    abrir("som.flac")
    j.visor.editar()
    ate(lambda: e.item.tipo == g.AUDIO and e.corte.onda, 10)
    foto("g-audio-editor")
    e.linhas["normalizar"].set_active(True)
    e.salvar()
    girar(.02)
    e.cancelar()
    confere("cancelar limpa", ate(lambda: not e.barras.get_reveal_bottom_bars()) and not list(d.glob(".sidera*")))
    abrir("anima.gif")
    j.visor.editar()
    ate(lambda: e.item.tipo == g.GIF and e.salvar_b.get_sensitive())
    e.salvar()
    confere("gif salva", ate(lambda: j.nav.get_visible_page() is j.visor, 10))
    confere("original intacto", medir(str(d / "video.mp4"))[0] > 5.9)
    j._fechar()
    c2 = g.json.loads(conf.read_text())
    confere("guarda só o que mudou", c2["lado"] == 230 and c2["pasta"] == str(d), c2)


if sys.argv[1] == "exportar":
    exportar()
elif "SIDERA_TESTE" in os.environ:
    tela(Path(sys.argv[2]) if len(sys.argv) > 2 else None)
else:
    sys.exit("a parte da tela roda pela sessao.sh")
print(f"{len(erros)} falhas" + (": " + ", ".join(erros) if erros else ""))
sys.stdout.flush()
os._exit(bool(erros))
