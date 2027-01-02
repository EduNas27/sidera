#!/usr/bin/env python3
"""Testa a tela de login: a opção, o ajudante de administrador (numa raiz de mentira) e o Noctalia Greeter de verdade na sessão isolada, com um
greetd de mentira (a senha é "certa"). Nada chega ao login do computador.   sessao.sh python3 login.py opcao|telas [PASTA das fotos]"""
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time
import tomllib
from pathlib import Path

if "SIDERA_TESTE" not in os.environ:
    sys.exit("rode pela sessao.sh")
RAIZ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "bin"), str(Path(__file__).resolve().parent)]
T = Path(os.environ["SIDERA_TESTE"]) / "login"
PC = T / "pc"                                                # a raiz de mentira
os.environ["SIDERA_LOGIN_PC"] = str(PC / "etc/sidera/login.conf")
os.environ["SIDERA_MASCOTE_PC"] = str(PC / "etc/sidera/mascote.conf")
import sidera_comum as sc  # noqa: E402
import sidera_login as lg  # noqa: E402
import sidera_nanquim as sn  # noqa: E402
import teclado  # noqa: E402

GREETER = PC / "var/lib/noctalia-greeter/greeter.toml"
AJUDANTE = RAIZ / "sistema/sidera-login-root"
erros = []


def confere(nome, certo, extra=""):
    print("ok   " if certo else "FALHA", nome, extra, flush=True)
    certo or erros.append(nome)

pedidos: list[dict] = []


def greetd(caminho: str) -> None:
    """O protocolo do greetd: tamanho em 4 bytes e um JSON. Só conversa: não abre sessão nenhuma."""
    s = socket.socket(socket.AF_UNIX)
    s.bind(caminho)
    s.listen(4)

    def atende(c):
        def le(n):
            b = b""
            while len(b) < n:
                p = c.recv(n - len(b))
                if not p:
                    raise EOFError
                b += p
            return b
        try:
            while True:
                m = json.loads(le(struct.unpack("=I", le(4))[0]))
                pedidos.append(m)
                t = m["type"]
                if t == "create_session":
                    r = {"type": "auth_message", "auth_message_type": "secret", "auth_message": "Password: "}
                elif t == "post_auth_message_response" and m.get("response") != "certa":
                    r = {"type": "error", "error_type": "auth_error", "description": "pam_authenticate: AUTH_ERR"}
                else:
                    r = {"type": "success"}
                b = json.dumps(r).encode()
                c.sendall(struct.pack("=I", len(b)) + b)
        except (EOFError, OSError):
            pass
    while True:
        threading.Thread(target=atende, args=(s.accept()[0],), daemon=True).start()


def abrir(estado: Path, tela: str = "") -> tuple[subprocess.Popen, teclado.Teclado]:
    sock = f"{os.environ['XDG_RUNTIME_DIR']}/greetd-{time.monotonic_ns()}.sock"
    threading.Thread(target=greetd, args=(sock,), daemon=True).start()
    time.sleep(.3)
    p = subprocess.Popen(["noctalia-greeter"], env=dict(os.environ, GREETD_SOCK=sock, NOCTALIA_GREETER_STATE_DIR=str(estado), NOCTALIA_GREETER_LOG=f"{os.environ['SIDERA_TESTE']}/login.log"))
    time.sleep(3)
    subprocess.run(["umbriel", "msg", "window-toggle-fullscreen"], capture_output=True, check=False)
    time.sleep(1.5)
    return p, teclado.Teclado()


def de_fabrica(mais=""):
    subprocess.run(["rm", "-rf", str(PC)], check=True)
    GREETER.parent.mkdir(parents=True)
    GREETER.write_text((RAIZ / "sistema/greeter.toml").read_text().replace("@USUARIO@", os.environ.get("USER", "")) + mais)


def preparar():
    """pkexec de mentira: roda o ajudante de verdade, na raiz de mentira. O arquivo "resposta" faz dar errado."""
    d = T / "bin"
    d.mkdir(parents=True)
    (T / "pedidos").write_text("")
    (T / "resposta").write_text("0")
    (d / "pkexec").write_text(f'''#!/bin/bash
echo "$2" >> "{T}/pedidos"; r=$(cat "{T}/resposta"); [ "$r" = 0 ] || exit "$r"
case "$1" in "{AJUDANTE}") SIDERA_RAIZ="{PC}" exec python3 -I "$@" ;; *) exit 99 ;; esac
''')
    (d / "pkexec").chmod(0o755)
    os.environ["PATH"] = f"{d}:{os.environ['PATH']}"
    import shutil
    if shutil.which("pkexec") != str(d / "pkexec"):
        sys.exit("o pkexec de mentira não entrou no lugar: parei")
    lg._usa_greeter = lambda: True


def pediu():
    r = (T / "pedidos").read_text().split()
    (T / "pedidos").write_text("")
    return r


def opcao(_pasta):
    lido = lambda: tomllib.loads(GREETER.read_text())  # noqa: E731
    mascote = '\n# Sidera: fundo do login (App Sidera, Mascote)\n[appearance.wallpaper]\npath = "/x/antes.jpg"\nfill_mode = "crop"\n'
    casos = {"de fábrica": "", "com a Mascote no login": mascote, "com fundo por monitor": mascote + '\n[appearance.wallpapers.DP-1]\npath = "/x/dp.jpg"\n\n[auth]\nallow_empty_password = true\n'}
    sn.usar("sidera")
    sn.padrao()
    for nome, mais in casos.items():
        de_fabrica(mais)
        (GREETER.parent / "sync.toml").write_text('[appearance.wallpapers.HEADLESS-1]\npath = "/x/velho.png"\n')
        antes, d0 = GREETER.read_text(), lido()
        pediu()
        ok, msg = lg.aplicar("nanquim-cor")
        d = lido()
        confere(f"{nome}: aplica", ok and pediu() == ["nanquim"] and lg.status()["atual"] == "nanquim-cor" and not lg.status()["pendente"], msg)
        w = d["appearance"]["wallpaper"]["path"]
        confere(f"{nome}: imagem no lugar, também nos monitores com fundo próprio", (PC / w.lstrip("/")).is_file() and d["appearance"]["wallpapers"]["HEADLESS-1"]["path"] == w
                and all(x["path"] == w for x in d["appearance"]["wallpapers"].values()))
        confere(f"{nome}: usuário, sessão, teclado e digital intactos", all(d.get(k) == d0.get(k) for k in ("user", "session", "keyboard", "idle", "auth")))
        lg.aplicar("nanquim-pb")
        confere(f"{nome}: troca de versão sem sobras", len(list((PC / "usr/local/share/sidera/login").iterdir())) == 1 and GREETER.read_text().count("login do Nanquim (") == 1)
        ok, msg = lg.aplicar("sidera")
        confere(f"{nome}: volta com o mesmo conteúdo", ok and lido() == d0, msg)
        confere(f"{nome}: volta igual, linha por linha", sorted(GREETER.read_text().split()) == sorted(antes.split()) and not list((PC / "usr/local/share/sidera/login").iterdir()))
    de_fabrica()
    lg.aplicar("nanquim-pb")
    GREETER.write_text(GREETER.read_text().replace("time_font_size = 72", "time_font_size = 50").replace('layout = "br"', 'layout = "us"') + "\n[auth]\nallow_empty_password = true\n")
    lg.aplicar("sidera")
    d = lido()
    confere("o que mudou no meio do caminho fica", d["clock"]["time_font_size"] == 50 and d["keyboard"]["layout"] == "us" and d["auth"]["allow_empty_password"])
    GREETER.write_text("[user]\ndefault = \"a\"\n")
    lg.aplicar("nanquim-pb")
    lg.aplicar("sidera")
    confere("arquivo mínimo: ida e volta", {k: v for k, v in lido().items() if v} == {"user": {"default": "a"}}, str(lido()))

    # acompanhar o tema
    de_fabrica()
    pediu()
    lg.aplicar("tema")
    confere("acompanhar: com o Sidera não pede senha", not pediu() and not lg.status()["pendente"])
    ok, msg = sn.usar("nanquim")
    confere("trocar o estilo avisa e não mexe no login", ok and "Tela de login" in msg and not pediu() and lg.status()["pendente"], msg)
    (T / "resposta").write_text("126")
    confere("senha cancelada: nada muda", not lg.aplicar("nanquim-cor")[0] and lg.status()["escolha"] == "tema" and "Nanquim" not in GREETER.read_text())
    (T / "resposta").write_text("0")
    pediu()
    ok, msg = lg.aplicar("tema")
    confere("acompanha o Nanquim", ok and lg.status()["atual"] == "nanquim-pb" and not lg.status()["pendente"], msg)
    pediu()
    confere("já é essa: não pede senha", lg.aplicar("tema")[0] and not pediu())
    ok, msg = sn.definir(versao="cor")
    confere("trocar a versão avisa", ok and "Tela de login" in msg, msg)
    lg.aplicar("tema")
    sn.definir(reticula="suave")
    confere("mudar a retícula deixa pendente", lg.status()["pendente"])
    subprocess.run([sys.executable, "-I", str(RAIZ / "sistema/sidera-mascote-root"), "login=0"], env=dict(os.environ, SIDERA_RAIZ=str(PC)), capture_output=True, check=False)
    confere("a Mascote não desmancha o login do Nanquim", "login do Nanquim (" in GREETER.read_text() and "Mascote)" not in GREETER.read_text())
    lg.aplicar("sidera")

    # o ajudante não confia em quem chama
    import base64
    import struct
    png = b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", 1920, 1080) + b"x" * 40
    bom = {"tela": "nanquim-pb", "chave": "abcdef012345", "cores": lg.cores_do_login(sn.OPCOES, sn.PB), "imagem": base64.b64encode(png).decode()}
    antes = GREETER.read_text()

    def chama(p):
        e = p if isinstance(p, bytes) else json.dumps(p).encode()
        r = subprocess.run([sys.executable, "-I", str(AJUDANTE), "nanquim"], input=e, env=dict(os.environ, SIDERA_RAIZ=str(PC)), capture_output=True, check=False)
        return r.returncode != 0 and b"Traceback" not in r.stderr and GREETER.read_text() == antes
    ruins = {"cor com aspas": bom | {"cores": bom["cores"] | {"primary": '#000000"\nx = "1'}}, "cor a mais": bom | {"cores": bom["cores"] | {"x": "#000000"}}, "chave com linha": bom | {"chave": "abc\nTELA=x"},
             "tela desconhecida": bom | {"tela": "../x"}, "não é PNG": bom | {"imagem": base64.b64encode(b"root:x:0").decode()}, "sem imagem": {k: v for k, v in bom.items() if k != "imagem"},
             "não é JSON": b"\x00{", "lista": [], "vazio": b""}
    for n, p in ruins.items():
        confere(f"ajudante recusa: {n}", chama(p))
    GREETER.write_text("isto não é toml")
    antes = GREETER.read_text()
    confere("arquivo do greeter com erro: não grava por cima", chama(bom))
    segredo = T / "segredo"
    segredo.write_text("x")
    GREETER.unlink()
    GREETER.symlink_to(segredo)
    antes = "x"
    confere("atalho no lugar do arquivo: recusa", chama(bom) and segredo.read_text() == "x")
    de_fabrica()
    (GREETER.parent / ".greeter.toml.novo").symlink_to(segredo)
    lg.aplicar("nanquim-pb")
    confere("atalho deixado no temporário não é seguido", segredo.read_text() == "x" and "login do Nanquim (" in GREETER.read_text())


def telas(pasta):
    """O greeter de verdade, com o arquivo que o ajudante fez."""
    for d in Path("/proc").glob("[0-9]*"):                  # só o Noctalia desta sessão de teste, para a barra não cobrir o login
        try:
            if (d / "comm").read_text().strip() == "noctalia" and f"SIDERA_TESTE={os.environ['SIDERA_TESTE']}\0".encode() in (d / "environ").read_bytes():
                os.kill(int(d.name), 15)
        except OSError:
            pass
    from PIL import Image
    for versao in ("pb", "cor"):
        de_fabrica()
        (GREETER.parent / "sync.toml").write_text('[appearance.wallpapers.HEADLESS-1]\npath = "/usr/share/backgrounds/velho.png"\n')
        confere(f"{versao}: aplicada", lg.aplicar(f"nanquim-{versao}")[0])
        GREETER.write_text(GREETER.read_text().replace('path = "/usr', f'path = "{PC}/usr'))      # o greeter não enxerga a raiz de mentira
        pedidos.clear()
        p, k = abrir(GREETER.parent)

        def foto(x, versao=versao):
            f = (pasta or T) / f"login-{versao}-{x}.png"
            subprocess.run(["grim", str(f)], check=False)
            return Image.open(f).convert("RGB")
        im = foto("1")
        c = lg._desenho(f"nanquim-{versao}")[1]
        calha = tuple(int((c["texto"] if versao == "pb" else c["bloco"])[i:i + 2], 16) for i in (1, 3, 5))
        confere(f"{versao}: a página aparece inteira", im.size == (1920, 1080) and max(abs(a - b) for a, b in zip(im.getpixel((1374, 200)), calha)) < 12, str(im.getpixel((1374, 200))))
        k.digita("errada\n")
        time.sleep(1.5)
        foto("2-errada")
        confere(f"{versao}: senha errada não entra", p.poll() is None and not any(m["type"] == "start_session" for m in pedidos))
        k.digita("cert")
        time.sleep(.4)
        foto("3-digitando")
        k.digita("a\n")
        time.sleep(1.5)
        confere(f"{versao}: senha certa abre a sessão", any(m["type"] == "start_session" for m in pedidos) and p.poll() is not None)
        if p.poll() is None:
            p.terminate()


if __name__ == "__main__":
    pasta = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    pasta and pasta.mkdir(parents=True, exist_ok=True)
    preparar()
    {"opcao": opcao, "telas": telas}[sys.argv[1]](pasta)
    sys.exit(f"{len(erros)} falha(s): " + "; ".join(erros) if erros else 0)
