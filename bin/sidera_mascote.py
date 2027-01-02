#!/usr/bin/env python3
"""sidera_mascote — onde a Vésper, a mascote, aparece. Só a imagem dela.

  sidera_mascote.py            mostra a escolha desta conta e a do computador
  sidera_mascote.py modo todo|estrela|onde
  sidera_mascote.py novo       conta nova, antes do primeiro login gráfico: aplica o padrão do computador

Duas camadas. Boot e login aparecem antes de alguém entrar: valem para o computador e ficam em /etc/sidera/mascote.conf,
gravado só pelo sidera-mascote-root, com senha. O resto é de cada conta, em ~/.config/sidera/mascote.json. Sem esse arquivo
(quem já usava o Sidera antes), nada muda: a tela mostra o que está em uso.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

CFG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
ESTADO = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
CONF = CFG / "sidera" / "mascote.json"
PC = Path(os.environ.get("SIDERA_MASCOTE_PC") or "/etc/sidera/mascote.conf")      # outra pasta só nos testes
MODOS = {"todo": ("Em todo lugar", "Em todas as telas"), "estrela": ("Só a estrela", "Nenhuma imagem ou fala dela"),
         "onde": ("Escolher onde", "Uma chave para cada lugar")}
DO_PC = {"boot": ("Boot, desligar, reiniciar e atualizar", "Trocar leva cerca de um minuto"), "login": ("Tela de login", "")}
DA_CONTA = {"bloqueio": ("Tela de bloqueio", "No visual Constelação"), "launcher": ("Launcher", "No banner. Não troca um banner que você escolheu"),
            "papel": ("Papel de parede padrão", "Não troca um papel que você escolheu"), "avisos": ("Avisos e apps do Sidera", "Inclui Vésper nos avisos"),
            "navegador": ("Página inicial do navegador", "Nos estilos que têm a Vésper"), "terminal": ("Fastfetch", "No terminal")}
PAPEL = {True: "Vesper/azul-01-constelacao.jpg", False: "sidera.png"}
FUNDO = {True: "Vesper/bloqueio-01-constelacao-vesper.jpg", False: "Vesper/bloqueio-02-constelacao.jpg"}


# ------------------------------------------------------------------ ler
def pc() -> dict:
    """{"modo", "boot", "login"}: o padrão do computador. Sem arquivo, em todo lugar."""
    try:
        d = dict(re.findall(r"^(MODO|BOOT|LOGIN)=(\w+)\s*$", PC.read_text(), re.M))
    except OSError:
        d = {}
    return {"modo": d.get("MODO") if d.get("MODO") in ("todo", "estrela") else "todo", "boot": d.get("BOOT", "1") != "0", "login": d.get("LOGIN") == "1"}


def padrao_guardado() -> bool:
    return PC.is_file()


def _ler() -> dict:
    try:
        d = json.loads(CONF.read_text())
        return d if isinstance(d, dict) and d.get("modo") in MODOS else {}
    except (OSError, ValueError):
        return {}


def escolheu() -> bool:
    return bool(_ler())


def modo() -> str:
    return _ler().get("modo", "onde")


def so_estrela() -> bool:
    return modo() == "estrela"


def chaves() -> dict[str, bool]:
    """As chaves de "Escolher onde", também quando outro modo está em uso: ao voltar, elas estão como ficaram."""
    g = _ler().get("onde")
    return {k: bool(g.get(k, True)) if isinstance(g, dict) else _em_uso(k) for k in DA_CONTA}


def _em_uso(lugar: str) -> bool:
    """Quem nunca escolheu: o que dá para ver no que já está configurado. Nada muda por ler."""
    import sidera_atualizacoes as sa
    import sidera_comum as sc
    try:
        if lugar == "avisos":
            return sa.conf()["VESPER"] == "1"
        if lugar == "bloqueio":
            return sc.bloqueio_conf()["vesper"]
        if lugar == "launcher":
            return banner_dela().is_file() and sc.BANNER.read_bytes() == banner_dela().read_bytes()
        if lugar == "papel":
            return sc.papel_atual() == sc.WALLS / PAPEL[True]
        if lugar == "terminal":
            return str(sc.MASCOTE) in (CFG / "fastfetch/config.jsonc").read_text() or sc.vesper_fetch_conf()["inicio"] == "vesper"
    except (OSError, ValueError, KeyError):
        return False
    return True                                             # a página do navegador: depende do estilo que a pessoa usa


def banner_dela() -> Path:
    import sidera_comum as sc
    return sc.MASCOTE.with_name("launcher-banner.png")


def em(lugar: str) -> bool:
    """A Vésper aparece neste lugar? Quem desenha pergunta aqui."""
    if lugar in DO_PC:
        return pc()[lugar]
    m = modo()
    if m != "onde":
        return m == "todo"
    g = _ler().get("onde")
    return bool(g.get(lugar, True)) if isinstance(g, dict) else _em_uso(lugar)


def escondido(ident: str) -> bool:
    """Ajustes que só existem por causa dela saem das telas em "Só a estrela"."""
    return ident.startswith("vf_") and so_estrela()


def textos() -> dict[str, str]:
    """Os textos do app que falam dela, ditos sem ela. Só em "Só a estrela"; as telas que são dela somem do menu."""
    return TEXTOS if so_estrela() else {}


TEXTOS = {
    "Atual: Órbita, com a Vésper": "Atual: Órbita",
    "Órbita, com a Vésper": "Órbita",
    "Vale também para a animação da Vésper": "",
    "Continuar deixa ver o movimento por trás do vidro, e gasta mais. Vale também para a animação da Vésper": "Continuar deixa ver o movimento por trás do vidro, e gasta mais",
    "Kitty (fonte, tamanho, cursor, transparência) e o zsh (Vésper, fastfetch, Ctrl+L, prompt).": "Kitty (fonte, tamanho, cursor, transparência) e o zsh (fastfetch, Ctrl+L, prompt).",
    "O monitor de sistema, com a Vésper. Atalho: Ctrl+Shift+Esc.": "O monitor de sistema. Atalho: Ctrl+Shift+Esc.",
    "Peças, programas, histórico e hardware, com a Vésper. Atalho: Ctrl+Shift+Esc.": "Peças, programas, histórico e hardware. Atalho: Ctrl+Shift+Esc.",
    "Mostra a Vésper ao ligar, desligar e pedir a senha do disco, ou volta à tela do sistema.": "A tela do Sidera ao ligar, desligar e pedir a senha do disco, ou a do sistema.",
    "Trocar o estilo, editar os módulos, a Vésper e o fundo da página no Zen.": "Trocar o estilo, editar os módulos e o fundo da página no Zen.",
    "Troca o visual do bloqueio inteiro, mostra ou esconde a Vésper e os botões de energia.": "Troca o visual do bloqueio inteiro e mostra ou esconde os botões de energia.",
    "Arte da Vésper": "Arte do Sidera",
    "Constelação com a Vésper": "Constelação",
    "✦ Vésper, a mascote do Sidera, está por aqui.": "",
    "Relógio, busca, atalhos, frase e a Vésper": "Relógio, busca, atalhos e frase",
    "A Vésper conversa e os atalhos são as escolhas": "Os atalhos são as escolhas",
    "A roupa Yandere e a paleta rosa, só na página": "A paleta rosa, só na página",
    "Yandere": "Rosa escuro",
    "Shell: Vésper, fastfetch, Ctrl+L e prompt": "Shell: fastfetch, Ctrl+L e prompt",
    "Tela de bloqueio: estilo, Vésper e botões": "Tela de bloqueio: estilo e botões",
    "Tela de boot: Órbita (com a Vésper) ou a do sistema": "Tela de boot: Órbita ou a do sistema",
}


def apps() -> bool:
    """Os apps do Sidera podem mostrar e citar a Vésper? Sem escolha feita, sim: é como já era."""
    return not escolheu() or em("avisos")


# ------------------------------------------------------------------ gravar
def _gravar(m: str, onde: dict) -> None:
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".tmp")
    tmp.write_text(json.dumps({"modo": m, "onde": onde}, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(CONF)


def definir(m: str | None = None, lugar: str | None = None, ligar: bool = True, tudo: bool = False) -> tuple[bool, str]:
    """Troca o modo ou uma chave desta conta e aplica o que mudou. O que falhar é dito, e o resto vale."""
    m = m or modo()
    if m not in MODOS or (lugar is not None and lugar not in DA_CONTA):
        return False, "escolha desconhecida"
    antes, onde = {k: em(k) for k in DA_CONTA}, chaves()
    novo = not escolheu()
    if novo and tudo:                                       # conta nova: as chaves começam iguais ao que ela vê
        onde = dict.fromkeys(DA_CONTA, m == "todo")
    if lugar is not None:
        if m == "onde" and modo() == "todo" and not ligar:  # desligou um lugar numa tela de "Em todo lugar": os outros seguem ligados
            onde = dict.fromkeys(DA_CONTA, True)
        onde[lugar] = ligar
    _gravar(m, onde)
    falhas = []
    for k in DA_CONTA:
        agora = em(k)
        if agora != antes[k] or (novo and m != "onde") or tudo:
            try:
                ok, msg = globals()[f"_por_{k}"](agora)
            except Exception as e:  # noqa: BLE001 - um lugar com problema não impede os outros
                ok, msg = False, str(e)
            if not ok:
                falhas.append(f"{DA_CONTA[k][0]}: {msg}")
    import sidera_comum as sc
    import sidera_nanquim
    sidera_nanquim.atualizar()                              # o papel e o bloqueio do Nanquim, com ela ou com a estrela
    sc.commit(f"Mascote: {MODOS[m][0]}")                    # entra no Desfazer e no "último funcionando", como os outros ajustes
    if falhas:
        return False, "Ficou faltando: " + "; ".join(falhas)
    return True, f"{DA_CONTA[lugar][0]}: {'com a Vésper' if ligar else 'com a estrela'}" if lugar else f"Mascote: {MODOS[m][0]}"


def acompanhar(lugar: str, ligar: bool) -> tuple[bool, str]:
    """A mesma chave existe em outra tela (Vésper nos avisos, Mostrar a Vésper no bloqueio). Sem escolha feita, não cria uma."""
    if not escolheu() or em(lugar) == ligar:
        return True, ""
    if so_estrela():
        return False, "Em “Só a estrela” esta opção fica desligada. Mude em Mascote."
    return definir("onde", lugar, ligar)


def definir_pc(boot: bool | None = None, login: bool | None = None, m: str | None = None) -> tuple[bool, str]:
    """Boot e login, para o computador inteiro. Pede a senha de administrador e pode refazer o arquivo de boot."""
    prog = Path(__file__).resolve().parent / "sidera-mascote-root"
    if not prog.is_file():
        prog = Path(__file__).resolve().parent.parent / "sistema/sidera-mascote-root"
    if not prog.is_file() or not shutil.which("pkexec"):
        return False, "Falta uma parte do Sidera para mudar o boot e o login."
    args = [f"{k}={int(v)}" for k, v in (("boot", boot), ("login", login)) if v is not None] + ([f"modo={m}"] if m in ("todo", "estrela") else [])
    try:
        r = subprocess.run(["pkexec", str(prog), *args], capture_output=True, text=True)      # sem prazo: cortar no meio do initramfs seria pior
    except OSError as e:
        return False, str(e)
    if r.returncode in (126, 127):
        return False, "Senha de administrador cancelada."
    linhas = [x for x in (r.stderr if r.returncode else r.stdout).splitlines() if x.strip() and not x.startswith("dracut")]
    return r.returncode == 0, linhas[-1] if linhas else ("Boot e login trocados." if r.returncode == 0 else "Não deu certo. O boot continua como estava.")


# ------------------------------------------------------------------ cada lugar
def _noctalia_aberto() -> bool:
    import sidera_comum as sc
    return sc.nmsg("config-get", "wallpaper.default")[0]


def _no_arquivo(de: str, para: str) -> bool:
    """Troca um caminho de fábrica no estado do Noctalia, com ele fechado. Outro papel escolhido não é tocado."""
    f = ESTADO / "noctalia/settings.toml"
    try:
        t = f.read_text()
    except OSError:
        return False
    novo = re.sub(re.escape(f"/Wallpapers/{de}") + r'(?=")', lambda _: f"/Wallpapers/{para}", t)
    if novo != t:
        tmp = f.with_name(".settings.mascote")
        tmp.write_text(novo)
        shutil.copymode(f, tmp)
        tmp.replace(f)
    return True


def _por_papel(v: bool):
    import sidera_comum as sc
    de, para = PAPEL[not v], PAPEL[v]
    if not _noctalia_aberto():
        return _no_arquivo(de, para), "não achei as configurações do Noctalia"
    atual = sc.papel_atual()
    if atual != sc.WALLS / de:                              # a pessoa escolheu outro: fica
        return True, ""
    return sc.aplicar_papel(sc.WALLS / para) if (sc.WALLS / para).is_file() else (True, "")


def _por_bloqueio(v: bool):
    import sidera_comum as sc
    if not _noctalia_aberto():
        sc._bloqueio_gravar({"estilo": "constelacao", "energia": True, "guardado": None} | sc.bloqueio_conf() | {"vesper": v})
        return _no_arquivo(FUNDO[not v], FUNDO[v]), "não achei as configurações do Noctalia"
    d, atual = sc.bloqueio_conf(), sc.bloqueio_atual()
    if d["estilo"] == "constelacao" and (not atual or atual.name not in {Path(x).name for x in FUNDO.values()}):
        sc._bloqueio_gravar(d | {"vesper": v})              # o fundo é da pessoa: só guarda para quando ela voltar ao de fábrica
        return True, ""
    return sc.bloqueio_estilo({"vesper": v})


def _por_launcher(v: bool):
    import sidera_comum as sc
    uso = sc.BANNER
    fabrica = {True: banner_dela(), False: sc.DADOS / "imagens/Wallpapers" / sc.BANNER.name}
    try:
        agora = uso.read_bytes() if uso.is_file() else b""
        if agora and not any(f.is_file() and f.read_bytes() == agora for f in fabrica.values()):
            return True, ""                                # banner da pessoa
        nova = fabrica[v] if fabrica[v].is_file() else fabrica[False]
        uso.parent.mkdir(parents=True, exist_ok=True)
        tmp = uso.with_name(".banner.tmp")
        shutil.copyfile(nova, tmp)
        tmp.replace(uso)
    except OSError as e:
        return False, str(e)
    return True, ""


def _por_avisos(v: bool):
    import sidera_atualizacoes as sa
    sa.aplicar(VESPER=str(int(v)))
    f = CFG / "sidera/constelacao.json"                     # o monitor de sistema guarda a escolha dele
    try:
        d = json.loads(f.read_text()) if f.is_file() else {}
        tmp = f.with_suffix(".mascote")
        tmp.write_text(json.dumps({**d, "vesper": v}, ensure_ascii=False, indent=1))
        tmp.replace(f)
    except (OSError, ValueError, TypeError) as e:
        return False, str(e)
    return True, ""


def _por_navegador(_v: bool):
    import sidera_comum as sc
    sc.nova_aba_vesper()
    return True, ""


def _por_terminal(v: bool):
    import sidera_comum as sc
    f = CFG / "fastfetch/config.jsonc"
    try:
        t = f.read_text()
    except OSError:
        t = ""
    de = re.search(r'"source": "([^"]*)"', t)
    simbolo = "/usr/share/pixmaps/sidera-simbolo.png"
    fab = {"auto", simbolo, str(sc.MASCOTE)}
    if de and de[1] in fab:                                 # logo escolhido pela pessoa: fica
        if v and sc.MASCOTE.is_file():
            tipo, fonte, larg = "kitty-direct", str(sc.MASCOTE), 30
        elif Path(simbolo).is_file():
            tipo, fonte, larg = "kitty-direct", simbolo, 28
        else:
            tipo, fonte, larg = "auto", "auto", 30
        novo = re.sub(r'("type": )"(?:auto|kitty-direct)"', lambda m: f'{m[1]}"{tipo}"', t, count=1)
        novo = re.sub(r'("source": )"[^"]*"', lambda m: f'{m[1]}"{fonte}"', novo, count=1)
        novo = re.sub(r'("width": )\d+', lambda m: f"{m[1]}{larg}", novo, count=1)
        if novo != t:
            tmp = f.with_suffix(".tmp")
            tmp.write_text(novo)
            tmp.replace(f)
    if sc.VESPER_FETCH.is_file():                           # a versão animada, para quem instalou
        g, c = CFG / "sidera/vesper-fetch-antes.json", sc.vesper_fetch_conf()
        if not v and "vesper" in (c["inicio"], c["ctrl_l"]):
            g.write_text(json.dumps({k: c[k] for k in ("inicio", "ctrl_l")}))
            return sc.vesper_fetch_definir({k: "original" for k in ("inicio", "ctrl_l") if c[k] == "vesper"})
        if v and g.is_file():
            antes = json.loads(g.read_text())
            g.unlink()
            return sc.vesper_fetch_definir(antes)
    return True, ""


def novo() -> tuple[bool, str]:
    """Conta nova: começa como o computador foi configurado na instalação."""
    return definir(modo() if escolheu() else pc()["modo"], tudo=True)      # já escolheu e voltou ao de fábrica: a escolha continua


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if sys.argv[1:] == ["novo"]:
        r = novo()
    elif len(sys.argv) == 3 and sys.argv[1] == "modo" and sys.argv[2] in MODOS:
        r = definir(sys.argv[2])
    elif not sys.argv[1:]:
        r = True, "\n".join([f"Mascote: {MODOS[modo()][0]}", *(f"  {n}: {'Vésper' if em(k) else 'estrela'}" for k, (n, _) in {**DO_PC, **DA_CONTA}.items())])
    else:
        sys.exit(__doc__)
    print(r[1])
    sys.exit(not r[0])
