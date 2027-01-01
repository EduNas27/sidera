"""sidera_lingua — outras línguas nos programas do Sidera.

O código continua escrito em português, e o texto em português é a chave. Quando a língua escolhida é
outra, o texto é trocado na hora de ir para a tela; sem tradução nela, aparece em inglês, e por fim em português.

Dicionários: um JSON por língua em idiomas/, ao lado deste arquivo, ou em ~/.local/share/sidera/idiomas
(vence o de fábrica). "_nome" é o nome da língua na lista. Língua nova = arquivo novo (pt.json não existe).
  "Papel de parede": "Wallpaper"          texto inteiro
  "Apagar {0}?": "Delete {0}?"            {0}, {1}… guardam o que varia
  "Aberto\u00a7porta": "Open"                  só onde o programa pede tr("Aberto", "porta")

Num programa: `import sidera_lingua as sl`, depois `sl.ligar_gtk()` (GTK/libadwaita) ou `sl.ligar_textual()`
(terminal), antes de montar a tela. Fora delas, sl.tr("texto"). A escolha mora em ~/.config/sidera/idioma.conf
e vale quando o programa abre. Linha de comando: `sidera_lingua.py filtro` traduz as linhas que recebe.
"""
from __future__ import annotations

import functools
import html
import json
import os
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent / "idiomas"
MINHAS = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "sidera" / "idiomas"
CONF = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sidera" / "idioma.conf"
PADRAO = "pt"

_mapa: dict[str, str] = {}
_moldes: list[tuple[re.Pattern, str]] = []
_rotulos: dict[str, str] = {}            # nome do ajuste em minúsculas, como sai nos avisos
_lingua: str | None = None
_trocas: dict[str, str] = {}            # texto → outro texto em português, antes de traduzir (a mascote escondida usa)


# ------------------------------------------------------------------ escolha
def _ler(pasta: Path, lingua: str) -> dict:
    try:
        d = json.loads((pasta / f"{lingua}.json").read_text(encoding="utf-8"))
        return {k: v for k, v in d.items() if isinstance(v, str) and v} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def linguas() -> list[tuple[str, str]]:
    """[(código, nome)] das línguas instaladas, com o português na frente."""
    cods = {p.stem for d in (AQUI, MINHAS) if d.is_dir() for p in d.glob("*.json")} - {PADRAO}
    return [(PADRAO, "Português"), *((c, (_ler(MINHAS, c).get("_nome") or _ler(AQUI, c).get("_nome") or c)) for c in sorted(cods))]


def escolhida() -> str:
    """O que está gravado: um código de língua ou "auto" (a do sistema)."""
    try:
        m = re.search(r'^IDIOMA="?([A-Za-z_-]+)"?\s*$', CONF.read_text(), re.M)
        return m.group(1) if m else PADRAO
    except OSError:
        return PADRAO


def definir(cod: str) -> bool:
    if cod != "auto" and cod not in dict(linguas()):
        return False
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".tmp")
    tmp.write_text(f'# Língua dos programas do Sidera: pt, en, es… ou auto (a do sistema)\nIDIOMA="{cod}"\n')
    tmp.replace(CONF)
    return True


def _resolver() -> str:
    cod, tem = escolhida(), dict(linguas())
    if cod == "auto":
        do_sistema = next((v for v in (os.environ.get(k) for k in ("LC_ALL", "LC_MESSAGES", "LANG")) if v), "")
        cod = re.split(r"[_.@]", do_sistema)[0].lower()
    return cod if cod in tem else PADRAO


def lingua() -> str:
    if _lingua is None:
        usar(_resolver())
    return _lingua


def decimal(s: str) -> str:
    """Número pronto com ponto: troca por vírgula, menos nas línguas que escrevem com ponto."""
    return s if lingua() in ("en", "zh", "ja", "ko") else s.replace(".", ",")


def usar(cod: str, extra: dict | None = None) -> None:
    """Carrega uma língua neste programa (sem gravar a escolha). `extra`: dicionário do próprio programa."""
    global _lingua
    _lingua = cod
    _mapa.clear()
    _moldes.clear()
    _rotulos.clear()
    _achar.cache_clear()
    if cod != PADRAO:
        for k, v in {**(_ler(AQUI, "en") if cod != "en" else {}), **_ler(AQUI, cod), **(extra or {}), **_ler(MINHAS, cod)}.items():
            if k.startswith("_"):
                continue
            if re.search(r"\{\d\}", k):
                rx = re.sub(r"\\\{\d\\\}", "(.+?)", re.escape(k))
                _moldes.append((re.compile(rx, re.S), v))
            else:
                _mapa[k] = v
                if len(k) < 80 and "\n" not in k and "§" not in k:
                    _rotulos.setdefault(k.split(" (")[0].lower(), v.split(" (")[0].lower())
                    _rotulos[k.lower()] = v.lower()
        _moldes.sort(key=lambda m: -len(m[0].pattern))


# ------------------------------------------------------------------ tradução
def _conhecido(s: str) -> str | None:
    if s in _mapa:
        return _mapa[s]
    if "&" in s and (cru := html.unescape(s)) != s and cru in _mapa:      # texto escapado para o Pango
        return html.escape(_mapa[cru], quote=False)
    return None


def _rotulo(x: str) -> str | None:
    """A tradução de um nome em minúsculas, também quando ele vem de um molde ("aba {0}")."""
    if x in _rotulos:
        return _rotulos[x]
    for rx, v in _moldes:
        if m := rx.fullmatch(x[:1].upper() + x[1:]):
            pecas = [_valor(g) for g in m.groups()]
            if None not in pecas:
                return re.sub(r"\{(\d)\}", lambda k: pecas[int(k[1])] if int(k[1]) < len(pecas) else k[0], v).lower()
    return None


def _valor(x: str) -> str | None:
    """Um valor dos avisos: conhecido, ou só número e unidade."""
    return _rotulos.get(x, None if ", " in x or re.search(r"[^\W\d_]{3}", x) else x)


def _ajuste(p: str) -> str | None:
    """Um "nome valor" dos avisos, se as duas partes forem conhecidas."""
    for m in reversed(list(re.finditer(" ", p))):
        if (v := _valor(p[m.end():])) is not None and (r := _rotulo(p[:m.start()])) is not None:
            return f"{r} {v}"
    return None


def _ajustes(s: str) -> str | None:
    """A lista dos avisos ("espessura da borda 2, cantos ligado"), ou None se alguma parte não for conhecida."""
    partes, saida, i = s.removesuffix(".").split(", "), [], 0
    while i < len(partes):
        for j in range(min(len(partes), i + 5), i, -1):                    # nomes e valores também têm vírgula
            if (v := _ajuste(", ".join(partes[i:j]))) is not None:
                saida.append(v)
                i = j
                break
        else:
            return None
    return ", ".join(saida) + ("." if s.endswith(".") else "")


@functools.lru_cache(maxsize=8192)
def _achar(s: str) -> str | None:
    """A tradução, ou None quando o texto não é conhecido."""
    if (v := _conhecido(s)) is not None:
        return v
    if m := re.fullmatch(r"<(a|b|i|tt|small|big)\b([^>]*)>([^<]+)</\1>", s):
        d = _achar(m[3])
        return None if d is None else f"<{m[1]}{m[2]}>{d}</{m[1]}>"
    for rx, v in _moldes:
        if m := rx.fullmatch(s):
            def peca(x, m=m):
                i = int(x[1]) + 1
                return (_achar(m[i]) or m[i]) if i <= m.re.groups else x[0]
            return re.sub(r"\{(\d)\}", peca, v)
    if (m := re.match(r"[^\w\s<>&~/.\"'(\[{-]+\s+", s)) and (d := _achar(s[m.end():])) is not None:      # ✦ Título
        return m[0] + d
    if (m := re.match(r"(.+?)\. (.+)", s, re.S)) and (r := _ajustes(m[1][:1].lower() + m[1][1:])) and (d := _achar(m[2])):
        return f"{r[:1].upper()}{r[1:]}. {d}"                              # aviso com recado
    for m in re.finditer(": ", s):
        if (r := _ajustes(s[m.end():])) is not None:                       # aviso: "Janelas: espessura da borda 2"
            return f"{_achar(s[:m.start()]) or s[:m.start()]}: {r}"
    for sep in (" · ", " • ", " → ", "   ", "\n"):
        if sep in s:
            partes = s.split(sep)
            t = [_achar(p.strip()) if p.strip() else None for p in partes]
            if any(x is not None for x in t):
                return sep.join(p if x is None else p.replace(p.strip(), x, 1) for p, x in zip(partes, t))
    melhor, nota, i = None, 0, s.find(": ")
    while i > 0:
        a, b = _achar(s[:i]), _achar(s[i + 2:])
        n = (a is not None) + (b is not None)
        if n > nota:
            melhor, nota = f"{s[:i] if a is None else a}: {s[i + 2:] if b is None else b}", n
        i = s.find(": ", i + 1)
    return melhor


def tr(s, onde: str = ""):
    """O texto na língua escolhida. O que não é texto, ou não tem tradução, volta como veio."""
    if type(s) is not str or len(s) > 4000 or not re.search(r"[^\W\d_]", s):
        return s
    if _trocas and s.strip() in _trocas:
        s = _trocas[s.strip()]
    if lingua() == PADRAO:
        return s
    miolo = s.strip()
    v = _mapa.get(f"{miolo}§{onde}") if onde else None
    v = _achar(miolo) if v is None else v
    return s if v is None else s.replace(miolo, v, 1)


def trocar(d: dict[str, str]) -> None:
    """Textos ditos de outro jeito. Chamar antes de ligar_gtk ou ligar_textual."""
    _trocas.clear()
    _trocas.update(d)


def outras_palavras(s: str) -> str:
    """O texto e a tradução juntos, para a busca achar nas duas línguas."""
    s = _trocas.get(s, s)
    t = tr(s)
    return s if t == s else f"{s} {t}"


# ------------------------------------------------------------------ GTK 4 e libadwaita
_PROPS = {"label", "title", "subtitle", "description", "tooltip_text", "tooltip_markup", "placeholder_text", "heading",
          "body", "button_label", "accept_label"}
_SETTERS = ("set_label", "set_title", "set_subtitle", "set_description", "set_tooltip_text", "set_tooltip_markup",
            "set_placeholder_text", "set_heading", "set_body", "set_button_label", "set_markup", "set_accept_label")
_gtk = False


def ligar_gtk(sempre: bool = False) -> None:
    """Troca os textos em tudo o que o GTK e a libadwaita mostram. Em português, só com trocas ou sempre=True (trocas que podem vir depois)."""
    global _gtk
    if (lingua() == PADRAO and not _trocas and not sempre) or _gtk:
        return
    _gtk = True
    import gi
    from gi.repository import Gio, GObject, Gtk
    modulos = [Gtk]
    try:
        gi.require_version("Adw", "1")
        from gi.repository import Adw
        modulos.append(Adw)
    except (ImportError, ValueError):
        pass

    def nascer(cls):
        original = cls.__init__

        @functools.wraps(original, assigned=(), updated=())
        def init(self, *a, **kw):
            for k in _PROPS & kw.keys():
                kw[k] = tr(kw[k])
            original(self, *a, **kw)
        cls.__init__ = init

    def primeiro(cls, nome, i=0):                     # traduz o argumento i de um método
        getattr(cls, nome, None)                      # o PyGObject só põe o método na classe quando alguém o usa
        original = cls.__dict__.get(nome)
        if original is None:
            return

        def metodo(self, *a):
            a = list(a)
            if len(a) > i:
                a[i] = tr(a[i])
            return original(self, *a)
        setattr(cls, nome, metodo)

    def fabrica(cls, nome, i=0):                      # idem, nas funções que criam o objeto
        original = getattr(cls, nome, None)
        if original is None:
            return

        def novo(*a):
            a = list(a)
            if len(a) > i:
                a[i] = [tr(x) for x in a[i]] if isinstance(a[i], (list, tuple)) else tr(a[i])
            return original(*a)
        setattr(cls, nome, staticmethod(novo))

    nascer(Gtk.Widget)
    for m in modulos:
        for nome in dir(m):
            cls = getattr(m, nome, None)
            if not (isinstance(cls, type) and issubclass(cls, GObject.Object)):
                continue
            if cls is not Gtk.Widget and "__init__" in cls.__dict__ and issubclass(cls, Gtk.Widget):
                nascer(cls)                            # classes com construtor próprio no PyGObject
            for c in cls.__mro__:                      # com classe própria no PyGObject (Widget), os métodos moram na de baixo
                if c.__name__ == cls.__name__:
                    for s in _SETTERS:
                        primeiro(c, s)
            for f in ("new_with_label", "new_with_mnemonic"):
                if f in cls.__dict__:
                    fabrica(cls, f)
    primeiro(Gtk.Label, "set_text")
    primeiro(Gtk.StringList, "append")
    fabrica(Gtk.Label, "new")
    fabrica(Gtk.StringList, "new")
    for cls in (Gtk.FileDialog, Gtk.AlertDialog):
        nascer(cls)
    if len(modulos) > 1:
        A = modulos[1]
        fabrica(A.Toast, "new")
        nascer(A.Toast)
        nascer(A.Toggle)
        primeiro(A.AlertDialog, "add_response", 1)
        primeiro(A.ViewStack, "add_titled", 2)
        primeiro(A.ViewStack, "add_titled_with_icon", 2)
    primeiro(Gtk.Stack, "add_titled", 2)
    primeiro(Gio.Menu, "append")
    primeiro(Gio.Menu, "append_section")
    primeiro(Gio.Menu, "append_submenu")


# ------------------------------------------------------------------ Textual (terminal)
_textual = False


def ligar_textual(sempre: bool = False) -> None:
    global _textual
    if (lingua() == PADRAO and not _trocas and not sempre) or _textual:
        return
    _textual = True
    from textual.app import App
    from textual.widgets import Button, Input, Select, Static
    from textual.widgets._footer import FooterKey
    from textual.widgets._toggle_button import ToggleButton

    def envolver(cls, nome, pos=0, chaves=()):
        original = getattr(cls, nome)

        @functools.wraps(original)
        def metodo(self, *a, **kw):
            a = list(a)
            if 0 <= pos < len(a):
                a[pos] = tr(a[pos])
            for k in chaves:
                if k in kw:
                    kw[k] = tr(kw[k])
            return original(self, *a, **kw)
        setattr(cls, nome, metodo)

    envolver(Static, "__init__", 0, ("content",))
    envolver(Static, "update", 0, ("content",))
    envolver(Button, "__init__", 0, ("label", "tooltip"))
    envolver(Button, "validate_label", 0)
    envolver(ToggleButton, "__init__", 0, ("label",))
    envolver(Input, "__init__", 1, ("placeholder",))
    envolver(App, "notify", 0, ("message", "title"))
    envolver(FooterKey, "__init__", 2, ("description",))

    def opcoes(nome):
        original = getattr(Select, nome)

        @functools.wraps(original)
        def metodo(self, options, *a, **kw):
            if "prompt" in kw:
                kw["prompt"] = tr(kw["prompt"])
            return original(self, [(tr(n), v) for n, v in options], *a, **kw)
        setattr(Select, nome, metodo)
    opcoes("__init__")
    opcoes("set_options")


if __name__ == "__main__":
    if sys.argv[1:] == ["filtro"]:
        for linha in sys.stdin:                       # aceita o formato do rofi: texto\0opções e \0message\x1ftexto
            texto, sep, resto = linha.rstrip("\n").partition("\0")
            if not texto and resto.startswith("message\x1f"):
                resto = "message\x1f" + tr(resto[8:])
            print(tr(texto) + sep + resto)
    elif len(sys.argv) == 3 and sys.argv[1] == "definir":
        sys.exit(0 if definir(sys.argv[2]) else "língua desconhecida: " + sys.argv[2])
    elif not sys.argv[1:]:
        print(f"{escolhida()} → {lingua()}")
        print("\n".join(f"  {c}  {n}" for c, n in linguas()))
    else:
        sys.exit(__doc__)
