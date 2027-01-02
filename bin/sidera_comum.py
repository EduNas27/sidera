"""sidera_comum — lógica do tema Sidera, usada pela TUI (`sidera`) e pelo app (`sidera-app`).

Regra: as telas só chamam funções daqui. Cada função que muda algo aplica a mudança
(IPC do Noctalia primeiro, depois arquivos), valida, e faz o commit automático em
o repositório do Sidera (REPO). Devolve (ok, mensagem) para a tela mostrar.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import re
import shlex
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
import unicodedata
from pathlib import Path

import sidera_lingua as sl

HOME = Path.home()
CFG = Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
CACHE = Path(os.environ.get("XDG_CACHE_HOME", HOME / ".cache")) / "sidera"


def _instalacao() -> dict[str, str]:
    """Valores detectados pelo instalar.sh (~/.config/sidera/instalacao.conf: CHAVE="valor")."""
    vals: dict[str, str] = {}
    try:
        for linha in (CFG / "sidera" / "instalacao.conf").read_text().splitlines():
            if "=" in linha and not linha.lstrip().startswith("#"):
                k, v = linha.split("=", 1)
                vals[k.strip()] = os.path.expanduser(v.strip().strip('"'))
    except OSError:
        pass
    return vals


def _pasta_xdg(nome: str, padrao: str) -> Path:
    """Pasta do usuário (Imagens, Documentos…) pelo user-dirs.dirs; senão o padrão."""
    try:
        for linha in (CFG / "user-dirs.dirs").read_text().splitlines():
            if linha.startswith(f"XDG_{nome}_DIR="):
                return Path(linha.split("=", 1)[1].strip().strip('"').replace("$HOME", str(HOME)))
    except OSError:
        pass
    return HOME / padrao


def curto(p: Path) -> str:
    """Caminho para mostrar ao usuário: ~/… quando está na pasta pessoal."""
    try:
        return "~/" + str(Path(p).relative_to(HOME))
    except ValueError:
        return str(p)


_INST = _instalacao()
REPO = Path(_INST["REPO"]) if _INST.get("REPO") else next(
    (p for p in (HOME / "sidera", HOME / "sidera-dotfiles") if (p / ".git").exists()), HOME / "sidera")
# De onde vêm o código, os guias e as páginas. No repositório clonado é o próprio REPO; instalado por RPM é
# /usr/share/sidera (só leitura) e o REPO vira o histórico das configurações desta pessoa.
PROGRAMAS = Path(__file__).resolve().parent             # bin/ do repositório ou, no RPM, /usr/libexec/sidera
DADOS = next((p for p in (PROGRAMAS.parent, Path("/usr/share/sidera")) if (p / "paginas").is_dir()), REPO)
PACOTE = DADOS / "VERSAO"                             # só existe no RPM
# Como os atalhos e botões chamam as ferramentas: no RPM nada passa pela pasta pessoal.
CHAMA = str(PROGRAMAS) if PACOTE.exists() else "$HOME/.local/bin"
IMAGENS = Path(_INST.get("IMAGENS") or _pasta_xdg("PICTURES", "Imagens"))
DOCUMENTOS = Path(_INST.get("DOCUMENTOS") or _pasta_xdg("DOCUMENTS", "Documentos"))


def _drm_conectadas() -> list[tuple[str, Path]]:
    """(nome, pasta no /sys) das saídas conectadas, na ordem do kernel."""
    saidas = []
    for d in sorted(Path("/sys/class/drm").glob("card*-*")):
        try:
            if (d / "status").read_text().strip() == "connected":
                saidas.append((d.name.split("-", 1)[1], d))
        except OSError:
            pass
    return saidas


def tela_interna() -> str | None:
    """A tela interna do notebook (eDP/LVDS/DSI), lida na hora: nada de nome fixo."""
    return next((n for n, _ in _drm_conectadas() if n.split("-")[0] in ("eDP", "LVDS", "DSI")), None)


def escala_sugerida(saida: str) -> float:
    """Escala pela densidade (pixels ÷ largura física do EDID), a mesma regra do instalar.sh:
    < 135 ppp = 100%, < 165 = 125% (Full HD de 13–14"), < 200 = 150%, senão 200%."""
    for n, d in _drm_conectadas():
        if n != saida:
            continue
        try:
            larg = int((d / "modes").read_text().split("x", 1)[0])
            cm = (d / "edid").read_bytes()[21]
        except (OSError, ValueError, IndexError):
            return 1.0
        if cm <= 0:
            return 1.0
        ppp = larg * 2.54 / cm
        return 1.0 if ppp < 135 else 1.25 if ppp < 165 else 1.5 if ppp < 200 else 2.0
    return 1.0


# Tela principal: a interna detectada agora; sem ela (monitor só externo), a do instalar.sh ou a
# primeira conectada. O [output.<nome>] do sidera.toml é acertado no login (tela_garantir).
SAIDA = tela_interna() or _INST.get("SAIDA") or next((n for n, _ in _drm_conectadas()), "eDP-1")
WALLS = IMAGENS / "Wallpapers"
GIFS = WALLS / "gifs"
BANNER = WALLS / "launcher-banner.png"
BANNERS = WALLS / "banners"                       # imagens importadas para o banner
COLINHA = DOCUMENTOS / "atalhos-sidera.txt"
UMBRIEL_SIDERA = CFG / "umbriel" / "sidera.toml"
UMBRIEL_PACOTE = Path("/usr/share/umbriel/config.toml")
TECLADOS = CFG / "umbriel" / "sidera-teclados.toml"
PLAYER_CONF = CFG / "sidera" / "player.conf"     # lido pelo modo Música do launcher
KITTY_CONF = CFG / "kitty" / "kitty.conf"
ROFI_RASI = CFG / "rofi" / "sidera.rasi"
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".jxl", ".bmp"}

W_CITACAO = 'desktop_widgets.widget.sidera_citacao.settings'
W_AUTOR = 'desktop_widgets.widget.sidera_autor.settings'
W_GIF = 'desktop_widgets.widget.sidera_gif.settings'

Resultado = tuple[bool, str]


# ================================================================ utilidades
def run(*cmd: str, timeout: int = 20) -> Resultado:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode == 0, (p.stdout + p.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def nmsg(*args: str) -> Resultado:
    return run("noctalia", "msg", *args)


def abrir(*cmd: str) -> None:
    """Abre um programa solto (sem esperar)."""
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cfg_get(path: str) -> str:
    ok, out = nmsg("config-get", path)
    if not ok:
        return ""
    out = out.strip()
    if len(out) >= 2 and out[0] == out[-1] and out[0] in "'\"":
        out = out[1:-1]
    return out


def literal_toml(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value), ensure_ascii=False)


def cfg_set(path: str, value) -> Resultado:
    """value em Python; vira literal TOML (strings via JSON, compatível)."""
    return nmsg("config-set", path, literal_toml(value))


_commit_lock = threading.Lock()


# O que o sincronizar.sh grava no repositório (só configurações; tem de bater com ele).
# Todo o resto (bin/, aplicativos/, sistema/, docs…) é código editado no próprio repositório.
CONFIG_NO_REPO = ("config", "estado", "documentos/atalhos-sidera.txt")


def _git(*args: str, timeout: int = 60) -> Resultado:
    return run("git", "-C", str(REPO), *args, timeout=timeout)


def _git_status(*args: str) -> list[str]:
    """Linhas do `git status --porcelain -z` (sem strip: o 1º caractere é o estado do índice)."""
    try:
        p = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "-z", "--no-renames",
                            "--untracked-files=all", "--", *args],
                           capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [i[3:] for i in p.stdout.split("\0") if len(i) > 3] if p.returncode == 0 else []


def _config_pendente() -> dict[str, str]:
    """Configurações do repo com mudança não commitada → hash do conteúdo ("" = apagado)."""
    estado = {}
    for caminho in _git_status(*CONFIG_NO_REPO):
        f = REPO / caminho
        estado[caminho] = hashlib.sha1(f.read_bytes()).hexdigest() if f.is_file() else ""
    return estado


def codigo_pendente() -> list[str]:
    """Arquivos fora das configurações com mudança não commitada (o commit automático não mexe)."""
    return _git_status(".", *(f":(exclude){p}" for p in CONFIG_NO_REPO))


def commit(msg: str) -> str:
    """Sincroniza as configs para o repo e faz um commit em português só com os arquivos de
    configuração que ESTA ação mudou. Código nunca entra: mudança de código não commitada fica
    como está (nem é copiada de ~/.local/bin, nem adicionada, nem commitada)."""
    if os.environ.get("SIDERA_SEM_COMMIT"):          # testes: aplica, mas não grava no git
        return f"(teste, sem commit) {msg}"
    if not (REPO / ".git").exists():
        return f"repositório {curto(REPO)} não encontrado (sem commit)"
    with _commit_lock:
        antes = _config_pendente()
        run(str(DADOS / "sincronizar.sh"), str(REPO), timeout=120)
        depois = _config_pendente()
        mudou = sorted(p for p, h in depois.items() if antes.get(p) != h)
        codigo = codigo_pendente()
        fora = (f" (código não commitado ficou de fora: {len(codigo)} arquivo(s))"
                ) if codigo else ""
        if not mudou:
            return "nada mudou no repositório" + fora
        _git("add", "-A", "--", *mudou)
        ok, out = _git("commit", "-q", "--only", "-m", msg, "--", *mudou)
    if ok:
        return f"commit: {msg}{fora}"
    return ("nada mudou no repositório" + fora) if "nothing to commit" in out or "nada a submeter" in out else out


def feito(ok: bool, msg_commit: str, erro: str = "") -> Resultado:
    return (True, commit(msg_commit)) if ok else (False, f"erro: {erro}" if erro else "erro")


MASCOTE = DADOS / "imagens/mascote/vesper-acenando.png"      # no RPM vem no sidera-papeis: pode não existir
PAPEIS_VESPER = WALLS / "Vesper"                    # a mascote; ferramentas/papeis-vesper/gerar.py


def nome_imagem(p: Path) -> str:
    """Nome curto para as grades: "vesper-ano-novo.jpg" vira "Ano novo"."""
    if p.parent != PAPEIS_VESPER:
        return p.name
    nome = re.sub(r"^(vesper|(azul|natal|yandere|bloqueio|roupa)-\d+)-", "", p.stem).replace("-", " ")
    return {"aniversario": "Aniversário", "perolas": "Pérolas", "sueter": "Suéter", "ilustracao": "Ilustração",
            "constelacao": "Constelação", "constelacao vesper": "Constelação com a Vésper", "petalas": "Pétalas", "nevoa": "Névoa",
            "galaxia": "Galáxia", "diario": "Diário", "silencio": "Silêncio", "estrela nas maos": "Estrela nas mãos"}.get(nome, nome.capitalize())


GRUPOS_VESPER = ("Vésper, a mascote", "Natal", "Yandere", "Fundos de bloqueio")


def grupo_vesper(p: Path) -> str:
    """Em qual grupo da galeria entra um papel da pasta da Vésper (pelo nome do arquivo)."""
    n = p.stem.removeprefix("vesper-")
    return GRUPOS_VESPER[1 if n.startswith("natal") else 2 if n.startswith("yandere") else 3 if n.startswith("bloqueio-") else 0]


def imagens(pasta: Path = WALLS, bloqueio: bool = False) -> list[Path]:
    """Papéis da pasta e os da Vésper, por grupo. bloqueio=True inclui os fundos feitos para a tela de bloqueio."""
    if not pasta.is_dir():
        return []
    achadas = sorted(p for p in pasta.iterdir()
                     if p.suffix.lower() in IMG_EXT and p.name != BANNER.name)
    if pasta != WALLS:
        return achadas
    import sidera_mascote
    if sidera_mascote.so_estrela():                          # só os que não têm a Vésper
        return achadas + ([p for p in imagens(PAPEIS_VESPER) if p.name == "bloqueio-02-constelacao.jpg"] if bloqueio else [])
    dela = [p for p in imagens(PAPEIS_VESPER) if bloqueio or grupo_vesper(p) != GRUPOS_VESPER[3]]
    return achadas + sorted(dela, key=lambda p: GRUPOS_VESPER.index(grupo_vesper(p)))


def rotulo_imagem(p: Path) -> str:
    """Nome com o grupo, para as listas do menu do terminal."""
    if p.parent != PAPEIS_VESPER:
        return nome_imagem(p)
    return f"{grupo_vesper(p).split(',')[0]}: {nome_imagem(p)}"


def miniatura(p: Path, largura: int = 320, altura: int = 180) -> Path:
    """Miniatura em cache (PNG), recortada no formato pedido."""
    from PIL import Image, ImageOps
    st = p.stat()
    chave = hashlib.sha1(f"{p}:{st.st_mtime_ns}:{largura}x{altura}".encode()).hexdigest()[:16]
    dst = CACHE / "miniaturas" / f"{chave}.png"
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(p) as im:
            im.seek(0)
            parte = dst.with_name(f"{chave}.{os.getpid()}-{threading.get_ident()}.parte")
            ImageOps.fit(im.convert("RGBA"), (largura, altura)).save(parte, "PNG")
            parte.replace(dst)                              # de uma vez: outro programa pode estar lendo esta miniatura agora
    return dst


def copiar_para(src: Path, pasta: Path) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    dst = pasta / src.name
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)
    return dst


# ================================================================ cores da paleta
CORES_PADRAO = {
    "sd-primaria": "#4F8CFF", "sd-secundaria": "#8FB8FF", "sd-erro": "#FF5C7A",
    "sd-fundo": "#0A0E1A", "sd-superficie": "#121829", "sd-variante": "#1A2238",
    "sd-texto": "#DCE6FF", "sd-texto2": "#8A96B8", "sd-contorno": "#2A3554",
    "sd-on-primaria": "#06101F",
}


def cores() -> dict[str, str]:
    """Cores da paleta ativa (geradas pelo Noctalia no template do rofi)."""
    c = dict(CORES_PADRAO)
    arq = CFG / "rofi" / "sidera-colors.rasi"
    if arq.exists():
        c.update(dict(re.findall(r"(sd-[\w-]+):\s*(#[0-9a-fA-F]{6})", arq.read_text())))
    return c


# ================================================================ papel de parede
def papel_atual() -> Path | None:
    ok, p = nmsg("wallpaper-get", SAIDA)
    if not ok or not p.strip():
        ok, p = nmsg("wallpaper-get")
    return Path(p.strip()) if ok and p.strip() else None


def aplicar_papel(p: Path) -> Resultado:
    ok, out = nmsg("wallpaper-set", str(p))        # transição: fade (wallpaper.transition)
    return feito(ok, f"Papel de parede: {p.name}", out)


# ================================================================ tela de bloqueio
def bloqueio_atual() -> Path | None:
    p = cfg_get("lockscreen.wallpaper")
    return Path(p) if p else None


def aplicar_bloqueio(p: Path) -> Resultado:
    ok, out = cfg_set("lockscreen.wallpaper", str(p))
    return feito(ok, f"Tela de bloqueio: {p.name}", out)


# Estilos do bloqueio. "atual" = o que a pessoa já tinha, guardado inteiro ao sair dele; "constelacao" = o visual da tela de
# login do Sidera. Desenhado num quadro de 1920x1080 e levado para o tamanho da tela. Só widgets nativos do Noctalia.
BLOQUEIO_CONF = CFG / "sidera" / "bloqueio.json"
BLOQUEIO_IMGS = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share") / "sidera" / "bloqueio"
BLOQUEIO_ESTILOS = [("atual", "Meu atual"), ("constelacao", "Constelação")]
_BLOQ_CHAVES = ("wallpaper", "blur_intensity", "blurred_desktop", "tint_intensity")
_BLOQ_BOTOES = (("suspender", "Suspender", "systemctl suspend", 703, 130), ("reiniciar", "Reiniciar", "systemctl reboot", 820, 110),
                ("desligar", "Desligar", "systemctl poweroff", 927, 110))


def bloqueio_conf() -> dict:
    try:
        d = json.loads(BLOQUEIO_CONF.read_text())
    except (OSError, json.JSONDecodeError):
        d = {}
    if "estilo" not in d:                              # veio pronto na instalação: ainda não há arquivo da pessoa
        ordem = (_noctalia_tabela("lockscreen_widgets") or {}).get("widget_order", [])
        d["estilo"] = "constelacao" if "constelacao_hora" in ordem else "atual"
    return {"vesper": True, "energia": True, "guardado": None} | d


def _bloqueio_fabrica() -> dict | None:
    """O bloqueio que vem no Sidera (70-bloqueio.toml), para quando não há um guardado."""
    try:
        t = tomllib.loads((CFG / "noctalia" / "70-bloqueio.toml").read_text())
        w = t["lockscreen_widgets"]
        return {"raiz": {"blur_intensity": 0.5} | {c: t["lockscreen"][c] for c in _BLOQ_CHAVES if c in t["lockscreen"]},
                "ordem": w["widget_order"], "widgets": {i: {"enabled": True} | x for i, x in w["widget"].items()}}
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return None


def _bloqueio_gravar(d: dict) -> None:
    BLOQUEIO_CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = BLOQUEIO_CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(BLOQUEIO_CONF)


def _toml_linha(v) -> str:
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{json.dumps(k, ensure_ascii=False)} = {_toml_linha(x)}" for k, x in v.items()) + " }"
    if isinstance(v, list):
        return "[" + ", ".join(map(_toml_linha, v)) + "]"
    return literal_toml(v)


def _noctalia_tabela(caminho: str) -> dict | None:
    ok, out = nmsg("config-get", caminho)
    try:
        return tomllib.loads(out) if ok else None
    except tomllib.TOMLDecodeError:
        return None


def _fundo_constelacao(vesper: bool) -> Path:
    nome = "bloqueio-01-constelacao-vesper.jpg" if vesper else "bloqueio-02-constelacao.jpg"
    p = PAPEIS_VESPER / nome
    return p if p.exists() else DADOS / "imagens" / "Wallpapers" / "Vesper" / nome


def bloqueio_imagens() -> None:
    """Foto com o nome e marca, em PNG com transparência. O nome da pessoa fica só na imagem,
    em ~/.local/share: assim não entra na configuração nem no repositório."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    BLOQUEIO_IMGS.mkdir(parents=True, exist_ok=True)
    k = 3

    def fonte(familia: str, tam: int, peso: int):
        f = ImageFont.truetype(run("fc-match", "-f", "%{file}", familia)[1].strip(), tam * k)
        try:
            f.set_variation_by_axes([peso])
        except (OSError, AttributeError, ValueError):
            pass                                       # fonte sem peso variável
        return f

    nome = (run("getent", "passwd", str(os.getuid()))[1].split(":") + [""] * 5)[4].split(",")[0].strip()
    nome = (nome or os.environ.get("USER", "")).split(" ")[0][:18]
    f = fonte("Outfit", 32, 400)
    larg = f.getlength(nome)
    im = Image.new("RGBA", (400 * k, 64 * k))
    x0 = int((im.width - (60 + 17) * k - larg) / 2)
    foto = next((p for p in (HOME / ".face", IMAGENS / "avatar.png") if p.exists()), None)
    masc = Image.new("L", (240 * k, 240 * k))
    ImageDraw.Draw(masc).ellipse((0, 0, masc.width - 1, masc.height - 1), fill=255)
    masc = masc.resize((60 * k, 60 * k), Image.LANCZOS)
    try:
        cara = ImageOps.fit(Image.open(foto).convert("RGB"), masc.size, Image.LANCZOS)
    except (OSError, AttributeError):                  # sem foto: a inicial, como na prévia
        cara = Image.new("RGB", masc.size, "#2f5fc0")
        ImageDraw.Draw(cara).text((30 * k, 30 * k), nome[:1].upper(), font=fonte("Outfit", 26, 400), fill="#DCE6FF", anchor="mm")
    im.paste(cara, (x0, 2 * k), masc)
    ImageDraw.Draw(im).text((x0 + 77 * k, 32 * k), nome, font=f, fill="#DCE6FF", anchor="lm")
    im.save(BLOQUEIO_IMGS / "pessoa.png")
    marca = Image.new("RGBA", (190 * k, 36 * k))         # [✦] sidera_
    d = ImageDraw.Draw(marca)
    for a, b in ((3, 11), (53, 45)):
        d.line([(b * k, 4 * k), (a * k, 4 * k), (a * k, 31 * k), (b * k, 31 * k)], fill="#8FB8FF", width=2 * k + 1)
    pontas = [(28 + r * math.sin(i * math.pi / 4), 18 - r * math.cos(i * math.pi / 4)) for i in range(8) for r in ((12, 2.9)[i % 2],)]
    d.polygon([(x * k, y * k) for x, y in pontas], fill="#DCE6FF")
    f = fonte("JetBrains Mono", 28, 400)
    d.text((74 * k, 27 * k), "sidera", font=f, fill="#DCE6FF", anchor="ls")
    d.text((74 * k + f.getlength("sidera"), 27 * k), "_", font=f, fill="#4F8CFF", anchor="ls")
    marca.save(BLOQUEIO_IMGS / "marca.png")


def _constelacao(tela: str, W: int, H: int, energia: bool) -> dict:
    """Os widgets do estilo Constelação: {id: tabela do Noctalia}."""
    e = min(W / 1920, H / 1080)

    def w(tipo, cx, cy, larg, alt, **ajustes):
        return {"type": tipo, "enabled": True, "output": tela, "rotation": 0.0, "cx": round(cx * W / 1920, 2), "cy": round(cy * H / 1080, 2),
                "box_width": round(larg * e, 2), "box_height": round(alt * e, 2), "placement_width": float(W),
                "placement_height": float(H), "settings": ajustes}

    def img(nome):
        return {"image_path": str(BLOQUEIO_IMGS / f"{nome}.png"), "background": False, "opacity": 1.0}
    hora = {"clock_style": "digital", "background": False, "shadow": False}
    r = {
        "constelacao_hora": w("clock", 272, 156, 440, 170, format="{:%H:%M}", font_family="Sidera Thin", color="on_surface", **hora),
        "constelacao_data": w("clock", 252, 260, 340, 38, format="{:%A, %d de %B}", font_family="Sidera Light", color="secondary", **hora),
        "constelacao_pessoa": w("sticker", 810, 414, 400, 64, **img("pessoa")),
        "constelacao_marca": w("sticker", 190, 1010, 190, 36, **img("marca")),
        "constelacao_musica": w("media_player", 810, 716, 400, 130, layout="horizontal", hide_when_no_media=True,
                                album_art_background=False, audio_visualizer=False, background=True,
                                background_color="surface_container", background_opacity=0.45, background_radius=22.0),
        "constelacao_ondas": w("audio_visualizer", 810, 880, 400, 90, bands=32, mirrored=True, centered=True, show_when_idle=False,
                               background=False),
        f"lockscreen-login-box@{tela}": w("login_box", 810, 562, 420, 64,          # a dica do Noctalia sai 78 px acima do campo
                                           layout="compact", background_opacity=0.0, input_opacity=0.0,
                                          background_color="surface_container", background_radius=22.0, input_radius=16.0,
                                          center_password_text=True, show_caps_lock=True, show_password_reveal=False,
                                          show_login_button=False, show_session_buttons=False, show_keyboard_layout=False,
                                          show_media=False, show_media_controls=False, show_weather=False, show_unlock_hint=True),
    }
    if energia:
        for ident, rot, cmd, x, larg in _BLOQ_BOTOES:
            r[f"constelacao_{ident}"] = w("button", x, 1012, larg, 48, label=rot, glyph="", command=cmd, variant="ghost", font_family="Outfit")
    return r


def _bloqueio_por(raiz: dict, ordem: list[str], widgets: dict) -> Resultado:
    """Troca fundo e widgets. A ordem vai por último: até lá, nada novo aparece."""
    base = "lockscreen_widgets.widget"
    velhos = (_noctalia_tabela("lockscreen_widgets") or {}).get("widget", {})
    for ident, tab in widgets.items():
        ok, out = nmsg("config-set", f"{base}.{json.dumps(ident)}", _toml_linha(tab))
        if not ok:
            return False, out
    for ident in velhos:
        if ident not in ordem and velhos[ident].get("enabled", True):
            nmsg("config-set", f"{base}.{json.dumps(ident)}.enabled", "false")
    ok, out = nmsg("config-set", "lockscreen_widgets.widget_order", _toml_linha(ordem))
    if not ok:
        return False, out
    for chave, v in raiz.items():
        ok, out = cfg_set(f"lockscreen.{chave}", v)
        if not ok:
            return False, out
    return True, ""


def _bloqueio_ler() -> dict | None:
    fundo, tab = _noctalia_tabela("lockscreen"), _noctalia_tabela("lockscreen_widgets")
    if fundo is None or tab is None or not tab.get("widget_order"):
        return None
    return {"raiz": {c: fundo[c] for c in _BLOQ_CHAVES if c in fundo}, "ordem": tab["widget_order"],
            "widgets": {i: w for i, w in tab.get("widget", {}).items() if i in tab["widget_order"]}}


def bloqueio_estilo(novos: dict) -> Resultado:
    """novos: estilo, vesper e/ou energia. Se algo falhar no meio, volta ao que estava na tela."""
    d = bloqueio_conf()
    n = d | novos
    if n["estilo"] not in dict(BLOQUEIO_ESTILOS):
        return False, "estilo de bloqueio desconhecido"
    if n["estilo"] == "atual" and d["estilo"] == "atual":     # Vésper e botões só existem na Constelação
        _bloqueio_gravar(n)
        return True, "Guardado. Vale quando você escolher o estilo Constelação."
    agora = _bloqueio_ler()
    if agora is None:
        return False, "não consegui ler o bloqueio atual; nada foi mudado"
    if n["estilo"] == "constelacao":
        if d["estilo"] == "atual":
            n["guardado"] = agora
        fundo = _fundo_constelacao(n["vesper"])
        if not fundo.exists():
            return False, f"faltou a imagem {fundo.name}"
        try:
            bloqueio_imagens()
        except (OSError, ImportError) as e:
            return False, f"não consegui preparar as imagens: {e}"
        tela, W, H = _tela_widgets()
        tabela = _constelacao(tela, W, H, n["energia"])
        outras = [i for i in agora["ordem"] if i.startswith("lockscreen-login-box@") and i not in tabela]
        alvo = ({"wallpaper": str(fundo), "blur_intensity": 0.0, "blurred_desktop": False, "tint_intensity": 0.0},
                [*tabela, *outras], tabela)
    else:
        g = d["guardado"] or _bloqueio_fabrica()
        if not g:
            return False, "não achei o seu bloqueio guardado; nada foi mudado"
        alvo = (g["raiz"], g["ordem"], g["widgets"])
        n["guardado"] = None
    ok, out = _bloqueio_por(*alvo)
    if not ok:
        _bloqueio_por(agora["raiz"], agora["ordem"], agora["widgets"])
        return False, f"erro: {out}. Voltei ao que estava."
    _bloqueio_gravar(n)
    return True, commit("Tela de bloqueio: " + (dict(BLOQUEIO_ESTILOS)[n["estilo"]]
                        + ("" if n["estilo"] == "atual" else (", com" if n["vesper"] else ", sem") + " a Vésper")))


def editor_bloqueio() -> Resultado:
    import sidera_nanquim                              # ele usa este módulo
    if sidera_nanquim.ativo("bloqueio"):
        abrir(str(Path(__file__).resolve().parent / "sidera-nanquim"), "editar-bloqueio")
        return True, "Editor aberto"
    return nmsg("lockscreen-widgets-edit")


# ================================================================ banner do launcher
BANNER_TAM = (1440, 600)       # 2,4:1, o formato do banner do rofi


def caixa_banner(W: int, H: int, hx: float, vy: float, z: float) -> tuple[int, int, int, int]:
    """Caixa 2,4:1 (x, y, largura, altura) numa imagem W×H: hx/vy = posição (0 início, 1 fim), z = fração da largura."""
    cw = int(W * z)
    ch = int(cw / 2.4)
    if ch > H:
        ch, cw = H, int(H * 2.4)
    return int((W - cw) * hx), int((H - ch) * vy), cw, ch


def recorte_banner(src: Path, hx: float = 1.0, vy: float = 1.0, z: float = 0.6, caixa: tuple | None = None):
    """Recorte 2,4:1 de `src` pela posição (hx, vy, z) ou, no modo livre, pela `caixa` em pixels da imagem."""
    im = _abrir_rgb(src)
    W, H = im.size
    x, y, cw, ch = caixa or caixa_banner(W, H, hx, vy, z)
    return im.crop((max(x, 0), max(y, 0), min(x + cw, W), min(y + ch, H))).resize(BANNER_TAM)


def banner_livre(hx: str, vy: str, z: str) -> tuple[float, float, float]:
    """Os três campos em % do modo livre da TUI → (hx, vy, z). ValueError com a explicação se não der."""
    try:
        h, v, larg = (float(t.strip().rstrip("%").replace(",", ".")) for t in (hx, vy, z))
    except ValueError:
        raise ValueError("Posição livre: use só números, em %.") from None
    if not (0 <= h <= 100 and 0 <= v <= 100 and 8 <= larg <= 100):
        raise ValueError("Posição livre: posições de 0 a 100% e largura de 8 a 100%.")
    return h / 100, v / 100, larg / 100


def previa_banner(src: Path, hx: float, vy: float, z: float) -> Path:
    dst = CACHE / "previa-banner.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    recorte_banner(src, hx, vy, z).resize((720, 300)).save(dst)
    return dst


def aplicar_banner(src: Path, hx: float, vy: float, z: float, caixa: tuple | None = None) -> Resultado:
    try:
        recorte_banner(src, hx, vy, z, caixa).save(BANNER)
    except (OSError, ImportError) as e:
        return False, f"erro: {e}"
    return True, commit(f"Banner do launcher: recorte de {src.name}")


def imagens_banner() -> list[Path]:
    """Fontes do banner: as importadas para ele primeiro, depois os papéis de parede."""
    return imagens(BANNERS) + imagens(WALLS)


# ================================================================ importar imagem
# Papel de parede e bloqueio seguem a proporção da tela atual; o banner, 2,4:1.
# O original nunca é alterado: o resultado é sempre uma cópia nova (nome-recortada.png).
DESTINOS = {"papel": "Papel de parede", "bloqueio": "Tela de bloqueio", "banner": "Banner do launcher"}
MODOS_IMPORTAR = {"recortar": "recortada", "preencher": "recortada", "ajustar": "ajustada", "original": ""}
TOLERANCIA = 0.01                                  # 1% de diferença de proporção é ignorado


def pasta_destino(destino: str) -> Path:
    return BANNERS if destino == "banner" else WALLS


def resolucao_tela() -> tuple[int, int]:
    """Resolução em pixels da tela em foco, lida agora (gira se a tela estiver em pé)."""
    ok, out = run("umbriel", "outputs", "--json")
    try:
        saidas = [o for o in json.loads(out) if o.get("enabled")] if ok else []
    except json.JSONDecodeError:
        saidas = []
    for o in sorted(saidas, key=lambda o: not o.get("focused")):
        modo = next((m for m in o.get("modes", []) if m.get("current")), None)
        if modo:
            w, h = modo["width"], modo["height"]
            return (h, w) if o.get("transform", "normal").replace("flipped-", "") in ("90", "270") else (w, h)
    return 1920, 1080


def proporcao_destino(destino: str) -> float:
    if destino == "banner":
        return BANNER_TAM[0] / BANNER_TAM[1]
    w, h = resolucao_tela()
    return w / h


def descricao_destino(destino: str) -> str:
    if destino == "banner":
        return "banner 2,4:1"
    w, h = resolucao_tela()
    return f"tela {w}×{h}"


def tamanho_imagem(p: Path) -> tuple[int, int]:
    """Tamanho como a imagem aparece (fotos de celular giradas pelo EXIF contam em pé)."""
    from PIL import Image
    with Image.open(p) as im:
        w, h = im.size
        return (h, w) if im.getexif().get(0x0112) in (5, 6, 7, 8) else (w, h)


def precisa_ajuste(p: Path, destino: str) -> bool:
    w, h = tamanho_imagem(p)
    return abs((w / h) / proporcao_destino(destino) - 1) > TOLERANCIA


def caixa_central(w: int, h: int, prop: float) -> tuple[int, int, int, int]:
    """Maior caixa (x, y, largura, altura) com a proporção `prop`, centrada numa imagem w×h."""
    if w / h > prop:
        cw, ch = round(h * prop), h
    else:
        cw, ch = w, round(w / prop)
    return (w - cw) // 2, (h - ch) // 2, cw, ch


def _abrir_rgb(src: Path):
    from PIL import Image, ImageOps
    with Image.open(src) as im:
        im.seek(0)
        return ImageOps.exif_transpose(im).convert("RGB")


def _abrir_rgba(src: Path):
    """Como _abrir_rgb, mas mantém o fundo transparente."""
    from PIL import Image, ImageOps
    with Image.open(src) as im:
        im.seek(0)
        return ImageOps.exif_transpose(im).convert("RGBA")


def _ajustada(im, prop: float):
    """Imagem inteira sobre um fundo feito dela mesma, ampliado e desfocado."""
    from PIL import ImageEnhance, ImageFilter, ImageOps
    w, h = im.size
    tam = (w, round(w / prop)) if w / h > prop else (round(h * prop), h)
    fundo = ImageOps.fit(im, tam).filter(ImageFilter.GaussianBlur(max(tam) / 30))
    fundo = ImageEnhance.Brightness(fundo).enhance(0.7)
    fundo.paste(im, ((tam[0] - w) // 2, (tam[1] - h) // 2))
    return fundo


def ajustar_imagem(src: Path, destino: str, modo: str, caixa: tuple | None = None):
    """Devolve a imagem PIL pronta: recortar (caixa), preencher (centro) ou ajustar (bordas)."""
    im = _abrir_rgb(src)
    prop = proporcao_destino(destino)
    if modo == "recortar":
        x, y, cw, ch = caixa or caixa_central(*im.size, prop)
        return im.crop((x, y, x + cw, y + ch))
    if modo == "preencher":
        x, y, cw, ch = caixa_central(*im.size, prop)
        return im.crop((x, y, x + cw, y + ch))
    if modo == "ajustar":
        return _ajustada(im, prop)
    return im


def copia_exibicao(src: Path, lado: int = 1400) -> tuple[Path, tuple[int, int]]:
    """Cópia reduzida (PNG) para mostrar na tela de recorte + o tamanho real da imagem."""
    im = _abrir_rgb(src)
    tam = im.size
    im.thumbnail((lado, lado))
    dst = CACHE / "importar-exibicao.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst)
    return dst, tam


def previa_ajuste(src: Path, destino: str, modo: str, caixa: tuple | None = None,
                  largura: int = 480) -> Path:
    im = ajustar_imagem(src, destino, modo, caixa)
    im.thumbnail((largura, largura))
    dst = CACHE / f"previa-importar-{modo}.png"
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst)
    return dst


def _nome_livre(pasta: Path, base: str, ext: str) -> Path:
    dst, n = pasta / f"{base}{ext}", 2
    while dst.exists():
        dst, n = pasta / f"{base}-{n}{ext}", n + 1
    return dst


def importar_imagem(src: Path, destino: str, modo: str = "original",
                    caixa: tuple | None = None) -> tuple[bool, Path | None, str]:
    """Copia `src` para a pasta do destino (ajustada conforme `modo`). Devolve (ok, novo, msg)."""
    if not src.is_file() or src.suffix.lower() not in IMG_EXT:
        return False, None, "arquivo de imagem não encontrado"
    pasta = pasta_destino(destino)
    pasta.mkdir(parents=True, exist_ok=True)
    try:
        if modo == "original":
            if src.resolve().parent == pasta.resolve():
                return True, src, f"{src.name} já está em {pasta.name}"
            dst = _nome_livre(pasta, src.stem, src.suffix.lower())
            shutil.copy2(src, dst)
        else:
            dst = _nome_livre(pasta, f"{src.stem}-{MODOS_IMPORTAR[modo]}", ".png")
            ajustar_imagem(src, destino, modo, caixa).save(dst)
    except (OSError, ValueError) as e:
        return False, None, f"erro: {e}"
    return True, dst, commit(f"{DESTINOS[destino]}: imagem importada ({dst.name})")


# ================================================================ área de trabalho
def gifs() -> list[Path]:
    GIFS.mkdir(parents=True, exist_ok=True)
    return sorted(p for p in GIFS.iterdir() if p.suffix.lower() in {".gif", ".png", ".webp"})


def gif_atual() -> Path | None:
    p = cfg_get(W_GIF + ".image_path")
    return Path(os.path.expanduser(p)) if p else None


def aplicar_gif(p: Path) -> Resultado:
    caminho = str(p)
    if p.is_relative_to(HOME):                       # "~/…": vale em qualquer máquina
        caminho = "~/" + str(p.relative_to(HOME))
    ok, out = cfg_set(W_GIF + ".image_path", caminho)
    return feito(ok, f"GIF da área de trabalho: {p.name}", out)


def adicionar_gif(src: Path) -> Resultado:
    if not src.is_file():
        return False, "arquivo não encontrado"
    return aplicar_gif(copiar_para(src, GIFS))


def frase_atual() -> tuple[str, str]:
    return cfg_get(W_CITACAO + ".description"), cfg_get(W_AUTOR + ".title").removeprefix("— ")


def salvar_frase(texto: str, autor: str) -> Resultado:
    ok1, o1 = cfg_set(W_CITACAO + ".description", texto.strip())
    ok2, o2 = cfg_set(W_AUTOR + ".title", f"— {autor.strip()}" if autor.strip() else "")
    return feito(ok1 and ok2, "Citação da área de trabalho atualizada", o1 or o2)


# ================================================================ paleta
PALETAS = {
    "sidera": ("Sidera (azul-noite)", ("custom", "Sidera")),
    "rosa": ("Sidera Rosa (alternativa)", ("custom", "Sidera Rosa")),
    "wall": ("Gerada do papel de parede", ("wallpaper", "m3-content")),
}


# Até 01/01/2027 a "Sidera Rosa" tinha outro nome: quem já a usava, ou tem um perfil salvo com ela, não perde a escolha.
PALETAS_DIR = CFG / "noctalia/palettes"
ROSA_ANTIGA = "Sidera Yuno"


def _nome_novo_paleta(valor: str) -> str:
    return valor.replace(ROSA_ANTIGA, "Sidera Rosa")


def paleta_disponivel(chave: str) -> bool:
    return chave != "rosa" or any((PALETAS_DIR / f"{n}.json").exists() for n in ("Sidera Rosa", ROSA_ANTIGA))


def paleta_atual() -> str:
    ok, out = nmsg("color-scheme-get")
    return _nome_novo_paleta(out) if ok else "?"


def rofi_do_estilo() -> list[str]:
    """O que muda nas janelas do rofi com a aparência Nanquim em uso; vazio no estilo Sidera."""
    try:
        return ["-theme-str", (CFG / "sidera" / "nanquim-launcher.rasi").read_text()]
    except OSError:
        return []


def aplicar_paleta(chave: str) -> Resultado:
    nome, alvo = PALETAS[chave]
    import sidera_nanquim                              # ele usa este módulo
    if sidera_nanquim.ativo() and sidera_nanquim.tema_pb():
        sidera_nanquim.aplicar_paleta_guardada(*alvo)
        return True, f"Paleta {nome} guardada. Aparece na versão Colorida do Nanquim e no estilo Sidera."
    nova, velha = PALETAS_DIR / "Sidera Rosa.json", PALETAS_DIR / f"{ROSA_ANTIGA}.json"
    if chave == "rosa" and not nova.exists() and velha.exists():
        nova.write_text(_nome_novo_paleta(velha.read_text()))
    ok, out = nmsg("color-scheme-set", *alvo)
    if ok:
        nmsg("templates-apply")
        sidera_nanquim.acompanhar_paleta()
    r = feito(ok, f"Paleta: {nome}", out)
    import sidera_zen                                  # ele usa este módulo
    if ok and sidera_zen.CONF.exists() and sidera_zen.conf()["CORES"] == "1" and sidera_zen.rodando():
        return True, f"Paleta {nome} em uso. No Zen, as cores novas entram ao reiniciar o navegador."
    return r


# ================================================================ áreas de trabalho
N_AREAS = 7
ESTILOS_AREAS = {
    "pontos": "Pontos (a ativa em destaque)",
    "numeros": "Números",
    "simbolos": "Símbolos",
}
CONJUNTOS_SIMBOLOS = {
    "formas": ["●", "◆", "▲", "■", "★", "♥", "♪"],
    "astros": ["☉", "☽", "☿", "♀", "♂", "♃", "♄"],
    "romanos": ["I", "II", "III", "IV", "V", "VI", "VII"],
    "gregas": ["α", "β", "γ", "δ", "ε", "ζ", "η"],
    "kanji": ["一", "二", "三", "四", "五", "六", "七"],
}


def _linha_areas(txt: str) -> re.Match | None:
    return re.search(r'(\[output\.' + re.escape(SAIDA) + r'\][^\[]*?)^workspaces[ \t]*=[ \t]*([^\n]+)$', txt, re.M | re.S)


def areas_atual() -> dict:
    """{'estilo': pontos|numeros|simbolos, 'simbolos': [..] ou []}."""
    simbolos: list[str] = []
    m = _linha_areas(UMBRIEL_SIDERA.read_text()) if UMBRIEL_SIDERA.exists() else None
    if m:
        nomes = _nomes_declarados(m.group(2))
        if nomes != [str(i) for i in range(1, len(nomes) + 1)]:
            simbolos = nomes
    if simbolos:
        estilo = "simbolos"
    elif cfg_get("widget.workspaces.show_labels") == "true":
        estilo = "numeros"
    else:
        estilo = "pontos"
    return {"estilo": estilo, "simbolos": simbolos}


def _umbriel_ok() -> Resultado:
    return run("umbriel", "config", "validate")


def _areas_json() -> list[dict]:
    ok, out = run("umbriel", "workspaces", "--json")
    try:
        return [w for w in json.loads(out) if w.get("output") == SAIDA] if ok else []
    except json.JSONDecodeError:
        return []


def _janelas() -> list[dict]:
    ok, out = run("umbriel", "windows", "--json")
    try:
        return json.loads(out) if ok else []
    except json.JSONDecodeError:
        return []


def _nomes_declarados(valor: str) -> list[str]:
    """Nomes das áreas a partir do valor de `workspaces` (lista ou número)."""
    try:
        v = tomllib.loads("x = " + valor.split("#")[0])["x"]
    except tomllib.TOMLDecodeError:
        return []
    return [str(i) for i in range(1, v + 1)] if isinstance(v, int) else [str(x) for x in v]


def _gravar_areas(nomes: list[str]) -> Resultado:
    """Grava `workspaces = [nomes]` em [output.<SAIDA>] e devolve cada janela à sua posição.

    Ao mudar os nomes, o Umbriel cria as áreas novas e mantém as ocupadas como extras;
    as janelas vão, pelo NOME, para a área nova da mesma posição, e as extras somem.
    """
    txt = UMBRIEL_SIDERA.read_text()
    m = _linha_areas(txt)
    if not m:
        return False, f"não achei [output.{SAIDA}] workspaces em sidera.toml"
    antigos = _nomes_declarados(m.group(2))
    padrao = nomes == [str(i) for i in range(1, len(nomes) + 1)]   # 1..N: grava só o número
    valor = str(len(nomes)) if padrao else json.dumps(nomes, ensure_ascii=False)
    novo = txt[:m.start(2)] + valor + txt[m.end(2):]
    if novo == txt:
        return True, ""
    # trava: só a linha `workspaces` pode mudar (um TOML truncado ainda passaria na validação)
    dif = [(a, b) for a, b in zip(txt.splitlines(), novo.splitlines()) if a != b]
    if len(txt.splitlines()) != len(novo.splitlines()) or len(dif) != 1 or not dif[0][1].startswith("workspaces"):
        return False, "edição inesperada em sidera.toml; nada foi alterado"

    def posicao(nome: str) -> int:
        if nome in antigos:
            return antigos.index(nome) + 1
        return int(nome) if nome.isdigit() and 1 <= int(nome) <= len(nomes) else 1

    areas = _areas_json()
    nome_da = {a["id"]: a["name"] for a in areas}
    ativa = posicao(next((a["name"] for a in areas if a.get("active")), antigos[0] if antigos else "1"))
    janelas = [(j["id"], posicao(nome_da.get(j.get("workspace"), "")), j.get("focused"))
               for j in _janelas() if j.get("output") == SAIDA and not j.get("scratchpad")]
    UMBRIEL_SIDERA.write_text(novo)
    ok, out = _umbriel_ok()
    if not ok:
        UMBRIEL_SIDERA.write_text(txt)
        return False, f"validação falhou, desfeito: {out}"
    for _ in range(30):                              # o Umbriel recarrega sozinho
        if set(nomes) <= {a["name"] for a in _areas_json()}:
            break
        time.sleep(0.1)
    # posição atual de cada nome (áreas sem nome só aceitam --index; as extras ficam no fim)
    indice: dict[str, int] = {}
    for a in _areas_json():
        indice.setdefault(a["name"], a["index"])
    destino = lambda pos: str(indice.get(nomes[pos - 1], pos))
    for jid, pos, _ in janelas:
        run("umbriel", "msg", "window-focus", jid)
        run("umbriel", "msg", "window-move-to-workspace-silent", "--index", destino(pos))
    run("umbriel", "msg", "workspace-switch", "--index", destino(ativa))
    foco = next((jid for jid, _, f in janelas if f), None)
    if foco:
        run("umbriel", "msg", "window-focus", foco)
    return True, ""


def aplicar_areas(estilo: str, simbolos: list[str] | None = None) -> Resultado:
    if estilo == "simbolos":
        simbolos = [s.strip() for s in (simbolos or []) if s.strip()]
        if len(simbolos) != N_AREAS or len(set(simbolos)) != N_AREAS:
            return False, f"são {N_AREAS} símbolos diferentes"
        ok, out = _gravar_areas(simbolos)
        r = [cfg_set("widget.workspaces.style", "regular"), cfg_set("widget.workspaces.show_labels", True),
             cfg_set("widget.workspaces.label_source", "name")]
        rotulo = "símbolos " + " ".join(simbolos)
    else:
        ok, out = _gravar_areas([str(i) for i in range(1, N_AREAS + 1)])
        if estilo == "pontos":
            r = [cfg_set("widget.workspaces.style", "focus_hint"), cfg_set("widget.workspaces.show_labels", False)]
        else:
            r = [cfg_set("widget.workspaces.style", "regular"), cfg_set("widget.workspaces.show_labels", True),
                 cfg_set("widget.workspaces.label_source", "name")]
        rotulo = ESTILOS_AREAS[estilo].lower()
    if not ok:
        return False, out
    ok2 = all(x[0] for x in r)
    return feito(ok2, f"Áreas de trabalho: {rotulo}", "; ".join(x[1] for x in r if not x[0]))


# ================================================================ teclado
def layouts_ativos() -> str:
    ok, out = run("umbriel", "keyboard-layouts")
    return out.replace("\n", " | ") if ok else "?"


def teclados_conectados() -> list[dict]:
    """Teclados de verdade (com LEDs: EV=120013) ligados agora; interno = o do notebook (i8042/serio)."""
    achados = []
    try:
        for bloco in Path("/proc/bus/input/devices").read_text().split("\n\n"):
            n = re.search(r'N: Name="([^"]+)"', bloco)
            h = re.search(r"H: Handlers=(.*)", bloco)
            ev = re.search(r"B: EV=(\w+)", bloco)
            s = re.search(r"S: Sysfs=(.*)", bloco)
            if n and h and "kbd" in h.group(1).split() and ev and ev.group(1) == "120013":
                interno = bool(s and re.search(r"/(i8042|serio\d)/", s.group(1)))
                if not any(x["nome"] == n.group(1) for x in achados):
                    achados.append({"nome": n.group(1), "interno": interno})
    except OSError:
        pass
    return achados


def teclados_fisicos() -> list[str]:
    return [t["nome"] for t in teclados_conectados()]


TECLADO_GLOBAL = {
    "br": ("br", "", "só ABNT2"),
    "brus": ("br,us", ",intl", "ABNT2 + US Internacional"),
}
MODELOS_TECLADO = [("abnt2", "ABNT2 (brasileiro)"), ("pc105", "Internacional (pc105)"), ("pc104", "Americano (pc104)")]
# Layout por teclado: chave → (rótulo, layout, variant, model). ABNT2 = o padrão global (sem bloco próprio).
TECLADO_LAYOUTS = {"br": ("ABNT2", "br", "", "abnt2"),
                   "us": ("US", "us", "", "pc104"),
                   "intl": ("US Internacional", "us", "intl", "pc104")}
TECLADOS_CONF = CFG / "sidera" / "teclados.json"      # fora do repo: nomes dos aparelhos do usuário


def teclado_global(chave: str) -> Resultado:
    layout, variant, rotulo = TECLADO_GLOBAL[chave]
    txt = UMBRIEL_SIDERA.read_text()
    # troca só os valores entre aspas, mantendo o alinhamento do arquivo
    novo, n = re.subn(r'(\[input\.keyboard\][^\[]*?layout\s*=\s*)"[^"]*"(\s*\n\s*variant\s*=\s*)"[^"]*"',
                      lambda m: f'{m.group(1)}"{layout}"{m.group(2)}"{variant}"', txt, count=1, flags=re.S)
    if n != 1:
        return False, "não consegui editar [input.keyboard] em sidera.toml"
    UMBRIEL_SIDERA.write_text(novo)
    ok, out = _umbriel_ok()
    if not ok:
        UMBRIEL_SIDERA.write_text(txt)
        return False, f"validação falhou, desfeito: {out}"
    return True, commit(f"Teclado: {rotulo}")


def teclados_conf() -> dict:
    """{'perguntar': bool, 'conhecidos': {nome: 'br'|'us'|'intl'}}. Sem o arquivo, lê os blocos antigos."""
    try:
        d = json.loads(TECLADOS_CONF.read_text())
    except (OSError, json.JSONDecodeError):
        d = {}
        try:
            for nome, lay, var in re.findall(r'name\s*=\s*"([^"]+)"\s*\nlayout\s*=\s*"([^"]*)"\s*\n'
                                             r'variant\s*=\s*"([^"]*)"', TECLADOS.read_text()):
                chave = next((k for k, v in TECLADO_LAYOUTS.items() if (v[1], v[2]) == (lay, var)), "br")
                d.setdefault("conhecidos", {})[nome] = chave
        except OSError:
            pass
    d.setdefault("perguntar", True)
    d.setdefault("conhecidos", {})
    d["conhecidos"] = {k: v for k, v in d["conhecidos"].items() if v in TECLADO_LAYOUTS}
    return d


def _gravar_teclados(d: dict) -> Resultado:
    """teclados.json + sidera-teclados.toml (um [[input.device]] por teclado que não é ABNT2); valida."""
    antigo_toml = TECLADOS.read_text() if TECLADOS.exists() else None
    antigo_json = TECLADOS_CONF.read_text() if TECLADOS_CONF.exists() else None
    blocos = ["# Sidera — layout por teclado. Gerado pelo app (Sistema → Teclados conhecidos);",
              "# a lista fica em ~/.config/sidera/teclados.json. ABNT2 segue o padrão de [input.keyboard]."]
    for nome, chave in sorted(d["conhecidos"].items()):
        if chave != "br":
            _, lay, var, mod = TECLADO_LAYOUTS[chave]
            blocos += ["", "[[input.device]]", f"name    = {json.dumps(nome, ensure_ascii=False)}",
                       f'layout  = "{lay}"', f'variant = "{var}"', f'model   = "{mod}"']
    TECLADOS_CONF.parent.mkdir(parents=True, exist_ok=True)
    TECLADOS_CONF.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n")
    TECLADOS.write_text("\n".join(blocos) + "\n")
    ok, out = _umbriel_ok()
    if not ok:
        TECLADOS.write_text(antigo_toml) if antigo_toml is not None else TECLADOS.unlink(missing_ok=True)
        TECLADOS_CONF.write_text(antigo_json) if antigo_json is not None else TECLADOS_CONF.unlink(missing_ok=True)
        return False, f"validação falhou, desfeito: {out}"
    return True, ""


def teclado_lembrar(nome: str, chave: str) -> Resultado:
    if chave not in TECLADO_LAYOUTS:
        return False, "layout desconhecido"
    d = teclados_conf()
    d["conhecidos"][nome] = chave
    ok, out = _gravar_teclados(d)
    return (True, f"{nome}: {TECLADO_LAYOUTS[chave][0]}") if ok else (False, out)


def teclado_esquecer(nome: str) -> Resultado:
    d = teclados_conf()
    if d["conhecidos"].pop(nome, None) is None:
        return True, f"{nome} não estava na lista"
    ok, out = _gravar_teclados(d)
    return (True, f"{nome} esquecido: o Sidera pergunta de novo ao conectar") if ok else (False, out)


def teclado_perguntar_novos(ligado: bool) -> Resultado:
    d = teclados_conf()
    d["perguntar"] = bool(ligado)
    ok, out = _gravar_teclados(d)
    return (True, "Pergunta ao conectar teclado novo: " + ("ligada" if ligado else "desligada")) if ok else (False, out)


def limpar_teclados() -> Resultado:
    d = teclados_conf()
    d["conhecidos"] = {}
    ok, out = _gravar_teclados(d)
    return (True, "Lista de teclados conhecidos apagada") if ok else (False, out)


def teclados_desconhecidos() -> list[str]:
    """Teclados externos ligados agora que o Sidera ainda não conhece (o interno segue o padrão)."""
    conhecidos = teclados_conf()["conhecidos"]
    return [t["nome"] for t in teclados_conectados() if not t["interno"] and t["nome"] not in conhecidos]


def teclado_perguntar(nome: str) -> str:
    """Notificação com os layouts; a resposta fica lembrada pelo nome. Fechar sem escolher = ABNT2."""
    ok, out = run("notify-send", "-a", "Sidera", "-u", "critical", "-i", "input-keyboard", "-w",
                  *[x for k, (rot, *_) in TECLADO_LAYOUTS.items()
                    for x in ("-A", f"{k}={sl.tr(rot).replace('Internacional', 'Intl.')}")],   # botão estreito
                  sl.tr(f"Teclado novo: {nome}"),
                  sl.tr("Qual é o layout dele? Fechar sem escolher deixa ABNT2. "
                        "Muda depois em App → Sistema → Teclados conhecidos."), timeout=24 * 3600)
    chave = out.strip() if out.strip() in TECLADO_LAYOUTS else "br"
    ok, msg = teclado_lembrar(nome, chave)
    if ok:
        avisar("Sidera: teclado", f"{nome} lembrado como {TECLADO_LAYOUTS[chave][0]}.")
    return chave


def luz_scroll_ligada() -> bool:
    ok, out = run("umbriel", "config", "get", "input.keyboard.options")
    return ok and XKB_BOOL["scrolllock:"] in out


def luz_scroll_acender() -> list[str]:
    """Acende a luz do Scroll Lock dos teclados externos (pelo logind: sem root, só a sessão ativa)."""
    acesos = []
    for led in Path("/sys/class/leds").glob("input*::scrolllock"):
        try:
            disp = led.resolve()
            if re.search(r"/(i8042|serio\d)/", str(disp)) or (led / "brightness").read_text().strip() != "0":
                continue
            ok, _ = run("busctl", "call", "org.freedesktop.login1", "/org/freedesktop/login1/session/auto",
                        "org.freedesktop.login1.Session", "SetBrightness", "ssu", "leds", led.name, "1")
            if ok:
                acesos.append((led / "device" / "name").read_text().strip())
        except OSError:
            continue
    return acesos


def vigia_teclados() -> None:
    """Autostart: ao ligar um teclado que o Sidera nunca viu, pergunta o layout (uma vez por nome)."""
    import threading
    perguntando: set[str] = set()
    trava = threading.Lock()

    def conferir() -> None:
        if luz_scroll_ligada():
            luz_scroll_acender()
        if not teclados_conf()["perguntar"]:
            return
        for nome in teclados_desconhecidos():
            with trava:
                if nome in perguntando:
                    continue
                perguntando.add(nome)

            def tarefa(n=nome):
                try:
                    teclado_perguntar(n)
                finally:
                    with trava:
                        perguntando.discard(n)
            threading.Thread(target=tarefa, daemon=True).start()

    conferir()                                        # os que já estavam ligados no login
    while True:
        proc = subprocess.Popen(["udevadm", "monitor", "--udev", "--subsystem-match=input"],
                                stdout=subprocess.PIPE, text=True)
        for linha in proc.stdout:
            if " add " in linha:
                time.sleep(1.0)                       # o aparelho cria vários nós de uma vez
                conferir()
        proc.wait()
        time.sleep(5)                                 # o monitor caiu: recomeça


# ================================================================ bateria
def bateria_info() -> dict:
    ide = list(Path("/sys/bus/platform/drivers/ideapad_acpi").glob("*/conservation_mode"))
    if ide:
        f = ide[0]
        return {"tipo": "ideapad", "arq": f, "gravavel": os.access(f, os.W_OK),
                "ligado": f.read_text().strip() == "1"}
    for bat in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        s, e = bat / "charge_control_start_threshold", bat / "charge_control_end_threshold"
        if e.exists():
            return {"tipo": "limiar", "start": s, "end": e,
                    "gravavel": os.access(e, os.W_OK) and (not s.exists() or os.access(s, os.W_OK)),
                    "valor": (s.read_text().strip() if s.exists() else "?", e.read_text().strip())}
    return {"tipo": None}


def bateria_descricao(i: dict | None = None) -> str:
    i = i or bateria_info()
    if i["tipo"] == "ideapad":
        return ("IdeaPad — conservation mode: "
                + ("LIGADO (para em ~60%)" if i["ligado"] else "desligado (carrega até 100%)"))
    if i["tipo"] == "limiar":
        return f"Limite atual: começa a carregar em {i['valor'][0]}%, para em {i['valor'][1]}%"
    return "Este notebook não expõe limite de carga ao sistema."


def bateria_opcoes(i: dict | None = None) -> list[tuple[str, str]]:
    """[(chave, rótulo)] conforme o notebook."""
    i = i or bateria_info()
    if i["tipo"] == "ideapad":
        return [("ide1", "Ligar (~60%)"), ("ide0", "Desligar (100%)")]
    if i["tipo"] == "limiar":
        return [("lim", "ThinkPad: 75–80% (recomendado)"), ("cheio", "Carregar até 100%")]
    return []


def bateria_aplicar(chave: str) -> Resultado:
    i = bateria_info()
    if not i.get("gravavel"):
        return False, "sem permissão: falta a regra udev do Sidera (rode o instalar.sh)"
    pares, msg = {
        "ide1": ([(i.get("arq"), "1")], "Conservation mode ligado (~60%)"),
        "ide0": ([(i.get("arq"), "0")], "Conservation mode desligado (100%)"),
        "lim": ([(i.get("end"), "80"), (i.get("start"), "75")], "Limite 75–80%"),
        "cheio": ([(i.get("end"), "100"), (i.get("start"), "95")], "Carga até 100%"),
    }[chave]
    try:
        for f, v in pares:
            if f and f.exists():
                f.write_text(v)
    except OSError as e:
        return False, f"erro: {e}"
    return True, f"{msg} — feito (no boot a regra udev religa o limite)"


# ================================================================ tela de boot (Plymouth)
BOOT_SCRIPT = next((p for p in (PROGRAMAS / "tela-de-boot",) if p.is_file()), DADOS / "iso/plymouth-sidera/instalar-neste-pc.sh")


BOOT_TELAS = {"tema": ("Acompanhar o tema", "Sidera ou Nanquim, conforme o estilo em uso"),
              "sidera": ("Sempre Sidera", "A Órbita, com a Vésper ou com a estrela, como em Mascote"),
              "nanquim-pb": ("Sempre Nanquim, preto e branco", "O quadro com a lua e a cidade"),
              "nanquim-cor": ("Sempre Nanquim, colorida", "O quadro com a lua e a cidade, em azul"),
              "sistema": ("A do sistema", "A que estava antes do Sidera")}
BOOT_NOMES = {"sidera": "Órbita, com a Vésper", "sidera-estrela": "Órbita, com a estrela",
              "sidera-nanquim-pb": "Nanquim, preto e branco", "sidera-nanquim-cor": "Nanquim, colorida"}
BOOT_CONF = CFG / "sidera" / "boot.json"


def boot_alvo(escolha: str) -> str:
    """O tema do Plymouth para uma escolha; vazio é a tela do sistema."""
    import sidera_mascote
    import sidera_nanquim as sn
    if escolha == "tema":
        escolha = ("nanquim-pb" if sn.tema_pb() else "nanquim-cor") if sn.estilo() == "nanquim" else "sidera"
    if escolha == "sidera":
        return "sidera" if sidera_mascote.pc()["boot"] else "sidera-estrela"
    return "" if escolha == "sistema" else f"sidera-{escolha}"


def boot_status() -> dict:
    """{'pode', 'ligada', 'texto', 'atual', 'escolha', 'pendente'}: sem root só dá para ler o tema escolhido (o initramfs é só do root)."""
    if not (shutil.which("plymouth-set-default-theme") and shutil.which("dracut") and shutil.which("dnf")):
        return {"pode": False, "ligada": False, "atual": "", "escolha": "sistema", "pendente": False,
                "texto": "Só no Fedora com o Plymouth: neste sistema o boot fica como está."}
    ok, tema = run("plymouth-set-default-theme")
    tema = tema.strip() if ok else ""
    ligada = tema in BOOT_NOMES
    try:
        escolha = json.loads(BOOT_CONF.read_text()).get("tela")
    except (OSError, ValueError, AttributeError):
        escolha = None
    if escolha not in BOOT_TELAS:                            # nunca escolheu: é a que está em uso
        escolha = "sistema" if not ligada else tema.removeprefix("sidera-") if "nanquim" in tema else "sidera"
    return {"pode": BOOT_SCRIPT.is_file(), "ligada": ligada, "atual": tema, "escolha": escolha,
            "pendente": BOOT_SCRIPT.is_file() and boot_alvo(escolha) != (tema if ligada else ""),
            "texto": BOOT_NOMES[tema] if ligada else f"A do sistema ({tema or 'padrão'})"}


def boot_lembrete() -> str:
    """Quem pediu para acompanhar o tema precisa autorizar a troca: o boot nunca muda sozinho."""
    s = boot_status()
    return " " + sl.tr("A tela de boot ainda é a anterior: aplique em Sistema, Tela de boot.") if s["pode"] and s["escolha"] == "tema" and s["pendente"] else ""


def boot_aplicar(escolha: str) -> Resultado:
    """Troca a tela de boot. Pede a senha (pkexec) e refaz o initramfs: um ou dois minutos. Só guarda a escolha se der certo."""
    if escolha not in BOOT_TELAS:
        return False, "tela de boot desconhecida"
    s = boot_status()
    if not s["pode"]:
        return False, s["texto"] if BOOT_SCRIPT.is_file() else "Não achei a tela de boot nesta instalação."
    alvo = boot_alvo(escolha)
    igual = alvo == (s["atual"] if s["ligada"] else "")
    if not igual:
        if not shutil.which("pkexec"):
            return False, "Falta o pkexec (pacote polkit)."
        try:
            r = subprocess.run(["pkexec", "/bin/bash", str(BOOT_SCRIPT), *(["aplicar", alvo] if alvo else ["voltar"])],
                               capture_output=True, text=True)      # sem prazo: cortar no meio do initramfs seria pior
        except OSError as e:
            return False, str(e)
        if r.returncode in (126, 127):
            return False, "Senha de administrador cancelada."
        if r.returncode != 0:
            linhas = [x for x in r.stderr.splitlines() if x.strip() and not x.startswith("dracut")]
            return False, (linhas[-1] if linhas else "Não deu certo") + " O boot continua como estava."
    try:
        BOOT_CONF.parent.mkdir(parents=True, exist_ok=True)
        BOOT_CONF.write_text(json.dumps({"tela": escolha}) + "\n")
    except OSError as e:
        return False, str(e)
    if igual:
        return True, "Escolha guardada. A tela de boot já é essa."
    return True, "Tela de boot trocada: aparece no próximo boot." if alvo else "A tela de boot anterior volta no próximo boot."


# ================================================================ backup
def tem_snapper() -> bool:
    return shutil.which("snapper") is not None


def tem_btrfs_assistant() -> bool:
    return shutil.which("btrfs-assistant-launcher") is not None


def criar_ponto(descricao: str) -> tuple[bool, list[str], str]:
    d = descricao.strip() or "ponto manual"
    linhas, tudo_ok = [], True
    for c in ("root", "home"):
        ok, out = run("snapper", "-c", c, "create", "--print-number", "-d", f"sidera: {d}")
        tudo_ok &= ok
        linhas.append(f"{c}: {'snapshot nº ' + out if ok else 'erro: ' + out}")
    return tudo_ok, linhas, commit(f"Ponto de restauração: {d}")


def listar_pontos(n: int = 15) -> str:
    partes = []
    for c in ("root", "home"):
        ok, out = run("snapper", "-c", c, "list")
        partes.append(f"── {c} ──\n" + "\n".join((out if ok else f"erro: {out}").splitlines()[-n:]))
    return "\n".join(partes)


# Constelação, o monitor de sistema (pasta constelacao/ deste repositório ou o pacote RPM)
def constelacao_instalado() -> bool:
    return any((p / "constelacao.py").is_file()
               for p in (PROGRAMAS.parent / "constelacao", Path("/usr/lib/sidera/constelacao"), Path("/usr/share/constelacao")))


def _constelacao_cmd(*args: str) -> Resultado:
    return run(str(Path(__file__).resolve().parent / "constelacao"), *args)


def constelacao_abrir(terminal: bool = False) -> Resultado:
    if not constelacao_instalado():
        return False, "O Constelação não está instalado (pacote constelacao)."
    prog = str(Path(__file__).resolve().parent / "constelacao")
    abrir(*(["kitty", prog, "terminal"] if terminal else [prog]))
    return True, "Constelação aberto" + (" no terminal." if terminal else ".")


def constelacao_registro() -> bool:
    """Se o serviço que guarda o histórico com a janela fechada está ligado."""
    return constelacao_instalado() and _constelacao_cmd("registro")[1].strip() == "ligado"


def constelacao_registrar(ligar: bool) -> Resultado:
    return _constelacao_cmd("registro", "ligar" if ligar else "desligar")


def abrir_btrfs_assistant() -> Resultado:
    if not tem_btrfs_assistant():
        return False, "Btrfs Assistant não instalado"
    abrir("btrfs-assistant-launcher")
    return True, "Btrfs Assistant aberto (vai pedir a senha)"


# ================================================================ player de música
APP_DIRS = [
    (Path("/usr/share/applications"), "dnf"),
    (Path("/usr/local/share/applications"), "local"),
    (HOME / ".local/share/applications", "local"),
    (Path("/var/lib/flatpak/exports/share/applications"), "Flatpak"),
    (HOME / ".local/share/flatpak/exports/share/applications", "Flatpak (usuário)"),
]


def _exec_limpo(exec_: str) -> str:
    """Tira os códigos %U/%f… e os marcadores @@ do Exec do .desktop."""
    partes = [t for t in exec_.split() if not re.fullmatch(r"%[a-zA-Z]|@@[a-z]?", t)]
    return " ".join(partes)


def players_instalados() -> list[dict]:
    """Apps de música de qualquer origem: .desktop (dnf, Flatpak, local) e AppImages."""
    import configparser
    achados: dict[str, dict] = {}
    lang = (os.environ.get("LANG") or "pt_BR").split(".")[0]
    for pasta, origem in APP_DIRS:
        if not pasta.is_dir():
            continue
        for f in sorted(pasta.glob("*.desktop")):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            cp.optionxform = str
            try:
                cp.read(f, encoding="utf-8")
                e = cp["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if e.get("NoDisplay", "").lower() == "true" or e.get("Hidden", "").lower() == "true":
                continue
            cats = set(e.get("Categories", "").split(";"))
            audio = any(m.startswith("audio/") for m in e.get("MimeType", "").split(";"))
            if not ("Music" in cats or {"Audio", "Player"} <= cats or (audio and "Player" in cats)):
                continue
            cmd = _exec_limpo(e.get("Exec", ""))
            if not cmd:
                continue
            nome = e.get(f"Name[{lang}]") or e.get(f"Name[{lang[:2]}]") or e.get("Name", f.stem)
            orig = origem
            if origem == "dnf":
                ok, pkg = run("rpm", "-qf", "--qf", "%{NAME}", str(f))
                orig = f"dnf ({pkg})" if ok else "sistema"
            elif ".appimage" in cmd.lower():
                orig = "AppImage"
            achados.setdefault(f.stem, {"nome": nome, "cmd": cmd, "origem": orig,
                                        "appid": e.get("StartupWMClass") or f.stem})
    for pasta in (HOME / "Applications", HOME / ".local/bin"):
        if pasta.is_dir():
            for f in sorted(pasta.iterdir()):
                if f.suffix.lower() == ".appimage" and f.is_file():
                    nome = f.stem
                    while (novo := re.sub(r"[-_ ](x86_64|amd64|aarch64|linux|v?\d[\w.]*)$", "", nome, flags=re.I)) != nome:
                        nome = novo
                    nome = nome.replace("-", " ") or f.stem
                    achados.setdefault(str(f), {"nome": nome, "cmd": shlex.quote(str(f)),
                                                "origem": "AppImage", "appid": ""})
    return sorted(achados.values(), key=lambda d: d["nome"].lower())


def player_atual() -> dict:
    d = {"NOME": "", "CMD": "", "APPID": ""}
    if PLAYER_CONF.exists():
        for linha in PLAYER_CONF.read_text().splitlines():
            k, _, v = linha.partition("=")
            if k in d:
                try:
                    d[k] = " ".join(shlex.split(v))
                except ValueError:
                    d[k] = v
    return d


def gravar_player(nome: str, cmd: str, appid: str) -> Resultado:
    PLAYER_CONF.parent.mkdir(parents=True, exist_ok=True)
    PLAYER_CONF.write_text(
        "# Sidera — player de música do launcher (modo Música → \"Abrir player\").\n"
        "# Escolha pelo menu `sidera` → Player de música. APPID = app_id da janela (para focar).\n"
        f"NOME={shlex.quote(nome)}\nCMD={shlex.quote(cmd)}\nAPPID={shlex.quote(appid)}\n")
    return True, commit(f"Player de música: {nome}")


def player_manual(cmd: str, appid: str = "") -> Resultado:
    cmd = cmd.strip()
    if not cmd:
        return False, "digite o comando do player"
    prog = os.path.expanduser(shlex.split(cmd)[0])
    if shutil.which(prog) is None and not Path(prog).exists():
        return False, f"comando não encontrado: {prog}"
    return gravar_player(Path(prog).name, cmd, appid.strip())


# ================================================================ atalhos (Umbriel)
MODS = {"mod": "Mod", "super": "Mod", "ctrl": "Ctrl", "control": "Ctrl", "alt": "Alt", "shift": "Shift"}
ORDEM_MODS = ["Mod", "Ctrl", "Alt", "Shift"]
NOMES_TECLAS = {"comma": ",", "period": ".", "slash": "/", "space": "Espaço", "return": "Enter",
                "tab": "Tab", "escape": "Esc", "left": "←", "right": "→", "up": "↑", "down": "↓",
                "print": "Print", "backspace": "Backspace", "delete": "Delete", "minus": "-",
                "equal": "=", "semicolon": ";", "apostrophe": "'"}

# Nomes amigáveis para as ações do Sidera (o resto mostra a ação crua).
ACOES = [
    (r"sidera-launcher", "Launcher (rofi)"),
    (r"bin/constelacao", "Constelação: monitor de sistema"),
    (r"sidera-ajuda", "Ajuda: lista de atalhos (com busca)"),
    (r"sidera-nanquim papeis", "Papéis de parede em faixas (Nanquim)"),
    (r"sidera-nanquim musica", "Música e equalizador (Nanquim)"),
    (r"sidera-captura gravar", "Gravar a tela direto (de novo: para)"),
    (r"sidera-captura", "Captura: foto e vídeo da tela"),
    (r"^overview-toggle spread", "Visão geral da área atual"),
    (r"^workspace-toggle-show-desktop", "Mostrar a área de trabalho"),
    (r"desktop-widgets-toggle$", "Mostrar/esconder os widgets"),
    (r"volume-up", "Aumentar volume"),
    (r"volume-down", "Diminuir volume"),
    (r"volume-mute", "Silenciar"),
    (r"mic-mute", "Silenciar microfone"),
    (r"brightness-up", "Aumentar brilho"),
    (r"brightness-down", "Diminuir brilho"),
    (r"media toggle", "Tocar / pausar"),
    (r"media next", "Próxima faixa"),
    (r"media previous", "Faixa anterior"),
    (r"media stop", "Parar mídia"),
    (r"sidera-app", "App Sidera (ajustes do tema)"),
    (r"kitty --class sidera-tui", "Menu sidera no terminal"),
    (r"^overview-toggle", "Visão geral das janelas"),
    (r"panel-toggle control-center", "Central de controle"),
    (r"settings-toggle", "Configurações do Noctalia"),
    (r"^cheatsheet-toggle", "Colinha do Umbriel"),
    (r"^window-close", "Fechar janela"),
    (r"^window-toggle-maximize$", "Maximizar / restaurar"),
    (r"^window-minimize", "Minimizar"),
    (r"window-set-region left", "Metade esquerda"),
    (r"window-set-region right", "Metade direita"),
    (r"^window-toggle-fullscreen", "Tela cheia"),
    (r"^window-focus-left", "Focar janela à esquerda"),
    (r"^window-focus-right", "Focar janela à direita"),
    (r"^window-focus-up", "Focar janela acima"),
    (r"^window-focus-down", "Focar janela abaixo"),
    (r"^workspace-previous", "Área anterior"),
    (r"^workspace-next", "Próxima área"),
    (r"^window-move-to-workspace-previous", "Levar janela p/ área anterior"),
    (r"^window-move-to-workspace-next", "Levar janela p/ próxima área"),
    (r"panel-toggle clipboard", "Área de transferência (Noctalia)"),
    (r"spawn luciole", "Arquivos (Luciole)"),
    (r"spawn firefox", "Firefox"),
    (r"spawn kitty$", "Kitty"),
    (r"sidera-ayugram", "AyuGram"),
    (r"sidera-navegador", "Zen: nova aba para buscar"),
    (r"screenshot-region", "Captura de região"),
    (r"session lock$", "Bloquear"),
    (r"session suspend", "Suspender"),
    (r"^keyboard-layout-next", "Trocar layout do teclado"),
    (r"^workspace-switch --index (\d+)", "Ir para a área {0}"),
    (r"^window-move-to-workspace --index (\d+)", "Levar janela para a área {0}"),
    (r"^window-toggle-maximize-to-edges", "Maximizar até as bordas"),
    (r"^window-toggle-windowed-fullscreen", "Tela cheia dentro da janela"),
    (r"^window-toggle-floating", "Flutuante / encaixada"),
    (r"^window-toggle-pinned", "Fixar em todas as áreas"),
    (r"^window-focus-next", "Focar próxima janela"),
    (r"^workspace-focus-last", "Área anterior (última usada)"),
    (r"^session-quit", "Sair do Umbriel"),
    (r"^shortcuts-inhibit-toggle", "Pausar atalhos do sistema"),
    (r"^zoom-in", "Lupa: aproximar"),
    (r"^zoom-out", "Lupa: afastar"),
    (r"window-restore-from-scratchpad", "Trazer do scratchpad"),
    (r"window-move-to-scratchpad", "Mandar para o scratchpad"),
    (r"scratchpad-focus-next", "Próxima do scratchpad"),
    (r"panel-toggle session", "Menu de energia"),
    (r"panel-toggle launcher", "Launcher do Noctalia"),
    (r"session lock-and-suspend", "Bloquear e suspender"),
    (r"wifi-toggle", "Wi-Fi liga/desliga"),
    (r"bluetooth-toggle", "Bluetooth liga/desliga"),
    (r"keyboard-backlight-up", "Luz do teclado +"),
    (r"keyboard-backlight-down", "Luz do teclado −"),
    (r"keyboard-backlight-toggle", "Luz do teclado liga/desliga"),
    (r"touchpad", "Touchpad liga/desliga"),
    (r"settings-open display", "Configurações de tela"),
    (r"gnome-calculator", "Calculadora"),
    (r"nautilus", "Arquivos (Nautilus)"),
    (r"window-set-region top_left", "Quarto superior esquerdo"),
    (r"window-set-region top_right", "Quarto superior direito"),
    (r"window-set-region bottom_left", "Quarto inferior esquerdo"),
    (r"window-set-region bottom_right", "Quarto inferior direito"),
    (r"window-set-region top", "Metade de cima"),
    (r"window-set-region bottom", "Metade de baixo"),
    (r"^window-center", "Centralizar"),
    (r"^window-clear-region", "Voltar ao tamanho e posição de antes"),
    (r"^window-set-region (\S+)", "Encaixar: {0}"),
    (r"^column-move-left", "Mover coluna à esquerda (lado a lado)"),
    (r"^column-move-right", "Mover coluna à direita (lado a lado)"),
    (r"^column-toggle-tabbed", "Agrupar em abas (lado a lado)"),
    (r"^window-consume-from-left", "Puxar janela da esquerda (lado a lado)"),
    (r"^window-consume-from-right", "Puxar janela da direita (lado a lado)"),
    (r"^window-consume-right", "Empurrar janela à direita (lado a lado)"),
    (r"^window-cycle-primary-extent-back", "Largura anterior (lado a lado)"),
    (r"^window-cycle-primary-extent", "Próxima largura (lado a lado)"),
    (r"^window-focus-switch-floating", "Focar flutuante ⇄ encaixada"),
    (r"^window-modify-primary-extent \+", "Mais largura (lado a lado)"),
    (r"^window-modify-primary-extent -", "Menos largura (lado a lado)"),
    (r"^window-modify-secondary-extent \+", "Mais altura (lado a lado)"),
    (r"^window-modify-secondary-extent -", "Menos altura (lado a lado)"),
    (r"^window-move-down", "Mover janela para baixo (lado a lado)"),
    (r"^window-move-up", "Mover janela para cima (lado a lado)"),
    (r"window-switcher hold reverse", "Janela anterior (Alt+Tab)"),
    (r"window-switcher hold", "Alternar janelas"),
]


def _acao_texto(v) -> str:
    return v.get("action", "") if isinstance(v, dict) else str(v)


def nome_acao(acao: str) -> str:
    for padrao, nome in ACOES:
        m = re.search(padrao, acao)
        if m:
            return nome.format(*m.groups())
    tipo, valor = tipo_da_acao(acao)
    if tipo == "app":
        return nome_app(valor)
    if tipo == "comando":
        return f"Abrir {valor}" if re.fullmatch(r"[\w.\-/]+", valor) else f"Comando: {valor}"
    return acao


def nome_app(ident: str) -> str:
    """Nome do app no menu, pelo .desktop (o do usuário vence o do sistema)."""
    lang = (os.environ.get("LANG") or "pt_BR").split(".")[0]
    for pasta, _o in reversed(APP_DIRS):
        f = pasta / f"{ident}.desktop"
        try:
            linhas = f.read_text(encoding="utf-8").splitlines() if f.is_file() else []
        except (OSError, UnicodeDecodeError):
            continue
        campos: dict[str, str] = {}
        secao = ""
        for l in linhas:
            if l.startswith("["):
                secao = l.strip()
            elif secao == "[Desktop Entry]" and "=" in l and not l.startswith("#"):
                k, v = l.split("=", 1)
                campos.setdefault(k.strip(), v.strip())
        if campos:
            return campos.get(f"Name[{lang}]") or campos.get(f"Name[{lang[:2]}]") or campos.get("Name", ident)
    return ident


def normalizar(combo: str) -> tuple[frozenset, str]:
    partes = combo.split("+")
    mods = frozenset(MODS.get(p.lower(), p) for p in partes[:-1])
    return mods, partes[-1].lower()


def combo_texto(mods: set | frozenset, tecla: str) -> str:
    """Forma do arquivo: 'Mod+Shift+Comma'."""
    t = tecla if len(tecla) > 1 else tecla.upper()
    t = t[0].upper() + t[1:] if not t.startswith("XF86") else t
    return "+".join([m for m in ORDEM_MODS if m in mods] + [t])


FN_NOMES = {"audioraisevolume": "Volume +", "audiolowervolume": "Volume −", "audiomute": "Mudo",
            "audiomicmute": "Microfone mudo", "audioplay": "Play", "audiopause": "Pausa", "audiostop": "Parar",
            "audionext": "Próxima", "audioprev": "Anterior", "monbrightnessup": "Brilho +",
            "monbrightnessdown": "Brilho −", "kbdbrightnessup": "Luz do teclado +",
            "kbdbrightnessdown": "Luz do teclado −", "kbdlightonoff": "Luz do teclado", "wlan": "Modo avião/Wi-Fi",
            "touchpadtoggle": "Touchpad", "touchpadon": "Touchpad ligar", "touchpadoff": "Touchpad desligar",
            "calculator": "Calculadora", "explorer": "Explorador", "mycomputer": "Meu computador",
            "homepage": "Página inicial", "www": "Navegador", "search": "Busca", "tools": "Ferramentas",
            "screensaver": "Proteção de tela", "display": "Tela/projetor", "favorites": "Favoritos",
            "poweroff": "Desligar", "sleep": "Dormir", "suspend": "Suspender", "bluetooth": "Bluetooth"}


def combo_bonito(combo: str) -> str:
    """Forma para mostrar: 'Super+Shift+,'."""
    mods, tecla = normalizar(combo)
    if tecla.startswith("xf86"):                       # teclas especiais: "Fn Volume +"
        nome = FN_NOMES.get(tecla[4:], combo.split("+")[-1][4:])
        return "+".join([{"Mod": "Super"}.get(m, m) for m in ORDEM_MODS if m in mods] + [f"Fn {nome}"])
    if tecla in MODS:                                  # tecla sozinha: "Mod" = Super
        return "+".join([{"Mod": "Super"}.get(m, m) for m in ORDEM_MODS if m in mods]
                        + [{"Mod": "Super"}.get(MODS[tecla], MODS[tecla])]) + (" (sozinha)" if not mods else "")
    t = NOMES_TECLAS.get(tecla, tecla.upper() if len(tecla) == 1 else combo.split("+")[-1])
    if tecla == "slash" and "Shift" in mods:          # Shift+/ = ? (ABNT2 e US)
        mods, t = mods - {"Shift"}, "?"
    return "+".join([{"Mod": "Super"}.get(m, m) for m in ORDEM_MODS if m in mods] + [t])


def combo_de_texto(txt: str) -> str | None:
    """'Super+Shift+k' / 'ctrl+alt+t' / 'Super+?' → forma do arquivo ('Mod+Shift+K'); None se inválido."""
    partes = [x.strip() for x in txt.replace(" ", "").split("+") if x.strip()]
    if not partes:
        return None
    *mods_txt, tecla = partes
    mods = set()
    for m in mods_txt:
        if m.lower() not in MODS:
            return None
        mods.add(MODS[m.lower()])
    inverso = {v.lower(): k for k, v in NOMES_TECLAS.items()} | {"?": "slash", "esc": "escape", "enter": "return"}
    if tecla == "?":
        mods.add("Shift")
    tecla = inverso.get(tecla.lower(), tecla)
    if tecla.lower() in MODS and not mods:                  # "Super" sozinha
        return MODS[tecla.lower()]
    return combo_texto(mods, tecla)


def atalhos_ativos() -> dict[str, str]:
    """Todos os atalhos em vigor (pacote + Sidera), {combo: ação}."""
    ok, out = run("umbriel", "config", "get", "keybinds")
    try:
        return {k: _acao_texto(v) for k, v in json.loads(out).items()} if ok else {}
    except json.JSONDecodeError:
        return {}


def atalhos_sidera(com_fn: bool = False) -> list[dict]:
    """Atalhos definidos em sidera.toml, na ordem do arquivo: [{combo, acao, nome}]."""
    try:
        kb = tomllib.loads(UMBRIEL_SIDERA.read_text()).get("keybinds", {})
    except (OSError, tomllib.TOMLDecodeError):
        return []
    proprios = _nomes_proprios()
    lista = []
    for combo, v in kb.items():
        if not com_fn and combo.startswith("XF86"):
            continue
        acao = _acao_texto(v)
        lista.append({"combo": combo, "acao": acao, "nome": proprios.get(combo) or nome_acao(acao),
                      "nome_proprio": proprios.get(combo, "")})
    return lista


_RX_NOME = re.compile(r'^\s*"([^"]+)"\s*=.*#\s*nome:\s*(.+?)\s*$')


def _nomes_proprios() -> dict[str, str]:
    """Nomes dados pelo usuário: comentário `# nome: …` no fim da linha do atalho."""
    try:
        return {m.group(1): m.group(2) for l in UMBRIEL_SIDERA.read_text().splitlines() if (m := _RX_NOME.match(l))}
    except OSError:
        return {}


def conflitos(combo_novo: str, ignorar: str = "") -> list[tuple[str, str, bool]]:
    """[(combo, ação, é_do_sidera)] que já usam a mesma combinação."""
    alvo = normalizar(combo_novo)
    sidera = {normalizar(a["combo"]) for a in atalhos_sidera(com_fn=True)}
    ign = normalizar(ignorar) if ignorar else None
    return [(c, a, normalizar(c) in sidera) for c, a in atalhos_ativos().items()
            if normalizar(c) == alvo and normalizar(c) != ign]


def alterar_atalho(combo_antigo: str, combo_novo: str) -> Resultado:
    """Troca a tecla de um atalho do sidera.toml. Valida; se falhar, desfaz sozinho."""
    ok, out = _alterar_atalho(combo_antigo, combo_novo)
    if not ok or out == "a combinação é a mesma":
        return ok, out
    acao = next((a["nome"] for a in atalhos_sidera(True) if a["combo"] == combo_novo), combo_novo)
    return True, commit(f"Atalho: {acao} → {combo_bonito(combo_novo)}")


def _alterar_atalho(combo_antigo: str, combo_novo: str) -> Resultado:
    if normalizar(combo_antigo) == normalizar(combo_novo):
        return True, "a combinação é a mesma"
    if any(do_sidera for _, _, do_sidera in conflitos(combo_novo, ignorar=combo_antigo)):
        c = conflitos(combo_novo, ignorar=combo_antigo)[0]
        return False, f"{combo_bonito(combo_novo)} já é \"{nome_acao(c[1])}\" no Sidera"
    txt = UMBRIEL_SIDERA.read_text()
    padrao = re.compile(r'^(\s*)"' + re.escape(combo_antigo) + r'"(\s*=)', re.M)
    if len(padrao.findall(txt)) != 1:
        return False, f"não achei \"{combo_antigo}\" em sidera.toml"
    novo = padrao.sub(lambda m: f'{m.group(1)}"{combo_novo}"{m.group(2)}', txt)
    UMBRIEL_SIDERA.write_text(novo)
    ok, out = _umbriel_ok()
    if ok:
        time.sleep(0.6)
        ok = normalizar(combo_novo) in {normalizar(c) for c in atalhos_ativos()}
        out = out if ok else "o Umbriel não carregou o atalho novo"
    if not ok:
        UMBRIEL_SIDERA.write_text(txt)
        return False, f"validação falhou, desfeito: {out}"
    return True, "ok"



# ================================================================ adicionar, editar e remover atalhos
# Um atalho do Sidera é uma linha do [keybinds] do sidera.toml. O nome dado pelo usuário vai num
# comentário `# nome: …` no fim da linha. O Umbriel aceita ação inválida sem erro (o `config validate`
# passa), então as ações do Umbriel vêm só de uma lista fechada: as que o pacote ou o Sidera já usam.
TIPOS_ATALHO = [("app", "Abrir um aplicativo"), ("comando", "Rodar um comando"), ("umbriel", "Ação do sistema")]


def apps_atalho() -> list[dict]:
    """Apps com ícone no menu (qualquer origem): [{id, nome}], id = nome do .desktop sem extensão."""
    import configparser
    achados: dict[str, dict] = {}
    lang = (os.environ.get("LANG") or "pt_BR").split(".")[0]
    for pasta, _origem in reversed(APP_DIRS):          # o do usuário vence o do sistema
        if not pasta.is_dir():
            continue
        for f in sorted(pasta.glob("*.desktop")):
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            cp.optionxform = str
            try:
                cp.read(f, encoding="utf-8")
                e = cp["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if f.stem in achados or e.get("Type", "Application") != "Application":
                continue
            if e.get("NoDisplay", "").lower() == "true" or e.get("Hidden", "").lower() == "true":
                achados[f.stem] = {}                   # escondido: não oferecer nem o do sistema
                continue
            nome = e.get(f"Name[{lang}]") or e.get(f"Name[{lang[:2]}]") or e.get("Name", f.stem)
            achados[f.stem] = {"id": f.stem, "nome": nome}
    return sorted((a for a in achados.values() if a), key=lambda a: a["nome"].lower())


def acoes_umbriel() -> list[tuple[str, str]]:
    """[(ação, nome)] das ações do Umbriel (sem `spawn`) que o pacote ou o Sidera já usam."""
    vistas: dict[str, str] = {}
    for arq in (UMBRIEL_PACOTE, UMBRIEL_SIDERA):
        try:
            kb = tomllib.loads(arq.read_text()).get("keybinds", {})
        except (OSError, tomllib.TOMLDecodeError):
            continue
        for v in kb.values():
            a = _acao_texto(v).strip()
            if a and not a.startswith("spawn"):
                vistas.setdefault(a, nome_acao(a))
    for a, nome in ENCAIXES_TECLADO:
        vistas.setdefault(a, nome)
    return sorted(vistas.items(), key=lambda x: x[1].lower())


def acao_de(tipo: str, valor: str, original: str = "") -> str | None:
    """Monta a ação do Umbriel: app (id do .desktop), comando (texto livre) ou ação da lista.
    Se tipo e valor são os da ação `original`, devolve ela sem reescrever (`spawn kitty` continua igual)."""
    valor = valor.strip()
    if original and tipo_da_acao(original) == (tipo, valor):
        return original
    if not valor:
        return None
    if tipo == "app":
        return f"spawn gtk-launch {valor}" if re.fullmatch(r"[\w.\-@+]+", valor) else None
    if tipo == "comando":
        return "spawn sh -c " + shlex.quote(valor)
    if tipo == "umbriel":
        return valor if valor in dict(acoes_umbriel()) else None
    return None


def tipo_da_acao(acao: str) -> tuple[str, str]:
    """O inverso de `acao_de`: ('app', id) / ('comando', texto) / ('umbriel', ação)."""
    if m := re.fullmatch(r"spawn gtk-launch (\S+)", acao):
        return "app", m.group(1)
    if acao.startswith("spawn "):
        resto = acao[len("spawn "):]
        try:
            partes = shlex.split(resto)
        except ValueError:
            partes = []
        if len(partes) == 3 and partes[:2] == ["sh", "-c"]:
            return "comando", partes[2]
        return "comando", resto
    return "umbriel", acao


def _toml_valor(v) -> str:
    return ("true" if v else "false") if isinstance(v, bool) else json.dumps(v, ensure_ascii=False)


def _linha_atalho(combo: str, opcoes: dict, comentario: str) -> str:
    corpo = ", ".join(f"{k} = {_toml_valor(v)}" for k, v in opcoes.items())
    valor = _toml_valor(opcoes["action"]) if list(opcoes) == ["action"] else f"{{ {corpo} }}"
    linha = f"{json.dumps(combo)} = {valor}"
    return linha + (f"   # {comentario}" if comentario else "")


def _separar_comentario(resto: str):
    """'{ action = "x # y" } # nota' → (valor, 'nota'); o # dentro de aspas não conta."""
    for i in [i for i, ch in enumerate(resto) if ch == "#"] + [len(resto)]:
        try:
            return tomllib.loads("x =" + resto[:i])["x"], resto[i + 1:].strip()
        except tomllib.TOMLDecodeError:
            continue
    return None, ""


def atalho_salvar(combo_antigo: str, combo_novo: str, acao: str, nome: str = "") -> Resultado:
    """Cria (combo_antigo = "") ou edita um atalho do Sidera: tecla, ação e nome de uma vez.
    Valida com o Umbriel e confere que ele carregou; se falhar, desfaz sozinho. Faz commit."""
    ok, out = _atalho_salvar(combo_antigo, combo_novo, acao, nome)
    if not ok or out == "nada mudou":
        return ok, out
    rotulo = nome.strip() or nome_acao(acao)
    if combo_antigo:
        return True, commit(f"Atalho editado: {rotulo} ({combo_bonito(combo_novo)})")
    return True, commit(f"Atalho novo: {rotulo} ({combo_bonito(combo_novo)})")


def _atalho_salvar(combo_antigo: str, combo_novo: str, acao: str, nome: str) -> Resultado:
    nome = " ".join(nome.split()).replace("#", "")
    if not acao.strip() or "\n" in acao:
        return False, "falta a ação"
    if not combo_novo:
        return False, "falta a tecla"
    sid = [c for c in conflitos(combo_novo, ignorar=combo_antigo) if c[2]]
    if sid:
        return False, f"{combo_bonito(combo_novo)} já é \"{nome_acao(sid[0][1])}\" no Sidera"
    txt = UMBRIEL_SIDERA.read_text()
    comentario = f"nome: {nome}" if nome and nome != nome_acao(acao) else ""
    if not combo_antigo:
        if txt.count(_MARCA_FN) != 1:
            return False, "não achei o bloco das teclas especiais em sidera.toml"
        linha = _linha_atalho(combo_novo, {"action": acao, "repeat": False}, comentario)
        if "\n\n" + _MARCA_FN in txt:                # entra no fim do bloco, sem linha em branco a mais
            novo = txt.replace("\n\n" + _MARCA_FN, "\n" + linha + "\n\n" + _MARCA_FN, 1)
        else:
            novo = txt.replace(_MARCA_FN, linha + "\n\n" + _MARCA_FN, 1)
    else:
        rx = re.compile(r'^([ \t]*)"' + re.escape(combo_antigo) + r'"([ \t]*)=([^\n]*)$', re.M)
        achou = rx.findall(txt)
        if len(achou) != 1:
            return False, f"não achei \"{combo_antigo}\" em sidera.toml"
        recuo, espaco, resto = achou[0]
        v, velho_coment = _separar_comentario(resto)
        if v is None:
            return False, f"não entendi a linha de \"{combo_antigo}\""
        opcoes = dict(v) if isinstance(v, dict) else {"action": str(v)}
        acao_velha = opcoes.get("action", "")
        opcoes["action"] = acao
        if not comentario and acao == acao_velha and not velho_coment.startswith("nome:"):
            comentario = velho_coment                  # explicação antiga continua valendo
        espaco = " " * max(1, len(espaco) + len(combo_antigo) - len(combo_novo)) if espaco else " "
        linha = recuo + _linha_atalho(combo_novo, opcoes, comentario).replace('" = ', '"' + espaco + '= ', 1)
        novo = rx.sub(lambda _m: linha, txt, count=1)
    if novo == txt:
        return True, "nada mudou"
    ok, out = _gravar_umbriel(novo, {json.dumps(c) for c in (combo_antigo, combo_novo) if c})
    if not ok:
        return False, out
    alvo = normalizar(combo_novo)
    if not any(normalizar(c) == alvo and a == acao for c, a in atalhos_ativos().items()):
        UMBRIEL_SIDERA.write_text(txt)
        return False, "o Umbriel não carregou o atalho; desfeito"
    return True, "ok"


def atalho_remover(combo: str) -> Resultado:
    """Tira um atalho do sidera.toml. O Umbriel não tem "desligar atalho": se o pacote usar a mesma
    tecla, o padrão dele volta a valer (e é avisado)."""
    item = next((a for a in atalhos_sidera(True) if a["combo"] == combo), None)
    if not item:
        return True, "esse atalho já não existe"
    txt = UMBRIEL_SIDERA.read_text()
    novo, n = re.subn(r'^[ \t]*"' + re.escape(combo) + r'"[ \t]*=[^\n]*\n', "", txt, count=1, flags=re.M)
    if n != 1:
        return False, f"não achei \"{combo}\" em sidera.toml"
    while "\n\n\n" in novo and "\n\n\n" not in txt:     # não deixa buraco onde estava a linha
        novo = novo.replace("\n\n\n", "\n\n", 1)
    ok, out = _gravar_umbriel(novo, {json.dumps(combo)})
    if not ok:
        return False, out
    volta = [nome_acao(a) for c, a in atalhos_ativos().items() if normalizar(c) == normalizar(combo)]
    msg = commit(f"Atalho removido: {item['nome']} ({combo_bonito(combo)})")
    return True, msg + (f" — {combo_bonito(combo)} volta a ser o padrão do Umbriel: {volta[0]}" if volta else "")


# ================================================================ encaixe de janelas pelo teclado
# Tudo o que o Umbriel 1.1 sabe fazer com uma janela flutuante (modo stacking), sem nada sob medida.
ENCAIXES_TECLADO = [
    ("window-set-region left", "Metade esquerda"),
    ("window-set-region right", "Metade direita"),
    ("window-set-region top", "Metade de cima"),
    ("window-set-region bottom", "Metade de baixo"),
    ("window-set-region top_left", "Quarto superior esquerdo"),
    ("window-set-region top_right", "Quarto superior direito"),
    ("window-set-region bottom_left", "Quarto inferior esquerdo"),
    ("window-set-region bottom_right", "Quarto inferior direito"),
    ("window-toggle-maximize", "Maximizar / restaurar"),
    ("window-toggle-maximize-to-edges", "Maximizar sem espaço nem borda"),
    ("window-center", "Centralizar"),
    ("window-clear-region", "Voltar ao tamanho e posição de antes"),
    ("window-toggle-fullscreen", "Tela cheia"),
    ("window-minimize", "Minimizar"),
]
_MARCA_FN = "# --- Teclas especiais"


def encaixes_teclado() -> list[dict]:
    """[{acao, nome, combo (do Sidera ou ""), pacote (atalho do pacote que continua valendo)}]."""
    sidera = atalhos_sidera(com_fn=True)
    ativos = atalhos_ativos()
    meus = {normalizar(a["combo"]) for a in sidera}
    lista = []
    for acao, nome in ENCAIXES_TECLADO:
        combo = next((a["combo"] for a in sidera if a["acao"] == acao), "")
        pac = [c for c, a in ativos.items() if a == acao and normalizar(c) not in meus]
        lista.append({"acao": acao, "nome": nome, "combo": combo, "pacote": pac[0] if pac else ""})
    return lista


def definir_atalho_acao(acao: str, combo_novo: str) -> Resultado:
    """Dá (ou troca) o atalho do Sidera para uma ação. Valida; se falhar, desfaz sozinho."""
    antigo = next((a["combo"] for a in atalhos_sidera(True) if a["acao"] == acao), "")
    if antigo:
        return alterar_atalho(antigo, combo_novo)
    ok, out = _definir_atalho(acao, combo_novo)
    return (True, commit(f"Atalho: {nome_acao(acao)} → {combo_bonito(combo_novo)}")) if ok else (False, out)


def _definir_atalho(acao: str, combo_novo: str) -> Resultado:
    if any(do_sidera for _, _, do_sidera in conflitos(combo_novo)):
        c = conflitos(combo_novo)[0]
        return False, f"{combo_bonito(combo_novo)} já é \"{nome_acao(c[1])}\" no Sidera"
    txt = UMBRIEL_SIDERA.read_text()
    if txt.count(_MARCA_FN) != 1:
        return False, "não achei o bloco das teclas especiais em sidera.toml"
    linha = f'{json.dumps(combo_novo)} = {{ action = {json.dumps(acao)}, repeat = false }}\n'
    novo = txt.replace(_MARCA_FN, linha + "\n" + _MARCA_FN, 1).replace("\n\n\n" + _MARCA_FN, "\n\n" + _MARCA_FN)
    ok, out = _gravar_umbriel(novo, {f'"{combo_novo}"'})
    if not ok:
        return False, out
    if normalizar(combo_novo) not in {normalizar(c) for c in atalhos_ativos()}:
        UMBRIEL_SIDERA.write_text(txt)
        return False, "o Umbriel não carregou o atalho novo; desfeito"
    return True, "ok"


def _tirar_linha_atalho(combo: str) -> Resultado:
    txt = UMBRIEL_SIDERA.read_text()
    novo, n = re.subn(r'^\s*"' + re.escape(combo) + r'"\s*=.*\n', "", txt, count=1, flags=re.M)
    return _gravar_umbriel(novo, {f'"{combo}"'}) if n == 1 else (False, f"não achei {combo}")


def atalho_testar(combo_antigo: str, combo_novo: str, acao: str = "") -> Resultado:
    """Aplica o atalho novo como prévia: sem confirmar em 15 s, volta sozinho (mesmo vigia da escala)."""
    if previa_pendente("atalho"):
        previa_desfazer("atalho")
    if not combo_antigo and acao:
        ok, out = _definir_atalho(acao, combo_novo)
    else:
        ok, out = _alterar_atalho(combo_antigo, combo_novo)
        if out == "a combinação é a mesma":
            return False, out
    if not ok:
        return False, out
    nome = nome_acao(acao or _kb_acao(combo_novo))
    token = secrets.token_hex(6)
    CACHE.mkdir(parents=True, exist_ok=True)
    _previa_arq("atalho").write_text(json.dumps({"token": token, "antigo": combo_antigo, "novo": combo_novo,
                                                 "nome": nome, "prazo": time.time() + PREVIA_SEGUNDOS}))
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "vigia", "atalho", token],
                     start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, f"{nome}: {combo_bonito(combo_novo)} — confirme em {PREVIA_SEGUNDOS} s ou volta sozinho"


def remover_atalho_acao(acao: str) -> Resultado:
    """Tira do sidera.toml os atalhos desta ação. O Umbriel não tem "desligar atalho": se o pacote
    tiver um atalho para a mesma ação (ou outro uso da mesma tecla), ele volta a valer."""
    combos = [a["combo"] for a in atalhos_sidera(True) if a["acao"] == acao]
    if not combos:
        return True, "já estava sem atalho do Sidera"
    txt = UMBRIEL_SIDERA.read_text()
    novo = txt
    for c in combos:
        novo, n = re.subn(r'^\s*"' + re.escape(c) + r'"\s*=.*\n', "", novo, count=1, flags=re.M)
        if n != 1:
            return False, f"não achei \"{c}\" em sidera.toml"
    ok, out = _gravar_umbriel(novo, {f'"{c}"' for c in combos})
    if not ok:
        return False, out
    volta = [f"{combo_bonito(c)} = {nome_acao(a)}" for c, a in atalhos_ativos().items()
             if normalizar(c) in {normalizar(x) for x in combos}]
    msg = commit(f"Atalho desligado: {nome_acao(acao)} ({', '.join(combo_bonito(c) for c in combos)})")
    return True, msg + (f" — volta o padrão do pacote: {'; '.join(volta)}" if volta else "")


# ================================================================ edição segura de arquivos
def _so_linhas_permitidas(antes: str, depois: str, permitido) -> bool:
    """True se toda linha que mudou (tirada ou posta) passa em `permitido(linha)` ou é vazia."""
    import difflib
    a, b = antes.splitlines(), depois.splitlines()
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal" and not all(not l.strip() or permitido(l) for l in a[i1:i2] + b[j1:j2]):
            return False
    return True


def _toml_definir(txt: str, secao: str, chave: str, literal: str, comentario: str = "") -> str:
    """Troca (ou cria) `chave = literal` dentro de [secao], linha a linha; o resto fica igual."""
    linhas = txt.split("\n")
    h = next((i for i, l in enumerate(linhas) if l.strip() == f"[{secao}]"), None)
    nova = f"{chave} = {literal}" + (f"   # {comentario}" if comentario else "")
    if h is None:                                     # seção nova, no fim do arquivo
        return txt.rstrip("\n") + f"\n\n[{secao}]\n{nova}\n"
    fim = next((i for i in range(h + 1, len(linhas)) if linhas[i].lstrip().startswith("[")), len(linhas))
    rx = re.compile(r"^(\s*" + re.escape(chave) + r"\s*=\s*)([^#\n]*?)(\s*(#.*)?)$")
    for i in range(h + 1, fim):
        m = rx.match(linhas[i])
        if m:
            cauda = f"   # {comentario}" if comentario else (m.group(3) or "")
            linhas[i] = m.group(1) + literal + cauda
            return "\n".join(linhas)
    ultima = max((i for i in range(h, fim) if linhas[i].strip() and not linhas[i].lstrip().startswith("#")), default=h)
    linhas.insert(ultima + 1, nova)
    return "\n".join(linhas)


def _gravar_umbriel(novo: str, chaves: set[str], linhas: frozenset[str] = frozenset()) -> Resultado:
    """Grava sidera.toml só se as linhas mudadas forem das `chaves` (ou exatamente uma das `linhas`
    de um bloco novo conhecido); valida; desfaz se falhar."""
    txt = UMBRIEL_SIDERA.read_text()
    if novo == txt:
        return True, ""
    rx = re.compile(r"^\s*(\[[\w.\-@]+\]|(" + "|".join(re.escape(c) for c in chaves) + r")\s*=)")
    if not _so_linhas_permitidas(txt, novo, lambda l: bool(rx.match(l)) or l in linhas):
        return False, "edição inesperada em sidera.toml; nada foi alterado"
    UMBRIEL_SIDERA.write_text(novo)
    ok, out = _umbriel_ok()
    if not ok:
        UMBRIEL_SIDERA.write_text(txt)
        return False, f"validação falhou, desfeito: {out}"
    time.sleep(0.6)                                   # o Umbriel recarrega sozinho o arquivo
    return True, ""


# ================================================================ escala da tela e tamanho da interface
# Prévia: aplica na hora (escala = override do Umbriel em memória; interface = config-set
# do Noctalia) e um processo vigia separado volta ao valor anterior em PREVIA_SEGUNDOS se
# ninguém confirmar — mesmo que a janela do app trave ou fique fora da tela.
PREVIA_SEGUNDOS = 15
ESCALAS = [("100%", 1.0), ("125%", 1.25), ("150%", 1.5)]
ESCALA_LIMITES = (0.5, 3.0)
TAMANHOS_UI = [("90%", 0.9), ("100%", 1.0), ("110%", 1.1), ("125%", 1.25)]
UI_LIMITES = (0.5, 2.0)
PREVIA_NOMES = {"escala": "Escala da tela", "interface": "Tamanho da interface", "atalho": "Atalho"}
MARCA_TELA = "sidera: desta tela"            # sincronizar.sh tira esta linha do repositório


def pct(v: float) -> str:
    return f"{round(v * 100)}%"


def escala_atual() -> float:
    ok, out = run("umbriel", "outputs", "--json")
    try:
        for o in json.loads(out) if ok else []:
            if o.get("name") == SAIDA:
                return float(o.get("scale") or 1.0)
    except (json.JSONDecodeError, TypeError, ValueError):
        pass
    return 1.0


def tamanho_ui_atual() -> float:
    try:
        return round(float(cfg_get("accessibility.ui_scale") or 1.0), 3)
    except ValueError:
        return 1.0


def _previa_arq(tipo: str) -> Path:
    return CACHE / f"previa-{tipo}.json"


def previa_pendente(tipo: str) -> dict | None:
    try:
        return json.loads(_previa_arq(tipo).read_text())
    except (OSError, json.JSONDecodeError):
        return None


def _aplicar_valor(tipo: str, valor: float | None) -> Resultado:
    """valor None = escala volta ao que está no arquivo (tira o override em memória)."""
    if tipo == "escala":
        if valor is None:
            return run("umbriel", "config", "unset", f"output.{SAIDA}.scale")
        return run("umbriel", "config", "set", f"output.{SAIDA}.scale", f"{valor:g}")
    return cfg_set("accessibility.ui_scale", round(float(valor), 3))


def previa_iniciar(tipo: str, valor: float) -> Resultado:
    lo, hi = ESCALA_LIMITES if tipo == "escala" else UI_LIMITES
    valor = round(float(valor), 3)
    if not lo <= valor <= hi:
        return False, f"use um valor entre {pct(lo)} e {pct(hi)}"
    if previa_pendente(tipo):
        previa_desfazer(tipo)                         # prévia anterior sem resposta: volta antes
    antigo = escala_atual() if tipo == "escala" else tamanho_ui_atual()
    if abs(antigo - valor) < 0.001:
        return False, f"já está em {pct(valor)}"
    token = secrets.token_hex(6)
    CACHE.mkdir(parents=True, exist_ok=True)
    _previa_arq(tipo).write_text(json.dumps({"token": token, "antigo": antigo, "novo": valor,
                                             "prazo": time.time() + PREVIA_SEGUNDOS}))
    ok, out = _aplicar_valor(tipo, valor)
    if not ok:
        _previa_arq(tipo).unlink(missing_ok=True)
        return False, f"erro: {out}"
    subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "vigia", tipo, token],
                     start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, f"{PREVIA_NOMES[tipo]} em {pct(valor)} — confirme em {PREVIA_SEGUNDOS} s ou volta para {pct(antigo)}"


def _reservar(tipo: str, token: str | None = None) -> dict | None:
    """Pega a prévia para si (rename atômico): só um entre confirmar e desfazer vence."""
    arq = _previa_arq(tipo)
    dados = previa_pendente(tipo)
    if not dados or (token and dados.get("token") != token):
        return None
    tmp = arq.with_name(f"{arq.name}.{os.getpid()}")
    try:
        os.rename(arq, tmp)
    except OSError:
        return None
    tmp.unlink(missing_ok=True)
    return dados


def previa_desfazer(tipo: str, token: str | None = None) -> Resultado:
    dados = _reservar(tipo, token)
    if not dados:                                     # o vigia (ou outra tela) já voltou
        return True, f"{PREVIA_NOMES[tipo]}: valor anterior mantido"
    if tipo == "atalho":
        ok, out = (_alterar_atalho(dados["novo"], dados["antigo"]) if dados["antigo"]
                   else _tirar_linha_atalho(dados["novo"]))
        volta = combo_bonito(dados["antigo"]) if dados["antigo"] else "sem atalho"
        return (True, f"{dados['nome']}: voltou para {volta}") if ok else (False, f"erro: {out}")
    ok, out = _aplicar_valor(tipo, None if tipo == "escala" else dados["antigo"])
    if tipo == "escala" and ok and abs(escala_atual() - dados["antigo"]) > 0.001:
        ok, out = _aplicar_valor(tipo, dados["antigo"])   # havia outro override: põe o valor antigo
    return (True, f"{PREVIA_NOMES[tipo]} voltou para {pct(dados['antigo'])}") if ok else (False, f"erro: {out}")


def previa_confirmar(tipo: str) -> Resultado:
    dados = _reservar(tipo)
    if not dados:
        return False, "o tempo acabou e o valor anterior voltou; teste de novo"
    novo = dados["novo"]
    if tipo == "atalho":
        return True, commit(f"Atalho: {dados['nome']} → {combo_bonito(novo)}")
    if tipo == "interface":                          # o config-set já gravou na camada da interface
        return True, commit(f"Tamanho da interface: {pct(novo)}")
    txt = _toml_definir(UMBRIEL_SIDERA.read_text(), f"output.{SAIDA}", "scale", str(float(novo)), MARCA_TELA)
    ok, out = _gravar_umbriel(txt, {"scale"})
    if not ok:
        _aplicar_valor("escala", None)
        return False, out
    run("umbriel", "config", "unset", f"output.{SAIDA}.scale")   # agora vale o arquivo
    return True, commit(f"Escala da tela: {pct(novo)}")


def _vigia(tipo: str, token: str) -> None:
    dados = previa_pendente(tipo)
    if not dados or dados.get("token") != token:
        return
    time.sleep(max(0.0, dados["prazo"] - time.time()))
    previa_desfazer(tipo, token)


# ================================================================ ajustes simples (antes só por arquivo)
CAPS_OPCOES = [("", "Normal (maiúsculas)"), ("caps:escape", "Vira Esc"), ("caps:ctrl_modifier", "Vira Ctrl"),
               ("caps:backspace", "Vira Backspace"), ("caps:none", "Desligado")]
XKB_BOOL = {"scrolllock:": "scrolllock:mod3"}   # liga/desliga que é uma opção xkb (origem "caps")
SUPER_D_OPCOES = [("workspace-toggle-show-desktop", "Mostrar a área de trabalho (minimiza as janelas)"),
                  ("spawn noctalia msg desktop-widgets-toggle", "Mostrar/esconder os widgets"),
                  (f"spawn sh -c '{CHAMA}/sidera-widgets superd'", "Área de trabalho e widgets juntos")]
CAPTURA_CONF = CFG / "sidera" / "captura.conf"
CAPTURA_PADRAO = {"PASTA": "", "FPS": "60", "QUALIDADE": "high", "PASTA_FOTOS": "", "FORMATO": "png",
                  "QUALIDADE_JPG": "90", "COPIAR": "1", "SALVAR": "1", "NOTIFICAR": "1", "AUDIO": "nenhum",
                  "CURSOR": "0", "MODO": "area", "TIPO": "foto", "MENU_ANTIGO": "0", "REGIAO": ""}


def captura_conf() -> dict:
    d = dict(CAPTURA_PADRAO)
    try:
        for linha in CAPTURA_CONF.read_text().splitlines():
            k, _, v = linha.partition("=")
            if k.strip() in d:
                d[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    if not d["PASTA"]:
        d["PASTA"] = curto(_pasta_xdg("VIDEOS", "Vídeos") / "Gravações")
    if not d["PASTA_FOTOS"]:
        d["PASTA_FOTOS"] = curto(IMAGENS / "Capturas")
    return d


def captura_conf_definir(**vals) -> None:
    """Guarda chaves soltas do captura.conf (o último modo usado, por exemplo)."""
    d = captura_conf()
    d.update({k: str(v) for k, v in vals.items() if k in CAPTURA_PADRAO})
    _gravar_captura_conf(d)


def _gravar_captura_conf(d: dict) -> None:
    CAPTURA_CONF.parent.mkdir(parents=True, exist_ok=True)
    CAPTURA_CONF.write_text("# Sidera — captura e gravação (app Sidera → Captura; menu `sidera` → Captura).\n"
                            + "".join(f'{k}="{d[k]}"\n' for k in CAPTURA_PADRAO))


def _kb_acao(combo: str) -> str:
    try:
        return _acao_texto(tomllib.loads(UMBRIEL_SIDERA.read_text()).get("keybinds", {}).get(combo, ""))
    except (OSError, tomllib.TOMLDecodeError):
        return ""


def _combo_da_acao(valores: list[str]) -> str | None:
    """O atalho do sidera.toml cuja ação é uma das opções (o usuário pode ter trocado a tecla)."""
    return next((a["combo"] for a in atalhos_sidera(True) if a["acao"] in valores), None)


def _trocar_acao_kb(txt: str, combo: str, acao_nova: str, fn_valor=None) -> tuple[str, int]:
    """Troca a ação do atalho `combo` no texto do sidera.toml (forma tabela ou string)."""
    rx = re.compile(r'^(\s*"' + re.escape(combo) + r'"\s*=\s*(?:\{\s*action\s*=\s*)?)"((?:[^"\\]|\\.)*)"', re.M)
    return rx.subn(lambda m: m.group(1) + json.dumps(acao_nova, ensure_ascii=False), txt, count=1)

COMPORTAMENTO_OPCOES = [("atras", "Atrás das janelas (sempre)"),
                        ("maximizada", "Somem quando há janela maximizada"),
                        ("superd", "Só no Super+D (por cima de tudo)")]
ESTILO_WIDGET_OPCOES = [("vidro", "Vidro com desfoque"), ("solido", "Fundo sólido"), ("texto", "Sem fundo (só o conteúdo)")]
MUSICA_TAMANHO_OPCOES = [("compacto", "Compacto"), ("medio", "Médio, com a capa de fundo"),
                         ("grande", "Grande, vertical, com capa e visualizador")]
NOTIF_POS_OPCOES = [("top_right", "Em cima, à direita"), ("top_center", "Em cima, no centro"),
                    ("top_left", "Em cima, à esquerda"), ("bottom_right", "Embaixo, à direita"),
                    ("bottom_center", "Embaixo, no centro"), ("bottom_left", "Embaixo, à esquerda")]
BARRA_POS_OPCOES = [("top", "Em cima"), ("bottom", "Embaixo"), ("left", "Esquerda"), ("right", "Direita")]
CENTRAL_LATERAL_OPCOES = [("compact", "Só ícones"), ("full", "Ícones e nomes"), ("none", "Sem barra lateral")]
# Abas da Central (ids do Noctalia 5.8, control_center.hidden_tabs). A Início não some.
# O slider de brilho só existe na aba Monitor: a Início não tem e não há atalho rápido de brilho.
CENTRAL_ABAS = [("media", "Mídia"), ("audio", "Áudio"), ("monitor", "Monitor (brilho da tela)"),
                ("network", "Rede"), ("bluetooth", "Bluetooth"), ("notifications", "Notificações"),
                ("power", "Energia e bateria"), ("system", "Sistema (CPU e memória)"),
                ("weather", "Clima"), ("calendar", "Calendário"), ("screen-time", "Tempo de tela")]
# Atalhos rápidos da aba Início (até seis; tipos fixos do Noctalia 5.8, não há de brilho)
CENTRAL_ATALHOS_MAX = 6
CENTRAL_ATALHOS_OPCOES = [("", "Nenhum"), ("wifi", "Wi-Fi"), ("bluetooth", "Bluetooth"), ("audio", "Áudio"),
                          ("mic_mute", "Microfone (mudo)"), ("media", "Mídia"), ("notification", "Não perturbe"),
                          ("power_profile", "Perfil de energia"), ("nightlight", "Luz noturna"),
                          ("caffeine", "Cafeína (não deixa dormir)"), ("dark_mode", "Modo escuro/claro"),
                          ("keyboard_layout", "Layout do teclado"), ("clipboard", "Área de transferência"),
                          ("wallpaper", "Papel de parede"), ("screen_time", "Tempo de tela"), ("system", "Sistema"),
                          ("weather", "Clima"), ("session", "Sessão (desligar, sair)")]
MINIATURAS_OPCOES = [("all", "Ligadas (inclui pastas de rede)"),
                     ("local", "Só neste computador"), ("never", "Desligadas")]
CURSOR_OPCOES = [("block", "Bloco"), ("beam", "Barra fina"), ("underline", "Sublinhado")]
VESPER_ONDE = [("vesper", "Vésper"), ("original", "Fastfetch de sempre"), ("nada", "Nada, terminal limpo")]
PROMPT_OPCOES = [("sidera", "EDU BLUE (o seu, padrão do Sidera)"), ("pure-preset", "Pure (mínimo)"),
                 ("plain-text-symbols", "Só texto"), ("nerd-font-symbols", "Ícones Nerd Font"),
                 ("tokyo-night", "Tokyo Night"), ("pastel-powerline", "Pastel powerline"),
                 ("gruvbox-rainbow", "Gruvbox rainbow"), ("jetpack", "Jetpack")]


def _fontes_mono() -> list[tuple[str, str]]:
    ok, out = run("fc-list", ":spacing=mono", "family", timeout=10)
    fams = sorted({l.split(",")[0].strip() for l in out.splitlines() if l.strip()} if ok else set())
    fams = [f for f in fams if "Emoji" not in f and "Symbols" not in f] or ["JetBrains Mono"]
    return [(f, f) for f in fams]


CANTO_OPCOES = [("overview-open", "Visão geral de todas as áreas"), ("overview-open spread", "Janelas da área atual"),
                (f"spawn sh -c '{CHAMA}/sidera-launcher'", "Abrir o launcher"),
                ("spawn noctalia msg panel-toggle control-center", "Central de controle"), ("", "Desligado")]


ZONAS_OPCOES = [("region", "Encaixar (metade ou quarto)"), ("maximize", "Maximizar"), ("none", "Nada")]
ABRIR_OPCOES = [("popin", "Surgir"), ("zoom", "Zoom"), ("slide", "Deslizar"), ("fade", "Esmaecer"), ("none", "Sem animação")]
FECHAR_OPCOES = [("popin", "Encolher"), ("zoom", "Zoom"), ("slide", "Deslizar"), ("fade", "Esmaecer")]
AREAS_ANIM_OPCOES = [("slide", "Deslizar (vertical)"), ("reveal", "Revelar")]
VELOCIDADE_OPCOES = [("300", "Lenta"), ("520", "Normal"), ("850", "Rápida"), ("1300", "Muito rápida")]
BRILHO_OPCOES = [("", "Desligado"), ("fixo", "Fixo, na cor do tema"), ("pulsante", "Pulsante, na cor do tema")]
BRILHO_PRESET = "sidera_brilho"                       # preset próprio com o shader "pulse" do pacote
BRILHO_SECAO = f"effects.preset.{BRILHO_PRESET}"

TITULO_JANELA_OPCOES = [("off", "Sem barra"), ("on", "Nos apps que pedem"), ("forced", "Em todas")]
LADO_OPCOES = [("left", "Esquerda"), ("right", "Direita")]
CURSOR_EF_OPCOES = [("", "Desligado"), ("glow", "Brilho em volta"), ("trail", "Rastro curto"), ("trail-path", "Rastro longo")]
CURSOR_EF_RAIO = {"glow": 96, "trail": 24, "trail-path": 24}
CURSOR_PRESET = "sidera_cursor"
REVELAR_PRESET, REVELAR_PASTA = "sidera_revelar", "/usr/share/umbriel/effects/animation/workspace_wipe"
CURSOR_SECAO = f"effects.preset.{CURSOR_PRESET}"
FOCO_OPCOES = [("off", "Só com clique"), ("sloppy", "Ao passar o mouse"), ("always", "Sempre a janela sob o mouse")]
GESTO_OPCOES = [("workspaces", "Trocar de área"), ("overview", "Visão geral de todas as áreas"),
                ("overview_spread", "Janelas da área atual"), ("none", "Nada")]
ACEL_OPCOES = [("adaptive", "Adaptável (mais rápido = mais longe)"), ("flat", "Constante")]
CLIQUE_OPCOES = [("clickfinger", "Pelo número de dedos"), ("button_areas", "Pela região do touchpad")]
ROLAR_OPCOES = [("two_finger", "Dois dedos"), ("edge", "Pela borda"), ("none", "Desligada")]
TRAVA_OPCOES = [("off", "Solta ao levantar o dedo"), ("timeout", "Espera um instante"), ("sticky", "Só solta com outro toque")]
TRANSP_OPCOES = [("glass", "Vidro"), ("soft", "Leve"), ("solid", "Sólida")]
PAINEL_LUGAR_OPCOES = [("attached", "Colado na barra"), ("floating", "Flutuando")]
CANTO_TELA_OPCOES = [("top_center", "Em cima, no meio"), ("top_right", "Em cima, à direita"), ("top_left", "Em cima, à esquerda"),
                     ("bottom_center", "Embaixo, no meio"), ("bottom_right", "Embaixo, à direita"),
                     ("bottom_left", "Embaixo, à esquerda")]
OSD_FORMA_OPCOES = [("horizontal", "Deitado"), ("vertical", "Em pé")]
ALTTAB_OPCOES = [("carousel", "Carrossel"), ("grid", "Grade"), ("compact", "Compacto"), ("icons", "Só ícones")]
DOCK_POS_OPCOES = [("bottom", "Embaixo"), ("left", "Esquerda"), ("right", "Direita"), ("top", "Em cima")]
DOCK_BOTAO_OPCOES = [("none", "Sem botão"), ("start", "No começo"), ("end", "No fim")]
TROCA_PAPEL_OPCOES = [("fade", "Esmaecer"), ("wipe", "Varrer"), ("disc", "Disco"), ("zoom", "Zoom"), ("pixel", "Pixel"),
                      ("honeycomb", "Favo de mel"), ("stripes", "Listras"), ("diamond", "Diamante"), ("vortex", "Vórtice")]
PREENCHER_OPCOES = [("crop", "Cortar para preencher"), ("fit", "Caber inteira"), ("stretch", "Esticar"),
                    ("center", "Centralizar"), ("repeat", "Repetir")]
ORDEM_PAPEL_OPCOES = [("random", "Aleatória"), ("alphabetical", "Alfabética")]
RELOGIO_OPCOES = [("{:%a %d %b • %H:%M}", "sex 25 dez • 14:30"), ("{:%H:%M}", "14:30"), ("{:%H:%M:%S}", "14:30:05"),
                  ("{:%d/%m • %H:%M}", "25/12 • 14:30"), ("{:%A, %d de %B • %H:%M}", "sexta-feira, 25 de dezembro • 14:30")]
PESO_OPCOES = [("300", "Leve"), ("400", "Normal"), ("500", "Média"), ("600", "Seminegrito"), ("700", "Negrito")]
ABAS_KITTY_OPCOES = [("powerline", "Powerline"), ("separator", "Separador"), ("slant", "Inclinadas"), ("fade", "Esmaecidas"),
                     ("hidden", "Escondidas")]
RASTRO_KITTY_OPCOES = [("0", "Desligado"), ("3", "Suave"), ("1", "Sempre")]
LINHA_KITTY_OPCOES = [("100%", "Normal"), ("110%", "Um pouco mais"), ("120%", "Espaçoso"), ("135%", "Bem espaçoso")]

# Cada item: id, rótulo, tipo (int|float|bool|pct), mín, máx, passo, onde (origem, caminho).
# Origens: umbriel (sidera.toml, chave "seção.chave"), inativas (regra de janela sem foco),
# kitty (kitty.conf), rofi (sidera.rasi). Telas (app e TUI) montam os controles desta lista.
# Gerenciador de arquivos (Luciole 1.2): uma linha por opção de [browser]. O tipo sai do padrão.
# (item, rótulo, valores, chave, padrão do Luciole, explicação); valores = lista de escolhas, (mín, máx, passo) ou None.
_ORDENS = [("name", "Nome"), ("modified", "Data"), ("size", "Tamanho"), ("type", "Tipo"), ("created", "Criação"), ("accessed", "Último acesso")]
_VISOES = [("list", "Lista"), ("grid", "Grade"), ("miller", "Colunas")]
_LADOS_GRADE = [(str(n), f"{n} px") for n in (32, 48, 64, 80, 96, 128, 160, 192, 256)]
_LADOS_LISTA = [("0", "Automático"), *((str(n), f"{n} px") for n in (16, 20, 24, 28, 32, 40, 48, 64))]
_LIMITES = [("10000", "10 mil itens"), ("100000", "100 mil"), ("1000000", "1 milhão"), ("10000000", "10 milhões"), ("0", "Sem limite")]
ARQUIVOS = {
    "arquivos": ("Arquivos: exibição", "Como as pastas aparecem no Luciole. Vale para as próximas pastas abertas.", [
        ("arq_visao", "Ver as pastas em", _VISOES, "view_mode", "list", "Lista com detalhes, grade de ícones ou colunas lado a lado."),
        ("arq_lado", "Tamanho dos ícones na grade", _LADOS_GRADE, "grid_icon_size", 96, "Tamanho inicial; Ctrl e a roda do mouse mudam na hora."),
        ("arq_ordem", "Ordenar por", _ORDENS, "sort_by", "name", "Ordem inicial dos arquivos."),
        ("arq_inverter", "Ordem invertida", None, "sort_descending", False, "Do maior para o menor, ou do mais novo para o mais antigo."),
        ("arq_ocultos", "Mostrar arquivos ocultos", None, "show_hidden", False, "Os que começam com ponto. Ctrl+H alterna na hora."),
        ("arq_previa", "Prévia ao lado", None, "show_preview", True, "Painel com a imagem e os dados do arquivo selecionado."),
        ("arq_densidade", "Espaço entre as linhas", [("compact", "Compacto"), ("comfortable", "Confortável")], "density", "compact",
         "Confortável deixa as linhas mais altas."),
        ("arq_grupo", "Agrupar por", [("none", "Não agrupar"), ("type", "Tipo"), ("modified", "Data")], "group_by", "none", "Separa os arquivos com títulos."),
        ("arq_pastas", "Pastas primeiro", None, "directories_first", True, "Pastas antes dos arquivos."),
        ("arq_lembrar", "Lembrar a visão de cada pasta", None, "remember_folder_views", False, "Cada pasta guarda a própria ordem e o próprio modo."),
        ("arq_ocultos_fim", "Ocultos no fim", None, "hidden_last", False, "Os ocultos ficam depois dos outros."),
        ("arq_reserva", "Mostrar cópias de segurança", None, "show_backups", True, "Arquivos que terminam com ~."),
        ("arq_previa_larg", "Largura da prévia (px)", (208, 800, 10), "preview_width", 320, "Largura do painel de prévia."),
        ("arq_lado_lista", "Ícones na lista", _LADOS_LISTA, "list_icon_size", 0, "Tamanho dos ícones no modo lista."),
        ("arq_lado_col", "Ícones nas colunas", _LADOS_LISTA, "miller_icon_size", 0, "Tamanho dos ícones no modo colunas."),
        ("arq_col_larg", "Largura das colunas (px)", (180, 800, 10), "miller_column_width", 260, "Largura de cada coluna no modo colunas."),
        ("arq_expandir", "Abrir pastas dentro da lista", None, "expandable_folders", False, "Uma seta abre a pasta ali mesmo, no modo lista."),
        ("arq_nome", "Nome comprido", [("middle", "Corta o meio"), ("end", "Corta o fim")], "filename_truncation", "middle",
         "Cortar o meio deixa à vista o começo e a extensão."),
        ("arq_data", "Datas", [("iso", "2026-12-25 14:30"), ("friendly", "Hoje, 14:30"), ("relative", "Há 5 minutos")], "date_format", "iso",
         "Jeito de escrever as datas nas listas."),
        ("arq_hora", "Relógio", [("24h", "24 horas"), ("12h", "12 horas")], "time_format", "24h", "Formato da hora dos arquivos."),
        ("arq_leg_tam", "Tamanho embaixo do nome", None, "show_size_caption", False, "Só no modo grade."),
        ("arq_leg_tipo", "Tipo embaixo do nome", None, "show_type_caption", False, "Só no modo grade."),
        ("arq_leg_data", "Data embaixo do nome", None, "show_modified_caption", False, "Só no modo grade."),
        ("arq_emblemas", "Emblemas nos ícones", None, "show_emblems", True, "Sinais de atalho, sem permissão e outros."),
        ("arq_vaos", "Espaço entre os selecionados", None, "selection_gutters", True, "Desligado, a seleção vira um bloco só."),
    ]),
    "arquivos_uso": ("Arquivos: uso", "O que os cliques, o teclado e o arrastar fazem no Luciole. Vale na hora.", [
        ("arq_clique", "Abrir com", [("double_click", "Dois cliques"), ("single_click", "Um clique")], "activation_mode", "double_click",
         "Quantos cliques abrem um arquivo ou uma pasta."),
        ("arq_digitar", "Ao digitar na pasta", [("search", "Buscar em tudo"), ("filter", "Filtrar esta pasta"), ("typeahead", "Pular para o nome")],
         "typing_mode", "search", "Buscar em tudo olha também as subpastas."),
        ("arq_soltar", "Ao arrastar e soltar", [("menu", "Perguntar"), ("copy", "Copiar"), ("move", "Mover")], "drop_action", "menu",
         "Ctrl, Shift e Alt continuam escolhendo na hora."),
        ("arq_zip", "Abrir zip como pasta", None, "browse_archives", True, "Desligado, abre no programa de compactados."),
        ("arq_conf_apagar", "Confirmar antes de apagar de vez", None, "confirm_permanent_deletion", True, "Pergunta antes de apagar sem passar pela lixeira."),
        ("arq_conf_disco", "Confirmar antes de ejetar", None, "confirm_drive_removal", True, "Pergunta antes de desmontar pendrive ou disco."),
        ("arq_restaurar", "Reabrir as últimas abas", None, "restore_last_window", False, "Volta com as abas da última janela fechada."),
        ("arq_uma", "Uma janela só", None, "single_window", False, "Tudo abre em abas da mesma janela."),
        ("arq_ir_aba", "Ir para a aba nova", None, "switch_to_new_tab", True, "Ao abrir uma pasta em outra aba, já muda para ela."),
        ("arq_apagar_menu", "Mostrar “Apagar de vez” no menu", None, "show_permanent_deletion", False, "Aparece junto de “Mover para a lixeira”."),
        ("arq_recentes", "Lembrar os arquivos recentes", None, "remember_recent", True, "Guarda o que você abriu na lista Recentes."),
        ("arq_medir", "Calcular o tamanho das pastas", None, "calculate_folder_sizes", True, "Desligar poupa disco em pastas enormes."),
        ("arq_medir_max", "Limite por pasta", _LIMITES, "folder_size_limit", 1000000, "Acima disso o tamanho aparece parcial, com ≥."),
        ("arq_caminho1", "Editar o caminho com um clique", None, "single_click_location_edit", False, "Clique no caminho lá em cima para digitar."),
    ]),
    "arquivos_visual": ("Arquivos: aparência", "Cores, barra de cima e barra lateral do Luciole. Vale na hora.", [
        ("arq_opacidade", "Opacidade da janela", (0.3, 1, 0.05, "pct"), "background_opacity", 1.0, "Com menos de 100%, aparece o vidro das janelas do Sidera."),
        ("arq_cantos", "Cantos arredondados por dentro", (0, 2, 0.1), "corner_radius_scale", 1.0, "0 = retos; 1 = normal; 2 = bem redondos."),
        ("arq_lateral", "Barra lateral", None, "show_sidebar", True, "Lugares, pastas fixadas e discos."),
        ("arq_lateral_larg", "Largura da barra lateral (px)", (160, 400, 2), "sidebar_width", 206, "Largura da barra lateral."),
        ("arq_arvore", "Árvore de pastas na lateral", None, "sidebar_tree", False, "Mostra as pastas em forma de árvore."),
        ("arq_discos", "Discos na lateral", None, "show_drives", True, "Discos, pendrives e pastas de rede."),
        ("arq_rede", "Rede na lateral", None, "show_network", True, "O item Rede."),
        ("arq_recente", "Recentes na lateral", None, "show_recent", True, "O item Recentes."),
        ("arq_status", "Barra de baixo sempre à vista", None, "always_show_status_bar", False, "Quantidade de itens e espaço livre."),
        ("arq_abas", "Abas sempre à vista", None, "always_show_tab_bar", True, "Mostra a barra de abas mesmo com uma aba só."),
        ("arq_abas_meio", "Abas no meio", None, "center_tabs", False, "Centraliza as abas."),
        ("arq_caminho", "Caminho completo", None, "always_show_full_path", False, "Mostra o endereço inteiro da pasta, pronto para copiar."),
        ("arq_b_lateral", "Botão da barra lateral", None, "show_sidebar_button", True, "Na barra de cima."),
        ("arq_b_acima", "Botão da pasta de cima", None, "show_parent_button", True, "Na barra de cima. Alt+↑ continua valendo."),
        ("arq_b_busca", "Campo de busca", None, "show_search_field", True, "Na barra de cima. Ctrl+F continua valendo."),
        ("arq_b_nova", "Botão Nova pasta", None, "show_new_folder_button", True, "Na barra de cima. Ctrl+Shift+N continua valendo."),
        ("arq_b_ordem", "Botão Ordenar", None, "show_sort_button", True, "Na barra de cima."),
        ("arq_b_visao", "Botões de visão", None, "show_view_switch", True, "Lista, grade e colunas. Ctrl+1, 2 e 3 continuam valendo."),
        ("arq_b_tarefas", "Botão de cópias em andamento", [("always", "Sempre"), ("busy", "Só quando copia"), ("never", "Nunca")], "operations_button",
         "always", "Mostra as cópias e as mudanças de lugar."),
        ("arq_menu_curto", "Menus compactos", None, "compact_menus", True, "Linhas mais baixas no botão direito."),
        ("arq_menu_icones", "Ícones nos menus", None, "context_menu_icons", True, "Desenhos ao lado das ações do botão direito."),
        ("arq_fechar", "Botões de fechar", None, "show_close_buttons", True, "O ✕ das abas, painéis e janelas internas."),
        ("arq_titulo", "Nome da pasta no título", None, "show_folder_in_title", True, "Ajuda a achar a janela no Alt+Tab."),
        ("arq_ssd", "Moldura do Umbriel", None, "use_ssd", True, "Desligado, o próprio Luciole desenha a moldura."),
        ("arq_parado", "Menos animações", None, "reduce_animations", False, "Tira os efeitos de abrir pasta e de rolar."),
    ]),
    "arquivos_colunas": ("Arquivos: colunas da lista", "Quais dados aparecem no modo lista. O nome aparece sempre.", [
        (f"arq_c_{c}", r, None, f"show_{c}_column", c in ("type", "size", "modified"), f"Coluna {r.lower()} no modo lista.")
        for c, r in (("type", "Tipo"), ("size", "Tamanho"), ("modified", "Data"), ("created", "Criação"), ("accessed", "Último acesso"),
                     ("owner", "Dono"), ("group", "Grupo"), ("permissions", "Permissões"), ("location", "Local"), ("items", "Itens"))]),
    "arquivos_escolher": ("Janela de escolher arquivo", "A que abre quando um programa pede um arquivo ou uma pasta.", [
        ("esc_visao", "Ver em", _VISOES, "chooser_view_mode", "list", "Separado da visão normal do Luciole."),
        ("esc_previa", "Prévia ao lado", None, "chooser_show_preview", False, "Ajuda a escolher a foto certa."),
        ("esc_pasta", "Começar em", [("home", "Pasta pessoal"), ("last", "Última pasta usada")], "chooser_start_folder", "home",
         "Só quando o programa não indica uma pasta."),
        ("esc_ordem", "Ordenar por", _ORDENS, "chooser_sort_by", "name", "Ordem dos arquivos nesta janela."),
        ("esc_inverter", "Ordem invertida", None, "chooser_sort_descending", False, "Com Data, os mais novos ficam em cima."),
        ("esc_ocultos", "Mostrar arquivos ocultos", None, "chooser_show_hidden", False, "Só nesta janela."),
        ("esc_lado", "Tamanho dos ícones na grade", _LADOS_GRADE, "chooser_grid_icon_size", 96, "Só nesta janela."),
    ]),
}
LUCIOLE_PADROES = {"thumbnail_policy": "local", "thumbnail_max_file_mib": 64, "thumbnail_cache_mib": 1024,
                   **{i[3]: i[4] for _, _, itens in ARQUIVOS.values() for i in itens}}


def _item_arquivo(ident, rotulo, valores, chave, padrao, _explica) -> tuple:
    onde = ("luciole", f"browser.{chave}")
    if valores is None:
        return ident, rotulo, "bool", 0, 1, 1, onde
    if isinstance(valores, list):
        return ident, rotulo, "escolha", valores, None, None, onde
    tipo = valores[3] if len(valores) > 3 else "float" if isinstance(padrao, float) else "int"
    return ident, rotulo, tipo, *valores[:3], onde


ITEM_CORES = ("arq_cores", "Cores do Sidera", "bool", 0, 1, 1, ("modelo_cor", "luciole"))
GALERIA_ZOOM = [("real", "Tamanho real"), ("1.5", "1,5×"), ("2.0", "2×"), ("3.0", "3×"), ("4.0", "4×")]
PIP_CANTOS = [("bottom_right", "Embaixo, à direita"), ("bottom_left", "Embaixo, à esquerda"), ("top_right", "Em cima, à direita"),
              ("top_left", "Em cima, à esquerda")]
CAST_CORES = [("", "Sem moldura"), ("#FF5C7AFF", "Vermelha"), ("#FFB454FF", "Laranja"), ("#5FE3A1FF", "Verde"), ("#C792EAFF", "Roxa")]
NQ_VERSAO_DE = [("igual", "A mesma do estilo"), ("pb", "Preto e branco"), ("cor", "Colorida")]
NQ_QUADRO = [("clima", "Clima"), ("sistema", "Sistema"), ("avisos", "Notificações"), ("musica", "Música"), ("citacao", "Citação"), ("nada", "Vazio")]
AJUSTES: dict[str, dict] = {
    "janelas": {"titulo": "Janelas", "dica": "Bordas, cantos, espaço e transparência. Vale na hora.", "itens": [
        ("borda", "Espessura da borda (px)", "int", 0, 8, 1, ("umbriel", "appearance.border_width")),
        ("cantos", "Cantos arredondados (px)", "int", 0, 30, 1, ("umbriel", "appearance.corner_radius")),
        ("espaco", "Espaço entre janelas (px)", "int", 0, 40, 1, ("umbriel", "layout.gap")),
        ("inativas", "Opacidade das janelas sem foco", "pct", 0.5, 1.0, 0.02, ("inativas", "")),
        ("escurecer", "Escurecer as janelas sem foco", "pct", 0.0, 0.6, 0.02, ("umbriel", "animation.dim_unfocused.dim")),
        ("borda_ext", "Contorno externo (px)", "int", 0, 8, 1, ("umbriel", "appearance.outer_border_width")),
        ("titulo", "Barra de título", "escolha", TITULO_JANELA_OPCOES, None, None, ("umbriel", "appearance.title_bar.mode")),
        ("titulo_alt", "Barra de título: altura (px)", "int", 20, 48, 1, ("umbriel", "appearance.title_bar.height")),
        ("titulo_lado", "Barra de título: lado dos botões", "escolha", LADO_OPCOES, None, None,
         ("umbriel", "appearance.title_bar.button_position")),
    ]},
    "brilho": {"titulo": "Brilho da borda", "dica": "Luz em volta da janela, na cor da paleta.", "itens": [
        ("brilho", "Brilho da borda", "escolha", BRILHO_OPCOES, None, None, ("brilho", "")),
        ("brilho_int", "Intensidade do brilho", "float", 0.2, 3.0, 0.1, ("umbriel", f"{BRILHO_SECAO}.light.intensity")),
        ("brilho_alcance", "Alcance do brilho (px)", "int", 8, 96, 4, ("umbriel", f"{BRILHO_SECAO}.light.spread")),
        ("brilho_todas", "Também nas janelas sem foco", "bool", 0, 1, 1, ("umbriel", "effects.border_unfocused")),
    ]},
    "vidro": {"titulo": "Vidro e sombra", "dica": "Desfoque atrás do que é transparente e sombra das janelas.", "itens": [
        ("desfoque", "Desfoque (vidro)", "bool", 0, 1, 1, ("umbriel", "appearance.blur.enabled")),
        ("v_raio", "Força do desfoque", "int", 1, 16, 1, ("umbriel", "appearance.blur.radius")),
        ("sombra", "Sombra", "bool", 0, 1, 1, ("umbriel", "appearance.shadow.enabled")),
        ("sombra_tam", "Tamanho da sombra (px)", "int", 0, 60, 1, ("umbriel", "appearance.shadow.softness")),
        ("v_passes", "Suavidade do desfoque", "int", 1, 5, 1, ("umbriel", "appearance.blur.passes")),
        ("v_luz", "Vidro: luminosidade", "float", 0.5, 1.5, 0.05, ("umbriel", "appearance.blur.brightness")),
        ("v_contraste", "Vidro: contraste", "float", 0.5, 1.5, 0.05, ("umbriel", "appearance.blur.contrast")),
        ("v_cor", "Vidro: força das cores", "float", 0.0, 2.0, 0.05, ("umbriel", "appearance.blur.saturation")),
        ("v_grao", "Vidro: granulado", "float", 0.0, 0.1, 0.01, ("umbriel", "appearance.blur.noise")),
        ("sombra_y", "Sombra: deslocar para baixo (px)", "int", -20, 30, 1, ("umbriel", "appearance.shadow.offset_y")),
        ("sombra_x", "Sombra: deslocar para o lado (px)", "int", -20, 20, 1, ("umbriel", "appearance.shadow.offset_x")),
    ]},
    "animacoes": {"titulo": "Animações", "dica": "Movimento das janelas, dos diálogos e das áreas.", "itens": [
        ("animacoes", "Animações", "bool", 0, 1, 1, ("umbriel", "animation.enabled")),
        ("velocidade", "Velocidade das animações", "escolha", VELOCIDADE_OPCOES, None, None, ("mola", "")),
        ("balanco", "Firmeza da mola", "float", 0.4, 1.5, 0.05, ("mola_amort", "")),
        ("abrir", "Animação ao abrir", "escolha", ABRIR_OPCOES, None, None, ("umbriel", "animation.windows_in.style")),
        ("fechar", "Animação ao fechar", "escolha", FECHAR_OPCOES, None, None, ("umbriel", "animation.windows_out.style")),
        ("trocar_area", "Animação ao trocar de área", "escolha", AREAS_ANIM_OPCOES, None, None, ("area_anim", "")),
        ("a_mover", "Animar ao mover", "bool", 0, 1, 1, ("umbriel", "animation.windows_move.enabled")),
        ("a_tamanho", "Animar ao mudar de tamanho", "bool", 0, 1, 1, ("umbriel", "animation.windows_resize.enabled")),
        ("a_minimizar", "Animar ao minimizar", "bool", 0, 1, 1, ("umbriel", "animation.windows_minimize.enabled")),
        ("a_area", "Animar a troca de área", "bool", 0, 1, 1, ("umbriel", "animation.workspaces.enabled")),
        ("a_visao", "Animar a visão geral", "bool", 0, 1, 1, ("umbriel", "animation.overview.enabled")),
        ("a_menus", "Animar menus e launcher", "bool", 0, 1, 1, ("umbriel", "animation.layers.enabled")),
        ("a_elastica", "Janela elástica ao arrastar", "bool", 0, 1, 1, ("umbriel", "animation.windows_drag.physics")),
        ("a_dialogo", "Escurecer a janela atrás de um diálogo", "pct", 0.0, 0.8, 0.05, ("umbriel", "animation.dialogs.dim")),
    ]},
    "visao": {"titulo": "Visão geral", "dica": "Super (janelas da área) e Super+Espaço (todas as áreas).", "itens": [
        ("vg_zoom", "Tamanho das áreas", "pct", 0.2, 0.75, 0.05, ("umbriel", "overview.zoom")),
        ("vg_titulos", "Mostrar o nome das janelas", "bool", 0, 1, 1, ("umbriel", "overview.titles")),
        ("vg_fechar", "Botão de fechar em cada janela", "bool", 0, 1, 1, ("umbriel", "overview.close_buttons")),
        ("vg_faixa", "Faixa de áreas junto das janelas", "bool", 0, 1, 1, ("umbriel", "overview.spread.workspace_strip")),
        ("vg_papel", "Papel de parede em cada área", "bool", 0, 1, 1, ("umbriel", "overview.workspace_wallpaper")),
        ("vg_desfoque", "Desfocar o fundo", "bool", 0, 1, 1, ("umbriel", "overview.background_blur")),
    ]},
    "foco": {"titulo": "Foco das janelas", "dica": "Qual janela recebe o que você digita.", "itens": [
        ("foco_mouse", "Foco com o mouse", "escolha", FOCO_OPCOES, None, None, ("umbriel", "input.focus.follows_mouse")),
        ("foco_sobe", "Trazer para a frente ao focar com o mouse", "bool", 0, 1, 1, ("umbriel", "input.focus.hover_raises")),
        ("foco_espera", "Espera para trazer (ms)", "int", 0, 1500, 50, ("umbriel", "input.focus.hover_raise_delay_ms")),
        ("foco_pedido", "Deixar apps puxarem o foco", "bool", 0, 1, 1, ("umbriel", "general.focus_on_activate")),
    ]},
    "cantos_tela": {"titulo": "Cantos quentes", "dica": "Encoste o mouse no canto da tela para fazer algo.", "itens": [
        ("quente", "Superior esquerdo", "escolha", CANTO_OPCOES, None, None, ("canto", "top_left")),
        ("quente_atraso", "Superior esquerdo: espera (ms)", "int", 0, 1500, 50, ("umbriel", "hot_corners.top_left.delay_ms")),
        *[x for c, n in (("top_right", "Superior direito"), ("bottom_left", "Inferior esquerdo"), ("bottom_right", "Inferior direito"))
          for x in ((f"quente_{c}", n, "escolha", CANTO_OPCOES, None, None, ("canto", c)),
                    (f"quente_{c}_atraso", f"{n}: espera (ms)", "int", 0, 1500, 50, ("umbriel", f"hot_corners.{c}.delay_ms")))],
    ]},
    "cursor": {"titulo": "Cursor", "dica": "Tamanho e comportamento do ponteiro.", "itens": [
        ("cur_tam", "Tamanho (px)", "int", 16, 64, 4, ("umbriel", "input.cursor.size")),
        ("cur_digitar", "Esconder enquanto digita", "bool", 0, 1, 1, ("umbriel", "input.cursor.hide_when_typing")),
        ("cur_parado", "Esconder depois de parado (s, 0 = nunca)", "int", 0, 30, 1, ("umbriel_s", "input.cursor.hide_timeout_ms")),
        ("cur_efeito", "Efeito", "escolha", CURSOR_EF_OPCOES, None, None, ("cursor_ef", "")),
        ("cur_foco", "Levar o cursor até a janela focada", "bool", 0, 1, 1, ("umbriel", "input.cursor.follows_focus")),
    ]},
    "gestos": {"titulo": "Gestos no touchpad", "dica": "O que cada deslize faz, por dedos e direção.", "itens": [
        (f"g{n}_{c}", f"{n} dedos para {d}", "escolha", GESTO_OPCOES, None, None, ("umbriel", f"input.touchpad.gestures.{f}.{c}"))
        for n, f in ((3, "three_finger"), (4, "four_finger"))
        for c, d in (("up", "cima"), ("down", "baixo"), ("left", "a esquerda"), ("right", "a direita"))
    ]},
    "widgets": {"titulo": "Widgets", "dica": "Cada widget liga e desliga, com estilo próprio. O comportamento com as "
                                         "janelas vale para todos.",
                "itens": [
        ("comportamento", "Com as janelas", "escolha", COMPORTAMENTO_OPCOES, None, None, ("wid", "comportamento")),
        ("w_sistema", "Sistema (CPU e memória)", "bool", 0, 1, 1, ("wid", "ligado:sistema")),
        ("estilo_sistema", "Sistema: estilo", "escolha", ESTILO_WIDGET_OPCOES, None, None, ("wid", "estilo:sistema")),
        ("w_musica", "Música", "bool", 0, 1, 1, ("wid", "ligado:musica")),
        ("musica_tamanho", "Música: tamanho", "escolha", MUSICA_TAMANHO_OPCOES, None, None, ("wid", "tamanho:musica")),
        ("estilo_musica", "Música: estilo", "escolha", ESTILO_WIDGET_OPCOES, None, None, ("wid", "estilo:musica")),
        ("w_frase", "Frase", "bool", 0, 1, 1, ("wid", "ligado:frase")),
        ("estilo_frase", "Frase: estilo", "escolha", ESTILO_WIDGET_OPCOES, None, None, ("wid", "estilo:frase")),
        ("w_gif", "GIF ou imagem", "bool", 0, 1, 1, ("wid", "ligado:gif")),
        ("estilo_gif", "GIF ou imagem: estilo", "escolha", ESTILO_WIDGET_OPCOES, None, None, ("wid", "estilo:gif")),
    ]},
    "barra": {"titulo": "Barra", "dica": "Altura, posição e aparência da barra do Noctalia.", "itens": [
        ("b_altura", "Altura (px)", "int", 28, 64, 1, ("noctalia", "bar.default.thickness")),
        ("b_fonte", "Tamanho do texto", "float", 0.8, 1.5, 0.05, ("noctalia", "bar.default.font_scale")),
        ("b_capsula", "Opacidade das cápsulas", "pct", 0.2, 1.0, 0.02, ("capsula", "opacity")),
        ("b_pos", "Posição", "escolha", BARRA_POS_OPCOES, None, None, ("noctalia", "bar.default.position")),
        ("b_esconder", "Esconder sozinha", "bool", 0, 1, 1, ("noctalia", "bar.default.auto_hide")),
        ("b_relogio", "Relógio", "escolha", RELOGIO_OPCOES, None, None, ("noctalia", "widget.clock.format")),
        ("b_margem", "Distância da borda da tela (px)", "int", 0, 30, 1, ("noctalia", "bar.default.margin_edge")),
        ("b_pontas", "Distância das laterais (px)", "int", 0, 300, 4, ("noctalia", "bar.default.margin_ends")),
        ("b_esp", "Espaço entre itens (px)", "int", 0, 30, 1, ("noctalia", "bar.default.widget_spacing")),
        ("b_contorno", "Contorno das cápsulas (px)", "float", 0.0, 3.0, 0.5, ("capsula", "border_width")),
        ("b_cap_alt", "Altura das cápsulas", "pct", 0.5, 1.0, 0.02, ("noctalia", "bar.default.capsule_thickness")),
        ("b_fundo", "Opacidade do fundo da barra", "pct", 0.0, 1.0, 0.05, ("noctalia", "bar.default.background_opacity")),
        ("b_raio", "Cantos do fundo da barra (px)", "int", 0, 40, 2, ("noctalia", "bar.default.radius")),
        ("b_sombra", "Sombra", "bool", 0, 1, 1, ("noctalia", "bar.default.shadow")),
        ("b_peso", "Peso da letra", "escolha", PESO_OPCOES, None, None, ("noctalia_num", "bar.default.font_weight")),
        ("b_dicas", "Dica ao parar o mouse", "bool", 0, 1, 1, ("noctalia", "bar.default.show_tooltip")),
        ("b_realce", "Realce ao passar o mouse", "bool", 0, 1, 1, ("noctalia", "bar.default.hover_highlight")),
        ("b_esperta", "Esconder só quando uma janela encosta", "bool", 0, 1, 1, ("noctalia", "bar.default.smart_auto_hide")),
        ("b_reserva", "Guardar o espaço da barra", "bool", 0, 1, 1, ("noctalia", "bar.default.reserve_space")),
    ]},
    "dock": {"titulo": "Dock", "dica": "Fila de ícones dos apps abertos. Clique direito num ícone fixa o app.", "itens": [
        ("d_ligada", "Mostrar a dock", "bool", 0, 1, 1, ("noctalia", "dock.enabled")),
        ("d_pos", "Posição", "escolha", DOCK_POS_OPCOES, None, None, ("noctalia", "dock.position")),
        ("d_icone", "Tamanho dos ícones (px)", "int", 24, 96, 2, ("noctalia", "dock.icon_size")),
        ("d_esconder", "Esconder sozinha", "bool", 0, 1, 1, ("noctalia", "dock.auto_hide")),
        ("d_ampliar", "Ampliar ao passar o mouse", "bool", 0, 1, 1, ("noctalia", "dock.magnification")),
        ("d_escala", "Quanto amplia", "float", 1.0, 2.0, 0.05, ("noctalia", "dock.magnification_scale")),
        ("d_fundo", "Opacidade do fundo", "pct", 0.0, 1.0, 0.05, ("noctalia", "dock.background_opacity")),
        ("d_raio", "Cantos (px)", "int", 0, 40, 2, ("noctalia", "dock.radius")),
        ("d_margem", "Distância da borda (px)", "int", 0, 40, 2, ("noctalia", "dock.margin_edge")),
        ("d_esp", "Espaço entre ícones (px)", "int", 0, 24, 1, ("noctalia", "dock.item_spacing")),
        ("d_abertos", "Mostrar apps abertos", "bool", 0, 1, 1, ("noctalia", "dock.show_running")),
        ("d_pontos", "Pontinhos dos apps abertos", "bool", 0, 1, 1, ("noctalia", "dock.show_dots")),
        ("d_esperta", "Esconder só quando uma janela encosta", "bool", 0, 1, 1, ("noctalia", "dock.smart_auto_hide")),
        ("d_reserva", "Guardar o espaço da dock", "bool", 0, 1, 1, ("noctalia", "dock.reserve_space")),
        ("d_botao", "Botão do launcher", "escolha", DOCK_BOTAO_OPCOES, None, None, ("noctalia", "dock.launcher_position")),
    ]},
    "paineis": {"titulo": "Painéis e menus", "dica": "Central, sessão, área de transferência e as outras janelas do Noctalia.", "itens": [
        ("p_transp", "Fundo dos painéis", "escolha", TRANSP_OPCOES, None, None, ("noctalia", "shell.panel.transparency_mode")),
        ("p_cantos", "Cantos arredondados", "float", 0.0, 2.0, 0.1, ("noctalia", "shell.corner_radius_scale")),
        ("p_anim", "Animações dos painéis", "bool", 0, 1, 1, ("noctalia", "shell.animation.enabled")),
        ("p_vel", "Velocidade dos painéis", "float", 0.5, 3.0, 0.1, ("noctalia", "shell.animation.speed")),
        ("p_fonte", "Tamanho do texto nos painéis", "float", 0.8, 1.5, 0.05, ("noctalia", "accessibility.font_scale")),
        ("p_central", "Onde a Central abre", "escolha", PAINEL_LUGAR_OPCOES, None, None, ("noctalia", "shell.panel.control_center_placement")),
        ("p_sessao", "Onde o menu de sessão abre", "escolha", PAINEL_LUGAR_OPCOES, None, None, ("noctalia", "shell.panel.session_placement")),
        ("p_bordas", "Contorno dos painéis", "bool", 0, 1, 1, ("noctalia", "shell.panel.borders")),
        ("p_sombra", "Força das sombras", "pct", 0.0, 1.0, 0.05, ("noctalia", "shell.shadow.alpha")),
        ("p_contraste", "Alto contraste", "bool", 0, 1, 1, ("noctalia", "accessibility.high_contrast")),
        ("p_tela", "Arredondar os cantos da tela", "bool", 0, 1, 1, ("noctalia", "shell.screen_corners.enabled")),
        ("p_tela_raio", "Cantos da tela: tamanho (px)", "int", 8, 64, 2, ("noctalia", "shell.screen_corners.size")),
    ]},
    "osd": {"titulo": "Avisos de volume, brilho e teclas", "dica": "O cartãozinho que aparece ao mudar algo.", "itens": [
        ("o_ligado", "Mostrar esses avisos", "bool", 0, 1, 1, ("noctalia", "osd.enabled")),
        ("o_pos", "Posição", "escolha", CANTO_TELA_OPCOES, None, None, ("noctalia", "osd.position")),
        ("o_tempo", "Tempo na tela (s)", "float", 0.5, 5.0, 0.1, ("noctalia_s", "osd.hide_delay_ms")),
        ("o_escala", "Tamanho", "float", 0.7, 1.8, 0.05, ("noctalia", "osd.scale")),
        ("o_fundo", "Opacidade", "pct", 0.3, 1.0, 0.05, ("noctalia", "osd.background_opacity")),
        ("o_forma", "Formato", "escolha", OSD_FORMA_OPCOES, None, None, ("noctalia", "osd.orientation")),
        *[(f"o_{k}", f"Avisar: {n}", "bool", 0, 1, 1, ("noctalia", f"osd.kinds.{k}")) for k, n in (
            ("volume", "volume"), ("volume_input", "microfone"), ("lock_keys", "Caps Lock e Num Lock"),
            ("keyboard_layout", "layout do teclado"), ("keyboard_backlight", "luz do teclado"), ("media", "música que começou"),
            ("wifi", "Wi-Fi"), ("bluetooth", "Bluetooth"), ("power_profile", "perfil de energia"), ("nightlight", "luz noturna"),
            ("dnd", "não perturbe"), ("privacy", "câmera, microfone e tela em uso"))],
    ]},
    "alternador": {"titulo": "Alt+Tab", "dica": "Aparência do alternador de janelas.", "itens": [
        ("at_estilo", "Estilo", "escolha", ALTTAB_OPCOES, None, None, ("noctalia", "shell.window_switcher.style")),
        ("at_recente", "Última janela usada primeiro", "bool", 0, 1, 1, ("noctalia", "shell.window_switcher.mru")),
        ("at_nome", "Mostrar o nome da janela", "bool", 0, 1, 1, ("noctalia", "shell.window_switcher.show_caption")),
        ("at_icone", "Mostrar o ícone do app", "bool", 0, 1, 1, ("noctalia", "shell.window_switcher.show_app_icon")),
        ("at_conta", "Mostrar quantas janelas há", "bool", 0, 1, 1, ("noctalia", "shell.window_switcher.show_count")),
    ]},
    "papel_troca": {"titulo": "Troca do papel de parede", "dica": "Transição, encaixe e troca automática pela pasta de imagens.", "itens": [
        ("w_transicao", "Transição", "escolha", TROCA_PAPEL_OPCOES, None, None, ("noctalia_lista", "wallpaper.transition")),
        ("w_duracao", "Duração da transição (s)", "float", 0.2, 5.0, 0.1, ("noctalia_s", "wallpaper.transition_duration")),
        ("w_preencher", "Como a imagem ocupa a tela", "escolha", PREENCHER_OPCOES, None, None, ("noctalia", "wallpaper.fill_mode")),
        ("w_auto", "Trocar sozinho", "bool", 0, 1, 1, ("noctalia", "wallpaper.automation.enabled")),
        ("w_minutos", "Trocar a cada (min)", "int", 1, 720, 1, ("noctalia_min", "wallpaper.automation.interval_seconds")),
        ("w_ordem", "Ordem", "escolha", ORDEM_PAPEL_OPCOES, None, None, ("noctalia", "wallpaper.automation.order")),
        ("w_cheia", "Pausar com app em tela cheia", "bool", 0, 1, 1, ("noctalia", "wallpaper.automation.pause_on_fullscreen")),
    ]},
    "luz": {"titulo": "Luz noturna", "dica": "Deixa a tela mais quente. O botão rápido fica na Central.", "itens": [
        ("lz_forcar", "Ligada agora", "bool", 0, 1, 1, ("noctalia", "nightlight.force")),
        ("lz_noite", "Cor à noite (K, menor = mais quente)", "int", 1500, 5000, 100, ("noctalia", "nightlight.temperature_night")),
        ("lz_dia", "Cor de dia (K)", "int", 5100, 6500, 100, ("noctalia", "nightlight.temperature_day")),
    ]},
    "inatividade": {"titulo": "Quando você fica parado", "dica": "Tudo desligado = a tela nunca apaga sozinha. Vídeo e a Cafeína seguram.", "itens": [
        ("i_bloquear", "Bloquear sozinho", "bool", 0, 1, 1, ("noctalia", "idle.behavior.lock.enabled")),
        ("i_bloquear_min", "Bloquear depois de (min)", "int", 1, 120, 1, ("noctalia_min", "idle.behavior.lock.timeout")),
        ("i_tela", "Apagar a tela sozinho", "bool", 0, 1, 1, ("noctalia", "idle.behavior.screen-off.enabled")),
        ("i_tela_min", "Apagar a tela depois de (min)", "int", 1, 120, 1, ("noctalia_min", "idle.behavior.screen-off.timeout")),
        ("i_suspender", "Bloquear e suspender sozinho", "bool", 0, 1, 1, ("noctalia", "idle.behavior.lock-and-suspend.enabled")),
        ("i_suspender_min", "Suspender depois de (min)", "int", 1, 240, 1, ("noctalia_min", "idle.behavior.lock-and-suspend.timeout")),
        ("i_aviso", "Escurecer antes, como aviso (s)", "float", 0.0, 10.0, 0.5, ("noctalia", "idle.pre_action_fade_seconds")),
    ]},
    "bloqueio": {"titulo": "Aparência do bloqueio", "dica": "Vale no próximo bloqueio (Super+L).", "itens": [
        ("bl_janelas", "Usar suas janelas desfocadas como fundo", "bool", 0, 1, 1, ("noctalia", "lockscreen.blurred_desktop")),
        ("bl_desfoque", "Força do desfoque", "pct", 0.0, 1.0, 0.05, ("noctalia", "lockscreen.blur_intensity")),
        ("bl_tinta", "Escurecer o fundo", "pct", 0.0, 0.9, 0.05, ("noctalia", "lockscreen.tint_intensity")),
        ("bl_quieto", "Não perturbe enquanto bloqueado", "bool", 0, 1, 1, ("noctalia", "lockscreen.dnd")),
        ("bl_carencia", "Voltar sem senha até (s)", "int", 0, 60, 1, ("noctalia", "lockscreen.grace_period_seconds")),
        ("bl_suspender", "Bloquear antes de suspender", "bool", 0, 1, 1, ("noctalia", "lockscreen.lock_before_suspend")),
    ]},
    "sons": {"titulo": "Sons do sistema", "dica": "Efeitos curtos do Noctalia. Não mexe na música.", "itens": [
        ("s_ligado", "Sons", "bool", 0, 1, 1, ("noctalia", "audio.enable_sounds")),
        ("s_volume", "Volume dos sons", "pct", 0.0, 1.0, 0.05, ("noctalia", "audio.sound_volume")),
        ("s_notif", "Notificações", "bool", 0, 1, 1, ("noctalia", "audio.enable_notification_sounds")),
        ("s_teclas", "Teclas de volume", "bool", 0, 1, 1, ("noctalia", "audio.enable_volume_sounds")),
        ("s_foto", "Captura de tela", "bool", 0, 1, 1, ("noctalia", "audio.enable_screenshot_sounds")),
        ("s_energia", "Ligar e tirar o carregador", "bool", 0, 1, 1, ("noctalia", "audio.enable_power_sounds")),
        ("s_alem", "Deixar o volume passar de 100%", "bool", 0, 1, 1, ("noctalia", "audio.enable_overdrive")),
    ]},
    "notificacoes": {"titulo": "Notificações", "dica": "Onde aparecem, por quanto tempo e o que mostram.", "itens": [
        ("n_pos", "Posição", "escolha", NOTIF_POS_OPCOES, None, None, ("noctalia", "notification.position")),
        ("n_tempo", "Tempo na tela (s)", "int", 2, 30, 1, ("noctalia_ms", "notification.filter.sidera_8s.override_duration")),
        ("n_largura", "Largura (px)", "int", 280, 500, 10, ("noctalia", "notification.width")),
        ("n_max", "Quantas ao mesmo tempo (0 = sem limite)", "int", 0, 10, 1, ("noctalia", "notification.max_visible")),
        ("n_app", "Mostrar o nome do app", "bool", 0, 1, 1, ("noctalia", "notification.show_app_name")),
        ("n_acoes", "Mostrar os botões de ação", "bool", 0, 1, 1, ("noctalia", "notification.show_actions")),
        ("n_som", "Tocar som", "bool", 0, 1, 1, ("noctalia", "notification.filter.sidera_8s.play_sound")),
        ("n_fundo", "Opacidade", "pct", 0.3, 1.0, 0.02, ("noctalia", "notification.background_opacity")),
        ("n_escala", "Tamanho", "float", 0.7, 1.5, 0.05, ("noctalia", "notification.scale")),
        ("n_juntar", "Juntar as do mesmo app", "bool", 0, 1, 1, ("noctalia", "notification.group_by_app")),
        ("n_tempo_barra", "Barra do tempo restante", "bool", 0, 1, 1, ("noctalia", "notification.show_progress_bar")),
        ("n_borda", "Contorno", "bool", 0, 1, 1, ("noctalia", "notification.border")),
        ("n_nova", "A mais nova perto da borda", "bool", 0, 1, 1, ("noctalia", "notification.newest_on_edge")),
        ("n_hist", "Apagar do histórico depois de (h, 0 = nunca)", "int", 0, 720, 1, ("noctalia", "notification.history_retention_hours")),
        ("n_x", "Distância da lateral (px)", "int", 0, 200, 2, ("noctalia", "notification.offset_x")),
        ("n_y", "Distância de cima ou de baixo (px)", "int", 0, 200, 2, ("noctalia", "notification.offset_y")),
    ]},
    "central": {"titulo": "Central de controle", "dica": "Super+A ou botão direito na barra.", "itens": [
        ("c_largura", "Largura (px)", "int", 600, 900, 10, ("noctalia", "control_center.width")),
        ("c_lateral", "Barra lateral", "escolha", CENTRAL_LATERAL_OPCOES, None, None, ("central_lateral", "")),
        ("c_sessao", "Botão de sessão (desligar, sair)", "bool", 0, 1, 1, ("noctalia", "control_center.show_session_button")),
        ("c_visual", "Visualizador na aba Mídia", "bool", 0, 1, 1, ("noctalia", "control_center.media.show_visualizer")),
    ]},
    "central_abas": {"titulo": "Central: abas", "dica": "Quais abas aparecem na barra lateral da Central. "
                                                  "O brilho da tela fica na aba Monitor.",
                     "itens": [(f"c_aba_{i.replace('-', '_')}", f"Aba {r}", "bool", 0, 1, 1, ("aba_cc", i))
                               for i, r in CENTRAL_ABAS]},
    "central_atalhos": {"titulo": "Central: atalhos rápidos", "dica": "Os botões redondos da aba Início, na "
                                                                    "ordem (até seis). Nenhum = vaga vazia.",
                        "itens": [(f"c_atalho_{n + 1}", f"Atalho {n + 1}", "escolha", CENTRAL_ATALHOS_OPCOES,
                                   None, None, ("atalho_cc", str(n))) for n in range(CENTRAL_ATALHOS_MAX)]},
    "destaque": {"titulo": "Vídeo destacado e tela compartilhada", "dica": "Picture-in-Picture do navegador e a moldura de quem está sendo "
                                                                         "gravado. Vale para as próximas janelas.", "itens": [
        ("pip_canto", "Canto do vídeo destacado", "escolha", PIP_CANTOS, None, None, ("regra", "pip.canto")),
        ("pip_tam", "Tamanho do vídeo destacado", "pct", 0.15, 0.6, 0.01, ("regra", "pip.tamanho")),
        ("pip_areas", "Em todas as áreas", "bool", 0, 1, 1, ("regra", "pip.areas")),
        ("pip_foco", "Ir para o vídeo ao abrir", "bool", 0, 1, 1, ("regra", "pip.foco")),
        ("cast_cor", "Moldura da janela compartilhada", "escolha", CAST_CORES, None, None, ("regra", "cast.cor")),
    ]},
    **{g: {"titulo": titulo, "dica": dica, "itens": [*([ITEM_CORES] if g == "arquivos_visual" else []),
                                                          *(_item_arquivo(*i) for i in itens)]} for g, (titulo, dica, itens) in ARQUIVOS.items()},
    "galeria": {"titulo": "Sidera Galeria", "dica": "Fotos, GIFs, vídeos e áudios, com zoom e editor. Vale na próxima vez que ela abrir.", "itens": [
        ("gal_menu", "“Editar na Galeria” no botão direito", "bool", 0, 1, 1, ("galeria_menu", "")),
        ("gal_zoom", "Dois cliques aproximam", "escolha", GALERIA_ZOOM, None, None, ("galeria", "zoom")),
        ("gal_lado", "Tamanho das miniaturas (px)", "int", 90, 400, 10, ("galeria", "lado")),
        ("gal_sub", "Incluir subpastas", "bool", 0, 1, 1, ("galeria", "subpastas")),
        ("gal_seg", "Segundos por foto", "int", 1, 60, 1, ("galeria", "segundos")),
        ("gal_mudo", "Vídeos começam sem som", "bool", 0, 1, 1, ("galeria", "mudo")),
        ("gal_foto", "Editor: salvar foto em", "escolha", [("igual", "Igual ao original"), ("jpg", "JPG"), ("png", "PNG"), ("webp", "WebP")],
         None, None, ("galeria", "foto")),
        ("gal_video", "Editor: salvar vídeo em", "escolha", [("mp4", "Vídeo MP4"), ("gif", "GIF animado"), ("mp3", "Só o som, MP3"),
                                                               ("m4a", "Só o som, M4A")], None, None, ("galeria", "video")),
        ("gal_audio", "Editor: salvar áudio em", "escolha", [("igual", "Igual ao original"), ("mp3", "MP3"), ("m4a", "M4A (AAC)"), ("opus", "Opus"),
                                                               ("flac", "FLAC"), ("wav", "WAV")], None, None, ("galeria", "audio")),
        ("gal_qualidade", "Editor: qualidade do vídeo", "escolha", [("alta", "Alta"), ("boa", "Boa"), ("menor", "Arquivo menor")],
         None, None, ("galeria", "qualidade")),
    ]},
    "miniaturas": {"titulo": "Miniaturas de arquivos (Luciole)",
                   "dica": "Prévias de fotos, vídeos e PDFs no gerenciador de arquivos. Vale ao reabrir a pasta.",
                   "itens": [
        ("m_politica", "Miniaturas", "escolha", MINIATURAS_OPCOES, None, None, ("luciole", "browser.thumbnail_policy")),
        ("m_limite", "Tamanho máximo de foto ou PDF (MiB)", "int", 1, 1024, 1, ("luciole", "browser.thumbnail_max_file_mib")),
        ("m_cache", "Espaço para guardar miniaturas (MiB)", "int", 16, 8192, 64, ("luciole", "browser.thumbnail_cache_mib")),
    ]},
    "shell": {"titulo": "Shell (zsh)", "dica": "Vale no próximo terminal aberto. Só no Kitty interativo: nada muda em "
                                             "ssh, scripts, terminal do VS Code ou zsh dentro de zsh.", "itens": [
        ("vf_inicio", "Vésper: o que aparece ao abrir", "escolha", VESPER_ONDE, None, None, ("vesper_fetch", "inicio")),
        ("vf_ctrl_l", "Vésper: o que aparece no Ctrl+L", "escolha", VESPER_ONDE, None, None, ("vesper_fetch", "ctrl_l")),
        ("vf_continua", "Vésper: animação contínua", "bool", 0, 1, 1, ("vesper_fetch", "continua")),
        ("vf_segundos", "Vésper: parar depois de (segundos)", "int", 5, 3600, 5, ("vesper_fetch", "parar_depois")),
        ("ff_abrir", "Fastfetch ao abrir janela ou aba", "bool", 0, 1, 1, ("shellconf", "SIDERA_FF_ABRIR")),
        ("ff_ctrl_l", "Ctrl+L limpa e mostra o fastfetch", "bool", 0, 1, 1, ("shellconf", "SIDERA_FF_CTRL_L")),
        ("prompt", "Prompt (starship)", "escolha", PROMPT_OPCOES, None, None, ("prompt", "")),
    ]},
    "encaixe": {"titulo": "Encaixe ao arrastar",
                "dica": "Arraste a janela até a borda ou o canto da tela. Cada zona pode encaixar, maximizar ou não fazer nada.",
                "itens": [
        ("zonas", "Encaixar ao arrastar até a borda", "bool", 0, 1, 1, ("umbriel", "layout.stacking.drop_zones")),
        ("z_top", "Borda de cima", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.top")),
        ("z_left", "Borda esquerda", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.left")),
        ("z_right", "Borda direita", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.right")),
        ("z_bottom", "Borda de baixo", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.bottom")),
        ("z_top_left", "Canto superior esquerdo", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.top_left")),
        ("z_top_right", "Canto superior direito", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.top_right")),
        ("z_bottom_left", "Canto inferior esquerdo", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.bottom_left")),
        ("z_bottom_right", "Canto inferior direito", "escolha", ZONAS_OPCOES, None, None, ("umbriel", "layout.stacking.drop_zone_actions.bottom_right")),
        ("arrastando", "Opacidade da janela sendo arrastada", "pct", 0.3, 1.0, 0.05, ("umbriel", "appearance.drag_opacity")),
    ]},
    "teclado": {"titulo": "Teclado: modelo e repetição",
                "dica": "Modelo de todos os teclados (um externo diferente tem o seu em Teclados conhecidos), a tecla segurada e a luz pelo Scroll Lock.",
                "itens": [
        ("modelo", "Modelo do teclado", "escolha", MODELOS_TECLADO, None, None, ("umbriel", "input.keyboard.model")),
        ("atraso", "Atraso para repetir (ms)", "int", 150, 1000, 25, ("umbriel", "input.keyboard.repeat_delay")),
        ("taxa", "Repetições por segundo", "int", 10, 80, 1, ("umbriel", "input.keyboard.repeat_rate")),
        ("numlock", "Num Lock ligado ao entrar", "bool", 0, 1, 1, ("umbriel", "input.keyboard.numlock_toggle")),
        ("luz_scroll", "Luz do teclado pelo Scroll Lock", "bool", 0, 1, 1, ("caps", "scrolllock:")),
    ]},
    "ponteiro": {"titulo": "Touchpad e mouse", "dica": "Vale na hora.", "itens": [
        ("toque", "Touchpad: tocar para clicar", "bool", 0, 1, 1, ("umbriel", "input.touchpad.tap")),
        ("arrastar", "Touchpad: tocar e arrastar", "bool", 0, 1, 1, ("umbriel", "input.touchpad.tap_and_drag")),
        ("natural_tp", "Touchpad: rolagem natural", "bool", 0, 1, 1, ("umbriel", "input.touchpad.natural_scroll")),
        ("digitando", "Touchpad: desligar enquanto digita", "bool", 0, 1, 1, ("umbriel", "input.touchpad.disable_while_typing")),
        ("vel_tp", "Touchpad: velocidade (-1 a 1)", "float", -1.0, 1.0, 0.1, ("umbriel", "input.touchpad.sensitivity")),
        ("natural_mouse", "Mouse: rolagem natural", "bool", 0, 1, 1, ("umbriel", "input.mouse.natural_scroll")),
        ("vel_mouse", "Mouse: velocidade (-1 a 1)", "float", -1.0, 1.0, 0.1, ("umbriel", "input.mouse.sensitivity")),
        ("rol_tp", "Touchpad: velocidade da rolagem", "float", 0.1, 3.0, 0.1, ("umbriel", "input.touchpad.scroll_factor.vertical")),
        ("rol_mouse", "Mouse: velocidade da rolagem", "float", 0.1, 3.0, 0.1, ("umbriel", "input.mouse.scroll_factor.vertical")),
        ("acel_tp", "Touchpad: aceleração", "escolha", ACEL_OPCOES, None, None, ("umbriel", "input.touchpad.accel_profile")),
        ("acel_mouse", "Mouse: aceleração", "escolha", ACEL_OPCOES, None, None, ("umbriel", "input.mouse.accel_profile")),
        ("tp_clique", "Touchpad: botão direito e do meio", "escolha", CLIQUE_OPCOES, None, None, ("umbriel", "input.touchpad.click_method")),
        ("tp_rolar", "Touchpad: como rolar", "escolha", ROLAR_OPCOES, None, None, ("umbriel", "input.touchpad.scroll_method")),
        ("tp_trava", "Touchpad: soltar o que está arrastando", "escolha", TRAVA_OPCOES, None, None, ("umbriel", "input.touchpad.drag_lock")),
        ("tp_externo", "Touchpad: desligar com mouse conectado", "bool", 0, 1, 1, ("umbriel", "input.touchpad.disable_on_external_mouse")),
        ("canhoto", "Mouse: trocar os botões (canhoto)", "bool", 0, 1, 1, ("umbriel", "input.mouse.left_handed")),
        ("colar_meio", "Colar com o botão do meio", "bool", 0, 1, 1, ("umbriel", "input.middle_click_paste")),
    ]},
    "terminal": {"titulo": "Terminal (Kitty)", "dica": "Os terminais abertos recarregam na hora (a fonte nova vale em janelas novas).", "itens": [
        ("fonte_kitty", "Tamanho da fonte (pt)", "float", 8.0, 20.0, 0.5, ("kitty", "font_size")),
        ("opac_kitty", "Opacidade do fundo", "pct", 0.5, 1.0, 0.02, ("kitty", "background_opacity")),
        ("familia_kitty", "Fonte", "escolha", _fontes_mono(), None, None, ("kitty", "font_family")),
        ("margem_kitty", "Espaço interno (px)", "int", 0, 30, 1, ("kitty", "window_padding_width")),
        ("cursor_kitty", "Cursor", "escolha", CURSOR_OPCOES, None, None, ("kitty", "cursor_shape")),
        ("historico_kitty", "Linhas de histórico", "int", 1000, 100000, 1000, ("kitty", "scrollback_lines")),
        ("abas_kitty", "Abas: estilo", "escolha", ABAS_KITTY_OPCOES, None, None, ("kitty", "tab_bar_style")),
        ("abas_lado", "Abas: posição", "escolha", [("top", "Em cima"), ("bottom", "Embaixo")], None, None, ("kitty", "tab_bar_edge")),
        ("pisca_kitty", "Cursor piscando", "escolha", [("0", "Parado"), ("-1", "Piscando")], None, None, ("kitty", "cursor_blink_interval")),
        ("rastro_kitty", "Rastro do cursor", "escolha", RASTRO_KITTY_OPCOES, None, None, ("kitty", "cursor_trail")),
        ("linha_kitty", "Altura da linha", "escolha", LINHA_KITTY_OPCOES, None, None, ("kitty", "modify_font cell_height")),
        ("apagar_kitty", "Texto dos painéis sem foco", "pct", 0.4, 1.0, 0.05, ("kitty", "inactive_text_alpha")),
        ("copiar_kitty", "Copiar ao selecionar", "escolha", [("no", "Não"), ("clipboard", "Sim")], None, None, ("kitty", "copy_on_select")),
        ("fechar_kitty", "Perguntar ao fechar com algo rodando", "escolha", [("-1", "Sim"), ("0", "Não")], None, None,
         ("kitty", "confirm_os_window_close")),
        ("sino_kitty", "Som de alerta", "escolha", [("no", "Não"), ("yes", "Sim")], None, None, ("kitty", "enable_audio_bell")),
    ]},
    "teclas": {"titulo": "Teclas especiais e comportamento",
               "dica": "Passo do volume/brilho nas teclas Fn, Caps Lock, Alt+Tab, Super sozinho e Super+D.",
               "itens": [
        ("passo_volume", "Passo do volume (%)", "int", 1, 25, 1, ("passo", "XF86AudioRaiseVolume XF86AudioLowerVolume")),
        ("passo_brilho", "Passo do brilho (%)", "int", 1, 25, 1, ("passo", "XF86MonBrightnessUp XF86MonBrightnessDown")),
        ("osd_brilho", "Aviso na tela ao mudar o brilho", "bool", 0, 1, 1, ("noctalia", "osd.kinds.brightness")),
        ("caps", "Caps Lock", "escolha", CAPS_OPCOES, None, None, ("caps", "")),
        ("alttab_area", "Alt+Tab: só janelas da área atual", "bool", 0, 1, 1,
         ("noctalia", "shell.window_switcher.current_workspace_only")),
        ("super_area", "Super sozinho: só janelas da área atual", "bool", 0, 1, 1,
         ("umbriel_inv", "overview.spread.all_workspaces")),
        ("super_d", "Super+D faz", "escolha", SUPER_D_OPCOES, None, None, ("acao", "")),
    ]},
    "nanquim": {"titulo": "Nanquim", "dica": "Vale na hora. Os ajustes ficam guardados quando você volta ao Sidera.", "itens": [
        ("nq_versao", "Versão", "escolha", [("pb", "Preto e branco"), ("cor", "Colorida")], None, None, ("nanquim", "versao")),
        ("nq_destaque", "Destaque", "escolha", [("dourado", "Dourado"), ("paleta", "Cor da paleta")], None, None, ("nanquim", "destaque")),
        ("nq_reticula", "Retícula (pontinhos)", "escolha", [("nao", "Desligada"), ("suave", "Suave"), ("forte", "Forte")], None, None, ("nanquim", "reticula")),
        ("nq_cantos", "Cantos", "escolha", [("retos", "Retos"), ("leves", "Levemente arredondados")], None, None, ("nanquim", "cantos")),
        ("nq_barra", "Barra", "escolha", [("inclinada", "Pontas inclinadas"), ("reta", "Retas")], None, None, ("nanquim", "barra")),
        ("nq_pos", "Posição da barra", "escolha", BARRA_POS_OPCOES, None, None, ("nanquim", "pos")),
        ("nq_contorno", "Contorno claro na Vésper", "bool", 0, 1, 1, ("nanquim", "contorno")),
        ("nq_u_barra", "Usar em: barra", "bool", 0, 1, 1, ("nanquim", "usar_barra")),
        ("nq_u_paineis", "Usar em: painéis e avisos", "bool", 0, 1, 1, ("nanquim", "usar_paineis")),
        ("nq_u_launcher", "Usar em: launcher", "bool", 0, 1, 1, ("nanquim", "usar_launcher")),
        ("nq_u_janelas", "Usar em: janelas", "bool", 0, 1, 1, ("nanquim", "usar_janelas")),
        ("nq_u_musica", "Usar em: música", "bool", 0, 1, 1, ("nanquim", "usar_musica")),
        ("nq_u_papeis", "Usar em: papéis de parede", "bool", 0, 1, 1, ("nanquim", "usar_papeis")),
        ("nq_u_bloqueio", "Usar em: bloqueio", "bool", 0, 1, 1, ("nanquim", "usar_bloqueio")),
        ("nq_widgets", "Widgets da área de trabalho", "bool", 0, 1, 1, ("nanquim", "widgets")),
        ("nq_v_launcher", "Versão do launcher", "escolha", NQ_VERSAO_DE, None, None, ("nanquim", "v_launcher")),
        ("nq_v_musica", "Versão da música", "escolha", NQ_VERSAO_DE, None, None, ("nanquim", "v_musica")),
        ("nq_v_papeis", "Versão do papel de parede", "escolha", NQ_VERSAO_DE, None, None, ("nanquim", "v_papeis")),
        ("nq_v_bloqueio", "Versão do bloqueio", "escolha", NQ_VERSAO_DE, None, None, ("nanquim", "v_bloqueio")),
    ]},
    "bloqueio_nanquim": {"titulo": "Quadros do bloqueio (Nanquim)", "dica": "Vale no próximo bloqueio, com a aparência Nanquim em uso.", "itens": [
        ("nq_bl_q1", "Quadro de cima, à esquerda", "escolha", NQ_QUADRO, None, None, ("nanquim", "bl_q1")),
        ("nq_bl_q2", "Quadro de baixo, à esquerda", "escolha", NQ_QUADRO, None, None, ("nanquim", "bl_q2")),
        ("nq_bl_q3", "Quadro de cima, à direita", "escolha", NQ_QUADRO, None, None, ("nanquim", "bl_q3")),
        ("nq_bl_q4", "Quadro de baixo, à direita", "escolha", NQ_QUADRO, None, None, ("nanquim", "bl_q4")),
        ("nq_bl_centro", "Centro", "escolha", [("lua", "Lua de nanquim"), ("papel", "Seu papel de parede")], None, None, ("nanquim", "bl_centro")),
        ("nq_bl_hora", "Hora", "bool", 0, 1, 1, ("nanquim", "bl_hora")),
        ("nq_bl_data", "Data", "bool", 0, 1, 1, ("nanquim", "bl_data")),
        ("nq_bl_oculto", "Ocultar o conteúdo das notificações", "bool", 0, 1, 1, ("nanquim", "bl_oculto")),
    ]},
    "idioma": {"titulo": "Idioma", "dica": "Língua dos programas do Sidera. Vale quando cada um abre.", "itens": [
        ("idioma", "Idioma dos programas", "escolha", [*sl.linguas(), ("auto", "O mesmo do sistema")], None, None, ("idioma", "IDIOMA")),
    ]},
    "atualizacoes": {"titulo": "Como atualizar", "dica": "As quatro primeiras e o ponto de restauração valem para o computador inteiro; o resto, só para você.", "itens": [
        *((f"atu_{k}", nome, "escolha", [("automatica", "Automática"), ("avisar", "Avisar"), ("desligada", "Desligada")], None, None, ("atualizacoes", k.upper()))
          for k, nome in (("seguranca", "Segurança"), ("sistema", "Sistema"), ("noctalia", "Noctalia"), ("sidera", "Sidera"), ("apps", "Aplicativos"))),
        ("atu_ponto", "Ponto de restauração", "bool", 0, 1, 1, ("atualizacoes", "PONTO")),
        ("atu_icone", "Ícone na barra", "bool", 0, 1, 1, ("atualizacoes", "ICONE")),
        ("atu_vesper", "Vésper nos avisos", "bool", 0, 1, 1, ("atualizacoes", "VESPER")),
    ]},
    "zen": {"titulo": "Zen: janela e página", "dica": "Aparência do Zen Browser e onde a página do Sidera aparece. Vale ao reiniciar o Zen.", "itens": [
        ("z_cores", "Cores do Sidera", "bool", 0, 1, 1, ("zen", "CORES")),
        ("z_fonte", "Fonte do Sidera", "bool", 0, 1, 1, ("zen", "FONTE")),
        ("z_inicio", "Página do Sidera ao abrir", "bool", 0, 1, 1, ("zen", "INICIO")),
        ("z_nova", "Página do Sidera em nova aba", "bool", 0, 1, 1, ("zen", "NOVA_ABA")),
        ("z_lateral", "Barra lateral", "escolha", [("some", "Some sozinha"), ("icones", "Só ícones"), ("aberta", "Sempre aberta")], None, None, ("zen", "LATERAL")),
        ("z_vidro", "Transparência do vidro (%)", "int", 0, 40, 5, ("zen", "VIDRO")),
        ("z_igual", "Cantos iguais aos das outras janelas", "bool", 0, 1, 1, ("zen", "IGUAL")),
        ("z_cantos", "Cantos da página (px)", "int", 0, 32, 1, ("zen", "CANTOS")),
        ("z_visual", "Abas e busca no visual do Sidera", "bool", 0, 1, 1, ("zen", "VISUAL")),
    ]},
    "captura": {"titulo": "Foto",
                "dica": "Onde a foto fica e o que acontece depois da captura. Vale na próxima captura.",
                "itens": [
        ("pasta_fotos", "Pasta das capturas", "texto", None, None, None, ("conf", "PASTA_FOTOS")),
        ("formato_foto", "Formato", "escolha", [("png", "PNG (sem perda)"), ("jpg", "JPG (arquivo menor)")],
         None, None, ("conf", "FORMATO")),
        ("qualidade_jpg", "Qualidade do JPG (%)", "int", 50, 100, 5, ("conf", "QUALIDADE_JPG")),
        ("copiar_foto", "Copiar para a área de transferência", "bool", 0, 1, 1, ("conf", "COPIAR")),
        ("salvar_foto", "Salvar na pasta", "bool", 0, 1, 1, ("conf", "SALVAR")),
        ("notificar_foto", "Avisar com miniatura (Abrir, Pasta, Editar)", "bool", 0, 1, 1, ("conf", "NOTIFICAR")),
        ("cursor_captura", "Mostrar o cursor", "bool", 0, 1, 1, ("conf", "CURSOR")),
        ("menu_antigo", "Usar o menu antigo do Print", "bool", 0, 1, 1, ("conf", "MENU_ANTIGO")),
    ]},
    "gravacao": {"titulo": "Vídeo",
                 "dica": "Em Vídeo, o círculo vermelho grava. Durante a gravação, o tempo aparece ao lado do relógio; "
                         "Print de novo para.", "itens": [
        ("pasta_grav", "Pasta das gravações", "texto", None, None, None, ("conf", "PASTA")),
        ("audio_grav", "Áudio padrão", "escolha", [("nenhum", "Sem áudio"), ("sistema", "Sistema"),
                                                    ("microfone", "Microfone"), ("ambos", "Sistema + microfone")],
         None, None, ("conf", "AUDIO")),
        ("fps_grav", "Quadros por segundo", "escolha", [("30", "30"), ("60", "60")], None, None, ("conf", "FPS")),
        ("qualidade_grav", "Qualidade", "escolha", [("medium", "Média (arquivo menor)"), ("high", "Alta"),
                                                    ("very_high", "Muito alta")], None, None, ("conf", "QUALIDADE")),
    ]},
    "launcher": {"titulo": "Launcher (rofi)", "dica": "Vale na próxima vez que o launcher abrir.", "itens": [
        ("largura", "Largura (% da tela)", "int", 30, 80, 1, ("rofi", "largura")),
        ("fonte_rofi", "Tamanho da fonte (pt)", "int", 8, 16, 1, ("rofi", "fonte")),
        ("rofi_linhas", "Itens visíveis", "int", 3, 14, 1, ("rofi", "linhas")),
        ("rofi_banner", "Altura do banner (px)", "int", 140, 320, 10, ("rofi", "banner")),
        ("rofi_colunas", "Colunas", "int", 1, 4, 1, ("rofi", "colunas")),
        ("rofi_icone", "Tamanho dos ícones (px)", "int", 16, 64, 2, ("rofi", "icone")),
        ("rofi_cantos", "Cantos (px)", "int", 0, 40, 1, ("rofi", "cantos")),
    ]},
}


def _num(tipo: str, v):
    if tipo == "bool":
        return v if isinstance(v, bool) else str(v).lower() == "true"
    if tipo == "int":
        return int(round(float(v)))
    return round(float(v), 3)


KITTY_PADROES = {"font_family": "monospace", "window_padding_width": 0, "cursor_shape": "block",
                 "scrollback_lines": 2000, "tab_bar_style": "fade", "tab_bar_edge": "bottom", "cursor_blink_interval": "-1",
                 "cursor_trail": "0", "modify_font cell_height": "100%", "inactive_text_alpha": 1.0, "copy_on_select": "no",
                 "confirm_os_window_close": "-1", "enable_audio_bell": "yes"}


def _ler_kitty(chave: str) -> str:
    try:
        m = re.search(r"^" + re.escape(chave) + r"\s+(.+?)\s*$", KITTY_CONF.read_text(), re.M)
        return m.group(1) if m else ""
    except OSError:
        return ""


ROFI_MEDIDAS = {"largura": ("window", "width"), "cantos": ("window", "border-radius"), "linhas": ("listview", "lines"),
                "colunas": ("listview", "columns"), "icone": ("element-icon", "size"), "banner": ("banner", "height")}


def _rofi_rx(qual: str) -> str:
    bloco, prop = ROFI_MEDIDAS[qual]
    return rf"(^{re.escape(bloco)}\s*\{{[^}}]*?(?<![\w-]){re.escape(prop)}:\s*)(\d+)"


def _ler_rofi(qual: str) -> str:
    try:
        txt = ROFI_RASI.read_text()
    except OSError:
        return ""
    if qual in ROFI_MEDIDAS:
        m = re.search(_rofi_rx(qual), txt, re.M | re.S)
        return m.group(2) if m else ""
    else:
        m = re.search(r'"Outfit (\d+)"', txt)
    return m.group(1) if m else ""


def _ler_inativas() -> str:
    m = re.search(r"^match\.is_focused\s*=\s*false\s*\nopacity\s*=\s*([\d.]+)", UMBRIEL_SIDERA.read_text(), re.M)
    return m.group(1) if m else "1.0"


PADROES_AJUSTE = {"input.touchpad.sensitivity": 0.0, "input.mouse.sensitivity": 0.0,
                  "input.touchpad.scroll_factor.vertical": 1.0, "input.mouse.scroll_factor.vertical": 1.0,
                  "input.touchpad.accel_profile": "adaptive", "input.mouse.accel_profile": "adaptive",
                  "input.touchpad.drag_lock": "off", "input.touchpad.disable_on_external_mouse": False,
                  "input.mouse.left_handed": False, f"{BRILHO_SECAO}.light.spread": 48,
                  "animation.windows_in.style": "popin", "animation.windows_out.style": "popin",
                  "animation.workspaces.style": "slide", "appearance.outer_border_width": 0,
                  "appearance.drag_opacity": 0.75, f"{BRILHO_SECAO}.light.intensity": 1.2,
                  **{f"layout.stacking.drop_zone_actions.{z}": "region" for z in
                     ("top", "bottom", "left", "right", "top_left", "top_right", "bottom_left", "bottom_right")}}


_LIDO: dict = {}                                       # leitura em bloco, por um instante (uma tela tem dezenas de opções)


def _lido(chave: str, ler):
    agora = time.monotonic()
    if agora - _LIDO.get("t", 0) > 1.5:
        _LIDO.clear()
        _LIDO["t"] = agora
    if chave not in _LIDO:
        _LIDO[chave] = ler()
    return _LIDO[chave]


def _noctalia_tudo() -> dict:
    try:                                               # só a saída normal: os avisos dele vão no canal de erro
        p = subprocess.run(["noctalia", "config", "export", "full"], capture_output=True, text=True, timeout=10)
        return tomllib.loads(p.stdout)
    except (OSError, subprocess.TimeoutExpired, tomllib.TOMLDecodeError):
        return {}


def _noctalia_valor(path: str) -> str:
    """Valor de uma opção do Noctalia, como texto, lendo todas de uma vez; sem ela, pergunta só essa."""
    d = _lido("noctalia", _noctalia_tudo)
    for p in path.split("."):
        d = d.get(p) if isinstance(d, dict) else None
    if d is None or isinstance(d, dict):
        return cfg_get(path)
    if isinstance(d, list):
        return str(d[0]) if d else ""
    return str(d).lower() if isinstance(d, bool) else str(d)


def _umbriel_valor(alvo: str, padrao=None):
    topo, *resto = alvo.split(".")
    d = _lido(topo, lambda: _umbriel_topo(topo))
    for p in resto:
        d = d.get(p) if isinstance(d, dict) else None
    if d is not None:
        return d
    ok, out = run("umbriel", "config", "get", alvo)
    s = out.strip() if ok else ""
    if s in ("", "null"):
        return PADROES_AJUSTE.get(alvo, padrao)
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        return s


def _brilho_atual() -> str:
    if _umbriel_valor("effects.border", "") != BRILHO_PRESET:
        return ""
    return "fixo" if float(_umbriel_valor(f"{BRILHO_SECAO}.speed", 1.0) or 0) == 0 else "pulsante"


def _mola_atual() -> str:
    v = _umbriel_valor("animation.springs.sidera.stiffness", 520)
    try:
        return f"{float(v):g}"
    except (TypeError, ValueError):
        return "520"


def _umbriel_topo(topo: str):
    ok, out = run("umbriel", "config", "get", topo)
    try:
        return json.loads(out) if ok else None
    except json.JSONDecodeError:
        return None


def _amortecimento() -> float:
    try:
        return round(float(_umbriel_valor("animation.springs.sidera.damping", 1.0) or 1.0), 2)
    except (TypeError, ValueError):
        return 1.0


_WEST: dict = {}


def _nanquim_na_barra() -> bool:
    import sidera_nanquim                              # ele usa este módulo
    return sidera_nanquim.ativo("barra")


def ajustes_atuais(grupo: str) -> dict:
    _WEST.clear()
    vals = {}
    for ident, _, tipo, lo, hi, _, (origem, alvo) in AJUSTES[grupo]["itens"]:
        if origem == "umbriel":
            import sidera_nanquim                      # ele usa este módulo
            nq = _WEST.setdefault("janelas", sidera_nanquim.janelas() if sidera_nanquim.ativo("janelas") else {})
            v = nq[alvo] if alvo in nq else _umbriel_valor(alvo, lo[0][0] if tipo == "escolha" else lo)
        elif ident == "b_pos" and _nanquim_na_barra():
            import sidera_nanquim
            v = sidera_nanquim.opcoes()["pos"]
        elif origem == "wid":
            if alvo == "comportamento":
                v = widgets_conf()["comportamento"]
            else:
                campo, w = alvo.split(":")
                v = _WEST.setdefault("e", widgets_estado())[w].get(campo, "")
        elif origem == "brilho":
            v = _brilho_atual()
        elif origem == "mola":
            v = _mola_atual()
        elif origem == "area_anim":
            v = _umbriel_valor("animation.workspaces.style", "slide")
        elif origem == "mola_amort":
            v = _amortecimento()
        elif origem == "cursor_ef":
            ligado = _umbriel_valor("effects.cursor", "") == CURSOR_PRESET
            v = Path(str(_umbriel_valor(f"{CURSOR_SECAO}.shader", ""))).parent.name if ligado else ""
        elif origem == "umbriel_s":
            v = float(_umbriel_valor(alvo, 0) or 0) / 1000
        elif origem == "canto":
            c = _umbriel_valor(f"hot_corners.{alvo}") or {}
            v = (c.get("action") or "") if c.get("enabled") else ""
        elif origem == "inativas":
            v = _ler_inativas()
        elif origem == "kitty":
            v = _ler_kitty(alvo) or KITTY_PADROES.get(alvo, 1.0 if tipo == "pct" else 12)
        elif origem == "noctalia_ms":
            v = round(float(cfg_get(alvo) or 8000) / 1000)
        elif origem == "central_lateral":
            v = cfg_get("control_center.sidebar_section") or "compact"
        elif origem == "aba_cc":
            v = alvo not in _WEST.setdefault("abas", central_abas_ocultas())
        elif origem == "atalho_cc":
            v = (_WEST.setdefault("atalhos", central_atalhos()) + [""] * CENTRAL_ATALHOS_MAX)[int(alvo)]
        elif origem == "luciole":
            v = luciole_conf().get(alvo.split(".")[-1], LUCIOLE_PADROES[alvo.split(".")[-1]])
        elif origem == "galeria":
            v = galeria_conf()[alvo]
        elif origem == "galeria_menu":
            v = GALERIA_SCRIPT.is_file()
        elif origem == "modelo_cor":
            v = alvo in modelos_cor()
        elif origem == "regra":
            v = regra_valor(alvo)
        elif origem == "shellconf":
            v = shell_conf().get(alvo, "1") == "1"
        elif origem == "zen":
            import sidera_zen                          # ele usa este módulo: só dá para trazer aqui dentro
            v = _WEST.setdefault("zen", sidera_zen.conf())[alvo]
            v = v == "1" if tipo == "bool" else v
        elif origem == "idioma":
            v = sl.escolhida()
        elif origem == "nanquim":
            import sidera_nanquim
            v = _WEST.setdefault("nanquim", sidera_nanquim.opcoes())[alvo]
        elif origem == "atualizacoes":
            import sidera_atualizacoes
            v = _WEST.setdefault("atualizacoes", sidera_atualizacoes.conf())[alvo]
            v = v == "1" if tipo == "bool" else v
        elif origem == "prompt":
            v = prompt_atual()
        elif origem == "vesper_fetch":
            v = vesper_fetch_conf()[alvo]
        elif origem == "rofi":
            v = _ler_rofi(alvo) or lo
        elif origem == "noctalia":
            v = _noctalia_valor(alvo) or ("false" if tipo == "bool" else lo if tipo not in ("escolha", "texto") else "")
        elif origem in ("noctalia_num", "noctalia_lista"):
            v = _noctalia_valor(alvo)
        elif origem == "capsula":
            v = _noctalia_valor(f"bar.default.capsule_{alvo}")
        elif origem in FATOR_NOCTALIA:
            v = round(float(_noctalia_valor(alvo) or 0) / FATOR_NOCTALIA[origem], 2)
        elif origem == "umbriel_inv":
            ok, out = run("umbriel", "config", "get", alvo)
            v = out.strip() != "true"
        elif origem == "passo":
            m = re.search(r"(\d+)\s*$", _kb_acao(alvo.split()[0]))
            v = m.group(1) if m else 5
        elif origem == "caps":                         # alvo = prefixo da opção xkb ("" = caps:)
            ok, out = run("umbriel", "config", "get", "input.keyboard.options")
            opts = out.strip().strip('"') if ok and out.strip() != "null" else ""
            v = next((o for o in opts.split(",") if o.startswith(alvo or "caps:")), "")
            if tipo == "bool":
                v = bool(v)
        elif origem == "acao":
            combo = _combo_da_acao([o for o, _ in lo])
            v = _kb_acao(combo) if combo else lo[0][0]
        else:                                          # conf
            v = captura_conf()[alvo]
            if tipo == "bool":
                v = v == "1"
        if tipo in ("escolha", "texto"):
            vals[ident] = str(v)
            continue
        try:
            vals[ident] = _num(tipo, v)
        except (TypeError, ValueError):
            vals[ident] = _num(tipo, lo)
    return vals


def _texto_valor(tipo: str, v, opcoes=None) -> str:
    if tipo == "escolha":
        return dict(opcoes or []).get(v, v).lower()
    if tipo == "texto":
        return str(v)
    if tipo == "bool":
        return "ligado" if v else "desligado"
    if tipo == "pct":
        return pct(v)
    return f"{v:g}"


def _garantir_brilho(txt: str) -> str:
    """O preset do brilho mora no sidera.toml (shader "pulse" do pacote, intensidade e ritmo nossos)."""
    if f"[{BRILHO_SECAO}]" in txt:
        return txt
    return txt.rstrip("\n") + "\n" + BLOCO_BRILHO


BLOCO_BRILHO = f"""
# Brilho da borda (app Sidera → Janelas): preset próprio com o shader "pulse" do pacote.
# speed = 0 deixa o brilho fixo; [effects] border = "" desliga.
[{BRILHO_SECAO}]
kind      = "border"
shader    = "/usr/share/umbriel/effects/border/pulse/shader.glsl"
palette   = true
padding   = 24
speed     = 1.0

[{BRILHO_SECAO}.light]
spread    = 48
intensity = 1.2
threshold = 0.4

[effects]
border = ""
"""


FATOR_NOCTALIA = {"noctalia_s": 1000, "noctalia_min": 60}      # no arquivo: milissegundos e segundos


def _barra_capsulas(campo: str, v) -> Resultado:
    """A cápsula do Wi-Fi/volume/bateria é um grupo com valores próprios: acompanha as outras."""
    ok, out = cfg_set(f"bar.default.capsule_{campo}", v)
    if not ok:
        return ok, out
    grupos = _noctalia_tudo().get("bar", {}).get("default", {}).get("capsule_group", [])
    if not grupos:
        return True, ""

    def lit(x):
        return "[" + ", ".join(map(lit, x)) + "]" if isinstance(x, list) else literal_toml(x)
    itens = ["{ " + ", ".join(f"{k} = {lit(x)}" for k, x in {**g, campo: v}.items()) + " }" for g in grupos]
    return nmsg("config-set", "bar.default.capsule_group", "[" + ", ".join(itens) + "]")


def aplicar_ajustes(grupo: str, novos: dict) -> Resultado:
    """Aplica os itens que mudaram, todos juntos; valida; desfaz se falhar; um commit."""
    _LIDO.clear()
    try:
        return _aplicar_ajustes(grupo, novos)
    finally:
        _LIDO.clear()


def _aplicar_ajustes(grupo: str, novos: dict) -> Resultado:
    if grupo == "widgets":
        return widgets_aplicar(novos)
    g = AJUSTES[grupo]
    atuais = ajustes_atuais(grupo)
    mud = []
    for ident, rot, tipo, lo, hi, _, onde in g["itens"]:
        if ident not in novos:
            continue
        if tipo == "escolha":
            v = str(novos[ident])
            if v not in dict(lo):
                return False, f"{rot}: opção desconhecida"
        elif tipo == "texto":
            v = str(novos[ident]).strip()
            if not v:
                return False, f"{rot}: não pode ficar vazio"
        else:
            v = _num(tipo, novos[ident])
            if tipo != "bool" and not lo <= v <= hi:
                return False, f"{rot}: use um valor entre {lo:g} e {hi:g}"
        if v != atuais[ident]:
            mud.append((ident, rot, tipo, v, onde))
    if not mud:
        return True, "nada mudou"
    por_origem: dict[str, list] = {}
    for m in mud:
        por_origem.setdefault(m[4][0], []).append(m)

    import sidera_nanquim                              # ele usa este módulo
    if por_origem.get("umbriel") and sidera_nanquim.ativo("janelas"):      # o Nanquim tem os próprios cantos, borda, sombra e desfoque
        dele = {m[4][1]: m[3] for m in por_origem["umbriel"] if m[4][1] in sidera_nanquim.JANELAS}
        if dele:
            r = sidera_nanquim.definir_janelas(dele)
            por_origem["umbriel"] = [m for m in por_origem["umbriel"] if m[4][1] not in dele]
            if not r[0] or not any(por_origem.values()):
                return r

    if any(m[0] == "b_pos" for m in mud) and _nanquim_na_barra():      # a posição é da barra em uso; cada estilo lembra a sua
        r = sidera_nanquim.definir(pos=next(m[3] for m in mud if m[0] == "b_pos"))
        por_origem["noctalia"] = [m for m in por_origem["noctalia"] if m[0] != "b_pos"]
        if not r[0] or not any(por_origem.values()):
            return r

    linhas_novas = frozenset(BLOCO_BRILHO.splitlines())
    umb = [o for o in ("umbriel", "inativas", "umbriel_inv", "passo", "caps", "acao", "brilho", "mola", "canto",
                      "mola_amort", "cursor_ef", "umbriel_s", "area_anim", "regra")
           if por_origem.get(o)]
    if umb:
        txt = UMBRIEL_SIDERA.read_text()
        chaves = set()
        for _, _, _, v, (_, alvo) in por_origem.get("umbriel_inv", []):
            secao, chave = alvo.rsplit(".", 1)
            txt = _toml_definir(txt, secao, chave, literal_toml(not v))
            chaves.add(chave)
        for _, _, _, v, (_, alvo) in por_origem.get("passo", []):
            for combo in alvo.split():
                base = re.sub(r"\s+\d+\s*$", "", _kb_acao(combo))
                txt, n = _trocar_acao_kb(txt, combo, f"{base} {v}")
                if n != 1:
                    return False, f"não achei {combo} em sidera.toml"
                chaves.add(f'"{combo}"')
        if por_origem.get("caps"):
            ok, out = run("umbriel", "config", "get", "input.keyboard.options")
            opts = [o for o in (out.strip().strip('"') if ok and out.strip() != "null" else "").split(",") if o]
            for _, _, tipo, v, (_, alvo) in por_origem["caps"]:
                prefixo = alvo or "caps:"
                opts = [o for o in opts if not o.startswith(prefixo)]
                if tipo == "bool":
                    v = XKB_BOOL[prefixo] if v else ""
                if v:
                    opts.append(v)
            txt = _toml_definir(txt, "input.keyboard", "options", json.dumps(",".join(opts)))
            chaves.add("options")
        for _, _, _, v, _ in por_origem.get("acao", []):
            combo = _combo_da_acao([o for o, _ in SUPER_D_OPCOES])
            if not combo:
                return False, "não achei o atalho do Super+D em sidera.toml"
            txt, n = _trocar_acao_kb(txt, combo, v)
            chaves.add(f'"{combo}"')
        for _, _, _, v, _ in por_origem.get("brilho", []):
            txt = _garantir_brilho(txt)
            txt = _toml_definir(txt, "effects", "border", json.dumps(BRILHO_PRESET if v else ""))
            if v:
                txt = _toml_definir(txt, BRILHO_SECAO, "speed", "0.0" if v == "fixo" else "1.0")
            chaves |= {"border", "speed"}
        for _, _, _, v, (_, canto) in por_origem.get("canto", []):
            txt = _toml_definir(txt, f"hot_corners.{canto}", "enabled", literal_toml(bool(v)))
            if v:
                txt = _toml_definir(txt, f"hot_corners.{canto}", "action", json.dumps(v))
            chaves |= {"enabled", "action"}
        if por_origem.get("mola") or por_origem.get("mola_amort"):
            rigidez = next((m[3] for m in por_origem.get("mola", [])), _mola_atual())
            amort = next((m[3] for m in por_origem.get("mola_amort", [])), _amortecimento())
            txt = _toml_definir(txt, "animation.springs", "sidera", f"{{ damping = {amort}, stiffness = {rigidez} }}")
            chaves.add("sidera")
        for _, _, _, v, _ in por_origem.get("cursor_ef", []):
            txt = _garantir_brilho(txt)                   # é ele que cria a tabela [effects]
            if v:
                for chave, val in (("kind", "cursor"), ("shader", f"/usr/share/umbriel/effects/cursor/{v}/shader.glsl"),
                                   ("palette", v == "glow"), ("radius", CURSOR_EF_RAIO[v])):
                    txt = _toml_definir(txt, CURSOR_SECAO, chave, literal_toml(val))
            txt = _toml_definir(txt, "effects", "cursor", json.dumps(CURSOR_PRESET if v else ""))
            chaves |= {"cursor", "kind", "shader", "palette", "radius"}
        for _, _, _, v, _ in por_origem.get("area_anim", []):
            if v == "reveal":                             # "Revelar" só existe com um efeito de animação escolhido
                for chave, val in (("kind", "animation"), ("shader", f"{REVELAR_PASTA}/shader.glsl")):
                    txt = _toml_definir(txt, f"effects.preset.{REVELAR_PRESET}", chave, literal_toml(val))
            txt = _toml_definir(txt, "animation.workspaces", "effect", json.dumps(REVELAR_PRESET if v == "reveal" else ""))
            txt = _toml_definir(txt, "animation.workspaces", "style", json.dumps(v))
            chaves |= {"kind", "shader", "effect", "style"}
        for _, _, _, v, (_, alvo) in por_origem.get("umbriel_s", []):
            secao, chave = alvo.rsplit(".", 1)
            txt = _toml_definir(txt, secao, chave, str(int(v * 1000)))
            chaves.add(chave)
        for _, _, tipo, v, (_, alvo) in por_origem.get("umbriel", []):
            if alvo.startswith(BRILHO_SECAO):
                txt = _garantir_brilho(txt)
            secao, chave = alvo.rsplit(".", 1)
            txt = _toml_definir(txt, secao, chave, literal_toml(v))
            chaves.add(chave)
        for _, _, _, v, _ in por_origem.get("inativas", []):
            txt, n = re.subn(r"^(match\.is_focused\s*=\s*false\s*\nopacity\s*=\s*)[\d.]+", rf"\g<1>{v:g}", txt, count=1, flags=re.M)
            if n != 1:
                return False, "não achei a regra das janelas sem foco em sidera.toml"
            chaves.add("opacity")
        for _, _, _, v, (_, alvo) in por_origem.get("regra", []):
            txt, mudadas = regra_trocar(txt, alvo, v)
            linhas_novas |= mudadas
        ok, out = _gravar_umbriel(txt, chaves, linhas_novas)
        if not ok:
            return False, out

    for _, _, _, v, (_, alvo) in por_origem.get("noctalia", []):
        ok, out = cfg_set(alvo, v)
        if not ok:
            return False, f"erro no Noctalia: {out}"
    for _, _, _, v, (_, campo) in por_origem.get("capsula", []):
        ok, out = _barra_capsulas(campo, v)
        if not ok:
            return False, f"erro no Noctalia: {out}"
    for o in ("noctalia_num", "noctalia_lista", *FATOR_NOCTALIA):
        for _, _, _, v, (_, alvo) in por_origem.get(o, []):
            lit = v if o == "noctalia_num" else json.dumps([v]) if o == "noctalia_lista" else str(round(v * FATOR_NOCTALIA[o]))
            ok, out = nmsg("config-set", alvo, lit)
            if not ok:
                return False, f"erro no Noctalia: {out}"
    for _, _, _, v, (_, alvo) in por_origem.get("noctalia_ms", []):
        cfg_set(alvo, int(v) * 1000)
    for _, _, _, v, _ in por_origem.get("central_lateral", []):
        cfg_set("control_center.sidebar_section", v)
        cfg_set("control_center.sidebar", v)
    if por_origem.get("aba_cc"):
        ocultas = central_abas_ocultas()
        for _, _, _, v, (_, aba) in por_origem["aba_cc"]:
            ocultas = [a for a in ocultas if a != aba] + ([] if v else [aba])
        ok, out = central_definir_abas(ocultas)
        if not ok:
            return False, out
    if por_origem.get("atalho_cc"):
        vagas = (central_atalhos() + [""] * CENTRAL_ATALHOS_MAX)[:CENTRAL_ATALHOS_MAX]
        for _, _, _, v, (_, n) in por_origem["atalho_cc"]:
            vagas[int(n)] = v
        ok, out = central_definir_atalhos([v for v in vagas if v])
        if not ok:
            return False, out
    if por_origem.get("luciole"):
        ok, out = luciole_definir({alvo.split(".")[-1]: v for _, _, _, v, (_, alvo) in por_origem["luciole"]})
        if not ok:
            return False, out
    if por_origem.get("galeria"):
        galeria_definir({alvo: v for _, _, _, v, (_, alvo) in por_origem["galeria"]})
    for _, _, _, v, _ in por_origem.get("galeria_menu", []):
        ok, out = galeria_menu(v)
        if not ok:
            return False, out
    for _, _, _, v, (_, alvo) in por_origem.get("modelo_cor", []):
        ids = modelos_cor()
        if not ids:                                    # nunca gravar por cima do que não deu para ler
            return False, "não consegui ler os modelos de cores do Noctalia"
        ids = [i for i in ids if i != alvo] + ([alvo] if v else [])
        ok, out = nmsg("config-set", "theme.templates.builtin_ids", json.dumps(ids))
        if not ok:
            return False, f"erro no Noctalia: {out}"
    if por_origem.get("shellconf"):
        d = shell_conf()
        for _, _, _, v, (_, chave) in por_origem["shellconf"]:
            d[chave] = "1" if v else "0"
        _gravar_shell_conf(d)
    if por_origem.get("vesper_fetch"):
        ok, out = vesper_fetch_definir({alvo: v for _, _, _, v, (_, alvo) in por_origem["vesper_fetch"]})
        if not ok:
            return False, out
    for _, _, _, v, _ in por_origem.get("prompt", []):
        ok, out = prompt_aplicar(v)
        if not ok:
            return False, out

    recado = ""
    if por_origem.get("zen"):
        import sidera_zen
        ok, out = sidera_zen.aplicar(**{alvo: str(int(v)) if tipo != "escolha" else v for _, _, tipo, v, (_, alvo) in por_origem["zen"]})
        if not ok:
            return False, out
        recado = out.removeprefix("Zen configurado.").strip()
    if por_origem.get("nanquim"):
        import sidera_nanquim                          # ele usa este módulo
        return sidera_nanquim.definir(**{alvo: v for _, _, _, v, (_, alvo) in por_origem["nanquim"]})
    for _, _, _, v, _ in por_origem.get("idioma", []):
        if not sl.definir(v):
            return False, "não achei o dicionário dessa língua"
    if por_origem.get("atualizacoes"):
        import sidera_atualizacoes
        import sidera_mascote
        for _, _, _, v, (_, alvo) in por_origem["atualizacoes"]:
            if alvo == "VESPER" and not (r := sidera_mascote.acompanhar("avisos", bool(v)))[0]:
                return r
        ok, out = sidera_atualizacoes.aplicar(**{alvo: str(int(v)) if tipo != "escolha" else v for _, _, tipo, v, (_, alvo) in por_origem["atualizacoes"]})
        if not ok:
            return False, out

    if por_origem.get("conf"):
        d = captura_conf()
        for _, _, _, v, (_, chave) in por_origem["conf"]:
            d[chave] = (("1" if v else "0") if isinstance(v, bool) else
                        str(int(v)) if isinstance(v, float) and v.is_integer() else str(v))
        _gravar_captura_conf(d)

    if por_origem.get("kitty"):
        txt = KITTY_CONF.read_text()
        novo = txt
        for _, _, tipo, v, (_, chave) in por_origem["kitty"]:
            lit = (f"{v:.1f}" if chave == "font_size" else f"{v:.2f}" if tipo == "pct" else
                   str(v) if tipo != "escolha" else v)
            novo, n = re.subn(r"^(" + re.escape(chave) + r"\s+).+?$", lambda m: m.group(1) + lit, novo, count=1, flags=re.M)
            if n != 1:
                novo = novo.rstrip("\n") + f"\n{chave} {lit}\n"
        KITTY_CONF.write_text(novo)
        run("pkill", "-USR1", "-x", "kitty")         # kitty recarrega a config com SIGUSR1

    if por_origem.get("rofi"):
        txt = ROFI_RASI.read_text()
        novo = txt
        for _, _, _, v, (_, qual) in por_origem["rofi"]:
            if qual in ROFI_MEDIDAS:
                novo, n = re.subn(_rofi_rx(qual), rf"\g<1>{v}", novo, count=1, flags=re.M | re.S)
                if qual == "banner":                  # o vazio acima do avatar acompanha a altura
                    novo = re.sub(r"(^banner-vazio1\s*\{\s*padding:\s*)\d+", rf"\g<1>{v - 80}", novo, count=1, flags=re.M)
            else:                                     # todas as fontes andam juntas (mantém a hierarquia)
                delta = v - int(_ler_rofi("fonte") or v)
                novo, n = re.subn(r'"Outfit (\d+)"', lambda m: f'"Outfit {max(6, int(m.group(1)) + delta)}"', novo)
            if not n:
                return False, "não achei o valor no sidera.rasi"
        ROFI_RASI.write_text(novo)
        ok, out = run("rofi", "-theme", str(ROFI_RASI), "-dump-theme")
        if not ok:
            ROFI_RASI.write_text(txt)
            return False, f"o rofi recusou o tema, desfeito: {out[:200]}"

    opcoes = {i[0]: i[3] for i in g["itens"]}
    resumo = ", ".join(f"{rot.split(' (')[0].lower()} {_texto_valor(tipo, v, opcoes.get(ident))}"
                       for ident, rot, tipo, v, _ in mud)
    if "cantos" in {m[0] for m in mud}:                  # o Zen pode estar seguindo os cantos das janelas
        import sidera_zen
        if sidera_zen.CONF.exists() and sidera_zen.conf()["IGUAL"] == "1":
            _LIDO.clear()                                # senão lê o raio de antes
            sidera_zen.aplicar()
    feito_agora = commit(f"{g['titulo']}: {resumo}")
    return True, f"{resumo[0].upper()}{resumo[1:]}. {recado}" if recado else feito_agora


if __name__ == "__main__" and len(sys.argv) == 4 and sys.argv[1] == "vigia":
    _vigia(sys.argv[2], sys.argv[3])


# ================================================================ ajuda de atalhos (Super+F1 / Super+?)
# Gerada na hora a partir dos atalhos ATIVOS do Umbriel (pacote + Sidera): nunca escrita à mão.
GRUPOS_AJUDA = [
    ("Essenciais", r"sidera-|bin/constelacao|overview|control-center|settings-|cheatsheet|clipboard|window-switcher|show-desktop|desktop-widgets"),
    ("Janelas", r"^window-|^column-"),
    ("Áreas de trabalho", r"^workspace-"),
    ("Apps", r"^spawn (?!noctalia)"),
    ("Sistema", r"session|keyboard-layout|screenshot|zoom|shortcuts-inhibit|scratchpad"),
    ("Teclas especiais", r"."),
]


def lista_ajuda() -> list[tuple[str, str, str]]:
    """[(grupo, tecla bonita, o que faz)], com Super+1…9 iguais juntadas numa linha."""
    juntos: dict[tuple[str, str], list[str]] = {}
    proprios = {normalizar(c): n for c, n in _nomes_proprios().items()}
    for combo, acao in atalhos_ativos().items():
        chave_c, chave_a = re.sub(r"\+\d$", "+#", combo), re.sub(r"--index \d+$", "--index #", acao)
        juntos.setdefault((chave_c, chave_a), []).append(combo)
    linhas = []
    for (cc, ca), combos in juntos.items():
        if "#" in cc and len(combos) > 1:
            nums = sorted(int(c.rsplit("+", 1)[1]) for c in combos)
            tecla = combo_bonito(cc.replace("#", "1")).rsplit("+", 1)[0] + f"+{nums[0]}…{nums[-1]}"
            nome = nome_acao(ca.replace("#", "1")).replace(" 1", " 1…" + str(nums[-1]))
        else:
            tecla, nome = combo_bonito(combos[0]), proprios.get(normalizar(combos[0])) or nome_acao(ca)
        if nome.startswith("spawn "):
            nome = "Abrir " + nome.split()[1]
        grupo = next(g for g, rx in GRUPOS_AJUDA if re.search(rx, ca))
        if combos[0].startswith("XF86"):
            grupo = "Teclas especiais"
        linhas.append((grupo, tecla, nome))
    ordem = [g for g, _ in GRUPOS_AJUDA]
    return [(sl.tr(g), t, sl.tr(n)) for g, t, n in sorted(linhas, key=lambda l: (ordem.index(l[0]), l[2].lower()))]


# ================================================================ captura e gravação (Print)
# Capturas: nativas do Noctalia. Gravação: gpu-screen-recorder (pacote do Terra, escolhido pelo
# usuário em 19/12; o Noctalia 5.8 não grava tela). Parar = SIGINT (o arquivo é finalizado).
AUDIOS_GRAVACAO = {"nenhum": ("sem áudio", []), "sistema": ("áudio do sistema", ["default_output"]),
                   "microfone": ("microfone", ["default_input"]),
                   "ambos": ("sistema + microfone", ["default_output|default_input"])}
_PID_GRAV = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "sidera-gravacao.json"


def tem_gravador() -> bool:
    return gravador_status()[0]


_STATUS_GRAV: tuple[bool, str] | None = None


def gravador_status() -> tuple[bool, str]:
    """(pode gravar, motivo). Sem codificador de vídeo = falta o driver VA-API com H.264/HEVC
    (no Fedora: RPM Fusion → mesa-va-drivers-freeworld na AMD, intel-media-driver na Intel)."""
    global _STATUS_GRAV
    if _STATUS_GRAV is None:
        if shutil.which("gpu-screen-recorder") is None:
            _STATUS_GRAV = (False, "gravador não instalado (sudo dnf install gpu-screen-recorder)")
        else:
            ok, out = run("gpu-screen-recorder", "--info", timeout=10)
            secao = out.split("section=video_codecs", 1)[-1].split("section=", 1)[0].split()
            _STATUS_GRAV = (True, "") if ok and secao else (
                False, "sem codificador de vídeo: falta o driver VA-API com H.264 "
                       "(AMD: mesa-va-drivers-freeworld; Intel: intel-media-driver, do RPM Fusion)")
    return _STATUS_GRAV


def gravacao_atual() -> dict | None:
    """{'pid', 'arquivo', 'inicio'} se há gravação rodando."""
    try:
        d = json.loads(_PID_GRAV.read_text())
        os.kill(d["pid"], 0)
        return d
    except (OSError, ValueError, KeyError):
        _PID_GRAV.unlink(missing_ok=True)
        return None


def gravacao_iniciar(audio: str = "nenhum", regiao: str = "", cursor: bool = True) -> Resultado:
    """regiao = "LxA+X+Y" em pixels lógicos da tela (vazio = a tela inteira)."""
    pode, motivo = gravador_status()
    if not pode:
        return False, motivo
    if gravacao_atual():
        return False, "já há uma gravação em andamento"
    c = captura_conf()
    pasta = Path(os.path.expanduser(c["PASTA"]))
    pasta.mkdir(parents=True, exist_ok=True)
    arq = pasta / time.strftime("Gravação %Y-%m-%d %H-%M-%S.mp4")
    alvo = ["-w", "region", "-region", regiao] if regiao else ["-w", SAIDA if GRAVACAO_ALVO == "screen" else GRAVACAO_ALVO]
    cmd = ["gpu-screen-recorder", *alvo, "-f", c["FPS"], "-q", c["QUALIDADE"], "-cursor", "yes" if cursor else "no",
           "-o", str(arq)]
    for a in AUDIOS_GRAVACAO[audio][1]:
        cmd += ["-a", a]
    log = CACHE / "gravacao.log"
    CACHE.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(cmd, start_new_session=True, stdout=log.open("w"), stderr=subprocess.STDOUT)
    time.sleep(1.0)
    if proc.poll() is not None:
        return False, "o gravador fechou: " + log.read_text()[-300:].strip()
    _PID_GRAV.write_text(json.dumps({"pid": proc.pid, "arquivo": str(arq), "inicio": time.time()}))
    return True, f"Gravando ({AUDIOS_GRAVACAO[audio][0]}). Print de novo para."


def gravacao_parar() -> Resultado:
    d = gravacao_atual()
    if not d:
        return False, "nenhuma gravação em andamento"
    os.kill(d["pid"], 2)                              # SIGINT: o gravador fecha o arquivo direito
    for _ in range(50):
        if not gravacao_atual():
            break
        time.sleep(0.1)
    _PID_GRAV.unlink(missing_ok=True)
    (CACHE / "gravacao-ultima").write_text(d["arquivo"])
    return True, f"Gravação salva: {curto(Path(d['arquivo']))}"


def gravacao_ultima() -> str:
    """Caminho do último vídeo gravado (para o aviso depois de parar)."""
    try:
        return (CACHE / "gravacao-ultima").read_text().strip()
    except OSError:
        return ""


def captura_destino(ext: str) -> Path:
    """Arquivo novo na pasta das capturas (ou no cache, se "Salvar na pasta" estiver desligado)."""
    c = captura_conf()
    pasta = Path(os.path.expanduser(c["PASTA_FOTOS"])) if c["SALVAR"] == "1" else CACHE / "capturas"
    pasta.mkdir(parents=True, exist_ok=True)
    base = time.strftime("Captura %Y-%m-%d %H-%M-%S")
    arq, n = pasta / f"{base}.{ext}", 2
    while arq.exists():
        arq, n = pasta / f"{base} ({n}).{ext}", n + 1
    return arq


def captura_copiar(arq: Path) -> bool:
    tipo = "image/jpeg" if arq.suffix.lower() in (".jpg", ".jpeg") else "image/png"
    try:
        with arq.open("rb") as f:
            return subprocess.run(["wl-copy", "--type", tipo], stdin=f, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


GRAVACAO_ALVO = "screen"                               # tela inteira (KMS); "portal" pergunta qual tela


def avisar(titulo: str, corpo: str = "") -> None:
    abrir("notify-send", "-a", "Sidera", sl.tr(titulo), sl.tr(corpo))


# ================================================================ widgets da área de trabalho (etapa C)
# Tudo nativo do Noctalia (label, sticker, media_player, sysmon) e do Umbriel (eventos, desfoque).
# Sob medida, com o aval do usuário: o vigia que esconde os widgets com janela maximizada e guarda a
# posição em fração da tela (mesmo lugar relativo em qualquer resolução).
WIDGETS = {                                           # chave: (nome, ids no Noctalia)
    "sistema": ("Sistema (CPU e memória)", ["sidera_sistema"]),
    "musica": ("Música", ["sidera_midia"]),
    "frase": ("Frase", ["sidera_citacao", "sidera_autor"]),
    "gif": ("GIF ou imagem", ["sidera_gif"]),
}
WIDGETS_CONF = CFG / "sidera" / "widgets.json"
_MUSICA_TAMANHOS = {
    "compacto": {"layout": "horizontal", "album_art_background": False, "audio_visualizer": False, "_box": (320, 90)},
    "medio": {"layout": "horizontal", "album_art_background": True, "audio_visualizer": False, "_box": (380, 120)},
    "grande": {"layout": "vertical", "album_art_background": True, "audio_visualizer": True, "_box": (280, 320)},
}
_ESTILOS_WIDGET = {"vidro": {"background": True, "background_opacity": 0.45},
                   "solido": {"background": True, "background_opacity": 0.92},
                   "texto": {"background": False, "shadow": True}}
WIDGET_SUPER_D = f"spawn sh -c '{CHAMA}/sidera-widgets superd'"
_SUPERD_ESTADO = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / "sidera-superd"


def widgets_conf() -> dict:
    try:
        d = json.loads(WIDGETS_CONF.read_text())
    except (OSError, json.JSONDecodeError):
        d = {}
    d.setdefault("comportamento", "atras")
    d.setdefault("fracoes", {})
    return d


def _gravar_widgets_conf(d: dict) -> None:
    WIDGETS_CONF.parent.mkdir(parents=True, exist_ok=True)
    WIDGETS_CONF.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n")


def _widgets_tabela() -> dict:
    ok, out = nmsg("config-get", "desktop_widgets")
    try:
        return tomllib.loads(out).get("widget", {}) if ok else {}
    except tomllib.TOMLDecodeError:
        return {}


def _estilo_de(s: dict) -> str:
    if not s.get("background", True):
        return "texto"
    return "vidro" if float(s.get("background_opacity", 0.8)) < 0.7 else "solido"


def _musica_tamanho_de(s: dict) -> str:
    if s.get("layout") == "vertical":
        return "grande"
    return "medio" if s.get("album_art_background") else "compacto"


def widgets_estado() -> dict:
    """{chave: {ligado, estilo, (tamanho)}} lido do Noctalia."""
    tab = _widgets_tabela()
    est = {}
    for chave, (_, ids) in WIDGETS.items():
        w = tab.get(ids[0], {})
        s = w.get("settings", {})
        est[chave] = {"existe": bool(w), "ligado": bool(w.get("enabled", True)) and bool(w),
                      "estilo": _estilo_de(s)}
        if chave == "musica":
            est[chave]["tamanho"] = _musica_tamanho_de(s)
    return est


def _tela_widgets() -> tuple[str, int, int]:
    ok, out = run("umbriel", "outputs", "--json")
    try:
        o = next(x for x in json.loads(out) if x.get("enabled")) if ok else None
    except (json.JSONDecodeError, StopIteration):
        o = None
    if not o:
        return SAIDA, 1920, 1080
    return o["name"], int(o["logical_size"]["width"]), int(o["logical_size"]["height"])


def widgets_salvar_posicoes() -> str:
    """Guarda centro e tamanho de cada widget em fração da tela em que foi posto."""
    d = widgets_conf()
    for wid, w in _widgets_tabela().items():
        W = float(w.get("placement_width") or 0) or _tela_widgets()[1]
        H = float(w.get("placement_height") or 0) or _tela_widgets()[2]
        d["fracoes"][wid] = [round(w.get("cx", 0) / W, 5), round(w.get("cy", 0) / H, 5),
                             round(w.get("box_width", 0) / W, 5), round(w.get("box_height", 0) / H, 5)]
    _gravar_widgets_conf(d)
    return f"posições guardadas em fração da tela ({len(d['fracoes'])} widgets)"


def widgets_reposicionar() -> int:
    """Se a tela tem outro tamanho que a da última arrumação, recoloca cada widget no mesmo lugar
    relativo (fração guardada). Só escreve quando precisa. Devolve quantos mudaram."""
    _, W, H = _tela_widgets()
    fr = widgets_conf()["fracoes"]
    n = 0
    for wid, w in _widgets_tabela().items():
        if wid not in fr or (int(w.get("placement_width", 0)) == W and int(w.get("placement_height", 0)) == H):
            continue
        fx, fy, fw, fh = fr[wid]
        base = f"desktop_widgets.widget.{wid}"
        for chave, v in (("cx", fx * W), ("cy", fy * H), ("box_width", fw * W), ("box_height", fh * H),
                         ("placement_width", float(W)), ("placement_height", float(H))):
            cfg_set(f"{base}.{chave}", round(float(v), 2))
        n += 1
    return n


def widgets_editar() -> Resultado:
    return nmsg("desktop-widgets-edit")


def widgets_concluir_edicao() -> Resultado:
    nmsg("desktop-widgets-exit")
    time.sleep(0.4)
    return True, widgets_salvar_posicoes()


def _algo_maximizado() -> bool:
    ok, out = run("umbriel", "outputs", "--json")
    ok2, jan = run("umbriel", "windows", "--json")
    try:
        ativas = {o["name"]: o.get("active_workspace") for o in json.loads(out)} if ok else {}
        jans = json.loads(jan) if ok2 else []
    except json.JSONDecodeError:
        return False
    return any((j.get("maximized") or j.get("maximized_to_edges") or j.get("fullscreen"))
               and not j.get("minimized") and j.get("visible", True) and not j.get("scratchpad")
               and ativas.get(j.get("output")) == j.get("workspace") for j in jans)


def widgets_aplicar_comportamento(modo: str | None = None) -> None:
    """Mostra/esconde agora (só em memória; não muda o que está salvo no Noctalia)."""
    modo = modo or widgets_conf()["comportamento"]
    if modo == "atras":
        nmsg("desktop-widgets-show")
    elif modo == "superd":
        nmsg("desktop-widgets-show" if _SUPERD_ESTADO.exists() else "desktop-widgets-hide")
    else:
        nmsg("desktop-widgets-hide" if _algo_maximizado() else "desktop-widgets-show")


def widgets_superd() -> None:
    """Super+D no modo "só no Super+D": mostra a área de trabalho e os widgets juntos (e volta)."""
    run("umbriel", "msg", "workspace-toggle-show-desktop")
    if _SUPERD_ESTADO.exists():
        _SUPERD_ESTADO.unlink()
    else:
        _SUPERD_ESTADO.touch()
    widgets_aplicar_comportamento()


def widgets_vigia() -> None:
    """Processo do autostart: arruma as posições, aplica o comportamento e segue os eventos do
    Umbriel (janelas, áreas, telas e o editor de widgets) até a sessão acabar."""
    try:
        widgets_reposicionar()
        if not widgets_conf()["fracoes"]:
            widgets_salvar_posicoes()
    except Exception:
        pass
    _SUPERD_ESTADO.unlink(missing_ok=True)
    widgets_aplicar_comportamento()
    editor = False
    p = subprocess.Popen(["umbriel", "subscribe", "windows,workspaces,outputs,layers"],
                         stdout=subprocess.PIPE, text=True)
    ultimo = None
    for linha in p.stdout:
        try:
            ev = json.loads(linha)
        except json.JSONDecodeError:
            continue
        tipo = ev.get("event", "")
        if tipo == "layers":
            aberto = "noctalia-desktop-widgets-editor" in linha
            if editor and not aberto:
                widgets_salvar_posicoes()           # saiu do modo edição pelo próprio Noctalia
            editor = aberto
            continue
        if tipo == "outputs":
            widgets_reposicionar()
        modo = widgets_conf()["comportamento"]
        if modo == "maximizada" and not editor:
            agora = _algo_maximizado()
            if agora != ultimo:
                nmsg("desktop-widgets-hide" if agora else "desktop-widgets-show")
                ultimo = agora


def widgets_aplicar(novos: dict) -> Resultado:
    """App/TUI: liga/desliga, estilo, tamanho da música e comportamento. Um commit."""
    est = widgets_estado()
    feito = []
    for chave, (nome, ids) in WIDGETS.items():
        e = est[chave]
        lig = novos.get(f"w_{chave}")
        if lig is not None and bool(lig) != e["ligado"]:
            if not e["existe"]:
                return False, f"{nome}: o widget não existe nesta instalação (rode o instalar.sh)"
            for wid in ids:
                ok, out = cfg_set(f"desktop_widgets.widget.{wid}.enabled", bool(lig))
                if not ok:
                    return False, f"erro no Noctalia: {out}"
            feito.append(f"{nome.split(' (')[0].lower()} {'ligado' if lig else 'desligado'}")
        est_novo = novos.get(f"estilo_{chave}")
        if est_novo and est_novo != e["estilo"] and e["existe"]:
            if est_novo not in _ESTILOS_WIDGET:
                return False, "estilo desconhecido"
            for wid in ids[:1]:                     # na Frase, só a caixa da citação (a assinatura fica)
                for k, v in _ESTILOS_WIDGET[est_novo].items():
                    cfg_set(f"desktop_widgets.widget.{wid}.settings.{k}", v)
            feito.append(f"{nome.split(' (')[0].lower()}: {dict(ESTILO_WIDGET_OPCOES)[est_novo].lower()}")
    tam = novos.get("musica_tamanho")
    if tam and tam != est["musica"].get("tamanho"):
        if tam not in _MUSICA_TAMANHOS:
            return False, "tamanho desconhecido"
        base = "desktop_widgets.widget.sidera_midia"
        w = _widgets_tabela().get("sidera_midia", {})
        topo = max(56.0, float(w.get("cy", 150)) - float(w.get("box_height", 90)) / 2)   # mantém a borda de cima
        for k, v in _MUSICA_TAMANHOS[tam].items():
            if k == "_box":
                cfg_set(f"{base}.box_width", float(v[0]))
                cfg_set(f"{base}.box_height", float(v[1]))
                cfg_set(f"{base}.cy", round(topo + v[1] / 2, 2))
            else:
                cfg_set(f"{base}.settings.{k}", v)
        feito.append(f"música {dict(MUSICA_TAMANHO_OPCOES)[tam].split(',')[0].lower()}")
    modo = novos.get("comportamento")
    d = widgets_conf()
    if modo and modo != d["comportamento"]:
        if modo not in dict(COMPORTAMENTO_OPCOES):
            return False, "comportamento desconhecido"
        # Super+D acompanha: no modo "só no Super+D" ele mostra área + widgets
        combo = _combo_da_acao([o for o, _ in SUPER_D_OPCOES] + [WIDGET_SUPER_D])
        if combo:
            alvo = WIDGET_SUPER_D if modo == "superd" else (
                "workspace-toggle-show-desktop" if _kb_acao(combo) == WIDGET_SUPER_D else None)
            if alvo:
                txt, n = _trocar_acao_kb(UMBRIEL_SIDERA.read_text(), combo, alvo)
                ok, out = _gravar_umbriel(txt, {f'"{combo}"'})
                if not ok:
                    return False, out
        d["comportamento"] = modo
        _gravar_widgets_conf(d)
        _SUPERD_ESTADO.unlink(missing_ok=True)
        widgets_aplicar_comportamento(modo)
        feito.append(f"comportamento: {dict(COMPORTAMENTO_OPCOES)[modo].lower()}")
    if not feito:
        return True, "nada mudou"
    if tam or not WIDGETS_CONF.exists():
        widgets_salvar_posicoes()
    return True, commit("Widgets: " + ", ".join(feito))


if __name__ == "__main__" and len(sys.argv) == 2 and sys.argv[1] == "widgets-vigia":
    widgets_vigia()


# ================================================================ terminal e shell (etapa D/G)
SHELL_CONF = CFG / "sidera" / "shell.conf"
SHELL_PADRAO = {"SIDERA_FF_ABRIR": "1", "SIDERA_FF_CTRL_L": "1", "SIDERA_PROMPT": "sidera"}
STARSHIP_PRESET = CFG / "sidera" / "starship-preset.toml"


def shell_conf() -> dict:
    d = dict(SHELL_PADRAO)
    try:
        for linha in SHELL_CONF.read_text().splitlines():
            k, _, v = linha.partition("=")
            if k.strip() in d:
                d[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return d


def _gravar_shell_conf(d: dict) -> None:
    SHELL_CONF.parent.mkdir(parents=True, exist_ok=True)
    SHELL_CONF.write_text("# Sidera — shell (app Sidera → Terminal e shell). Lido pelo ~/.zshrc.\n"
                          + "".join(f"{k}={d[k]}\n" for k in SHELL_PADRAO))


VESPER_FETCH = Path.home() / ".local/bin/vesper-fetch"
VESPER_FETCH_CONF = CFG / "sidera" / "vesper-fetch.json"


def _vesper_fetch_ler() -> dict:
    try:
        d = json.loads(VESPER_FETCH_CONF.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def vesper_fetch_conf() -> dict:
    """inicio e ctrl_l: vesper, original ou nada. continua: a animação não para; senão, para em parar_depois."""
    d, validos = _vesper_fetch_ler(), dict(VESPER_ONDE)
    num = lambda k, falta: int(d[k]) if isinstance(d.get(k), (int, float)) and d[k] > 0 else falta
    seg = num("segundos_imagem" if d.get("estilo", "imagem") == "imagem" else "segundos", 0)
    return {**{k: d[k] if d.get(k) in validos else "original" for k in ("inicio", "ctrl_l")},
            "continua": not seg, "parar_depois": seg or num("parar_depois", 60)}


def vesper_fetch_definir(mudancas: dict) -> Resultado:
    if not VESPER_FETCH.is_file():
        if all(v in ("original", True) or k == "parar_depois" for k, v in mudancas.items()):
            return True, "ok"                          # sem a Vésper já é assim (ex.: perfil de outro PC)
        return False, "o vesper-fetch não está instalado: python3 vesper-fetch.pyz --instalar"
    try:
        ligado = "_vf_conf()" in (Path(os.environ.get("ZDOTDIR") or Path.home()) / ".zshrc").read_text()
    except OSError:
        ligado = False
    nomes = {"inicio": "--inicio", "ctrl_l": "--ctrl-l"}
    onde = [x for k, v in mudancas.items() if k in nomes for x in (nomes[k], v)]
    if onde and not ligado:                            # primeira vez: o próprio comando põe os blocos no shell
        ok, out = run(str(VESPER_FETCH), *onde)
        if not ok:
            return False, f"o vesper-fetch recusou (versão antiga?): {out[-200:]}"
    novo = {**vesper_fetch_conf(), **mudancas}         # os blocos do shell leem este arquivo na hora
    seg = 0 if novo.pop("continua") else novo["parar_depois"]
    tmp = VESPER_FETCH_CONF.with_suffix(".tmp")
    tmp.parent.mkdir(parents=True, exist_ok=True)
    tmp.write_text(json.dumps({**_vesper_fetch_ler(), **novo, "segundos": seg, "segundos_imagem": seg}, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(VESPER_FETCH_CONF)
    return True, "ok"


def prompt_atual() -> str:
    return shell_conf()["SIDERA_PROMPT"]


def prompt_aplicar(nome: str) -> Resultado:
    """"sidera" = o starship.toml do Sidera (EDU BLUE); outro = preset oficial do starship, num
    arquivo à parte (o starship.toml original nunca é sobrescrito)."""
    if nome not in dict(PROMPT_OPCOES):
        return False, "prompt desconhecido"
    if nome != "sidera":
        if shutil.which("starship") is None:
            return False, "starship não instalado"
        STARSHIP_PRESET.parent.mkdir(parents=True, exist_ok=True)
        ok, out = run("starship", "preset", nome, "--force", "-o", str(STARSHIP_PRESET))
        if not ok:
            return False, f"starship recusou o preset: {out}"
    d = shell_conf()
    d["SIDERA_PROMPT"] = nome
    _gravar_shell_conf(d)
    return True, "ok"


# ================================================================ launcher: modos e ordem
LAUNCHER_CONF = CFG / "sidera" / "launcher.conf"
LAUNCHER_MODOS = {"drun": "Apps", "filebrowser": "Arquivos", "clip": "Área de transferência", "musica": "Música"}


def launcher_modos() -> list[tuple[str, bool]]:
    """[(modo, ligado)] na ordem do launcher; os desligados vão no fim."""
    try:
        txt = LAUNCHER_CONF.read_text()
        m = re.search(r'^MODOS="?([\w,]*)"?', txt, re.M)
        ativos = [x for x in (m.group(1).split(",") if m else []) if x in LAUNCHER_MODOS]
    except OSError:
        ativos = []
    ativos = ativos or list(LAUNCHER_MODOS)
    return [(x, True) for x in ativos] + [(x, False) for x in LAUNCHER_MODOS if x not in ativos]


def launcher_definir_modos(lista: list[tuple[str, bool]]) -> Resultado:
    ativos = [m for m, lig in lista if lig and m in LAUNCHER_MODOS]
    if not ativos:
        return False, "deixe pelo menos um modo ligado"
    LAUNCHER_CONF.parent.mkdir(parents=True, exist_ok=True)
    LAUNCHER_CONF.write_text("# Sidera — modos do launcher, na ordem (app Sidera → Launcher).\n"
                             f'MODOS="{",".join(ativos)}"\n')
    return True, commit("Launcher: modos " + " → ".join(LAUNCHER_MODOS[m] for m in ativos))


# ================================================================ barra: widgets e ordem
LADOS_BARRA = [("start", "Esquerda"), ("center", "Centro"), ("end", "Direita")]


def _lista_toml(txt: str) -> list[str]:
    try:
        return list(tomllib.loads(f"v = {txt}")["v"])
    except tomllib.TOMLDecodeError:
        return []


def barra_widgets() -> dict[str, list[str]]:
    """Itens de cada lado. Se o Noctalia não responder (PC lento), lê dos arquivos: quem chama grava
    a lista de volta, e uma lista vazia por falha de leitura apagaria a barra."""
    lados = {}
    for lado, _ in LADOS_BARRA:
        ok, out = nmsg("config-get", f"bar.default.{lado}")
        lados[lado] = _lista_toml(out) if ok and out.lstrip().startswith("[") else _barra_dos_arquivos(lado)
    return lados


def _barra_dos_arquivos(lado: str) -> list[str]:
    home = Path.home()
    estado = Path(os.environ.get("XDG_STATE_HOME") or home / ".local/state") / "noctalia/settings.toml"
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "noctalia"
    for arq in [estado, *sorted(config.glob("*.toml"), reverse=True)]:   # a interface vence; depois, o último arquivo
        try:
            v = tomllib.loads(arq.read_text(encoding="utf-8"))["bar"]["default"][lado]
        except (OSError, KeyError, TypeError, tomllib.TOMLDecodeError):
            continue
        return [str(w) for w in v]
    return []


def barra_disponiveis() -> list[str]:
    ok, out = nmsg("config-get", "widget")
    try:
        nomes = list(tomllib.loads(out)) if ok else []
    except tomllib.TOMLDecodeError:
        nomes = []
    usados = {w for l in barra_widgets().values() for w in l}
    return [n for n in sorted(set(nomes) | {"tray", "notifications", "session", "group:status"}) if n not in usados]


def barra_nome(w: str) -> str:
    return {"launcher": "Launcher ✦", "workspaces": "Áreas de trabalho", "media": "Música tocando", "clock": "Relógio",
            "tray": "Bandeja", "keyboard_layout": "Layout do teclado", "group:status": "Wi-Fi, volume e bateria",
            "notifications": "Notificações", "session": "Sessão (desligar)", "sidera_rapido": "Sidera (ações rápidas)", "sidera_atualizacoes": "Atualizações",
            "active_window": "Janela ativa", "cpu": "CPU", "date": "Data", "input_volume": "Microfone",
            "lock_keys": "Caps/Num Lock"}.get(w, w.replace("_", " "))


def barra_definir(lados: dict[str, list[str]], resumo: str) -> Resultado:
    for lado, _ in LADOS_BARRA:
        ok, out = cfg_set_literal(f"bar.default.{lado}", "[" + ", ".join(json.dumps(w) for w in lados.get(lado, [])) + "]")
        if not ok:
            return False, f"erro no Noctalia: {out}"
    return True, commit(f"Barra: {resumo}")


def cfg_set_literal(path: str, literal: str) -> Resultado:
    return nmsg("config-set", path, literal)


def barra_mover(w: str, acao: str) -> Resultado:
    """acao: cima|baixo (ordem no lado), esq|dir (muda de lado), tirar, ou start|center|end (adicionar)."""
    lados = barra_widgets()
    lado = next((l for l, ws in lados.items() if w in ws), None)
    nomes = [l for l, _ in LADOS_BARRA]
    if acao in nomes:
        lados[acao].append(w)
        return barra_definir(lados, f"{barra_nome(w)} adicionado")
    if lado is None:
        return False, "widget não está na barra"
    ws = lados[lado]
    i = ws.index(w)
    if acao in ("cima", "baixo"):
        j = i - 1 if acao == "cima" else i + 1
        if not 0 <= j < len(ws):
            return True, "já está na ponta"
        ws[i], ws[j] = ws[j], ws[i]
    elif acao in ("esq", "dir"):
        k = nomes.index(lado) + (-1 if acao == "esq" else 1)
        if not 0 <= k < len(nomes):
            return True, "já está na ponta"
        ws.pop(i)
        lados[nomes[k]].append(w) if acao == "esq" else lados[nomes[k]].insert(0, w)
    elif acao == "tirar":
        ws.pop(i)
    return barra_definir(lados, f"{barra_nome(w)} ({acao})")


# ================================================================ botão Sidera na barra (ações rápidas)
BOTAO_BARRA = "sidera_rapido"


def botao_barra_garantir() -> Resultado:
    """Cria o custom_button do Sidera (nativo do Noctalia) e põe antes da bandeja, se faltar."""
    ok, out = nmsg("config-get", f"widget.{BOTAO_BARRA}")
    if not ok or not out.strip():
        for chave, lit in (("type", '"custom_button"'), ("glyph", '"adjustments-horizontal"'),
                           ("tooltip", '"Sidera: ações rápidas (clique direito: app)"'),
                           ("actions.left", json.dumps(f"exec sh -c '{CHAMA}/sidera-rapido'")),
                           ("actions.right", json.dumps(f"exec sh -c '{CHAMA}/sidera-app'"))):
            ok, out = cfg_set_literal(f"widget.{BOTAO_BARRA}.{chave}", lit)
            if not ok:
                return False, out
    lados = barra_widgets()
    if not any(BOTAO_BARRA in ws for ws in lados.values()):
        fim = lados["end"]
        fim.insert(fim.index("tray") if "tray" in fim else 0, BOTAO_BARRA)
        return barra_definir(lados, "botão do Sidera (ações rápidas)")
    return True, "o botão já está na barra"


# ================================================================ sobre e diagnóstico
def versoes() -> list[tuple[str, str]]:
    def v(*cmd):
        ok, out = run(*cmd, timeout=10)
        return (out.splitlines() or ["?"])[0].strip() if ok else "não instalado"
    import platform
    return [("Noctalia", v("noctalia", "--version")), ("Umbriel", v("umbriel", "--version")),
            ("rofi", v("rofi", "-version")), ("Kitty", v("kitty", "--version")),
            ("Python", platform.python_version()), ("Sistema", _os_nome()), ("Kernel", platform.release()),
            ("Notebook", modelo_notebook() or "desconhecido"),
            *([("Sidera (pacote)", PACOTE.read_text().strip())] if PACOTE.exists() else []),
            ("Sidera (repo)", run("git", "-C", str(REPO), "log", "-1", "--format=%h %cs %s")[1][:70])]


def _os_nome() -> str:
    try:
        return next(l.split("=", 1)[1].strip('"') for l in Path("/etc/os-release").read_text().splitlines()
                    if l.startswith("PRETTY_NAME="))
    except (OSError, StopIteration):
        return "?"


def validar_tudo() -> list[tuple[str, bool, str]]:
    r = []
    ok, out = run("umbriel", "config", "validate")
    r.append(("Umbriel", ok, out.splitlines()[-1] if out else ""))
    ok, out = run("noctalia", "config", "validate")
    r.append(("Noctalia", ok, out.splitlines()[-1] if out else ""))
    ok, out = run("rofi", "-theme", str(ROFI_RASI), "-dump-theme")
    r.append(("rofi (tema)", ok, "tema ok" if ok else out[:120]))
    ok, out = run("zsh", "-n", str(HOME / ".zshrc"))
    r.append(("zsh (~/.zshrc)", ok, "sintaxe ok" if ok else out[:120]))
    return r


def logs(linhas: int = 80) -> str:
    ok, out = run("journalctl", "--user", "-b", "--no-pager", "-n", str(linhas), "-o", "short-iso",
                  "--grep", "noctalia|umbriel|sidera", timeout=15)
    return out if ok and out.strip() else "sem registros desta sessão no journal do usuário"


def exportar_relatorio() -> Resultado:
    """Relatório para diagnóstico, sem dados pessoais (caminhos com ~, sem nomes de usuário)."""
    linhas = ["# Sidera — relatório de diagnóstico", f"gerado em {time.strftime('%Y-%m-%d %H:%M')}", ""]
    linhas += [f"{k}: {v}" for k, v in versoes()] + ["", "## Validação"]
    linhas += [f"{'ok ' if ok else 'ERRO'} {n}: {m}" for n, ok, m in validar_tudo()]
    linhas += ["", "## Últimos commits do Sidera", run("git", "-C", str(REPO), "log", "-8", "--format=%h %cs %s")[1],
               "", "## Log (journal do usuário)", logs(60)]
    txt = "\n".join(linhas).replace(str(HOME), "~").replace(os.environ.get("USER", "\0"), "<usuário>")
    destino = DOCUMENTOS / f"sidera-relatorio-{time.strftime('%Y%m%d-%H%M')}.txt"
    destino.write_text(txt + "\n")
    return True, f"relatório salvo em {curto(destino)}"


# ================================================================ Central de controle: abas e atalhos
def _lista_toml(s: str) -> list[str]:
    """Strings de uma lista TOML devolvida pelo `config-get` ([ 'a', "b" ])."""
    return [a or b for a, b in re.findall(r"'([^']*)'|\"([^\"]*)\"", s or "")]


def central_abas_ocultas() -> list[str]:
    ok, out = nmsg("config-get", "control_center.hidden_tabs")
    return _lista_toml(out) if ok else []


def central_definir_abas(ocultas: list[str]) -> Resultado:
    conhecidas = dict(CENTRAL_ABAS)
    if any(a not in conhecidas for a in ocultas):
        return False, "aba desconhecida"
    if len(ocultas) >= len(CENTRAL_ABAS):
        return False, "deixe pelo menos uma aba além da Início"
    lit = "[" + ", ".join(json.dumps(a) for a in ocultas) + "]"
    ok, out = cfg_set_literal("control_center.hidden_tabs", lit)
    return (ok, out if not ok else "ok")


def central_atalhos() -> list[str]:
    ok, out = nmsg("config-get", "control_center.shortcuts")
    return re.findall(r"type\s*=\s*['\"]([^'\"]+)", out) if ok else []


def central_definir_atalhos(tipos: list[str]) -> Resultado:
    conhecidos = {v for v, _ in CENTRAL_ATALHOS_OPCOES if v}
    if any(x not in conhecidos for x in tipos):
        return False, "atalho desconhecido"
    if len(tipos) > CENTRAL_ATALHOS_MAX:
        return False, f"no máximo {CENTRAL_ATALHOS_MAX} atalhos"
    lit = "[" + ", ".join(f"{{ type = {json.dumps(x)} }}" for x in tipos) + "]"
    ok, out = cfg_set_literal("control_center.shortcuts", lit)
    return (ok, out if not ok else "ok")


# ================================================================ miniaturas (Luciole)
# Luciole: ~/.config/luciole/settings.toml é a camada da janela de Configurações dele (vence o
# config.toml). Miniaturas: geradores próprios (FFmpeg para vídeo, Poppler para PDF, Glycin
# para imagens) e, se falharem, os .thumbnailer instalados (bubblewrap). Cache = padrão
# freedesktop em ~/.cache/thumbnails (normal, large, x-large, xx-large e fail).
LUCIOLE_CONF = CFG / "luciole" / "settings.toml"
CACHE_MINIATURAS = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "thumbnails"
PASTAS_THUMBNAILERS = [Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "thumbnailers",
                       Path("/usr/local/share/thumbnailers"), Path("/usr/share/thumbnailers")]


def luciole_conf() -> dict:
    try:
        return tomllib.loads(LUCIOLE_CONF.read_text()).get("browser", {})
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def luciole_definir(valores: dict) -> Resultado:
    """Grava chaves de [browser] no settings.toml do Luciole (linha a linha) e valida."""
    try:
        txt = LUCIOLE_CONF.read_text()
    except OSError:
        txt = "schema_version = 1\n\n[browser]\n"
    novo = txt
    for chave, v in valores.items():
        novo = _toml_definir(novo, "browser", chave, literal_toml(type(LUCIOLE_PADROES[chave])(v)))
    if shutil.which("luciole"):
        tmp = Path(tempfile.mkstemp(suffix=".toml")[1])
        try:
            tmp.write_text("\n".join(l for l in novo.splitlines() if not l.startswith("schema_version")) + "\n")
            ok, out = run("luciole", "config", "validate", str(tmp))
        finally:
            tmp.unlink(missing_ok=True)
        if not ok:
            return False, f"o Luciole recusou: {out.strip()[:200]}"
    LUCIOLE_CONF.parent.mkdir(parents=True, exist_ok=True)
    LUCIOLE_CONF.write_text(novo if novo.endswith("\n") else novo + "\n")
    return True, "ok"


def modelos_cor() -> list[str]:
    """Programas que o Noctalia pinta com a paleta (Configurações → Templates)."""
    ids = _lido("noctalia", _noctalia_tudo).get("theme", {}).get("templates", {}).get("builtin_ids")
    return list(ids) if isinstance(ids, list) else []


# ---------------------------------------------------------------- Sidera Galeria
GALERIA_CONF = CFG / "sidera" / "galeria.json"
GALERIA_PADROES = {"subpastas": True, "mudo": False, "segundos": 4, "lado": 170, "zoom": "real", "foto": "igual", "video": "mp4",
                   "audio": "igual", "qualidade": "boa"}
GALERIA_SCRIPT = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "luciole" / "scripts" / "Editar na Galeria"


def galeria_conf() -> dict:
    try:
        d = json.loads(GALERIA_CONF.read_text())
    except (OSError, ValueError):
        d = {}
    return {k: d[k] if type(d.get(k)) is type(v) else v for k, v in GALERIA_PADROES.items()}


def galeria_definir(valores: dict) -> None:
    """Troca só essas chaves: o resto (pasta, volume, aba) é da própria Galeria."""
    try:
        d = json.loads(GALERIA_CONF.read_text())
    except (OSError, ValueError):
        d = {}
    d.update(valores)
    GALERIA_CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = GALERIA_CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    tmp.replace(GALERIA_CONF)


def galeria_menu(ligar: bool) -> Resultado:
    """Item no submenu Scripts do Luciole (o lugar nativo para ações próprias)."""
    marca = "# sidera: galeria"
    if GALERIA_SCRIPT.exists() and marca not in GALERIA_SCRIPT.read_text(errors="replace"):
        return False, f"já existe outro script em {curto(GALERIA_SCRIPT)}; não mexi nele"
    if not ligar:
        GALERIA_SCRIPT.unlink(missing_ok=True)
        return True, ""
    GALERIA_SCRIPT.parent.mkdir(parents=True, exist_ok=True)
    GALERIA_SCRIPT.write_text(f'#!/bin/sh\n{marca} (app Sidera → Arquivos)\n[ -n "$1" ] || exit 0\n'
                              f'exec "{CHAMA}/sidera-galeria" --editar "$1"\n')
    GALERIA_SCRIPT.chmod(0o755)
    return True, ""


# ---------------------------------------------------------------- aplicativos padrão
PADROES_APPS = [  # (id, rótulo, tipos; o primeiro diz qual é o atual)
    ("web", "Navegador", "x-scheme-handler/https x-scheme-handler/http text/html"),
    ("pastas", "Pastas", "inode/directory"),
    ("fotos", "Fotos", "image/jpeg image/png image/webp image/gif image/bmp image/tiff image/avif image/heif image/heic image/jxl image/svg+xml"),
    ("videos", "Vídeos", "video/mp4 video/x-matroska video/webm video/quicktime video/x-msvideo video/mpeg video/ogg video/3gpp"),
    ("musicas", "Músicas", "audio/mpeg audio/mp4 audio/flac audio/ogg audio/x-opus+ogg audio/x-vorbis+ogg audio/aac audio/x-wav audio/vnd.wave"),
    ("pdf", "PDF", "application/pdf"),
    ("texto", "Texto", "text/plain text/markdown application/json application/x-shellscript"),
    ("zip", "Compactados", "application/zip application/x-7z-compressed application/vnd.rar application/x-tar application/gzip"),
    ("email", "E-mail", "x-scheme-handler/mailto"),
]


def _apps_por_tipo() -> dict[str, tuple[str, set[str]]]:
    """{id do .desktop: (nome, tipos que ele abre)}; o do usuário vence o do sistema."""
    import configparser
    lang = (os.environ.get("LANG") or "pt_BR").split(".")[0]
    achados: dict[str, tuple[str, set[str]] | None] = {}
    for pasta, _origem in reversed(APP_DIRS):
        for f in sorted(pasta.glob("*.desktop")) if pasta.is_dir() else []:
            if f.name in achados:
                continue
            cp = configparser.ConfigParser(interpolation=None, strict=False)
            cp.optionxform = str
            try:
                cp.read(f, encoding="utf-8")
                e = cp["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            tipos = {m for m in e.get("MimeType", "").split(";") if m}
            nome = e.get(f"Name[{lang}]") or e.get(f"Name[{lang[:2]}]") or e.get("Name", f.stem)
            achados[f.name] = (nome, tipos) if tipos and e.get("Hidden", "").lower() != "true" else None
    return {k: v for k, v in achados.items() if v}


def padroes_apps() -> list[dict]:
    """Uma linha por categoria: o app atual e os instalados que servem: [{id, nome, atual, opcoes}]."""
    from concurrent.futures import ThreadPoolExecutor
    apps, r = _apps_por_tipo(), []
    with ThreadPoolExecutor(5) as ex:                  # cada consulta leva ~80 ms
        atuais = list(ex.map(lambda c: run("xdg-mime", "query", "default", c[2].split()[0])[1].strip(), PADROES_APPS))
    for (ident, nome, tipos), atual in zip(PADROES_APPS, atuais):
        lista = tipos.split()
        ops = sorted(((a, n) for a, (n, ts) in apps.items() if lista[0] in ts), key=lambda x: x[1].lower())
        if atual and atual not in dict(ops):
            ops.insert(0, (atual, apps[atual][0] if atual in apps else atual.removesuffix(".desktop")))
        r.append({"id": ident, "nome": nome, "atual": atual, "opcoes": ops})
    return r


def padrao_app_definir(ident: str, app: str) -> Resultado:
    """Torna `app` o padrão da categoria, só nos tipos que ele diz abrir."""
    nome, tipos = next(((n, t.split()) for i, n, t in PADROES_APPS if i == ident), ("", []))
    apps = _apps_por_tipo()
    if app not in apps:
        return False, "aplicativo não encontrado"
    meus = [m for m in tipos if m in apps[app][1]]
    if not meus:
        return False, f"{apps[app][0]} não abre {nome.lower()}"
    ok, out = run("xdg-mime", "default", app, *meus)
    return feito(ok, f"Aplicativo padrão de {nome.lower()}: {apps[app][0]}", out)


NAVEGADORES = (("app.zen_browser.zen.desktop", "Zen"), ("org.mozilla.firefox.desktop", "Firefox"), ("firefox.desktop", "Firefox"))


def navegador_padrao() -> tuple[str, list[tuple[str, str]]]:
    """(o .desktop em uso, [(.desktop, nome)] entre Zen e Firefox instalados, mais o atual se for outro)."""
    atual, apps = run("xdg-mime", "query", "default", "x-scheme-handler/https")[1].strip(), _apps_por_tipo()
    ops = [(a, n) for a, n in NAVEGADORES if a in apps]
    if atual and atual not in dict(ops):
        ops.insert(0, (atual, apps[atual][0] if atual in apps else atual.removesuffix(".desktop")))
    return atual, ops


# ---------------------------------------------------------------- regras de janela com controle (sidera.toml)
REGRAS = {
    "pip": ('match.title = "^[Pp]icture[- ][Ii]n[- ][Pp]icture$"', "# Vídeo destacado (Picture-in-Picture)",
            {"default_floating": "true", "default_pinned": "true", "default_focused": "false",
             "default_floating_size": "{ width = 0.28, height = 0.28 }",
             "default_position": '{ x = 20, y = 20, anchor = "bottom_right" }'}),
    "cast": ("match.is_cast_target = true", "# Janela sendo compartilhada ou gravada: moldura que só você vê",
             {"border_color_focused": '"#FF5C7AFF"', "border_color_unfocused": '"#FF5C7AFF"'}),
}


def _regra_bloco(linhas: list[str], nome: str) -> tuple[int, int] | None:
    """Da linha do `match` até o fim do bloco."""
    i = next((n for n, l in enumerate(linhas) if l.strip() == REGRAS[nome][0]), None)
    if i is None:
        return None
    return i, next((n for n in range(i, len(linhas)) if not linhas[n].strip() or linhas[n].startswith("[")), len(linhas))


def regra_valor(alvo: str):
    nome, campo = alvo.split(".")
    linhas = UMBRIEL_SIDERA.read_text().split("\n")
    b = _regra_bloco(linhas, nome)
    d = dict(re.findall(r"^(\w+)\s*=\s*(.+?)\s*$", "\n".join(linhas[b[0]:b[1]]), re.M)) if b else {}
    if campo == "cor":
        return d.get("border_color_focused", "").strip('"')
    if campo == "canto":
        m = re.search(r'anchor\s*=\s*"(\w+)"', d.get("default_position", ""))
        return m.group(1) if m else "bottom_right"
    if campo == "tamanho":
        m = re.search(r"width\s*=\s*([\d.]+)", d.get("default_floating_size", ""))
        return float(m.group(1)) if m else 0.28
    return d.get({"areas": "default_pinned", "foco": "default_focused"}[campo]) == "true"


def regra_trocar(txt: str, alvo: str, v) -> tuple[str, frozenset[str]]:
    """Novo texto e as linhas que entraram ou saíram (para o _gravar_umbriel conferir)."""
    nome, campo = alvo.split(".")
    match, titulo, padrao = REGRAS[nome]
    novas = {"cor": {k: json.dumps(v) if v else None for k in ("border_color_focused", "border_color_unfocused")},
             "canto": {"default_position": f'{{ x = 20, y = 20, anchor = "{v}" }}'},
             "tamanho": {"default_floating_size": f"{{ width = {v:g}, height = {v:g} }}"} if campo == "tamanho" else {},
             "areas": {"default_pinned": literal_toml(bool(v))}, "foco": {"default_focused": literal_toml(bool(v))}}[campo]
    mexidas: set[str] = set()
    linhas = txt.split("\n")
    if _regra_bloco(linhas, nome) is None:              # instalação antiga: cria a regra
        bloco = ["", titulo, "[[window_rule]]", match, *(f"{k} = {x}" for k, x in padrao.items()), ""]
        linhas = txt.rstrip("\n").split("\n") + bloco
        mexidas |= set(bloco)
    i, j = _regra_bloco(linhas, nome)
    for chave, lit in novas.items():                    # None = linha comentada: a regra fica sem efeito
        nova = f"{chave} = {lit}" if lit is not None else f"# {chave} = (sem moldura)"
        n = next((n for n in range(i, j) if re.match(rf"^#?\s*{chave}\s*=", linhas[n])), None)
        if n is None:
            linhas.insert(j, nova)
            j += 1
        else:
            mexidas.add(linhas[n])
            linhas[n] = nova
        mexidas.add(nova)
    return "\n".join(linhas), frozenset(mexidas)


def miniaturas_geradores() -> list[dict]:
    """Os .thumbnailer instalados: nome, programa, se o programa existe e quantos tipos cobre."""
    vistos, lista = set(), []
    for pasta in PASTAS_THUMBNAILERS:
        for f in sorted(pasta.glob("*.thumbnailer")) if pasta.is_dir() else []:
            if f.name in vistos:
                continue
            vistos.add(f.name)
            campos = dict(re.findall(r"^(\w+)=(.*)$", f.read_text(errors="replace"), re.M))
            prog = (campos.get("TryExec") or campos.get("Exec", "").split(" ")[0]).strip()
            tipos = [m for m in campos.get("MimeType", "").split(";") if m]
            lista.append({"nome": f.stem, "programa": prog, "existe": bool(prog and shutil.which(prog)),
                          "tipos": tipos})
    return lista


def _decodificadores() -> str:
    return _lido("decodificadores", lambda: run("ffmpeg", "-hide_banner", "-decoders", timeout=10)[1])


def _decodifica(codec: str) -> bool:
    out = _decodificadores()
    return re.search(rf"^\s*V\S*\s+{codec}\s", out, re.M) is not None


def miniaturas_status() -> dict:
    """Diagnóstico: política, geradores, decodificadores de vídeo, cache e falhas."""
    ok, out = run("rpm", "-q", "ffmpeg", "ffmpeg-free", timeout=10)
    pacote = next((l.rsplit("-", 2)[0] for l in out.splitlines() if "não" not in l and "not" not in l), "")
    cache = {}
    for sub in ("normal", "large", "x-large", "xx-large", "fail"):
        d = CACHE_MINIATURAS / sub
        cache[sub] = sum(1 for x in d.rglob("*") if x.is_file()) if d.is_dir() else 0
    return {"politica": luciole_conf().get("thumbnail_policy", LUCIOLE_PADROES["thumbnail_policy"]),
            "geradores": miniaturas_geradores(), "ffmpeg": pacote,
            "h264": _decodifica("h264"), "hevc": _decodifica("hevc"),
            "pdf": bool(shutil.which("papers-thumbnailer") or shutil.which("evince-thumbnailer")
                        or shutil.which("pdftoppm")),
            "cache": cache}


def miniaturas_resumo(s: dict | None = None) -> str:
    s = s or miniaturas_status()
    sim = lambda b: "sim" if b else "NÃO"
    rotulo = dict(MINIATURAS_OPCOES).get(s["politica"], s["politica"])
    geradores = ", ".join(g["nome"] + ("" if g["existe"] else " (sem programa)") for g in s["geradores"]) or "nenhum"
    falhas = s["cache"]["fail"]
    return (f"Miniaturas: {rotulo.lower()}.\n"
            f"Vídeo H.264: {sim(s['h264'])} · HEVC (H.265): {sim(s['hevc'])} · PDF: {sim(s['pdf'])} "
            f"(ffmpeg instalado: {s['ffmpeg'] or 'nenhum'}).\n"
            f"Geradores instalados: {geradores}.\n"
            f"Cache: {sum(v for k, v in s['cache'].items() if k != 'fail')} miniaturas, {falhas} falhas guardadas.")


def miniaturas_limpar_cache() -> Resultado:
    """Apaga ~/.cache/thumbnails (todos os tamanhos e as falhas): tudo é gerado de novo ao abrir as pastas."""
    n = 0
    for sub in ("normal", "large", "x-large", "xx-large", "fail"):
        d = CACHE_MINIATURAS / sub
        if not d.is_dir():
            continue
        for f in d.rglob("*"):
            if f.is_file():
                f.unlink(missing_ok=True)
                n += 1
    return True, f"cache de miniaturas limpo ({n} arquivos); reabra a pasta no Luciole"


def miniaturas_corrigir_video() -> Resultado:
    """Troca o ffmpeg-free (sem H.264/HEVC) pelo ffmpeg do RPM Fusion. Pede a senha numa janela (pkexec)."""
    if _decodifica("h264") and _decodifica("hevc"):
        return True, "o ffmpeg já decodifica H.264 e HEVC"
    if not shutil.which("dnf"):
        return False, "só no Fedora: instale o ffmpeg completo pelo gerenciador de pacotes da sua distro"
    ok, out = run("dnf", "repolist", "--enabled", timeout=60)
    if not re.search(r"^rpmfusion-free\s", out, re.M):
        return False, "habilite o RPM Fusion free antes (veja rpmfusion.org)"
    if not shutil.which("pkexec"):
        return False, "falta o pkexec (pacote polkit)"
    ok, out = run("pkexec", "dnf", "swap", "-y", "--allowerasing", "ffmpeg-free", "ffmpeg", timeout=900)
    if not ok:
        return False, "não deu para trocar o ffmpeg: " + (out.strip().splitlines() or ["cancelado"])[-1][:200]
    miniaturas_limpar_cache()
    return True, "ffmpeg do RPM Fusion instalado (H.264 e HEVC); cache de miniaturas limpo"


# ================================================================ enviar para o celular (KDE Connect no Luciole)
# O Luciole não aceita extensões no menu: o lugar nativo é o submenu Scripts, que lista os
# executáveis de ~/.local/share/luciole/scripts/ e passa os arquivos selecionados como argumentos.
# O Sidera escreve um script por aparelho pareado ("Enviar para <nome>"), marcado com KDC_MARCA;
# só mexe nos marcados. Ligado = existe ao menos um. Mudou o pareamento → "Atualizar aparelhos".
LUCIOLE_SCRIPTS = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "luciole" / "scripts"
KDC_MARCA = "# sidera: kdeconnect"
_KDC_MODELO = """#!/bin/sh
{marca} — criado pelo Sidera (App → Sistema → Enviar para o celular). Não edite: é refeito ao atualizar.
ID={id}
NOME={nome}
if ! kdeconnect-cli -a --id-only 2>/dev/null | grep -qx "$ID"; then
    notify-send -a "KDE Connect" -i kdeconnect "$NOME não está conectado" \\
        "Abra o KDE Connect no celular e confira se os dois estão na mesma rede."
    exit 1
fi
n=0; pastas=0; erros=0
for f in "$@"; do
    if [ -f "$f" ]; then
        if kdeconnect-cli -d "$ID" --share "$(realpath -- "$f")" >/dev/null 2>&1; then n=$((n+1)); else erros=$((erros+1)); fi
    else
        pastas=$((pastas+1))
    fi
done
msg=""
[ "$pastas" -gt 0 ] && msg="$pastas pasta(s) ignorada(s): o KDE Connect só envia arquivos. "
[ "$erros" -gt 0 ] && msg="$msg$erros arquivo(s) falharam."
if [ "$n" -eq 1 ]; then titulo="Enviando 1 arquivo para $NOME"; else titulo="Enviando $n arquivos para $NOME"; fi
[ "$n" -eq 0 ] && titulo="Nada enviado para $NOME"
notify-send -a "KDE Connect" -i kdeconnect "$titulo" "$msg"
"""


def kdeconnect_pareados() -> dict[str, str]:
    """Aparelhos pareados (id → nome), conectados ou não, pelo D-Bus do kdeconnectd."""
    ok, out = run("gdbus", "call", "--session", "-d", "org.kde.kdeconnect", "-o", "/modules/kdeconnect",
                  "-m", "org.kde.kdeconnect.daemon.deviceNames", "false", "true", timeout=10)
    if not ok:
        return {}
    m = re.search(r"\{.*\}", out, re.S)
    try:
        import ast
        return {str(k): str(v) for k, v in ast.literal_eval(m.group(0)).items()} if m else {}
    except (ValueError, SyntaxError):
        return {}


def kdeconnect_conectados() -> set[str]:
    ok, out = run("kdeconnect-cli", "-a", "--id-only", timeout=10)
    return set(out.split()) if ok else set()


def _kdc_scripts() -> list[Path]:
    if not LUCIOLE_SCRIPTS.is_dir():
        return []
    achados = []
    for f in LUCIOLE_SCRIPTS.iterdir():
        try:
            if f.is_file() and KDC_MARCA in f.read_text(errors="replace")[:300]:
                achados.append(f)
        except OSError:
            pass
    return sorted(achados)


def kdeconnect_status() -> dict:
    """Instalado, ligado, aparelhos pareados (e quais estão conectados) e os scripts atuais."""
    instalado = bool(shutil.which("kdeconnect-cli"))
    pareados = kdeconnect_pareados() if instalado else {}
    scripts = _kdc_scripts()
    esperados = {_kdc_nome_script(n) for n in pareados.values()}
    return {"instalado": instalado, "pareados": pareados,
            "conectados": kdeconnect_conectados() if instalado else set(),
            "scripts": scripts, "ligado": bool(scripts),
            "desatualizado": bool(scripts) and {p.name for p in scripts} != esperados}


def _kdc_nome_script(nome: str) -> str:
    limpo = re.sub(r"[/\x00-\x1f]", " ", nome).strip().lstrip(".") or "celular"
    return f"Enviar para {limpo}"


def kdeconnect_resumo(s: dict | None = None) -> str:
    s = s or kdeconnect_status()
    if not s["instalado"]:
        return "O KDE Connect não está instalado (pacote kdeconnectd)."
    if not s["pareados"]:
        return "Nenhum aparelho pareado. Pareie o celular pelo app KDE Connect e toque em Atualizar."
    aparelhos = ", ".join(f"{n} ({'conectado' if i in s['conectados'] else 'desconectado'})"
                          for i, n in s["pareados"].items())
    estado = ("No Luciole: clique com o botão direito no arquivo → Scripts → Enviar para …"
              if s["ligado"] else "Desligado: o menu Scripts do Luciole não mostra os aparelhos.")
    extra = "\nA lista de aparelhos mudou: toque em Atualizar aparelhos." if s["desatualizado"] else ""
    return f"Pareados: {aparelhos}.\n{estado}{extra}"


def kdeconnect_aplicar(ligar: bool) -> Resultado:
    """Liga (ou refaz) um script por aparelho pareado no menu Scripts do Luciole, ou apaga os do Sidera."""
    for f in _kdc_scripts():
        f.unlink(missing_ok=True)
    if not ligar:
        return True, "envio pelo KDE Connect tirado do menu Scripts do Luciole"
    if not shutil.which("kdeconnect-cli"):
        return False, "o KDE Connect não está instalado (pacote kdeconnectd)"
    pareados = kdeconnect_pareados()
    if not pareados:
        return False, "nenhum aparelho pareado: pareie o celular pelo app KDE Connect primeiro"
    LUCIOLE_SCRIPTS.mkdir(parents=True, exist_ok=True)
    for ident, nome in pareados.items():
        destino = LUCIOLE_SCRIPTS / _kdc_nome_script(nome)
        if destino.exists():                          # script do usuário com o mesmo nome: não sobrescreve
            destino = LUCIOLE_SCRIPTS / f"{destino.name} (KDE Connect)"
        destino.write_text(_KDC_MODELO.format(marca=KDC_MARCA, id=shlex.quote(ident), nome=shlex.quote(nome)))
        destino.chmod(0o755)
    nomes = ", ".join(pareados.values())
    return True, f"no Luciole: botão direito → Scripts → Enviar para … ({nomes})"


# ================================================================ página inicial do Firefox (nova aba + janela nova)
# A página fica em ~/.local/share/sidera/nova-aba (links para paginas/nova-aba do repositório + a pasta
# dados/ com o que o app escolhe). O Firefox abre a página por autoconfig (sistema/firefox/: um .js em
# defaults/pref e um .cfg na pasta do Firefox, instalados uma vez com a senha). O .cfg lê
# ~/.config/sidera/nova-aba.conf: ligar/desligar depois não pede senha (vale ao reabrir o Firefox).
# Cores da imagem: em file:// o Firefox não deixa o canvas ler pixels de outro arquivo (nem da mesma
# pasta), então a paleta é calculada aqui (Pillow) e gravada em dados/config.js, lido por <script src>.
DADOS_USUARIO = Path(os.environ.get("XDG_DATA_HOME") or HOME / ".local/share")
NOVA_ABA = DADOS_USUARIO / "sidera" / "nova-aba"
NOVA_ABA_DADOS = NOVA_ABA / "dados"
NOVA_ABA_JS = NOVA_ABA_DADOS / "config.js"
NOVA_ABA_CONF = CFG / "sidera" / "nova-aba.conf"
NOVA_ABA_ARQUIVOS = ("index.html", "estilo.css", "pagina.js", "livre.js", "galeria.js", "fontes")
FIREFOX_PASTAS = ("/usr/lib64/firefox", "/usr/lib/firefox", "/opt/firefox")   # Fedora, Arch, instalação manual
FF_PREF = "defaults/pref/sidera-nova-aba.js"
FF_CFG = "sidera-nova-aba.cfg"
_JS_PREFIXO = "window.SIDERA_NOVA_ABA = "


def nova_aba_url(config: bool = False) -> str:
    return (NOVA_ABA / "index.html").as_uri() + ("#config" if config else "")


def firefox_pasta() -> Path | None:
    """Pasta de instalação do Firefox do sistema (a que tem application.ini e o binário)."""
    candidatas = []
    exe = shutil.which("firefox")
    if exe:
        candidatas.append(Path(os.path.realpath(exe)).parent)
    candidatas += [Path(p) for p in FIREFOX_PASTAS]
    for p in candidatas:
        if (p / "application.ini").is_file() and (p / "defaults" / "pref").is_dir():
            return p.resolve()                       # Arch: /usr/lib64 é link para /usr/lib
    return None


def firefox_flatpak() -> bool:
    return bool(shutil.which("flatpak")) and run("flatpak", "info", "org.mozilla.firefox", timeout=10)[0]


def firefox_rodando() -> bool:
    return run("pgrep", "-x", "firefox")[0] or run("pgrep", "-f", r"/firefox(-bin)? ")[0]


def _ff_pares(pasta: Path) -> list[tuple[Path, Path]]:
    r = DADOS / "sistema" / "firefox"
    return [(r / "sidera-nova-aba.js", pasta / FF_PREF), (r / FF_CFG, pasta / FF_CFG)]


def nova_aba_autoconfig(pasta: Path | None = None) -> str:
    """'ok', 'falta', 'antigo' (diferente do repositório), 'outro' (já existe outro autoconfig) ou 'sem-firefox'."""
    pasta = pasta or firefox_pasta()
    if not pasta:
        return "sem-firefox"
    pares = _ff_pares(pasta)
    if not all(d.exists() for _, d in pares):
        for f in (pasta / "defaults" / "pref").glob("*.js"):
            try:
                if f.name != Path(FF_PREF).name and "general.config.filename" in f.read_text(errors="replace"):
                    return "outro"
            except OSError:
                pass
        return "falta"
    try:
        return "ok" if all(o.read_bytes() == d.read_bytes() for o, d in pares if o.exists()) else "antigo"
    except OSError:
        return "ok"


def _nova_aba_conf() -> dict:
    return _ler_conf(NOVA_ABA_CONF)


def nova_aba_dados() -> dict:
    """O que o app gravou em dados/config.js."""
    try:
        t = NOVA_ABA_JS.read_text()
        return json.loads(t[t.index(_JS_PREFIXO) + len(_JS_PREFIXO):].strip().rstrip(";"))
    except (OSError, ValueError):
        return {}


def _nova_aba_gravar(d: dict) -> None:
    NOVA_ABA_DADOS.mkdir(parents=True, exist_ok=True)
    tmp = NOVA_ABA_JS.with_suffix(".tmp")
    tmp.write_text("// Gravado pelo app Sidera (Navegador). Não edite: use o app ou o ⚙ da página.\n"
                   + _JS_PREFIXO + json.dumps(d, ensure_ascii=False, indent=1) + ";\n")
    tmp.replace(NOVA_ABA_JS)


def _nome_usuario() -> str:
    import pwd
    try:
        p = pwd.getpwuid(os.getuid())
        gecos = p.pw_gecos.split(",")[0].strip()
        return (gecos.split()[0] if gecos else p.pw_name).strip()
    except (KeyError, IndexError):
        return ""


def avatar_do_sistema() -> Path | None:
    """Na ordem: ~/.face, /var/lib/AccountsService/icons/$USER, avatar configurado no Noctalia."""
    usuario = os.environ.get("USER") or HOME.name
    candidatos = [HOME / ".face", Path("/var/lib/AccountsService/icons") / usuario]
    noct = cfg_get("shell.avatar_path")
    if not noct:
        for f in sorted((CFG / "noctalia").glob("*.toml")):
            try:
                noct = tomllib.loads(f.read_text()).get("shell", {}).get("avatar_path", noct)
            except (OSError, tomllib.TOMLDecodeError):
                pass
    if noct:
        candidatos.append(Path(os.path.expanduser(noct)))
    for c in candidatos:
        try:
            if c.is_file() and os.access(c, os.R_OK) and c.stat().st_size > 0:
                return c
        except OSError:
            pass
    return None


def _hash_arquivo(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()[:10]


def _lum(rgb) -> float:
    """Luminância relativa (WCAG)."""
    c = [(v / 255) / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in rgb]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _contraste(a, b) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def _legivel(rgb, minimo: float = 4.5) -> str:
    """Clareia a cor até ter contraste com o fundo escuro do vidro (mesma regra da página)."""
    import colorsys
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    s = max(s, 0.35) if s > 0.08 else s                  # clareia mantendo o tom (sem virar cinza)
    for _ in range(30):
        rgb = [v * 255 for v in colorsys.hls_to_rgb(h, l, s)]
        if _contraste(rgb, (11, 16, 32)) >= minimo or l >= 0.97:
            break
        l = min(0.97, l + 0.03)
    return "#" + "".join(f"{round(max(0, min(255, v))):02x}" for v in rgb)


def paleta_imagem(src: Path) -> dict:
    """Cores principais (a mais viva primeiro, já legíveis) e a luminância média da imagem."""
    from PIL import Image
    with Image.open(src) as im:
        im = im.convert("RGB")
        im.thumbnail((64, 64))
        px = list(im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())
    caixas: dict[int, list] = {}
    soma = 0.0
    for r, g, b in px:
        soma += _lum((r, g, b))
        k = (r >> 5) << 6 | (g >> 5) << 3 | (b >> 5)
        c = caixas.setdefault(k, [0, 0, 0, 0])
        c[0] += r; c[1] += g; c[2] += b; c[3] += 1
    cores = sorted(((r / q, g / q, b / q, q) for r, g, b, q in caixas.values()), key=lambda c: -c[3])
    escolhidas = []
    for c in cores:
        if len(escolhidas) >= 6:
            break
        if all(sum((c[i] - e[i]) ** 2 for i in range(3)) ** 0.5 > 60 for e in escolhidas):
            escolhidas.append(c)

    def viva(c):
        return ((max(c[:3]) - min(c[:3])) / 255) ** 2 * c[3] ** 0.5   # croma: preto-azulado não conta como vivo
    escolhidas.sort(key=viva, reverse=True)
    return {"cores": [_legivel(c[:3]) for c in escolhidas], "luminancia": round(soma / max(1, len(px)), 3)}


def _nova_aba_copiar(src: Path, prefixo: str, quadrado: int = 0) -> Path:
    """Copia a imagem para dados/ (nome com hash: o Firefox não usa cópia velha do cache) e apaga a anterior."""
    from PIL import Image, ImageOps
    NOVA_ABA_DADOS.mkdir(parents=True, exist_ok=True)
    dst = NOVA_ABA_DADOS / f"{prefixo}-{_hash_arquivo(src)}.{'png' if quadrado else 'jpg'}"
    if not dst.exists():
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            if quadrado:
                im = ImageOps.fit(im.convert("RGBA"), (quadrado, quadrado), Image.LANCZOS)
                im.save(dst.with_suffix(".tmp"), "PNG")
            else:
                im = im.convert("RGB")
                im.thumbnail((2560, 2560), Image.LANCZOS)
                im.save(dst.with_suffix(".tmp"), "JPEG", quality=90)
        dst.with_suffix(".tmp").replace(dst)
    for velho in NOVA_ABA_DADOS.glob(f"{prefixo}-*"):
        if velho != dst:
            velho.unlink(missing_ok=True)
    return dst


def _rel(p: Path) -> str:
    return "dados/" + p.name


def _nova_aba_js(nome: str, variavel: str, valor) -> None:
    """dados/<nome>.js com window.<variavel> (em file:// a página não lê JSON). Só grava se mudou."""
    f, t = NOVA_ABA_DADOS / f"{nome}.js", f"window.{variavel} = {json.dumps(valor, ensure_ascii=False)};\n"
    try:
        if f.read_text() == t:
            return
    except OSError:
        pass
    NOVA_ABA_DADOS.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(t)
    tmp.replace(f)


def nova_aba_estilos() -> dict:
    """Os estilos da página: um .json por estilo em paginas/nova-aba/estilos. Arquivo novo entra sozinho; o quebrado fica de fora."""
    r = {}
    for f in sorted((DADOS / "paginas" / "nova-aba" / "estilos").glob("*.json")):
        try:
            d = json.loads(f.read_text())
            if isinstance(d.get("nome"), str) and isinstance(d.get("config"), dict):
                r[f.stem] = d
        except (OSError, ValueError, AttributeError):
            print(f"estilo ignorado (JSON inválido): {f.name}", file=sys.stderr)
    return r


# Poses da Vésper que a página oferece, na ordem da lista. A arte é copiada como está (nada é redesenhado).
_POSES_VESPER = {
    "carinhosa": "Calma", "cuidadora_acenando": "Acenando", "cuidadora_mao_no_peito": "Mão no peito", "cuidadora_mao_no_queixo": "Pensativa",
    "cuidadora_maos_na_cintura": "Mãos na cintura", "cuidadora_bracos_abertos": "Braços abertos", "cuidadora_oferece_caneca": "Com caneca",
    "cuidadora_cobertor": "Com cobertor", "cuidadora_mexe_no_cabelo": "Mexendo no cabelo", "cuidadora_ouvindo": "Ouvindo", "cuidadora_dando_ordem": "Dando ordem",
    "expressao_feliz": "Feliz", "expressao_rindo": "Rindo", "expressao_sonolenta": "Sonolenta", "cabelo_curto": "Cabelo curto",
    "roupa_formal": "Formal", "roupa_perolas": "Pérolas", "roupa_nerd": "Nerd", "roupa_moletom_caneca": "Moletom", "roupa_pijama": "Pijama", "roupa_sueter": "Suéter",
    "data_natal": "Natal", "data_ano_novo": "Ano-Novo", "data_festa_junina": "Festa junina", "data_aniversario": "Aniversário",
    "yandere": "Yandere", "yandere_bracos_cruzados": "Braços cruzados", "yandere_emburrada": "Emburrada", "yandere_inclinada": "Inclinada",
    "yandere_mao_no_rosto": "Mão no rosto", "yandere_silencio": "Silêncio", "yandere_sombra_nos_olhos": "Sombra nos olhos", "yandere_riso_intenso": "Rindo",
}


def nova_aba_vesper() -> None:
    """Copia as poses para dados/vesper: os navegadores só leem a pasta da página. Sem a arte instalada, lista vazia."""
    import sidera_mascote
    import sidera_papeis
    if not sidera_mascote.em("navegador"):                   # as configurações da página ficam guardadas para quando ela voltar
        return _nova_aba_js("vesper", "SIDERA_VESPER", {"poses": [], "escondida": True})
    arte, dst = sidera_papeis.pasta_arte(), NOVA_ABA_DADOS / "vesper"
    poses = []
    for k, nome in _POSES_VESPER.items():
        o = arte / "personagem" / "normal" / f"{k}.webp" if arte else None
        if not o or not o.is_file():
            continue
        s = o.stat()
        d = dst / f"{k}-{s.st_mtime_ns // 10**6 % 10**8:x}{s.st_size:x}.webp"     # nome muda com o desenho: sem cópia velha no cache
        if not d.exists():
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(o, d.with_suffix(".tmp"))
            d.with_suffix(".tmp").replace(d)
        poses.append({"id": k, "nome": nome, "arquivo": d.name})
    usados = {p["arquivo"] for p in poses}
    for velho in dst.glob("*.webp"):
        if velho.name not in usados:
            velho.unlink(missing_ok=True)
    _nova_aba_js("vesper", "SIDERA_VESPER", {"poses": poses})


def nova_aba_papel() -> Resultado:
    """O papel de parede atual para a página (gancho wallpaper_changed do Noctalia)."""
    p = papel_atual()
    if not p or not p.is_file():
        return False, "O Noctalia não informou o papel de parede."
    try:
        dst = _nova_aba_copiar(p, "papel")
        _nova_aba_js("papel", "SIDERA_PAPEL", {"src": _rel(dst), "paleta": paleta_imagem(dst)})
    except (OSError, ValueError, ImportError) as e:
        return False, f"não consegui abrir o papel de parede: {e}"
    return True, f"Papel de parede na página: {p.name}"


def nova_aba_energia() -> Resultado:
    """Na bateria a página para as animações (ganchos battery_* do Noctalia). Sem fonte de energia conhecida, vale "na tomada"."""
    fontes = []
    for d in Path("/sys/class/power_supply").glob("*"):
        try:
            if (d / "type").read_text().strip() in ("Mains", "USB"):
                fontes.append((d / "online").read_text().strip())
        except OSError:
            pass
    bateria = bool(fontes) and "1" not in fontes
    _nova_aba_js("energia", "SIDERA_ENERGIA", {"bateria": bateria})
    return True, "Na bateria" if bateria else "Na tomada"


def nova_aba_sessao() -> Resultado:
    """Ao entrar na sessão: página em dia com a versão instalada, papel e energia."""
    r = nova_aba_preparar()
    nova_aba_papel()
    return r


def nova_aba_preparar() -> Resultado:
    """Coloca a página no lugar (links para o repositório) e cria dados/config.js se faltar.
    Também renova a cópia do avatar do sistema se ele mudou."""
    origem = DADOS / "paginas" / "nova-aba"
    if not (origem / "index.html").is_file():
        return False, f"Não achei a página no repositório ({curto(origem)})."
    NOVA_ABA_DADOS.mkdir(parents=True, exist_ok=True)
    for n in NOVA_ABA_ARQUIVOS:
        d, o = NOVA_ABA / n, origem / n
        # index.html é CÓPIA: o Firefox segue o link de um file:// e procuraria dados/ no repositório.
        # O resto são links (o que muda no repositório vale na próxima aba).
        if n == "index.html":
            if not d.is_symlink() and d.is_file() and d.read_bytes() == o.read_bytes():
                continue
        elif d.is_symlink() and Path(os.readlink(d)) == o:
            continue
        if d.is_dir() and not d.is_symlink():
            shutil.rmtree(d)
        elif d.exists() or d.is_symlink():
            d.unlink()
        if n == "index.html":
            shutil.copyfile(o, d)
        else:
            d.symlink_to(o)
    _nova_aba_js("estilos", "SIDERA_ESTILOS", nova_aba_estilos())
    nova_aba_vesper()
    nova_aba_energia()
    dados = nova_aba_dados()
    mudou = not dados
    dados.setdefault("versao", 1)
    dados.setdefault("eventos", {})
    if not dados.get("nome"):
        dados["nome"] = _nome_usuario()
        mudou = True
    sis = avatar_do_sistema()
    atual = dados.get("avatarSistema")
    try:
        novo = _rel(_nova_aba_copiar(sis, "avatar-sistema", 256)) if sis else None
    except (OSError, ValueError, ImportError):                # ImportError: sem Pillow
        novo = None
    if novo != atual:
        dados["avatarSistema"] = novo
        mudou = True
    if mudou:
        _nova_aba_gravar(dados)
    return True, f"Página em {curto(NOVA_ABA)}"


def nova_aba_status() -> dict:
    pasta = firefox_pasta()
    conf = _nova_aba_conf()
    d = nova_aba_dados()
    return {
        "pasta": pasta, "flatpak": firefox_flatpak(), "autoconfig": nova_aba_autoconfig(pasta),
        "ligada": conf.get("LIGADO") == "1", "pagina": (NOVA_ABA / "index.html").exists(),
        "fundo": (NOVA_ABA / d["fundo"]) if d.get("fundo") else None, "fundo_nome": d.get("fundoNome", ""),
        "avatar_fonte": d.get("avatarFonte") or "sistema",
        "avatar": (NOVA_ABA / d["avatarImagem"]) if d.get("avatarImagem") else None,
        "avatar_sistema": avatar_do_sistema(), "paleta": (d.get("paleta") or {}).get("cores", []),
        "rodando": firefox_rodando(),
    }


def nova_aba_resumo(s: dict | None = None) -> str:
    s = s or nova_aba_status()
    linhas = []
    if s["pasta"]:
        linhas.append(f"Firefox em {s['pasta']}.")
    elif s["flatpak"]:
        linhas.append("Só achei o Firefox em Flatpak: o autoconfig não funciona nele (a pasta é só leitura). "
                      "Instale o Firefox da distro (dnf/pacman) ou use a página como página inicial manualmente.")
    else:
        linhas.append("Firefox não encontrado.")
    if s["pasta"] and s["flatpak"]:
        linhas.append("Também há um Firefox em Flatpak: nele a página não vale (só no da distro).")
    linhas.append({
        "ok": "Ligação com o Firefox instalada.",
        "falta": "Falta instalar a ligação com o Firefox (pede a senha uma vez).",
        "antigo": "A ligação com o Firefox está desatualizada: toque em Atualizar.",
        "outro": "Já existe outro autoconfig nesta instalação do Firefox: o Sidera não mexe nele.",
        "sem-firefox": "",
    }[s["autoconfig"]])
    estado = "Ligada" if s["ligada"] else "Desligada"
    linhas.append(f"{estado}: nova aba e janela nova " + ("abrem a página do Sidera." if s["ligada"] else "são as do Firefox."))
    return " ".join(x for x in linhas if x)


def nova_aba_ligar(ligar: bool) -> Resultado:
    """Liga/desliga (sem senha). Vale ao fechar e abrir o Firefox de novo."""
    if ligar:
        ok, msg = nova_aba_preparar()
        if not ok:
            return ok, msg
    NOVA_ABA_CONF.parent.mkdir(parents=True, exist_ok=True)
    NOVA_ABA_CONF.write_text("# Sidera — página inicial do Firefox (app Sidera → Navegador). Lido pelo autoconfig\n"
                             "# sidera-nova-aba.cfg ao abrir o Firefox. LIGADO=1 = nova aba e janela nova abrem a página.\n"
                             f'LIGADO="{1 if ligar else 0}"\nURL="{nova_aba_url()}"\n')
    s = nova_aba_status()
    extra = ""
    if ligar and s["autoconfig"] != "ok":
        extra = " Falta instalar a ligação com o Firefox (botão abaixo)."
    elif s["rodando"]:
        extra = " Feche e abra o Firefox para valer."
    return True, ("Página inicial do Sidera ligada." if ligar else "Firefox de volta à nova aba padrão.") + extra


def nova_aba_instalar_firefox() -> Resultado:
    """Instala (ou atualiza) os dois arquivos do autoconfig na pasta do Firefox. Pede a senha (pkexec)."""
    pasta = firefox_pasta()
    if not pasta:
        return False, "Firefox da distro não encontrado" + (" (o Flatpak não aceita autoconfig)." if firefox_flatpak() else ".")
    if nova_aba_autoconfig(pasta) == "outro":
        return False, "Esta instalação do Firefox já tem outro autoconfig (general.config.filename): não vou sobrescrever."
    pares = _ff_pares(pasta)
    if not all(o.exists() for o, _ in pares):
        return False, "Não achei sistema/firefox/ no repositório."
    if not shutil.which("pkexec"):
        return False, "Falta o pkexec (pacote polkit)."
    script = ('set -e; install -D -o root -g root -m 644 "$1" "$2"; install -D -o root -g root -m 644 "$3" "$4"; '
              'command -v restorecon >/dev/null && restorecon "$2" "$4" || true')
    r = subprocess.run(["pkexec", "/bin/sh", "-c", script, "sidera-firefox", *[str(x) for o, d in pares for x in (o, d)]],
                       capture_output=True, text=True, timeout=300)
    if r.returncode in (126, 127):
        return False, "Senha de administrador cancelada."
    if r.returncode != 0:
        return False, (r.stderr or r.stdout).strip() or "A instalação falhou."
    nova_aba_preparar()
    return True, "Ligação com o Firefox instalada." + (" Feche e abra o Firefox para valer." if firefox_rodando() else "")


def nova_aba_remover_firefox() -> Resultado:
    """Tira os dois arquivos do autoconfig: o Firefox volta ao padrão (nada foi gravado no perfil)."""
    pasta = firefox_pasta()
    if not pasta:
        return True, "Firefox da distro não encontrado: nada a remover."
    alvos = [str(d) for _, d in _ff_pares(pasta) if d.exists()]
    if not alvos:
        return True, "A ligação com o Firefox já não estava instalada."
    r = subprocess.run(["pkexec", "/bin/rm", "-f", "--", *alvos], capture_output=True, text=True, timeout=300)
    if r.returncode in (126, 127):
        return False, "Senha de administrador cancelada."
    if r.returncode != 0:
        return False, (r.stderr or r.stdout).strip() or "Falhou."
    return True, "Ligação removida: o Firefox voltou ao padrão." + (" Feche e abra o Firefox." if firefox_rodando() else "")


def _evento(d: dict, nome: str) -> None:
    d.setdefault("eventos", {})[nome] = int(time.time() * 1000)


def nova_aba_fundo(src: Path | None) -> Resultado:
    """Troca a imagem de fundo (None = tira). Copia para dados/ e calcula a paleta aqui."""
    ok, msg = nova_aba_preparar()
    if not ok:
        return ok, msg
    d = nova_aba_dados()
    if src is None:
        for velho in NOVA_ABA_DADOS.glob("fundo-*"):
            velho.unlink(missing_ok=True)
        for k in ("fundo", "fundoNome", "paleta"):
            d.pop(k, None)
        _evento(d, "fundo")
        _nova_aba_gravar(d)
        return True, "Fundo da página inicial: céu do Sidera (sem imagem)."
    if not src.is_file() or src.suffix.lower() not in IMG_EXT:
        return False, "arquivo de imagem não encontrado"
    try:
        dst = _nova_aba_copiar(src, "fundo")
        d["fundo"] = _rel(dst)
        d["fundoNome"] = src.name
        d["paleta"] = paleta_imagem(dst)
    except (OSError, ValueError) as e:
        return False, f"não consegui abrir a imagem: {e}"
    _evento(d, "fundo")
    _nova_aba_gravar(d)
    return True, f"Fundo da página inicial: {src.name} ({len(d['paleta']['cores'])} cores tiradas da imagem). Vale na próxima aba."


def nova_aba_avatar(fonte: str, src: Path | None = None) -> Resultado:
    """fonte: 'imagem' (com src), 'sistema' ou 'nenhum'."""
    ok, msg = nova_aba_preparar()
    if not ok:
        return ok, msg
    d = nova_aba_dados()
    if fonte == "imagem":
        if not src or not src.is_file() or src.suffix.lower() not in IMG_EXT:
            return False, "arquivo de imagem não encontrado"
        try:
            d["avatarImagem"] = _rel(_nova_aba_copiar(src, "avatar", 256))
        except (OSError, ValueError) as e:
            return False, f"não consegui abrir a imagem: {e}"
        texto = f"Avatar da página inicial: {src.name}."
    elif fonte == "sistema":
        sis = avatar_do_sistema()
        if not sis:
            return False, "Nenhum avatar do sistema (~/.face, AccountsService ou Noctalia)."
        texto = f"Avatar da página inicial: o do sistema ({curto(sis)})."
    elif fonte == "nenhum":
        texto = "Página inicial sem avatar."
    else:
        return False, "fonte de avatar desconhecida"
    d = nova_aba_dados() if fonte == "sistema" else d          # o preparar já renovou o do sistema
    d["avatarFonte"] = fonte
    _evento(d, "avatar")
    _nova_aba_gravar(d)
    return True, texto + " Vale na próxima aba."


def nova_aba_abrir_config() -> Resultado:
    ok, msg = nova_aba_preparar()
    if not ok:
        return ok, msg
    if not shutil.which("firefox"):
        return False, "Firefox não encontrado."
    abrir("firefox", "--new-tab", nova_aba_url(config=True))
    return True, "Configurações da página abertas no Firefox (⚙ da página)."


# ================================================================ perfis por notebook + exportar/importar
PERFIS = CFG / "sidera" / "perfis"
_ESTADO_PERFIL = CFG / "sidera" / "perfil-estado.json"
GRUPOS_PERFIL = [*ARQUIVOS, "galeria", "destaque", "janelas", "brilho", "vidro", "animacoes", "visao", "foco", "cantos_tela", "cursor", "gestos", "encaixe", "teclado",
                 "teclas", "ponteiro", "terminal", "launcher", "barra", "dock", "paineis", "osd", "alternador", "papel_troca", "luz",
                 "inatividade", "bloqueio", "sons", "notificacoes", "central", "central_abas", "central_atalhos", "miniaturas", "shell",
                 "captura", "gravacao", "widgets"]


def modelo_notebook() -> str:
    """Nome do modelo pelo DMI (ex.: "ThinkPad L14 Gen 1", "IdeaPad 3 15ALC6")."""
    base = Path("/sys/class/dmi/id")
    for arq in ("product_version", "product_family", "product_name"):
        try:
            v = (base / arq).read_text().strip()
        except OSError:
            continue
        if v and v.lower() not in ("none", "to be filled by o.e.m.", "default string", "system product name") \
                and not re.fullmatch(r"[0-9A-Z]{6,}", v):
            return v
    return ""


def _slug(txt: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", txt.lower()).strip("-") or "notebook"


def perfil_atual() -> dict:
    return {"sidera_perfil": 1, "modelo": modelo_notebook(), "criado": time.strftime("%Y-%m-%d %H:%M"),
            "escala": escala_atual(), "tamanho_ui": tamanho_ui_atual(), "paleta": paleta_atual(),
            "ajustes": {g: ajustes_atuais(g) for g in GRUPOS_PERFIL if g in AJUSTES},
            "atalhos": {a["acao"]: a["combo"] for a in atalhos_sidera(com_fn=True)}}


def perfil_arquivo(modelo: str | None = None) -> Path:
    return PERFIS / f"{_slug(modelo if modelo is not None else modelo_notebook())}.json"


def perfil_salvar(destino: Path | None = None) -> Resultado:
    destino = destino or perfil_arquivo()
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(perfil_atual(), indent=2, ensure_ascii=False) + "\n")
    return True, f"perfil salvo em {curto(destino)}"


def perfil_exportar() -> Resultado:
    return perfil_salvar(DOCUMENTOS / f"sidera-perfil-{_slug(modelo_notebook())}-{time.strftime('%Y%m%d')}.json")


def _aplicar_itens(vals: dict) -> tuple[list[str], list[str]]:
    """Aplica {id: valor} de vários grupos; devolve (grupos aplicados, erros)."""
    grupos: dict[str, dict] = {}
    for k, v in vals.items():
        if g := grupo_de(k):
            grupos.setdefault(g, {})[k] = v
    feitos, erros = [], []
    for g, itens in grupos.items():
        ok, msg = aplicar_ajustes(g, itens)
        (feitos if ok else erros).append(g if ok else f"{AJUSTES[g]['titulo']}: {msg}")
    return feitos, erros


def aplicar_varios(vals: dict, mensagem: str) -> Resultado:
    """Vários grupos de uma vez, com um commit só. Se algum falhar, os que deram certo voltam ao que eram."""
    antes, sem = valores_de(vals), os.environ.get("SIDERA_SEM_COMMIT")
    os.environ["SIDERA_SEM_COMMIT"] = "1"
    try:
        _, erros = _aplicar_itens(vals)
        if erros:
            _aplicar_itens(antes)
    finally:
        os.environ.pop("SIDERA_SEM_COMMIT", None) if sem is None else os.environ.update(SIDERA_SEM_COMMIT=sem)
    return (False, "nada mudou: " + "; ".join(erros)) if erros else (True, commit(mensagem))


def valores_de(idents) -> dict:
    """Valor de agora de cada opção pedida."""
    idents = set(idents)
    return {k: v for g in {grupo_de(i) for i in idents} - {""} for k, v in ajustes_atuais(g).items() if k in idents}


def restaurar_grupo(grupo: str) -> Resultado:
    """Volta o grupo ao padrão do Sidera (pastas e modelo do teclado ficam como estão)."""
    return aplicar_ajustes(grupo, {i[0]: PADRAO[i[0]] for i in AJUSTES[grupo]["itens"] if i[0] in PADRAO})


# ================================================================ estilos prontos
# Cada estilo parte do padrão do Sidera nestas opções e muda só o que está escrito nele.
_ESTILO_OPCOES = {
    "sidera": ("Sidera", "O visual original: vidro leve, cantos suaves, movimento rápido.", {}),
    "vidro": ("Vidro", "Mais transparência e desfoque em tudo. Gasta mais GPU.",
              {"v_raio": 8, "v_passes": 3, "v_cor": 1.3, "inativas": 0.86, "b_capsula": 0.5, "n_fundo": 0.56, "opac_kitty": 0.8, "brilho": "fixo"}),
    "macio": ("Macio", "Cantos redondos, sombras largas e movimento com um leve balanço.",
              {"cantos": 18, "espaco": 16, "sombra_tam": 40, "sombra_y": 8, "balanco": 0.75, "abrir": "zoom", "fechar": "zoom", "p_cantos": 1.4,
               "rofi_cantos": 26, "borda": 1}),
    "foco": ("Foco", "A barra se esconde e as outras janelas escurecem. Uma notificação por vez.",
             {"escurecer": 0.24, "inativas": 1.0, "espaco": 6, "b_esconder": True, "n_max": 1}),
    "leve": ("Leve", "Sem desfoque, sombra nem animação de janelas. Para poupar bateria.",
             {"desfoque": False, "sombra": False, "animacoes": False, "inativas": 1.0, "p_transp": "solid", "p_anim": False, "b_capsula": 0.96,
              "n_fundo": 0.96, "opac_kitty": 1.0}),
}
ESTILOS = {k: (n, d) for k, (n, d, _) in _ESTILO_OPCOES.items()}
_ESTILO_IDS = sorted({i for _, _, m in _ESTILO_OPCOES.values() for i in m})


def estilo_valores(nome: str) -> dict:
    return {i: PADRAO[i] for i in _ESTILO_IDS} | _ESTILO_OPCOES[nome][2]


def estilo_atual(valores: dict | None = None) -> str:
    """O estilo que bate com o que está em uso; vazio = personalizado."""
    v = valores or valores_de(_ESTILO_IDS)
    return next((n for n in ESTILOS if estilo_valores(n) == v), "")


def estilo_aplicar(nome: str) -> Resultado:
    return aplicar_varios(estilo_valores(nome), f"Estilo pronto: {ESTILOS[nome][0]}")


def perfil_aplicar(arq: Path, com_escala: bool = True) -> Resultado:
    """Aplica um perfil (arquivo único). Cada grupo é validado como no app; um commit no fim."""
    try:
        p = json.loads(Path(arq).read_text())
        assert p.get("sidera_perfil") == 1
    except (OSError, json.JSONDecodeError, AssertionError):
        return False, "arquivo não é um perfil do Sidera"
    antes = os.environ.get("SIDERA_SEM_COMMIT")
    os.environ["SIDERA_SEM_COMMIT"] = "1"             # um commit só, no fim
    feitos, erros = [], []
    try:                                              # pelo item, não pelo grupo: perfis antigos têm outra divisão
        feitos, erros = _aplicar_itens({k: v for vals in p.get("ajustes", {}).values() for k, v in vals.items()})
        ativos = {a["acao"]: a["combo"] for a in atalhos_sidera(com_fn=True)}
        for acao, combo in p.get("atalhos", {}).items():
            if acao in ativos and normalizar(ativos[acao]) != normalizar(combo):
                ok, msg = _alterar_atalho(ativos[acao], combo)
                if not ok:
                    erros.append(f"atalho {nome_acao(acao)}: {msg}")
        salva = _nome_novo_paleta(p.get("paleta") or "")
        if salva and salva != paleta_atual():
            chave = next((k for k, (_, alvo) in PALETAS.items() if " ".join(alvo) == salva), None)
            if chave:
                aplicar_paleta(chave)
        if abs(float(p.get("tamanho_ui", 1.0)) - tamanho_ui_atual()) > 0.001:
            cfg_set("accessibility.ui_scale", round(float(p["tamanho_ui"]), 3))
        if com_escala and abs(float(p.get("escala", 1.0)) - escala_atual()) > 0.001:
            v = float(p["escala"])
            if ESCALA_LIMITES[0] <= v <= ESCALA_LIMITES[1]:
                txt = _toml_definir(UMBRIEL_SIDERA.read_text(), f"output.{SAIDA}", "scale", str(v), MARCA_TELA)
                ok, msg = _gravar_umbriel(txt, {"scale"})
                if not ok:
                    erros.append(f"escala: {msg}")
    finally:
        if antes is None:
            os.environ.pop("SIDERA_SEM_COMMIT", None)
        else:
            os.environ["SIDERA_SEM_COMMIT"] = antes
    nome = p.get("modelo") or Path(arq).stem
    msg = commit(f"Perfil aplicado: {nome}")
    return (not erros), msg + (" — com avisos: " + "; ".join(erros) if erros else "")


def perfil_no_login() -> str:
    """No login: se o SSD mudou de notebook, guarda o perfil do anterior e aplica o deste (se existir)."""
    modelo = modelo_notebook()
    try:
        est = json.loads(_ESTADO_PERFIL.read_text())
    except (OSError, json.JSONDecodeError):
        est = {}
    anterior = est.get("modelo")
    if anterior is None or anterior == modelo:
        perfil_salvar()                               # mesmo notebook: atualiza o perfil dele
        r = "perfil deste notebook atualizado"
    else:
        perfil_salvar(perfil_arquivo(anterior))       # o estado ainda é o do notebook anterior
        arq = perfil_arquivo(modelo)
        r = perfil_aplicar(arq)[1] if arq.exists() else f"notebook novo ({modelo}): sem perfil, ficou o atual"
        if not arq.exists():
            perfil_salvar()
        avisar("Sidera: outro notebook", f"{anterior} → {modelo}. {r}")
    _ESTADO_PERFIL.parent.mkdir(parents=True, exist_ok=True)
    _ESTADO_PERFIL.write_text(json.dumps({"modelo": modelo}) + "\n")
    return r


# ================================================================ checagem após atualizar Noctalia/Umbriel
_VERSOES_ARQ = CFG / "sidera" / "versoes.json"
_ULTIMO_OK = CFG / "sidera" / "ultimo-funcionando"


def _versoes_chave() -> dict:
    return {n: v for n, v in versoes()[:4]}


def checar_apos_atualizacao() -> tuple[bool, str]:
    """Valida tudo. Se passou, marca o commit atual como "último funcionando". Avisa se uma
    atualização (versão nova do Noctalia/Umbriel/rofi/Kitty) quebrou algo."""
    atuais = _versoes_chave()
    try:
        antigas = json.loads(_VERSOES_ARQ.read_text())
    except (OSError, json.JSONDecodeError):
        antigas = {}
    mudou = [f"{n} {antigas.get(n, '?')} → {v}" for n, v in atuais.items() if antigas and antigas.get(n) != v]
    falhas = [f"{n}: {m}" for n, ok, m in validar_tudo() if not ok]
    _VERSOES_ARQ.parent.mkdir(parents=True, exist_ok=True)
    _VERSOES_ARQ.write_text(json.dumps(atuais, indent=2) + "\n")
    if not falhas:
        ok, head = run("git", "-C", str(REPO), "rev-parse", "--short", "HEAD")
        if ok:
            _ULTIMO_OK.write_text(head.strip() + "\n")
        return True, ("atualizado e tudo válido: " + "; ".join(mudou)) if mudou else "tudo válido"
    return False, ("depois de atualizar (" + "; ".join(mudou) + "): " if mudou else "") + "; ".join(falhas)


def ultimo_funcionando() -> str:
    try:
        return _ULTIMO_OK.read_text().strip()
    except OSError:
        return ""


def restaurar_ultimo_funcionando() -> Resultado:
    """Põe de volta as configs do último commit validado (worktree temporário + instalar.sh
    --so-configs, que faz backup do que substituir)."""
    alvo = ultimo_funcionando()
    if not alvo:
        return False, "ainda não há um \"último funcionando\" marcado"
    tmp = CACHE / f"restaurar-{alvo}"
    run("git", "-C", str(REPO), "worktree", "remove", "--force", str(tmp))
    ok, out = run("git", "-C", str(REPO), "worktree", "add", "--detach", str(tmp), alvo, timeout=60)
    if not ok:
        return False, f"git: {out}"
    inst = CFG / "sidera" / "instalacao.conf"
    guardado = inst.read_text() if inst.exists() else None
    try:
        if (tmp / "instalar.sh").exists():
            ok, out = run(str(tmp / "instalar.sh"), "--so-configs", "--sim", timeout=300)
        else:                                         # RPM: o histórico só tem configurações
            ok, out = run(str(DADOS / "instalar.sh"), "--so-configs", "--sim", "--configs", str(tmp), timeout=300)
    finally:
        if guardado is not None:                      # o instalar.sh gravaria REPO = pasta temporária
            inst.write_text(guardado)
        run("git", "-C", str(REPO), "worktree", "remove", "--force", str(tmp))
    if not ok:
        return False, f"instalar.sh falhou: {out[-300:]}"
    return True, commit(f"Restaurado o último funcionando ({alvo})")


def tela_garantir() -> str:
    """Login: o [output.<nome>] do sidera.toml aponta para a tela interna DESTE notebook (outro modelo
    pode chamá-la eDP-2, LVDS-1…) e, se ela não tem escala gravada, aplica a sugerida pela densidade."""
    txt = UMBRIEL_SIDERA.read_text()
    secoes = re.findall(r"^\[output\.([^\]]+)\]", txt, re.M)
    conectadas = {n for n, _ in _drm_conectadas()}
    feito = []
    if SAIDA not in secoes:
        velha = next((s for s in secoes if s not in conectadas), None)
        if velha is None:
            return ""
        txt = re.sub(r"^\[output\." + re.escape(velha) + r"\]", f"[output.{SAIDA}]", txt, count=1, flags=re.M)
        ok, out = _gravar_umbriel(txt, set())
        if not ok:
            return f"tela: {out}"
        _instalacao_definir("SAIDA", SAIDA)
        feito.append(f"configuração da tela passou de {velha} para {SAIDA}")
    bloco = re.search(r"^\[output\." + re.escape(SAIDA) + r"\][^\[]*", UMBRIEL_SIDERA.read_text(), re.M)
    if bloco and not re.search(r"^\s*scale\s*=", bloco.group(0), re.M):
        v = escala_sugerida(SAIDA)
        if abs(v - 1.0) > 0.001:
            txt = _toml_definir(UMBRIEL_SIDERA.read_text(), f"output.{SAIDA}", "scale", str(v), MARCA_TELA)
            ok, out = _gravar_umbriel(txt, {"scale"})
            feito.append(f"escala {pct(v)} pela densidade da tela" if ok else f"escala: {out}")
    if feito:
        msg = commit("Tela interna: " + "; ".join(feito))
        avisar("Sidera: tela", "; ".join(feito).capitalize() + ". Mude em App → Tela e escala.")
        return msg
    return ""


def _instalacao_definir(chave: str, valor: str) -> None:
    arq = CFG / "sidera" / "instalacao.conf"
    try:
        txt = arq.read_text()
    except OSError:
        return
    novo, n = re.subn(rf'^{chave}=.*$', f'{chave}="{valor}"', txt, flags=re.M)
    arq.write_text(novo if n else txt.rstrip("\n") + f'\n{chave}="{valor}"\n')


def checar_no_login() -> None:
    """Autostart: tela interna, perfil do notebook + checagem; se algo quebrou, notificação com o botão de restaurar."""
    try:
        tela_garantir()
    except Exception as e:                            # nunca impede o resto
        avisar("Sidera: tela", f"erro ao ver a tela: {e}")
    try:
        perfil_no_login()
    except Exception as e:                            # nunca impede o resto
        avisar("Sidera: perfil", f"erro ao ver o perfil: {e}")
    ok, msg = checar_apos_atualizacao()
    if ok:
        return
    ok2, out = run("notify-send", "-u", "critical", "-a", "Sidera", "-A", "restaurar=" + sl.tr("Restaurar último funcionando"),
                   "-A", "app=" + sl.tr("Abrir diagnóstico"), "-w", sl.tr("Sidera: algo quebrou"), sl.tr(msg), timeout=3600)
    if out.strip() == "restaurar":
        ok3, m = restaurar_ultimo_funcionando()
        avisar("Sidera", m if ok3 else f"não deu para restaurar: {m}")
    elif out.strip() == "app":
        abrir(str(PROGRAMAS / "sidera-app"), "sobre")


if __name__ == "__main__" and len(sys.argv) == 2 and sys.argv[1] == "checar-login":
    checar_no_login()


# ================================================================ explicações curtas ("Saiba mais" → Ajuda do app)
EXPLICA = {
    "nq_versao": "Só tinta e papel, ou a paleta em uso. A Vésper não muda de cor.",
    "nq_destaque": "A cor do item ativo, na Colorida. Dourado não muda com a paleta.",
    "nq_reticula": "Os pontinhos de quadrinho na lua, nos quadros e no equalizador.",
    "nq_cantos": "Barra, painéis, janelas e avisos.",
    "nq_barra": "O corte dos dois blocos claros da barra.",
    "nq_pos": "Borda da tela onde a barra fica.",
    "nq_contorno": "Uma linha clara em volta dela, para destacar do fundo nos papéis do Nanquim.",
    "nq_u_barra": "A barra do estilo, no lugar da barra e da dock do Sidera.",
    "nq_u_paineis": "Central, painéis e avisos com traço grosso e fundo liso.",
    "nq_u_launcher": "Launcher, ações rápidas e ajuda de atalhos.",
    "nq_u_janelas": "Cantos, borda, sombra e desfoque. O que você mudar em Janelas fica guardado só para o Nanquim.",
    "nq_widgets": "Relógio, música, citação e GIF da área de trabalho. De fábrica, o Nanquim os esconde.",
    **{f"nq_v_{p}": "Use Preto e branco ou Colorida só aqui, diferente do resto." for p in ("launcher", "musica", "papeis", "bloqueio")},
    "nq_u_musica": "O clique na música da barra abre a janela com o disco e o equalizador.",
    "nq_u_papeis": "Papel de parede próprio do estilo e o seletor em faixas.",
    **{f"nq_bl_q{i}": "Escolher algo que já está em outro quadro troca os dois de lugar." for i in (1, 2, 3, 4)},
    "nq_bl_centro": "Atrás da hora e da senha. O papel de parede é o da aparência Sidera; no Preto e branco, ele fica sem cor.",
    "nq_bl_hora": "A hora grande no centro.",
    "nq_bl_data": "O dia da semana e a data, embaixo da hora.",
    "nq_bl_oculto": "Mostra só o nome do app e quantas chegaram.",
    "nq_u_bloqueio": "A tela de bloqueio em quadros de mangá.",
    "idioma": "Muda os textos do app, do menu no terminal e das outras ferramentas. O que ainda não foi traduzido aparece em português.",
    "atu_seguranca": "Correções urgentes do Fedora",
    "atu_sistema": "Pacotes e kernel do Fedora",
    "atu_noctalia": "Barra, painéis e menus, já testados no Sidera",
    "atu_sidera": "Temas, apps e novidades do projeto",
    "atu_apps": "Programas instalados pelo Flathub",
    "atu_ponto": "Guarda o sistema antes de atualizar, para poder voltar",
    "atu_icone": "Mostra quantas atualizações estão esperando",
    "atu_vesper": "Ela aparece no pop-up para avisar",
    "z_cores": "O Zen segue a paleta em uso. Desligado, ficam as cores do próprio Zen.",
    "z_fonte": "Outfit nas abas, nos menus e na barra de endereço. Os sites não mudam.",
    "z_inicio": "A página do Sidera aparece ao abrir o Zen e no botão de início.",
    "z_nova": "Ctrl+T abre a página do Sidera, com o cursor pronto para digitar.",
    "z_lateral": "Onde ficam as abas. “Some sozinha” volta ao encostar o mouse na borda.",
    "z_vidro": "Quanto o papel de parede aparece atrás da barra lateral. 0 = cor sólida.",
    "z_cantos": "Raio dos cantos do site dentro da janela. A borda e o brilho da janela ficam em Janelas.",
    "z_igual": "Usa o mesmo raio escolhido em Janelas e acompanha quando ele mudar.",
    "z_visual": "Aba ativa em azul translúcido e busca flutuante no centro.",
    "borda": "Linha colorida em volta de cada janela; a da janela em foco usa a cor de destaque da paleta.",
    "borda_ext": "Contorno fino por fora da borda, para separar janelas de fundo parecido. 0 = sem contorno.",
    "brilho": "Efeito de luz na borda da janela em foco: fixo ou pulsando devagar (shader do Umbriel).",
    "brilho_int": "Quanto o brilho aparece. Baixo = discreto.",
    "cantos": "Raio dos cantos das janelas. 0 = cantos retos.",
    "espaco": "Distância entre janelas lado a lado e até a borda da tela.",
    "inativas": "Transparência das janelas fora de foco. 100% = todas opacas.",
    "sombra": "Sombra atrás das janelas.",
    "sombra_tam": "Quanto a sombra se espalha.",
    "desfoque": "Fundo desfocado atrás de janelas e painéis transparentes (efeito vidro). Gasta um pouco de GPU.",
    "animacoes": "Liga ou desliga todas as animações de janela e de área.",
    "velocidade": "Rapidez das animações (a mola do Umbriel).",
    "abrir": "Como a janela aparece ao abrir.",
    "fechar": "Como a janela some ao fechar.",
    "trocar_area": "Movimento ao trocar de área de trabalho (vertical, como as áreas).",
    "comportamento": "O que os widgets fazem quando há janelas: ficar atrás, sumir com janela maximizada, "
                     "ou só aparecer no Super+D.",
    "w_sistema": "Gráfico de CPU e memória na área de trabalho.",
    "estilo_sistema": "Vidro = fundo translúcido e desfocado; Sólido = fundo opaco; Só texto = sem fundo.",
    "w_musica": "Mostra a música tocando, com capa e controles.",
    "musica_tamanho": "Compacto (uma linha), médio (com capa) ou grande (capa e visualizador).",
    "estilo_musica": "Vidro, sólido ou só texto.",
    "w_frase": "Uma frase e o autor na área de trabalho.",
    "estilo_frase": "Vidro, sólido ou só texto.",
    "w_gif": "Um GIF ou imagem fixa na área de trabalho.",
    "estilo_gif": "Vidro, sólido ou sem fundo.",
    "b_altura": "Altura da barra do topo, em pixels.",
    "b_fonte": "Tamanho do texto da barra (1,0 = normal).",
    "b_capsula": "Transparência das cápsulas que agrupam os itens da barra.",
    "b_pos": "Borda da tela onde a barra fica.",
    "b_esconder": "A barra some e volta quando o mouse chega na borda.",
    "n_pos": "Canto da tela onde aparecem as notificações.",
    "n_tempo": "Segundos até a notificação sumir sozinha (fica no histórico).",
    "n_largura": "Largura do cartão da notificação.",
    "n_max": "Limite de notificações na tela ao mesmo tempo.",
    "n_app": "Mostra o nome do app que mandou a notificação.",
    "n_acoes": "Mostra os botões que o app oferece (Responder, Abrir…).",
    "n_som": "Toca um som a cada notificação.",
    "c_largura": "Largura do painel da Central de controle (600 px é o mínimo).",
    "c_lateral": "Barra lateral de abas da Central: só ícones, ícones e nomes, ou nenhuma.",
    "c_sessao": "Botão de desligar/sair no topo da Central.",
    "c_visual": "Barras animadas do áudio na aba de mídia.",
    "c_aba_media": "Música e vídeo tocando, com controles.",
    "c_aba_audio": "Volume e saída/entrada de som por app.",
    "c_aba_monitor": "Slider do brilho da tela (e resolução). É o único lugar da Central com o brilho.",
    "c_aba_network": "Wi-Fi, redes salvas e VPN.",
    "c_aba_bluetooth": "Aparelhos Bluetooth.",
    "c_aba_notifications": "Histórico de notificações.",
    "c_aba_power": "Bateria, saúde da bateria e perfil de energia.",
    "c_aba_system": "Uso de CPU, memória e temperatura.",
    "c_aba_weather": "Previsão do tempo (precisa da localização nas Configurações do Noctalia).",
    "c_aba_calendar": "Calendário do mês e eventos.",
    "c_aba_screen_time": "Tempo de uso por app (só aparece com o Tempo de tela ligado nas Configurações do Noctalia).",
    "c_atalho_1": "Botão 1 da aba Início.",
    "c_atalho_2": "Botão 2 da aba Início.",
    "c_atalho_3": "Botão 3 da aba Início.",
    "c_atalho_4": "Botão 4 da aba Início.",
    "c_atalho_5": "Botão 5 da aba Início.",
    "c_atalho_6": "Botão 6 da aba Início.",
    "m_politica": "Prévia de fotos, vídeos e PDFs no Luciole. Desligadas = só ícones (mais leve).",
    **{i[0]: i[5] for _, _, itens in ARQUIVOS.values() for i in itens},
    "arq_cores": "O Luciole acompanha a paleta escolhida em Aparência. Desligado, usa as cores próprias dele.",
    "pip_canto": "Onde o vídeo do navegador aparece ao ser destacado.",
    "pip_tam": "Parte da tela que o vídeo destacado ocupa ao abrir.",
    "pip_areas": "O vídeo destacado acompanha você ao trocar de área.",
    "pip_foco": "Desligado, ele abre sem tirar você do que está digitando.",
    "cast_cor": "Cor em volta da janela que está sendo compartilhada ou gravada. Só você vê.",
    "gal_menu": "No Luciole: botão direito → Scripts → Editar na Galeria.",
    "gal_zoom": "Quanto aproximar com dois cliques ou com a tecla Z.",
    "gal_lado": "Na grade da Galeria. Lá dentro, Ctrl e a roda do mouse também mudam.",
    "gal_sub": "A aba Fotos mostra também o que está nas pastas de dentro.",
    "gal_seg": "Tempo de cada foto em “Reproduzir tudo”.",
    "gal_mudo": "Vídeos e áudios abrem no mudo; X liga o som.",
    "gal_foto": "Formato já escolhido ao editar uma foto. Dá para trocar na hora.",
    "gal_video": "Formato já escolhido ao editar um vídeo. Dá para trocar na hora.",
    "gal_audio": "Formato já escolhido ao editar um áudio. Dá para trocar na hora.",
    "gal_qualidade": "Alta gera arquivos grandes; Menor serve para mandar por mensagem.",
    "m_cache": "Passou disso, as miniaturas mais antigas são apagadas.",
    "m_limite": "Fotos e PDFs maiores que isto ficam sem miniatura. Vídeo e áudio não têm limite.",
    "osd_brilho": "Mostra a barrinha de brilho no topo da tela ao usar as teclas Fn de brilho.",
    "vf_inicio": "Vésper animada, o fastfetch ou nada ao abrir o terminal. Vésper e Nada valem em qualquer terminal. Precisa do vesper-fetch.",
    "vf_ctrl_l": "O mesmo para o Ctrl+L. Roupa, tamanho e GIF ou ASCII: comando vesper-fetch menu.",
    "vf_continua": "A Vésper não para de se mexer. No Kitty o prompt fica livre; nos outros terminais, qualquer tecla encerra.",
    "vf_segundos": "Só com a animação contínua desligada: depois desse tempo ela fica parada na tela.",
    "ff_abrir": "Mostra o fastfetch (logo e dados do sistema) ao abrir uma janela ou aba nova do Kitty.",
    "ff_ctrl_l": "Ctrl+L limpa o terminal e mostra o fastfetch; desligado, só limpa.",
    "prompt": "Visual do prompt (starship). O seu EDU BLUE fica guardado; os outros são presets oficiais.",
    "zonas": "Arrastar uma janela até a borda ou o canto da tela a encaixa ali.",
    "z_top": "O que acontece ao soltar a janela na borda de cima.",
    "z_left": "O que acontece ao soltar a janela na borda esquerda.",
    "z_right": "O que acontece ao soltar a janela na borda direita.",
    "z_bottom": "O que acontece ao soltar a janela na borda de baixo.",
    "z_top_left": "O que acontece ao soltar a janela no canto superior esquerdo.",
    "z_top_right": "O que acontece ao soltar a janela no canto superior direito.",
    "z_bottom_left": "O que acontece ao soltar a janela no canto inferior esquerdo.",
    "z_bottom_right": "O que acontece ao soltar a janela no canto inferior direito.",
    "arrastando": "Transparência da janela enquanto você arrasta.",
    "modelo": "Formato físico do teclado. ABNT2 é o brasileiro, com a tecla / ? ao lado do Shift direito. "
              "Vale para todos os teclados; um externo diferente ganha o seu em Teclados conhecidos.",
    "atraso": "Tempo segurando uma tecla até ela começar a repetir.",
    "taxa": "Quantas vezes por segundo a tecla repete.",
    "numlock": "Liga o Num Lock ao entrar na sessão.",
    "toque": "Um toque no touchpad vale um clique.",
    "arrastar": "Toque duplo e segurar arrasta.",
    "natural_tp": "Rolagem como no celular (o conteúdo segue o dedo).",
    "digitando": "Ignora o touchpad enquanto você digita.",
    "vel_tp": "Velocidade do ponteiro no touchpad.",
    "natural_mouse": "Rolagem invertida também no mouse.",
    "vel_mouse": "Velocidade do ponteiro do mouse.",
    "fonte_kitty": "Tamanho do texto no terminal.",
    "opac_kitty": "Transparência do fundo do terminal.",
    "familia_kitty": "Fonte do terminal (só fontes monoespaçadas). Vale em janelas novas.",
    "margem_kitty": "Espaço entre o texto e a borda da janela do terminal.",
    "cursor_kitty": "Formato do cursor de texto.",
    "historico_kitty": "Quantas linhas antigas dá para rolar para cima.",
    "passo_volume": "Quanto o volume muda a cada toque nas teclas de volume.",
    "passo_brilho": "Quanto o brilho muda a cada toque nas teclas de brilho.",
    "caps": "O que a tecla Caps Lock faz.",
    "luz_scroll": "Para teclados cuja luz acende pela luz do Scroll Lock (comum nos teclados gamer USB). "
                  "Ligado: a luz acende sozinha ao conectar e a tecla Scroll Lock liga e desliga.",
    "alttab_area": "Alt+Tab mostra só as janelas da área atual.",
    "super_area": "Super sozinho mostra só as janelas da área atual.",
    "super_d": "O que o Super+D faz: área de trabalho, widgets, ou os dois.",
    "pasta_fotos": "Onde as capturas de tela são salvas.",
    "formato_foto": "PNG guarda a imagem sem perda; JPG faz arquivos menores.",
    "qualidade_jpg": "Só para JPG: mais alto = melhor imagem e arquivo maior.",
    "copiar_foto": "Depois da captura, a imagem vai para a área de transferência (Ctrl+V cola).",
    "salvar_foto": "Depois da captura, a imagem é salva na pasta das capturas.",
    "notificar_foto": "Depois da captura, um aviso com miniatura e os botões Abrir, Pasta e Editar.",
    "cursor_captura": "Valor inicial do botão do cursor na barra da captura (fotos e vídeos).",
    "menu_antigo": "Ligado: o Print volta a abrir a lista antiga (rofi) no lugar da tela de captura.",
    "audio_grav": "O áudio que vem marcado ao trocar para Vídeo (a captura lembra a última escolha).",
    "pasta_grav": "Onde as gravações de tela são salvas.",
    "fps_grav": "Quadros por segundo das gravações.",
    "qualidade_grav": "Qualidade do vídeo (mais alta = arquivo maior).",
    "largura": "Largura do launcher (Super sozinho → Ctrl+Espaço), em % da tela.",
    "fonte_rofi": "Tamanho do texto no launcher.",
    "quente": "Canto superior esquerdo: encostar o mouse ali abre a visão geral de todas as áreas.",
    "quente_atraso": "Tempo com o mouse no canto até abrir (evita abrir sem querer).",
    "escurecer": "Deixa as outras janelas mais escuras, para destacar a que você usa. 0 = desligado.",
    "titulo": "Barra com nome e botões desenhada pelo Umbriel. Muitos apps já têm a própria: em todas, eles ficam com duas.",
    "titulo_alt": "Altura da barra de título do Umbriel.",
    "titulo_lado": "De que lado ficam fechar, maximizar e minimizar.",
    "brilho_alcance": "Até onde a luz se espalha em volta da janela.",
    "brilho_todas": "Desligado, só a janela em foco brilha. Ligado, gasta mais GPU.",
    "v_raio": "Quanto o fundo fica borrado atrás do vidro.",
    "v_passes": "Mais passes = borrado mais liso e mais trabalho para a GPU.",
    "v_luz": "Abaixo de 1 escurece o vidro; acima, clareia.",
    "v_contraste": "Diferença entre claro e escuro atrás do vidro.",
    "v_cor": "Cores mais vivas ou mais apagadas atrás do vidro. 0 = cinza.",
    "v_grao": "Textura fina, como vidro jateado. Evita faixas na cor.",
    "sombra_y": "Positivo joga a sombra para baixo, como luz vinda de cima.",
    "sombra_x": "Positivo joga a sombra para a direita.",
    "balanco": "Em 1 a janela chega e para. Menos que isso, passa um pouco e volta, como uma mola.",
    "a_mover": "Deslizar até o lugar novo ao encaixar ou mover pelo teclado.",
    "a_tamanho": "Crescer e encolher aos poucos.",
    "a_minimizar": "Movimento ao minimizar e restaurar.",
    "a_area": "Desligado, a área nova aparece de uma vez.",
    "a_visao": "Movimento ao abrir e fechar a visão geral.",
    "a_menus": "Também anima o launcher e os painéis. O Noctalia já anima os dele: pode ficar duplicado.",
    "a_elastica": "A janela balança enquanto você arrasta, com uma física de mola.",
    "a_dialogo": "Destaca a janelinha de \"Salvar como\" e parecidas.",
    "vg_zoom": "Tamanho de cada área na visão geral.",
    "vg_titulos": "Nome embaixo de cada janela na visão geral.",
    "vg_fechar": "Dá para fechar janelas sem sair da visão geral.",
    "vg_faixa": "No Super sozinho, mostra as áreas para pular ou soltar janelas.",
    "vg_papel": "Desligado, cada área fica com uma cor lisa.",
    "vg_desfoque": "Papel de parede borrado atrás das áreas.",
    "foco_mouse": "Clique é o jeito comum. Ao passar o mouse, o foco muda sem clicar.",
    "foco_sobe": "Só vale com o foco pelo mouse.",
    "foco_espera": "Evita que as janelas pulem para a frente enquanto o mouse só passa.",
    "foco_pedido": "Desligado, um app não rouba o teclado enquanto você digita em outro.",
    "cur_tam": "Tamanho do ponteiro. Apps já abertos podem precisar reabrir.",
    "cur_digitar": "O ponteiro some ao digitar e volta ao mexer o mouse.",
    "cur_parado": "Some depois desse tempo sem mexer.",
    "cur_efeito": "Efeito de luz do Umbriel no ponteiro. Gasta GPU enquanto ele se move.",
    "cur_foco": "Ao trocar de janela pelo teclado, o ponteiro vai junto.",
    "rol_tp": "1 = normal. Menos = mais devagar.",
    "rol_mouse": "1 = normal. Quanto cada giro da roda anda.",
    "acel_tp": "Constante: a mesma distância do dedo dá sempre a mesma distância na tela.",
    "acel_mouse": "Constante é a preferida em jogos.",
    "tp_clique": "Dois dedos = botão direito, três = meio; ou cantos de baixo do touchpad.",
    "tp_rolar": "Com dois dedos, ou deslizando um dedo na borda direita.",
    "tp_trava": "Se o arrasto termina ao tirar o dedo ou espera você continuar.",
    "tp_externo": "O touchpad para quando há um mouse conectado.",
    "canhoto": "O botão direito passa a ser o principal.",
    "colar_meio": "O botão do meio cola o último texto selecionado.",
    "b_relogio": "O que o relógio da barra mostra.",
    "b_margem": "0 = barra encostada na borda.",
    "b_pontas": "Espaço vazio nas duas pontas da barra.",
    "b_esp": "Distância entre as cápsulas.",
    "b_contorno": "Linha em volta de cada cápsula. 0 = sem linha.",
    "b_cap_alt": "Quanto da altura da barra a cápsula ocupa.",
    "b_fundo": "0% = só as cápsulas aparecem.",
    "b_raio": "Só aparece com o fundo da barra visível.",
    "b_sombra": "Sombra embaixo da barra. Só aparece com o fundo visível.",
    "b_peso": "Letra mais fina ou mais grossa.",
    "b_dicas": "Mostra uma explicação ao deixar o mouse em cima do item.",
    "b_realce": "O item clareia ao passar o mouse.",
    "b_esperta": "Vale com Esconder sozinha: a barra fica visível enquanto nada encosta nela.",
    "b_reserva": "Desligado, as janelas passam por baixo da barra.",
    "d_ligada": "Desligada no Sidera: a barra e o Super já mostram os apps.",
    "d_pos": "Borda da tela onde a dock fica.",
    "d_icone": "Tamanho de cada ícone.",
    "d_esconder": "Some e volta quando o mouse chega na borda.",
    "d_ampliar": "Os ícones crescem perto do mouse.",
    "d_escala": "Tamanho do ícone ampliado (1 = não cresce).",
    "d_fundo": "Transparência do fundo da dock.",
    "d_raio": "Arredondamento do fundo.",
    "d_margem": "0 = encostada na borda.",
    "d_esp": "Distância entre os ícones.",
    "d_abertos": "Desligado, só os fixados aparecem.",
    "d_pontos": "Um ponto por janela aberta.",
    "d_esperta": "Vale com Esconder sozinha: só some se uma janela encostar.",
    "d_reserva": "Desligado, as janelas passam por baixo.",
    "d_botao": "Ícone que abre o launcher do Noctalia (não o do Sidera).",
    "p_transp": "Vidro mostra o fundo desfocado; sólida é a mais legível.",
    "p_cantos": "1 = normal, 0 = retos.",
    "p_anim": "Movimento ao abrir e fechar painéis.",
    "p_vel": "1 = velocidade original; mais = mais rápido.",
    "p_fonte": "Só o texto dos painéis. O tamanho geral fica em Tela e escala.",
    "p_central": "Saindo da barra ou solta no meio da tela.",
    "p_sessao": "Saindo da barra ou solto no meio da tela.",
    "p_bordas": "Linha fina em volta dos painéis.",
    "p_sombra": "Sombra de painéis e menus.",
    "p_contraste": "Textos e bordas mais fortes.",
    "p_tela": "Cantos pretos arredondados nas pontas da tela.",
    "p_tela_raio": "Tamanho desse arredondamento.",
    "o_ligado": "Desligado, nenhum desses avisos aparece.",
    "o_pos": "Lugar da tela.",
    "o_tempo": "Segundos até sumir.",
    "o_escala": "1 = normal.",
    "o_fundo": "Transparência do cartão.",
    "o_forma": "Barra deitada ou em pé.",
    "o_volume": "Mostra um aviso curto quando isso muda.",
    "o_volume_input": "Mostra um aviso curto quando isso muda.",
    "o_lock_keys": "Mostra um aviso curto quando isso muda.",
    "o_keyboard_layout": "Mostra um aviso curto quando isso muda.",
    "o_keyboard_backlight": "Mostra um aviso curto quando isso muda.",
    "o_media": "Mostra um aviso curto quando isso muda.",
    "o_wifi": "Mostra um aviso curto quando isso muda.",
    "o_bluetooth": "Mostra um aviso curto quando isso muda.",
    "o_power_profile": "Mostra um aviso curto quando isso muda.",
    "o_nightlight": "Mostra um aviso curto quando isso muda.",
    "o_dnd": "Mostra um aviso curto quando isso muda.",
    "o_privacy": "Mostra um aviso curto quando isso muda.",
    "at_estilo": "Carrossel, grade ou lista curta.",
    "at_recente": "Um Alt+Tab rápido volta para a janela anterior.",
    "at_nome": "Título embaixo da janela.",
    "at_icone": "Ícone do app sobre a miniatura.",
    "at_conta": "Número de janelas abertas.",
    "w_transicao": "Efeito ao trocar de imagem.",
    "w_duracao": "Quanto a transição demora.",
    "w_preencher": "Quando a imagem não tem o formato da tela.",
    "w_auto": "Muda de imagem sozinho, usando a pasta de papéis de parede.",
    "w_minutos": "Tempo entre uma imagem e outra.",
    "w_ordem": "Sorteada ou pelo nome do arquivo.",
    "w_cheia": "Não troca durante jogos e vídeos.",
    "lz_forcar": "Liga a cor quente até você desligar.",
    "lz_noite": "4000 é o normal. Perto de 2000 fica bem laranja.",
    "lz_dia": "6500 é a cor natural da tela.",
    "i_bloquear": "Pede a senha depois de um tempo sem uso.",
    "i_bloquear_min": "Minutos sem mexer até bloquear.",
    "i_tela": "Economiza bateria. Qualquer toque acende.",
    "i_tela_min": "Minutos sem mexer até apagar.",
    "i_suspender": "Bloqueia e põe o computador para dormir.",
    "i_suspender_min": "Minutos sem mexer até dormir.",
    "i_aviso": "A tela escurece aos poucos; mexer no mouse cancela.",
    "bl_janelas": "Mostra as janelas borradas no lugar da imagem. Formas e cores ainda dão para notar.",
    "bl_desfoque": "Quanto o fundo fica borrado (com a opção acima).",
    "bl_tinta": "Escurece o fundo para o relógio aparecer melhor.",
    "bl_quieto": "Nada toca nem aparece enquanto está bloqueado.",
    "bl_carencia": "Segundos em que mexer no mouse desbloqueia sem senha. 0 = sempre pede.",
    "bl_suspender": "Recomendado: a senha é pedida ao acordar.",
    "s_ligado": "Liga ou desliga todos os efeitos.",
    "s_volume": "Só dos efeitos, não do computador.",
    "s_notif": "Som quando chega uma notificação.",
    "s_teclas": "Um clique ao mudar o volume.",
    "s_foto": "Som da câmera na captura do Noctalia.",
    "s_energia": "Som ao conectar e tirar o carregador.",
    "s_alem": "Aumenta além do máximo. Pode distorcer o som.",
    "n_fundo": "Transparência do cartão.",
    "n_escala": "1 = normal.",
    "n_juntar": "Várias do mesmo app viram uma pilha.",
    "n_tempo_barra": "Linha que mostra quanto falta para sumir.",
    "n_borda": "Linha fina em volta do cartão.",
    "n_nova": "Ligado, a mais nova entra perto da borda e empurra as outras.",
    "n_hist": "Limpa sozinho o que é antigo na Central.",
    "n_x": "Afasta da lateral da tela.",
    "n_y": "Afasta da borda de cima ou de baixo.",
    "abas_kitty": "Desenho das abas do terminal.",
    "abas_lado": "Em cima ou embaixo da janela.",
    "pisca_kitty": "Cursor de texto parado ou piscando.",
    "rastro_kitty": "O cursor deixa um rastro ao pular longe.",
    "linha_kitty": "Mais espaço entre as linhas, mais fácil de ler.",
    "apagar_kitty": "Apaga o texto das divisões que você não está usando.",
    "copiar_kitty": "Selecionar com o mouse já copia.",
    "fechar_kitty": "Evita fechar sem querer um comando em andamento.",
    "sino_kitty": "O bipe do terminal.",
    "rofi_linhas": "Quantos itens aparecem sem rolar.",
    "rofi_banner": "Altura da imagem do topo.",
    "rofi_colunas": "Uma lista ou várias colunas.",
    "rofi_icone": "Tamanho dos ícones dos apps.",
    "rofi_cantos": "Arredondamento da janela do launcher.",
    "g3_up": "Deslizar 3 dedos para cima.",
    "g3_down": "Deslizar 3 dedos para baixo.",
    "g3_left": "Deslizar 3 dedos para a esquerda.",
    "g3_right": "Deslizar 3 dedos para a direita.",
    "g4_up": "Deslizar 4 dedos para cima.",
    "g4_down": "Deslizar 4 dedos para baixo.",
    "g4_left": "Deslizar 4 dedos para a esquerda.",
    "g4_right": "Deslizar 4 dedos para a direita.",
    "quente_top_right": "O que acontece ao encostar o mouse no canto superior direito.",
    "quente_top_right_atraso": "Tempo com o mouse no canto até acontecer.",
    "quente_bottom_left": "O que acontece ao encostar o mouse no canto inferior esquerdo.",
    "quente_bottom_left_atraso": "Tempo com o mouse no canto até acontecer.",
    "quente_bottom_right": "O que acontece ao encostar o mouse no canto inferior direito.",
    "quente_bottom_right_atraso": "Tempo com o mouse no canto até acontecer.",
}

# Padrão do Sidera, para "voltar ao padrão" e para os estilos prontos. Fora: pastas, atalhos da Central e o que é de cada aparelho.
PADRAO = {
    "nq_versao": "pb", "nq_destaque": "dourado", "nq_reticula": "forte", "nq_cantos": "retos", "nq_barra": "inclinada", "nq_pos": "top", "nq_contorno": False,
    "nq_bl_q1": "clima", "nq_bl_q2": "sistema", "nq_bl_q3": "avisos", "nq_bl_q4": "musica", "nq_bl_centro": "lua", "nq_bl_hora": True, "nq_bl_data": True, "nq_bl_oculto": True,
    "nq_u_barra": True, "nq_u_paineis": True, "nq_u_launcher": True, "nq_u_janelas": True, "nq_widgets": False,
    "nq_v_launcher": "igual", "nq_v_musica": "igual", "nq_v_papeis": "igual", "nq_v_bloqueio": "igual", "nq_u_musica": True, "nq_u_papeis": True, "nq_u_bloqueio": True,
    "idioma": "pt", "borda": 2, "cantos": 10, "espaco": 12, "inativas": 0.92, "escurecer": 0.0, "borda_ext": 0, "titulo": "off",
    "titulo_alt": 28, "titulo_lado": "right", "brilho": "", "brilho_int": 1.2, "brilho_alcance": 48, "brilho_todas": False,
    "desfoque": True, "v_raio": 5, "sombra": True, "sombra_tam": 22, "v_passes": 2, "v_luz": 0.9, "v_contraste": 0.9,
    "v_cor": 1.1, "v_grao": 0.02, "sombra_y": 4, "sombra_x": 0, "animacoes": True, "velocidade": "520", "balanco": 1.0,
    "abrir": "popin", "fechar": "popin", "trocar_area": "slide", "a_mover": True, "a_tamanho": True, "a_minimizar": True,
    "a_area": True, "a_visao": True, "a_menus": False, "a_elastica": False, "a_dialogo": 0.3, "vg_zoom": 0.5,
    "vg_titulos": True, "vg_fechar": True, "vg_faixa": True, "vg_papel": True, "vg_desfoque": True, "foco_mouse": "off",
    "foco_sobe": True, "foco_espera": 0, "foco_pedido": False, "quente": "overview-open", "quente_atraso": 200,
    "quente_top_right": "", "quente_top_right_atraso": 500, "quente_bottom_left": "", "quente_bottom_left_atraso": 500,
    "quente_bottom_right": "", "quente_bottom_right_atraso": 500, "cur_tam": 24, "cur_digitar": True, "cur_parado": 0,
    "cur_efeito": "", "cur_foco": False, "g3_up": "workspaces", "g3_down": "workspaces", "g3_left": "workspaces",
    "g3_right": "workspaces", "g4_up": "overview", "g4_down": "overview_spread", "g4_left": "none", "g4_right": "none",
    "comportamento": "atras", "w_sistema": False, "estilo_sistema": "vidro", "w_musica": True, "musica_tamanho": "medio",
    "estilo_musica": "vidro", "w_frase": True, "estilo_frase": "texto", "w_gif": True, "estilo_gif": "texto",
    "b_altura": 42, "b_fonte": 1.0, "b_capsula": 0.72, "b_pos": "top", "b_esconder": False,
    "b_relogio": "{:%a %d %b • %H:%M}", "b_margem": 8, "b_pontas": 12, "b_esp": 6, "b_contorno": 1.0, "b_cap_alt": 0.86,
    "b_fundo": 0.0, "b_raio": 0, "b_sombra": False, "b_peso": "500", "b_dicas": True, "b_realce": True, "b_esperta": False,
    "b_reserva": True, "d_ligada": False, "d_pos": "bottom", "d_icone": 48, "d_esconder": False, "d_ampliar": True,
    "d_escala": 1.45, "d_fundo": 0.88, "d_raio": 16, "d_margem": 0, "d_esp": 6, "d_abertos": True, "d_pontos": False,
    "d_esperta": False, "d_reserva": True, "d_botao": "none", "p_transp": "glass", "p_cantos": 1.0, "p_anim": True,
    "p_vel": 1.3, "p_fonte": 1.0, "p_central": "attached", "p_sessao": "attached", "p_bordas": True, "p_sombra": 0.4,
    "p_contraste": False, "p_tela": False, "p_tela_raio": 32, "o_ligado": True, "o_pos": "top_center", "o_tempo": 1.4,
    "o_escala": 1.0, "o_fundo": 0.97, "o_forma": "horizontal", "o_volume": True, "o_volume_input": True,
    "o_lock_keys": True, "o_keyboard_layout": True, "o_keyboard_backlight": True, "o_media": True, "o_wifi": True,
    "o_bluetooth": True, "o_power_profile": True, "o_nightlight": True, "o_dnd": True, "o_privacy": True,
    "at_estilo": "carousel", "at_recente": False, "at_nome": True, "at_icone": True, "at_conta": True,
    "w_transicao": "fade", "w_duracao": 0.9, "w_preencher": "crop", "w_auto": False, "w_minutos": 30, "w_ordem": "random",
    "w_cheia": False, "lz_forcar": False, "lz_noite": 4000, "lz_dia": 6500, "i_bloquear": False, "i_bloquear_min": 5,
    "i_tela": False, "i_tela_min": 6, "i_suspender": False, "i_suspender_min": 15, "i_aviso": 2.0, "bl_janelas": False,
    "bl_desfoque": 0.5, "bl_tinta": 0.0, "bl_quieto": False, "bl_carencia": 0, "bl_suspender": True, "s_ligado": True,
    "s_volume": 0.5, "s_notif": True, "s_teclas": True, "s_foto": True, "s_energia": True, "s_alem": False,
    "n_pos": "top_right", "n_tempo": 8, "n_largura": 360, "n_max": 0, "n_app": True, "n_acoes": True, "n_som": True,
    "n_fundo": 0.72, "n_escala": 1.0, "n_juntar": True, "n_tempo_barra": True, "n_borda": True, "n_nova": False,
    "n_hist": 0, "n_x": 20, "n_y": 8, "c_largura": 600, "c_lateral": "compact", "c_sessao": True, "c_visual": True,
    "c_aba_media": True, "c_aba_audio": True, "c_aba_monitor": True, "c_aba_network": True, "c_aba_bluetooth": True,
    "c_aba_notifications": True, "c_aba_power": False, "c_aba_system": False, "c_aba_weather": False,
    **{i[0]: str(i[4]) if isinstance(i[2], list) else i[4] for _, _, itens in ARQUIVOS.values() for i in itens},
    "arq_visao": "grid", "arq_ocultos": True, "arq_cores": True, "m_cache": 1024,
    "pip_canto": "bottom_right", "pip_tam": 0.28, "pip_areas": True, "pip_foco": False, "cast_cor": "#FF5C7AFF",
    "gal_menu": True, "gal_zoom": "real", "gal_lado": 170, "gal_sub": True, "gal_seg": 4, "gal_mudo": False, "gal_foto": "igual",
    "gal_video": "mp4", "gal_audio": "igual", "gal_qualidade": "boa",
    "c_aba_calendar": False, "c_aba_screen_time": False, "m_limite": 64, "vf_inicio": "original", "vf_ctrl_l": "original", "vf_continua": True, "vf_segundos": 60, "ff_abrir": True, "ff_ctrl_l": True,
    "prompt": "sidera", "zonas": True, "z_top": "maximize", "z_left": "region", "z_right": "region", "z_bottom": "none",
    "z_top_left": "region", "z_top_right": "region", "z_bottom_left": "region", "z_bottom_right": "region",
    "arrastando": 0.75, "atraso": 400, "taxa": 30, "numlock": True, "toque": True, "arrastar": True, "natural_tp": True,
    "digitando": True, "natural_mouse": False, "rol_tp": 1.0, "rol_mouse": 1.0, "acel_tp": "adaptive",
    "acel_mouse": "adaptive", "tp_clique": "clickfinger", "tp_rolar": "two_finger", "tp_trava": "off", "tp_externo": False,
    "canhoto": False, "colar_meio": True, "fonte_kitty": 12.0, "opac_kitty": 0.9, "familia_kitty": "JetBrains Mono",
    "margem_kitty": 14, "cursor_kitty": "beam", "historico_kitty": 20000, "abas_kitty": "powerline", "abas_lado": "top",
    "pisca_kitty": "0", "rastro_kitty": "0", "linha_kitty": "100%", "apagar_kitty": 1.0, "copiar_kitty": "no",
    "fechar_kitty": "0", "sino_kitty": "no", "passo_volume": 5, "passo_brilho": 5, "osd_brilho": True, "caps": "",
    "alttab_area": True, "super_area": True, "super_d": "workspace-toggle-show-desktop", "formato_foto": "png",
    "qualidade_jpg": 90, "copiar_foto": True, "salvar_foto": True, "notificar_foto": True, "cursor_captura": False,
    "menu_antigo": False, "audio_grav": "sistema", "fps_grav": "60", "qualidade_grav": "high", "largura": 46,
    "fonte_rofi": 11, "rofi_linhas": 6, "rofi_banner": 200, "rofi_colunas": 1, "rofi_icone": 26, "rofi_cantos": 16,
    "atu_seguranca": "automatica", "atu_sistema": "avisar", "atu_noctalia": "avisar", "atu_sidera": "avisar", "atu_apps": "avisar",
    "atu_ponto": True, "atu_icone": True, "atu_vesper": False,
    "z_cores": True, "z_fonte": True, "z_inicio": True, "z_nova": True, "z_lateral": "some", "z_vidro": 30, "z_igual": False, "z_cantos": 12, "z_visual": True,
}

# Itens que ficam em "Mais opções" no app (a TUI mostra todos) e quem depende de quem (apagado quando não faz efeito).
MAIS = set("""borda_ext titulo titulo_alt titulo_lado brilho_alcance brilho_todas v_passes v_luz v_contraste v_cor v_grao sombra_y sombra_x
    a_mover a_tamanho a_minimizar a_area a_visao a_menus a_elastica a_dialogo vg_faixa vg_papel vg_desfoque foco_espera foco_pedido cur_foco
    quente_top_right_atraso quente_bottom_left_atraso quente_bottom_right_atraso
    acel_tp acel_mouse tp_clique tp_rolar tp_trava tp_externo canhoto colar_meio
    b_contorno b_cap_alt b_fundo b_raio b_sombra b_peso b_dicas b_realce b_esperta b_reserva
    d_raio d_margem d_esp d_abertos d_pontos d_esperta d_reserva d_botao p_bordas p_sombra p_contraste p_tela p_tela_raio
    o_volume o_volume_input o_lock_keys o_keyboard_layout o_keyboard_backlight o_media o_wifi o_bluetooth o_power_profile o_nightlight o_dnd o_privacy
    at_nome at_icone at_conta w_ordem w_cheia lz_dia i_aviso bl_quieto bl_carencia bl_suspender s_teclas s_foto s_energia s_alem
    n_escala n_tempo_barra n_borda n_nova n_hist n_x n_y
    pisca_kitty rastro_kitty linha_kitty apagar_kitty copiar_kitty fechar_kitty sino_kitty rofi_colunas rofi_icone rofi_cantos m_cache
    arq_lembrar arq_ocultos_fim arq_reserva arq_previa_larg arq_lado_lista arq_lado_col arq_col_larg arq_expandir arq_nome arq_data arq_hora
    arq_leg_tam arq_leg_tipo arq_leg_data arq_emblemas arq_vaos arq_ir_aba arq_apagar_menu arq_recentes arq_medir arq_medir_max arq_caminho1
    arq_discos arq_rede arq_recente arq_status arq_abas arq_abas_meio arq_caminho arq_b_lateral arq_b_acima arq_b_busca arq_b_nova arq_b_ordem
    arq_b_visao arq_b_tarefas arq_menu_curto arq_menu_icones arq_fechar arq_titulo arq_ssd arq_parado
    arq_c_created arq_c_accessed arq_c_owner arq_c_group arq_c_permissions arq_c_location arq_c_items
    esc_inverter esc_ocultos esc_lado gal_mudo z_visual nq_v_launcher nq_v_musica nq_v_papeis nq_v_bloqueio""".split())
DEPENDE = {**{k: "brilho" for k in ("brilho_int", "brilho_alcance", "brilho_todas")},
           **{k: "desfoque" for k in ("v_raio", "v_passes", "v_luz", "v_contraste", "v_cor", "v_grao")},
           **{k: "sombra" for k in ("sombra_tam", "sombra_y", "sombra_x")},
           **{k: "animacoes" for k in ("velocidade", "balanco", "abrir", "fechar", "trocar_area", "a_mover", "a_tamanho", "a_minimizar",
                                       "a_area", "a_visao", "a_menus", "a_elastica")},
           **{k: "titulo" for k in ("titulo_alt", "titulo_lado")}, **{k: "foco_mouse" for k in ("foco_sobe", "foco_espera")},
           **{f"{k}_atraso": k for k in ("quente", "quente_top_right", "quente_bottom_left", "quente_bottom_right")},
           **{f"nq_v_{p}": f"nq_u_{p}" for p in ("launcher", "musica", "papeis", "bloqueio")}, "b_esperta": "b_esconder", "b_raio": "b_fundo", "b_sombra": "b_fundo", "p_vel": "p_anim", "p_tela_raio": "p_tela",
           "z_vidro": "z_cores", "z_visual": "z_cores", "z_cantos": "!z_igual", "w_minutos": "w_auto", "w_ordem": "w_auto", "w_cheia": "w_auto", "i_bloquear_min": "i_bloquear", "i_tela_min": "i_tela",
           "i_suspender_min": "i_suspender", "bl_desfoque": "bl_janelas", "vf_segundos": "!vf_continua",
           "arq_previa_larg": "arq_previa", "arq_medir_max": "arq_medir",
           **{k: "arq_lateral" for k in ("arq_lateral_larg", "arq_arvore", "arq_discos", "arq_rede", "arq_recente")}}
DEPENDE |= {i[0]: AJUSTES[g]["itens"][0][0] for g in ("dock", "osd", "sons") for i in AJUSTES[g]["itens"][1:]}
DEPENDE["d_escala"] = "d_ampliar"


def vale(ident: str, valores: dict) -> bool:
    """Falso quando a opção não faz efeito com a escolha atual (ex.: intensidade com o brilho desligado)."""
    if ident == "nq_destaque":                         # o Preto e branco não tem cor de destaque
        return "cor" in [v for k, v in valores.items() if k == "nq_versao" or k.startswith("nq_v_")] or "nq_versao" not in valores
    dono = DEPENDE.get(ident)
    if dono and dono.startswith("!"):                  # vale quando a outra está desligada
        return not valores.get(dono[1:], False)
    if dono and "=" in dono:                           # vale só com aquela escolha
        dono, qual = dono.split("=")
        return valores.get(dono, qual) == qual
    return dono is None or dono not in valores or valores[dono] not in (False, "", "off", 0, 0.0)


def explicacao(ident: str) -> str:
    return EXPLICA.get(ident, "")


def grupo_de(ident: str) -> str:
    return next((g for g, d in AJUSTES.items() if any(i[0] == ident for i in d["itens"])), "")


# Controles que não são de sc.AJUSTES (telas próprias): (grupo, âncora, rótulo, palavras, explicação).
# ------------------------------------------------------------------ digital (fprintd)
# Lógica da seção Digital (app e TUI). Leitura: arquivos legíveis por todos (/etc/pam.d) e fprintd.
# Escrita no sistema: só pelo ajudante root fixo (pkexec), que só liga/desliga as linhas do Sidera.
DIGITAL_AJUDANTE = next((p for p in ("/usr/libexec/sidera/sidera-digital-root",) if Path(p).exists()),      # do RPM
                        "/usr/local/libexec/sidera-digital-root")
DIGITAL_POLICY = "/usr/share/polkit-1/actions/org.sidera.digital.policy"
DEDOS = [  # (nome do fprintd, rótulo, mão)
    ("left-little-finger", "Mínimo esquerdo", "esq"), ("left-ring-finger", "Anelar esquerdo", "esq"),
    ("left-middle-finger", "Médio esquerdo", "esq"), ("left-index-finger", "Indicador esquerdo", "esq"),
    ("left-thumb", "Polegar esquerdo", "esq"),
    ("right-thumb", "Polegar direito", "dir"), ("right-index-finger", "Indicador direito", "dir"),
    ("right-middle-finger", "Médio direito", "dir"), ("right-ring-finger", "Anelar direito", "dir"),
    ("right-little-finger", "Mínimo direito", "dir"),
]
ROTULO_DEDO = {d: r for d, r, _ in DEDOS}
# Onde a digital vale: chave → (rótulo, explicação ao lado da chave)
DIGITAL_ONDE = {
    "bloqueio": ("Tela de bloqueio", "Digital e senha ao mesmo tempo: encoste o dedo ou digite a senha."),
    "login": ("Tela de login", "Digite a senha, ou aperte Enter vazio para usar a digital."),
    "sudo": ("sudo no terminal", "Digite a senha, ou aperte Enter vazio para usar a digital."),
    "polkit": ("Janelas de senha de administrador", "Encoste o dedo assim que a janela abrir; a senha vale depois "
               "de até 10 s ou de 3 tentativas erradas (a janela não aceita Enter vazio)."),
}
_SERVICO = {"login": "greetd", "sudo": "sudo", "polkit": "polkit-1"}
# As mesmas do ajudante (sistema/sidera-digital-root). `substack system-auth` (greetd) usa o salto;
# `include system-auth` (sudo, polkit-1) usa `sufficient`: num include o salto não pula o system-auth
# inteiro e o pam_deny recusava até o dedo aceito (corrigido em 19/12).
_LINHAS_PAM_SALTO = [
    "auth       [success=2 default=ignore]   pam_unix.so nodelay",
    "auth       [success=1 default=ignore]   pam_fprintd.so max-tries=3 timeout=10",
]
_LINHAS_PAM_SUFICIENTE = [
    "auth       sufficient   pam_unix.so nodelay",
    "auth       sufficient   pam_fprintd.so max-tries=3 timeout=10",
]
# polkit-1: a janela da Noctalia não envia campo vazio, então ali o dedo vem primeiro (escolha de 19/12)
_LINHAS_PAM_DEDO_PRIMEIRO = ["auth       sufficient   pam_fprintd.so max-tries=3 timeout=10"]
_DEDO_PRIMEIRO = {"polkit-1"}
# Mensagens do fprintd (EnrollStatus/VerifyStatus) traduzidas
DIGITAL_MSG = {
    "enroll-stage-passed": "Boa! Levante e encoste de novo, mudando um pouco a posição do dedo.",
    "enroll-retry-scan": "Não deu para ler. Encoste o dedo de novo.",
    "enroll-swipe-too-short": "Rápido demais. Encoste de novo, sem pressa.",
    "enroll-finger-not-centered": "Dedo fora do centro. Encoste no meio do leitor.",
    "enroll-remove-and-retry": "Levante o dedo e encoste de novo.",
    "enroll-duplicate": "Esse dedo já está cadastrado (nesta ou em outra conta).",
    "enroll-data-full": "O leitor está cheio: apague algum dedo para cadastrar outro.",
    "enroll-disconnected": "O leitor foi desconectado.",
    "enroll-failed": "O cadastro falhou. Tente de novo.",
    "enroll-unknown-error": "Erro no leitor. Tente de novo.",
    "enroll-completed": "Pronto! Dedo cadastrado.",
    "verify-match": "Reconhecido!",
    "verify-no-match": "Não reconheci esse dedo.",
    "verify-retry-scan": "Não deu para ler. Encoste de novo.",
    "verify-swipe-too-short": "Rápido demais. Encoste de novo.",
    "verify-finger-not-centered": "Encoste no meio do leitor.",
    "verify-remove-and-retry": "Levante o dedo e encoste de novo.",
    "verify-disconnected": "O leitor foi desconectado.",
    "verify-unknown-error": "Erro no leitor. Tente de novo.",
}


def _eu() -> str:
    import pwd
    return pwd.getpwuid(os.getuid()).pw_name


def digital_leitor() -> tuple[bool, str, int]:
    """(tem leitor, nome, toques por cadastro) pelo fprintd."""
    r = subprocess.run(["busctl", "call", "--system", "net.reactivated.Fprint", "/net/reactivated/Fprint/Manager",
                        "net.reactivated.Fprint.Manager", "GetDefaultDevice"], capture_output=True, text=True, timeout=20)
    if r.returncode != 0:
        return False, "nenhum leitor encontrado pelo fprintd", 0
    caminho = r.stdout.split()[-1].strip('"')
    def prop(nome):
        q = subprocess.run(["busctl", "get-property", "--system", "net.reactivated.Fprint", caminho,
                            "net.reactivated.Fprint.Device", nome], capture_output=True, text=True, timeout=10)
        return q.stdout.split(maxsplit=1)[-1].strip().strip('"') if q.returncode == 0 else ""
    estagios = prop("num-enroll-stages")
    return True, prop("name") or "leitor", int(estagios) if estagios.isdigit() else 0


def digital_dedos(usuario: str = "") -> list[str]:
    """Dedos cadastrados (nomes do fprintd). De outra conta o fprintd pede a senha de administrador."""
    r = subprocess.run(["fprintd-list", usuario or _eu()], capture_output=True, text=True, timeout=60)
    return [d for d, _, _ in DEDOS if re.search(rf"\b{d}\b", r.stdout)]


def digital_pessoas() -> list[dict]:
    """Contas de pessoas (UID ≥ 1000, shell de login): a atual primeiro."""
    import pwd
    gente = []
    for p in pwd.getpwall():
        if p.pw_uid < 1000 or p.pw_uid >= 60000 or p.pw_shell.endswith(("nologin", "false")):
            continue
        nome = p.pw_gecos.split(",")[0] or p.pw_name
        gente.append({"login": p.pw_name, "nome": nome, "voce": p.pw_name == _eu()})
    return sorted(gente, key=lambda g: (not g["voce"], g["nome"].lower()))


def _pam_situacao(servico: str) -> str:
    """'ligado', 'antigo' (linhas no formato que não serve para esse arquivo) ou 'desligado'."""
    for base in ("/etc/pam.d", "/usr/lib/pam.d"):
        f = Path(base) / servico
        if f.exists():
            t = [" ".join(l.split()) for l in f.read_text(errors="replace").splitlines()]
            tem = lambda linhas: all(" ".join(l.split()) in t for l in linhas)
            substack = any(l.split()[:3] == ["auth", "substack", "system-auth"] for l in t if l)
            formatos = [_LINHAS_PAM_SALTO, _LINHAS_PAM_SUFICIENTE, _LINHAS_PAM_DEDO_PRIMEIRO]
            certas = (_LINHAS_PAM_DEDO_PRIMEIRO if servico in _DEDO_PRIMEIRO
                      else _LINHAS_PAM_SALTO if substack else _LINHAS_PAM_SUFICIENTE)
            if tem(certas) and not any(tem(f) for f in formatos if f is not certas and f[-1] != certas[-1]):
                return "ligado"
            return "antigo" if any(tem(f) for f in formatos) else "desligado"
    return "desligado"


def _pam_ligado(servico: str) -> bool:
    return _pam_situacao(servico) != "desligado"


def digital_estado() -> dict:
    """Chaves (bloqueio/login/sudo/polkit) + avisos de algo que desfez as linhas do Sidera."""
    est = {"bloqueio": cfg_get("lockscreen.fingerprint").strip() == "true"}
    for k, s in _SERVICO.items():
        est[k] = _pam_ligado(s)
    avisos = []
    if est["login"] and not greetd_idioma_ligado():
        avisos.append("Tela de login: o texto do leitor está em inglês (Reaplicar põe em português; precisa do gcc).")
    if est["bloqueio"] and not all(_caixas_de_senha().values()):
        avisos.append("Tela de bloqueio: o aviso da digital acima da senha está escondido (Reaplicar mostra).")
    conf = _ler_conf(CFG / "sidera" / "digital.conf")
    for k, s in _SERVICO.items():
        if conf.get(k.upper()) == "1" and not est[k]:
            avisos.append(f"{DIGITAL_ONDE[k][0]}: as linhas do Sidera sumiram do PAM (atualização?).")
        if _pam_situacao(s) == "antigo":
            avisos.append(f"{DIGITAL_ONDE[k][0]}: linhas do Sidera no formato antigo, que recusa a digital "
                          "(Atualizar ajudante e Reaplicar corrigem).")
        if est[k] and Path(f"/etc/pam.d/{s}.rpmnew").exists():
            avisos.append(f"{DIGITAL_ONDE[k][0]}: o pacote trouxe um PAM novo ({s}.rpmnew).")
    try:
        if "with-fingerprint" in Path("/etc/authselect/authselect.conf").read_text().split():
            avisos.append("O authselect põe a digital antes da senha no sistema todo: a senha espera o dedo (Reaplicar corrige).")
    except OSError:
        pass
    est["avisos"] = avisos
    est["ajudante"] = digital_ajudante_situacao()
    return est


def _ajudante_pares() -> list[tuple[Path, Path]]:
    """(cópia no repositório, lugar instalado) do ajudante e da regra do polkit."""
    return [(DADOS / "sistema" / "sidera-digital-root", Path(DIGITAL_AJUDANTE)),
            (DADOS / "sistema" / "org.sidera.digital.policy", Path(DIGITAL_POLICY))]


def digital_ajudante_situacao() -> str:
    """'ok', 'falta' ou 'antigo' (instalado, mas diferente do que está no repositório)."""
    pares = _ajudante_pares()
    if not all(dest.exists() for _, dest in pares):
        return "falta"
    try:
        iguais = all(orig.read_bytes() == dest.read_bytes() for orig, dest in pares if orig.exists())
    except OSError:
        return "ok"
    return "ok" if iguais else "antigo"


def digital_instalar_ajudante() -> Resultado:
    """Instala (ou atualiza) o ajudante root e a regra do polkit. Pede a senha numa janela (pkexec).
    Faz só isto: copia os dois arquivos do repositório, dono root, e acerta o contexto do SELinux."""
    pares = _ajudante_pares()
    falta = [str(o) for o, _ in pares if not o.exists()]
    if falta:
        return False, "Não achei no repositório: " + ", ".join(falta)
    if not shutil.which("pkexec"):
        return False, "Falta o pkexec (pacote polkit)."
    script = ('set -e; install -D -o root -g root -m 755 "$1" "$2"; '
              'install -D -o root -g root -m 644 "$3" "$4"; '
              'command -v restorecon >/dev/null && restorecon "$2" "$4" || true')
    args = [str(x) for o, d in pares for x in (o, d)]
    r = subprocess.run(["pkexec", "/bin/sh", "-c", script, "sidera-ajudante", *args],
                       capture_output=True, text=True, timeout=300)
    if r.returncode in (126, 127):
        return False, "Senha de administrador cancelada."
    if r.returncode != 0:
        return False, (r.stderr or r.stdout).strip() or "A instalação falhou."
    return True, "Ajudante da digital instalado. Agora dá para ligar a digital no login, no sudo e nas janelas de administrador."


def _ler_conf(f: Path) -> dict:
    d = {}
    try:
        for l in f.read_text().splitlines():
            m = re.match(r'\s*([A-Z_]+)="?([^"]*)"?\s*$', l)
            if m:
                d[m.group(1)] = m.group(2)
    except OSError:
        pass
    return d


def _digital_conf_definir(**vals):
    f = CFG / "sidera" / "digital.conf"
    d = _ler_conf(f)
    d.update({k.upper(): v for k, v in vals.items()})
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("# Sidera — onde a digital vale (app Sidera → Digital). 1 = ligado.\n"
                 + "".join(f'{k}="{v}"\n' for k, v in sorted(d.items())))


def _ajudante(*args: str, entrada: str | None = None) -> Resultado:
    if not Path(DIGITAL_AJUDANTE).exists():
        return False, "Falta o ajudante da digital: use o botão “Instalar ajudante” na seção Digital."
    r = subprocess.run(["pkexec", DIGITAL_AJUDANTE, *args], input=entrada, capture_output=True, text=True,
                       timeout=300)
    if r.returncode in (126, 127):
        return False, "Senha de administrador cancelada."
    texto = (r.stdout + r.stderr).strip().replace("erro: ", "")
    return r.returncode == 0, texto or ("Feito." if r.returncode == 0 else "Falhou.")


def _caixas_de_senha() -> dict[str, bool]:
    """Caixas de senha do bloqueio (id → show_unlock_hint). O settings.toml do Noctalia (interface)
    vence os arquivos; uma caixa só nos arquivos também conta."""
    caixas: dict[str, bool] = {}
    fontes = sorted((CFG / "noctalia").glob("*.toml")) + [HOME / ".local" / "state" / "noctalia" / "settings.toml"]
    for f in fontes:
        try:
            dados = tomllib.loads(f.read_text())
        except (OSError, tomllib.TOMLDecodeError):
            continue
        for wid, w in dados.get("lockscreen_widgets", {}).get("widget", {}).items():
            if isinstance(w, dict) and w.get("type") == "login_box":
                dica = w.get("settings", {}).get("show_unlock_hint")
                if dica is not None or wid not in caixas:
                    caixas[wid] = bool(dica)
    return caixas


def _bloqueio_faixa(ligar: bool) -> Resultado:
    """A faixa acima da senha (show_unlock_hint) é onde o Noctalia mostra a digital
    ("Posicione seu dedo no leitor", "Lendo impressão digital…"). Sem ela o dedo funciona, mas nada avisa."""
    for wid in _caixas_de_senha():
        ok, out = nmsg("config-set", f'lockscreen_widgets.widget."{wid}".settings.show_unlock_hint',
                       "true" if ligar else "false")
        if not ok:
            return False, out
    return True, ""


def digital_onde_definir(onde: str, ligar: bool) -> Resultado:
    """Liga/desliga a digital num lugar. PAM: pelo ajudante root (pkexec)."""
    if onde == "bloqueio":
        ok, out = nmsg("config-set", "lockscreen.fingerprint", "true" if ligar else "false")
        if ok:
            ok, out = _bloqueio_faixa(ligar)
        return ok, ("Tela de bloqueio: digital " + ("ligada, com o aviso acima da senha" if ligar else "desligada")) if ok else out
    if onde not in _SERVICO:
        return False, "lugar desconhecido"
    cmds = []
    if ligar:
        cmds.append(("sem-digital-no-sistema",))
    cmds.append(("pam", _SERVICO[onde], "ligar" if ligar else "desligar"))
    if onde == "login":
        cmds.append(("greeter-vazio", "ligar" if ligar else "desligar"))
    msgs = []
    for c in cmds:
        ok, msg = _ajudante(*c)
        if not ok:
            return False, msg
        msgs.append(msg)
    _digital_conf_definir(**{onde: "1" if ligar else "0"})
    extra = ""
    if onde == "login" and ligar != greetd_idioma_ligado():
        ok, msg = _ajudante("greetd-idioma", "ligar" if ligar else "desligar")
        extra = (" Texto do leitor em português a partir do próximo início do PC." if ligar else "") if ok \
            else f" O texto do leitor continua em inglês: {msg}"
    return True, f"{DIGITAL_ONDE[onde][0]}: digital {'ligada' if ligar else 'desligada'}.{extra}"


# Idioma do login: o greetd não ativa o idioma, e o pam_fprintd falava inglês. O ajudante compila e
# instala uma biblioteca mínima carregada só no greetd (drop-in do systemd). Vale no próximo início.
GREETD_IDIOMA_DROPIN = Path("/etc/systemd/system/greetd.service.d/sidera-idioma.conf")
GREETD_IDIOMA_SO = next((p for p in (Path("/usr/lib/sidera/greetd-idioma.so"),) if p.exists()), Path("/usr/local/lib64/sidera/greetd-idioma.so"))


def greetd_idioma_ligado() -> bool:
    return GREETD_IDIOMA_DROPIN.exists() and GREETD_IDIOMA_SO.exists()


def digital_reaplicar() -> Resultado:
    """Reaplica o que o digital.conf diz (depois de uma atualização desfazer)."""
    conf = _ler_conf(CFG / "sidera" / "digital.conf")
    feitos = []
    if any("authselect" in a for a in digital_estado()["avisos"]):
        ok, msg = _ajudante("sem-digital-no-sistema")
        if not ok:
            return False, msg
        feitos.append("senha sem esperar o dedo")
    if cfg_get("lockscreen.fingerprint").strip() == "true" and not all(_caixas_de_senha().values()):
        ok, msg = _bloqueio_faixa(True)
        if not ok:
            return False, msg
        feitos.append("aviso da digital no bloqueio")
    for k in _SERVICO:
        if conf.get(k.upper()) == "1":
            ok, msg = digital_onde_definir(k, True)
            if not ok:
                return False, msg
            feitos.append(DIGITAL_ONDE[k][0])
    return True, "Reaplicado: " + (", ".join(feitos) if feitos else "nada a fazer") + "."


# Chaveiro (gnome-keyring). Pela digital nenhuma senha chega ao PAM, então um chaveiro com senha
# abre travado e pede a senha. Sem senha, ele abre sozinho (o disco continua criptografado pelo LUKS).
# A troca usa a janela do próprio gnome-keyring (ChangeWithPrompt): o Sidera nunca vê a senha.
CHAVEIROS = HOME / ".local" / "share" / "keyrings"
_CHAVEIRO_CABECALHO = b"GnomeKeyring\n\r\0\n"


def _chaveiro_caminho(arquivo: Path) -> str:
    """Caminho D-Bus da coleção: nome do arquivo com bytes fora de [A-Za-z0-9] viram _xx."""
    nome = "".join(chr(b) if chr(b).isascii() and chr(b).isalnum() else f"_{b:02x}"
                   for b in arquivo.stem.encode())
    return "/org/freedesktop/secrets/collection/" + nome


def chaveiro_situacao() -> list[dict]:
    """Chaveiros do usuário: nome, se tem senha e o caminho D-Bus."""
    out = []
    for f in sorted(CHAVEIROS.glob("*.keyring")):
        try:
            protegido = f.read_bytes()[:len(_CHAVEIRO_CABECALHO)] == _CHAVEIRO_CABECALHO
        except OSError:
            continue
        out.append({"nome": f.stem.replace("_", " "), "protegido": protegido, "caminho": _chaveiro_caminho(f)})
    return out


def chaveiro_sem_senha() -> bool:
    ch = chaveiro_situacao()
    return bool(ch) and not any(c["protegido"] for c in ch)


def _chaveiro_trocar(caminho: str) -> bool:
    """Abre a janela de troca de senha do gnome-keyring e espera o fim. True se concluída."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    svc = "org.freedesktop.secrets"
    ctx = GLib.MainContext.new()
    ctx.push_thread_default()
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        prompt = bus.call_sync(svc, "/org/freedesktop/secrets",
                               "org.gnome.keyring.InternalUnsupportedGuiltRiddenInterface", "ChangeWithPrompt",
                               GLib.Variant("(o)", (caminho,)), GLib.VariantType("(o)"),
                               Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
        if prompt == "/":
            return True
        loop, fim = GLib.MainLoop(ctx), {}

        def completou(_c, _s, _p, _i, _n, params):
            fim["dispensado"] = params.unpack()[0]
            loop.quit()
        sid = bus.signal_subscribe(None, "org.freedesktop.Secret.Prompt", "Completed", prompt, None,
                                   Gio.DBusSignalFlags.NONE, completou)
        bus.call_sync(svc, prompt, "org.freedesktop.Secret.Prompt", "Prompt", GLib.Variant("(s)", ("",)),
                      None, Gio.DBusCallFlags.NONE, -1, None)
        limite = GLib.timeout_source_new_seconds(600)
        limite.set_callback(lambda *_: loop.quit())
        limite.attach(ctx)
        loop.run()
        limite.destroy()
        bus.signal_unsubscribe(sid)
        return fim.get("dispensado") is False
    finally:
        ctx.pop_thread_default()


def chaveiro_definir_sem_senha(sem_senha: bool) -> Resultado:
    """Tira (ou põe de volta) a senha de cada chaveiro, uma janela do gnome-keyring por chaveiro."""
    alvo = [c for c in chaveiro_situacao() if c["protegido"] == sem_senha]
    if not alvo:
        return True, "Nada a fazer: os chaveiros já estão " + ("sem senha." if sem_senha else "com senha.")
    feitos, falhas = [], []
    for c in alvo:
        try:
            ok = _chaveiro_trocar(c["caminho"])
        except Exception as e:  # noqa: BLE001 — erro do D-Bus vira mensagem na interface
            return False, f"Chaveiro “{c['nome']}”: {e}"
        (feitos if ok else falhas).append(c["nome"])
    agora = {c["caminho"]: c["protegido"] for c in chaveiro_situacao()}
    errados = [c["nome"] for c in alvo if agora.get(c["caminho"]) == sem_senha]
    if errados:
        dica = ("deixe a senha nova em branco e confirme guardar sem criptografia"
                if sem_senha else "escolha uma senha nova (a mesma da sua conta abre o chaveiro no login por senha)")
        return False, f"Não mudou: {', '.join(errados)}. Na janela, digite a senha atual, {dica}."
    if sem_senha:
        return True, "Chaveiro sem senha: ao entrar pela digital, ele abre sozinho."
    return True, "Chaveiro com senha de novo: ao entrar pela digital, ele vai pedir a senha uma vez."


def digital_criar_pessoa(login: str, nome: str, senha: str) -> Resultado:
    return _ajudante("criar-pessoa", login, nome, entrada=senha + "\n")


def digital_remover_pessoa(login: str) -> Resultado:
    return _ajudante("remover-pessoa", login)


def digital_apagar(usuario: str, dedo: str = "") -> Resultado:
    """Apaga um dedo (ou todos, sem `dedo`) de uma conta."""
    cmd = ["fprintd-delete", usuario] + (["-f", dedo] if dedo else [])
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    alvo = ROTULO_DEDO.get(dedo, dedo) if dedo else "todas as digitais"
    return r.returncode == 0, (f"Apagado: {alvo}." if r.returncode == 0 else (r.stderr or r.stdout).strip())


def digital_processo(acao: str, usuario: str, dedo: str) -> subprocess.Popen:
    """fprintd-enroll/verify em processo (a tela lê as linhas e traduz com `digital_linha`)."""
    prog = "fprintd-enroll" if acao == "cadastrar" else "fprintd-verify"
    return subprocess.Popen([prog, "-f", dedo, usuario], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1, env={**os.environ, "LANG": "C", "LC_ALL": "C"})


def digital_linha(linha: str) -> tuple[str, str, bool]:
    """Linha do fprintd-enroll/verify → (código, mensagem em português, terminou)."""
    m = re.search(r"(?:Enroll|Verify) result: ([a-z-]+)(?: \(done\))?", linha)
    if m:
        cod = m.group(1)
        fim = cod in ("enroll-completed", "enroll-failed", "enroll-data-full", "enroll-duplicate",
                      "enroll-disconnected", "enroll-unknown-error", "verify-match", "verify-no-match",
                      "verify-disconnected", "verify-unknown-error") or "(done)" in linha
        return cod, DIGITAL_MSG.get(cod, cod), fim
    if "Not authorized" in linha or "PermissionDenied" in linha:
        return "negado", "Senha não confirmada: o sistema não deixou mexer nas digitais dessa conta.", True
    if "No devices available" in linha:
        return "sem-leitor", "Nenhum leitor de digital encontrado.", True
    if "already" in linha.lower() and "enroll" in linha.lower():
        return "enroll-duplicate", DIGITAL_MSG["enroll-duplicate"], True
    return "", "", False


EXTRAS_BUSCA = [
    ("aparencia", "estilo", "Aparência → Estilo",
     "estilo nanquim sidera aparência mangá preto e branco tinta quadrinho tema visual trocar",
     "A aparência inteira: Sidera ou Nanquim, em preto e branco ou colorida."),
    ("som", "equalizador", "Som → Equalizador",
     "som áudio equalizador graves agudos vocal rock noite fone alto-falante bluetooth faixas ganho volume pipewire",
     "Dez faixas para o som do sistema todo, com ajustes prontos e os seus."),
    ("som", "saidas", "Som → Saídas de som",
     "som áudio fone alto-falante usb demora atraso começo cortado acordar dormir saída conectar wireplumber",
     "O som começa na hora ao conectar o fone ou depois de um tempo parado."),
    ("sobre", "legal", "Sobre → Licenças e privacidade",
     "licença licenças mit garantia créditos direitos autorais arte vésper terceiros privacidade dados conexões marca fedora",
     "Licença do código e da arte, projetos de terceiros e privacidade."),
    ("mascote", "mascote", "Mascote",
     "mascote vésper estrela boot login esconder tirar mostrar imagem aparência personagem",
     "Escolha se a Vésper aparece no sistema."),
    ("papeis_vesper", "papeis_vesper", "Papéis da Vésper → Modelos",
     "papel de parede papéis vésper mascote cabelo curto longo tela de bloqueio modelo luar natal lado b duas moldura minha imagem roupa expressão texto montar salvar celular fundo",
     "Seis modelos com a Vésper: troque roupa, expressão e texto, use na área de trabalho ou salve em PNG."),
    ("papeis_vesper", "papeis_livre", "Papéis da Vésper → Livre",
     "modo livre camadas editor montar chibi lua constelação céu estrelas nebulosa brilho poeira moldura marca giro espelhar opacidade fonte desfazer",
     "Monte um papel por camadas: arraste, gire, mude cores, céu, texto e a Vésper."),
    ("papeis_vesper", "papeis_movimento", "Papéis da Vésper → Movimento",
     "animação animado papel de parede vivo estrelas piscando respiração poeira bateria troca automática por data horário roupa da vésper natal",
     "Papel animado e troca automática por data, com a roupa dela ou por horário."),
    ("papeis_animados", "papeis_animados", "Papéis animados",
     "papel de parede wallpaper animado animados vídeo live wallpaper mpvpaper mp4 webm som repetição bateria pausar continuar janela na frente tela cheia área de trabalho",
     "Um vídeo em repetição na área de trabalho, com som opcional."),
    ("papeis_vesper", "papeis_meus", "Papéis da Vésper → Meus", "projetos salvos guardados meus papéis abrir renomear duplicar apagar",
     "Os papéis que você montou e guardou; continuam editáveis."),
    ("estilos", "estilos", "Aparência → Estilos prontos",
     "estilo tema visual vidro macio foco leve bateria desempenho pronto aparencia",
     "Sidera, Vidro, Macio, Foco ou Leve: muda várias opções de uma vez, com Desfazer."),
    ("padroes", "padroes", "Arquivos → Aplicativos padrão",
     "app aplicativo programa padrão abrir com navegador pastas fotos vídeos músicas pdf texto zip compactados email",
     "Qual programa abre cada tipo de arquivo."),
    ("navegador", "zen_padrao", "Navegador → Navegador padrão", "navegador padrão zen firefox abrir links", "Qual navegador abre os links dos outros programas."),
    ("navegador", "zen_pagina", "Navegador → Estilos e módulos da página",
     "zen página inicial estilo galeria elegante minimalista completo constelação órbita visual novel diário trabalho terminal yandere módulos editar vésper fundo",
     "Trocar o estilo, editar os módulos, a Vésper e o fundo da página no Zen."),
    ("navegador", "zen_perfis", "Navegador → Perfis do Zen", "zen perfil perfis pessoal trabalho leitura contas espaço contêiner horário área",
     "Abas, contas e página separadas por perfil; troca à mão, por horário ou pela área de trabalho."),
    ("navegador", "zen_manter", "Navegador → Guardar e restaurar o Zen", "zen reiniciar exportar importar restaurar original backup",
     "Reiniciar para aplicar, levar para outro notebook ou voltar o Zen ao original."),
    ("navegador", "navegador", "Navegador → Página inicial do Firefox",
     "firefox navegador nova aba janela página inicial homepage início relógio busca atalhos tarefas notas",
     "Liga a página do Sidera na nova aba e na janela nova do Firefox; fundo, avatar e as configurações da página."),
    ("navegador", "navegador_fundo", "Navegador → Fundo da página inicial",
     "firefox fundo imagem papel de parede cores paleta nova aba",
     "Imagem de fundo da página inicial do Firefox; as cores de destaque saem dela."),
    ("navegador", "navegador_avatar", "Navegador → Avatar da página inicial",
     "firefox avatar foto perfil face accountsservice nova aba",
     "Avatar ao lado da saudação: o do sistema, uma imagem ou nenhum."),
    ("bloqueio_estilo", "bloqueio_estilo", "Tela de bloqueio → Estilo",
     "bloqueio estilo constelação vésper mascote planeta suspender reiniciar desligar botões tela de bloqueio visual",
     "Troca o visual do bloqueio inteiro, mostra ou esconde a Vésper e os botões de energia."),
    ("celular", "celular", "Sistema → Enviar para o celular (KDE Connect)",
     "kde connect kdeconnect celular telefone android enviar compartilhar arquivo luciole botão direito scripts",
     "Botão direito no arquivo no Luciole → Scripts → Enviar para <aparelho>, um item por aparelho pareado."),
    ("escala", "escala", "Tela e escala → Escala da tela",
     "escala tela zoom tamanho grande pequeno dpi 100% 125% 150% personalizado umbriel",
     "Tudo maior ou menor (janelas, barra, apps). Prévia: volta sozinho em 15 s sem confirmar."),
    ("escala", "interface", "Tela e escala → Tamanho da interface",
     "tamanho interface barra painel noctalia ui escala",
     "Só a barra e os painéis do Noctalia, por cima da escala da tela. Prévia de 15 s."),
    ("layouts", "layouts", "Sistema → Teclado → Layouts ativos",
     "layout teclado abnt2 br us internacional intl super+alt+espaço",
     "Só ABNT2, ou ABNT2 + US Internacional alternando com Super+Alt+Espaço."),
    ("digital", "digital", "Digital",
     "digital impressão dedo leitor fprintd cadastrar biometria login sudo bloqueio senha pessoa conta",
     "Cadastrar dedos, pessoas e onde a digital vale (bloqueio, login, sudo, senhas de administrador)."),
    ("teclados", "teclados", "Sistema → Teclados conhecidos",
     "teclado externo usb bluetooth novo conhecidos layout abnt2 us internacional esquecer perguntar",
     "Layout de cada teclado externo, lembrado pelo nome. Teclado novo: o Sidera pergunta uma vez."),
]


def simples(texto: str) -> str:
    """Minúsculas e sem acento, para "animacao" achar "Animação"."""
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))


def busca_global(termo: str) -> list[dict]:
    """Busca em todos os ajustes, explicações e atalhos: [{grupo, ident, rotulo, texto}]."""
    t = simples(termo.strip())
    if not t:
        return []
    r = []
    import sidera_mascote
    for g, ident, rot, palavras, texto in EXTRAS_BUSCA:
        if g == "papeis_vesper" and sidera_mascote.so_estrela():
            continue
        if all(p in simples(sl.outras_palavras(rot) + f" {sl.outras_palavras(palavras)} " + sl.outras_palavras(texto)) for p in t.split()):
            r.append({"grupo": g, "ident": ident, "rotulo": rot, "texto": texto})
    for g, d in AJUSTES.items():
        for it in d["itens"]:
            if sidera_mascote.escondido(it[0]):
                continue
            texto = simples(" ".join(map(sl.outras_palavras, (d["titulo"], it[1], EXPLICA.get(it[0], "")))))
            if all(p in texto for p in t.split()):
                r.append({"grupo": g, "ident": it[0], "rotulo": f"{d['titulo']} → {it[1]}",
                          "texto": EXPLICA.get(it[0], "")})
    for a in atalhos_sidera(com_fn=True):
        texto = simples(f"{sl.outras_palavras('Atalhos')} {sl.outras_palavras(a['nome'])} {combo_bonito(a['combo'])}")
        if all(p in texto for p in t.split()):
            r.append({"grupo": "atalhos", "ident": a["acao"], "rotulo": f"Atalhos → {a['nome']}",
                      "texto": combo_bonito(a["combo"])})
    # palavra inteira no nome primeiro ("som" acha "Tocar som" antes de "Sombra")
    return sorted(r, key=lambda x: 0 if re.search(r"\b" + re.escape(t) + r"\b", simples(x["rotulo"])) else 1)


# ================================================================ guias (Ajuda offline: docs/*.md do repositório)
# Licenças e privacidade (Sobre, no app e na TUI): (chave, título, resumo, arquivo). Os arquivos vão no RPM em DADOS.
LEGAL = [
    ("codigo", "Código do Sidera", "Licença MIT, sem garantia.", "LICENSE"),
    ("arte", "Arte da Vésper", "Todos os direitos reservados à EduNasc. Não pode ser redistribuída.", "LICENCA-ARTE"),
    ("terceiros", "Projetos de terceiros", "Nome, licença e link do que vem dentro e do que é instalado junto.", "THIRD_PARTY_NOTICES.md"),
    ("privacidade", "Privacidade", "O Sidera não envia dados de uso. Veja quais conexões ele faz.", "docs/privacidade.md"),
]

AVISO_REMIX = "A ISO do Sidera é um Fedora Remix, sem vínculo com o Projeto Fedora. O Fedora oficial está em fedoraproject.org."


def legal_texto(chave: str) -> str:
    arq = {k: a for k, _, _, a in LEGAL}[chave]
    for p in (DADOS / arq, REPO / arq):
        if p.is_file():
            return p.read_text()
    return f"Arquivo `{arq}` não encontrado."


GUIAS = [("guia-rapido", "Guia rápido"), ("guia-de-uso", "Guia de uso"), ("referencia-tecnica", "Referência técnica")]


def pasta_docs() -> Path:
    for p in (DADOS / "docs", REPO / "docs", HOME / ".local/share/sidera/docs"):
        if (p / "guia-rapido.md").exists():
            return p
    return REPO / "docs"


def ancora_md(titulo: str) -> str:
    """Âncora no estilo do GitHub: minúsculas, sem pontuação, espaços → hífen (acentos ficam)."""
    t = re.sub(r"[^\w\- ]", "", titulo.strip().lower())
    return t.replace(" ", "-")


def guia_texto(nome: str) -> str:
    try:
        return (pasta_docs() / f"{nome}.md").read_text()
    except OSError:
        return f"# {dict(GUIAS).get(nome, nome)}\n\nArquivo `docs/{nome}.md` não encontrado no repositório."


def guia_blocos(nome: str) -> list[dict]:
    """Markdown simples → blocos: titulo (nivel, texto, ancora), paragrafo, lista (itens, numerada), tabela (linhas)."""
    blocos: list[dict] = []
    linhas = guia_texto(nome).splitlines()
    i = 0
    while i < len(linhas):
        l = linhas[i]
        if not l.strip():
            i += 1
            continue
        if m := re.match(r"^(#{1,4})\s+(.*)", l):
            blocos.append({"tipo": "titulo", "nivel": len(m.group(1)), "texto": m.group(2),
                           "ancora": ancora_md(m.group(2))})
            i += 1
        elif l.lstrip().startswith("|"):
            tab = []
            while i < len(linhas) and linhas[i].lstrip().startswith("|"):
                cel = [c.strip() for c in linhas[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cel):
                    tab.append(cel)
                i += 1
            blocos.append({"tipo": "tabela", "linhas": tab})
        elif re.match(r"^\s*([-*]|\d+\.)\s+", l):
            numerada = bool(re.match(r"^\s*\d+\.", l))
            itens: list[str] = []
            while i < len(linhas) and linhas[i].strip():
                if m := re.match(r"^\s*(?:[-*]|\d+\.)\s+(.*)", linhas[i]):
                    itens.append(m.group(1))
                elif itens:
                    itens[-1] += " " + linhas[i].strip()
                i += 1
            blocos.append({"tipo": "lista", "itens": itens, "numerada": numerada})
        else:
            par = []
            while i < len(linhas) and linhas[i].strip() and not re.match(r"^(#|\s*\||\s*([-*]|\d+\.)\s)", linhas[i]):
                par.append(linhas[i].strip())
                i += 1
            blocos.append({"tipo": "paragrafo", "texto": " ".join(par)})
    return _blocos_sem_mascote(blocos)


def _blocos_sem_mascote(blocos: list[dict]) -> list[dict]:
    """Em "Só a estrela" o guia não fala dela: saem as linhas, os itens e as partes inteiras que são sobre a Vésper."""
    import sidera_mascote
    if not sidera_mascote.so_estrela():
        return blocos
    dela, r, pular = lambda x: re.search("v[ée]sper", str(x), re.I), [], 0
    for b in blocos:
        if b["tipo"] == "titulo":
            if pular and b["nivel"] > pular:
                continue
            pular = b["nivel"] if dela(b["texto"]) else 0
        if pular or b["tipo"] == "paragrafo" and dela(b["texto"]):
            continue
        for k in ("itens", "linhas"):
            if k in b:
                b = b | {k: [x for x in b[k] if not dela(x)]}
                if not b[k]:
                    break
        else:
            r.append(b)
    return r


def md_para_pango(txt: str) -> str:
    """Negrito, código e links do markdown → markup do Pango (escapado)."""
    import html
    t = html.escape(txt, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<tt>\1</tt>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{html.escape(m.group(2))}">{m.group(1)}</a>', t)
    return t


def _pango_para_md(txt: str) -> str:
    """O caminho de volta do md_para_pango (os dicionários guardam os trechos dos guias nesse formato)."""
    import html
    t = re.sub(r"</?b>", "**", re.sub(r"</?tt>", "`", txt))
    return html.unescape(re.sub(r'<a href="([^"]*)">(.*?)</a>', r"[\2](\1)", t))


def guia_markdown(nome: str) -> str:
    """O guia inteiro em markdown, na língua escolhida (TUI). Em português é o próprio arquivo."""
    import sidera_mascote
    if sl.lingua() == "pt" and not sidera_mascote.so_estrela():
        return guia_texto(nome)
    blocos = guia_blocos(nome)
    ancoras = {b["ancora"]: ancora_md(sl.tr(b["texto"])) for b in blocos if b["tipo"] == "titulo"}

    def trecho(x: str) -> str:
        return re.sub(r"\]\(#([^)]+)\)", lambda m: f"](#{ancoras.get(m.group(1), m.group(1))})",
                      _pango_para_md(sl.tr(md_para_pango(x))))

    partes = []
    for b in blocos:
        if b["tipo"] == "titulo":
            partes.append("#" * b["nivel"] + " " + sl.tr(b["texto"]))
        elif b["tipo"] == "tabela" and b["linhas"]:
            linhas = ["| " + " | ".join(trecho(c) for c in l) + " |" for l in b["linhas"]]
            linhas.insert(1, "|" + " --- |" * len(b["linhas"][0]))
            partes.append("\n".join(linhas))
        elif b["tipo"] == "lista":
            partes.append("\n".join(f"{f'{n}.' if b['numerada'] else '-'} {trecho(x)}" for n, x in enumerate(b["itens"], 1)))
        elif b["tipo"] == "paragrafo":
            partes.append(trecho(b["texto"]))
    return "\n\n".join(partes) + "\n"


# ================================================================ sobre o sistema (20/12)
# Seção "Sobre o sistema" (app, janela própria `sidera-app --sobre` e TUI). Tudo lido do sistema na hora;
# só o nº de série e os módulos de RAM (dmidecode) passam pelo ajudante root (pkexec). Nada de logos de
# marcas no Sidera: o usuário pode pôr os dele em ~/.config/sidera/logos/<nome>.png|svg.
SOBRE_CONF = CFG / "sidera" / "sobre.conf"
SOBRE_LOGOS = CFG / "sidera" / "logos"
SOBRE_FOTO = DADOS_USUARIO / "sidera" / "sobre-foto.png"          # a foto já tratada (gerada uma vez)
SOBRE_RAM = CACHE / "memoria.json"                                 # módulos lidos pelo dmidecode (sem nº de série)
SOBRE_VISUAIS = {"simples": "Simples", "selos": "Com selos"}


def sobre_conf() -> dict:
    d = _ler_conf(SOBRE_CONF)
    return {"uso": d.get("USO_AGORA", "1") == "1",
            "visual": d.get("VISUAL", "simples") if d.get("VISUAL") in SOBRE_VISUAIS else "simples"}


def sobre_conf_definir(uso: bool | None = None, visual: str | None = None) -> Resultado:
    c = sobre_conf()
    if uso is not None:
        c["uso"] = bool(uso)
    if visual is not None:
        if visual not in SOBRE_VISUAIS:
            return False, "visual desconhecido"
        c["visual"] = visual
    SOBRE_CONF.parent.mkdir(parents=True, exist_ok=True)
    SOBRE_CONF.write_text("# Sidera — Sobre o sistema (app Sidera → Sobre o sistema; TUI → Sobre o sistema)\n"
                          f'USO_AGORA="{1 if c["uso"] else 0}"\nVISUAL="{c["visual"]}"\n')
    return True, f"Sobre o sistema: visual {SOBRE_VISUAIS[c['visual']]}, “Uso agora” {'ligado' if c['uso'] else 'desligado'}."


def _ler(p: Path | str, padrao: str = "") -> str:
    try:
        return Path(p).read_text(errors="replace").strip()
    except OSError:
        return padrao


def _gb(bytes_: float, casas: int = 0) -> str:
    v = bytes_ / 1024 ** 3
    return sl.decimal(f"{v:.{casas}f} GB") if casas else f"{round(v)} GB"


def _tamanho_disco(b: int) -> str:
    """Tamanho de venda (decimal), como vem na caixa do SSD: 1000204886016 → ~1 TB."""
    gb = b / 1000 ** 3
    return f"~{gb / 1000:.0f} TB" if gb >= 900 else f"~{gb:.0f} GB"


def sobre_logo_fedora() -> Path | None:
    """O logo da distribuição, pelo LOGO= do /etc/os-release (o arquivo que o sistema já tem)."""
    nome = next((l.split("=", 1)[1].strip('"') for l in _ler("/etc/os-release").splitlines()
                 if l.startswith("LOGO=")), "")
    if not nome:
        return None
    for d in ("scalable", "256x256", "128x128", "96x96", "64x64", "48x48"):
        for ext in (".svg", ".png"):
            f = Path("/usr/share/icons/hicolor") / d / "apps" / f"{nome}{ext}"
            if f.is_file():
                return f
    f = Path("/usr/share/pixmaps") / f"{nome}.png"
    return f if f.is_file() else None


def _cpu() -> dict:
    nome, nucleos = "", set()
    for bloco in _ler("/proc/cpuinfo").split("\n\n"):
        campos = dict(l.split(":", 1) for l in bloco.splitlines() if ":" in l)
        campos = {k.strip(): v.strip() for k, v in campos.items()}
        nome = nome or campos.get("model name", "")
        if "core id" in campos:
            nucleos.add((campos.get("physical id"), campos["core id"]))
    threads = os.cpu_count() or 0
    mhz = _ler("/sys/devices/system/cpu/cpu0/cpufreq/cpuinfo_max_freq")
    limpo = re.sub(r"\s+(with|w/).*$", "", re.sub(r"\((R|TM)\)|CPU|Processor|\d+-Core", "", nome))
    limpo = re.sub(r"\s+@.*$", "", re.sub(r"\s+", " ", limpo)).strip()
    fab = "AMD" if "AMD" in nome else "INTEL" if "Intel" in nome else (limpo.split() or ["CPU"])[0].upper()
    m = re.search(r"Ryzen (\d+)", limpo) or re.search(r"Core.*?\b(i\d|Ultra \d)", limpo)
    familia = (("R" if "Ryzen" in limpo else "") + m.group(1)).replace("Ultra ", "U") if m else \
        (limpo.split()[1] if len(limpo.split()) > 1 else "CPU")[:5]
    det = "PRO" if " PRO " in f" {limpo} " else (re.findall(r"\b(\d{4,5}[A-Z]{0,2})\b", limpo) or [""])[-1]
    modelo = re.sub(r"^(AMD|Intel)\s+", "", limpo)
    return {"nome": modelo or nome or "?", "fabricante": fab, "vaga": "cpu", "completo": limpo or nome,
            "nucleos": f"{len(nucleos) or threads} núcleos · {threads} threads",
            "freq": sl.decimal(f"até {int(mhz) / 1e6:.1f} GHz") if mhz.isdigit() else "?",
            "selo": (fab, familia.upper() if familia.startswith("r") else familia, det or "CPU")}


def _meminfo() -> dict[str, int]:
    d = {}
    for l in _ler("/proc/meminfo").splitlines():
        p = l.split()
        if len(p) >= 2 and p[1].isdigit():
            d[p[0].rstrip(":")] = int(p[1]) * 1024
    return d


# Fabricante pelo código JEDEC que o SPD grava (o BIOS às vezes diz só "Unknown") e linha pelo começo
# do part number. Só marcas comuns; o resto aparece como veio.
_JEDEC = {(1, 0xCE): "Samsung", (1, 0xAD): "SK hynix", (1, 0x2C): "Micron", (2, 0x98): "Kingston",
          (2, 0x94): "Smart Modular", (3, 0x9E): "Corsair", (5, 0xCD): "G.Skill", (5, 0xCB): "ADATA",
          (6, 0x9B): "Crucial"}
_RAM_LINHAS = (("KF", "Kingston", "FURY"), ("HX", "Kingston", "HyperX"), ("KVR", "Kingston", "ValueRAM"),
               ("CMK", "Corsair", "Vengeance"), ("CMW", "Corsair", "Vengeance"), ("CMSX", "Corsair", "Vengeance"),
               ("F4-", "G.Skill", ""), ("F5-", "G.Skill", ""), ("CT", "Crucial", ""), ("BL", "Crucial", "Ballistix"),
               ("M471", "Samsung", ""), ("M425", "Samsung", ""), ("HMA", "SK hynix", ""), ("HMC", "SK hynix", ""),
               ("MTA", "Micron", ""), ("SMS4", "Smart Modular", ""), ("SH5", "Smart Modular", ""))


def _ram_fabricante(fab: str, jedec: str, peca: str) -> tuple[str, str]:
    """(fabricante, linha) de um módulo: o que o BIOS diz, senão o código JEDEC, senão o part number."""
    if fab.lower() in ("unknown", "not specified", "undefined") or re.fullmatch(r"[0-9A-Fa-f]{4,}", fab):
        fab = ""
    m = re.search(r"Bank (\d+), Hex 0x([0-9A-Fa-f]{2})", jedec)
    if not fab and m:
        fab = _JEDEC.get((int(m.group(1)), int(m.group(2), 16)), "")
    linha = ""
    for pre, f, l in _RAM_LINHAS:
        if peca.upper().startswith(pre) and (not fab or fab.lower() == f.lower()):
            fab, linha = fab or f, l
            break
    return fab, linha


def _ram_udev() -> list[dict] | None:
    """Módulos de RAM pelo udev (o systemd já lê a tabela DMI no boot; não precisa de root). Sem nº de série."""
    ok, out = run("udevadm", "info", "-q", "property", "/sys/devices/virtual/dmi/id")
    if not ok or "MEMORY_DEVICE_" not in out:
        return None
    p = dict(l.split("=", 1) for l in out.splitlines() if "=" in l)
    mods = []
    for i in sorted({int(k.split("_")[2]) for k in p if re.match(r"MEMORY_DEVICE_\d+_", k)}):
        g = lambda c: p.get(f"MEMORY_DEVICE_{i}_{c}", "").strip()   # noqa: E731
        tam = g("SIZE")
        if not tam.isdigit() or not int(tam):
            continue                                    # slot vazio
        peca = g("PART_NUMBER").replace("Unknown", "").strip()
        fab, linha = _ram_fabricante(g("MANUFACTURER"), g("MODULE_MANUFACTURER_ID"), peca)
        vel = g("CONFIGURED_SPEED_MTS") or g("SPEED_MTS")
        mods.append({"mb": int(tam) // 1024 ** 2, "tipo": g("TYPE").replace("Unknown", ""), "fabricante": fab,
                     "linha": linha, "velocidade": f"{vel} MT/s" if vel.isdigit() else vel, "peca": peca,
                     "local": " ".join(x for x in (g("BANK_LOCATOR"), g("LOCATOR")) if x),
                     "formato": g("FORM_FACTOR")})
    return mods


def sobre_memoria_detectar() -> Resultado:
    """Relê os módulos de RAM: pelo udev (sem senha); se o udev não tiver, pelo dmidecode (ajudante root)."""
    mods = _ram_udev()
    if mods is None:
        ok, out = _ajudante("dmi-memoria")
        if not ok:
            return ok, out
        try:
            mods = json.loads(out)
        except json.JSONDecodeError:
            return False, "resposta estranha do ajudante (atualize o ajudante na seção Digital)"
        for m in mods:
            m["fabricante"], m["linha"] = _ram_fabricante(m.get("fabricante", ""), "", m.get("peca", ""))
    SOBRE_RAM.parent.mkdir(parents=True, exist_ok=True)
    SOBRE_RAM.write_text(json.dumps(mods, ensure_ascii=False))
    return True, f"Memória: {len(mods)} módulo(s) detectado(s)."


def _memoria() -> dict:
    mi = _meminfo()
    total = mi.get("MemTotal", 0)
    swaps = [l.split() for l in _ler("/proc/swaps").splitlines()[1:] if l.strip()]
    swap = sum(int(s[2]) * 1024 for s in swaps if len(s) > 2 and s[2].isdigit())
    zram = any("zram" in s[0] for s in swaps)
    mods = _ram_udev()
    if not mods:
        try:
            mods = json.loads(SOBRE_RAM.read_text()) or None
        except (OSError, json.JSONDecodeError):
            mods = None
    tipo = next((m.get("tipo", "") for m in mods or [] if m.get("tipo")), "")
    # total "de venda": o kernel reserva um pouco (15,3 GB visíveis = 16 GB instalados)
    inst = sum(m.get("mb", 0) for m in mods or []) * 1024 ** 2 or 0
    total_txt = _gb(inst) if inst else f"{_gb(total, 1)} utilizáveis"
    modulos = []
    for i, m in enumerate(mods or []):
        fab = m.get("fabricante", "")
        fab = fab.title() if fab.isupper() and len(fab) > 4 else fab
        nome = " ".join(x for x in (fab, m.get("linha", "")) if x) or f"Módulo {i + 1}"
        gb = _gb(m.get("mb", 0) * 1024 ** 2)
        vel = m.get("velocidade", "")
        modulos.append({"vaga": f"ram-{i + 1}", "fabricante": fab, "linha": m.get("linha", ""), "peca": m.get("peca", ""),
                        "nome": f"{nome} · {gb}", "detalhe": " · ".join(x for x in (m.get("tipo"), vel) if x),
                        "selo": ((fab or "RAM").upper()[:9], gb.replace(" ", ""), m.get("tipo") or "RAM")})
    fabs = list(dict.fromkeys(m["fabricante"] for m in modulos if m["fabricante"]))
    return {"total": total_txt + (f" ({' + '.join(_gb(m.get('mb', 0) * 1024 ** 2) for m in mods)})" if len(mods or []) > 1 else ""),
            "tipo": tipo or ("?" if mods else "toque em Detectar"),
            "swap": (_gb(swap) + (" (zram)" if zram else "")) if swap else "sem swap",
            "detectado": bool(mods), "modulos": modulos,
            "nome": " · ".join(x for x in (" + ".join(fabs), total_txt.split(" utiliz")[0]) if x),
            "fabricante": fabs[0] if fabs else "", "vaga": "ram-1",
            "selo": ((fabs[0] if fabs else "RAM").upper()[:9], (_gb(inst) if inst else _gb(total)).replace(" ", ""), tipo or "RAM")}


def _video() -> dict:
    gpus = []
    ok, out = run("lspci", "-mm")
    for l in out.splitlines() if ok else []:
        campos = re.findall(r'"([^"]*)"', l)
        if len(campos) >= 3 and re.search(r"VGA|Display|3D", campos[0]):
            gpus.append((campos[1], campos[2]))
    fab_raw, modelo = gpus[0] if gpus else ("", "")
    fab = "AMD" if "AMD" in fab_raw or "ATI" in fab_raw else "INTEL" if "Intel" in fab_raw else \
        "NVIDIA" if "NVIDIA" in fab_raw else (fab_raw.split() or ["GPU"])[0].upper()
    m = re.search(r"\[([^\]]+)\]", modelo)
    nome = (m.group(1) if m else modelo).split(" / ")[0].replace(" Series", "").strip()
    integrada = fab in ("AMD", "INTEL") and len(gpus) == 1 and not re.search(r"RX \d|Arc A", nome)
    palavras = [w.lower() for w in nome.split()]
    chave = next((w for w in ("vega", "iris", "uhd", "arc", "xe", "rtx", "gtx", "rx", "hd", "radeon", "geforce")
                  if w in palavras), "")
    tela = ""
    for n, d in _drm_conectadas():
        if n != SAIDA:
            continue
        try:
            res = (d / "modes").read_text().split()[0]
            e = (d / "edid").read_bytes()
            pol = math.hypot(e[21], e[22]) / 2.54 if e[21] and e[22] else 0
            tela = (f'{pol:.0f}" · ' if pol else "") + res.replace("x", "×")
        except (OSError, IndexError):
            pass
    return {"nome": nome or "?", "placa": f"{nome or '?'}" + (" (integrada)" if integrada else ""),
            "tela": tela or "?", "escala": f"{round(escala_atual() * 100)}%", "fabricante": fab, "vaga": "video",
            "selo": (fab, (chave or (nome.split() or ['GPU'])[-1]).upper()[:6], "iGPU" if integrada else "GPU")}


def _armazenamento() -> dict:
    ok, out = run("lsblk", "-J", "-b", "-o", "NAME,MODEL,SIZE,ROTA,TRAN,TYPE,FSTYPE,MOUNTPOINTS")
    try:
        discos = json.loads(out)["blockdevices"] if ok else []
    except (json.JSONDecodeError, KeyError):
        discos = []

    def tem_raiz(dev) -> bool:
        return "/" in (dev.get("mountpoints") or []) or any(tem_raiz(c) for c in dev.get("children") or [])

    def tem_tipo(dev, t) -> bool:
        return dev.get("fstype") == t or any(tem_tipo(c, t) for c in dev.get("children") or [])
    disco = next((d for d in discos if d.get("type") == "disk" and tem_raiz(d)), None) or \
        next((d for d in discos if d.get("type") == "disk" and not str(d.get("name", "")).startswith("zram")), {})
    modelo = (disco.get("model") or "").strip()
    fab = (modelo.split() or ["?"])[0]
    if fab.isdigit() or len(fab) <= 2 and fab not in ("WD", "HP"):
        fab = "?"
    tipo = "HDD" if disco.get("rota") else "SSD"
    tran = {"nvme": "NVMe", "sata": "SATA", "usb": "USB", "mmc": "eMMC"}.get(disco.get("tran") or "", "")
    fs = run("findmnt", "-no", "FSTYPE", "/")[1].strip()
    snaps = run("snapper", "list-configs")[0] if tem_snapper() else False
    return {"nome": modelo or "?", "disco": f"{tipo} {_tamanho_disco(int(disco.get('size') or 0))}" if disco else "?",
            "sistema": ("Btrfs" if fs == "btrfs" else fs or "?") + (" + snapshots" if snaps else ""),
            "luks": "LUKS" if disco and tem_tipo(disco, "crypto_LUKS") else "nenhuma", "fabricante": fab, "vaga": "disco",
            "selo": (fab.upper()[:9] if fab != "?" else "DISCO", tipo, tran or tipo)}


def _bateria() -> dict:
    bat = next(iter(sorted(Path("/sys/class/power_supply").glob("BAT*"))), None)
    if not bat:
        return {}
    cheia = _ler(bat / "energy_full") or _ler(bat / "charge_full")
    projeto = _ler(bat / "energy_full_design") or _ler(bat / "charge_full_design")
    saude = f"{100 * int(cheia) / int(projeto):.0f}% da original" if cheia.isdigit() and projeto.isdigit() \
        and int(projeto) else "?"
    i = bateria_info()
    if i["tipo"] == "ideapad":
        lim = "~60% (conservation)" if i["ligado"] else "100%"
    elif i["tipo"] == "limiar":
        lim = f"{i['valor'][1]}%"
    else:
        lim = "não suportado"
    status = {"Charging": " · carregando", "Discharging": "", "Full": " · cheia",
              "Not charging": " · parada no limite"}.get(_ler(bat / "status"), "")
    return {"carga": f"{_ler(bat / 'capacity', '?')}%{status}", "saude": saude, "limite": lim}


def _uso() -> dict:
    seg = int(float((_ler("/proc/uptime", "0").split() or ["0"])[0]))
    d, h, m = seg // 86400, seg % 86400 // 3600, seg % 3600 // 60
    mi = _meminfo()
    du = shutil.disk_usage("/")
    return {"ligado": (f"{d} d " if d else "") + f"{h} h {m} min",
            "disco": f"{_gb(du.free)} de {_gb(du.total)}",
            "memoria": f"{_gb(mi.get('MemTotal', 0) - mi.get('MemAvailable', 0), 1).split()[0]} de {_gb(mi.get('MemTotal', 0), 1)}"}


def _rede() -> dict:
    wifi = "desconectado"
    ok, out = run("nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "dev")
    cabo = False
    for l in out.splitlines() if ok else []:
        p = l.split(":", 2)
        if len(p) == 3 and p[1] == "connected":
            if p[0] == "wifi":
                wifi = p[2]
            elif p[0] == "ethernet":
                cabo = True
    ok, out = run("nmcli", "-t", "-f", "NAME,TYPE", "con", "show", "--active")
    vpn = [l.rsplit(":", 1)[0] for l in out.splitlines() if ok and l.rsplit(":", 1)[-1] in ("vpn", "wireguard")]
    ok, out = run("ip", "-4", "-o", "addr", "show", "scope", "global")
    ip = next((l.split()[3].split("/")[0] for l in out.splitlines() if ok and len(l.split()) > 3), "sem IP")
    bt = "não encontrado"
    if shutil.which("bluetoothctl"):
        ok, out = run("bluetoothctl", "show", timeout=5)
        bt = "ligado" if "Powered: yes" in out else "desligado" if ok and "Powered" in out else "não encontrado"
    r = {"wifi": wifi + (" (+ cabo)" if cabo else ""), "ip": ip, "bluetooth": bt}
    if vpn:
        r["vpn"] = ", ".join(vpn)
    return r


def sobre_dados() -> dict:
    """Tudo o que a seção mostra (sem o nº de série, que só aparece com "mostrar")."""
    dmi = Path("/sys/class/dmi/id")
    marca = _ler(dmi / "sys_vendor").title() if _ler(dmi / "sys_vendor").isupper() else _ler(dmi / "sys_vendor")
    linha = (modelo_notebook() or _ler(dmi / "product_family")).split()[0] if (modelo_notebook() or _ler(dmi / "product_family")) else ""
    vers = dict(versoes())
    data = run("git", "-C", str(REPO), "log", "-1", "--format=%cd", "--date=format:%d/%m/%Y")[1].strip()
    cfg = sobre_conf()
    return {
        "marca": marca, "linha": linha, "nome": modelo_notebook() or _ler(dmi / "product_name") or "Computador",
        "produto": _ler(dmi / "product_name"), "host": socket.gethostname(),
        "os": _os_nome().split(" (")[0], "logo_os": sobre_logo_os(),
        "logo_marca": sobre_logo_de("marca"), "logo_linha": sobre_logo_de("linha"),
        "foto": SOBRE_FOTO if SOBRE_FOTO.is_file() else None,
        "cpu": _cpu(), "mem": _memoria(), "video": _video(), "disco": _armazenamento(),
        "sistema": {"Kernel": "Linux " + platform.release().split("-")[0],
                    "Compositor": vers.get("Umbriel", "?").replace("umbriel", "Umbriel"),
                    "Shell": re.sub(r"\bv(?=\d)", "", vers.get("Noctalia", "?").replace("noctalia", "Noctalia")),
                    "Sidera": data or "?"},
        "bateria": _bateria(), "uso": _uso() if cfg["uso"] else None, "rede": _rede(), "conf": cfg,
    }


def sobre_texto(d: dict | None = None) -> str:
    """O texto do botão "Copiar informações" (e da TUI). Sem nº de série nem IP."""
    d = d or sobre_dados()
    c, m, v, a, b = d["cpu"], d["mem"], d["video"], d["disco"], d["bateria"]
    linhas = [f"{d['nome']} ({d['produto']})", f"{d['os']} · Sidera de {d['sistema']['Sidera']}", "",
              f"Processador: {c['nome']} — {c['nucleos']}, {c['freq']}",
              f"Memória: {m['total']} {m['tipo'] if m['detectado'] else ''} · swap {m['swap']}".replace("  ", " "),
              f"Vídeo: {v['placa']} · tela {v['tela']} · escala {v['escala']}",
              f"Armazenamento: {a['nome']} ({a['disco']}) · {a['sistema']} · criptografia {a['luks']}",
              f"Kernel: {d['sistema']['Kernel']} · {d['sistema']['Compositor']} · {d['sistema']['Shell']}"]
    if b:
        linhas.append(f"Bateria: {b['carga']} · saúde {b['saude']} · limite {b['limite']}")
    if d["uso"]:
        linhas.append(f"Uso agora: ligado há {d['uso']['ligado']} · disco livre {d['uso']['disco']} · "
                      f"memória {d['uso']['memoria']}")
    return "\n".join(linhas)


def sobre_serial() -> Resultado:
    """Nº de série (só root lê o product_serial): pelo ajudante, na hora, sem guardar."""
    return _ajudante("dmi-serial")


def sobre_renomear(nome: str) -> Resultado:
    nome = nome.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}", nome):
        return False, "Nome inválido: letras, números e hífen (até 63)."
    ok, out = run("hostnamectl", "set-hostname", nome, timeout=120)        # o polkit pede a senha
    return (True, f"Nome do PC: {nome}") if ok else (False, out or "o hostnamectl recusou")


def sobre_foto_tratar(src: Path) -> Resultado:
    """Trata a foto do notebook UMA vez: duotone #0A0E1A→#4F8CFF, recorte 25:16, cantos arredondados."""
    from PIL import Image, ImageDraw, ImageOps
    try:
        img = ImageOps.exif_transpose(Image.open(src)).convert("L")
    except (OSError, ValueError) as e:
        return False, f"não consegui abrir a imagem: {e}"
    img = ImageOps.fit(ImageOps.autocontrast(img, cutoff=1), (750, 480), Image.LANCZOS)
    cor = ImageOps.colorize(img, black="#0A0E1A", white="#4F8CFF", mid="#1B2F66").convert("RGBA")
    mascara = Image.new("L", cor.size, 0)
    ImageDraw.Draw(mascara).rounded_rectangle((0, 0, *cor.size), radius=48, fill=255)
    cor.putalpha(mascara)
    SOBRE_FOTO.parent.mkdir(parents=True, exist_ok=True)
    cor.save(SOBRE_FOTO)
    return True, f"Foto tratada e guardada em {curto(SOBRE_FOTO)}."


# Logos dos selos: UMA vaga por componente (processador e vídeo integrado têm logos separados, cada módulo
# de RAM tem o seu). Cada vaga: arquivo ~/.config/sidera/logos/<vaga>.png|svg, liga/desliga e o termo da busca
# (guardados em ~/.config/sidera/sobre-logos.json). Buscados na internet (Simple Icons + Wikimedia Commons) ou
# escolhidos à mão. Só o termo da busca sai do computador.
LOGOS_BUSCA = CACHE / "logos-busca"
LOGOS_CONF = CFG / "sidera" / "sobre-logos.json"
_UA = {"User-Agent": "Sidera/1.0 (desktop)"}


def _logos_conf() -> dict:
    try:
        c = json.loads(LOGOS_CONF.read_text())
        return c if isinstance(c, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _logos_conf_gravar(c: dict) -> None:
    LOGOS_CONF.parent.mkdir(parents=True, exist_ok=True)
    LOGOS_CONF.write_text(json.dumps(c, ensure_ascii=False, indent=1))


def _logo_arquivo(vaga: str) -> Path | None:
    for ext in (".svg", ".png"):
        f = SOBRE_LOGOS / f"{vaga}{ext}"
        if f.is_file():
            return f
    return None


def sobre_logo_ligado(vaga: str) -> bool:
    return _logos_conf().get(vaga, {}).get("ligado", True)


def sobre_logo_de(vaga: str) -> Path | None:
    """O logo que aparece na vaga: o arquivo dela, se a vaga estiver ligada."""
    return _logo_arquivo(vaga) if vaga and sobre_logo_ligado(vaga) else None


def sobre_logo_os() -> Path | None:
    """Logo do sistema: o escolhido; sem escolha, o do próprio Fedora (/etc/os-release); desligado = nenhum."""
    if not sobre_logo_ligado("os"):
        return None
    return _logo_arquivo("os") or sobre_logo_fedora()


def sobre_logo(*nomes: str) -> Path | None:
    """Compatibilidade: logo por vaga (nomes antigos de fabricante não valem mais, ver _logos_migrar)."""
    return next((f for n in nomes if (f := sobre_logo_de(_slug(n or "")))), None)


def _sugestoes(*termos: str) -> list[str]:
    vistos, r = set(), []
    for t in termos:
        t = re.sub(r"\s+", " ", (t or "").strip())
        if t and t not in ("?", "CPU", "GPU", "RAM", "DISCO") and t.lower() not in vistos:
            vistos.add(t.lower())
            r.append(t)
    return r


def _prefixos(txt: str) -> list[str]:
    """"AMD Ryzen 5 PRO 4650U" → do mais específico ao mais genérico."""
    p = txt.split()
    return [" ".join(p[:n]) for n in range(len(p), 0, -1)]


def _nome_fab(fab: str) -> str:
    return fab.title() if fab.isupper() and len(fab) > 4 else fab


def _wifi_placa() -> tuple[str, str, str]:
    """(fabricante, modelo, geração) da placa de rede sem fio (lspci)."""
    ok, out = run("lspci", "-mm")
    for l in out.splitlines() if ok else []:
        c = re.findall(r'"([^"]*)"', l)
        if len(c) >= 3 and c[0] == "Network controller":
            fab = re.sub(r"\s*(Semiconductor|Corporation|Co\.,? Ltd\.?|Inc\.?|Technology|Communications)\b.*$", "", c[1]).strip()
            mod = (re.search(r"\b([A-Z]{2,}\d{3,}[A-Z]*|AX\d{3}|AC \d{4})\b", c[2]) or re.search(r"(.+)", c[2])).group(1)
            ger = "Wi-Fi 7" if "be" in c[2].lower() and "802.11be" in c[2] else "Wi-Fi 6" if "802.11ax" in c[2] or "AX" in c[2] \
                else "Wi-Fi 5" if "802.11ac" in c[2] else "Wi-Fi"
            return fab, mod, ger
    return "", "", ""


def sobre_logo_vagas(d: dict | None = None) -> list[dict]:
    """Todas as vagas de logo: [{slug, grupo, rotulo, sugestoes, busca, ligado, arquivo, atual, antigos}]."""
    d = d or sobre_dados()
    c, v, a = d["cpu"], d["video"], d["disco"]
    marca, linha = d["marca"], d["linha"]
    wfab, wmod, wger = _wifi_placa()
    bat = next(iter(sorted(Path("/sys/class/power_supply").glob("BAT*"))), None)
    bfab = _ler(bat / "manufacturer") if bat else ""
    vfab = _nome_fab(v["fabricante"])
    ssd = re.search(r"\bS?(NV\d|A\d{3}|KC\d{3,4}|FURY)\w*", a["nome"]) if a["fabricante"].upper() == "KINGSTON" else None
    lista = [
        ("marca", "Notebook", f"Marca: {marca}", [marca, _empresa(marca)], [marca]),
        ("linha", "Notebook", f"Linha: {linha}", [linha, f"{marca} {linha}", marca], [linha]),
        ("os", "Notebook", f"Sistema: {d['os']}", [re.sub(r"\s+[\d.]+$", "", d["os"]).split()[0],
                                                    re.sub(r"\s+[\d.]+$", "", d["os"]), d["os"]], []),
        ("cpu", "Processador", f"Processador: {c['nome']}",
         _prefixos(c["completo"]) + _prefixos(c["nome"]) + [c["fabricante"]], [c["fabricante"]]),
        ("video", "Vídeo", f"Vídeo: {v['placa']}",
         [f"{vfab} {v['nome']}"] + _prefixos(v["nome"]) + [f"{vfab} Radeon" if vfab == "AMD" else "", vfab], [v["fabricante"]]),
    ]
    for m in d["mem"]["modulos"]:
        lista.append((m["vaga"], "Memória", f"Memória {m['vaga'][4:]}: {m['nome']}",
                      [f"{m['fabricante']} {m['linha']}" if m["linha"] else "", _empresa(m["fabricante"]),
                       m["fabricante"], m["linha"], m["peca"]], [m["fabricante"]]))
    lista += [
        ("disco", "Armazenamento", f"Armazenamento: {a['nome']}",
         [f"{_nome_fab(a['fabricante'])} {ssd.group(1)}" if ssd else "", _empresa(a["fabricante"]),
          _nome_fab(a["fabricante"]), a["nome"], "NVMe"],
         [a["fabricante"]]),
        ("rede", "Rede", f"Rede sem fio: {wfab} {wmod}".strip(),
         [_empresa(wfab) or wfab, wfab, f"{wfab} {wmod}", wger, "Wi-Fi"], [wfab]),
    ]
    if bat:
        lista.append(("bateria", "Bateria", f"Bateria: {bfab or '?'}", [bfab, marca], []))
    lista += [("kernel", "Sistema", "Kernel: Linux", ["Linux", "Tux", "Linux kernel"], ["kernel"]),
              ("umbriel", "Sistema", "Compositor: Umbriel", ["Umbriel", "Wayland"], ["umbriel"]),
              ("noctalia", "Sistema", "Shell: Noctalia", ["Noctalia", "Quickshell"], ["noctalia"]),
              ("sidera", "Sistema", "Sidera", ["Sidera"], ["sidera"])]
    cfg = _logos_conf()
    vagas = []
    for slug, grupo, rot, sug, antigos in lista:
        sug = _sugestoes(*sug)
        cv = cfg.get(slug, {})
        arq = _logo_arquivo(slug)
        ligado = cv.get("ligado", True)
        vagas.append({"slug": slug, "grupo": grupo, "rotulo": rot, "sugestoes": sug,
                      "busca": cv.get("busca") or next((x for x in sug if not re.search(r"\d{4}", x)),
                                                       sug[0] if sug else rot.split(": ")[-1]), "ligado": ligado,
                      "arquivo": arq, "atual": arq if ligado else None,
                      "antigos": [_slug(x) for x in antigos if x and x not in ("?", "GPU", "DISCO")]})
    _logos_migrar(vagas, cfg)
    return vagas


def _logos_migrar(vagas: list[dict], cfg: dict) -> None:
    """Uma vez: logos antigos com nome de fabricante (amd.svg…) passam para a PRIMEIRA vaga que os usava
    (amd.svg → cpu; o vídeo integrado fica sem logo até o usuário escolher o dele)."""
    if cfg.get("_migrado"):
        return
    usados = set()
    for v in vagas:
        for n in v["antigos"]:
            f = _logo_arquivo(n)
            if f and n not in usados and n != v["slug"] and not v["arquivo"]:
                usados.add(n)
                destino = SOBRE_LOGOS / f"{v['slug']}{f.suffix}"
                f.rename(destino)
                v["arquivo"] = destino
                v["atual"] = destino if v["ligado"] else None
                break
    cfg["_migrado"] = True
    _logos_conf_gravar(cfg)


def sobre_logo_ligar(vaga: str, ligado: bool) -> Resultado:
    c = _logos_conf()
    c.setdefault(vaga, {})["ligado"] = bool(ligado)
    _logos_conf_gravar(c)
    return True, f"Logo de {vaga} {'ligado' if ligado else 'desligado (selo de texto)'}."


def sobre_logo_busca_definir(vaga: str, termo: str) -> Resultado:
    """Guarda o termo da busca da vaga (vazio = volta à sugestão do hardware)."""
    c = _logos_conf()
    termo = re.sub(r"\s+", " ", termo or "").strip()[:80]
    if termo:
        c.setdefault(vaga, {})["busca"] = termo
    else:
        c.get(vaga, {}).pop("busca", None)
    _logos_conf_gravar(c)
    return True, f"Busca de {vaga}: {termo or 'sugestão do hardware'}."


def _baixar(url: str, destino: Path, limite: int = 2_000_000) -> bool:
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=15) as r:
            dados = r.read(limite + 1)
        if not dados or len(dados) > limite:
            return False
        destino.write_bytes(dados)
        return True
    except OSError:
        return False


_LIMITADO = {"ate": 0.0}                                # a Wikimedia pediu para esperar (HTTP 429)


def _api_json(url: str) -> dict:
    import urllib.error
    import urllib.request
    if time.time() < _LIMITADO["ate"]:
        return {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=15) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            _LIMITADO["ate"] = time.time() + 120
        return {}
    except (OSError, ValueError):
        return {}


def _commons(consulta: str, limite: int = 20) -> list[dict]:
    import urllib.parse
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                                "gsrlimit": limite, "gsrsearch": consulta, "prop": "imageinfo",
                                "iiprop": "url|mime", "iiurlwidth": 250})   # 250 = tamanho padrão de miniatura
    paginas = _api_json(f"https://commons.wikimedia.org/w/api.php?{q}").get("query", {}).get("pages", {})
    return sorted(paginas.values(), key=lambda p: p.get("index", 99))


# Nome da empresa como está na Wikipédia (o nome curto é ambíguo: "Kingston" é cidade e time de hóquei)
_EMPRESAS = {"kingston": "Kingston Technology", "smart modular": "SMART Modular Technologies",
             "samsung": "Samsung Electronics", "sk hynix": "SK Hynix", "micron": "Micron Technology",
             "crucial": "Crucial (brand)", "corsair": "Corsair Gaming", "adata": "ADATA", "g.skill": "G.Skill",
             "realtek": "Realtek", "intel": "Intel", "amd": "AMD", "nvidia": "Nvidia", "lenovo": "Lenovo",
             "western digital": "Western Digital", "wdc": "Western Digital", "seagate": "Seagate Technology",
             "sandisk": "SanDisk", "mediatek": "MediaTek", "qualcomm": "Qualcomm", "broadcom": "Broadcom"}


def _empresa(nome: str) -> str:
    return _EMPRESAS.get((nome or "").lower(), "")


def _wikipedia_imagens(busca: str) -> list[tuple[str, str]]:
    """Imagem principal (logo do infobox) do artigo da Wikipédia com esse título e dos que a busca acha:
    [(nome, url)]. Uma consulta só."""
    import urllib.parse
    q = urllib.parse.urlencode({"action": "query", "format": "json", "generator": "search", "gsrsearch": busca,
                                "gsrlimit": 6, "prop": "pageimages", "piprop": "thumbnail|name",
                                "pithumbsize": 250})
    paginas = _api_json(f"https://en.wikipedia.org/w/api.php?{q}").get("query", {}).get("pages", {})
    paginas = sorted(paginas.values(), key=lambda p: (p.get("title", "").lower() != busca.lower(), p.get("index", 99)))
    return [(f"{p['title']} (Wikipédia)", p["thumbnail"]["source"]) for p in paginas
            if p.get("thumbnail") and p.get("pageimage", "").lower().endswith((".svg", ".png"))]


def sobre_logo_buscar(busca: str, maximo: int = 18) -> tuple[bool, list[dict], str]:
    """Baixa variações do logo para uma pasta de cache: [{caminho, nome, fonte}]. Aceita qualquer termo
    ("AMD Ryzen 5 PRO", "Radeon Vega", "Kingston FURY"…); com poucos resultados, tenta o termo mais curto."""
    busca = re.sub(r"\s+", " ", busca or "").strip()
    if not busca:
        return False, [], "Digite o que buscar."
    pasta = LOGOS_BUSCA / _slug(busca)
    indice = pasta / "resultado.json"
    try:                                                # a mesma busca de novo (até 1 dia) não sai do PC
        if time.time() - indice.stat().st_mtime < 86400:
            achados = [dict(a, caminho=pasta / a["caminho"]) for a in json.loads(indice.read_text())]
            if all(a["caminho"].is_file() for a in achados) and achados:
                return True, achados, f"{len(achados)} variação(ões) para “{busca}” (busca de hoje): escolha uma."
    except (OSError, ValueError, KeyError, TypeError):
        pass
    shutil.rmtree(pasta, ignore_errors=True)
    pasta.mkdir(parents=True, exist_ok=True)
    achados, urls = [], set()

    def pegar(url: str, nome: str, fonte: str, ext: str = ".png") -> None:
        if url in urls or len(achados) >= maximo:
            return
        urls.add(url)
        f = pasta / f"{len(achados):02d}{ext}"
        time.sleep(0.15)                                # sem rajada: a Wikimedia limita quem pede demais
        if _baixar(url, f):
            achados.append({"caminho": f, "nome": nome, "fonte": fonte})

    # Simple Icons: o slug é o nome sem espaços (termo inteiro e a 1ª palavra, que costuma ser a marca)
    empresa = _empresa(busca.split()[0]) if _empresa(busca.split()[0]).lower() != busca.lower() else ""
    for si in dict.fromkeys(re.sub(r"[^a-z0-9]", "", x.lower()) for x in (busca, empresa, busca.split()[0]) if x):
        for cor, nome in (("", "cor da marca"), ("/ffffff", "branco"), ("/8FB8FF", "azul Sidera")):
            antes = len(achados)
            pegar(f"https://cdn.simpleicons.org/{si}{cor}", f"{si} · {nome}", "Simple Icons (CC0)", ".svg")
            if len(achados) == antes and not cor:
                break                                   # esse nome não está no Simple Icons
    # Wikipédia (logo do infobox) e Commons; com menos de 6 achados tenta o termo mais curto (até 3 termos,
    # para não sobrecarregar a API: ela devolve 429 se o mesmo PC pergunta demais)
    # o nome curto da marca é ambíguo ("Kingston"): no lugar dele vai o nome da empresa ("Kingston Technology")
    termos = [t for t in _prefixos(busca)[:3] if not (empresa and t.lower() == busca.split()[0].lower())]
    for termo in dict.fromkeys(termos + ([empresa] if empresa else [])):
        palavras = [w.lower() for w in termo.split()]
        for nome, url in _wikipedia_imagens(termo):
            if all(w in nome.lower() for w in palavras):   # "Kingston University" não é a Kingston Technology
                pegar(url, nome, "Wikipédia")
        for p in _commons(f"{termo} logo"):
            info = (p.get("imageinfo") or [{}])[0]
            titulo = p.get("title", "").removeprefix("File:").rsplit(".", 1)[0]
            if info.get("mime") not in ("image/svg+xml", "image/png") or not info.get("thumburl") \
                    or not all(w in titulo.lower() for w in palavras):
                continue                                # fotos e imagens que não são do termo ficam de fora
            pegar(info["thumburl"], titulo[:48], "Wikimedia Commons")
        if len(achados) >= 6:
            break
    if not achados:
        if time.time() < _LIMITADO["ate"]:
            return False, [], "A Wikimedia pediu para esperar (muitas buscas seguidas): tente em 2 minutos."
        return False, [], f"Nada encontrado para “{busca}” (tente outro termo, ou sem conexão)."
    if time.time() < _LIMITADO["ate"]:                 # parcial: não guarda, para a próxima busca trazer tudo
        return True, achados, f"{len(achados)} variação(ões) para “{busca}” (a Wikimedia limitou: busque de novo " \
                              "em 2 minutos para ver mais)."
    indice.write_text(json.dumps([dict(a, caminho=a["caminho"].name) for a in achados], ensure_ascii=False))
    return True, achados, f"{len(achados)} variação(ões) para “{busca}”: escolha uma."


def sobre_logo_definir(slug: str, src: Path) -> Resultado:
    """Usa uma imagem (da busca ou escolhida à mão) como logo da vaga `slug` (e liga a vaga)."""
    src = Path(src)
    ext = src.suffix.lower()
    if not src.is_file() or ext not in (".svg", ".png", ".jpg", ".jpeg", ".webp"):
        return False, "Arquivo não encontrado (use .svg, .png, .jpg ou .webp)."
    SOBRE_LOGOS.mkdir(parents=True, exist_ok=True)
    for e in (".svg", ".png"):
        (SOBRE_LOGOS / f"{slug}{e}").unlink(missing_ok=True)
    if ext in (".svg", ".png"):
        shutil.copyfile(src, SOBRE_LOGOS / f"{slug}{ext}")
    else:
        from PIL import Image
        Image.open(src).convert("RGBA").save(SOBRE_LOGOS / f"{slug}.png")
    sobre_logo_ligar(slug, True)
    return True, f"Logo de {slug} trocado."


def sobre_logo_remover(slug: str) -> Resultado:
    for ext in (".svg", ".png"):
        (SOBRE_LOGOS / f"{slug}{ext}").unlink(missing_ok=True)
    return True, f"Logo de {slug} apagado: volta o selo de texto."


def sobre_abrir_logos() -> Resultado:
    SOBRE_LOGOS.mkdir(parents=True, exist_ok=True)
    leia = SOBRE_LOGOS / "LEIA-ME.txt"
    leia.write_text("Logos do Sobre o sistema (visual Com selos). O Sidera não traz logos de marcas.\n"
                    "Um arquivo por vaga (.png ou .svg), com o nome da vaga:\n"
                    "  marca  linha  os  cpu  video  ram-1  ram-2 …  disco  rede  bateria\n"
                    "  kernel  umbriel  noctalia  sidera\n"
                    "Ligar/desligar cada um e buscar na internet: app Sidera → Sobre o sistema → Logos…\n")
    abrir("xdg-open", str(SOBRE_LOGOS))
    return True, f"Pasta de logos: {curto(SOBRE_LOGOS)}"


def sobre_atualizacoes() -> Resultado:
    abrir(sys.executable, str(Path(__file__).resolve().with_name("sidera-app")), "--atualizacoes")
    return True, "Abrindo as Atualizações."


# ================================================================ foto do perfil (20/12)
AVATAR = DADOS_USUARIO / "sidera" / "avatar.png"


def avatar_aplicar(src: Path) -> tuple[bool, list[tuple[str, bool, str]], str]:
    """Copia a foto (quadrada, 512 px) para ~/.local/share/sidera/avatar.png e aplica em todos os lugares.
    Devolve (tudo ok, [(lugar, ok, detalhe)], resumo)."""
    from PIL import Image, ImageOps
    try:
        img = ImageOps.fit(ImageOps.exif_transpose(Image.open(src)).convert("RGB"), (512, 512), Image.LANCZOS)
    except (OSError, ValueError) as e:
        return False, [], f"não consegui abrir a imagem: {e}"
    AVATAR.parent.mkdir(parents=True, exist_ok=True)
    img.save(AVATAR)
    r: list[tuple[str, bool, str]] = []
    ok, out = nmsg("config-set", "shell.avatar_path", literal_toml(str(AVATAR)))
    r.append(("Noctalia", ok, "" if ok else out))
    try:
        for f in (HOME / ".face", HOME / ".face.icon"):
            if f.is_symlink() or f.exists():
                f.unlink()
        shutil.copyfile(AVATAR, HOME / ".face")
        (HOME / ".face.icon").symlink_to(".face")
        r.append(("~/.face e ~/.face.icon", True, ""))
        r.append(("rofi (lê ~/.face)", True, ""))
    except OSError as e:
        r.append(("~/.face e ~/.face.icon", False, str(e)))
    ok, out = run("busctl", "call", "org.freedesktop.Accounts", f"/org/freedesktop/Accounts/User{os.getuid()}",
                  "org.freedesktop.Accounts.User", "SetIconFile", "s", str(AVATAR), timeout=120)
    try:                                               # o estilo Constelação usa a foto numa imagem pronta
        if bloqueio_conf()["estilo"] == "constelacao":
            bloqueio_imagens()
    except (OSError, ImportError) as e:
        r.append(("Bloqueio Constelação", False, str(e)))
    r.append(("AccountsService (login e bloqueio)", ok, "" if ok else out.splitlines()[-1] if out else "falhou"))
    if nova_aba_status().get("pasta"):
        ok, out = nova_aba_avatar("sistema")
        r.append(("Firefox (página nova)", ok, "" if ok else out))
    else:
        r.append(("Firefox (página nova)", False, "sem perfil do Firefox"))
    tudo = all(o for _, o, _ in r)
    resumo = "Aplicado em: " + ", ".join(n for n, o, _ in r if o)
    falhas = [f"{n} ({m})" for n, o, m in r if not o]
    if falhas:
        resumo += ". Falhou: " + "; ".join(falhas)
    return tudo, r, resumo


EXTRAS_BUSCA += [
    ("atualizacoes", "atualizacoes_lista", "Atualizações",
     "atualizar atualização update upgrade dnf fedora noctalia flatpak flathub firmware fwupd segurança pacote kernel versão nova histórico reiniciar automática avisar desligada",
     "Segurança, sistema, Noctalia, Sidera e aplicativos: o que há de novo, o que entra sozinho e o que avisa antes."),
    ("sobre_sistema", "sobre_sistema", "Sobre o sistema",
     "sobre sistema hardware processador memória ram vídeo disco ssd bateria rede wifi ip série hostname nome do pc "
     "renomear selos foto logos atualizações copiar imagem",
     "Modelo, processador, memória, vídeo, disco, bateria, rede e uso agora; visual Simples ou Com selos."),
    ("avatar", "avatar", "Sistema → Foto do perfil",
     "foto perfil avatar usuário face login bloqueio greeter rofi firefox",
     "Escolhe a foto do perfil e aplica no Noctalia, login/bloqueio, ~/.face, rofi e página nova do Firefox."),
    ("boot", "boot", "Sistema → Tela de boot",
     "boot tela de boot plymouth órbita nanquim acompanhar tema vésper ligar inicialização animação initramfs senha do disco",
     "Ao ligar, desligar e pedir a senha do disco: acompanha o tema, fica sempre em uma ou volta à do sistema."),
    ("login", "login", "Sistema → Tela de login",
     "login tela de login entrar greeter greetd noctalia nanquim mangá acompanhar tema senha usuário",
     "Onde você digita a senha ao ligar ou ao sair: acompanha o tema, ou fica sempre na do Sidera ou na do Nanquim."),
    ("constelacao", "constelacao", "Sistema → Constelação, o monitor de sistema",
     "constelação monitor sistema gerenciador de tarefas processos programas cpu memória temperatura uso histórico avisos btop",
     "Abre o monitor na janela ou no terminal e liga o histórico com a janela fechada."),
]


if __name__ == "__main__" and len(sys.argv) == 2 and sys.argv[1] == "vigia-teclados":
    vigia_teclados()                                 # no fim: usa avisar, commit etc., definidos acima


# Página inicial do Firefox pelo instalar.sh/desinstalar.sh (no fim: usa funções definidas acima).
# nova-aba preparar | sessao | papel | energia | ligar | desligar | status   (sessao, papel e energia: ganchos do Noctalia)
if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "nova-aba":
    _cmd = {"preparar": nova_aba_preparar, "sessao": nova_aba_sessao, "papel": nova_aba_papel, "energia": nova_aba_energia, "ligar": lambda: nova_aba_ligar(True),
            "desligar": lambda: nova_aba_ligar(False),
            "status": lambda: (True, nova_aba_resumo())}.get(sys.argv[2])
    if not _cmd:
        sys.exit("uso: sidera_comum.py nova-aba preparar|sessao|papel|energia|ligar|desligar|status")
    _ok, _msg = _cmd()
    print(_msg)
    sys.exit(0 if _ok else 1)
