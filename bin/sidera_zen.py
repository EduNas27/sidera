"""Zen Browser (Flatpak) no Sidera: cores do Noctalia, fonte, página inicial e nova aba (app e TUI só chamam daqui).

Três lugares, todos do usuário (nada pede senha) e todos desfeitos por `restaurar`:
- extensão "systemconfig" do Flatpak (~/.local/share/flatpak/extension): autoconfig com defaultPref, a página e a nova aba;
- permissões só de leitura (flatpak override --user) para as cores e para a pasta da página;
- chrome/ e user.js do perfil: só com o Zen fechado, em linhas marcadas com "sidera".
"""
import configparser
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

import sidera_comum as sc

APP = "app.zen_browser.zen"
CASA = sc.HOME / ".var" / "app" / APP
RAIZES = (CASA / ".zen", CASA / "config" / "zen")             # 1.28b usa a primeira
_DADOS = Path(os.environ.get("XDG_DATA_HOME") or sc.HOME / ".local/share")
EXTENSAO = _DADOS / "flatpak" / "extension" / f"{APP}.systemconfig" / os.uname().machine / "stable"
PERMISSOES = _DADOS / "flatpak" / "overrides" / APP
CORES = Path(os.environ.get("XDG_CACHE_HOME") or sc.HOME / ".cache") / "noctalia" / "zen-browser"
CONF = sc.CFG / "sidera" / "zen.conf"
ORIGEM = sc.DADOS / "sistema" / "zen"
MODELO = "zen-browser"                                        # id do modelo da comunidade no Noctalia
# VIDRO = transparência em % (0 = sólido); LATERAL = some | icones | aberta; CANTOS = raio da página em px
PADRAO = {"CORES": "1", "FONTE": "1", "INICIO": "1", "NOVA_ABA": "1", "VISUAL": "1", "VIDRO": "30", "LATERAL": "some", "CANTOS": "12"}
VIDRO_MAX = 40                                                # acima disto o texto some sobre um papel branco
LATERAIS = {                                                  # aplicadas uma vez a cada troca: depois vale o que a pessoa mudar no Zen
    "some": {"zen.view.compact.enable-at-startup": True, "zen.view.compact.hide-tabbar": True, "zen.view.compact.hide-toolbar": True, "zen.view.sidebar-expanded": True},
    "icones": {"zen.view.compact.enable-at-startup": False, "zen.view.sidebar-expanded": False},
    "aberta": {"zen.view.compact.enable-at-startup": False, "zen.view.sidebar-expanded": True},
}
_CSS, _JS = "/* sidera */", "// sidera"
_PREF_CSS = "toolkit.legacyUserProfileCustomizations.stylesheets"

# Valem como padrão (defaultPref): o que a pessoa mudar no Zen vence.
PREFS = {
    "intl.locale.requested": "pt-BR",                         # já vem no Zen; dentro do Flatpak ele não acha o idioma sozinho
    "zen.welcome-screen.seen": True,                          # a apresentação trocaria cores e página inicial
    "browser.discovery.enabled": False,
    "browser.newtabpage.activity-stream.showSponsored": False,
    "browser.newtabpage.activity-stream.showSponsoredTopSites": False,
    "browser.newtabpage.activity-stream.asrouter.userprefs.cfr.addons": False,
    "browser.newtabpage.activity-stream.asrouter.userprefs.cfr.features": False,
    "datareporting.usage.uploadEnabled": False,
    "extensions.htmlaboutaddons.recommendations.enabled": False,
}


# ================================================================ situação
def instalado() -> bool:
    return bool(shutil.which("flatpak")) and sc.run("flatpak", "info", APP)[0]


def rodando() -> bool:
    ok, out = sc.run("flatpak", "ps", "--columns=application")
    return ok and APP in out.split()


def perfil() -> Path | None:
    """O perfil que esta instalação do Zen abre: [Install…] Default=, depois o marcado como padrão."""
    for raiz in RAIZES:
        c = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            c.read_string((raiz / "profiles.ini").read_text())
        except (OSError, configparser.Error):
            continue
        nomes = [c[s]["Default"] for s in c.sections() if s.startswith("Install") and "Default" in c[s]]
        nomes += [c[s]["Path"] for s in c.sections() if s.startswith("Profile") and c[s].get("Default") == "1" and "Path" in c[s]]
        for n in nomes:
            p = raiz / n                                      # caminho absoluto no .ini também funciona aqui
            if p.is_dir():
                return p
    return None


def conf() -> dict:
    return _validar({**PADRAO, **{k: v for k, v in sc._ler_conf(CONF).items() if k in PADRAO}})


def _validar(c: dict) -> dict:
    """O zen.conf pode ter sido editado à mão: valor estranho volta ao padrão, número fica no limite."""
    for k, maximo in (("VIDRO", VIDRO_MAX), ("CANTOS", 32)):
        c[k] = str(min(maximo, int(c[k]))) if str(c[k]).isdigit() else PADRAO[k]
    if c["LATERAL"] not in LATERAIS:
        c["LATERAL"] = PADRAO["LATERAL"]
    return c


def _gravar(f: Path, texto: str) -> bool:
    """Só escreve se mudou (a hora do arquivo diz se o Zen aberto está desatualizado)."""
    try:
        if f.read_text() == texto:
            return False
    except OSError:
        pass
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_name(f.name + ".sidera-tmp")
    tmp.write_text(texto)
    tmp.replace(f)
    return True


# ================================================================ peças
def _pastas_leitura(c: dict) -> list[str]:
    p = []
    if c["CORES"] == "1":
        p.append(CORES)
    if "1" in (c["INICIO"], c["NOVA_ABA"]):
        # a página usa links para o código: o Zen precisa ler as duas pontas
        p += [sc.NOVA_ABA, (sc.DADOS / "paginas" / "nova-aba").resolve()]
    return [f"{x}:ro" for x in p]


def _permissoes_atuais() -> list[str]:
    c = configparser.ConfigParser(interpolation=None, strict=False)
    c.optionxform = str
    try:
        c.read_string(PERMISSOES.read_text())
    except (OSError, configparser.Error):
        return []
    return [x for x in c.get("Context", "filesystems", fallback="").split(";") if x]


def _nossa(p: str) -> bool:
    return p.startswith(str(CORES)) or p.startswith(str(sc.NOVA_ABA)) or p.endswith("/paginas/nova-aba:ro")


def _permitir(quero: list[str]) -> sc.Resultado:
    """Deixa só as nossas pastas de `quero`; as permissões que a pessoa pôs ficam como estão."""
    atuais = _permissoes_atuais()
    if sorted(x for x in atuais if _nossa(x)) != sorted(quero) and any(_nossa(x) and x not in quero for x in atuais):
        t = PERMISSOES.read_text()
        resto = ";".join(x for x in atuais if not _nossa(x))
        t = re.sub(r"^filesystems=.*\n?", f"filesystems={resto};\n" if resto else "", t, flags=re.M)
        t = re.sub(r"^\[Context\]\s*(?=\[|\Z)", "", t, flags=re.M)
        if t.strip():
            _gravar(PERMISSOES, t)
        else:
            PERMISSOES.unlink()
    falta = [x for x in quero if x not in atuais]
    if falta:
        return sc.run("flatpak", "override", "--user", *[f"--filesystem={x}" for x in falta], APP)
    return True, ""


def _modelo_noctalia(ligar: bool) -> sc.Resultado:
    """Liga/desliga o modelo do Zen no Noctalia, sem mexer nos outros da comunidade."""
    t = sc._noctalia_tudo().get("theme", {}).get("templates", {})
    ids = list(t.get("community_ids") or [])
    if (MODELO in ids) != ligar:
        ids = ids + [MODELO] if ligar else [x for x in ids if x != MODELO]
        ok, out = sc.nmsg("config-set", "theme.templates.community_ids", json.dumps(ids))
        if not ok:
            return ok, out
    if ligar and t.get("enable_community_templates") is False:
        ok, out = sc.nmsg("config-set", "theme.templates.enable_community_templates", "true")
        if not ok:
            return ok, out
    if ligar and not (CORES / "zen-userChrome.css").exists():
        for _ in range(3):                                    # a 1ª vez baixa o modelo; sem internet fica para depois
            sc.nmsg("templates-apply")
            time.sleep(1.5)
            if (CORES / "zen-userChrome.css").exists():
                break
        else:
            return False, "O Noctalia ainda não gerou as cores do Zen (precisa de internet na primeira vez)."
    return True, ""


def _autoconfig(c: dict) -> dict[Path, str]:
    dados = {"pedidos": "/app/etc/zen/sidera-perfis.json", "url": sc.nova_aba_url() if "1" in (c["INICIO"], c["NOVA_ABA"]) else "", "inicio": c["INICIO"] == "1", "novaAba": c["NOVA_ABA"] == "1", "prefs": dict(PREFS), "lateral": {"nome": c["LATERAL"], "prefs": LATERAIS[c["LATERAL"]]}}
    if c["CORES"] == "1" and c["VIDRO"] != "0":               # o vidro usa as cores do tema
        dados["prefs"] |= {"zen.widget.linux.transparency": True, "zen.theme.acrylic-sidebar": True}
    dados["prefs"]["zen.theme.border-radius"] = int(c["CANTOS"])
    if dados["novaAba"]:
        dados["prefs"]["zen.urlbar.replace-newtab"] = False   # senão Ctrl+T abre a barra de endereço no lugar da página
    if dados["inicio"]:
        dados["prefs"]["zen.urlbar.open-on-startup"] = False  # a barra abriria por cima da página
    modelo = (ORIGEM / "sidera.cfg").read_text()
    return {EXTENSAO / "defaults" / "pref" / "sidera.js": (ORIGEM / "sidera.js").read_text(),
            EXTENSAO / "sidera.cfg": modelo.replace("/*@SIDERA@*/{}", json.dumps(dados))}


def _css_janela(c: dict) -> str:
    cabeca, *partes = re.split(r"^/\*@ (\w+) \*/\n", (ORIGEM / "sidera.css").read_text(), flags=re.M)
    tema = c["CORES"] == "1"                                  # as partes de cor usam as variáveis do tema
    quero = {"FONTE": c["FONTE"] == "1", "VISUAL": tema and c["VISUAL"] == "1", "VIDRO": tema and c["VIDRO"] != "0"}
    css = "".join(t for n, t in zip(partes[::2], partes[1::2]) if quero.get(n))
    return cabeca + css.replace("--sidera-solidez: 70%", f"--sidera-solidez: {100 - int(c['VIDRO'])}%") if css else ""


def _sem_nossas(texto: str, marca: str) -> str:
    return "".join(l for l in texto.splitlines(keepends=True) if not l.rstrip().endswith(marca))


def _arquivos_perfil(p: Path, c: dict) -> dict[Path, str | None]:
    """Como os arquivos do perfil devem ficar (None = não deve existir). As linhas da pessoa são mantidas."""
    def ler(f):
        try:
            return f.read_text()
        except OSError:
            return ""
    chrome = p / "chrome"
    css = _css_janela(c)
    janela = [f'@import "{CORES}/zen-userChrome.css"; {_CSS}\n'] if c["CORES"] == "1" else []
    janela += [f'@import "sidera.css"; {_CSS}\n'] if css else []
    site = [f'@import "{CORES}/zen-userContent.css"; {_CSS}\n'] if c["CORES"] == "1" else []
    js = _sem_nossas(ler(p / "user.js"), _JS)
    if janela or site:
        js += ("" if not js or js.endswith("\n") else "\n") + f'user_pref("{_PREF_CSS}", true); {_JS}\n'
    r = {chrome / "sidera.css": css, p / "user.js": js,
         chrome / "userChrome.css": "".join(janela) + _sem_nossas(ler(chrome / "userChrome.css"), _CSS),    # @import só vale no topo
         chrome / "userContent.css": "".join(site) + _sem_nossas(ler(chrome / "userContent.css"), _CSS)}
    return {f: t or None for f, t in r.items()}


def _perfil_em_dia(p: Path, c: dict) -> bool:
    return all((f.read_text() if f.exists() else None) == t for f, t in _arquivos_perfil(p, c).items())


def _janela_inicial(p: Path) -> None:
    """O Zen nasce com 500 px de largura no Umbriel. Só na primeira vez: depois vale o tamanho que a pessoa deixar."""
    f = p / "xulstore.json"
    if not f.exists():
        _gravar(f, json.dumps({"chrome://browser/content/browser.xhtml": {"main-window": {"width": "1280", "height": "760", "sizemode": "normal"}}}))


def _gravar_perfil(p: Path, c: dict) -> None:
    for f, t in _arquivos_perfil(p, c).items():
        copia = f.with_name(f.name + ".antes-do-sidera")
        if f.exists() and f.name != "sidera.css" and not copia.exists() and "sidera" not in f.read_text():
            shutil.copy2(f, copia)
        if t is None:
            f.unlink(missing_ok=True)
        else:
            _gravar(f, t)


# ================================================================ aplicar e desfazer
def aplicar(**mudar: str) -> sc.Resultado:
    """Deixa o Zen como o zen.conf manda (mais o que vier em `mudar`). Pode repetir à vontade."""
    if not instalado():
        return False, "O Zen não está instalado (flatpak install flathub app.zen_browser.zen)."
    c = _validar({**conf(), **{k: v for k, v in mudar.items() if k in PADRAO}})
    ok, msg = sc.nova_aba_preparar()
    if not ok:
        return ok, msg
    _gravar(CONF, "# Sidera — Zen Browser (app Sidera → Navegador). 1 = ligado. VIDRO = transparência (0 a 40 %);\n# LATERAL = some, icones ou aberta; CANTOS = arredondamento da página em px.\n" + "".join(f'{k}="{v}"\n' for k, v in c.items()))
    avisos = []
    ok, msg = _modelo_noctalia(c["CORES"] == "1")
    if not ok:
        avisos.append(msg)
    CORES.mkdir(parents=True, exist_ok=True)                  # o Flatpak ignora em silêncio uma pasta que não existe
    ok, msg = _permitir(_pastas_leitura(c))
    if not ok:
        return False, f"O Flatpak recusou a permissão de leitura: {msg}"
    for f, t in _autoconfig(c).items():
        _gravar(f, t)
    p = perfil()
    if not p:
        avisos.append("Abra o Zen uma vez para ele criar o perfil e aplique de novo.")
    elif not _perfil_em_dia(p, c):
        if rodando():
            avisos.append("Feche o Zen e aplique de novo para terminar: o perfil só é alterado com ele fechado.")
        else:
            _gravar_perfil(p, c)
            _janela_inicial(p)
    elif rodando():
        avisos.append("Vale ao reiniciar o Zen.")
    return True, " ".join(["Zen configurado.", *avisos])


def restaurar() -> sc.Resultado:
    """Tira só o que o Sidera pôs. Favoritos, senhas, histórico e extensões não são tocados."""
    if rodando():
        return False, "Feche o Zen antes: o perfil só é alterado com ele fechado."
    p = perfil()
    if p:
        _gravar_perfil(p, {**PADRAO, **{k: "0" for k in ("CORES", "FONTE")}})
        prefs = p / "prefs.js"                                # o user.js deixa a preferência gravada aqui
        if prefs.exists():
            nossas = ['"sidera.'] + ([_PREF_CSS] if not (p / "user.js").exists() else [])
            _gravar(prefs, "".join(l for l in prefs.read_text().splitlines(keepends=True) if not any(n in l for n in nossas)))
        (p / "sidera-perfis.json").unlink(missing_ok=True)
    import sidera_zen_perfis as szp                           # os espaços e as contas ficam: são da pessoa
    szp.mudar(troca="manual")
    szp.CONF.unlink(missing_ok=True)
    for f in (EXTENSAO / "defaults" / "pref" / "sidera.js", EXTENSAO / "sidera.cfg", szp.PEDIDOS):
        f.unlink(missing_ok=True)
    d = EXTENSAO / "defaults" / "pref"
    while d != EXTENSAO.parents[2] and d.is_dir() and not any(d.iterdir()):
        d.rmdir()
        d = d.parent
    _permitir([])
    ok, msg = _modelo_noctalia(False)
    CONF.unlink(missing_ok=True)
    return ok, "O Zen voltou ao original." if ok else msg


def status() -> dict:
    p, c = perfil(), conf()
    return {"instalado": instalado(), "rodando": rodando(), "perfil": p, "conf": c,
            "autoconfig": all(f.exists() and f.read_text() == t for f, t in _autoconfig(c).items()),
            "perfil_em_dia": bool(p) and _perfil_em_dia(p, c),
            "permissoes": all(x in _permissoes_atuais() for x in _pastas_leitura(c))}


if __name__ == "__main__":
    cmds = {"aplicar": aplicar, "restaurar": restaurar,
            "status": lambda: (True, "\n".join(f"{k}: {v}" for k, v in status().items()))}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit("uso: sidera_zen.py aplicar|restaurar|status")
    _ok, _msg = cmds[sys.argv[1]]()
    print(_msg)
    sys.exit(0 if _ok else 1)
