#!/usr/bin/env python3
"""vesper-fetch: a Vésper animada em ASCII ao lado do Fastfetch (projeto Sidera / EduNasc).

Uso:   vesper-fetch            mostra do jeito que você escolheu
       vesper-fetch menu       escolhe entre GIF e ASCII, roupa e tamanho
       vesper-fetch gif        troca para a imagem animada em HD (só no Kitty)
       vesper-fetch ascii      troca para o ASCII animado

       vesper-fetch desligar   terminal limpo: nada ao abrir nem no Ctrl+L
       vesper-fetch ligar      Vésper ao abrir e no Ctrl+L
       vesper-fetch original   volta ao Fastfetch que você já usava nos dois

       vesper-fetch --inicio vesper|original|nada    só ao abrir o terminal
       vesper-fetch --ctrl-l vesper|original|nada    só no Ctrl+L
       vesper-fetch --instalar             copia para ~/.local/bin
       vesper-fetch --desinstalar

As opções abaixo (--roupa, --tamanho...) valem só para aquela vez.
No Kitty a animação não para e o prompt volta na hora, no GIF e no ASCII.
Nos outros terminais, qualquer tecla encerra a animação e segue para o prompt.
Configuração: ~/.config/sidera/vesper-fetch.json. Só usa Python 3 e o Fastfetch.
"""
import argparse, base64, json, lzma, math, os, random, re, select, shutil, signal, struct, subprocess, sys, time, unicodedata, zipfile, zlib

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "sidera", "vesper-fetch.json")
BIN = os.path.expanduser("~/.local/bin/vesper-fetch")
DADOS = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "vesper-fetch")
PACOTE = os.path.realpath(getattr(globals().get("__loader__"), "archive", None) or __file__)
VERSAO, QUADROS, MS, SEMENTE = "4", 60, 83, 2712      # SEMENTE: onde ficam as estrelas nos quadros prontos
PADRAO = {"roupa": "azul", "tamanho": "auto", "estilo": "imagem", "segundos": 0, "segundos_imagem": 0,      # 0 = sem parar
          "inicio": "original", "ctrl_l": "original",
          "animar": True, "entrada": True, "estrelas": True, "fps": 12}
OPCOES = {"roupa": ("azul", "yandere"), "tamanho": ("auto", "P", "M", "G"), "estilo": ("imagem", "limpo", "misto", "letras")}
ONDE = ("vesper", "original", "nada")
INI, FIM = "# >>> vesper-fetch >>>", "# <<< vesper-fetch <<<"
ESC = "\x1b["
IMAGEM = 0x56535052      # um número só por janela: a animação nova toma o lugar da anterior na memória do Kitty
CEL_L, CEL_A = 12, 27     # célula em que os quadros do ASCII foram desenhados


def ler_conf():
    c = dict(PADRAO)
    try:
        with open(CONF, encoding="utf-8") as f:
            lido = json.load(f)
        for k, v in lido.items():
            if k in OPCOES and v in OPCOES[k]:
                c[k] = v
            elif k in ("inicio", "ctrl_l") and v in ONDE:
                c[k] = v
            elif k in ("animar", "entrada", "estrelas") and isinstance(v, bool):
                c[k] = v
            elif k in ("segundos", "segundos_imagem", "fps") and isinstance(v, (int, float)) and not isinstance(v, bool):
                c[k] = v
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError) as e:
        print(f"vesper-fetch: configuração ignorada ({e})", file=sys.stderr)
    c["fps"] = min(30, max(4, c["fps"]))
    c["segundos"] = max(0, c["segundos"])
    c["segundos_imagem"] = max(0, c["segundos_imagem"])
    return c


# ---------- arte ----------
def carregar(roupa, estilo, tam):
    """Devolve (linhas, colunas, aberta, piscando); cada célula é (letra, cor, fundo ou None)."""
    d = json.loads(zlib.decompress(base64.b85decode(ARTE[f"{roupa}/{estilo}/{tam}"])))
    cor = bytes.fromhex(d["pal"])
    pal = [tuple(cor[i:i + 3]) for i in range(0, len(cor), 3)]
    aberta = [(c, pal[f], pal[b] if b >= 0 else None) for c, f, b in zip(d["t"], d["f"], d["b"])]
    pisca = list(aberta)
    for i, c, f, b in d["p"]:
        pisca[i] = (c, pal[f], pal[b] if b >= 0 else None)
    return d["r"], d["c"], aberta, pisca


# ---------- informações do Fastfetch ----------
SGR = re.compile(r"\x1b\[[0-9;:]*m")
OUTROS = re.compile(r"\x1b\[[0-9;:?]*[ABD-FH-Zac-ln-z]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|[\r\x07]")


def largura(ch):
    if unicodedata.combining(ch) or unicodedata.category(ch) == "Cf":
        return 0
    return 2 if unicodedata.east_asian_width(ch) in "WF" else 1


def cortar(linha, maximo):
    """Corta sem quebrar as cores."""
    saida, n, i = [], 0, 0
    while i < len(linha):
        m = SGR.match(linha, i)
        if m:
            saida.append(m.group()); i = m.end(); continue
        l = largura(linha[i])
        if n + l > maximo:
            break
        saida.append(linha[i]); n += l; i += 1
    return "".join(saida) + ESC + "0m"


MOVER = re.compile(r"\x1b\[([0-9]*)([CG])")


def alinhar(linha):
    """Troca saltos de coluna do Fastfetch (key.width etc.) por espaços."""
    saida, n, i = [], 0, 0
    while i < len(linha):
        m = MOVER.match(linha, i)
        if m:
            v = int(m.group(1) or 1)
            falta = v if m.group(2) == "C" else v - 1 - n
            if falta > 0:
                saida.append(" " * falta); n += falta
            i = m.end(); continue
        m = SGR.match(linha, i)
        if m:
            saida.append(m.group()); i = m.end(); continue
        saida.append(linha[i]); n += largura(linha[i]); i += 1
    return "".join(saida)


def informacoes():
    if not shutil.which("fastfetch"):
        return ["Fastfetch não encontrado.", "Instale com: sudo dnf install fastfetch"]
    try:
        r = subprocess.run(["fastfetch", "--logo", "none", "--pipe", "false"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return ["O Fastfetch não respondeu."]
    t = OUTROS.sub("", r.stdout.decode("utf-8", "replace")).replace("\t", "    ")
    linhas = [alinhar(l) for l in t.split("\n")]
    vazia = lambda l: not SGR.sub("", l).strip() and not re.search(r"\x1b\[(?:[0-9;]*;)?(?:4[0-8]|10[0-7])[;m]", l)
    while linhas and vazia(linhas[-1]):  # a paleta de cores é só fundo, então conta como conteúdo
        linhas.pop()
    while linhas and vazia(linhas[0]):
        linhas.pop(0)
    return linhas


# ---------- quadros ----------
def clarear(c, k):
    return tuple(min(255, int(v + (255 - v) * k)) for v in c)


class Cena:
    def __init__(self, conf, tam, semente=None):
        self.l, self.c, self.aberta, self.pisca = carregar(conf["roupa"], conf["estilo"], tam)
        self.brilho = (150, 185, 255) if conf["roupa"] == "azul" else (255, 120, 135)
        rnd = random.Random(semente)
        n = self.l * self.c
        self.ordem = [rnd.random() * .55 + .45 * (1 - (i // self.c) / self.l) for i in range(n)]
        vazias = [i for i in range(n) if self.aberta[i][0] == " " and self.aberta[i][2] is None]
        rnd.shuffle(vazias)
        self.estrelas = {}
        if conf["estrelas"]:
            for i in vazias[:max(6, len(vazias) // 16)]:
                self.estrelas[i] = (rnd.random() * 6.28, .8 + rnd.random() * 1.8, rnd.random() < .22)
        self.proxima, self.fim_pisca = 1.6, 0

    def quadro(self, t, entrada, final=False):
        if final:
            base = self.aberta
        else:
            if t >= self.proxima:
                self.fim_pisca = t + .17
                self.proxima = t + (.38 if random.random() < .18 else random.uniform(2.2, 4.6))
            base = self.pisca if t < self.fim_pisca else self.aberta
        q = self.pintar(base, None if final else (t * 26) % (self.c + self.l * 2 + 60) - 15, t)
        if entrada < 1 and not final:
            for i in range(len(q)):
                falta = self.ordem[i] - entrada * 1.12
                if falta > 0:
                    if falta < .13 and base[i][0] != " ":     # poeira de estrelas
                        q[i] = (random.choice("·.+*✦"), clarear(self.brilho, random.random() * .6), None)
                    else:
                        q[i] = (" ", self.brilho, None)
        return q

    def ciclo(self, k):
        """Quadro k de um ciclo de QUADROS que fecha sem salto: a luz começa e termina fora do desenho,
        as estrelas dão voltas inteiras e as duas piscadas ficam no meio."""
        t = k * MS / 1000
        base = self.pisca if 1.6 <= t < 1.77 or 3.6 <= t < 3.77 else self.aberta
        return self.pintar(base, t * 26 - 10, t, 2 * math.pi / (QUADROS * MS / 1000))

    def pintar(self, base, onda, t, volta=None):
        q = list(base)
        if onda is not None:
            for i, (ch, f, b) in enumerate(base):
                if ch == " " and b is None:
                    continue
                d = i % self.c + (i // self.c) * 1.4 - onda
                if -9 < d < 9:
                    k = math.exp(-d * d / 14)
                    if ch < "\x7f":      # letras do cabelo acendem com a luz que passa
                        q[i] = (ch, clarear(f, k * .55), b)
                    elif k > .1:
                        q[i] = (ch, clarear(f, k * .10), clarear(b, k * .10) if b else None)
        for i, (fase, vel, grande) in self.estrelas.items():
            if volta:
                vel = volta * max(1, round(vel / volta))
            k = .5 + .5 * math.sin(fase + t * vel)
            forma = "✦" if grande and k > .72 else "+" if k > .6 else "·"
            q[i] = (forma, tuple(int(v * (.22 + .78 * k)) for v in self.brilho), None)
        return q


def celula(c, ant):
    """Texto da célula, trocando só as cores que mudaram em relação a `ant`."""
    ch, f, b = c
    s = ""
    if b != ant[1]:
        s += f"{ESC}48;2;{b[0]};{b[1]};{b[2]}m" if b else f"{ESC}49m"
    if ch != " " and f != ant[0]:
        s += f"{ESC}38;2;{f[0]};{f[1]};{f[2]}m"
        ant[0] = f
    ant[1] = b
    return s + ch


def linha_completa(q, cols, y):
    ant = [None, None]
    return "".join(celula(q[y * cols + x], ant) for x in range(cols)) + ESC + "0m"


def diferenca(velho, novo, cols, linhas, margem):
    """Só o que mudou. Começa e termina no canto superior esquerdo da arte."""
    s, y_atual = [], 0
    ant = [None, None]
    for y in range(linhas):
        x = 0
        while x < cols:
            i = y * cols + x
            if velho[i] == novo[i]:
                x += 1; continue
            if y != y_atual:
                s.append(f"{ESC}{y - y_atual}B"); y_atual = y
            s.append(f"{ESC}{margem + x + 1}G")
            while x < cols and velho[y * cols + x] != novo[y * cols + x]:
                s.append(celula(novo[y * cols + x], ant)); x += 1
    s.append(ESC + "0m\r")
    if y_atual:
        s.append(f"{ESC}{y_atual}A")
    return "".join(s)


TAM = {"P": (30, 14), "M": (44, 20), "G": (62, 28)}      # colunas, linhas


def escolher(conf, cols, lins, alt_info):
    """No automático, a arte fica da altura das informações."""
    t = conf["tamanho"]
    if t == "auto":
        t = next((k for k in "GM" if TAM[k][1] <= alt_info + 1), "P")
    for k in "GMP"["GMP".index(t):]:
        if TAM[k][0] + 28 <= cols and TAM[k][1] + 2 <= lins:
            return k
    return "P" if cols >= 32 else None


def tem_kitty():
    return bool(os.environ.get("KITTY_WINDOW_ID")) and sys.stdout.isatty() and not (
        os.environ.get("TMUX") or os.environ.get("STY") or os.environ.get("SSH_CONNECTION"))


def guardar(pasta, gerar):
    """Põe os quadros na pasta na primeira vez e devolve os caminhos. gerar() devolve o conteúdo de cada um."""
    caminhos = [os.path.join(pasta, f"{k:02}.png") for k in range(QUADROS)]
    if not all(map(os.path.isfile, caminhos)):
        os.makedirs(pasta, exist_ok=True)
        for c, dados in zip(caminhos, gerar()):
            tmp = f"{c}.{os.getpid()}"
            with open(tmp, "wb") as f:
                f.write(dados)
            os.replace(tmp, c)
    return caminhos


def quadros_hd(roupa, tam):
    def gerar():
        with zipfile.ZipFile(PACOTE) as z:
            for k in range(QUADROS):
                yield z.read(f"hd/{roupa}/{tam}/{k:02}.png")
    return guardar(os.path.join(DADOS, VERSAO, roupa, tam), gerar)


def png(larg, alt, linhas):
    parte = lambda nome, d: struct.pack(">I", len(d)) + nome + d + struct.pack(">I", zlib.crc32(nome + d))
    return (b"\x89PNG\r\n\x1a\n" + parte(b"IHDR", struct.pack(">IIBBBBB", larg, alt, 8, 6, 0, 0, 0))
            + parte(b"IDAT", zlib.compress(linhas, 1)) + parte(b"IEND", b""))


def quadros_ascii(roupa, estilo, tam, estrelas=True):
    """O pacote traz os 60 quadros de cada desenho juntos (pontos RGBA em .xz: um repete quase todo o anterior)."""
    cols, lins = TAM[tam]
    larg, alt = cols * CEL_L, lins * CEL_A
    passo = 1 + larg * 4                    # cada linha do PNG começa com o byte do filtro

    def gerar():
        with zipfile.ZipFile(PACOTE) as z:
            tudo = bytearray(lzma.decompress(z.read(f"ascii/{roupa}/{estilo}/{tam}.xz")))
        if len(tudo) != QUADROS * alt * passo:
            raise OSError("quadros do ASCII incompletos")
        fora = [] if estrelas else Cena({"roupa": roupa, "estilo": estilo, "estrelas": True}, tam, SEMENTE).estrelas
        for k in range(QUADROS):
            q = tudo[k * alt * passo:(k + 1) * alt * passo]
            for i in fora:
                x = 1 + i % cols * CEL_L * 4
                for y in range(i // cols * CEL_A, (i // cols + 1) * CEL_A):
                    q[y * passo + x:y * passo + x + CEL_L * 4] = bytes(CEL_L * 4)
            yield png(larg, alt, bytes(q))
    nome = f"{roupa}-{estilo}-{tam}" + ("" if estrelas else "-sem-estrelas")
    return guardar(os.path.join(DADOS, VERSAO, "ascii", nome), gerar)


def tamanho_celula():
    """Largura e altura de uma letra em pixels; 12x27 se o terminal não disser."""
    try:
        import fcntl, termios
        l, c, x, y = struct.unpack("HHHH", fcntl.ioctl(1, termios.TIOCGWINSZ, b"\0" * 8))
        if l and c and x and y:
            return x / c, y / l
    except (ImportError, OSError):
        pass
    return 12, 27


def grafico(chaves, caminho=""):
    return f"\x1b_G{chaves},q=2;{base64.b64encode(caminho.encode()).decode()}\x1b\\"


def mostrar_imagem(conf, info, tela):
    """Entrega os quadros ao Kitty, que anima sozinho. O prompt volta na hora."""
    tam = escolher(conf, tela.columns, tela.lines, len(info))
    if tam is None:
        return False
    hd = conf["estilo"] == "imagem"
    if hd:
        tam = "M" if tam == "G" else tam
        lins = TAM[tam][1]
        larg_px, alt_px = {"P": (360, 378), "M": (528, 540)}[tam]
        cw, ch = tamanho_celula()
        cols = max(8, round(lins * ch * larg_px / alt_px / cw))
    else:
        cols, lins = TAM[tam]
    margem, vao = 1, 3
    livre = tela.columns - margem - cols - vao
    if livre < 24:                       # janela estreita: informações embaixo
        lado, baixo = [], [cortar(l, tela.columns - 1) for l in info]
    else:
        lado, baixo = [cortar(l, livre) for l in info], []
    altura = max(lins, len(lado))
    if margem + cols > tela.columns or altura + 1 > tela.lines:
        return False
    arq = quadros_hd(conf["roupa"], tam) if hd else quadros_ascii(conf["roupa"], conf["estilo"], tam, conf["estrelas"])
    topo_i, topo_a = (altura - len(lado)) // 2, (altura - lins) // 2
    s = []
    for y in range(altura):
        i = lado[y - topo_i] if topo_i <= y < topo_i + len(lado) else ""
        s.append((" " * (margem + cols + vao) + i if i else "") + "\n")
    s.append(f"{ESC}{altura - topo_a}A{ESC}{margem + 1}G")
    s.append(grafico(f"a=T,f=100,t=f,i={IMAGEM},p=1,c={cols},r={lins},C=1", arq[0]))
    if conf["animar"]:
        for a in arq[1:]:
            s.append(grafico(f"a=f,f=100,t=f,i={IMAGEM},X=1,z={MS}", a))
        seg = conf["segundos_imagem" if hd else "segundos"]
        voltas = 1 + max(1, round(seg * 1000 / MS / QUADROS)) if seg else 1      # v=1: sem parar
        s.append(grafico(f"a=a,i={IMAGEM},r=1,z={MS}") + grafico(f"a=a,i={IMAGEM},s=3,v={voltas}"))
    s.append(f"\r{ESC}{altura - topo_a}B" + "".join(l + "\n" for l in baixo))
    sys.stdout.write("".join(s)); sys.stdout.flush()
    return True


def mostrar(conf):
    info = informacoes()
    if os.environ.get("TERM") in ("linux", "dumb"):     # console puro: sem desenho
        print("\n".join(info)); return
    kitty = tem_kitty()
    if kitty:
        sys.stdout.write(grafico(f"a=d,d=I,i={IMAGEM}"))      # solta a animação anterior desta janela
        if conf["estilo"] == "imagem" or conf["animar"]:
            try:
                if mostrar_imagem(conf, info, shutil.get_terminal_size((120, 40))):
                    return
            except (OSError, KeyError, zipfile.BadZipFile, lzma.LZMAError) as e:
                print(f"vesper-fetch: sem os quadros prontos ({e})", file=sys.stderr)
    if conf["estilo"] == "imagem":
        conf = dict(conf, estilo="limpo")
    tela = shutil.get_terminal_size((120, 40))
    tam = escolher(conf, tela.columns, tela.lines, len(info))
    if tam is None:
        print("\n".join(info)); return
    cena = Cena(conf, tam)
    margem, vao = 1, 3
    livre = tela.columns - margem - cena.c - vao
    if livre < 24:                       # janela estreita: informações embaixo
        lado, baixo = [], [cortar(l, tela.columns - 1) for l in info]
    else:
        lado, baixo = [cortar(l, livre) for l in info], []
    altura = max(cena.l, len(lado))
    topo_i, topo_a = (altura - len(lado)) // 2, (altura - cena.l) // 2
    interativo = sys.stdin.isatty() and sys.stdout.isatty()
    animar = conf["animar"] and interativo and not kitty and altura + 1 <= tela.lines and os.environ.get("TERM") != "dumb"

    def pagina(q):
        s = []
        for y in range(altura):
            a = linha_completa(q, cena.c, y - topo_a) if topo_a <= y < topo_a + cena.l else " " * cena.c
            i = lado[y - topo_i] if topo_i <= y < topo_i + len(lado) else ""
            s.append(" " * margem + a + (" " * vao + i if i else ""))
        return "\n".join(s) + "\n"

    fora = sys.stdout
    final = cena.quadro(0, 1, True)
    if not animar:
        fora.write(pagina(final) + "\n".join(baixo) + ("\n" if baixo else "")); fora.flush(); return

    import termios, tty
    fd = sys.stdin.fileno()
    antes = termios.tcgetattr(fd)
    parar = []
    for s in (signal.SIGWINCH, signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
        signal.signal(s, lambda *a: parar.append(a[0]))
    atual = cena.quadro(0, 0 if conf["entrada"] else 1)
    subir = altura - topo_a
    try:
        novo = termios.tcgetattr(fd)
        novo[3] &= ~(termios.ICANON | termios.ECHO)
        termios.tcsetattr(fd, termios.TCSADRAIN, novo)
        fora.write(f"{ESC}?25l{ESC}?7l" + pagina(atual) + f"{ESC}{subir}A"); fora.flush()
        t0 = time.monotonic(); passo = 1 / conf["fps"]; n = 0
        while not parar:
            n += 1
            espera = max(0, t0 + n * passo - time.monotonic())
            try:
                if select.select([fd], [], [], espera)[0]:
                    break                # não lê a tecla: ela fica para o prompt
            except InterruptedError:
                pass
            t = time.monotonic() - t0
            if conf["segundos"] and t >= conf["segundos"]:
                break
            q = cena.quadro(t, min(1, t / 1.3) if conf["entrada"] else 1)
            d = diferenca(atual, q, cena.c, cena.l, margem)
            fora.write(f"{ESC}?2026h{d}{ESC}?2026l"); fora.flush()
            atual = q
            if n * passo < t - .5:       # máquina ocupada: não acumula atraso
                n = int(t / passo)
        if signal.SIGWINCH not in parar:
            fora.write(diferenca(atual, final, cena.c, cena.l, margem))
    finally:
        try:
            fora.write(f"{ESC}{subir}B\r{ESC}0m{ESC}?7h{ESC}?25h" + "\n".join(baixo) + ("\n" if baixo else ""))
            fora.flush()
        except OSError:
            pass
        termios.tcsetattr(fd, termios.TCSADRAIN, antes)


# ---------- instalação ----------
def gravar(caminho, texto):
    caminho = os.path.realpath(caminho)          # respeita link dos dotfiles
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + ".vesper-tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    if os.path.exists(caminho):
        shutil.copymode(caminho, tmp)
    os.replace(tmp, caminho)


BLOCO_TOPO = INI + r"""
# Segura o Fastfetch antigo enquanto o terminal abre, se você escolheu outra coisa.
_vf_conf() { _vf_c="$(cat "${XDG_CONFIG_HOME:-$HOME/.config}/sidera/vesper-fetch.json" 2>/dev/null)"; _vf_c="${_vf_c//[[:space:]]/}"; }
case $- in *i*)
  _vf_conf
  case "$_vf_c" in *'"inicio":"nada"'*|*'"inicio":"vesper"'*)
    _vf_mudo="${XDG_DATA_HOME:-$HOME/.local/share}/vesper-fetch-mudo"
    if [ -x "$_vf_mudo/fastfetch" ]; then PATH="$_vf_mudo:$PATH"; else _vf_mudo=""; fi ;;
  esac ;;
esac
""" + FIM + "\n"

BLOCO_FIM = INI + r"""
case $- in *i*)
  if [ -n "$_vf_mudo" ]; then PATH="${PATH//"$_vf_mudo:"/}"; hash -r; fi
  _vf_tty="${TTY:-$(tty)}"
  case "$_vf_c" in *'"inicio":"vesper"'*)
    if [ "$VESPER_FETCH" != "$_vf_tty" ] && [ -t 0 ] && [ -t 1 ] && [ -x "$HOME/.local/bin/vesper-fetch" ]; then
      export VESPER_FETCH="$_vf_tty"; "$HOME/.local/bin/vesper-fetch"
    fi ;;
  esac
@CTRL_L@
  unset _vf_mudo _vf_tty ;;
esac
""" + FIM + "\n"

CTRL_L = {"zsh": r"""
  _vf_antigo="$(bindkey '^L')"; _vf_antigo="${_vf_antigo##* }"
  case "$_vf_antigo" in ''|undefined-key|_vf_ctrl_l) _vf_antigo=clear-screen ;; esac
  _vf_ctrl_l() {
    local _vf_c; _vf_conf
    case "$_vf_c" in
      *'"ctrl_l":"vesper"'*)
        zle -I; printf '\e[H\e[2J'
        "$HOME/.local/bin/vesper-fetch" </dev/tty >/dev/tty ;;
      *'"ctrl_l":"nada"'*) zle .clear-screen ;;
      *) zle "$_vf_antigo" ;;
    esac
  }
  zle -N _vf_ctrl_l
  bindkey '^L' _vf_ctrl_l; bindkey -M viins '^L' _vf_ctrl_l; bindkey -M vicmd '^L' _vf_ctrl_l""",
          "bash": r"""
  case "$_vf_c" in
    *'"ctrl_l":"vesper"'*) bind -x '"\C-l": printf "\e[H\e[2J"; "$HOME/.local/bin/vesper-fetch"' ;;
    *'"ctrl_l":"nada"'*) bind -r '\C-l'; bind '"\C-l": clear-screen' ;;
  esac"""}


def integrar(ligar=True):
    """Coloca (ou tira) os blocos no começo e no fim do .zshrc e do .bashrc."""
    mudo = os.path.join(os.path.dirname(DADOS), "vesper-fetch-mudo")
    if ligar:
        gravar(os.path.join(mudo, "fastfetch"), "#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(mudo, "fastfetch"), 0o755)
    zd = os.environ.get("ZDOTDIR") or os.path.expanduser("~")
    for rc, sh in ((os.path.join(zd, ".zshrc"), "zsh"), (os.path.expanduser("~/.bashrc"), "bash")):
        if not os.path.exists(rc):
            continue
        with open(rc, encoding="utf-8") as f:
            velho = f.read()
        novo = re.sub(r"\n*" + re.escape(INI) + r".*?" + re.escape(FIM) + r"\n*", "\n", velho, flags=re.S)
        if novo != velho:
            novo = novo.lstrip("\n")
        if ligar:
            novo = BLOCO_TOPO + "\n" + novo.rstrip("\n") + "\n\n" + BLOCO_FIM.replace("@CTRL_L@", CTRL_L[sh].strip("\n"))
            direto = [n for n, l in enumerate(novo.split("\n"), 1)
                      if re.search(r"/fastfetch\b(?!-)", l) and "_vf_" not in l and not l.lstrip().startswith("#")
                      and re.search(r"(?:^|[\s;&|(])[~$\w{}/.]*/bin/fastfetch\b", l)]
            if direto:
                print(f"Atenção: {rc}, linha {direto[0]}, chama o Fastfetch pelo caminho completo. "
                      "Troque por só `fastfetch` para esta opção valer.", file=sys.stderr)
        if novo != velho:
            if not os.path.exists(rc + ".antes-da-vesper"):
                shutil.copy2(rc, rc + ".antes-da-vesper")
            gravar(rc, novo)
    if not ligar:
        shutil.rmtree(mudo, ignore_errors=True)


def onde(**mudancas):
    """Guarda o que aparece ao abrir e no Ctrl+L, e liga isso no zsh e no bash."""
    instalar(True)
    salvar(**mudancas)
    integrar()
    c = ler_conf()
    nome = {"vesper": "Vésper", "original": "seu Fastfetch de antes", "nada": "nada, terminal limpo"}
    print(f"Ao abrir o terminal: {nome[c['inicio']]}\nNo Ctrl+L: {nome[c['ctrl_l']]}\n"
          "Vale a partir do próximo terminal que você abrir.")


def salvar(**mudancas):
    """Grava só o que mudou e preserva o resto do arquivo."""
    try:
        with open(CONF, encoding="utf-8") as f:
            c = json.load(f)
        if not isinstance(c, dict):
            c = {}
    except (OSError, ValueError):
        c = {}
    gravar(CONF, json.dumps({**PADRAO, **c, **mudancas}, indent=2, ensure_ascii=False) + "\n")


def perguntar(titulo, opcoes, atual):
    """opcoes: [(valor, texto)]. Enter mantém o atual."""
    print(f"\n{ESC}1m{titulo}{ESC}0m")
    for n, (v, t) in enumerate(opcoes, 1):
        print(f"  {n}) {t}" + (f"  {ESC}36m(atual){ESC}0m" if v == atual else ""))
    while True:
        r = input("Número, ou Enter para manter: ").strip()
        if not r:
            return atual
        if r.isdigit() and 1 <= int(r) <= len(opcoes):
            return opcoes[int(r) - 1][0]
        print(f"Digite um número de 1 a {len(opcoes)}.")


def menu():
    c = ler_conf()
    gif = perguntar("Como a Vésper aparece?", [(True, "GIF: arte original em HD, animada"),
                    (False, "ASCII: desenhada com caracteres, animada")], c["estilo"] == "imagem")
    if gif:
        estilo = "imagem"
    else:
        estilo = perguntar("Qual ASCII?", [("misto", "Letras no cabelo e rosto nítido"), ("limpo", "Só blocos, sem letras"),
                           ("letras", "Só letras")], c["estilo"] if c["estilo"] != "imagem" else "misto")
    roupa = perguntar("Qual roupa?", [("azul", "Azul"), ("yandere", "Yandere")], c["roupa"])
    tams = [("auto", "Automático, na altura das informações"), ("P", "Pequena"), ("M", "Média")]
    if not gif:
        tams.append(("G", "Grande"))
    tam = perguntar("Qual tamanho?", tams, "M" if gif and c["tamanho"] == "G" else c["tamanho"])
    lugares = [("vesper", "Vésper"), ("original", "Meu Fastfetch de antes"), ("nada", "Nada, terminal limpo")]
    inicio = perguntar("O que aparece ao abrir o terminal?", lugares, c["inicio"])
    ctrl = perguntar("E no Ctrl+L?", lugares, c["ctrl_l"])
    atual = c["segundos_imagem" if gif else "segundos"]
    tempos = [(0, "Contínua, sem parar"), (30, "Para depois de 30 segundos"), (60, "Para depois de 1 minuto"), (300, "Para depois de 5 minutos")]
    if atual not in dict(tempos):
        tempos.append((atual, f"Para depois de {atual:g} segundos"))
    seg = perguntar("Até quando a animação roda?", tempos, atual)
    salvar(estilo=estilo, roupa=roupa, tamanho=tam, segundos=seg, segundos_imagem=seg, **({"parar_depois": seg} if seg else {}))
    print()
    if (inicio, ctrl) != ("original", "original") or (c["inicio"], c["ctrl_l"]) != (inicio, ctrl):
        onde(inicio=inicio, ctrl_l=ctrl)


def instalar(quieto=False):
    os.makedirs(os.path.dirname(BIN), exist_ok=True)
    if PACOTE != os.path.realpath(BIN):
        shutil.copyfile(PACOTE, BIN + ".tmp")
        os.replace(BIN + ".tmp", BIN)
    os.chmod(BIN, 0o755)
    if not os.path.exists(CONF):
        gravar(CONF, json.dumps(PADRAO, indent=2, ensure_ascii=False) + "\n")
    if quieto:
        return
    print(f"Instalado em {BIN}\nConfiguração em {CONF}\nPara escolher GIF ou ASCII: vesper-fetch menu\nPara mostrar ao abrir e no Ctrl+L: vesper-fetch ligar")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modo", nargs="?", choices=("menu", "gif", "ascii", "ligar", "desligar", "original"), help="escolhe e guarda")
    for k, v in OPCOES.items():
        p.add_argument("--" + k, choices=v)
    p.add_argument("--segundos", type=float, help="para a animação depois desse tempo; 0 = sem parar")
    p.add_argument("--parada", action="store_true", help="sem animação")
    p.add_argument("--sem-entrada", action="store_true", help="sem a poeira de estrelas no começo")
    p.add_argument("--instalar", action="store_true")
    p.add_argument("--desinstalar", action="store_true")
    p.add_argument("--inicio", choices=ONDE, help="o que aparece ao abrir o terminal")
    p.add_argument("--ctrl-l", choices=ONDE, help="o que aparece no Ctrl+L")
    p.add_argument("--ao-abrir", choices=("sim", "nao"), help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.instalar:
        instalar()
    if a.ao_abrir:
        a.inicio = "vesper" if a.ao_abrir == "sim" else "original"
    lugar = {k: v for k, v in (("inicio", a.inicio), ("ctrl_l", a.ctrl_l)) if v}
    if a.modo in ("ligar", "desligar", "original"):
        v = {"ligar": "vesper", "desligar": "nada"}.get(a.modo, "original")
        lugar = {"inicio": v, "ctrl_l": v, **lugar}
    if lugar and not a.desinstalar:
        onde(**lugar)
    if a.desinstalar:
        integrar(False)
        for f in (BIN, CONF):
            if os.path.exists(f):
                os.remove(f)
        shutil.rmtree(DADOS, ignore_errors=True)
        print("Removido.")
    if a.instalar or lugar or a.desinstalar:
        return
    pessoa = sys.stdin.isatty() and sys.stdout.isatty()
    if a.modo == "menu" or (a.modo is None and len(sys.argv) == 1 and pessoa
                            and not os.path.exists(CONF) and not os.environ.get("VESPER_FETCH")):
        if not pessoa:
            sys.exit("O menu precisa ser aberto em um terminal.")
        try:
            menu()
        except (KeyboardInterrupt, EOFError):
            print("\nNada foi alterado."); return
    elif a.modo == "gif":
        salvar(estilo="imagem")
    elif a.modo == "ascii":
        atual = ler_conf()["estilo"]
        salvar(estilo="misto" if atual == "imagem" else atual)
    c = ler_conf()
    if a.modo == "gif" and not tem_kitty():
        print("O GIF só aparece no Kitty, fora do tmux e do SSH. Aqui vai a versão em blocos.", file=sys.stderr)
    for k in OPCOES:
        if getattr(a, k):
            c[k] = getattr(a, k)
    if a.segundos is not None:
        c["segundos"] = c["segundos_imagem"] = max(0, a.segundos)
    if a.parada:
        c["animar"] = False
    if a.sem_entrada:
        c["entrada"] = False
    mostrar(c)


# Arte gerada a partir dos sprites da Vésper.
ARTE = {
    "azul/limpo/P":
        "c-oCw%aR+p5&RVe&+Q1jANm!o4rmZO`QUJPPY(aPGZW1rn$1~zB$7RN6soeavOwwIw}0M#+OXaF?WZ@}?O(T_w;%lZ<4+fh|Krbl@dNJ<Up12T"
        "o?hd&y`IfuS#Qqk@$QzDW_cdVn)x1ntUvEZ8h064%-OMw-!JZtv+F!;IoR{P&Ryml*vq-af?Wb$fN=NK_xkwksoxh%^UP(Xi=TJ7`*{s^Eh~Nc"
        "Kb}_~gk@bkG4}k7*>8|uSGv9;vBbV+W3l5V_V$Snp2utCgmF2aKI6rEKc7C)`<k6`X}s2F6whqe`z5#Q$dXB0m$>X#RAu2wc*n?&_pDfVM&Zqa"
        "^v+VZ#=OR6KcngQOV0Msxv`ILGW~d#>vt&7=Cc?Tc+KzI4?wO2D$j&XLOctt)JqE2@-(kRu7og?I{UkY58>F)UU~O<mrXOf?Z<mzt~7ox%r9Zc"
        "PmjLR72Z#FYbk{V4|gW~lg9NDrHz*p?LzPSQbg&Jz?IB-$z(al`{iLgpZg|O?UKXvjUB&a(p@;xF8T3`Ah`4RD(#<2!K{5GzIeAv>mhpg)!QZI"
        "W<OWfS6|q_fu?+JhxR)c+u~eY5}7ZM`3w2`WljEU!S3(rKa$<QPwGd-@Rz0@E^x1!yZ>dH-4fS+q2v1QU)p`x_ZQsKC8;Z|(;^i6k4y7$pY>&x"
        "NV{GL+_^!W!#ge$SN6qam%V^87DvbDWSp)ntA_R~h*Q7JtM`@rB1hvhW`|pA(dF}P>yxaW!l;)#U-P;DRR=TWy=kn0xwVk{dv`Ty@w~nl`>9Ws"
        "OYHlZ7T+ai%H7AyaJ<|W$C+M#(Kz-q{-4z4SUKKr8NU5kRQSS$^=fMK=R5j`RMpG-H>&O2Wj0>=-~A#=_xG#YDnX{c_u6&VwcB=k+<yKt+v|_r"
        "+~&8q<*jbkZr1B>+HBrz-5jRfX1@L7{N}>u(v~(?@D{n-TReGuZXTa`^JNQW3vLTx3uz1aVkTfk-J;zhT#1{jv=(WOk5$8ddB$YjlG&2uNQ(4h"
        "wU_di>Xyxx-Io295nkSM*)kSy#VWW=7x7-gRtzWc?TybEDO)vLbz2QvO<zVUAOc1Pm>GvxzzaB;0^Bf0@T}9PgL!-<%yuhSaDZtG(ZK^SwE)$^"
        "XX`M;)v)EiG6MV%zV%o`7d<DFKJjbef<i-x-_EVFXr~*2FYE-?7GPUIYa_;@V^9|8+Q^uI0@4?Cj8pb3Fm>`3Ruf486A1$eb4ZWPJdogFE)c<Z"
        "d}5w%6&wo$ErTu`!ycXqByGhWEC-@Ism3Fd3WYD=Y%3`T9}MC*NH-96K-d9c$Iy5l^5_t<1E>y&2J(|HEJrX7SUMcwyz)nWiXm8;nF~bjJlVoe"
        "(ZSI|Ad4}KU>pK<AfhARNJSo|=kj_byKze*^RYx2;UkNri3{q47EFK-Afd}o6RRmc=ktp$eHsI{t`Iz&rF0cW2ZRx+jswsWQdi-9W!P8_SY0Kx"
        "&Bd$-i9I0pCgO!!HR~Mq0CEpPdoc`!Y)Kn$%Ml`1sP>S0>_!$mSnVMPo~w}s58pgl9G)j!1NKOVr%WIn9^B2U2@iNZ80^7dPl|ysbSIjbKb0>$"
        "@uU#P6E(p*KH?LV;gkD1(<4znMUl%ROK^z~T!>FF+9NwYV-Xl;4uP>|VoT<*3X4wgRcKF@^hk<FQhf2p3*MG8<3bj&&CNX^nMVj7=|Bh`egtEF"
        "Z?_#{{5QLO{2M4$jE<rbSUoH&RKxb&j_>|DAr_~aA||Aa7*J0lHJ@pck3b!%`k(d?0@Nf18Z1v$&Xb8p&{0g}kyL5)1HT~&D3p%|lk_Z0{*i{9"
        "jtmzmRM9xa1tU|kWgcj=$grSpKpP5EFV2Jeq6k#W@RKyk%B`JUfSDx8Jv)G<L=kJvSjvS3$E`CHK<j2HSZWx8K7nExJ$%iS>Nv$sA<Sl@-ddm9"
        "Ex|8`T4N@7Rf*)3QVVOA7GjWcTfqBuk_8dj!=`0+0RU{lce%@7VJLB`&QEE#J3e8M9%ed4VZ>H~3P>$l9}lJM*Ofk%cYv8%VqRIKbh?s_fQH>L"
        "^BH`gh#1}*un)L8YM`ZzQnzUc>uHU*1|dn&#<>5A4h#Kk_aG>FaNy)TXQ<eCMu&6I2M2v{ffYxlU@TIt(^MBJ`SD8RCWG+mf^LD6wLWta)t?<("
        "9NSLj@hqKmyz-Q6h8mtSO}3lY^Yc~M!uiP($&&6B&)NPYDVVGjZ4U976*}9`{Co=XOFq3xZ$geeEMu$SJmB{B86X`=YJkF&63O4a<1-dI${~LD"
        "R(8(Pj5R)d^(pzl>l~6GwZ<0Yfx7vn8a{AB*Eb!bs-RAz#3J>E7fosp?M14vop$x?7s*c3SL&yf7md`D#O$|EAUT}A;v=O=IauaxPF+*iP&O#w"
        "Ac^L=Y!66`FT9%KTr%SD7k$$s9liz?v9DC}GS7ov{{wpci*4jKzX;w0Oz`pd_KT%3hx1J_1fMi)IsE#@aKi*yRy676o|-s}`;4y|_J^rEhJ$Wz"
        "9EO*-^{c>5Bn=^JvaXZPaVIZMo|Dd;oG_e(<VT}Pdz|KO2f5}RcX1r)4AT|o-%sN;EgU=Z%V0n`hA0o++5LW#Y=kHz+}Zueo$xTpLw|DLo11Pc"
        "Az4j6-S;;YW=QhTyZ1c-1Pdu>^5nkhoQ!xWW8nNWsA1kHH4Lqp!{f$M3R$j&e6obx2M9>W@*$ieHcWEnPWce(#X-nT$T}=O$rKKhvLKAlSmRCC"
        ")i7xk-7*Z~hb$UJ|6-(87r7k6>EMEcDHEaoCdJ#|@jqC}BvX4Rp_GQYOu0aE0Z$k))a06LsoQ}OgAP){(5%6GO9@{^u+I)VV)NbiJhZ0B&Ol|r"
        "8Z3`$@N9B19euTMO>CU#3C5t9^r7K$ol+~Qr{0QdT(48Q_R=y=p+DK_IpB0GpiSRpGr$a1n~wLCOm?+b)5-|+AJO29`)F<t5BigM<{mJ>Q%p^@"
        "_r!Bkk1e)}X!6(tY;^pXo*s!P)z0<V@wqvn!SzT_G7;mrY|}$v5{B>@wYPB}LNf7r09W{s+JH^O3Lk=SXm@unqXB^aNEIG+Lriu~h8cA-Sd5eI"
        "Wp6+gIHx{B1D<*|@H92YTvVf|Ct?#%d>O)ZKM2pchIw~Q`6`HX5BHIJ#+DtvJRaTf{a)_l@rc5xCyXF7xyY+VjPhU%d&9rdlQTWQHaJtrqKeFA"
        "p%f6=oo698fqB45I0(5PVF!A(7rYa<l;|gz!vh?>h0pM|P0Z;nqSLcDHfNE)lpVc6=5<O@#ye0+sWik=9(`}X_R%|@AGv^mMlr(Q3~Movmpr#7"
        "ak2nsAb)q<!Bc3dfE!}F@XTO0ck@JYUX1NT`0)S*@Ef`D=tL2Az$4U0*Gg6yo{4-b-3Se`f{4&h<bzD$S*0<No%tH25r5!d$kjb?hX?A}k@@tV"
        "Ho+E@Kl7WlqfS)aBf$?~1g{V;A|<21J^5TXQow%j+~_&b&wvw{W5_4CNwyb0<A=MLYg8fdW3{1fpd{1);D8fj!_G#|S5}cZxQ)GFOKZqi3Ct<a"
        "LR_dgRhbbo4Y44rs6ucLmC^5r68Rk*4?q++0XHiius$lQ-q3$$pHYJqh1sM{RuAJP{!}=wNMIMU+*$WwstuTqKRY20%pQ0`oE@{m3bv~3sV?~X"
        "35>`I)*kDH@!~&50`rJ$C|AgD7gwPTsIMWF8)R~!{-{o&81%6db5sv>fM<0nM02!{ipKs9MYuZ$Y-*<t&@z3P%7GlVJgXLSQn)b38Py{R!@*ic"
        "uE4gVz7w_Qk)%BjhQg|3*5NsLO|Qr^#g!gY2dLhIc2N~Um20H%sCQ~L&}KaX0W1gFGiz9%#Gf>|AWL1R8~XO>teU&y>G(PZwS^ZzOlm(^C*V(~"
        "ZmT*vU9MeSY$|^zual_e@y5(V<)JgHot$A!qteCmKqUnh;!+Ymh?sE$6JU6U7Bn~7)af>aC+dJz8H3gg_MM>qMHPXfF#2A_l?VH#G#evHJ&|mM"
        "*R0Lb7?)Rvr6&zs(}-a;r9^J{E>s62A}gr1>~~%<+97|a`-5GDxKX*qSVmzOh5C^+AAQ`hR{|F^88900WNj0Dsd^#*@5mH=M(;@MXjCUCB)AyH"
        "Y@1XM=r&?y#>j2f8BXLgvkoK<+}I&lNn|zlfOSK<FU`n~8XzTblyy88-Vdk;%#b<~vdwyd)(-ln?6cOuNA@h*DnN#)qBBx6c^?ph^j-BkS!2|p"
        "jI!CtF%MU%!eBRRh|g3Ts-5(mx(IIbM^!B4S1$mc961San{Fw@wh6sKl#1FE<d2<^-5gxjt-w*4L|$-?_YHPH+!KoK21a*-hpMqt+iTaoqNrvb"
        "x(^KE%-aps1ndpEYXK>8Lp@a8mujib($)34`nwpYzR5nv4kc}SBvsk$EYzw|6V(#k!B7cV7dy1-sAXvtdpuMzv3sKS3eTdlR^3FHdv;Z7ozwss"
        "ZG#yRH=eyNG4GXXKq7bQ1KF`tL!{*3p^;*zt`5n#KyI9#sgP7u-9D(Iyl3(GURV+AO-A~|e$M-V?tx|YGccAq%-#pYkIs(%(WQ@pI2qZ;ZH7Hg"
        "r!;oVr}DKy&%5rDS-IzZwxX8Un-m>Kh!kRx9uDbY;SGmspt=ss3+_%s9mBCc$<i349;hN>K%KFSmz7SSx+)Z^K;&yGvO-m(p0j><H&ykuT~)1`"
        "Dykr5!Ets_X{~NE>e_r)JsjL_vnFr<`7iq%Bzy",
    "azul/limpo/M":
        "c-qxl%aY@`cKnqNt?3B7AM-2YSwIlA^1|V;R}TOC%}h`#@S*COYj51$qF5jaoJXEK3D(Si-~QwFhcnBq-~I?;x&7zukK3>PpMU)?7faAF>X@cu"
        "J{{xf7=C^CXPW*!@uT<^$EUv^N6b21HLpcpBerS8Oh>Py)zM8yJI(2)IqTQCdwgf|Y?L|qJelbx1I;^XZ<D7x?epZ&bf<Is9L(mA5WYvAr+eBo"
        "=j6Jd#=ZUEYJHv@F#D1B)Q?w$-;>TT3CDTnnVIYN`EaT2L;RH&Jv(K}hSQ4i+IjQbJAb%ycl8{L_qFL6pRcW){jq%?qxbz`LZ>~(Xa}4bVpYe-"
        "F-9XU+dYb4?MDw?Ib}lY)-*kvKg8}EupF~#$4t+CCBCl?>+aWUZqH6}a%o?oxY}RG_fviv&)4`g;h6myMdkw<jr~wa?z?EY&BqT2%Ez44k(v9c"
        "n(DPLu76=+dv=aS`A}Ky`kpO%ZNkEH%1(RPcChD-ovRq`qEW8TZ9iop4=}ZhsJXNMkFTuP`-xvx9ZwZkpHm$@_am2{q^WZ}KQqg#lWoXur(A|_"
        "xv5<<+O~Q<MQY%tj(*g3-KiY|H3!F@de?l_ms7azQ)#tpDzolG$)&4abV$~RklK2hr|(PX-QZ_s;`hEE#KC$R>Bo@n$!HhX$5EWrbzkyVG4}WG"
        "{Me}7?uE(~`D}!9mPsdqbu--TwN<Vi3;9dIT*;x?k}dX+sesn&RjfT_K3x>{^8^0+Neq5!v5)H+cKT|ah%HaC45#*T(rGjGnEatRm{V3~W&Ais"
        "qD<|-&TZ{EMfXg)<Jo!<MSCI~Kh2juG}Qa4J-3q|;dsv`p8OT^KJ&n!*?Pam@oufK-xwT_nqIa1_O4Hjs=uoB6e2Tgp?oT#`53P|)|}*7*O`-k"
        "GwZ3C*AJv;t^w=Lkm=WVZfp6II`_wWYB?6fZX}*M+F56&eR$_$|8>GuJ8|Fr*toY0w*3a++&ZsV!T9~&^AM1kRSzjX@c3i0%6`DGxdzgP+kOgN"
        "KT0~ki^f?Mw(Es=ME5-HA0`@}7c=!kBlI8cnM%6$$$@%ooEsMNX%jl{x!no<=~SreRfF0q%5B@bo<cnD|NObmKgh;;3$PPeZSU$?=<R!)d0vI%"
        "^7X}I!r)_%%0p)lp96Qm+B#X=Kd6Oy19d-bukQQ!9HeFYl05y_uix)#{r#FlcDv(Qd!P4jc0%9xd!BWok-3?#r<R+(+u_f;dT!41zUWgx&4=#b"
        "XS6<M;rL<mw<Fwe%+lzTGeHmKRZko`_^YN5sL9jD&Q4pS`*nAp8_(DN;k~^nS8tp??>Ef-L#y*2_A2YK+W0bNri9&3eM-3hR&~3Hp2E+LR|L8P"
        "QJuPn{lEkD`en=}I!+Y1#n&G5x8nzU>^57}(u9V`HR+FNZd=Dop&X8|yP%+Ss<V6y;9SSP{r-*099Y}-d-MaTPF22zYkGrK=jNYI+q>}Dl5-Nj"
        "USod;4?hcf_v^OYp0_{#G|TsY?cx@XPgvrTmb{duF6N*9Yw^!6)-5(*PJ9)98U4d5I8Teqi>r&bi^s}-@!@Z-;p5`d;)|ByB7r_QIZ~G3$Im!~"
        "w1m8bx<pF@B3z71Og~&E<|URTnI+jJ`6b0|y_ERRmbaHSZC8d#sV><r*)2IN84=A(F27wY*QJ=HXvS2Kkdl^CmQt5$G<#mE)fKJbE6*#ea!ZZ;"
        "v8JVFdRcLUVIuI53HYSnBrM}ov<#Am=vgiYGc5g*n`W$P^+7-^LxCF|ZgNqdSVs(SpT`YIZs3=bIY^lGScbENZ%jeTY+wjH!@!^TK-TJ!%ffL("
        "m*G49(IDiMi_r=?jO6l1eIt36#wKRSYZB&-#vnx&IkMSv*&MHoLFz1WXOTRM)X<dT6`z6`${PXoYegi?GLDtFuj5l;ATnf;AIn(aXJ^dzK}DE|"
        "4-;2qnj@fzD$BGvr2S}^V@Y9E$C6?}Aq(DY2prJh!gMuZ9@d*ac!GgK!8wHhYkAs)wUHBtxI6sv&7o!rzpw~G?htZ^7(2KJQbF}%EV*mL5M;+`"
        "xiqlvQhimZWzx6`g6<G>$IFIHfYkwgS1^v~I)v60jKKj1ygMM=A$pEhR&a&^X&`Fe&}VRfVJt8P<a&HN$8&#X3`EoewH{F&*zuO1%4h)?4){sH"
        "8N%rqP6W&Y%3O}iYH5)bmL~g<etaHDq{;7l@PV5i!So?0p+4|~`-$UlCISz7@{yzl)8niD6=M7hTR>SJRODk-@_hQT>HT>FYWuj0F@(^w445Iz"
        "<rxHI2vL?9*&Yo8gL&l2XIX@J1(l!Aqabk#7ky>`VQOK8!BiB+acPf?+QfS{vrtm+Yn2~dL#914%}5|(HjgIcYdv7h;TQ}*mc*N)9^+@A%#XYV"
        ")Kwt0Aryhwt1=-FjpnNaIX0UbEV~D}2dx7b51a}U2O<M@1s4Re;L-)ef+LsmDvSWDz&N4+Q;@cVy8svkPaeTF&jpGi8Un+KYa|$@7zVI^v4Mp$"
        "jAw9E`FIvk2@&%EBA}Ik`V2rxK#hj9w=5*9BOXBh14uy*^2W@fWQqrS){$JAL|{W2gp4Nvga8l(coZ^Cvg3m^1{N<&eU+1@<p+!zirdcdEMO7J"
        "%o(AS?Hf-41fdSupeBd4x5Uz}z&^)f*O?O#gE&>~Kyl_MucOx^0kArfCa^kOwro9Nh!K`$Jha3?W)WzK;FD<7bKzjLX0yZ%*jtX-VFhx)PlU}8"
        "pc%G|PU&P+wEQG|FsD;z^*Y4^P8wyfHaH`?pk-yu&>ox`7>htu1cW1~I|4cpendbgf`P^d*D-?wdqn0Ew+6-tx6xA|D3W+s82H4fRbgWUcA^9k"
        ";tW7XfX9*I0G>#Cz_k%sq$6?=D2mB#Rmt43D@LFxN*Q4x-kHsttjG8M6M>@$97W(LX8z1)_V>mz+9#(gUZ+7lGSVy3Edx@rxW*$Ove^%MQ&8|k"
        "L<%Dy714{$U(4+dCHyaT`Tz2dh>8-HSqh^{-m*nY>aar!K9V5+w@WjSqbW+ly_7szjmTz^qn>3%V6_0Bh&oOA->*#-86@z6bVC`7Cj}v?#9bMh"
        "-<OT;v#Je^iiAt+|GA~n!-|*?AOpsVsL=}k@Ra0T7YWa*qtlf-nswgvIKlwjvjbSLk3|dm+j(c78X}+DD8hg^APNS<)M3<?8!BEJQAY(@umu$_"
        "+kfP(G#<@{>}M(VXcbKT8}_hSgn<IA0Xng4M$jxaQuKOlc#3qmOp9BelP2~eb6RC1Kcfe0lfVR%H<((5n2Os;H~!SL%usQUK)MJNG7K9Mx3%42"
        "*rvkA7J;i)zpWf3el0UrNZM2aFLgi>LuqLwFCFsW?2ohQRI8r*Mm${2#-fDn%LpnVZi5jD$G!pPb!<^clB2L>`H|MSlO>-c_%7t_d(gc@@Li;s"
        "%Mx@h{noA&#upwSgc)=0mbIl~1~ur$9tG9pavEB#u<V?=ile?`xGISrW4spvz*Q0wS_4DK-95nX!P%bOl>JK$?<Zu%j_>V|AuI)M+@;eg0Vs+Q"
        "S?}1jDA*~wv8tbidU%U+uWp>at})4chQ`44Ja#re<_u;rZQ{tor?DURn8I^&#1@bGQ@7Pl#a_$vZ^nFLKf`=13~EG*aPvdrMo{w5Vpgq!yB-QQ"
        "&OuAr`N^3<yOg5|s!hrCvX|@Abzdo1@H|s)n3gOx@WaO9B%?@PW1osfVhBKfry=Ai7!5@vC73-4^rL7WqCSqdK2(NAkYo4)RhIi%)p7>ClPa`}"
        "lb{>|`73Ux{2-Kk!Nk-0C4>1hw+4K3v4v1pp-w~O_tvZ>^HH$ePmu}n!|$k=q!UP1l+fH(hp}n3!^Y7Q`QbXLZWk%bDbM}JE0ph9JBuKMx={-?"
        "tEEeA^KC}}nFjR0%C8@Ujj_$!PFmZBZTo;MhN`z>>Gd{_h@%Na4x>r*6yZEj^l>9msU`H1Fq*G@rqO$vNPy(An}|lMerFeV%XYk$GnxsOl@U3s"
        "mqtNVD`ih|9ZI~ub{$w_+aN{IP~2io9X@W%@&Qq*+JTZzKk6ArQDB(w$UY3p;D(C&jmmtyt)$D`Z6FzABNO?`fNGukif=C|vf_BXIFz{rd(uXP"
        "Tb(#AXzw+YyTlQjcRAZcmCXG~qGX3#G>$>e?ozf#;;0U_Z3n0Lul;-ECV=~YXSe;rX!Ut0NIHb;Y18aw?8mi#8t<j}O5}w#%OkY<zeB74$whAS"
        "d-0pzl_i(|TK?qAi}_-@jR{TC#d^G$_}0r6UPQcZ<F)#2xa*CE?P)c>piWK~^Y%>VRNPZm4eyNb85gC>#yWL8Q#Gu%!{PE;-f`Fw^BT6>u;;LU"
        "-|gmMZk@)k-x&+5SlB5<T@2eZE1y9T21N`NJ%*n*wN1zd4D-Fn7_K+HF-_5O*qV6-`@jmg<aB8>wPK>g9vFj$U#40P6A4Mfe)51yMUL?m%NPzE"
        "=CWh>Wu)OSTfWh7nyqn24#S($Fg5QkK1Nzo8pf8db@*a2CC_1Jj}s<}qAE|^=1HwLK|H0R;a$)@FIG+{!`;iDybWg=?&3TQtFlaX>1&uGA!Qls"
        "@-)m%P#(s<e1L0-%_B3<eDO2e({7vk*1|DP@hucCS|O&R4~lZpIx!!tDhfv|`(eEJ)NtLq2HpG@Yq$Ly{_hRM!{rrkYE9~{xwah>)FIA2{^k|0"
        "g-U6@^G@7f3f@~K(;Sbr^J+DGDm(sdE2a#17IPM))vn3#7`YVY#CZwh9;5SOy6JdXy7C@OsVAXGUBJ&JG<R=n(+sVZd(e5ol~zqFdCeG0iS}Ts"
        "aL2nYj=&uEaJ0WPt(7$As#Tg@xw`52-3UH!8+yhZ_f|sfkJU9#|57U};*m@3up~Sa?Rh5JmJ3G^o>m%cFtJrcE3f#`weoPXq0sHBNLKj>yfaos"
        "^Y;$BbJ4hA%(J6yvB_H9lO65H+_2<PU<m|$Tf2EaTfs5)^l<o{dFW<^75GjV>WB<tQ|Xq$FESY`hx7F8=vl3472K%nz2EWV19nGvwuXl13M`b("
        "Mm7|@u}Q!QMi9<ImvxodcS1tKTIo@qPg?No5BFGkes5bAf-K~t_{MC=3(v6@X6y+mUf0H`A|8(MzAKveFSA<jE9S}T1CIb#$RxxM?21j}u)xFV"
        "=aW&8or-xIM<)x5(AZ=-(T<8ywDB_$E*v_pTsQ-80&Dv^Fpqrq{zRq_=i!~9zpw@QYmT#JU@FQV;+4KUifUwJ5MDtYBzm073jasNg_ZTf$|CZ5"
        "XC`q(?C6C&rJbEP!4a#_opDZcEoP~>uK<+~V1qMvtQuB$>KJo+M?}jP&N+~i<V&ZIz%!~vC`A?1zI%|htU=6;_mUc=U)a9~u2xz%#7}n0qbd%m"
        "z~7pPRd|JwYGBibe<G6cQEYK7;kY(k1*42CC=RN6p2L1d6;d7NYfzNPOYjs=Rou~JZ*vh@&A=U2TlG{S6I57^I0yi-5#y{ER;#l4)Dh1EwTL^<"
        "!6Ch&dNC)_!ssEZs^-!=ky+(CaG5F`qVKFQ))<S35y$F|cCqe>cXWKrO$5T{L^fMh2lR_8CDfPB<waHQYGMR3c!KBh4y&l@!NROKTtz0BeXepB"
        "S0p3PupTRpPeo=Qe%xVqV`Sh1`ReiJ1!iA(PKpN44PscBeR};MoM{6w&>CwZ;nxGeF=IvB$hwMvSRGkqwG5t5_+@l=LNE9Y=XjH%cyR<982tJa"
        "6&QH6gRNAR@QX}vC%q^OsPXVLL^k4qJAvGe?30aw17ev7B@SqhA_hyhb3{wCHR26cl5rYlLvD~4R9Wg|8O^E6XC#;}WZf~Y$TN__s}H<50n0HG"
        ">H?3|bAH%}=Q$TFV>GImjd^5d$-wMT><+>V__6|S>NqRA4?=}_S8*CJKqM5EFzS`rOr6<ay%MFwug($u4By#jI(QeWh(Sj*h%w$T9D+YF54e%#"
        "i4n{pZbq$e9F@|@zr2%ZiR!ay^pvEk$Ir|r|FEXmcWE^;311$n?18S*nA5;s2HXJ2j+K~R3<f)S4%-+9_0#8uL0SWDhy7KZO4y)3$OkN5*#X#D"
        "#44RDBEOoA(P2L!CzFBEVG-Nd6x+ghZ+(~y?}#SWB4Xp1IYxuXWM^PCuHp&eiYkK$Q1sAMI0EFXR0R%vL?$Gov$CXEIvJ;{sDN&2q(*GhQubX|"
        "(<&~4;Zz+XpzQvuG*Tg>iv?E3j==Efdh7<M2C~#vk>aYpaUJr}q)XUAl5oXZMfW7S;E=QgpHIA>8Bu;a*G8Q-Rvg)S)W%@-Bqpmyx<%_|$Esmn"
        "A*+Q944W}Ger<@G$PiS71U-8O{a#fW)MA{K>w}+HavvFhGcsPRKX3w3wyH{)5yu!ZQ^+RbN8VF}iALPfgcJ2&F*7Q$vpZBFg?XiVk!nLI$@Abt"
        "`96B0IyJ206izsy8bthAF{o@|SW4p_G%mDK19DyY(%HY+-FW}tdUkoLQz{%X0Bfb9hNZRC8JS)723T9N5cZ(1FhWI>9!Sa#&`UKdC4<#uVHiFE"
        "pRk5kvlCX6s@Np0t*Q}U<ia|Y3Uw>>Na<;?9#P(n)H3_ST9yA2bWZLfgLbm1khrp1kwL0SDR%ZEuwWCz8&VCKxB^Ss1#~h)Rdq3HtO(W<{;T^="
        "4NN|~4-Mv6@sHs(RMnH}?YW}ffG(`c<6~7WoT{HSglMzFQh5<WtmF|BvNu%<SQ=}KIk9199RiJwdkrfkLHz?9N|R7=F?-a&^iFtQ73VI!9jJhZ"
        "q7!cu2kdn0m0$waSxw}Kk?|@8_E7(6&{pzgbOw4SmXlxTCG1Cq9Zl>&r6i@-wDU4z??eOwak}F!j%JpN_={Sa%qHz5cDYN<qBhC%L<zgxIxON}"
        "?V$qqCfX~pml@U`al*PP>Nc=t)t*8`wlc&`IW*cG;2G@>6ul}AqHlwpp@x$XJ2Z3QeAHKrhV-QLzIG6a{s$qET*kgRdc?pM&$$m$*HG7He_|&R"
        "?};&}N!WiigHSC5vL~_68sS75s-P>7<%rhtlvI{95VWj%pn5&BDej_fQ5WG6Zy00^$JI+p*mj=8gEXNbx`>6OUBjl(fNIPDUD(M*JQp9Un;UiT"
        "L~fvB0Sfx)Yf>*%GM(y0doag!#60X}jx#eZL@0X)@ye>gE>=58%r^A=$fMETO8T>^H=!p=^GYkGs9gCj73RjCX0Rw@E>%EQS(Cc0Vv9;tZ>3sD"
        "vQ%8ij`P}y^2lyWg+vY~S7hoGsyyzXrTRFZcBF>fPp(O*D)O85*Xlmp2cl0kb*RLs_tBM-_^Hs#(PgNjfgJfGg^7rY=hX*e8?$m}OU9)p9B0%F"
        "8$avqMH7Qck%FTiVtir&yWT=wt$H?!r`|Ut@z2JPQp;I-_#t(F*KT?Z>dr|F*2GJNdJqb^SglM}(SE9E$D}<4(T?;su}2bDu*zT+xjHK+wcq~d"
        "AG&i{r2",
    "azul/limpo/G":
        "c-rNh%d+E0mR*0P?3!stSp)upqkg5j2OtQJG?2;EBbokPdu<1K@#2lB%q(f3%mB&2^SsYK+mZRdzW&G8-$T89&0l{n;r8`EzyAL9x9flY{Xavl"
        "(Vxkm`QQKZQRAY|XB@q!_;c8Nme-kwYt#3&;qkYB=AX?C%lA#XuzBeD=(71eY<@pJD{^&y-)+ups)duX!||TKtKjjvZY$S)BgM3N+H<piqh-h&"
        "OEihb&7HUUbz4b~&WUkz|FpluTZXffdp^g<=KQ+3Xa764*lMnO)oZ(KrQiLIpY5_eU$QPQ>*y)N$-f&*_4#;oTuyh}M%VNq8mG<g=e4c7{`&m>"
        "!~S2{)Y3kW{u}S7J==JCeB0+}nQaDb&%gQ|KKX0d$MnJS_mgeoE90&#7PeLzPrm3+e(66P{bc#!Ium}f{N}9uA^Sf34u?8$$lqp<$8itdd)1_I"
        "ensfs65+AeRY&Jj{k!k?Tt?h@lq$^Ey7c3Rr*F=Q_Q_aI^=J6CXPQ69@z-AXSW%Z(joHW7xgPG~cRpqI{loA0?Td>H>-RR?dt{B)`zv3s+HZe9"
        "UDfK@c)HKF+K1n;ZQkp9b^b0h`eR)Q;rA+1sK=ULA1635URUF8(|LE#-b$QKk$vBE@bGQr`g~dHCBwFpZM(@Xg3oupA3Jm?Cr{shZPPWrmyJBj"
        "hZ?x8jo}x`5XvU#w+4S43x0nt$OrIq2(sZ7j<5E2Y(1APHEi1P@(SNp6fR*$+(;fb^51_f`|<k@<Gc^Q{k45KCh9hwwneRvfBP}subb2w0OLmT"
        "rhETyC-ifFMdAB*-9+m2{rlL_uc9_?-LtJm^;GQ+Nab+!1BTevp|C~F-F^UgW21f(-}6S7aUUF)SaNEGq}}>{38}~LGu8&PTmzLZUn%!C_Vl3*"
        "l#LVaTR-jxkV6@HTpOl2d39_)6@hXrgUy-aaLnJee1)S7Yy5Yo{o&;5`P820Pfpl?kLjw;cY8-%d9}ZP=*``)>+RaVmrajc_D;E~!2Kt@Qop0}"
        "_<1Oa@fykR%Fgq17G9#j;XEL3GUk9V-VUAj;diC)Px$FOEHC@?V{e@+)V`Yp;s?Z+PYt7-ri<b86n7cW=`<O~Qz*wxyGq9vSo4Vm*v45s;k838"
        "I<Nr4QOEcpvKwbHo|0{CMcYPr-`jSN{oDCt`Dy$(LEB?09cn_iPr$thXOrv(;k57Xhaq7)f#&`LcQhQ4L+pMU&v)=CUqQhG{0k>+aN?%=4GyXE"
        "{__xG(}ynKZ-=qZlS%k4+T%8tPcggBUE!$y>csv#-uEc{<g&x`bx<d4@+N)=o8dH*oO^pZRkmR-|M{xJ`FYdSwlnR9w^{4_<8LRAK0c?!b|#M7"
        "26n3T(`nNBlt`!ceCz~oJ>xZ_v71o4;{;i^tls#+?wijwlKRd0{R!rtYI6Vhh7>FGd2GPPb91+CZ@aH>YyLcNtY<t=)$GHJ7dB{cd(}EBOnXLV"
        "%flYDyJUp7gTy5db^kDJ&exd}yU)M3gU2@KFMoF@_*hOpI%ocTF1!EMzCQ6#>0>oYfBP`ZJ~m-B9i6bc<wKp^(XjKWspd@qtf%g<T&Gmnw%-#-"
        "i_=Mq{26o|dgZBet#Zbbqt43^^Xc08YW%vSDNauu>ouVM6}1?L6Hq88+0R}|r=<EMY5#!|{!sqH2|S(2u28P%$9M7!`$#!YFrNYYc{E)uFm0Mi"
        "`1M@48z8n*`~3uz)8}sg*#50QC&PTIZ-<_D72@IkfpeWt<i&7Wy(w4h@>Y^}9iD%rSHkt+x?3TOAJ$+_eA({);i^yVd+RtH3(yvr_B*?M;^{9k"
        "Y&Y`EC*oy1k@4w7^rqv;u#J?DMC|j#)|Jf@m+LUtJu94GLplva{mErp-JhFtw$O0PQ=A6l@dNd=yK_3(t>4j?TR?s0jaQ`c0pbqVePp}m(*Pc}"
        "e9i`n?`E72<8wD(@83-XbpxBnJyZI*4sPl3@1@48adTyg4v^|IC9)-0b}99^CggXE3gdNzY8c%H{LXjFh7p=CR(gkP)YX@hOV4|@Oz3kHrf0O8"
        "K7f(a3e=7Ut{)oZdF>+YlkLz1`|I@hh8PFRyg$uS&r|Y@AJ(28KUUlMG-QW;`0sM?yzF@zyux(7c6j9LE=$6EEIi|~DL>)I&&zYpYrgMgg^m8_"
        "xgn09URF7k&+Q~TZ;n1UcfO2(H`#kX`Z9(S*Z2G|txq3T(58K_yN;9h+V!blEyp^2d;w#xR2;8fzq#UbenF3Ih3o#yu^#N!pSQp*|2PHTuR!P_"
        "3s3EPrJp{u>1~u>%=p7qBz=<M60Y_is>{i*MA{E88^rrhU2d!&Owj$v6rOy$GGzIb9C42ou9k%^K;->I0*zNDzM^h-6#M-&4aJk=(@FApdSd;_"
        "!58i?A2J~S#_%70%$s~z;61(Fk+0ScFR9s2?oONTIc%b{oVdMw-9zJcy?R@Bw@`8mqaT|PdVZ*F^RK(ddBi_X2!}rSJDg>I4emY-!d-uS3$Avj"
        "aNUpuE1>U>6v)T-#rhMx3d4^}vgtDmaS5~12h3Sc3s2`)0G}tKv|NLm9hp~8RcSlMJ&rH6T+oNhDG1_^i#GYX>F@IVesbjV!>exRg{k2hiiO8-"
        "EXF-Qvt$R}B%FA#tuIbXVLRB+|LyDc_5Aw#Kf2pL_iuj-x2P@M@~zy4TfL39Uc38S_b>am4?HB^`gH4yp3R5$j<?YBhaU(N!Y$~t@+0=QsL%M9"
        "$`R8o=35;6By7;#!uoIYzW$c-E$KkKrFzTVEr(l<x14Xe+;Y8@?pFR9L+M@Z5^qIn54Tcn5yX%wimY)PY?$FC)sSs4`OD|&f?>SX{#N6yCjMIG"
        "$niG*Ihn@(Hp)}!HWs9ix5n|7dVaS*eTTsYd$FD1ooRc9BpvwEcSRfD(yr4H2bnY^2y}hl*FP3ZGEt8)utV|#WkPNm*m!6}fmH`fC6BM-^$xx`"
        "B4K<T;2x0xeW}_j?s^4FA9cGZ`4uR=!lF;<pO;q=)hFF2A*JrEsOqzVUZEv#_F0d~d=mut*!j?hCRVQ?LFf?tWfj<~dpT-w#khX!l)ye6SNL$>"
        "LA&tQz%E^)pi%ty3Y@<FbD7mE%=*f;<yNcBq(_Y;F+rQ0#$E3Sewmy+>pBY-bf^i5@MZOb9T8ht;SvQ>=)AM%mx7<T!ANZKhaMhOMuJT6`=SSO"
        "tCuVaxIjFRLfRc{qY%ik<R?0Kq(gi~L>yP+Q<B!;mRLjAq>G%Z8lg}A#<%XRcnK61#Y<4Ucz<G(2r4Q#B`5}hVjyI^kcZ#V0$Ejuf?_35iTIMu"
        "2$@8ZhQcN}FtPTq?<IfX(fT6n`zAM~MWKNz{z=*n>$gs;+OIGP3X>qW2i2D#zXy3d$m78t*YOd>bpA*(2f03Wzfp!|<k+d^%7_t5t4zeM*;fKY"
        "XKqxzkb>D>a6{;A=ZHc?iGm=?tx+zGfo`E=(lV-*M0v9Py=v2OG?p5X2B6zV`6wp(f$l3G#Z;_Llz*ap6P24W(=4*%`4{TQB{2^Uv?$la<`c<G"
        "-gS9(5IHln5^4uzZ?Oc67nL2ctfD!8v`?Oi11jkpr9d2Xj2xC{qC68(NuG)FOdQD}ohQ%4ktAZ@*vgp9m1OhO(ei$s_>{b)WK6zJzvYS~^Q1nk"
        "S&{lyd6QI5PNT?SPSru$sH~sljTGpoI!T^L%9RvpuG%jzBpxF#BpPl??U=G8DWJS%+HqKa>p0%vy3D5YGS%Uh6!@vc-)jHa?oGuVt960Y>TTZ&"
        "Y$8=$d7`s9>AWOYB)Ot}7t7O<B0EWt+ut;2_EGqpJpJapwk2=6N3CvDIl4(EyoVm-maH=VN}VJ(CnaB!tJBC8N)?K2mt4c5i*QnoAha?GeFn}E"
        "jv?JtMsqiQ+xno>aU*N4_OoSY=AiFrC<k&<Tx4o4V)Z0Y4s5@|PFazj6*^g=lNCC-;X&f)78)|-Bt0uMzvLdn>F*I+Vq2Xybk}ks<GR^j3WxUh"
        "dU37<Pjm<glo|p|M7s1!4Y=g=b79DNMO8!VobrInbZHw-8eaH`eDYJ+l26Er@T_W*chR)hCTz6X?dQ7yT6G^;N0mM6NqL~z1edx@)qla+tRj<#"
        "pPOn{bn~fOsSIh#ZNRVIR>(!vtq4kf8k#;r4H{>(4Mc{XAX-Kxoys15)b6CM;ynZDbjirppq-!DT2Sd4LMd)0zX0DIP+r&c7(g<U`K|zE6&{Uf"
        "j}%ipsJ#Wy+w-jp+oUk~Pa$Bz^Rh(Y#PA(wC4%z>^i}f;l2(3GwCv=*MYR5u#1;$_iXyG(_9I`v0taOc!;;zbv}`bw3GmXghqhwhwBo()Dl)$t"
        "6uP5nQ7jbnU@&1a;UvZrI#;QiP3KY%RnLc3{hbVGf;qg&=`tH#rzl*?0ATz<iQ2z^G2Tc3Qbr<674FAaR$QzJqBYdm=q+V<l?IA=rQ{XW*PK0O"
        "meKp2%+4z6bQz=3L&3&?nEqu13MvK|IjERbC=D%F<?IgpKXmy+P3~Qb+usIN+Ci~6bgw~a=o@Y<waG&^)K^`2H6UO?a9j`}y2drN$&Zr$!?o6v"
        "6DmI)uT6>IutFQfCGE;NIrs#LLwpB9W{B4)bBGL{p(&xz9U}YmBnF|<f<;l}xuSCcs7=zQlRJ>n4;aCs1B06eoWRWQgSw8#B{Gfg>;Y(CPQtkZ"
        "zpI^*n=OhvH3J{a0fEuq-i^OM<ou9>KXvy^+b42#5BYy!)T(eF1J5&V?z|0!nGCDx=E?xN{-7)vhjrW?c(NfuaqAhVbA*%1+AvUPN1NO(9Tf0`"
        "!g;7`JpsDGKNvu@U3s1E8Hho@9hbHF2t;huq5^bq)4=1#uDNCGt<f+B%bikrBaeo*uD9AXy@%FftK3$*&84-0u{W?GOxt+Wdtj0eE0EdKmGv4x"
        "<FTP~o)BGz;3={;&5hch8#Y1L8rGQGYF2@|UGQLm&nlx?<a=n^8EYLd)n?yTL;hYB>NQg330Dh!v;%Wx%<qY=D$^^7Ag1?5Y_YE<y8|#(iRQY!"
        "RcAX@g>u_u5Y>+=8`d-$995O*n%|X<F3iBf%_-b9xn5Snbj)urT(`vh!NCps)J$`W2n$krUE=OrvZq#$sydT#(KE?*>(^tFodl<K&?YUFOg3~M"
        "!|Lb|oK{tk>p(g(ePF!IO=J*7z76&E?9V8mnd9hXkR10KJREa-bsT_pg(SloOtI3dB2#GU2QE?htpuo2sgC_-pr=yzC|}xU^r0J$`4BttbAG9j"
        "bpLVtx{IUzul?=+&p%`x+>=|>_$vJ)6iee=TK9r6ggW?tEG^7HUFinX!)-LIMhA@)P9Qg>w0@G){$uhBv`(S^zbP*`tntAsYus9WFspL|=yxwv"
        "Q*UM)1Eat|wO3_?+$KxR=*54%=z?6M(T&>aSYPaMeG$tZASnH7uU%W@O3()bi_pR)z|NE0kfUIy*l1A&+P@@<X>gPZ&vLNLdY<Y?A53zZEF4U}"
        "hK)B~TuEb^^$Gg}i|88dE{HlYG@2Y@mb;k!By-}wA|30CT@B6N@DI=`3f~?&vC+ug%3B5VxF&ARI%f<2CUE<9N?xhzq1!SkJZD&GbW^yvu4@-5"
        "_Wm-J^a!R)Krc^VE+lP%&5(CsMutx#Vk>72hPKsjMPA#wN)Wnc3rd0cAP@rFP;DDibm!;`jzGSHQR!czR&GRpt?QbZ*N1{_>>^4Y4Q8y%_ySZb"
        "lg<zs*R_^zWvVUpi`5D%u8EDQA~+4wS4JDoI+Zu?&TNe+A^#Ol3%TVBhUz_Bx8(uI2#D(RT25j*=Bul3I1;F0Cal9ZWC1}VIUCXrb=^v1<Bb?7"
        "9Hp`H6|x%QIyUX}9Y((Yiqa7~;GDWh*Yb>EuZ@0rC9-3i53G+=frbMngQ8;(S>2iKMSKWsREZQ2Z#oy?=5^7yjuL~%i3r&*6PV#-fHIjq8bZhX"
        "rz=U!%@a_RjM?T%LjPI=9Nt03yw~gw3sV4l+5B8AP}dTkt_152_3dqF)V4}Pl&_+E6)Sv2tXPX_0T@ek4`zSEs$S|$t+Ar>$COI&*Kn`hy7bqI"
        "L1KYv9kJKQ@613lKEMdmR9zK#JOe5uGIS&qxB(#`kr4=5wSiNpMh3G)0cNm-g=RCg9la>TlFQf{TFT75ZRsqPKaqE~pKg&?=ES^Dx_Ja>Wgs~Y"
        "6PyI!k|TMhW%wPMtfUj5TMai!$g~CGm4)*3{=4^WDCJZ!(b$~kMZCdaYW#M>AJQ(3!@5jF{+r`qB5%W`fKA6H%-*#{mh9LaJhHQ@z=Zk}+x^~u"
        "U?;!T1o`P1bW-^&_t~ow288vm=xTk#JJIW`#cT_{8=%HvO*N!MxZdE5%5r3m#WL-u<Nh;u?3Ih|nkA=F7Dr`{jV^{OPk*{bW?5+MSN+Pltwd30"
        "a1EWv+8ay(lsoer%svZ&rTd@{{7`QOmc_4Zz9^k_f;vVEli+<@j~yH59{#*yLtCm;J%M@6)kxbE?+T_2B{IS?h%=OTjS#PG&)Dx4Cw?Tuq4p7d"
        "^vfzHT1|YG4sJU*9t+I}u1x*tPYoGeF_lnOQn^qOJrXrE)lv?g6*?7;JUDoY-{vWvJ_1`dF<#Kz#JH}Adz~9$u1jP6W-(EVG+?$#vAvSvNda=4"
        "YW7F-t-u~;-oeSP{d$fGLi4lnrQkY03APkC6@oCB_D;<YjVw>zc!6O@l*5lgMw3US^MX>}nA67C7JkO&FZvn!D{ShYC?UlSbd9=nYi|d5%}Iw="
        "^@bN*3}qb=6+!EwN8c7!Dl<&)Z}5h-9D|nx+M;_apxN~5OCz9~POI)=yra|w^Uh)X!vi@ydSz^E?_roNOf9O$mS4%tvxmcAI{KSy))AVV8{f)3"
        "Lz=fSvg5)=S`IiRtnD_g&b6Ca!&mSQVI7F7=~7lB${$i_fF^YhOukbczN!5dX~F$$NW_@^lGb$`v}rR|*R2|PJgy$@xi%Qt4qRQ<rr5XC4DFSd"
        "b*aD*x-}L0XJ>fFD$Q?ckkdQTa$6h7<7+k#ZKi6BNbmT{VU<pTLE(D20DD94OQT_+QbLaFZuD@SIC$y_jv<;tg%sB*tnQ7Trl~PrASkQx1~(Ew"
        "%?h$BJV*WgtjX&Z?Hd?aJ&;9q9z4S3vTt2-^|9LcUD(?W^cLUzX@%YH2G@iJeutJ(aE+bqvo3_x&dYJN?_RG$z9u0lS9>US(Ui>?erM^Oxm?7y"
        "Nv#?_Xje%~=#l^-uBcmI#t3mZ@wVSDX<T!=t^&#FSYv-?L!pObStrfLp11WNU}i<~XjtRdqKr0Mg<)W*9$lf?<9iXoBz}Tdue^=eSg&g>GYq@f"
        "X4Ufw9apwYbbnedFnfO@l$-Wd0K8J`f&Nfrkm1_R`&Be5#)keypeJ+0TjJc?d){tVsGeq{*BWA<-gxp=PLEvjTP(%~;DmzkJ6?-dMk<Au6%G=o"
        "{EYjy5dBJJ7B5`mSbOW*aT;xfE5uZ+;4n!Kc_q{N`|u{$-)jopN+mRN)DbE?zE!XB+w#X)+luv4qk1qGkN)4qqyK{r{ng$o|I!<tyw@`P$L$}q"
        "=dbOn@n62jSb86<>oq;s_}1P%uDb)fy`0T%-E_0te)8^q`-J}f)v_V_@%)dMw{L@UC2wD}8^+^7Uc?zo@xin{ZTV_*Z)!KpyKA1@a99tr{JcF_"
        "zDy&GL-fJbK%;Irx=Uv7-WjOtI9OIo&|$v~Gz{<E<92s_?e13tjpLVJCme^-yY~h{DwXxIc0L%^TSeVUUL9-j?wwS9<sjT}^}%{nlb6QE+MYJ<"
        "u0&bhD#;j?R^Fb5n!MCJ`e|V&Ve~;sI3^$5NJ!j`qm>PDBRFprk9I*w+gk+%Bh&6UTJVt1&*7y#`zO2tc>bc3yPfwwFsujeJ^-|~G9`Y;BSkY>"
        "|FRRHo4*?8*V)?p=;<H6A=&L@VL|&43xjjNv-D*jDY9%Z)acrC>$g3USL6Hk$XBdn9tMRm*sMc$w1tkku-F<ye{tB$%(ngzE)E<2TajU(S<#1K"
        "I@{6oEmEs2?U8%$l=YrsZG3cRn^=7mHG|b0c461)aQ2879ALFypIE-u@)>M|8ou|px`re*>@D5%EUIQ#eDr1M<o$*Q!3Q>`9!;29F;=<TepNpP"
        "XYEhkzm*EWlsoSZ->0u|{y!+Q(|^<dL0+7WYP|@&S;9|YDziT|v}wW>3noNU<E*2L-ilksPD5fh&c15WkgeAl%UtFu<S9?%?BD8FqLpXPyz3YD"
        ")H;AzF1?Pv<Vl}3Em~>OJ$z>8PraF?_xcwu(5m{vv$|P(Bo&hMOTXyJdTHme__JD`!aq}}Q%!eKT0@wmO-*x$%t9GlTajd{)<_cQ)v<&O`qUHS"
        "%v1R6=Ga*_y&S=BRFy4|zZ)dYJde7|GWCmybFKMKi~cL8d0N;bz0wr!NkzX-%iQr?Y*9+HfZoHIkr~<U(<nV=U9W2smXtkpk{T9gR&1_!4i;Nx"
        ";#$2Xfeo=wu(Uo?{R{g9TXONysy*CKa?SF?+&%H5ETs1mIz4xmga!GYPppwAWL~DJ-qWLbkUPtcx`Xr;w3ar~G3a(OkV<nwBgwo>j+S9T+R>hs"
        "m2`fUyoH$Qn&jBQ5(eAc)+@!=$^%(<u$-MFEVG{4tSU*Tdz#C$#o;o~k04vg%A@z_RRUtK$nVqaNYisGUc$DzQvW=kciCG1Rh?97QJtqp#R^NB"
        "6ca>3vix--T9jdUVRqz9wqa-MN%Kc|&X(sXNh){NZ+W-q%tw7J&w|IRVgPL%flW^7H!O}!S%%nXcAm74Xu)EVND>g&(qFRSIsMl2_&rK<Nv0^9"
        "We2_bC`;;p6tGOPGWOs+=ZkX3S}5`pVN38=2Oq!nWdE+-zj#k|KI)xpuChiQb)d+0(&+gJd|LOXqP;%qT=<PuAF>?L;|TG6#Q#cDq8$6ndsx0Y"
        "Pjtp2$ki{gdsNA->LD5BXY{i!$^%u9gjSZPARQG)wv{dP6h$Py7|>Di#y`PTOYu;M5PW){_?_9WsME6)*REg-+9`fyfgvc86&t!*u`(>w4eqQO"
        "D7y`0=;Y{|9^o#VFH>@E6T`$ST9XZUkSJ6P=q|QHkm+=9$2|3?xN4ElbGyIgCod{Gy6SeWy1I*wO6F%l-??Blc|h8;Uoy|=k|%04{;K4ls-C=4"
        "l_Qe8w7f3Jy+&zqUdwiCO_uYKmbzWY6Ye=VbCKKL(6xoyTc@Z0Aza4U5=t}t?>r*jbYIuZrmr+X3p`sC$+EZZM;sunKvX5CtZ)0Bh*syFEI{<?"
        "ch{cctksi<F+HU|XKX@_$R-6D1)3-7g<g(RUs84BDTO+(3Z}ad)s9;%pg6Q;x+YUmRhtWbRz3y1MkExpn2|)(xBX779(51dR`paSQRSp|4bCaa"
        "B11f=>XL_=nHI}Glkwy$TFau6SD7mf6gje`@LQo?=_!f}Dx`fXJ5bMU6MK17)v{&ybdE~LO8h9gWnt^y`6<#mDgMYJe80wtDg_l|rk?1TibHu$"
        "|1q6jYgXsstce&4^uUEX)1B#i{i4*GT}3CNU9q!}1+odzsXFw0x(?6QtyNmtoeqm_$;V{dasN1@HFa-swo>P~lI)RxD^|kevz{q*ET5wVogxxH"
        "_<>5P$RSRZake`#S#)Q5hktiuF7^{1nCS~xiR>f?C%VGS9x_3(t*4=XnCO=J?W!oOG7&l0m`?4=PHf25)Um-e`Jw*Lc9(urXffrendl@`t-FdV"
        "IDsr~JxG;ja-{+rRMr1PlqzHCd35PwyUkoL>9J&>3fWJgmFhc}>eINWIPZ#4$K=|A<aAijf$W5r(Kjmtv9>&~=#=I0QRn78fn=!HO9GoIR?$lq"
        "!xD;8X=>b5{9DzR3ap4yUQ+czec4Tg7*iA{Y(}K0W68VT)7fHNTj>jE>s(f4lNv3@r73rQmS(M1fn1>pEcGGc8NZS5Sk-a(^cfv{jZCD4`mbvn"
        "HId)dbsI^AWD3aep0HaAu4c{~EJ1Wt5FXx~Kp;9-cA*P6>KnqWPcC+L%kMMQN&P|EkEL}zDv7I;w0jD-NXLoHcUD?z+o1zb-6!HuZl|AiRO31k"
        "@x@q$+C*f7E+%@RY{c{QU@BG9Wiq0sR)Zd?1FG4oims^Oy-b%OuU(S|;#~g0syvgLV5y3uY<Vm^fr<nI0-4~g#m{{{$&iP0#68RLicg7;>e%9m"
        ")mb60BYAOFs)rM$LZ@Ujabav~JT1ejYlDO)#}a5qF+@cli~C>&4^769$$9qxY54EacXuzwhQ@4p0<pKF?#!Kg?u<Xt#@$@cL3$&9W$);&fraer"
        "h6w{tp53(*e%BM|zf;2)$?;i0Wh3Y%xMR-^$vhVNBZ&b9rRNHBQZr|w9Q4U~A$i(L_IL#Y<MYXPQqP^JJf3lk_EVd@6z6wY3)y6I<S#^2c86VO"
        "79lTVOgsw?qIX$;S8n5<oZOF;d1Rb3f+jBsxI=Po8+$9u_-zC-7uS`-oI>s^0_ZZJ2>HhKm`R9!>R)xXEkIdxOwVq{6(c<)w0_NX$ge2VRi3;o"
        "70;)xQ`6$?8mlO+t}r}B^`N>UD%ymR@Jh2^MN@Dizv(~Z;L~?gDmt%p_t|(=sLLJ7$ndd%0CUs2Fum9U%6H>E$<GYvd|Zr_rlzHJEX092)XW5D"
        "Y)pBr#(|}w1)fBga2BA^R6Of2f#Nk+o>uE7v~jg4bOx#rs2FM5goLfh>^6DR-Sppi=&8&;*^?@HH9I4W@}wQI(~DDR6Ozsjtrl@#d}>S!QlScK"
        "@?|0h?dXn$ZUvU3uCiybZ9wu&Gp#DOdcxJ*O)t+Ajns#k&I_h8t~P>d^I&!_n>?G3t{(I{x`Jf}rK@kc@&wO%j#J_-7?%i>gI?B&C{OO`7~4IJ"
        "-luGn)F58w@X|HAHfuhZhQKRS2CxPFKQVjSkM1LrpUWhh+Vr8b8^&@LxCcCqA$cx1&6C1HE4zC>ZBrP2;cu$6icNol$-C_CNhijWuB&h$m0qMf"
        "IL01}(E^jHY(+g9JNw=f>TJ7_={(n5hcw_{dJjnL>7LrAVeQxX#nUvtGcxx)IC}cX4Lwee*2QP;O=oe%(6g|1a*xQ#5o@l1iJqu-wszFXHqlT;"
        "m8lDUfz42tn5|LuwB<q6a)5t2EJjUQs0Irtoz8+sRBxZwiBHc*OLB)b8f7-*OivtOzsdM{arIb=(coaj$SfSqPkCnJ{>lA<xC(<kl^s9Hag{J&"
        "AoqowjU0lj9G0O{8^?03`#GJ<F;I<fI!A(ko2O!mDQGbpgMsH;1T<*}x(tksxfaifsvoU}qYKgNiGXRx=-(V&_gH(i^QL2Kp7(UBp2O4v56Atn"
        "DrYhcc`l|pwT|P6VlPoa-w~2|HUvYxGhbyZ(L2Ey&WpwK>2hzA0Uj#E`RF{FizS~dd1;fhdsF4;w6wX1dUZEWQ=WG8K~HdVW8Ihvnc_LueY~~_"
        ")$_08XR5}usH~2IrsHfGitocG9e#nM04W&{7<-@*Sx6r-6EiQ3uRvzlLfgUEI~nWi*+w$v{b0-{PY!T2REx%yfn~9Fc9wbSoaqU$g67;x!)ai9"
        "^Gg6F$pYSMd?2&!i{Sy+85Y6M*#1-FE<6iS%LmUpaGpeJ>!YPHDlM<!KqR9pf3Tlsq`Z4FXS!j6U~+8yLvnXx&L;*Ow~M(25DRFk^OVYrZ!U@&"
        "$$U*ecsk|?BBtiL&KBS#Du(JC6Yfmpk48OoKl}^cu0BHUw65B;A@`{!Sa9$J(s<oe8_y=Jl~x8)vVjcKVtpqg&r1C<J_mWxgJ-(IVBTz<nms>?"
        "k?NSiJvo9a>7=PK-eBF?ldP{=7V`?lj0@Q}H3reSt1bX42ir(W^Ji2`GR;V^@xH0`6Z8zskY)y^p)n?{CpNyfL+k2^WLjD9R(qnoK_5}gPmNW>"
        "pUm(5(t0?vZ8z5ywGh>wrVD%nIn#2W;Wm1p*@M)qZ|=HtRCi`MYKv$;ok%HQgT|WE&zX8!_44#&#?Lj;lZGdnWw5OWvv0;co>_8x!a{7AGnnxy"
        "9FZq_I8Neh#_~-TBxs1dv0f|YCwgaQ1mxfj*;D$8x|^)7a)av`9d~H_rJmvnWA3-DO2paN*bEC*i>xu9S&VhfU@!}`+@hz0%Z)CKff_%I{>F{Q"
        "hujC$0S@%)Lm+1GtdZ?JdalDlZ7rsBM&?Fq#%~>yAajlJ7+jxbB)n_vlw29qVVDY;2w>-okpfjQn}1LQ2X`fK3rIkf(LJ%4H(1=e7x!-G4m_EA"
        "H<?w<z=LvKYmk8YVCLTp5^?JuSK2y>tFe)nQ2OldQ|L$THLy=zldYOf1h+hDLu@XK9ry~1f`6)~^mZ-P*sL8Z36q(msj*Ph^T{*Cw7A;Sb0%Z>"
        "WFB6=`}*Ji2aYBE1^",
    "azul/misto/P":
        "c-n<oO>Zo>5&SF03J4Hj0+US+Ki(lgbdDa7(+gr74_xldDF-8nPl5k?s*1B(?yi*RX;ve0hTUCVUEQ+(bNbimi;v5xpS}dQoc?|Ka{2*Z-+%ti"
        "))IdH?NY*q&plMFWPPTWw`s@CJAb}yI5*vIV|)6H-+#D$eZOwJzhJNYx-Ix^x^Lrz>9oMldeQxCcb_dzC-^CVcDuLB>`>i5jwYO^lZMUxZFbhy"
        "%j?_Qo&V0?-{bW330BjS)@MHlVtRK%!==B;1%GuJ_uFmdF6=TurNiTg>7}mEdiCmxE%AIna$cEm^L6smzk6BUro+;GGO@l+D>eu8WITPFFgZ@$"
        "uQAT=eUzdD?(+=mXPMcrWd1Bl9@Iy8<?{05M7!q%7p?cNuU}`=e?tmh2Kx0gFTQ_#Zm^GE@M*lzewc~*<4nlEj6!&~d!xWix0#Y7Yun3ApRZpZ"
        "{r2lrVR<5Ay7J|ni0KK*nKk+LJb}A~@rT*i>l1LZ&wl1ixDovL^!I6fz&5;GAH6M2FI+w*nwvFkV9~GioYQtsXn*<s_j|IwYuNea^<L>d3@$x|"
        "vQD4*iN)b&VHO0}pPtDdpWx4r**kL8@44`ix3h}*xv98c=aAkeMH-0M%Tt&(1#*6(&-@u~qISR%o`6bENt$Vxu2%RtD^UB#<jbtD`+cDAHEj2K"
        "e9ye2ojnt2o!;_K4BjRmw~v9pYnuJqINm9G{^O8o_xn_<M+14Cktq{=+t;~EKS}4apY<t+&$&APFD-ZFQCa8A+gx=0v9Gu^^}|E<{`&1P>v!k1"
        "XN<q;q4vo*v_4H8+r9M6uHHKS+sosS<<|R&;Oh9?Ixz*j&MEx%^UwD=xMBV6+uPSE?oX7^>}hwM(RzD*8g@P@c~>7tlX=(LX*unuFF(2E`p+-6"
        "ge5L%DT~LiwqO+XY4K$-x0o#!7h4xgi~I1O<;C!5U4mai(D%x3oDy(iU82M35hk#ZmYA1Vm(?$8Sl0M(*19fhTGqU*bxD3nIxfLCoS1bk7BgJs"
        "!q_ZJs!MiDwk5|UCpweMbY`wg@k_C#gr&r#AkLzf<5Io8ZAp$^u4SoVsgApG)jdA*QY(P*xB{;A2Al&(j-X-RW8Y)nBXFN_Va<pp)(wXFD_{kX"
        "@ZS?N$H0PaJi_t;z{9X7bXev=@X1FnV+gn~GraH+u=FwMCmuo&iH{Zn!Ml~0KQ25DTs?sGh|qIC;h4lMCk9800MTbW4HywW9s!s>3uvD+ai^c<"
        "IJfY^xdpogz5-Ft5aEaiY`*eD-jhS1h~w)47kK0tGS};3K+Qn7imU-V17!?x!*ozY=DC6Mks<@41~d(58Yu}v8i@yIjo2YkhDeN%2CxoWk>tgr"
        "K+5zxj-dN=2e26UmuYeYh69NWUI$EuTQI~xK}%#mmVuE0Bg<IJSj&e+-s6DV1!nUHxya%us-+@IgV<JwF-8l(41igU<JI{nnW%SHAebMl1%Mj>"
        "ZUDF*MTP<hjunY5VoXkZ6$o4ifI6@`fo_0j0htY~^T&gMa)6%!Yz-i8uxT%_N+2A-D8L|%hQP85fgoci5<t(2tdti%NCiMH0&)=|c?V}i&w3d6"
        "AY#xqtgL<9rz2Ao0u~Qd0Er0@fuI6JJ;5qIP1?oZ<5(t%U=)7wQ1CY(OIM?z@JixXK)NC;ARu9Zz=3=L`3WF(08;~qhEjx0@1>Z5`cR}Gta>NE"
        "c*h#Ws^Q|#a9q$p@*jRgxE84mfdT}(d>#d`@|IWqWjURp)_?NLhu^4`h2pbNdRVEn%OVNOXRmzr&4`UBAW?)=g3HL^#zNUKY9g`+Kf!Kf`2QY>"
        "Fc4QF<~Y*pJSdKCBV8W`{dfRM4Yq^@v`4l+JdjnP4h140WhgFShm|Vd$7yj9owY2wlOT=~Q<*KwHl9O59?teoetEV)_CRKjU647pVb*94SxzDV"
        "OSl{&&!5NxG0gn-0MV-~umcG1P^s#%j_!NFKvJVAju`UDLL4oPYHP<8k1MNOq^{5=PpYw_kdDCC<DFYbK-1?{1wd?y0?c(d%u^W#dZI6B{A7=y"
        "I#uc^ey>To>dA0Qlp_-SnPim;<tKw#lR{Q0j9^B`pn8Mx8YgUY1(rIyAT@=}1)a~Rw*buor5ewIc!p+Y0Lfxj*&BuRoqM)&B`M1Xhis*O<4~*_"
        "sAq{Hjzbemj_OIF!x|@rTn?SVv*mhWzfg@=_5CnWQ6(>WscRciLe*L2h2z+Pbd@3A_1Z70eh=<;f4u?_4UT$)09=uX-%3*R0Y$sWcA<)M24X*^"
        "WHPU#7mc4+-M&d_uyQY_8qzp9DZIc))@ufdbCqnyceRWhlyF|m>L39R2daDU4>Ap3*Y&+=$p_Rwg^gN55ddAOvq;7@JnmPu{gAy%hs4Pga1MNF"
        "$SUOlPcr&qhhFnOPWqjPx6(p(1N7Cv`7LRPIoOG%GJ0Vhy5m*QrgvE+)Hp}>dP(&#%X<hP<RLnW;pi)e<ns+`FQpM`5&c0I==QJB?VngVr|~D{"
        "X-Iwwzbrp-C>qQ8qzGb)TJ~JN{qb<ZhKQt18}HP_W!A|!DjY{$xJ)TXTt>m2=D!)RnK^xDZPt0yjGG*#<b=69Cmc69PdRP+!<wBAa;;jnC&vj~"
        "F>QuNYaHBSk^2yV_XA^Ldy$8B?|wf?HexB-ymx=)oA9v8!*J(*a3>8ev3hM@-47?#W~}ls*yB5qLrWDN;m&>6xrvNb!HgOm2WmM}sJM(id3rgG"
        "K|BeenD0(O-dALMb+RAtqIHRz93o{u)<@@75OQ_0zg~$H2STfp{q-6ru;JXgIsv!ZZJBf9>cp%y+}Nn6y^vhvo#6t*)W7V1A-&r_@xLiD^tATm"
        "lB+!yq^F_GQ!W_2LD9IafC($TG{1TLhCwwI%r<_D8=h$?p$hSyc3bG7=MB49(K%bT)X$NptqtdI)p@*^9L{mMxQ;)n3ZGvaUWq;N(GuxT!_QnA"
        "-l*;jUs7r%_0(Ij#&<)H5N-MCXm^}Ee4w|uhkx)8HekhQD|Fey2<JNB>-bE`5rOJj*%TKdhV9GN>>PLcndr+oVuA6xnriQfKBT_3wN*r%w{rxN"
        "r4^ji@#T8j6Y;E_Z)M|sGkMFm5Lt37*5$dPu8A1Njkp0}qPo@Iw#%j{67M%;174-J;r!0^Y^}hzDBRk`E@f*(i9YteC!m+QBYNk^JXVK?Vf#|f"
        "tvcFDeTxnF>)yfl)J)lt-CX1wu%@5#mOL>=dXATk_#l=JKkN+q``#TtFXgiB`zpM8!U{5$i<r=eSKjFNx#2&M6Y(x94)Y8$T^)HttRkYhz!vNR"
        "BjjXDj2ao=A`piU<Op#~WT_k84*yG}w+%(G#;#0tW`9dgxhVRC|HQB+WDh<ip0IJ39O%F!rP2^l+4~vqBf5_JJr{7*DN?{pmcj~-BnK+9?{+*#"
        "PF##{&=a0iz!udA`5@NuZCQk$pje?lU`XVO?i26z7I?bvAc*#Jp@qwa^T9P#TOYO7Sa**3Z>2k7MYa$x`j4EE6-X@nVm+2dZh)n%DPxXW*%ST~"
        "*sl6DalR8z)-g|F)kIT`v(o7|V#zoOv5zd+p5PhKgr6IILq(^xoe?2fs#pr^04qi-j1sx%s;Ni?K<s$BJF*0los>Zs+R0Gl5!EbhAP<p^M!kWb"
        "u)a3D(^x4Z6Gs)`EikP$WVuA56s0e$TvdHz27x*KA3no7R?i09E>OwDb?ir=4lIGK7yJ2krG_{vT){iU0gS>YxrQ7&>K-b)(>5v*ws2pl0VR?r"
        "U2z{cJ1HJh6q#o*jmR7GM-2emf&Ne|jAcNItYY1=?il;-c%n2x`2-WXbQ{Q1Q^=UDsm4u;O5_vk9r{CmJMl*?wl3A_ompr`E6`QcONW|V%o;gN"
        "CE@w>1Xv+cxlq}p0oapv#<9-W_9Q$vDg&|yb{=Yxs9t-LZtV<+HBJV=e|Sf)$UjAw_Ms|N&W-1yx}v%X7|Uz|b5=AEz=PmnGqEd?X<$(rywDk4"
        "b{)OiJL~IWw2MCsq1~`=ZBqx?SW)0oXD?74buWci_mryC(NmCTW>fe0V18C*qcgXi{Gm2LF`Bv}wHR24S4sFF;-*R@h8O5lv#kxKZ=3K$4yhz-"
        ")H549S~SK-HG(n`gI>iL{O5l5Yn*d2<sA@9GwCzxk<o>&{s?ZiqV5CrVSOca*wEFr6Z3v<to@+q{3cJ>GdA`m;>Hdj#?pUB|JB#j>5?ONk%6Yl"
        "#amk=o~&@9ukKLD|4TtA=s3_N=mRwz<-p{aI^(#f{v%3e4C-Ty2Nrp+tY5YRF?JeO68Q}L!M9EQL;8`8dLUIWwglW4HV0}0bED3NY_oeptvC9n"
        "?6cOuMD{+ORe%iJ%IJ?&0o2K;+`$(|4A{AVRU^9soaFOhH0y@<R2!<DqaD-{I-S0T^+YDIAF{fo*wO;bAVh2<CZnxE{xrv^J8znZ*qcmq)R?T$"
        "OQ}*_|MtZG$lir{qiDu(nlW}&W7n+J)hmlCXD2K2MzlFMu`gdZ0~O5%>JIA2>g8$75~v7u&#q~K+Sx}JMX%8urhX?SWG7-TQ_mvp5>aATQY9AY"
        "B+vj#N!n$qaduC3`^3zkvNkEU^o&yl^b?GuC)DGrNr(K9@^9=2P>e!kG=CQMgeE<qnsCnH1akD!L=-DEg!J!J6>{oK<xv+%?CzMLi80?I4&(<a"
        "l!|J!!YomB+2?tGDNX%|wZ#>B!8t?|X&JqcHIJUhUXKhN69sxtm!3xA>U2J4DRxO&Y3#gLrED8L@0x0}*u#mtq5|316dhNH8e)-(ZbQwOLr%*&"
        "t*|c9d5s=XJ-4XYwKeq+Dw1cUR0d6>s%TCcW9AV9i%z5pQvX?XoC{R5?JO-&B^K4)wy6V1osuSV)z488ZB*~+_x}RAbEE1",
    "azul/misto/M":
        "c-qyPU616rd4>PVq8spqp}-PJQRKn_?7H?i*dV|F-nBO>mFmLC#oCCG0Ez#5&U2{hma3|E$A)h*-SsgPMZO>BJ@27r{^#Y-FJFhgds$w-PN{qO"
        "&zG-XzB>H*{=2_~u_V8be$Tu2>EV5Rcu(Jd_3@wm^4r3v)9ZJCxs<r-{TlnW(#aqF?mhZ_@O#+35AQekVYg8I{>LoHySw^7yncS2Pwykcy8C{;"
        "x%M_Py&j{p-@ZBbHgbKKGw&AKnI3oJarnUMdfhG5qSyaox8CJ+I(>d^Gf)5edOCe``gD4}cYi(ZeRT17^*)e)-Cdmaaomlcf4#SBH!1DXIQ;4T"
        "LfCKL+w#+Umg}-xFO-Kkd%c=>d6_=&`{OwO;y%PfTj~1q8~)xdG@H)Px7%*pIUVvIm%h5(-rw$uyYcCm=Y8;wNvn0Av~P|Pd5XF4W6=qlW50Qi"
        "${(L6yXByk(=p9jx<0o(EVrxN)_gsk_P3W$r_cI1J*=`N_lFN`F3-OY%NC&TTJ6klE<I1oX5i&L4J7zjZguth0nev*zshy*P=Bb_?+=A|`sTO3"
        "VSWf-dZ@(@&^x3DGN=!bXj!U_^XB&e9JdY+?hg4_*IfOV*H6vY`QT-KFyoHyxcA`vH-EYZf1Gv{zwbKnXyluDjj`5;k>%d^V_|Oo|MI>-<N21|"
        "eI+~#Mm#t2UtUkge)O#HwqkpTO6(t;+b4f`zIB-IYvR4_?%Cy;C0l^oF4uc!_qz<kL-z7}4|=m@-yn8H*Dv=$E&Xxi9qvDS-FMvAou<h5{JxQ9"
        "zR&2se*5VI_UrGVe9$kKdw0vOL)AT5Uw0uqKaf<rw?5&R;i1OkMi&45`JuDS55}hZIa|Aq&oK0HRo3gSXFb;Gey?=YXm^;)x6*qH$#UZpzW@1m"
        "Eldw_=yxy;)4mvf`G<QL?|HoMKRwv6r@r-}0@n{XxPPwj!XpHh=QFpx;yteWct59>;|g~p<AX%JJaBUUukZJf{Nwizl{NqI^?&#H+>vYy&l<~n"
        "mA)Po{GEft?!7<0-!bN8XZ-L1{Q93i;B0yDf4P;_GeO+v2Ld`?{(xfk$xolY-Q%d9j?(M>!jW)q>8{Jq%6-q-z%o6Y0QLu#@Bq(NKuZ(q_hjEx"
        ">`{+x#kM@Ra)|e_>Bq1B^jtI!2eq<(dZ7CCSNoyQpI<+{9y5GraoADCQ%~;_zn0g}&kqLS{Gg!EN20%zHuDc}QfArn%mD$*2jk-hN0{{bfjS>{"
        "P^iCt{j}=>*Vj!8?3>s4kq&I}|McnKJ~$tJz=Cm)gv$@pZ*IO{zIyJ;fn(BrY+E0w<+q<6MDL}6@O0>`-|c$h`rBXWboRUV%-8bl-21NE{`r@C"
        "9K3ECa;K-)<7sn`|3fETc43asGrI*i>?$yQ+50n{c}QK|G2U=Y_)(|Sn>c)^`onptpB{>5(5d(J{)jQe`|yCluReHOk?xz#lPb&)aGmZWvM;qb"
        "|Ma=Czkb@EgC2U-PI7H<+3MsMr_;YbJI>#c?C`9@ekzr5FX+PeFWt-a<?C<z?#F(HE_AU=dW~J~rml3g8#Fw0{onO7gl>r4kh)>)hN&BB7qkU?"
        "gw%!H>0w-$y4ZJ7W7;-%QGYF6tbfxsNxwsvLZ_#C+9TyIMgNvAj5t)gap*?-Hg=<ab2pYQ_t=nQms6L=FWM<<{?z4SZ&Eh}_G?>Ci7n-vzD(mb"
        "KG`5mmMQw3G_7={?@H)O>`Lm&PwiWBSCj}X)pu1+b~Sc&>}u|6A*^xea((};{vCS7z8~~b^n2OR%b-5v?$FEfUQ?9Rf#k@IA4wpI8+2F8-Y__l"
        "gS;G+!GZOH%uogu<3YCgHFZ_fqZU_EhdBBr<5*0o9h9s=*_!x>%_0SGP=E%OVFxAasXe3SkKjp5DT_pQB<MqKCMcVOa=Go7@ihPfKKxgPwYOh<"
        "$B0Qck+MnGl^@noj%<^%G$=;{IpE_NFo()Z>r~*7Y>x7S8_Go>7xq0wZyB&ii3v(dknf>qOt-08!VufvnLaQ!wHKA5bpv%n)MZ-;nx}9F1v)6u"
        "AwFU$sHB2wDyXP}$|T5bO~WkJ3dRsVHs>>GA~oZ>(ZULLP@uy|Tr}4OBO@}!3z{@<qJ%Z37zV{KD29Q#MfWRsK~W23dSYBCx?AxKid<0S0+CbL"
        "<T>l;R{+OQy`r!j37bL~6}H&J8X6afqe2#42pUtMqbMdakJ5)-6sD*!MK}hMAtVBAgl8fl)b(`Fa9*8Y37|10^Of#Z*rTEpfodjN`nw_(;TFL%"
        "j{Lo}J-xSHidYmZBd}D|Vs0t5-EVU=Uy+Q8WP~$VS5b%)pVJe}Md36m&QU;(ighfeG2*4$L@crJ37b|YG1lRIyY2OcuG@>G-;Ftp;+$AXq}Hv_"
        "Gvua1QCgDHl7!}aMiv_?QAwnedS;3^dZ3r+Cvh?f2wzE{PXc-p$)rIO-6M`BB!PcWBoYOHNif;lHLan{q`>vkjn#o0Dh)tOM?Q}Xm#`wzBXqk!"
        "Fo<I9jex)sayTWk38_x>5fz8BBL`BNnkggo_#Q3B4kjy-NuWpqMN;(B$UWL)voGbrz)SfUxs;P(M{x`Te<y}oFY}@_^-&wC>8p%NBCw?5OD;Zk"
        ")K^UwHd1MEi%c!FLq5mmKrwTA-HNkX1^Qwy6=G7hlZr7ZE<5WgS>)TO%#Si+>?sfauBHl?VL@k75AYpqASUdKuc%5#IW;QhqjEm_@7e^;)oUDh"
        "RofftWF8gucx^#o3}O4OTUk{I9>cqRV`$_&MqYzCk&ffa#RS4aw;Dj6>?Vh)rQYZqqgzQUbxqcsiK(&*JlLQFWkNby7ike%!H(z(744{5V=8a#"
        "3+aul&hl;uO@RbQzB)Rt2rZ#%sEtx+NaM&*>usZ(_=sxpOM3`Qqp&mzN24%=yb*N9jJC0%v7wk7$(ko%SHs&V5RE_@^e{~~jrbvGj1%8WdkI1#"
        "RL*z_Ue1I^3I!#pQoUe=;MZ6kzX5jzqfsy#;dIQelokXc8Pzw-hViCcgr_XXWZ^0Gtx5;CR&^=mJgekkjVvC?kp3IFj}NcRs)ALfF1c5*%7)c$"
        "4taLl)7Ms0ys|Ip*3if>3sNvr%*}4X0T~jSjPer2WWgj0YB`R-?_SQ**#9(i|6hKQcEvIrwE7ns>7YT{Yv(%IK=_Z{I$4ZE`O{_qjg|dJ>vFy*"
        "(g`a-Jc;j6AK@RcdA6Pw_>q1s0Qq(xiMKDkFTqcnnfg_2h*?z;^p3xCbJYu!>wQ!&g18K+I1g*3n<@L>bfbJ3GTd;hZ>>uVs>bPW&(DB+D0vQQ"
        "sCvZ$sjU1DWZ#Dvl)Q=)nJlo^Ca8zl%5jL>NvJnmY#?Va5=+!L|0$baZqn47^6_%yg@y;Eh;^--Ee}ZvyA2|=<R5yPBC2;yL_bZroiuz>L(Xdv"
        "=&PjG?v;Ws4U)>8;8db9-MU3+A@OO%`}U1aP$o1xB_#~Q_L*!)7;=;SL>-mmqc9zW`kJgsLj-?c3~&?#-6$j<vK1Eqv>_&M(V)p80rfcsGjJHG"
        "F4!1N&mBOKxYCa_HVxZnGVzBArH*0`mViMK{0YNq-#)Z3x{<(*E-J7TZCUJFY$6hZwxZZY#V#slw3o=W0hiFzJR%5I1`#){-+Oa(grbDi2p)BR"
        "wgy6!d_e)|c2CYOgbCXs*s{Fi7zzFHsp>?!=>!z>PDs-iZaSVEhn=S9c!qtfDw=TsRs3I^Tr_+z2M<kl81;&M<m9AW(UIJEecGr`CH;?$#Y$Jx"
        "dbJ(E(YO7VRV$j*63g{is9Sw!0fjUT=z667<WtT4{;p2z`Qf1J_tz6DJRsPr54<ThN$`c8g`P2N$F<rRQ)}>$$WMt<J1d~)8CFR%>rTVp>-whq"
        "t+hCG012K}Rg^hO{maVM)BSKD_}ynUt4-87@|g!ole2;Un>J2@PAb8={uaNc<9QWNE%kQ5O4WGdRLVWt^QVXeY3)8Vstns%htm(W=9V;hq$KNP"
        "4s(cT9#)u7(DIYd8>!qdIXP!<)BTiW3_OO5X3;TxLB}GhrJcL+3zIlmk-XTPL)#A)3q#ZJX*1I&VT*`tZW)!V5yC`~Yi<e-@#yC}V~Xuq!udk*"
        "&<a0hRc!>r{(}V)v8VP48EdwBFz?>XYf%VIPxVf-cgv{pV0^}AdNz-9192h+_*p-e8>3(|a%SLTbekklJcgOx;*Z}t1nP<KcD5Oz5;VJPA4!hR"
        "fMab6uvvoH97&>=tDB42rG9HPuI~qV)hA2#+#}hM-_raFZ+?5`aWC1EKhfG#J9@igw!+IYJqN^}3&l^E`c038cCM2I5AC5<j=l8=C%oIkEZu%%"
        "eDW%p{)1%tw>$xQ**|Q5@iVrZ>+id7F<^f&zqI8-^u>CAF^_JtT$FJy?OFXx<JvKJczD>2_EOu$X}f39QmUa`1`i*Mh!YpVoGqMcyQg}X#QC0b"
        "+deRy0KJEYZ8$PKzReE%VNOkLc03p>tCFpnd@*hJtlXpYmUhp$4PRf}Eu|MU%%h)|)64d>l>kx6FZ+K1eBqxPYV@Ve%BnRoPXzPe;hU8M!_3Ye"
        "jyvP)wE4vIq&A!wmVLE)_-0?vFi30G<h?aPd11S$Z%a*wi<g$sskdiCdEbXekW+6T!f?OfM7s>WCv2Y7`eJZTeev)i-m$*89;V)ghnqjsHayty"
        "Fz$!7)L@fC-Ve*op=~_vhAU6so3S?^<l4kPX$&L7V>;L~zgWXg!5fd`yWf+%otkT7zW2dVcE!*xk5+}`;c^_-(@_uCqiYh&zo%^H|Iq*0&iYdq"
        "MI}tD)MKBQFo$`2SN-!n>StQ@#H*A!F3i;YQq-w)KTE_;>%2~73Uy&bt7&HKSz!wN%quI@Jgj;$KKpw=ti!5Ck>gU>T)XI8QIc(#ioX|)Yma{E"
        "m&n2k*K{=`-B|<}R+z(iUT1%w=W<T|UUYq~{ahy5b(TbEc9wM3c$saj#${l*1neoZ9y;lMEYxEY`B*c%kM>u-V2Lcyu}&}BHe-oxTPCf2o=d9B"
        "Wo2A3$a7g0zp2zk7N%>)&TGc<sW7tI64};|b5(Q|!y+d$^XGC2w#}ibi+5ifvDxb{i~O0|)$AC~?06~6VHM?~pVy_oUgx6syyQ!`_UE+ptM=4q"
        "*3hCI7j~RhY?mv&{;wl(3;Ld~i({falrLY^&vMrN7uh<>n>EdA)g4nIFD1z-A;H-<X69fF5O_JO)f6RXkU6?!f3?%4T(8)4T`u9W^8Gw-c}cdJ"
        "1@y`Lyyk_d5~n3A_3Jt(<KU`4i;zP6&yK177t*{et5%!VOTk;N>glbpInEw0c$c$oRdjSUx2VqTJ=o6X-E1!!l0l-n0qfu$)nUZy4zS=j2w&Q}"
        ")r)e!EHbWF7MiC$zB}XcgViSGcGR{)=1Ru(pmVXm0Us~LwboF#63Lp2XRnG&tK76wYsK|7g=Hb<dRI*GE4wOZqN+U&zu@Z5e6Q5Ik&j<t9<*ZB"
        "Jw?d92v_W~$YSAP#b5Al?^wAZE!(>VuZ4DbZ}f@>xN{|XtL@aPdbrzTJKpI@LSmmXFFn;KA5@##ML(?uMTmG^_^G|D+3JFI6lXpa2{OwJsU%e%"
        "bA;`lOvy*ZP6#Q+#$x+tkF4@Y2qPx2N^<mwiM-Yd%78dQ2$!9sJeY)2?XP*@1V*X0!HHL`P#;tr)$NR5{jU2J1?7Y9;-W?TqkG7v@Iy=%Ff-0@"
        "fa-Mt&(8iV9IHDou5sa_Cz`HtMzS#}ejvmN3w1vk6yp}E_yPu1)9lPlMJL0YtE)<u2kgjVW8!vBMzX4s$n)tDeVer3S*z=6aU5ic8Akn}I-ZlV"
        "2xi!^)p+h51LqX7p`y8WWKDT|mWMNuT*x74Vb#Vl*X$a}jvn88#awr?BP@ptH5)~A7&vz24xQf=6C$juGo0^;Ev}cI3Kcr2#@2CiBVj$VQ@t4j"
        "{;q$QcB~oENm2ijEDR;CE@I5t`O^2yp48yn_#|C>>O`^9OjW}o{J{T067>OEK@zsHGrYNdR}{V4OcrGELTAuw%Aazl`i1f69(;#ihz&UvVgm6N"
        "Mi#hFcc>qzB8ZLq&Sj0PFB^3~YsoSqBkwX@82%yqAWv8jw;OK@{JOMGx6<{fWYA@nuqv3$jbs5_K@Pq6fQ(aNibh_Hd8)zRm6b_xkZa;??YTDo"
        "Zjk|#%r|bu+geAQ3<+pNYq&G0@)%d$&9FZ+!P4mNpIeX1W)=GQOcc-ovVDb9t0PJEd46vWpUH2cZwggHexR;1+zwC5PQJ@FV&ZOo-4Kd3>M63n"
        "x@Q_E_@ms&;+4)rUo&e7Q*?Rr;erjyyH_SsbT&Ey{I5M$dLEX~!I3XyV^aiJ9>5y0U#t|)?)>1E9>v|Oc?i^@hQNp8scL3KxLQ#uLG=vx(n+Wv"
        ">#M~&z(pwRqw!ibxf19~@TW1eoV^QZb509Anl5X-v{)%+|3Ry)R%?acGMT4{HK2;>&h#i%5*)eJx0!O;n0A4=n<@fJRySZ$j#^K0XJ#h3b7mKI"
        "RgKT)C9zSfsEvzIQ$jDZ#ENJe?>hx5j+zt-3j8mdwL?>(@C|xb|NlTSSY1zNI@pXVslw`Ig;n7V)*_Bgrx=f`Yl}=-F^1Wd70_2g*aDY2{-9U$"
        "X5-2V!5u+WywIDfkyTNb!SQI{3w1)T5yv_XMm0<u=o-Qmy#}w%W;#+S^O0&3LwLmM=$t%mq@!N3!QL$>3_36KTVEln=w-ASOoEE6s(&j+_ii#x"
        "AEJw)2Guo;$O~GCyU;w=`6C!>>WfZmpM+uA!T1!6=j__2kE7D5HM7iQRSBoep($!>{<ZOcL(P&KlTsUK7<3d}o7|8ofA8H-Tg2%52~~j~)V{L3"
        "u&$9%=!PS#Qs@GxS5OB+R29j)Q|arr`@(qBVOKLPSpwUR0IC)Bd0kbdLY?+QzhxLkb!rx&!h%&wMl*si;zKV$M~U;bless`{vLHgb<>fJ0eLKZ"
        "S~bz%$)T|C(~%LrI_5rQz?UG_dYdi)8t9?)Vlf9jw`Mq{<-J-RUfj*3z!!Vb`V4-VC)Z>(h5A7Ct=X(GZ6`!@g7aI9dS5%6->vAZ>bF1EFt8(h"
        "h+3P>J!k81)hzu2+|W7KW*0x;ur5C5!awV|of(}epAG4lJy{1!RA6x*lZ~rSPb9DRsYmmC>haom*jQdVJ{!GF?HBIW|KO*(t>We|Ha(AGU!BLr"
        "U4(b7;f}C?Sm7>P%`QGgqCbQ6XE7g|Puz2hyT-yU99FD|7WZzSkx>}Yr%Du&)!huQ(RZ4Dlje3WwSMS1MT*(<Sh3G=2k&~ilA_NAF}nkmw4JL#"
        "g*7T?gnqIPqQ~_*t1o6JeK$i}3H0v%bYp8Se4X3}t%6WQ3o6Jb$-vrX9-r{gpTq)e(nmllH58Y2($#A1tkE*%ieK94X0<9VX0WD3b34sP_pvFo"
        "6Bvw&qJTlDEP20z6x4z{GUrA2z-$(z``pgcywj1<Sj<FUs@5GXpZcvE+nF9Nr4PU<S(OC8xql~j`PI({dUvtl{$&-dNKq-7s4u=s=Fri2+<H*$"
        "iR^anD`xxFAB!1&=9CWOqA=Sx{MuOBPiWe+k&UH&mrk5!f1f+(4Krs+SQJ(PLs-In*<8Ibq=|zStbWBC7oRZBepawCTQ-}`W~zeT%*{JL9h!>I"
        "cRuNWc_n-{lVtM-wZ_vVm|-<1m^&4>wViIVBgV{^zy2S~<5Ir",
    "azul/misto/G":
        "c-rNhU$5lGwcWppa0X5QqXUyw#j2v=#L9u+?i~T67Xh*CF`Las5adA#;v_(v@1FHr#qPsycAt?YIrrg?hNt`R@BX{?+PgUVKQI6N<+q_8UgnqI"
        "=5ToVA1}Xs`Rd`H&)@$w3^n>^^3UP>zn*Gb^z$4?@5%mIHb3*_%)4vT=g(jL_&=XFcgb&0?LvFfcdwg$%l4PkfBT_b^q=2$_T8)Zg`Jq~`|$bi"
        "lj-`ftv!yL=S{C4H!_8$#_;;}=F+WF-R9iW5C3L!qjY=4Rqnl!dw!0m&G~gBT>tq;D7RHb_p1N274gICjYc0{Klr4wxoj2fb-U}+%{?~1Oivs<"
        "ZN8s3cZ!?+{p0idC;Pvkz1=#Vx0e3RlVAFi<z1TU-|f8ort0hK&M?PU{%kL~SERY|;nABj|NJ;YV*gyp%~`{fD7^Xpt=(J4+bGqZ(}#=em)8%{"
        "=JoZ{O=QfE@7Ry8j}JuaJ?0BiT=$nRJG|L!96x_i>8F|6Tv;#h@Ro-6@@$i|n|EP*eDXauQ{9Ky8c6-E;k0MoMMO)+<6{)=kGreJW|Q50y6?aL"
        "=7|}HTh$(!y)U<U)<n7rA0FEOKi;bywwQE$-PMkb)cvr7zOsAlR@ij0)-8;!pda3BS<kCI9M1Q!NkqIomyF#!FK?f{J+d{=8kNiD{>u%JeZToF"
        "{QjT!cKa{4kGuwG6aVyjkGy@p*S*VsyO``Q44R?m4>yX%W}fAB{qrXJ%}sC8@Q+Q5`PRF)SM=dN<hOy@Z@<T{-VLYC!D*K?jf$L_%KdM4mF)QI"
        "_VMSYSTn@=bxR^*xg-*YKHgNS*H53m`FNjaVS@*;+wz=EVe2=MFu%p#)(9~?DcRFkKDFKYxVOhe?{>xtpv$ejA7*%qsAJP;`mlQY_~FBcT`rvV"
        "Ixeg6ZVa?D<XAQ#blT+GR@-GmU%K7?a7zSkt-n@{`I+r5z=MVlEVo+qYQIO$=x?Cp4^OIB1F>=W^s(9V_|20#*Vng*xc_;V$8l@VEeYCU(@lNc"
        "R-$rWx!!8oT{<5(_MbNZvphz;_p0z)#N5~7k6RP`hb>XxCjYIp+pq<)_EfXHzCH=3w58z}1@8hWZc0MB$J#Y@hg<%3{a$xP{4Rm-`iydq!}0j|"
        "duwgRU8t|9x@?%|7GdMx?oS=_9lyQd_B*O`8_v6A?EbLA#p}myvE9+bFzq-||D;1K_p~5(`!3=M4H+JBfV;XMc117kLSwn$@HO`L{Of$F77t5L"
        "e?cJ9|1RkN@`iZh{MTmj54+wu{O>&*ihF9c4Y&`tAa^Hf*hF`H;^DHRll!ujc5qTQ_s@^6x;uZ^0ROxxg3G2}H`koL+Ij2rym#5;QHWcR-$CiL"
        "yc_8G;}c*zZ}f_{Xz{R_=<dn>8-83hP4E3|A+#2Qar6CnANE@mS=m(iVZ$=>hTV>r?{DR7B@OdaVwHdOd3ROZAaEW3uq*y6bDX}r9j)96zHjrF"
        "O(?}%$bQ(TJ!w(4Nf5i|->+`Gn<YK`-t9W^yfgnEH0Pbx<8Ru>P4oRvx90zLH+Q+P{1zK4V{ISvKR;`=*HYA;+x`0Ew~wPcZ0pmGe#B`f%kZ3J"
        "+*Ooe*T9{2ICL`r3LDhjUN%1><qtc)n}_}RG0XeX)FWPr>O;!YecL2>?bpv6YBoNx@{SjT`I~QcWoq1n<rXy`QsL*MaShJ-Q;U>s>+-Ax*s6FL"
        "Y5j3W{?q4Y1H$g~m(Pzqw%$#4`rFpm{r|k11l=`)WjET)A3lECHfy`$ydRx~UBphid2igM`SQ)j|FoYkKe6F?)7#9q#qCj38>eR@xWDWpwBItz"
        "dF8j`eROu|>u>J)=6L%0Suy+c;loWpq@Ak6ZQZ|P$NkQxTZzw`bIzYXet6u^jQPoQrTcED-4>0)Z???q^KELMFSYFR6ROmBPW}2aKKWAL6!OQL"
        "M(F#S4)@bdyZhnmjdSMu&4=sEWIqPF8*jCU`}#?Iopu0xdV)9WTqytW)$c!V?Xqmz+xfvzzdWv~eZIHTIwq*!wz0s<<u0`1`<p@7R-N#nK91>l"
        "{QB!pH~9HhA@1hy{f>p6*V*&G|J_YFSzY#F&qsEJLjhFwqw;p!kB=#S9G?%3ALhdr2+zOSBu9An=fiVurz=;=K0oGJaeUn8tfeTnObcIc?$Ofx"
        "{LMWsu9x(mKHQj9G5+0?LGIRMGV|krT`m6m|Fs*1FSqz~7ly;Ve5<PEmRLS&F~87zZ-wiAb)OwK3rN$Zc^Td%^V`nt^!fEko~KP8yrmxD_1&(d"
        "JaYJ+b-cqB`X{-$b0MMe!}Eoso54kXG_HQAclYktVduuRKOc5wDQ+O?{CFn&fFK-ScWYYbT`Ubx#%-+L{abBcKOQ-D=l5Ngp9JdgBl?l>Zg_9K"
        "5-yNd9<NKr<9(2J=|{LKZAxz0L{{ES4u;26J#Lporp;)4%OK`!b9wdr`EfqpbUw?oW!GEgre(_SZf3LnuWoACuKaA4)z{heHcU3%%i4GMw-o-J"
        "W$pflZP#7?{H{;t$JFJfc&Ep}+~wV{cmEE-dAFFDA6Mw@ncFGon(|vxeERrgj&PGupWdCM4%<Ta>)&l%;x+WU)64IkjF9^;zguwMNZ*YX!>)hc"
        "+HW^wzM0GQpI;6y=a=99u{-=d|MiD(h=-(YIOIb))Wdk_wYxv`;n2rJ_Ye86PltZ+bMm1thkiT+2@(z=9YQ>W?7#XlN}?zMC7*T-hd3TmcS!v&"
        "C`t;4Bm<;F@)J@$3>`nC{zIr<#?k&EABJ!kbX4ERL+%eb9&$QlnJpi3J(TWH`a=mnTc8pTB^}CeDCJNpqSOwV;`+7rhZ>NlCXVZiB(Ijd7DTP%"
        "VeAiMJdDF(%>EUh%A=iJ+WmB&_MP0;;Wv4$tJ-v5oG1?}S_VA<$KqN1sx2OBUVo|Ww5t|2GQ0huGlFgu2s;TW-}j1zKCoZMqmIR&X4*dLUJ9UI"
        "5mZ(|VzDrare3jBiASBJ80gbL+*uw@(uQ~#xbs2opbz$-OP>m%>Pz{RO|I%O#lUx+I_N%%m|h{%=f78nUQyO7%oGc~;;henN}@dC>|Wv4D_DBO"
        "Dp+`I;#W)7BXn?B+mcA9(CHN{J$_LnS#o_^OKp`?n&N%c@1yRZVCof3y~2sJNAh+2J9G#gn^H;P7rIqE$)dmvo$S|<{XK!)7s5O=V<rc7kSiou"
        "z+cE~0oTaj(@twK7Jw1sNL;_mnW!I-IJ8Zk8Fjm;(+G?agQXv*MkF@CCCMDQ$7of85Gf?o(+56xqz9s;u&Z1{$%3L23Z?P-yZ0fi5T<RheRB7K"
        "{p7VIRS1O~+kOF0$V6YYrvlFs0EI$+>%fmtNRbnSGeOZ46g`Tu-~j4TK!ys6pHTU1P8--+RzoX*l$n7?D@cNDYtcsCQ=k(RB>_Y0dzAm9{2%4}"
        "C<uui`-HH9jwr`RIXen8B4!ihN2{mL0M19s!jH)PD6dC_PNYl(%7*TMDsn)ihQxS*AAEso5+f#CI?A^Z-*OZAHOik+&W!S6<OcFql=4xYiD0pU"
        "HOebdUa=}l?3k%i+Aohp0$Ir!F)@OWpr|hUMp-mg*SargB(ukw9CT4R8>@?D%GSpTuBZoUh)DUQaNgLIkx$~-HvyHrQORrJ<dY<SB;{g~Ky6cs"
        "b?jGll|K?zl0Om;1E2#{Qs+zJB%`IkzOkVks4dV>kus|5zL-o&(j{q>ltPJOP62iWPIx4-H(R@unp&Z=T1h@g)MoiB4SJ+9BT@b2ha@$VvLj`1"
        "L;Ev!(mrKGQbwdQv|}!)-MZ;MHLl;OpV^?DDxk0PWWuDdPBLGT`QBAZVcvd5Jq=H%u~j>QO!qd<Sfk$li$<maWQ0)28-p$yy1agl7R#aKEm{1y"
        "9%El11f5N3b6(p9l2w))sHghO$)$B5x~17bioj>`7ko7+kA}bnx|eckz{}a%fNjH?QqCu7Am0zfYR8$nLf(x!G~nT@(QmcdZ8<&OkLE-OJS;VG"
        "s5~1K6T{FzVi*94K^`n$qBw)XXTa{<Z2&7Jw$gHd2kUF*uG$n)b_Ylx-wqib2s8>bNwh~oa_zd=Z6&wgL4^Br6`hqsBHzVSawu$iLTLq7{oVVD"
        "NNC-FNRF+*;%@9y3Bgu2*K&*3)IyuUD%1zaBEKrkhq1p3{74~N{qFeXca31QDaI7bimfaevVcB!gOM+H*%hUL<yqxE%ky7i3%P?~cgBd^2aBGm"
        "5((G1tV+$5ouP|JxS%lioKE3a4LRh%CTT)?SHb%&D=jjmO+WS6NafcD+#$FwWrzT3B3*o+3FX8lL6ieI(J>?=9gH>$4QjSx(zUKM5}tqr@?I9e"
        "W<4|y6l#Zx4&V#HQKk!_4awa#;Ig|BoueSllpz^E%UUq4npQ?7sLP7DTpEGMg-x0$<g&sk*Y~m~Q;&2;)?HNJay2u~b#yb3NS)sDYfpv~G>Qod"
        ";wC*t1cCAeI2%Uvjg2F!V1kY!(-uWgQ3MtF<84!K)U7zLb9p8hN+mba=(3(om%0tnB?^k7N0k0~%oPe}Sic84INbvZ>eA3|8&KA;fDZuerk3Kd"
        "G=MLmT#(TxD<^a+Mv|lD#=-p1xh54#jHVcc8^o0;4!#eSapY4{E4~UObMU>TiqtGzreG>5J_KytFr{muEwn6&E9<pMDZ<OpJY<QrL$@5l+HDyK"
        "O)x^fsDzlrV7Qbtjwxo=vq*16Wq}a2f>UzmcHZT}q%qL13~n@_x+PQT^igbfeW?%FX_3WCaolzA)4ug!bjYQ(>biAlBLp`DurQ>hD=pM|gkLpt"
        "rv}SbiGj*t?p2TWR}Lz2dU0PpxS=Y5WRK%Z<u_6cmAIMCq&otZB>x!Qvg4F8a)a9$1=X|Q*D>3Lk(-ZfiW2un>W4adQ5j0#TZ6*yNt=55jzlYF"
        "2o<iTV~|>%-FIf;#1)0A_Ct#?fmc=B*M7~Dp*3C7vdS-&5C?#CI6^IQ>xok{Wt%Eo8yD`gy4{@GeJne+I#!;jaIeUXO=OK4qxGvXS%)OFxiFSS"
        ")*f#)H5-&{s#3wNRIis(f#Gr&LPR_h86JmJw@~^ZLAy07RAOUOG&PzSL2voC3Y4m_w1T5u)5^dc*ESctOmERyk%&H{ul8ciG(`Fsn}Vikw{&c~"
        "Z>uD~S2zGjx|$ooOS-j%BD~U^(H6R3B-;iS*)}por$~b81`QTfVPyTVxl?abRq4|<Osa<~b}G1piAM-YxYn*{hD7&OiEob<bY}r}jpgcy$Az>$"
        "@p13tW7k~@!?5n+bQ}VqAY?!sc>f54xOT?3+o)?s2r(7T%nxxi_Uikmp>^*Oyf&(EjGlJV#Ee#wPwrHjsjj|#pFK2#-1`|GD5c>hrS<zG<v<}c"
        "O5;(69o_$T`eb&H*6-3jGRl*5$hCH>SZ4&idJiK;wvJB>$me($Kf_aFj7pF(g+Co$jv5{RyZ-R6^RK5%p5U16@t3)X{}Lq!ryCW6xUc`h(k8&q"
        "%`%ME#DYlhfI1$AM)Aw~SA<rn44L(b5JHpa?*FUEOpT1n#U!?oqGIv+D?9;b2eWyGH*WgrCq~jhA<DR2xHB?!Hc0=&L!$Heoh1S0eEns7-Hh1&"
        "_C2CPea1HZwn9z6=9{K&@R|Wbc_;@PRhACsA0&HpgkY&AKp)|MKyGMqQ(;Xx-;^n)u5qItlCI-&XjPjKV-4spgmGXQC%2Jj{s#n9?;)qzRwKzh"
        "6p#r^;rG(kM9f)IV<~AJYkSNc*Ex2&vO`WG_&pQ!s2oOPlhk#f<v}rH?)8eX{(|Z#dQzKv(?aqqqiy;LS|ujC@=8CfM7c>nc#Hj;5|=HdRelD-"
        "00HP_+O2ximaPJ-C!w|C{&YJVei?nRByx1E!whW&k7=scR$RtB?rzj`4Jv?^`BbZM7fJi;mYN<z8}?|$Qz1achc*k(kcNC6=!aE^P<{!eLTRBy"
        "r&HE(q?ZspQZc+@z}h;gP>0p#>?@uL1!Z{{V_Sq6hxX|izBal;v)HB!OeJ;@snPTO*fY3*S~mUoj9^OmC2}hgDpa%BNNyV#4{e&<U;^@7?4(sI"
        "#&-~9cyz?GZhC34>N*G4K6o11_;+UEjMMtHs~Fr_L}o9g_jELt27;0Ng~QjMtsOS1#j{P)CAI|_FDO|-s}!47_yGEjeVIitvsGb<BTLJQJ~dxS"
        "era22!*NDYjG-8GvmT|NI-8|ohPspp03CWx7sc-s0Jm`CPp$C`w;*!KYtZYkBPExk<Y{tKh()=!Oq58T!G)A(GZG&_M2V7V#OW#^vDzmnO-dL@"
        "DFaHnvP3nOL6TPk`*m8IytuT+qBUb|FnX~*>Fl3TUWdkD+{6=tWEH*3AvqL#r`NzNSuPnmzSIA5erHJs){gu;osQ1w-{|+?m63A&-IRPYgC4LP"
        "aFy4!!J$1hq^tdZ5}pjy&#@I)mX0oipRQX2QI&aMCa$FNC$j)X%dCLVsHXn?`S`m3cKV+-dNQuoGpKObfb|rmMrJ<#i`1~NPPt5StY;hS;Vh3L"
        "VHjjway|_VdOWEg?)u{NbllvQJNn17b;8zFzOt-AT^oS0^0UkIP(6nYxvAo(w6`gM%9T&sshryeeBj)m@EOKuogu^8<biGS9Gc(DPOFTiq(+;Z"
        "Cx@loS3O<)xplgCt!71(QFiaaCFy2hOy+&LXDjZ;vu8x;%brYUv02f0xBF#|%iUNwN;YKgS-iLCaLi2cS!7Z8|17O^eNKZXC+m#H0}3w+q!se>"
        "(5<8NwtC=2AFmgn9rI|qBXbMJ=DHxK8*STIT^lQj$+OPt)-W@)Vb!LzWkb(!H3?@L{!^()CQ}J)FFhK_-Pgf^T*-_ljDQqxnMHuHH6iG<THjOj"
        "&Koa7+)mKN@@Z=TNCrB6w_3x7(}lD-EU95ZN*Lqw!36K8cYc(}a_OU7kq5u21Z8N<qpgxAYr<q|c$11LD{p}@3S=D}Z=oR<b}L-2kU7+=EgE0u"
        ")eBzk=vx+>0JwqwiTtTDx|Q|tO!At8C3VkAOt6@CVH(MOtyNeL73e|oLaFJhZJxqKNi^m|BVh`+-!tRBzIDlT&^nyk(3YWn9@@IZPjd<*_mVuh"
        "){REDuUCtsDCCUSj+lI3=L>5bvV!9YH@aLdim?sQ8-=Yj&-qdSnL)Wugf)Lm7hBWG7yv5o#hM=_`&h1_)!x|3>*^+i0f}S3cIm-M-^!9r$*8c&"
        "L>~2QOwgH{OXi-nkK)low~qK(@6iz$7{7TsOSBqK;>GiEwZuxH6(20uh5F-jB(0lA`ixigAXdx}iPd${g&NyJEcjXpK8CjnpejyYQ=1;LRe~%v"
        "6lm-=w;W<TKXjKV7tz~$wmw{2v$du1$`x6}!O}+R?!epBiEA=2w1K&rpKw7IIaz|MnT^EnT-(EtcN5vSH#i<oZJqUNmlAg)PAE`iVsq)p#%Mb<"
        "mEN}6Uj6Z}EDO_gdAW+2dGyOxmD+e&CtyTO_?ifWb(r-~*E-VN12zOfH6FiBn$vDQVCaVj^Wyf{Ix_k0Tf5ABmtnU?VAppcx^*C;`4|IlUZi7u"
        "vF>v-y&A#_Gh*)7-^<$6U3lXPqW5#+t5~J+=(>eYmXI=o^Y%*R*f(|Gqjy^_{zzq3CmdqT0N7#W^q`T~f@Rwgw~d!MxgHw3b@{ipS;BDD-)|DK"
        "c(A_I<podaQCD5s%1HlM-;K-0gti)w|Df^sA6a{UY44rC@J20I*!}77N65s>_U-wXCV$sgAFb<Ey|427JKjI8`vd!f6NCMV#_fI+Vejv^Pw9^@"
        "ZOx=u1pWt$+ZWJ%shO#d#`~kOy%5}vruBi#iyK_E=-xftTy*v=(|VNU`R&pC;%R~2FYbJFwbZz971OIO1|PUFRoD4&TulNq*_bM(>;Ca(|8Uvg"
        "ucjKu7r%$7W7+#}O(o${d-=KeXjtzSeK%&xarA*3;rhzq<QKY<57&E@dC^QqZIFJvx!8)c{9S$PaB-?N_H;H`g>WNkY=;@p4>n}j$Qs)V*uD41"
        "tqx3MyCM2O+TJfHQfYW~)GCBw|1@R?eY^G&-?R6#z&qGtp{xgvK2V{&>?f|id+{>lV8atiuP=TFQCQ<WH&5(OFGgm)LvA&4z7GdVu#P%d@@=rl"
        "q|5?!v^~7OnSeI~wck4CORx+Gn>{&Tf9dwRGfM1oJN&>Ayj|O6JFtZPVUVUPR;1i!n7vXwi}lg;CQ`$hw)@r_dA+CRG(LJ`o9Jlt>xHFVd=qb-"
        "4iA3Ozxd+XuTRVuFe(nW8s7Fdl;iXoZY}LJtHw?ry;wSVKMtzZ2X0Kwx<Kb}=RJUSKv+1m*MmCm--y*-bL_o4yq&%h`aglX(|^_fGghxO<#E<9"
        "N_AON#aTK`Val_A>IE&$Q1y<i=8QGYI=bjZ!9}aa`ft5z()2;EbLKhElZMCa*P9(-oQG+c#@YMzLWHKgGglq`lsffGuX}ONI_apMsI>+Cf64U3"
        "To#|-o?g9QWK6HdYOa>&BVW@nY5y`zoG-S<_tee$hYgY+nYq7YQ4@Ds{Igne)Xh_<Q%y(TP10(-Jyjktca|sl4i#x9Yb~y@_*t`F&Fzp!qb12W"
        "G)XkR)IX}2d3u~JdDrQ;$eBx8tX)@RwOMzX>N0VyW_@{D^lxkDX<4Qz9Fr<XotC-d=~yjiYdT>|<VV8e#1UJ#YOnO0br;<s;frSTX~AE$N!Vo0"
        "+(?p3PQ7r9oY_+8{XcALy9FQRyY_IctS9Mad2jB{_(GNw=j)F0s-(@xdOqW$!SYLsdQ7KazjJ@tS9g%sNINZPq?nPPB)MWmx0acN^chVjX{ozO"
        "a?vn!>A0#&d%bYym~<RUXKOTDqb7f_kFxzjG)`r)%$=movm|JCmekWR&H3EoYMJL#SS0T$wC4)GiR7%<m}bYSo?h`AcGi{pb3PyC1O3y!aFL;9"
        "$}pWOc3IM-xKXqylKJmwzf44LZTT_<>r(Bb$rkQxTiHUA%$D#h*(%S{cUdhfM^5#$oHMaeWh?Y^#99~0xfDH1`LQ^jWjA8!B(D%xSW?pQJY|C{"
        "B02FZ*XCJ!^i=kYvWQ|u@i@yq89xO5-wYP=8ozO#I-*6|EO<eQOS1Sr+8@?Eda}PeYo`UDOpA5t@L-l5rOR2C*H3GGRxZ?2oipFD@JaR~svJ4h"
        "c~sGn2q*r@XwI`Qs&h%_Et;$JLXeZJoMmmvD9@vrwNRE!@-g}d3lvRw21Ju>WnH5d2%re$Pg4iYIZx|K$`|~5oTP;+K0jr>O4Q@)37>Ywnl83R"
        "35syVjQ;70V(9EYvegWh>L>^!T>`i?V>U<VB(KT-%Y?-zva%A>Sc8n2>}QRju}qLL^#uE|W%q*oMn9yP!2wG?gML%BE&<&u*sJHCGrG?i3(6<5"
        "1p6iVj9$t<J(2r>-uMxpDnDdn<&m_=4F@uEuW_4=0~K^N^6RnG1u8|u6l{o3Gt%2Xx)wVxb+VBN5ygTttD!|TqR#e6XI-?~YVSzitf-dNbths1"
        "JRq0JIP2coFM%^<xd}UPkE5<eBl}UJ3_=Irv%`vDfOB1PoNTvJ&oj0nk7TQi)Vjk2%7Dho7#+d3cvcvwdr_4f;n+m6YFl+p)~q;~buM*>oE0)8"
        "Jc8egV*tz_b+zm)JOohA8DuW48Y&_tq1WiVH4@r8#u?=?7NF88Ycd)Yp&iMm?3Ny6WfeBC2Wv>?8DArRwxzSLa?KUy%X*pTQW<5#O2x;9?2#s%"
        "<D9acb8&4K-eVct6PqOE7<ovn5F_{^cc9G-B1sm-t-P*(_#!k{W#g=g$PCojg*z+G^}3j<)S?u11w2k<hhl9ZYh*WKS{SBi%)T$UEq_qWvH6(E"
        "d@ReI<BT0Z%SC<^8fVu6q)g6*3=%3%D)B>J;5|j7@=dwFIFf}9iak8G5HpclM4sA1deV%os7idtdO)Lu14XdROx@u-nT-u6s?O}AAlX8UV2dzO"
        "pY`47ieHE^WP~BOP7p=1JE(}Y@%1vX9i{OUTJ#m;tNdaNJj(4b6L6r_I3ZZeP&i3FQ5hA_T8&MvFAKFVQ(s{RMv(KFsz4U$ngE*Fe_?S!IC2~P"
        "B*(|>Tz0-sie@T!4=d60@H<))S@=S+AUu~}@SUC~6HYKFBv^DM9K+frqCG3O(AUVC{auI-sw>8n$JCP+x0EQN4xGSp#E$Bpu*`cp+l^~sS+Jhj"
        "xi5r7Xk&ues8BsOn>7qG-V<=Da4UY!-~+aGWS)IS$6oUvX`z~K);x-tn0vqgL6XH;nO*PTQ5mLsG_Pw_X>?X$6{4=fGV$*O=V@M|rZ^`W@2zJ{"
        "KZ6O1gc)RmBj|i0XeL{yU}USHu>L#CMUvY&YYl7@;RLmc$fPhx^A2nmtFKfd*S=aE@yI_>Yh^E<x0s=gO&9Z)d8S%{>GT(>64J!ADTCHnfI8^x"
        "Bl6`dEX*@O3`><AYs+cj3F5XBC<ybxbLM!`hnzV%YuxF$qJh{%7|*KC5c%G<hWLha!2HwV949&|d1*E;lNOl!a&&bCe8~jr0G=dTU|Q5EjTW4P"
        "Cz#UAeO=A5+YEOdCK@WvYY1Qo>9*uUG%)KnzO<Mhj2`NY=sR>|bj86!_I2Z*f#=WW013bAY1DMHpbCGt^#YhDb`;D4=Ejsx3ze57f%Q_s#cx5>"
        "nTUt!a$YcYad$W@_rmAyttQ{s6&yz7&P(SUWi6zV&5=Bht|g$Ex<A#gD4&_P;!|UzV_a4+qMK6<$@NS5N8Vxf;(Cyr+h+L6GQJzVXZMxDB{Oi>"
        "dFl>4q}^S<F+$UaQH2}Zm~91^8`ajmWTrY7^ZJnr6I!izS1K(OWxCeAs%1kK@E&}Nvr$(8SB*A2OW072iwS0kc0?DI2z}wDe5Xc{gJ<7Osc0MP"
        "?z363`XW~`bIy}{=b>33(>2)|oq3G>oeZBsk15*@#=LGZO(#ydKUpa@f$o{eI2u{NGTCHyZ;lkoCVD0M2`u95K*uS&-=ZT1;f+NN2`BV3eq<^J"
        "xC9SJzSgB7gYH$^EP)EBf9R7y2zT5ex`M;8Kn#1<U3RjKP769sjaR#4)0K{hu`y2bLt?-z8V-~jD^Mm@vr5Og(PkRWB*9@i=*3o~r=X*1Sl*Dw"
        "5g4fEL?BfQ=4K|JJt4`~$J}0?13hMQyxgjYC8tNoOaQ2}?hP0Bp|kHvUn8W0$0BRvA<BZud>|$B7iFZ`Ed2yOo28q5PxNB&9+1R6GE9w*m^^LB"
        "+_GRa{*;xU88gjGnL?1o?nmh2=hp8~kuDPeczC-5eY(4FMI=$|pY#IV;F?SQ9-Ew0JXLJnf&SeHKn2tNCv#dwD*KVjy|z0n{7v6H8?iwNq-wR<"
        "ck8HFu)njba_ic)U*~6c{rJ&6f;*j|anb427=V36B{I(FDe$Z0nldEEb9QevJFhzs)zgUt-YTaT{KD)-Rb{po)e|baZJyl$&D5ZlakG7P^b}$N"
        "Ll*i1s?yOt^Qsd+-Kj0fb=eG;j+Har`?!B;-HkD4aYv(Qgo{m{kz}(__EYVMld`z(xL+vl<=aFnRcnnI1Bf9`p2)ReoSZ$q5sJZ<jlkf9Ss-5M"
        "94EE?1}jtFWIxYladh4-8k)3)+QgJ;ajk@J3u(ZA&k|ejRy{k)o=JA6wYEElI=1F>_r|JG^hwlq?u<P-lg^8LF@m|)F*hJ`Cg(NPN_lo}j0a>q"
        "dN$*3H`%t1>9V*-UXHELz&Dv_ADvTl(V(#<&#jMlMXMYI-^qv8gMns8bG#!R?c^>)aUVPlWyZp6fpg6SYU`4D7X80#1NKDm3bMf*(7IuEV|I&s"
        "Ww;$v6laQi#A?0g#w$Ior4qSH%-FN>O*{*y1W(+{+e+s1IuoQN51G1{BYB?53~+LP!bFKomHgRVWHloU_+@Y=x)+|A<1qOINz8sTx-`@_Yt?s{"
        "WSeu+abKoV%o0tzg7JY_Q=7NA`=SoO#0Jk#T~Y9KZFM@giIDTc{6DNSoZt!)?A^KdtkM-QxR<9A%Ddo3a`l`&VW5vEe%wL3_n$l;%Wxz~@0o`A"
        "8C41o;%(5EnE=)0?ARq3>G$i}-@vKdEl%Li+Le>Vllzp(_@9fJ>gb6z^BFQ7{$I^Y)dRve=)0{wr~+nT_u}rT&AlBJ)F98R3pJg7t^;*#pUHf<"
        "f^zN`V1mqdXDUzegmCTg-RDl0iuj>YxRYfjkm-7<p+0|EJRQlNB$3y|C-LHrLvp}ym@tT4oL6p74!c%6Lz(|jyU;Mu-+Hn!l{OEW(6PE7n%0$p"
        "hF;O0p*Fb#^~?}IGh67F#t!JUySc7xiCl1x&zyK7_uMgcjXP3ZJ=sXj)}G<Fp00Bibe`3;`P<Smz>*M6(pR0YR}bjzJpHl-+{bygX@qsp<KAj1"
        "wz8{<J1OS1;HG)k?2f5T2^M0;(+=t>bsWFIFoW6Dj2D`8NYna+HrZRd5~6*ke?cbhFnF4<_5w}r&fK0DRF3EyXc6GCMli2Fq{WOq59{o5<QkZ&"
        "XP(UDjVCbM#TaEqO<uwx=p4*y%(~ia9E+IEy1KfahGU!I&@H8tBORuS?_jD!GLxLW4in7AXL<s#fjsbZy0J=gNV7`16F4DrPW5#}1M@Vn+Bh7%"
        "M&J&}D>$Bux_?*1Y0bjX>FMc2eI-trky3$6<01Y@VxXzHgtH7(A(OmL!8(qtf&9Huk3OC1)7F$+ABCo_cd*Ok>c;e}Yq&)H!q>vRwJuL)jk9Oz"
        "NQHIj&8s<oyF**8bF_Qq0(*nR9G_kNnUqpNJXM}s9q~kw^@dbxtEEJ<zRjLG()G*NFaP)d0et4f(f",
    "azul/letras/P":
        "c-oCvYmeK;75ytVm32^Kik%l{hAvvH34aKX)dDu^s)*&KsS)|1Xo20Jt${Y~Z|^y0xa+t{&}c=88V>K{+;h*R{qOGk?uCn{tKExWP51ZiMfU`+"
        "X}TZB-F_Soe;9Wk#=Ggs=ht-qVbp8)@oKt!{`%_UG)`Y!!+meg<9@GQ7q2cJuAjesy}z8st9D_Wu0LH|-5!s-)9oEEzuMnk?2g^^eEsUM-|xmZ"
        "PsjTSA-p*r|M{vud9vSKuG9G8hnw-{@-_XB<JC05&C3td@%UuA9AAD-yH_8-op$5R&9nQf{o(HEpZ2%Urt9138TNm5KfN5s>*MkD>)r3B$-I5@"
        "kNtQ&{&6?``S6Mcr|Ei{US92{X`-q9+jk=(xf}1y9&5Yj;}@^*f4F)7m&5qoVZXb(z4&<lukRGq2G8zteE*v#_n&UQ{bu}Brt6#Ai*dVt_59=4"
        "-|U|rKE65Z_Sc8Q{^fLe*x!vGp8tLvj~(ny$L{4Gz>RM&4+xigZl(iro2I#x{kXf#dv|@&nQrY~ytC%v&lzumi6)t1oYmVKRM;gfxnjIE9(%m8"
        "Kl|r{@zMC+_-y>ZH*Re20K?G)oD>rV6RnBf#AsqNv6$YP-u;iU-kUy{KAJw69$REDIi4p^lW>xP(Zxq+32$5<Om-$Kn%w`$W=<w&leHT=3f{q#"
        "o_Ch^&ZZQeV0qwsus9u@8SvTjo`J{^n$I9O8*spiMXDCpi5r0<axjhCoy#~1<9D8@@*6u4paWj;>5z_N5&@ThmJ5NYWd4F#z~+D(-61Mu;3BR>"
        "RtF}4q63V8gE?R;&~yM$r?}qt+W{XvfwD4;{Vw%H3Ay3zGD6F~dCQTh<z6d=DC3q^SeHw)$2b6@1B#9?0zQZE95V)DZh-G0$=3kTEerrFq6n`R"
        "wk%d1R)Lmxs233PEG^*j<eSP7#5)lWr=*t-Tn^+M)`67|SPQrfD0yJxBg+qSz{Ud`5023#lK?WlCsA<=*yRa}!)?7v4v!uHdDO}SAy0%741-m2"
        "3^+W%@tNmYnUQS|Z|yHUveKkEu*d@wKM+X|WIV2vq4AcG4ki$s+<#%}|GrtXAV6_vAnk%Wg*``hsoPu&%X0^h{Hsg{U>^K-8rxSgT+29M7O{t*"
        "b_}8UvLa+)lhbdszrsuG+gEu=B=kH24nk~13>Z_XGW#d=srf;kfxmHINYs|3V>A4if^9#cBUy0d^pH~keFNwl3V{knKP7h3DYd1t3~eFll+78)"
        "N=gI2=@*67Zxn<clf02rp*#dMQ1u)R=$;MlO?QIy{??hFeFGH(@qr2WL$4WD4OBC~bi*&bQ8UkGWpy&G1R@6TkUihHf@VRlpb#;e_$xf16w(os"
        "WRes&xt$^Jy!lH^0c``*P!;qHD)93WVng9}+*F`$XpzWSAw$hp|8O331qHx4Acwp_UC=<l*4dv}b~Xw+biK30k~$1DoqUC;9s#C|Hqf5)p%smn"
        "*g|Bb)lYm;&~(bC%U^l|*O38*8u>b4=>Vn!nj0LpeFdGiBW*`%2PcE(8VSgeiTe}RDYv+WY4+J2IE?tPl~%K$e|U3F!#rSg<Z|I}YyvqQGt@Ws"
        "4P+AsI#m&P0xEAQ%CL+P=Ak8@E7bVMus^3my_78DW)6K4jnjeSfs)1|0WA+qJet4*As<yTA31WcB~o&od~!PU4;fNU=z_2Wp^sluWY}cViRp7X"
        "U`<0Qv}6cN<~OVrLXK;NWP#uof|W=|<yd}1bgw6fsBeZ0PI;IMz$RGgTG&j4%^X4mUY`$kSNh_2+k+0Xv@@^;h97whk_d7!$aA24GFQiQn4;wA"
        "_W0#N)RmP}hRt=m#!?1UBY?yKVh?}AL(5SfIV%S-rl}adxC#SQf<V?&i2YBUKIXWcM;3+O2o!Y;QTc_Qhkw9SwaXHk=9KbFfKkYRLWV?DWzS$e"
        "aUBuRjK(Xj>EQ4FG4_zDSw-GRa@4zdYce#nESq5D<{@v(RATBszA=cKL;OZh2VQ5%>2S!+*+xCG0B}Y?+iwj4;l6`#zvI~Nt~yG4jF9tp#J}5j"
        "?ZL`x!I|#5!(}|?#$GGlbQ4!V#F(`bO!vOilSzz)D=5A8VE)BkccJLrGp^vSUU#AK=$oS^_PPs`y4%S)XsQL@oO4RLq!qY29<hW9#N@P;O?Sx^"
        "<d~vXihS{DAtrf8LwC;~R%D3()|)o(N%3H)aD|w}q<BKhl<1^E3!$Zj+QlsA;6?Yhu05FbS^+FfLXWIou0XHuz`Hn|+6n^v4_5$KmMhSYmiep}"
        "vwZa}z*rswgv@lymPC;+FjXrY$wlRY{&e59w7><eM8(5B(3kft{rp$_BRAt2aHz>9JJh(u1)n9B?K45<=48RXT4uMnrH@dMR3e^~u@~zpFI>mD"
        "MUxk-<G$=uJw@Cb`#IEhFV16LN<0@oLt!j@mF9Pbp5-zxgB|P%Wl3o+I8Wyy`##j@6$y$>YlD@wS@xs+dinK!Mzj_GAmKS9PdLZ@^au~-1n)Ji"
        "c3orXk>F`Q`*lqf*L<zZyq%YGS>lQa`?<_Ro&6~?ne6+y$M3x4<rIM%b`Eu@wQBz=^elJIUeP9=4@pQ`EN*BFNti@t*O2U^u$}uzG>C9YYg+L-"
        "FKb=b!7{#8uUtx;OSSl8jSx$!2~nIE#=!F`lrpPRi7DcRb4J}W5BiyB)h?;x^P)I`GGk-32$i3}C@!a&drnMh22&CuVU8si;<&|@X6!h7AZQt3"
        "Ua%Q<*Tj3vOy9sN4QYwOup!g#XBI$~xmIux@s@S1;0$@uBd66C+{2176R{Nkrcs2j-p6Wt?5kBwP<9O&a0%=Jiz;viwpdTZSh=7&1;;>c+a9dx"
        "qmZ|WF)Mej5L3oDFK0wUej>91UqrZ&tKb8eFjVoavM#GC1(e{qk7Nk>6RJ4Bp!)P;TXl(WF5)ebM|K5PxW~`D##-=uE?i-hT+w;rx!6d4F68HF"
        "W^@ZGapqlxy`AdJKC($MGhW8e&oi@Qy-=Z3T-6su3Cv{2u{TjyMJqK(jUo6YmeOWojc`Mu<ufp<L<QVNy%z3aoQM?m;T?UNP^+00p_R&Y*hG&r"
        "n|a|1+qzi>+A}d@pRo_ggmpbdcI3K}Yv4ZgXGZ*B0<uKJ@K2sGNA@#n$MbXoOVAx)JUgK%2G$0d0>jf>?ILAkM_`?dnw2A%Beqy!j)-VazQAR6"
        "K4Z>au|czF8#P3c$YG#?Iwb5m&8NADAM8PP2yH<%v4cE3q1t4WTAX;O3s@7_M90G_{E<JbHgT92DA@`;>0P-N@;y=EmYF#7oI8nK6*A}xbS|qy"
        "9w7IHSGZp~(A1k1M;>CMbQ*lH_}_<?V<J!4tz<d9Fn3gbVI<5NoI=FxQ&vz_ODhoGsur7Spr?V0_M>!zs)h-Wq$TL<S|2|VwR$e`lg#G5*pFVM"
        "CPE=CRcH`~ZHlq7$k(^7#B|_9;7qX~Wo$|tfx9$0QWwk29C^QVfc#8Uq5>_Uw(*nkoFbXTNT|Eux~2BYdL{nq<)~g+XaRc`K$WWcx<E}hD`Yt~"
        ")f7G}I}UL!?Oy5$aa3NMFP_>;?H;P;uV!CD=^m$>*JP=*kgV1<Wuhl~WH0{O)x^;eDte-IpZWkCv5aS4*o&EpQ8mrM1F94IVN(($!#*M}^KvFN"
        "(SKTj&JqVr?UI!T@1<f5o8p02WET9e51B>uiYJLnQie$V2X_$*JG->croODR5KHVtb}rjf%4Ru3r2&@DBwp%Cn?;jeGYfMD+C__z{m5RW&Xa!`"
        "NQo`2f(x02O0oOY%V%nBJGW=nUvs#vpr*hQ7}B{iAghSE=6m6cs++ntbs)~{WWmR0p7s<3T*y^a$CA~0u1IW6JY9G)7;I15Gr&U3YtoF4n!-XD"
        "Qx`p@iK*$r*(yD^WIgwD0&4apu}+%9{^XQnS5n3J{Kh#_Ic+&d3ahVYGtc;?K~~QjX^^Tw<rdAIS<|Xg)v*`4$EUfb*o(5KlJWTfJAG<>nyA3c"
        "k+mRJ%dEO6W<GyO;TLibT8eIDoLSEcbD?ECJ7~`GxgdM#Y9W4SMsE4^!RnyzJS(QpDBlY^n0;NvYq8cho#e9w^n_iEj^k9q(+GHZCXY}_b$_C!"
        "Aup?`B5c^N&~3}d6KTT2`MIe<k-in~fu0w3w7RlZ;af2k+VfbCk02FCMXdTosBS#3no#XoT2DUkn~0&<Rk~0A1zXHa%K",
    "azul/letras/M":
        "c-qyOZI9eWc7^|n-7R?mfr-dsu~;;m-4>A#3u#(`94CX=<LTkB*&l>xF|!+F46MArJ?A;a8OblQ<;8x9reD~_dbxG)x#ymu{<`_|=JQZjn|bqj"
        "jMe6UHlJ@k`N6-#;dZwh$MNR&=5YAr!~YHkdTqzsaesL^9u7~wxcNZ$!|m1O_Ix|3_sxs#&DGVD-R|x%{!H(~banakplRv-<#rrjjr;LxcYbkk"
        "^^@-3KmE_~*<n9Ey4{z4<KgVtcypnDFURk$Zhp}D>GX8}WdC$~u^G3={q2kWZaZ$j86O{BjWkuS{`Kr#=hwH-e>aYwy*ON6u|-XNuD?<KxOsJP"
        "F^(*8xVU)e|LCi?-ySaamoLVxOn&<Mpx&=uZXX?%J1(C+`Tp?ezVG<x)Bim`{M&Xvz8=Twusgex@wex<zrWaA9S&E28PA^Ywrk%n&d&dR{7x>`"
        "tlR&(lE)5*yZxPBZ{EDwzkNIY@o@S5Lo~kLU+rHUKHF}$``z+px8IM8Y{vfav$Jo<x7x<N5w~OYX8i7ayZ!6oFh2Gkz0EJR&Tjv5eE$5;U*G#<"
        "yRW{u+`ioIUtVmsFMt2FyY9BzC%W2Q-Ck{9_jiXEtK$ya{`L0l^Rw~naQC<E`PE})9c};i$@cBbPxm)puJ)dP`RHuF|3+q>?;jtk&+<2S<JFTd"
        "&c`P==i9Nm9QSAY62rsxliS}t9k=`a)oyooe!ksrKOJ{FIpeV3=k597S-*e&ed(;(pZ#fkTD{or|1f@e_Dq9z1ZBK@e6iW@_g@{Jj^kH<y6M^8"
        "*(bNBtEaomm;3$m%N=puK7F|pl)kQxch%uvzPM7D&Kn_*V87bG8Wp0uyF0?b+A`wJ>+N{B*a#JWygO{Q+3k3y{?9(yR{O(tb?hix3r6?jjn)^c"
        "F2}ETH=62>m~N`gY4iCvb@fYsO%<wk{fqk5RjKN$T-ATq-%vG7+33|)O;<I2)ns0xh7hU{tB|VDS7E5yrfRilSG9fB{<ihnp^9}Cn<{#ds8{b-"
        "=CiB)YWxaS*RHE|x;0d(sZyv?tWx(;Yo%1Bp5ZB1eO>jz+w!8l*X<J*`Yi3eKec;|$qejsm1{0?Tjj3G=~q_FUM>$zGBni?sv%ZGs)k$*gICo2"
        "b^U{PBzASPzC-CEQ)@Y>?(W^~SEJzk0vsBRB6f`?Y_usN*vOWkkwNW2Gb@0NrW`O)Lzomh6wdP2&=w!4n<CpNT#bU&5G@&G+iX)YtI?L4s6O2X"
        "Oi~=14!;xad*3!49?zb6-B>PWBz04K8wI$0w*alUqFg2|)|WB8IuN^5Oi`?Od$xv9H456#n3Oe4v2;Hmt_g?Q7ARuP(5_(6i}i-CD$@_@JCF>@"
        "21P0mBL7xi;F4O&QR}yoC@2s?K?qH8Rbx~Hg(8qkKWkD5-c(Sg@gw@PfF+Q3Bp%=Xtz}xnGRVZBcm>7FZ{=2ySA*geVz+uXC_+Jz2#Nwfalbqj"
        "lvP1#6;f@y{LrYNYzs=akVt$dO;9!ka!Gc`>7fU_LD2}kmJ>EYuMWL4Jmj)8TT?7T)_OyIZ_q$ucjb-KhQZES!-#>c{MzDIE&n41sfilj3U*C!"
        "9KBXfZ*jT|G>({#=8`}1Yb&p|_;6_NQ>v}sCD)H%N`<zSA*4dVRjYlq@#j*ojha4sTEN}PS&0zhDelswDU>B`7e2h?2VRW=gc)rr=8_ePNGpD8"
        "6_TIEtxd&VGNU)2_61JCEd>Q~TiY9%ZLWWVHKBME9`M-00Il+<9e#@IR!P;8yW+wY#}Bm0aOF;+DI5ejDygD6M$H@R{v+%V_9KL%NXw~FSr&_F"
        "%%*gT;fJXf;lNxx6v;3-B!=F|iNSRa7JzrSF%)xJ-4qm}pb+_z*%Yw&UKk_s6|j8CeNX9`l{UpyQMng8P0(@ue$b+rFe(jomG0vZNjw_bvarEq"
        "%hXq)S2&}hU+y{9kz`bbi`?o{F|yD8&Fu``QPyB!brA!`Tui1}k&B8DY#4`kv>AuEes`;5A)z>=Vx4$|RIl&LW?zCC-RuabvSg@>iqOJCZvrd("
        "?5KabPybE;$YHGp!Ld<bYu-uk-buD%yrO$9GYrBvf<bbjDV~q(Mwz`MmTm$29c7V@t0&-!Hmo|QV^0co2Tp{hPFw9{YNknJ+tpSEFpm~!(I~pz"
        "B1qa5^t7j9n9$P22iAMowpkIxF?FO5CA8{LJ!qb_j<7wkN!Jw(CW{0Rtm_01%;<!OF0C}*xXD{ul|`ojb%|kGB7v~3H(NE<1YQ4YRD>a&IHKzZ"
        "OMzeqzk78;RkWV)kG8xqnT_S{eJXtzL-h&88=WB66*lgM?%Qf}EzSE+P4)lfh2SDD{X$1nY)k>{d`*24F;r|n{ezcQE=2N70bdP>B&H2`?<K|&"
        ";W#1{;E^J3{}CIPxE?B1{=Qv3Ae!m#UGZ?y#KKgooq7pO!cumo3nPEu>Plw#%99H{NHkO}COug4qnB=>SZWtSvIEU6yU-Ff8Ka@v)Nl4fV=itW"
        "5T;edX#yDm#-YD;RWh@zy#8p~<ZnzCK{PRV5}Zm@W3fy!qOte#Z?TD(*Z0s+scBSPj1mMkY9f?H>f*5E)16<9$f8Nvmtu;B6B7|e_V<1H&D78V"
        "?+o3Ak2cJjJd+WWM+7$-IvPjRykbHw?i^BCkCV#!4x9sQNAEtNrr>~iu-=xorbIRPNb%8GM@3WOw($YKVMPv}!xwgo*0S=D`RW=J#Lyzfhw_db"
        "lhw{vD25R&tC&lk1Vtq%6>V3K9yf@8*{V>IH6-Uwv&IP5`4~h^KxZJrIhs>YYR5Tb94sOd2L~y%kU6n6#Z&Tnkk<oyrWz0M6nYw^7Hl1gtwVsP"
        "kI8|$RG&mSfy}$gM>5n!ZxdT&0S6phEOKl)g(5?tNUDd0|N0xkq|Nu%H%}Wl<{+Y5-h*Z6M+UboOo@ShlW+-kY$K{dYpL+I9FEwtg5)>rqUAsO"
        "t+_hJXg+Ij?IXpHq><HqKH2hECA|BMfa__~8k|E25073rVEx#J_x<KQ4Darttpte{QBG;*REA#8A4e`GB5Xnm4!!Lx8G_VC#|b-8ycz|XC{B&a"
        "%-Ha(r}<UqMN}K&0v@22A<$q;o)XmYBP(KBb*ByEs~OfZ713^JUCs<`S8UXYD)Kmrhf$o}*as4yXHvGC8lye}2z}WwoZcbXgE7cKtU=@dTAD<7"
        "x3(#kJ~n{IGW|-zp_qeNseF@4G4ap{agVs>kyXE%OPlUxBx!i)&z>=nGnsWTYW`yqq<GokjcbIvdmH;^E%7AG+Kfy5Xsum!h8nOD$&br8fenW7"
        "I!PyRbkKJJQCD-W_~jDcHAQcCcEp+&&Hb8<D`iQLqI6K~KK~Uz7)sfSpyRfj-UXCAr^Vhj^EgB6v=5V-?sdQYutw?>rcR;fF=a$wY1#-`qU1Hy"
        "DonRmFLdhHBYM@%gj)M4Oou4rp=M{rcE5$hyY)}3VuHTC@37*U;uK72KMo>(?Ms>MG^|t4u3w4beKLLT-Sza%rP4x+kl6h_fvdcW8X*6Nu<AGl"
        "v_<%Ily%kvbpuM1w!ufvP9?5;Kwvjuv}FE`Wd1i0`R1QDJ{ENCx79a1wa{~KKb1&raLZ6_^ej9nAgPVC$dJu$Q%+BH@0O<8oY6;Rr%i6@tIdDV"
        "q703-Th^I5rIaq3_{qi(o>FXR(M~s84T?NrwmGuDv`9Y2&MjeWk*<qgT=?8P_QWY>H|Rgm{-7>3(+qCus?A?EehR4KuNH`LGj7V`Og9MWdfe~l"
        "h{>*iGdJI9nvRFvom;f_IW1bd>)q16v#%@jXz{-lYr4S=-9tmF-H>drAGq~p-oCgP?5!)wS$DLcA-s|hXom`$DMhygJKc{DJh3YK=5}?2cc5I`"
        ">{kyb&#TPyw%?6O?&3!$b!q9#AkG(wK=H_gK}mQ^y(d=ctg%eJZIMU3bl`EnSL*tQwWV&{lJD0RwB0bg-vB13|JMI|YSlE%af!<?x3l;|pY5!c"
        "%(Xt3^{)Jx>PZLqewmg&_hFc68D_D-G%XTPbt+?1v*=Om<m<Xwnniq(+Bx%?a-=1?f1mZ>TI+-<ObUm<qA^L2Ib%KR`F%=rnrHRXGrvVWHR_a3"
        "`bSIhm9J}sXo-0Wo~Q1m3pGls_tKHY<{YopAy2kEU&m>=))4JC^o#A!*qmxwh9p_L+Mg%4)NYBkS*!4AtMWV_m(z)sgq^ZCE}hny6Yc#n)N?)0"
        "%cSd!4Z5mNX{d)<9-HZ(>TVk5evwzR{Ha)I6Zwec=~#ADVo^M)zIhthUFs&RO0_;@vpqcNDVI7Q11n}dwVG?}IGwa!nB@<x5{~(pPbZC%C-CsZ"
        "XTk=Jn6VB2Ov@7S%%J(f1APagBafa=i}rG@XK41k#z{s`9sM<u7JXusEuZjkyq?^i?JIlabV{0aQm<(_1|l-c4y{t=oQT@A&_`CuD|52<PDBvz"
        "F+a1+#tc?n%UWCE*-!PHCe3rwe(*)F6NxNWbmTMH<Q<8`l%|udb?deFF(=2`md}b%hizKpNYqkUWuA??g&BlBVv*>n=->_6Pj+}m`X;6zbIL~G"
        "M7)eo`&LMqL71Y;u7v>ke<C_Vx}Ik34ci7=rQK;~dD3Xvfrpbbv=8J+X%RH|%*3u2vXwg-tCXR9I$yNn1b!GXly;$&wKc!CE3YV9*psoUsNsEK"
        "Nqd=Xv%WQAnP7>Yh%e>@?}%N{p7CwAf3&VVp!va<=F;EdoRVLK&SRGMrd|jZP81E{5f9))**IlKdB!R-1*FL~p%B~fBz=f1s954DO&Py~gVSje"
        "e@%h*MHmsHwDR?IZ6x&BQA-+gpDAQ-&GjJuAulF#6gy_`Kzz+0M}K8D{7^72>y5yKoqZr)WS_W6J5&B9a0qyk<4q2V5ofTTgjU5$z4d8-(b8+L"
        "WKc`S<UCzRTOO{R<3jdCJn%0oD!<}!A^NH~NnW1FH6laKf_a_O0(kB-p0dBhOIlw{a&4aKCdV<5eZ&Sfz*^QQ9CfPASAbOBB-V;i4Z}MxvN4vx"
        "SZB+{q7yh2Ys{cU|KTMb0uAh!*+H0Xp5e#SOk9W+Xd;e^U4m2b=P~0qI9<C^zlf!Y%#vrEVYX59pfwZ^u8A6`n6g{KOkM^fM2mAxZnB0vJb{=Q"
        "Z^~oj!^!+m(n?uOA2IEb=*pfG3@qP(b7i9bv_o1lbu9+xS|Ssjq4G0`HIvuWALauUr$kJ_?a|&*&BDTDc5~*z4PrKZdPic<f?36FnoDFHPud3}"
        "E*1o{u0fN3JAVtR;daHkrpo&>gKEc7`xO6!7FkG0r$ALCTXn5GZK)eI^;8j-B7kl2Rml=FdLq8;oh+dm9$mwoSzv$SzWlg2o8&1f9M{8a_OrSu"
        "wduOlmtf7X;9)8#N&v66Fas47Bsu#^e!=o!%Tcbe%HCUCr_>)FCKF&<N8ENF7jstxqf|XU;bCP$xUZhz*&2rUW^~c9T)XxaHjt{xsG4Ou;w3V}"
        "_4o)j6nj^V*=lDtL)P9`qNnnHDs>Nwq!5BRRv2ZJ<&5UEF3MEyV_@g1{uvJ|603))HLxPqf`{u#>H<Pao^7!PpaqVCL#)E0a|BNw7jS?@uD0kL"
        "dBu8(f}y@(b(zc-3q4fLbII9)NMj9b)aIYrcs6eFc`sj)6CLJ=DPWsZLPrsG5X)!T%P~6#C&$X;r%<Y;uU%VRDQ2p<>xkld3}~lRJ2$g)v+#L<"
        "Z^h5poNebsY!<AIa5%h&a^xDVM;rz#jbpH?Kx25fa1k+$i{of-Qys)$RyHT)5ZQwFGEvLaE9I)QPnmUJ{ineQ9tsY{K-aK$A`{_J;v~<wzUQJM"
        "7S<w9lDOBpcVX-)S@CAHrTvuQFtA~KMrzA3SXbCH_#5SH&1?)5JEO62T<{o5i5g@LpW*F-3RQGPk&*0JSf6sq`URh8)&yfaQue(1EaVXt-+UXX"
        "v#223IivV&iBOHwvogi<#hPShr>b@G7bg*Eq3qf;Q_;W@`HtscC#x4~+k*dHkK$~`MBT7vi7DV#{{U{$Bjyw9!+up&aL9FZl(C^MXgNA|Mz;9D"
        "pUHKkoSsTmwO%?}Z^MFxtNGNpc~vH8R98EqZ-$3eEQEcsK!;m-4n=2r$7I%E^=@zQsa@kQ7z10#N4#D16}r)9H_m-{aq*7ihm+N`Pfy%*^`mMy"
        "`oU*FS3s&K6@@IwtLi6<<5D=6KC|mM^#VnmU0?8k*<+?k`Xu9;f)3LeD*Akf@|>xs%fwzL^CXs*`iL&G9sr4}ZzuRrPO=iSqI2};*=nk{Rmbee"
        "PS#hG^;MphRYwUyC;``8oq9^Oab&HjlG~3$XQ?i*sbgA0FsIa6#o5n7I~-082hX4p4mmE?Jh`YRqUJaU?kZI|p-g0ha+BRH=E<3g1FN|LqCmtU"
        ")*FCG{OPmUjP_HF=CoXM;-HR|a|Wuwx_5Dwks0#2>o^%!7lj5>iFJePf==1i+tvcEq4N2>YNOdFLAgz~a;9UnbHN$fJG;%5%2}&H&Tv$p+0Pbg"
        "s*m+#IoBI)-nDS#I#TLF^2xf)0DH@;s*i$-=hklUkI!yqc-O^H&iFo`%C|mSa88uB$S`=uykyR{!pXB$ZSk^sCYxvAz`&Uifnd!U?Sa~?o4GG;"
        "onQ}RtZ=gRe5n(2a<;mH6A3iT=KKEx{1TYW",
    "azul/letras/G":
        "c-rNgZEqY`ww?cq(rt|sq9?4^b50FruIYk57!sR+go%k*95sv0A_C8KKwjL50$94gJ?mM!nv`VAmTXV*Ary;jR#%;~U)EmxrCL9%{%!TArfgRG"
        ")t^$cS^fL!Ppd~i`L)}<x;r@;$MJT@*Q1aB+D#{y<N3HA*LSz${}}ys`*92G?k-mAaompM-FUJ+-`)P9esyy4{cd-8vHImDb|;rlwe85(>)pwC"
        "_iVj>bvGWJj3=A%V)b<Q^HLulua9@z^|`ix8msUnS&p{jx4W0me&+VO<EJm5uh++?Yi<2Zcj~V3nQp$@>W{~Iy?gmV`H#Om-pbn7um1A=_y2J="
        "$ynRdukUtu<LQ%&i@$C!F3v7i&&IFb>@LrL^8PP>*nFeyc2AFQcjNQ3al8HM#g;F`f3lMlpKr(Q=HlY?i_;(9{oUQ=8wr`ezI;7C8PBcsXXEm<"
        "-j2H$<L$-8IDUC?ae4db??1Z#v+a2L`uKRfJ6gZQWas1Y<{T?Ndv>;6?{<Hj|F<+6$BT={<D>151X%y@`swayExYU9*K7GrUo*>S_tXEp`*wY_"
        "{mU0J=<UU7JXybQ_wmV_Z!W*uNWW*>?VGc4b9yp<d-YOEpN-#bSnI!O?XS1n&n_j*dv|aD{x5%gz7u5DKWM}C(dS0`f4QA^=ewPjv;ps4>-N*r"
        "*H8ZT9$p^p-n^1b+x1tzc0GRf_|=JTd3CZDe)&2dcb8Ab?cY9o`nY~?^UIf;f9%$`J6Q*vjS^#KT<$z$^X-%Mi?ZGR*l^#S{_u2sK95K1?fS88"
        "_7bo@+j@yu=9}Bs`tvgx?ag~;d%XMX&A2}Q>cu#|I6uF9a~ZqK1>ee9C%XUaXuG*QSwA@*AMKvLd-wC*`n&D1ApYW1JMN~VqwVu85PkTPA1~Lt"
        "_4$9=eY1Y~-rnciAHKdje||UCPjuzy)o!;rJNsJDy*zq6Dpa5Un_Q`z@5b$mXBQXmI&HVU+?CxaP&xZwpO0T|&*fKqFRSk`{_bvjw*5A*cV~I~"
        "MDBR|=99}ukDgqvf%Vgqvm>$FRt&LS-(Ft6JUV)OA}4IOLgM&eFVDyG*I&Lle*Cce^jy0?-EL2|`C@ga=u%Kf>D{<KIXf+9j+^z%|E?v@wpvMW"
        "-YR@=AANCH;`oPCiNF5*AKQOiK4;q#!s=wbF2~PLPO#p^#pc!HjS%~nKTAZ(ad|2M@@?FIx*c!V&%RlY$GeBGas2ns$CK}02|(xL$&>BwOkk2y"
        "MAP{fGRFZqU&uV0%g=Ww>+RyB$Cr;^ietY2!yne;lUrzF+$s(pZ&?ilUR->m`$uoT8;^FEyOZa}Xb|Igb#d|a_)52ohW+Qfc%wTXueX1VFS*66"
        "Cm!VP@ok8VqiE;N=4e#17<b2d@BD21>tpV}zd{me``t@X+v|0Z>iySOU;eQD?Doa>*>0zukNzxAh^+qQ&pUY~b`q;8s&=c*>Spz)7uDud{?(gi"
        ")9PQh>Gi7Fq)pbjvKcn@r!DjeTe5!LZ0dGX_nTV#4V$LgG}^v9e5Z|ax6ZfKrj>w_u#;GA+O+w1l%y@2cGz^)rfU$T>o#5T&x}CYUf;c5BxLH!"
        "rm6X}?>Bwk^us3Ao78Sn?-i;|Dw{O?W|^|SYnGG7oxhPxZt0iTS+BE=RQbExWSdIw%7l5?6iZXuP3bo!FX|2TW@tA<_p9X^`puA7Y{;8I8&*<S"
        "KO6Ryi|VSgn_7H_<K*0`w;A&ycvzUTov+PaE`+SB!XLG;Q41Hp(vEfA$0}N|F5b$v;~bJm2AQaq$!ZXmkiwU6BFFnW@1LANPvNjj%RL+dMO*s_"
        "uh#-)Eg;pr?&?pK802-b6(X>YpjUT>7VGtd2$n-Q?VRlLTJP4W37H$>w-yd9Uh3ktKv^ffn@Xshj1RvhbP;vUL4Lie1*keZ66(@?iugiVUAnk2"
        "9ei6C09jd)TBxgqoq9l4OTU=1sl+{1xT9aB4h@>>EsdljpfZ*S%fYWZlLA3kTZ43P2U|&nzI>GYjj-0#oz346<_l^7P{-Tat-;$S$3{?vk$_Ct"
        "UIO_T?*HbHa7}wS+U2)4XpPQBU}^ZxWnI`#XiD{i5-rj<-Nyt$({sp@y;kcxSmUs$B2qqWdZ{J+G~fr-f+@nH;7PkS0#k$GQwp&Jn>ciTuHv<<"
        "++<xNB5JZ}r70XbEd(^UzkSacO$S>y;+~IDrWv%9;L?bt8gWe{$TSMUW*8zB9Js_(0s*1v!Md%W)CxGr)>aB_F-of(){0VExw+Lntz6v7#ce}c"
        "aRjt-sxMcZw`3cq8ym1yu36yKE`9-aL~Hd+JlaBWU2kx;#I+Y0pz2oMYJ1~X?&-r3I@5+4_)sC=%4Mxw)=C1)rFdu+)vcnsO+y^0qHu1rL!p&t"
        "+DwY%wB9ats3-Tda!(7--XpD5fVQ%DD~q?oFY9BsVn=zU9pDN~5+r2)Y@M#EP^hb5-E2g4@<ONB?_`Uv=5JAIZMFfJUDH~_PNdtxw!Fp*%^|VA"
        "{q3`gkB&b>sLpAU#Lem9mtw!`4?jD3qU)PO0g$akJJfatnwWelb8aV}bbYd<mRi2)((?Lk5mWOMQonlz870aNIgiZukWD($d``yw&wHekm%HHX"
        "j*Ks7b4KCVLC7VfC&u*$hu)OSyP<I!>3-w4c(xm|UC>EZ%-G9PeMS1{6^Hp3bBDz36-YgXj=<J;R5v+%(F;L+R0hOBPXdt-dWCYYJAN7=AM;%="
        "q0l!*P)`byp%&ywx1STdmtBSI68RFbWprvViY-ajRwi0OxMvIfRuJ@x?Y?y>(l0e<^)WzsPwoee+qYqp5WJ^C9qM09*gY}QN9OPG8)%2d8yg&?"
        "H`P)W4O}YeWtm>6>4k2QO)nzqQ@W4Gk5DGT4Z4#(Ss_zI%eza}p}!()|5Bnr!CnCG3%B4hEm9)2^+V-cj54*1oYPWV#3sF<-w$2zP6`ZYfq`0H"
        "6_?79RJHFh&As?COj7N!+$3-7JCRzPB)Wx*lBtpMv5RW-!-^zo3z`U#ORzx#j6!|V#;mSY^0FhFxVVV=IdhS&5Ykc`UW2xhFqVWdQXoeXMv`r>"
        "h2_j7bS4pH5>Qef+?B{ix|eOVn@p5?J0i7#RV^!HB|08i2Ni!VE>ftR`p`&_fgIeTqy;+?mdz5y-ViETqrT&$RYxG~nCo{igx6S=5+iqSIVcHD"
        "b%3>lu@ASn-5@$Rq=;+VB=jVqCzbTU04euL4{Au_&QwBH6dCYXm>VFp4$CyS`AUNun>4uiT6E!kN=skbx@B|AD@nNpYe#RzOOr<Bi}}_HFbzB_"
        "`?pQ>P+B3dnky_W0Ojg^bz0X_huVu*+2QR3mFvnt6I^n==rVZk#T8j(%R8pBYEh=Kk?AIAh?fh8Lnq3rA(WiK;g@D}yq+np!9wk|*b*C{Q&y3k"
        "Dab@*P8?b5x9|4FL<J!M%H+b_xJ$~GxOL2BlxTm%M;RU4NEaDeP?y$*@oiPdK}ImeNABV^c^+?MtBTh$<(r}<i!QS`GHT$yTa4HD%eAC6N>t*M"
        "g|!HkU-X9UyU8V|%4K3+>dZyp)P6!PgEpez%K69H1LBH=ihHz0&TYKx90B%t4x2^L=3vWQDhH1jE_D=ldPS;hmo_mMO!J_PqKX2Zyp&6d>&qvo"
        "Vh_2%@0Y#bb>y%#REgJ7qgQdb6VOR0GjF1s`IsGxYgPR^jFp^Isu%>6C_PI3=>-OwlscN*?p;wzy^w(fEp>{Pu=&ZO=&~Yb6@>?im!|my8A{VH"
        "EKpEJaZ{8uO8e^yKCyRcA9`{KxJ0ZK#a2<ODZK7X*+twChpuu|Y38TQW5w#o1x1lIaC&f`UHa;y>xt5Lf7`6CH0=Ciz4`z1o1q0Y4Btk_h8z>$"
        "w9TBS9j7EzKlA@sT2R4Ehx#~V3$f|gly#`U#Y7@gz8i{5mmrWEm1ANsCdmC?l{vdy$)p8OfGsuykYRc4r0#E<eNl=wUV*Dv6SOyC6EUC?xM~Km"
        "*FRh4!Q4)F4uO)qtpTE?<(o3ne^Nmm022Cza~{;KnCRt=2YdRnrlb|6$rb+;M7w%s!2TeC3&h%zH&JE{u*HKm*#${x5a0T9@G2<O8g?{fjHsb6"
        "o+Bt6sHkZX{t0o}hm{2FnkGx&u6rIYQ0Gd*zQlXBe$-QL8QQ~RhStJk0uTL{>H|G;wOoLv)RGvA(w9cZ4Jh^N@2Cqygf?0bDi}&&s#!(|1Jyf|"
        "en!26bs=H5OF0-$d3c`V0<r_05kP`gQ$Ych@8duzAjb5Ax^q#gseh-iX`FYn?N=NGZWlS|eI*-$GWqWu#!I*$Fh|452Wfqv_2KZj6bC(+0M@ja"
        "054PX<H}?Z9@Jwz+Gw-iK{uv{z1yfj5kFgav*}H-3u6r-$08^CC(5bbK5SBsxA<+5nWk!SR^@#}#v`~`Fl$r?Hk5pYX-IictFT}7d#J^f$=M@C"
        "xYSG13x<F&sye*1985@g66L0aR&cNytw7W|<T!Mmd2+*el=g#Gk_j*^0#B~!>X}Ju4W2kMX<@7?Z?+QUH<Lz7j|v6Qgg_BheF%VnT}1dHOc?Mo"
        "c%+Y@T~JDl-x6C6ZWGhqDh||Q(#-Ylkoh|s`fcI4g5HzY+R`tti#=!c<h9n*qhG0&eANz6crj^oRqc+|v_MVgG-L{hWaHvmziS*Ug5%j8;mLgr"
        "TqzHzccDCrLO)o6L~5h2<M|JRdWuj6YwsL{IbAb-OKbf)grK==e_IA4Xgi+ES)bNpWS)wIYSjWzhneSr93^Jp3(&fIdeD2!uW9#q`f`7chnC6O"
        "9nQu19Gc;2Mj<qebaV7rxwFPgxs~&;W0Bq@NRXgcX%BS`zl_cfotQ^3S18PYTO;z`@+suJm)RbA_xR9xAH(8Np8qg%Cxvr3r~e*lps&(W)ZJHc"
        "D9h1T)S~)bGiz2JmLYmZgu1L}TqnVMp!p%;e^QxukDkvEw99BIkl8n3_TQ=)pO~mIZz$6+&It$RMN#T&9(lJ+siljUtzTvsAJhRL8l(pR9>VKA"
        "y->&#Azrgp<hs^-{N~EN@0X#N^}~kIDBO1yJ)g>8NU0%4&qzNprglHkOYA-|z#cx{b*Q8`>&?Ezf?je;?&2{Enii%7OrzW1rdlb6c8;in_S*wp"
        "KBR@7x%a?t=G@7Gh0gp<uf(jUF>aG?P7F4{GD;8O$5e4Jx31i6^#Of`mo?LC#=E`gB$<e#Bue$Ktx!@EDLg^p%U&*<f-?JuLTa$D5+gkZ&TSX~"
        "0TWndj>QPvhpur!&{|&~Ope`0wkBBPd$A4C;0}!sRrGvXNBgj@r+dFCho@98tybglvsFl8R~p;0ptJWZs(YZBMKnC(gQb{>NW#o8TiP+<Cqj8l"
        "x=?BI=ViJFx7CJYV$jbxH5)imKmBSzCg$=;Tm|Qc#D?FpDemA{vVj{$SHSm~kazK^gD-`f`9M#<w8kElYa1}jV;8DcE_ZZ=kuuRBzviWM@OBvs"
        "{<>m0Lmbr*Pd1Vb590cRNU4qbgk$iQX?f4CwMKsIYlUq4b^#Wd!9|Q3A0A^!(B#M6&YMO<_D9EZ^WglpUPucF^6)k{?MIFz4*F-N*E|f!QSkTf"
        "S_okXn68ZHb8Jf2mfH|BcM)$60FDMmji8~{%3X@uk$Vw3qII!B#x*iw?gQu4-kCatr+4|mFoBe%AukM8bN|srbLOKcpq^(oY?gQ?%!FJbIS2hj"
        "VRR@en7;D_f#(yITLfnIJVk2rj}FR~nAy~Bktj%$A8SW9D3AJKbT*G>Sih<Ls0ni#5X0g}>cRf4!WruP0BtZC=kamIEr5+jsWhQWZSl5VA37|3"
        "e?QP+q58c_QQHjdeOpBLmWjab{lkMqUgm*`G#?(UmXcZnY&p0n4i5*mFH)_@wj6)t?ex={7CJ9rP?&hv{@ltz$Dcbsq;IKXct8P=n5}od9C5QB"
        "!}HBWrOs~1<4m;XVTDpJJ?_%yW>3ajr^oxPhVGre--j9QDsR_nxwWbVFEHE|(o0+aY>oSK>RKn($?c(`C_G*Am_0eTOB<zdVzl0vtK*1H{cwc-"
        "F6DJyvDR(4y!0H+M`4Yl^uSpY_ghWeU+_41b-EH$@-dM1Z<`l99A3TVj1pqi_>BJN&A5tBigZ3P+@EMOC)C2O&R6m9rSge-v)ZowFiw2rGx~o!"
        "uU3AHJyhOEth3s&5k%elOy{lR!&yGjZ&vG-KU^?WEW;C0-=ruW>e^?d!6j#?S>sIhT|9kI&h?q{uD~P^PH@RkBMpyGWfFf}Yp6S)kq$3em@+D^"
        "X_n13ZmGSF@VWYqGtA{Jp!i3h-S(#!o60A&)mOSid^0p?1(B~VR?9VBSnsj0Pk8SpcCvg;?=$VgCEiHDy+2`Dn*QNL@re}TdJYozNZhYi{+z>N"
        "Pn;mn`SW;jqO)cE8OP<4#pF6Ow3a2s!h9BOh=qm6)n68Q!@{EO)qgB7YAue4{9f(WZc%}Bkhrt0@`D}1mAN^b(D=hA9?W2f@aPl2@xe3o(moUN"
        "^6aq-+ll&D|5LKidxou4U#*Tf!?QHIK*j&+WLemkXrywF8GOPsx7FWuPtSATI8%)2L6kf6z0VARazSt~9(Y2>x<tazXP>Db7LH4rw@(n7)4%F}"
        "xT&5@!(RPYH|+H>urlmh{nP6verkXc?<)NCah82Q_0zCV`Zwv5dYn;q(ly=O&BOk>T+cT*`cP$+w2JOkA+H%`rOzVn%T&+xtd4KbYn{<EdCi`6"
        "pRP}N*6ZTemCVHJ!ZkWSbB%Deze1d@pSV8m)oNN<!Ht{=*`}GhB%i*frc9-~>bO^O>hq{mx$&2-FL_4hsWekFrO>*vgp(x?nY(({j<IiN*&55H"
        "8M9{WsoGcj<!80u&z*Fa6?56AdAhlg#kB9$giYiuZFEz4_gQvJ`-=0}T$#PnzrF2NVeR67R}*%&h2@uldy;)oNglmt*}{^OEl}CEdJh{~T3IMn"
        "Q-j6CbCY~sNjAxuXI@<wBr5XgUcS3YI$ugR>8^gt_C-oMTOo5dmkCLx8SCP4Ff#}TdmY2xR+WzScrunM+g2J08(OQG7Tbok6SB!e?2b&@9V^&%"
        "()PN!Ze&j|Aiqsz?u@+(%h(##m3(_8JG1+>(5L6aWv}yMtr<Tc^A#dZI-}d<YwVWrexQA7knO5N->KM2dpsvQ=p)Kg8PZhHZkqj5s{@%Ed!bBM"
        "(^VH9lx60ubtJ)zzmQNe&)0a|7UpW%Uoty*l2K|j?6FT#PuFmuS<$NVbX~6G>A2=vlIp3rC7XzaDqd?ZdBgsaCD3asyxv#VeZpdUAygl2w)L(H"
        "UK6gg_g=9H+VxK!$NCFmEA+jVwpZPCgC1Z*{*l<ohy5kL{73|8Qd7_!W&o>$K9_VA=<T#lGdqG3@|0p<2uB@=M{7wc3ui|qzk76;^_gC-?1)aJ"
        "aEvtICk3Kx|Gl~Bx`CIj8?KjUXDr|=Q^>9riy{D2H*gxrMLYRgeqs-6G!5pf+{_dH7gsEnoMv>HW@HFoWH6(@kffiCDEU}-RRC8uX)J%o+Kz&R"
        "Y_JwF+gmHk>2<J?BC#SmGguR9w25%0Yl%1MCr;a&(<<cAYk5g4H?gvqWkx&8Y@F+J6nhXZ%Opo=5jLcaVsj#*vFf#b2hwmmI~t|p`MAS!Hr`QD"
        "cs*aw8H^U=4fz|q;CzvgM|PH8Tz}Q^j(Hf1=$$J#U)aVMtWD%{efG*X6&_HeH6RbHE0!w|a#MjjutRJpLL2K2&+B@xUvb}_`?aR+pna{oW9e!V"
        "%NF6bT;mW~1`O{(IP3zqk*&mvw&&gv(HSlBgXAF#88aY+sKj}21KtoSn#eWWgQu{wG%aZDcPoOuj~pZkxgJ0Hbve8SUD`#`P7Petk*~B$nZh^X"
        "G_#LnsBVO7={s?!y@u^&qieAbOd`+E_z3>5g%y}0OIJ7_D@m)p*^KC(VI=sH_$Bfp%S^`lus7G;U@<(KoTJ3F<UU=29A-aEg7uuc$gr|fhhA7+"
        "snHx|q@|lZJceF))*4yAy)qaw%QG|lFILg&u)Do)zlC;KC0;99VS8Ck>#H8PF*oa#RyWSIDyT+J=jB<N&HKu6s+gfVz^B(U!3gsSnR{{~S|i!M"
        ";wLODDJ%0>a>l7_H(87f2=6)n5*ZB{!S8aVa+-7#H&9DZzleFLYNUm2*ti0jU2DORjWed}4SlMVofB1o{HQgg4OzH>abaLHOu--4H(?F*WsgN)"
        "&{t*W4k70Tj<U`7U|YH>4)(?m6^ryWR`Ha|fjvBz75CIBAk&%9C|h3hGeuTpN4UY<G0(Q<;5vhxPJ|NYOMWM_FZ|<trzj+>6zRzs1lvi{o3vCN"
        "o$D(qOmiA2RkY1y7)JzpB@lI^3*k1M=~$DUue!)!Fo6-(nPZ8aJ<{o3Gm;}*zNZpkRVpHoO3h%FgC$^8Di+yA5s~mW*AK}#aqqfowr64KJ$W%J"
        ")*SUS+yVy0CSoY?Nlq45Cp>NraovI&U>~8S1WzXG;TV?8VB*RaHm~lpk>`45M$SV<6A#1n)MH`*Us)^zdA37#cuaPaH(VXV8<O8=8gj81#?c@y"
        "qFSuNlJeDoCuSIc*uIi;4*qo=GKYskl4-8?RLicrDymAVceJLKZj<v163Q-cnyVVJ3uvF52b}@ILc*$Mbgfxj<&~)3L3)vw?FBI}UV~ZCh5YDB"
        "6~+bg&VoqQ`KNtVmaN^lDvNyUDl24b9WSc78}_CC?;7_YuDz4vkvJv}u86UQs&J`!6eB_)75fAw)UHLyN3cpK?aetI75=qrG1poZ>yuTk%)`M@"
        "L>TNJc^ZD%yKbjq;U`@Z^*?#i_PpVKBsbn&yU@$H5;J$frM;t`EP}6Z_SC7|BRnJ|Cnu6Uh>bn*I<wY1Id&uivV+y$F*!BXtJp8Wx@hE_s!Z)J"
        "fWL_&7{nSik>#%3WsqI43N;=vLXL(duu?9w*G`pfo`PkFvetD-a!t}jCt^<_1t_|5WIOxFCQJ4a#<l-U-Uv-W!VOt6!KP#pq;gH6`xJ{4QB3th"
        "W$f(cp45GsY{6QSdsuok>KJ(A%AHy+!J)xE?h88CnZ<}IC5kIz)-2-g$u%x|nX4PeX@T9{Dd_si7&q@lH?b#=V0~V@I+|Rsx;J!{M@HEbzwV1?"
        "FtJ1{Oc4F%p4<tG!*zT2YUBmIhC`c0FZ;s1bLoP$-1E7HnU@~FxQj3BZj`t$zoMt8U^iBt%n+bk9dqL>09I%4*~8um6gjiIijJ-UyhgP(z{l<_"
        "oJW%R&}=|83SNnon*`5IibLibW^cHCA9?)RGLT*A=FJ$c;I3hs##KUv&#wcAt}vq?LT;F?H>2*6kcu#2A6Ef;v)1e?C^`EisyH*S(C$7Z5lz`u"
        "G?5#1a7+Zq(Zp=KcRw2yxHBpBhHLD~HFlSlYLSc{IbKmiYmz{vd)c&P!wFOq@4dS+`d!<+asQ6K)V`js6uK_q-knHP>{O1RPK<RO`LuE+<L)eK"
        "7kV@~1MX9lxf-{G?%=h!JG(jh_$&7SpeyRh@N!I|h%oYqd)3f=Pu4XT6<81sftTPdXZecP<dthP6z`Ky;|j1rv?@CrSE@g|9GxavaU!~AWn6db"
        "bPyGYB_l-6P406w31Q0Qd<3(_Oa+u(8F60U6=T#N5l2`V4%+YIO5zNRA#r3?P!;tE{a<K(1qW7GCu&eM#4_w18G;G{B+)ri8zA!pIe2D6<_3+h"
        "8`gA&Dj<PZ_9d40+{Ar7)sW{^u86wMebJ5QTAq722VA?FcXim9PZAlHSr>U6tq&87eau^C&s!$X6K-IKJ-pn+9BFpPoMS$arg`bvll%IaoMMie"
        "N*8lH>X?{$fB;2@D@f}I13QmX?Hi4*4w$OU6Hx+VW_RCIr=ADWwYiTYny4GEqGvHb(G|g)WCZ!Wf|>c786A^7G}ya3ogBH^rMQ~%{LK7NU{(+!"
        "Pr1{l>j#H)f|@%SwQvG8t$aCS0pzBipdw<Y-jyFd;a;+VeYIbvVVya7??|6R)*G!!O$&37kCItAx%VU%C3EQ))?^pDJzT~734adG64X&xW42}d"
        "PkO=jv*%7j%wAll6?bh+P??a#43eCcqL-?ir`+>jI|i9cP_5C$46d3dOBQwYweyjyXuW4!MK-KlBPCZmM5=31*u*_4IkH(89(%e5nLX#BMs`Q$"
        "iOp1^PABS_xx$R@^*j-Zi3k-8_q)EDJj<Fq<eFXGX_DZ+VqUsN&+R(Ty5Ukhy-ZhNX32`yRM}KGS4J~&;VGhX3spXR>s~B@gzRYq`N9>5XJ@Wg"
        "r>HSzCZh^>S2)RiSwyktbxck=*9c_rbm%e23t|b^hcgjG{)Me?ZphbI81@DazE^uYLL29}WIhqTu$d=3#Wg@-l9N3>i^w+bnPD}FDEJZl#SEN`"
        ";MhqqlW;A~43xTPa-7mbxi3~8o)=D*P0ZEBGqhqh#*a-fp6CAyD@Ml>`L}edH~$B<U(EX",
    "yandere/limpo/P":
        "c-n<o!IJE#5&V^jKFbkMAO!DM-tGa>^vMT@!+Uc0-<_GLr%|iNo*k*x2&k&8tSsj3zi<D%{qk|SwcD@YmfOE>ziwar`QtBJbNJ)0dk!7<M<^QE"
        "p7-atzrUVcn&vyrjJi+bu72Lf*>fgWea%193*AefmbuB5dHnuvcz)~a)4At}**PRw89Pk-yT|O}G~Z8Q*Xh~6BKRKL&(E-v-!13ICCcHiouS5@"
        "$9u$O+TYLd-OtbGneHtDyiK1mo@ctpyy}&!lUM0;>?hi|XLPvx=l$E;^)hpis!em+6SsNfEuZbRwxlP$N1op@JnoZSZ|_-sW^T+IJbCV0-e~>3"
        "i#zA$Y}@uTKflK(ez-RI=Pzu?mn`m|5jnB2e$MFWxlYx$p9t;ZD{Tj?_aD;iC(zov^GEv2X9tcH_G#u^fZ@64+YbJ7_=hL=OFG);wLXn}*RLNU"
        "ThDa;*0(f0*LRA}r7=JIX}4gX%Xyw}GqLw42HzI1iXGky-13D`bM)G+jJtawJ=5(}=J_1UIqER`cAtFqpYCtM=+Bg#rSBun!<2>fy^YKTZu>iP"
        "XXH<4+`rC=e`{kitUqaJx^$xO11;*s(fg%v=K1?e*X9CoGqJ-|MB&}K-(QJ2?)y{I&H$YhcJ_a}lv0`s|I%mY5v!Nj{W+rV`!<cQ?<l=+yWY=!"
        "9-=Wtnr9#4*AEJ^O(4#)erX*idF@k3@x0qxE&fpJNA<)@t=QShoa|53nbqrbFlz5dk1(rO|C&UgPQB=H5p_SI>n|LSpQ|L4Phfp4ZFd&8x4Zx0"
        "R5;g4zIeM|+FE->TFRyF?~~X*-nrxR#Hsy#2fLm+?w{J%$3wEapk$XyS|_ji^c+67t>a|XKi71qUz3Y%3hDmCLG5wr&U1SDM4<A&4u1#V!~5a&"
        "DCcq}-}Nt(GbxX5bkX`TUg~YRJ#N2#yXEztUu+4>x@=3qf8H-XEckQDr^V;R++u!lKmKR7Sio}3#^h}=+{=PLv+x`OcMEX|>k{y_EYUA9EOA|8"
        "y6hCUCFW&y++sCuxGvt7HOjSh<*y}v$G#b!t{5##@=FR!T2FhWw4|(nHe0s1Y-!oBE7rLsdv43$qWuF6=C~jLyvKc8GJx<)2}_CJTNXI56xhWo"
        "hb<g}b1Rp7w=Jn~HNI@X(`CesPwc)a96BtMLIiJtsyF(9@AkCejR6C7+&5e>6qpRm0e~4VLz2C)$$fnD0h@*Lx+2CSatD0*4Hp3Qgp&(bqLi6V"
        "5AZzDV^AItS{4@Tu`AXALJtgmoGu2pVV`Y1E{p+D&)|Td&!h~-3dR7S2ZA0D5^=!iOX4Hbd)SGhi3g+xNDYu0AT{7=4r3sXfr|z*8t7o8Bl$?q"
        "0W||wM#>Q>jsq<NS{8_?0W+FnT${`pz%qnpGz*{%R5WnWz&wUwfXi0wK}wKpzz9X8?|PqbIoM77j=711#2mn6Ab=_N`rwKbhQ-YUo&hl14okAY"
        "F<w~7F+pR;vpdE)MuLj;mRVmIE=-{nCCrKlTv&dEUooe!0#SJYG!W45?H#_O5JAuYfCIb@tWbh{m<<3s0PFy;13(P`JBXqIaFgtK*i=Ud4|}oN"
        "QSKp--B>HSV`j+17QprZna|%gG!Eau)BvW2$bFy^c(wAAijibCFbBky^+eoB8%#keLgFW;APoU&2uMS~)BwPPUtbrBKLGduumi1|FblvsWPV}_"
        "h|67o@2FRhI7z!ksIuz$E3~;9i}?Y{g+d$rq{IOYQ6VqU+1Nq>MC2kO7sL<oMaK!{&*ip5jsNDCkG~QnE>X~UV$D&vep>L;FRMlB$=}S>AxQZa"
        "s5=sCphTY*R0i_$f45|@K#oQ|ho_7RBWa1{@ABg(rUFw$VoUmA_aqqwRsa(!gL*;MHUg^XwQ;t?SeDcxcPyEeP9tZ~ouYp9wljpMsD*gP5=CB6"
        "#@?j?gt1V?Xb!RiGS#x;*$0U_o1tC-e)bLZ4x|0q4!fwLrz(>+ROu+`wxL5|P#6ptLOVpzqc8dxR4ATmM6sods~@H~9}s>U@&uDj2t~om)J9Yw"
        "DIWSwVaHbK&~j-vmQaq+5&gz7ya&LZ0-Y&pSd%x2o6G{tmr2Yoo6ZLANHK9LJR(pRZD=DvHE`QFiK&-%0~G*g*wWDTjDVAlx`_X1QAW7zi70$A"
        "!joih==Y}Zv?lst7gV*F4*jN9Q(Z|3GCmzj%c~5nXRiZXMwsYNQcrq?m?ruHE&~w_a2enly<$}#P}|#{3Z93Wi=xN%9Md>i!Hp@=qcaVI;)9ha"
        "B-t-OR4WutiX@8@@<v1t@gDp*UxA5;>q}TAd;CP@7;Btr^|W|2j3K2`0bN7L4rc<7Ym|2Grb7k3M;_#C#6DZ&GesBJ2S`EyV*~IG>(gQ&Racf*"
        "Sc`OAVuKg(Vd!`oX2DeHC?RLB0qkL0kB&wC#(M&xxuavSVtKgHY4uPMjE-KczQOZFpfCj>ABvaY@yV2<z|Dj@#hd!)j?b6YQz+OiqN8r(B#HYr"
        "tU<s30sa2XBg}0a&Tk3?W%cLsn+*LPjy(CssA13H*I)8Cop)jgdTC=#Nn8VIi%G-b*y_$<_z*LPk?Gg)%CogBpnKouKNI*8Tdms4m-(d`Ut+^m"
        "8=5=$=J=B5BE@6=u*Nk>2N@09$9R&{%kb_B1tBJ{m+{!pb3<U9#)jL;L%I)^#I)(<Ikt9F+r<e{FVC^9H%U%RiY=UC3vT2pCdC%~`%50z;-(;i"
        "U0#C1aZ?cCnVKDbLSN&iAVNI3vfp%4jhhk#&6;24n_5oX6k$At??@gVD1w5Br|{jAC4+FWT>NDCSwXB%HpZI-F=n~HK9joMR0}bihHW0^Y(=%6"
        "(izfC`WmyMT2CQ6;z99S-Jh(K`gi=Fx71Q94fFHXLkn#K2dpNy_04MM^IFl6I=qNb+v>ZXtH#0W(C`*_9By4o5RtT*$GX@Pero6Q8fm3=+#5!?"
        "TgPT7_~h1FU=y}7c1T->BXNgS?ACO5v>Q7uCMR1-c9VRIcm|K;8?0=-_R{wHaI%7VSPPM_`JSsahku<yjEs1Xz0zVzxfa)wo*Vq?#cc*Zb7|G?"
        "5ZL5uZw_md-eR<*f>>Ahqo_yhPRP)Dyk~mO$Y3Rwv_}+SZs{SPfrMdBZ|$D(k3L4^X$3pO`;JvyM;z`93*Pe!Y{F_r#6%YVyxK~_9w{R}9J~7i"
        "KMgT3gTR?yF&CMLMH7;Y5wU5vMjY^>9{$u0O6OYhUhnp3&EcNz*5l)`$L2b$u2{HrW`}t!ZjX#hm=Kw~<vkKRj=&%604oWW;b+YW(c+$zP2>Wx"
        "MEbMR|CX!#91I-y%sq=TQW4>|=MLE8?OLO)RY)4Y=PJ)1z!{k$kLWiLe$aEQK|Z!jd|(&%)WjTMoujaVC%_-^6aP9G9{0*!m<7yde&tDmzsi0i"
        "+j$>55MkB@t0BP)vSy8;trgFW*(Bc@^1N3)%Th~wZSA2fphhE}AF2h^A2>r^SWAe#10_}y;@E(UI74oLqs;XRU%9j5k|!Kz6uhINGgr1mn?!nz"
        "#C{+Nv@@B5dm?+7O?r+RjI8cPPdoFtN8kXP@)S1swnu=~H{iS>udu>M#eb~HtWMS(P>YHPoGlH0Bvd82i#6aCxW{M2hN~KDTxhc@jo8xXgxcOv"
        "p(agY-GJd8Ks2(AS#!`M`U&mgGjwIMT(L){#%$z|JkdyJuBblX_Lu|S5GCxEn3*hfLdAitz6Vwv^3lLg@)B`5a1%%((MZRR_z@%aEr}jl6dN5!"
        "#iZ1Mb?nFj7Tj6&sAAe53aolWR)BdYyAdz2V-&18RC*rKMJlPoA3V|(W}OJ<O0TM7=wLrAR{GDnBWf$sj;z(@Hq|mB0~!w&Gf-t*P!&hUaV>TR"
        "m+n+SX)?2eTsUee3bXPquEH;TV_9P!t8<sf_(zS3NO7Pi{}oXdE1-_R*2uavc$H<B*4wzFjvc*vv^zKlRY}zDQ8mz$COz-e)n27k4{7Oxh_k~G"
        "+qE)YZcH9H@fcinteXuxQ874Tb@VP^1v~5#RH;b4>dY9J0*=v6gC4?%NL?f@<SA&49740f1C2v5`HY#!3u`bmD&akoAIvSfl#|LLN%W959?-mk"
        "DpC|=5_L0DLr@K!`>?u&KYO3loNNRhnH>;#0}WI&;wLK*7myZWM2N~G<wKTH{qQrh^Uzx$%;&^fX2(0cFj<j4qar(5#CoH4l26jB2fLKAh2A5D"
        "OjIXUN=8iT5wOXMmbNqdjnzuu&~DKCJN-x9F>kDlb#(rw+8L({$LQEnn0;ghwS?z9GE<UbQFlS-H@-!Fkr~!FvKE;&y;ZFzM`p5CXp4E0y+p;z"
        "Rk`o14(gOROx3kbCk`9}Gvkw1Q90qcyuuC~@0C^4EB(YCU{_b~5Yr+RX047t>cXlOu$`KJ?;7dc7rllmnt3Ln-}FRhn5^^0I6t(JS1J&c+F14K"
        "`>J#F@lMW&sqC(u`cDRdlR&6SZPop&dT7*%1=*ujosOD1psB|t^)he<Q6=@Vp;1-*Osq2C)7WLyUre2)l5ZPocBl&1B9rVRj&al9<0N3rL67VX"
        "Ww0%?15^|KtXlftM)&6`DN<+0*=aEj#YPQADv7kWvD>3=6H(@w4%(h{J`t+wQ<*)Er%L3m>ih`KvGREC&{+(1!M)o!p=H%SPoZFVOH|HytfVG$"
        "H)0*y=$tDeCcmVS?7TWV!EWD&R;V`d)Vnm3-IJO_Bx9$xK@}4f2iH^C*k7nxopnJi4T=)oikutjRMm)@c5OVvjGBcXs<o&dOGPbgK{}@(T3F*-"
        "ss~hsb*~x>=nhn1)fD5ZNoSvXW=w_Lwyd*y%(wsi7bV4FTm",
    "yandere/limpo/M":
        "c-qyQ&2sBVc7$K0Lu*b%q5jdYGM)tpf-5f^4twSByF0%uPyz|EZ}-?6O9BKIfU5JGCr|0#|N8p(uis<1e63%<=Y0A4kFVdqetZ7<m;a2VXP=AD"
        "^>A*db2&Ue&gr*5`Z_%LJ@KulP3L<GhwJ(0I&9C+jAb7q(=wJlJd<B%o^BqAhx6p~hZW=PkHkNUd_BBW4i?#-$G@Miufk4;C#U;ihITN(?VZ`i"
        "$oDh%SJ}dHn0Y$La2QY12PJ1uH}}JIM|-x18ZVZwC*>{re0@JpI4GHpMmZ`Lo<r>IGlzFWd~X5_bTq+p6g}TPTjcv*d06MD&x@tLb=Dg5Ddvu`"
        "Ti)sU61D5$JUs`_W9E5%wQ}qy-&p5)cxZXZ_BL4J=Ky&h`crw>VC2*zHg>t%b6Ag&@0AZyr1qSTdj9&*{(G%-7@rPn9X;Ujd4BKTrwExo*kC>-"
        ";fsZ^_xr5rw?m4q&#~|}3+_KY*=@MKkMmSNq;Wjh<lE10LF#t0<a&~AI?47Sr(!=vTzj>=vdKfs$x`2MwhwaDAB)V6_W2-vc**~7{qL{2FxB@+"
        "k&Y;~{TemmF|U`0JjZf*oZ;DOQ+~+y7IBXD9s16r)+|qz$3Z!VN07Z$FuWSDzZmT~tcOy&>24<os;Al7DeU4YT=H|Nc$wit!iVj(Bp(xX`s9@G"
        "Bl%oklV^8Cd$r~F`u%<AO}7&;w-fZPr)Q?aIlgK$K;x-?*XN?~;*)$TxQE1y%PZXV^6va1;q7ofg3R?5G>))5rL*PY{Z*py0dkJ??a8CJQ^{=a"
        "dC{KU?PSX{Pi-gIZtvmqDNn-tcaM~CFGuCz+vN~D_g4V!=aRg>vEp>fjuTKEiBWv9@i%;Z6R+pEIl}#GsXG#q7h8Ucq2*+=^4<^ge2VXQu+w^="
        "MtejKfO}`64;{jEW)f$-Egzuf#KgjOg0k(D5+{Zh>W5Av9nRrHhf_~%Fup>}k<(1&1hcn;8Rs`<Jo5kFPJwfMw($!%++JaRo=;`xQ2n0RS2{I_"
        "=>(6{0kGR)p8NANZ~4+Ob<YsDp6qlzrPMKy%eg8nzecsGpQ`G7i133c2MO-Wdu$EUsUxfhp^rIoAkcfhAE<Ue*W!B0wdK@A)DJ<vo!oyr*Mnyx"
        "z9X(L>u)C#H2;vhq4935;~vB9xdHkfIfm0Y*y88l`Ih9EK<#~Hil;W`3HOg)U4Dq#`r9er=IuQ@ed4jl99U2JHhn0n%k%T!A|Ckg$8DT5M5lu("
        "?}zjDzLY$b@$$YmNXLSC`|W6_=hphuuE<NHd40Dz@lsvZQ<Samvv=Q8il^K-ZzG+ynx5LJ?Zgm2Y-2pNG51redi}uNu7@nyJ~W8SZ{OY4k$Jph"
        "u%F=c+ZO4xxA(Nq_kLUEwRw8Mp8E;I%ApX16KB4iu;+Fvsz<4g8!g+3)%VwuH@~#Q&vtxjVc*7k`omqa^^{xfMA?qQhYuy_w3`uMsQV`(dk)_h"
        "4p9DZS1o)XkNxEIPrE4hca-|=w(%*D_C31Yt-pO;zV2VY|2<s(_<Op<OS)to<x(&0(l7HR{L|l4&?M93pX?uf?3}fU9^)lyxqONG*e@wulGfJJ"
        "<u9(1>Ls;HnlEXx>|?1su}=0PQ)48~{%M!2pMELfQsSlLOZl@4mU=1eQoK+NOjaX5d`v8&)le^AYLOfo(|~?zz0`K8Gn%$|Y3b5_y=2p~?b7B;"
        "N2?w$Jzsjgbos>V&Qe_8^W+Z}VoqM$GR^riS5}^9xdB(m3_%Zs@+%#uz#%<?UX=@{NosLfbhL3fvzXSH<j6@D_NDal@>6KzkiL`b?Z<gebIQ$="
        "{5;9gMbgM|AA=|H_>3A;x>P<$J&s)txp6plXgtZMlbp(BnS43PyOZ4e^PAw)cpYJZ*W{{6-kDgSv2K1Ni<csfG<O@q$Uj)3ai`nM`pG}bcKw#?"
        "rk*SgkwNh5@y=bnD%VZ8Y?cHwc2$7LOA#;0o0usEQl(3R7|w|pCl0+ap-$3~v9knm21LHeHN|8^RtXSEIXNoEqNC~1qFOAnn0yjb9rtDYm^D2K"
        "q(5~<89ibJp3Qm(m2jZuJBcOrEt+CU){SLkAGV+EL=qwFho-MUfR>dPqAVNbg(yQu1yi(@Nm?DUXjC3V*)O7s4{}<f$c~X1WDeOgDrn-|&!TCr"
        "q-;oGIFjJ$fYDTl8sS9(IFgbi1*Qszr8K>!Ou&nlNV062_^c^qg>eYJ6qEif3#Z66Zq?`Aaw#co(>chJa4!L6U|DiR4Jey!x`bGgF3Ax|jzFBm"
        "bY5;>zHr2G_;dRCd^)rg^8#m8&ng#EEr!$j24b~}ES2P&L?W<KGulbcBugfHOENXkSWn7ZsUO$d<wNdX4xii4GxBBv*MKv5Gs%ldCeQL%md7}!"
        "=e!KrXThy9B~eXyF#|q$bmU=H?quajp73t5<Qce@ZL{o@V?4-lu%YjR;+is2On~@Kgk*U&rva;3xsy|Rg$(&P%cnUJRhZ8ph<LcH?FgltO0$f&"
        "m1a3tOG|mgA=p<>WeJm&RhbAajA?bHPbSrqC(FvBOxcn5vOJZwTy7wj9%=an&C32;&$jMNnE41OsWg%fL|Smd`iCV5!z}k@Wkc@N(C$Rdyi2AK"
        "a+rFahIHxswa60^ZXWr-f(55O)p{_)B}g_ca(4+v+9K~xF0cA2fwgzr;et+$<B`aVdRmhd`TFM|2UKiiX|4+<l>*4y{C*+*6%~0vLW$3wEV1}p"
        "N6nJ^J9S3YYqFbw-{Dm`2}(e$Fnv*2l!T)5SlJ~nTf*!KI3yJ^sLqvP@B9!ed;W)18LBeeI1R`xLV}`rDMEt+pV1U>8U=8H*vN%hM<LO%oM4y)"
        "Wg?Il15+wNP8S8@p88*RDTnP!-KBrnllx3F4I2&#^}J%LH0}-5Esc65POd{MDQv`Abu=G8fO$R&DA3Ik%RGd1Qa*0ayMTi7su-#PGKPQ%z_qH5"
        "@;^aW0Jm6-*EI~R&bwVI<Wz;TLN260_{ZhzDu(>G>GJ>O2VR!^Q!YC(n;np86kH-a4qBZ4kC#q;Uz#kCQH^AKwQ}aifhAy;zyRi(2_#70|9*9-"
        "#AH@D4ba~kjCtq&)ntF~H`1f`aIF_4Hu6Uy{Lihe`0ma@#l5(lf?BI7TwyX)|05waL*L0bCCb<BGIvvQ>L)xT{B=>xt~1a#xxJE(Xo$K{5<6xv"
        "XPJTO#;?2|Wfv~SA3-PVWzxyZ0B-#&;^6=6K94A1#yoJL?o{2DnCzhWGCX3&m5k(rdrc5UW$aX^AI1))Mont1py)5iWOh!mEi_4a^e=5b1WL(|"
        ")%)Hvn3|VyU>IPC&SeHDd9RuS#xMXBUN>ku^{4&$yrs#G)3+lWnS&V1S{$?u(M_^ur$?qqR_%$h!#LpRWxv)t@^GYLkb36qdY*;|LX3{G_Alj%"
        "7(DKMV%ZPPhfmzr1UFex{(+rDS|_YQzd(0Ou~)5%4dkKP^l_+ONA!_ZV~4u-!K|^WeH-0=6;R_>MohsCZ<2_Z2P7zuwim9KpxSUj;64C;8dF@R"
        "2|kxx76x^1J9lQ^0lu89%;QKhcw$>(Z&*`um;GnlOG^%yAH>P2VV3Lz)?V$-l=qcN*rj?j4i7dT&y3#V?2*8roA*sB^jx>=pMw#2C^V%G4m!$4"
        "Gbg6uOAUU^XR7eNdQU%+pc4lTAbeI_ifa9Ie})kOL7EH7H&Y@0Y}&fXh~8eA9w?UstQ+10b2oHBK(hOfFcv*F5*9GN5cxs;Nhm0y`$dR-`g4NO"
        "T+=@QWbiW_3%jSt30`O%DRsGx4rF(3&M=N?XC1m<+Aa-r9iE&9dCUVEnZ~;jjdGD8_U%^{Gs|57d2w$^?Hh>^2Tg`9X8~L`qzvh3!1^G4mJ-Sp"
        "eh!mCDDfPvs}DIe^X^P3clporp8#YwRVrjYo7$VGJMyTaZERyzdlb$b+ThD!m=%~Q@_B(_Lhu}~{GNCA$$p2Pr;7`tL(ohm{$VbZ$YZlpw4^bI"
        "yE3Mz1{Ras$!vZyaT)9vnV!3goh7H{@`a4pxJ_1-W-*RN!|b5s^v6QEIMRUmfXK5wSv*;pMxRpT+EPsPO63@!RwQbvWfw^zD}=_O$6GKrE{gv`"
        "vp&Z`)5hM1vkYwXW9`hgIJ~*1{cs(9;E*>y@-t@byATEEO!OoZCM=4bGUxq}j5FJ)eV9`+Rhkj3tstpZHTg4D43`5Sz?~)S#`vlTsnbKmDg*p&"
        "5`+IYG5Ei;Q}K2Do5GipgYAj*kIUb|zn7bAjMY-ODI<Ly|L(?{z;*V`c)U5?zKr9wG~aB;o6&0mv%xpd0?Bo?M&GnR{96o$U4|G|1bmIndxqKb"
        "^3#3VhZDn8+A$oD!)#Yg9!^gSuV2pZS}n5J&Uk108s@Jo4Azd}>1#9>!K1sBeg1L-S?kR36kcsoN%%JT<}T}eXIOr=2LSQ!1u9#{t#~*cRA6gj"
        "_QKOc%D`|VC_G$_!{Xm<$Wx!(u;``?S^JRZ*+&u<^s6>3wPZ|~d55hBoX-BxX+ohyx2fW;$t<Iggtc3U_+<4oe;HBh&?i3hY5VfCWsBu?*iyy%"
        "Gt8b}oo&L{j>8JVc?kQ^0YA|6&bC!~Shjo_cU$n1B|nKN)tVBq1+P%bk2#tWt_3@()K}FoehXur_AG1*&BOh5*v2dKv&JpV{~(2zf7O4h&_+{l"
        "UAvNNU3CshjKDcAItN*JZJlSjw$5Y?u4CI2`C(B;v^cMEiHicgx43jYlFQ<epk4V*j?;BnbglPvcfU?+SoL>|Fl~CKiwo=8PiDW>nQvZ~xQ2W6"
        "TX~7sWm~3Ao8((pZCo}>C^?YCE3QSe&yu&UOGnVFW$w#WSF)t^YSA-v%TO(CMv}O+-j_AZ;hObl_^@o7G^lG|SodCwKDA9VXu)~C<}J64`H@ZF"
        "pjqaMHI^<x`np~hq?Ju{&D}*C<y~8Zws5e8SD%LkHfy~hPu|e&){#>?PI9B{(ARpe*JWKd>9W>MEAuJo+rFraw3O75@l97;&ysY@wokVV_Fa`l"
        "^{+Cd<tmNjL#>OvZM(1cx=KUsL3i6t_<^UaW3cWk<8vS$=9SszU@s_k<gY3@HS-#7@xI=o*0}5Wu2uSVxou6~%SNOTD|O}hrEl4@Rhe{~WpD0b"
        "hol+sqI5;JyJXYXyjFWH_nY3Wwm=QoV_f%a`R%C|J#)}_MN7-9^Ad?_`BsryrMaZlGsK)E@Avz%4Qp$hYgt9Re_^h+{6Zwmjx-`hcE+k(BLMr&"
        "D-v&VLbT+a)yW$@t@ri4qV+Ws?`2pxI4V{~>ac&bXZ^1A(p@b;W+^{}%SbCfG8=we<q>IAb=LEeQ=`mNvaeUiaPajVUu@a->BPpY`4tt+rMSSh"
        "BXdi(UXGletL=4*>w3c_8~8wck}<NX;u_0pbr6F%kv!G{4B5~{^MM{*N3`G`GcZzDN4I7ovlZi9%V)DRz`vGV5seI9r6Qf@!K=jmVyp;c3t#dh"
        "$RJx|_XQhU9^N7^@G;hqE0(LZTOygL?O*2HEP1t6^{gZbYeiG%A2};OZ_4Ur<Ear#ZL_p1Ho&q(zAPb}U|bO&us~TH4f@+%_ZwISPgzpk!}d30"
        "pO}j<?zWNt3Qgsq{(dCyKXhtnzM(bpqFKjE8rc?~LBDRSl;6m^ZcLj4@$5`fW|EaxFi>_i4%@TZ@Lhur>`)foYdsp9k(X%X4W7~;D>q`ebx_pO"
        "qP6t9Iq$L9Rj54T2VKy;c^=J++!`U$R-;x2v4n8TMx5#_P2-Zg{=J4qK=Hikx`XK80Jdr5^i~w(c%+k~D{|a6G$r4tBj}4QYz^XJ!~56~9CYMM"
        "M&d!9mcd;?7U$_A3s>?&Zq<8wR5Gx_b*~$eBx*I|3ArH2JJ^Aoirx{=LQ7{W+A&^l5l<6c8dp5Z4$;xRkc)b9l?^vyn`elZx!NPf4WX|p#g4aN"
        "lrrCV$QMW{I}WU-j!8;mY#+7Q*g`d=@`5o`PQ|eOPsVedxhK05LvzJC(nuC2AE}CxPuRH{>&c64LAw<jZ=g#XbvC%xqvyK0Zr$%_cE2;Oh~JVW"
        "Rb5>inHdF)&Vd@MYAgFAlWXFFVd6L&2}jNny_(M`6kW;5bLE7e)COZFYi@nWxmy^dpk~X8M5fM)Ap1q0A@=4K%{RSAMMhF`fI5S`M1$gAc?fpd"
        "(_n11M}qEFykx#2d2SuOR53FiRK{+u?y~QYz_TsnV8lm}oFapT?$J6bMuk<p8zy6)p53xh4Le6kiALsS@)0uIcj125wGa<mO1n-Lscyqal>HzB"
        "C{Oh6C@;%w&UR2uSOeFR|9#Eu-LWrS@rd#w8a==P*%Kcc;bAwD6C5hCjkQ=9A9!qy7OZ5wG&_uBhC%4-YVKoc#l>7Vw~^_JD_PgMBW%K=pqies"
        "FVX#)(OOO!_II6Qej%Eo1Ra-+%IzFhL{RAl+sWO`4ey|3g`>D$#8GRp(*9X<k~6TlV%9NGQTC{l*&A_UL|q*Tnw@wbb#<+y(hW=_>KvsoKw+KP"
        "W<)|TP9qU!cQfOKAI_?8c&zn-GT4GDpnD_NDzho?&{tM-K4+@D<7Ba?f+Y;jR$^P@E1DVSjd`-1@kct_rwh-U9f2x%W5Z|2p#Q$ovAc1#JF3N5"
        "$pTPl8Qi<Wn#?7%&TL;}jlm^|M(O8RCX&gI#dVE*&W>1Z*0|zWQzN-prSSXeY?{qQR_FcD>gK)%!gAYg=8*bUWN*SQMm*={yk5aky(N4U##Vf4"
        "jzM<d3$$9`GIcdFP#18^GHNtYM9vP5mMZd(JeB>)_|+E9uI#Q0i}~=CXsV++gH_ZL^F^{tGMam@=A6ddo3Y}yxoeZv{e9<riy#}lPuq;cW*p5r"
        "4hv`JS6?hcH+suQSj$*jljWo<GV6rNg-4tWO|b<rQ0%GI*#n|p7y7Vnt8OC~6o6OfF;<nWyFEI($Ugdu!O5w(V4%CLOq{_qs0j23RFc{C$z7+b"
        "5mCgtpj~q1GFM-X?B;Tg4e3Udj?O~e5D^;PHB@FJ{y;o4`~YLe$M!NcWw8w8RIg^C&6Z%kwvGNu8nUi=>RPc9Ip)42!kSjgA&<dHT-VByEFFF^"
        "hc{<$9bR;GpF{r=9XC5-RPY0jII35#;@AWC=s~WoKja75O@3S#u*GQ8jWAN5_|#gGP*R22>%#qEgJxxx2Udv}V6En36?Oz$6J9A&^WLj~Q}%wu"
        "H}GmRLqUCY4@yr*N9-=c70Aq_Hs>;Z4fta2q-xV)hs?W@C60Gl${ax*7?G^Aumn~~Tro=2tnQ86jpd!I825HYLDmRU(3wa>?(P-umeF;*I{H?6"
        "I}nTrB@*FR;EbzGOndK3=G?3!mCIGE630Y{>kByE2j8XU!Ngo07Bdr=zvA&mpB#<kt}pacAi47*nzOA~0ESFAW280KY0p75iCBWQI$Num!e)Cf"
        "&Dd^Ci)H6;prR0uJpu3~8)*YOG%1XXytx}Si-?YS_sDJYUcqX_+qoEMK!-}EfBpCW0N}bOWd",
    "yandere/limpo/G":
        "c-rNh%aZH3nw?*zBFE}z5;p?pRZjPSqNtGv4u^Z>@Vk3`3zU))#oTo}_P{%n5)&kW|9)9u)&KhXA7B3n_42iR{iB4-*Z=(b$JcM4|NX~*g<PXQ"
        "^MCx;t;SWK_t-pAcAwMkvpnv9KAZaaZ-40DZkFRp=`r%4X;{C{$9YHVu)9CKjz6ERyYZ{<9Q_#%T=nz(2U&P7v?q9YCHTqgv>V?s74qvnPvOQL"
        "dEqhgiOunLVC1N(arf+eBBJs4aQ-ULwtIfqNo2ggO5{~Z<B3xDvKwyihS_!!jOAb`<@4$x94Oh%GwfC$!(q-nZM!++P7}lUdjG4e_cQ!TzUJ}n"
        "8TQ(}p2(*hEZ}}(kzH1|cN-dSuU7bJmA!Sg)#ulPJmb55_gsg)gxkCPUu^Lxz42Vm`#C?Y^^>%BckOL<XUpSsu(%UF?4>w%Nvwx?_V#E!wB_@<"
        "FB%>X;cnS^_nUv5o$JoMgq9N<Immv`S3L29vAlD4rll8N=3nb&A4~R<AJ>Oo_EGUI8t*6{t_P35o}9-MOPCLyG=7$0s0VrO<_~3;u=de@d3-+k"
        "4TpL5R&nBI{m#utPvX;NjXRoS+DFQt<I*Qdz1Zt;C>gFNbeDrx4w4=7VcmM*?f%F?-Rrufp0V!wIpZ8x--?6fJ&uL)>N#5LdWd!7XA2n9k9l`K"
        "Xd?V7R85D;m(SwelM&8BcY3Xa-VAO!%zu(xUZ~1DF&;~tC(F-u)9!PAgsM;K8^(8Wy$6>bQeW@cyYW8ob?LSCIf;z%w;z4tr@~`1r2B)TPr>x1"
        "Oj=({n&&;!cbMDE`{__`iGDa3c6-;|7JAlqV?ImS-L3Z8Y1czi*%uGPuj}${#c&ds>N|z|G&ZJ_6hHUaH2ma6T_nHlLd5dU(NKPUzG-%^-`lIS"
        "pP%79WWU(n?KKU&>aLYfCFpbfn2L_{#6zF6ZzqO>r^na8uC;ClU#qV{>{+I^Pnlx)WM&Zg?<WP+{SfGfo!!qTh0?r>8i$DUQk0b++mi9eqVxVK"
        "<-Eq7P0HbOOdQ_4`n<h)Y1;OU;B}|nAHC>UfVAa@603dcjz3B&ewOA-3$h-Hv^_P;iSE|}KkEq&aQjIsX9e)EmudPOYhyilXE+ocVP`ATPoJA-"
        "EIY5gAFMOKN6>x#d1-Fq$8Z*2sejU!U+wX&ksJ<jFTcw%oPZkR___HF^ND=h35Jw^pEtbCGrd#31(xZ6BIO^UhO=7b7|#!l(@RTRKWgOw$@Ge("
        "9sz><>qzy2SH&OO&2ZA3wNJ7B4ZBO9H22Ya@&UKI?sDpJ&itdk%kJ6hE|T94*|h!k8sK=~G^UMpkD|;6@l5Z%>$l^4#E!}%As$1|+vh$EUr*r3"
        "co5G~VBzpNo}{V!IZpEC0=Hc;`Bu8W1*v7Pkj<>;Q(>25F}#`NzO&sI_VXbW#sjYLhG0JV3O_-^N5={WylXfXSK~n!@l)_Q7J;wj&^sdVmP*T^"
        "=va0rM*H_}`M<p*PDA=sUY*nyn;`Fpn)>#w(st+rVt6-)O&He`AgJwng8FJWzpO~s6GOfpa@w#nnPVIoU!CI&gn!En*Y}7%F7GD42j%wF(dIz)"
        "=VCV=tNGyoXB<HDaQmr~KlVi%4AH(n_jSZsMLOJ1dcyfr;CMp>!VXx8zaub}14qMami?HUZ-=_%*fp&?2xf1g>Ac9j{r1}-=G;%>&$3HO?IgOM"
        "l>~42-4k*tpCZ^Z%H0ly$Nlq;(dKyj=I&Tr#e>M#PpNfJ&#w^eu8Ot?AFeyFWj#Z6_ipjQSH>eyHtpEop+GObQVtl-dQ$J)PvF%1yK+BV-4zd;"
        "67xyQK6=AmDdQow-rvP|EKy#%)%gS|x*nw0-VrSUA^S4@Z0`e$cpZ$d5%O)jZ+VSqzv_5HIbbB$1D+Iry>S%IkjQ=6a=^XD{p#0GdE|(Co|jau"
        "9^C7CSp68|Za>L$v+=!rZV#pGd(flu!pX)10N6X8@&bMj=l#Z8_NqU19qq{b`tFh8sEg?YbFIIY*mq8Us}tfOn~sMfI(^!xdMlIbXB!L0ZHMbg"
        "5S?EW#oM;dbVw10knA9O+{4_uo|E`?#Btg|f8~I;ttXQDq4oG!S<HuOrG2*2p`E;-@D@wo>cs;k`*v*Hqh%+3@QY21uQl$zG1=Sq*@n)?@wctb"
        "caB>-_-;7afL`8TaM)_>@lzAC$5cL+1JkFN_Nlendt%3v_HjOh!wl<BZ`~ZdGVY`0c)+fv&z14^(#P$DlI!{Q^qXYTj}|?i??`-_KR(*x`!ji-"
        "yiO2*&kn<3cjfFAk9a-sb!=_Z3Ca@>8ad><tq`6+gC*h2x0X*u?pfY>YtYL{k690UQ|0xAs89P6XK=^|+bBQ2<@WnO^V_!5=foFIOd=fK&^a}O"
        "^l3Zp2(-PWv-nzy?nC}tXw2^j&5Ij`_x|au?>Q?ohVm2WIowY`#`MVyKK5bP6MDkI;Nt<tKig7{?{aRtP0=lJPd{!)m%TwuhnDIrIvn=~@^1Nq"
        "55)aW(e&v>!%uK!JMpM79G<-&puF2pHSPz+kB97>PawXNS93mO@FV)Oe156rWzO|?yr^{l1nqu=eD~2LevUY5yuL19_pg8abGZDmpYakd@sjkD"
        "FGWAorC!=)_!s_+gO(Xb|0e%Vm$6;Ka0%fOqJQ%xOqb9uaoFyJu)mj#m@YA2;>3Ds;8#m_YD9`Ylc?!`7Jk!sN%@jA-Y$8(<ao*XlBY{<m-6>e"
        "RK#Yulmz>uNE;!o6ok`dC2|l>7u4Y2#Agu+^)gCE<7JAMDPN|E$LnyZ`V4=Gsv0jfU23`1%38Hu+IWeL<@BjllBLy>PtqpEmLGpc?iu^ljM!R5"
        "giX(i<{{{il!x*sZAq&QnrFmNg5@OP`Op>2O62PdGDLGVc_So6bCI4uUBvp<o9*1HGpsLa(#W~=0Kw*J{Nsemn#L5-Zi_n8YzaYW#*AQeHEWfu"
        "@r)`5?9Ej3SKte2H$Sc6Q4>9n&5a7fnxJUnB2jBj%wj@6I+taP69%nYCdU7mn~#-4M9Cn=+PxM5Azc~8*leyWD&035$GCl=7>H`s^zxhe9b4PD"
        "!i@Di){y*27;*nFWYZpG9$~;SH6}%cG5!I{gN36nj%l++&NUh9AWqFq(7`%T$t8UgCMNxtm<jy{QZ>#&xYBbDBMs*W4jUR)uz+NfFLej0I%LR6"
        "zl&ytm>^+>Of>A)sYzrTQmG@PmQuh7QhEr`DXFvkH*JNmRXwP<5THXQ(9b!DvARW}BFGeiRND`+EN>6EdmAnjUwRa~gH!o=XgF(VihaNK+90L#"
        "Ni27)h;sL6Ha4@Z-S12};)FKcBGm_Im-Cqw9<}Gn8AgH%5t1-R5YqjMi81gko5O|49{9La6bbZl;HY)QDn1>VF7d5Lq^g+8FZ0E;-KohHz@ju1"
        "rJa}|RN5IYc7tv`=0+xtIYecND1AlU5~Z)G@hE?Yl0lSrMyaNsi<XINjMe@vmBfnwBQ>#52?QFKPGZ9@%VuVyZ6>yAdr8BuZ7f+KK?fO-fDN6O"
        "&VjWO2ve|?9Ah;+5}5RuG?4ta@}YQ6@}ndTBx``&$)RzysR)sz#Uu?R;uzORw_+*DQ@#(z@j88D{sZ5558qlV|GET7a*&jpwSmP-0k*2K`%Sg4"
        "ATr7e*jFq{vaY17Nve3z(rFt^E8dahDM_BfftMr&!z8sl#vbGS8sgLQ;+q(gq^?AC97uecpWG-KQu`hJI9cM}Sqkk*zU=c;vjb&mF%R5SbntiU"
        "q~kmsko7`7F+%rBm01qOSk{dF@ApHgWaQpTo|Iu^WSU4Y#QQ{U&}D_sUnG!-i{-$*3LS*^5yoO?j4xe^lvWaKgj(ta#&o+_&Ps_H1&Mm7eo$ym"
        "pvN5ONc^p5pw-pd8%G!yU%FKhjPRCaH(BnMOD~pk`8mPllD4F%XNgYEeAGaN1ZV|iSC+aUyUKF$JS8WJJaM$nhFR%kn+=aepFa-Une6R_1^J{l"
        "x^(Cq`n9y0Eeg{yPL54^3%rxc(_dDea)lxrDzc$6IBADo(#h6v8v-#(lcI`jt5A_E1QcvzqH@(L_?TGFN^&Jo%69hltn67R6t^L5_v3;j&CQ@m"
        "HASXS6upZKxcG0`e*D>I3YkUJ7c#uer6daK=sHuhH>b%WTY=)y_J@lWSxJ%1isE_6)Fz#t0$W-&6O2Vg!A3Xo{kLwF_6zqR8Y=jL2&DMJY5|MT"
        "G+LeV3vLui2#QE+s=v}peSB+T*In+1HcbRpCEM3tFQG)Gh%ylDIGWjn5h%)9xe$L`tmxUcWmaU<xHg%?V2--I;cdlMJZbhxcTNKu;hRWA50xkb"
        "CRb+XAz&K6&){AY$bJaXF7&4EEs~whfPhzBd?j>1LFp4QJ&B`f<XcaL!QYf<lgw?x;qWYi2N77FHqpH$o=n^@nTf0!r{HWYx1AzwQ@mK%Q~b=t"
        "ME&qA5~euW(OlZP=b56b8LIZi=cMJd3ae8OVABnCO*D~OQ}Jn%)lKp+v++3i8;{5&%^u^X96dG-1RQaUMR^i#D#4v<?46AUw{CPQ$G&fpa3>k="
        "RPy$>2+~{=f<^e%%9zG&N@QESARPm0$Qx6+OAo_vyICC8x<YC{BrH?SI7&fbvg4`pjA*D`Dm<c$In}-piYgBrU{VU5WXe;0^eXYS^_p7$RN;fn"
        "U8GJffF>MWpPE4Vvkr8_VLMQD>cz3jo+?YOsx|7cRqwhy(m4m`(4I%9=Xu?DD--u<YMNpq$=J0?z^I|SR>d%oUgbAALu`PD44k+co@Ib&r@VY="
        "y(Q!tX~9K(jP7)+>=SRVBB{pqQiXh1Ai-&$Z`i0JxAuyzN+VT~uI8S2z8@L-w`{KFO>@3i%jE8AwQvNVXJZSRwj>`DB+05OT+5=6ieqeaRh*wH"
        "BpUD9hKdxaT_u^SFj?K9ip^<qSnbL0=cCsG-+x!p)?C7B&c}Vzv|STHvOK~@#q9iDzQYJw^cYDGxP!U%H-VI*?=es7iMfaT@tMS%46F@&OBV8q"
        "HarrR(n^#5+5mte0*M?74K<c0qYoxNmto^e(X%gpX!m+D>#FIqG*Fq%SesaAy4DmWTS#VofA}6z(@6Va6U_uxq5ETcQU==(3;TRfcWWNkdJVTp"
        "WG2ZJ<ELI7&F&{w_G}(?{C&MfGI@01&9=~%$PmTsLV5#W%2+{X*X%o|Pd*yY1R|QqRdR=AkCXNk4w|gIDONUMlpR(3I{Mx5;A;5K%hy#P?7xkd"
        "|37~*YPVfm&~yLQqn|^fYZXJA^x*OTF}0-h`l!_n%%pL{2*Fn4h63|TTSzHKOF<KJ>19uLQ~7_BW~x%qO)#l(gI2#`bczOwgWy_eL)F^`7EhEI"
        "7gBEl)|rgJYO;Sd$;24r(S*ed0X49!anN4lh2dc{5BzvE<kgA?-Cs2zI%C_qlS)V_eH=)N{~8X)0pya+hiHTqg4nm{B@5wp1abnaG`Y>?Y}yQ|"
        "W6T{-CSmJI*Ae{zFkEn`(JcYZj*CfO`xltgn4mC2B|vb(-~r0<RJIzl^oE&qfEjHy<H_0k5fBV!)gHsBuDA{y?Eu;89aTYsLwzI8ptsZC%1I4f"
        "e4J|b3I!OtR%~?M)T~xV@xIO2rVS=H><`47pDJh@KY07F=_U+pu%s=WZXk<!3I=e(IJkTHTezWNVqYPIj!zrj3Etlc-s8bF2%4m-_%J9StcM9U"
        "yG-27u^*vhs2li$?^L6wA$c?<qXg&&^jdvLkU{)C`~Zc5sN{zaJLuC=_KKdpt#O0+!#751T>&`^j7}W@Hn|)Isrkm#s8Y$ppc2{8A|Nr)WN4d~"
        "Xt4P6?+6QV0I-&u6KFbW-Myd#>)lT9feyP@P;Mm^fK(Yv1ct+4z|-CL6SVmT1qEFs4@$8ZCE=lfQES}EF>Uy@=E6*4-%p^Pis>(B&ZsOFb8!1!"
        "YVWwmamSOJvnXZ8ydlx-LP>$~L8LSmr_l^XfgAnMHTE8zTZS%($|jZ=B&r}FZy(}p*--D)`NA%}rP$o&{5h`D0P<ZNb;i7fWc;Z!v^j|J?B-p8"
        "M5*bvoef@Ew4tAaB+$46Ov(Ean?Qyo0YkD82IJUtVC)Q2BTyk=e3S_^A9?7UL4$%*0u=(9mr(z--V!^51nRzP5_+?|?N<f=9o-KkIaV)sL9Z!W"
        "DObTql7ZD|)barh*N&UOk*oW-A&(tC{%(WmDH+%OxSfMMEi6acNX&mB;&0nr?Xi{8Q!D&rd03VgW~KX#RB6V%W1z9I?<RcHm|mK`?<OKX%lXfZ"
        "<m6@#v&^9<vCOVU{yPGG_Ab%3IlhI*(ar}5F3RY$@Ny`LK-VfX(?%J#<voYtBbfSqq;E+433t<chK>R9&O)9#e6O6J%U@@!m!qRS#hVdjdeqb%"
        "r_4a26NUi@nGHl{nH(5GuCJ|Ze(p?&k;<X_E906=W@l#h%uX)RvwX~;UUs0&%@w>}iTw+OHb5u)&pkT>Bo7^K1ET6UERY^(E3dRDk`(F=Fs$*x"
        "xURXA$R_-txqV~%Jl7m@=<<NugR@SNPZYLDqSv>y|4JOe*LYvR7<tE5H?*&SZ6(*L1vtxKBn5lwFn{iJc^{^uTm?gN2Mit(zxQDthjEf*#LVbV"
        "bteUcHd<9>;$rT5K>7vynf|Qm3MC@xy1zsOMh#2epu{|JKCxD}<?7VgYP?1>Zrcxq9q$K3Zg@Oz5P65jNe!iOU*Bf~nJt@Kh`(NIQZkxkK+|Ah"
        "PVCEtzYrUNP}rZMMhCb`)?DvT4Kl)TbB${d8uqYSZ{&EFhWd32>)>?`lN*;47`ajLp4>P#yqUN`h1Qv(+7~mt`5~l?jewZ`EJJL^M^Mwj20f+m"
        "k<pTO(csG4PZKzEG9Eo8zf+X#2F92{%->P;{b3{%6rJu-oU*@DH@Pu~(a!$8q3G^2wN&}j28eI=rf8ZhM5_2{+f<uKE37;{UrMroJ1%Y<J%8^6"
        "9Qc{G@yZdlfK%M~KiQhPhdtk?^Y%k89)GWLT6muInq_LeN0}P9`OuSB?py15+q&b;7m!?nVk+CNN2Ra?2nK&vS}<-rPW}dKB`$c!VAEEmuLj;m"
        "B1YHsjCTkhymcUb+Hoggm)~C%S5R(>pADgwQvfPf8DiZ4%9_B<dG{^(oGeV8UK0n`n-!S+I!>jwGi(%m)SO%(*PP7)&@y|#6+>fV6asi-r1Y&F"
        "sxZUo(_~hGXt#|kfLSB=XxD|wE{4={5+>Q<sS~Yy$Dv`%m@D}+rQe0CSL5)2!5fm%%=P}=hwP2KwmD)4SZn>>2!d~Ttd){(?07Q>!xmUABL`Q;"
        "^encepxR_#O%-1oI$Zy6oSvk+22jLiB0@^9)!pm){`iclH_Y?Fs&d8ny?6b9(K}SGTdnqQ`22Age-5SN%e<ih_8fu5<CC1n?!kM3`Z(A{NZSs`"
        "H=n@XyarJ^e3ri1``$P>N7dg^^hY6*{F)xb_Q={WZe!@RW9P=mHJ&-oou9|?z}6p!!bHp4IIrL^R?=y~y+8a83dP2VNef8-?*h{Q$xi%N{|^Jc"
        "Nb8jszy9;`Ps)(5{oCnZPQ<#S`D)#s8hHv}H%=aJ+j#Ie?YGC3)1Tvbxl*Ht$NeJX^|43_z8dydhuKrc=alhymA9yd)Td5+z5wTjRD2<C7osot"
        "T_}ySZQaM0uinKD&BL(|w>!5xhj}=?P_9LIp-wkUzM5ZXD;6z~YOcP#$-L<?-UHNlU+YEY!@y%@*chh1*~z?&&++y$9v<W4CiB+5ycer$CVhMr"
        "x```(ML7F%*vkhnVk#bgmAAzK>NgbgG``S2Rxa~O#xNycuI~~7pwZR7W_y>WuJB@#R}K&3Nnd{TP}j_0cwr=3T)fs7`_&yEL}a~4>*2U(Z*mIp"
        "_=`frjjOy3GE`ef$j7x@2v^HAl%4Sm)PJQv_9~Tr6+5Zsti-*$0J09v&y^Qy20urd8k(0YFVu`87D!T8E$dQ_X5<`TM$4;_S=NoP+9|4g@qq3Q"
        "&H615E6ZOljntShJPk*=05QoIefglG>UUBGb2)|gtCY&R8hrKD;2>x;dfcz3Z+aXw<jWp^RaEJ7>J?C5e349)k#@kT)B0kBgD;vI+f5y}^%M!K"
        "UlZ!_p+3y4bUL!b4=-WtSK1=m=9%?1c!-1TeNA7?-xF@HN_x0_8m?hCY#Y#aipO8IOla_H?4zSQuSWFPaP<ZDUB<~5c53!JwGmD6lEjmH#}e(+"
        "czk@NO5@GrJLl`~d=4Id*!$4s0TX1R`M>FZaWBcOst6a=c_A*s&vf`xp;OVm#6?c3szGmCD4)zBt-62qQ?p*GlMxG_(^;LT^(w$nxT5}MM5igw"
        "<El@O=v;4^#D!12RhvAbU5Drya`OGjBLg%j(yZeu<gW55+7@}h!u`5O6onZIb&_ti&UL;8&aa8{Yhn(mPygnAXXj|~`QSN&XB+qwy;`s7&<s!|"
        "+1Ggvw`yut*<6$U<4irP^M!NxO6y#gK~AEzv`(1UrJpZeU2{$AvgrK?QK*-G>NT~cEsN&5N{o8BQ-34d##6(DOf;ugH;<APoN69DCE07O!ku~z"
        "bZrB(UFUl-4eIpgRg_4NdRK2@{<h5PEtI7!=th(boJ%-CPb{WkhN^y#D3^q#Q=MOD%WAm!KE3R*%Hd|TY0Z{l86-z*XVpG}bgh?Dl>|hCp3u6I"
        "gk(_^Ldz|zb6WM%D*Bx#>u4GHV_LH;p!x@?EQ|iTMEzXnc}2ns<C@Kqu^z88w$~O`%xU4DWWQ>*o2Hn8RuiRAg&kYhSZ1+J&cePI>>PXcr|;sE"
        "tF0g_%fBMeb!OK4-CV#!y5Fx_^R6eP4biHr-SW-tB3aM1Yk7u8&!{;oa#rTmkGPs=Sq~Jq<+k#PRMUFDi*`x9$#S&v!qr(jOsk$%4wP5L0!6Z?"
        "fUK7SzxYVT6SbWE1rf_qtw)c_x<q2@-n6D}$MO?dk?gL(h1R~#@a6HlG#GBOk88RGblMiQFjvO`R0oGEn#Pi^wifKn_9h%jp$~mY-}35tO>mL$"
        "XYnO1t@i~jX?(@v^g59UL|+-rSYpUaKeM${ZEp+WLr&%hf0(Ubt){gr_K-xeG$Z+5y^c9TUw7-VSj(DsDXZ3#9jcYhvu9i7_wXV+$IB%RSrwA3"
        "v!lccg{j`LiRGqy^9*ls!6xxTWCqQPy-!!M&)K~ATotu^1-Wb<l)7}X?1I(M<+R?>hI|DI&^UHW3_*JR9D6oBbLSU-@h9@1Z!6IWZJ{qA7SaM%"
        "=g)<Roo8&fLRr98nMX0ULQiodwKfYJ*)rvC*iw?E>Syt6e#+X?tkR?C!1{7R*HU=ECW+Qqi+!ySAL7C%KDcqTFgFp8D8~#_SnNsMnP;p-0#>xe"
        "zKDN!`;X>EGP(=<VVqeNZ=q+fZ!Y%Pg?K1wV%y!qHCHB<$$q<h92shl5~;#tkDqGsq<8Km#-e5W)F6A2MPfyKDkf<?D9OYa{Ba?AK%se;zMvn!"
        "V=ZKc)%ohmRgVNeyCR`tOOWTnT`{M_ZN<X%DI2r42WG<?(c9`sIj&?d`GPW#cF>j2Bo#+CG6lA|5UtVkj0W)$TVA;l{bc7v>AU$51@<Csi3W5H"
        "osMRX1A386D<x+TA_xB*$r+LUoa>!C@@$P1Y@pyV;#ORULdL8+Nz*)H5i6Y9e(;lGzOXVX5%eqiu*qfVlyskkGVG}0PfMSt+RE?&WgKarNaYn3"
        "->?m3dzrDT4EZP7Tp7mp#K_H6L0Z-3i65>eWV>FSZ<Se83*1)D%g{4CHicHYZpaRffyFUOcet_=HBhIglyzpu)2l6|CX%1>FWDiGH*e%G^1iA7"
        "`G)=rK{BmqsBo#yz51ML1zw%e7`aLFXhM`%Y7nfXkN3FAxNKP#C^<|2cp;e%`4Ek-vJ=-UmD<97?HH+CO?<DGIaw}HUlA*?{mJo4ahymf>mbS@"
        "iR(<R&NE3}k!^rq^24nA^=W&S9#=ewn0$AgsrXb`Pixr!T{#4#2PgQYWb4`x-l;XHY81PP+cTd_p_W(%f=3)&Z5Df?Btqm=otT=dvs6XNLN+G$"
        "sqSzL?cS}}AWM@s=o6Wc8_Bpm3K0p>WOH^#=dN7tGAF3^`E8YVbPuzx{VcRe%G9lRd{bV6f1=o2*Mx`6t}So&0b&O=xnt4ny3w?fGqD`J^5)2="
        "+FLp<uE?-E-L+6t;}yXbIn}9Skt7N|j-`p3<3`oAkV9^GwB)OrPrM=x<fCzoFt#|xQdvlgvJ+~Qo9I?0tjMCOgdQN_d5xNUc0QF3(L(P6u)?P$"
        "JEiD#F)GJ}Dq-rBm(>wV{$8+1Sz}lV+Ho8h?hCO>HYj=CoMG=wwcL9}1{al_FP21wYh>wGd{ulKN>z7JIO12f^3`=IA3fru3+i~Dk;&Nih!Xsj"
        "oE4&Dwd3L73fA_nI}35cwQ+J!;a<jhPtW1GG*4vw;*5viD5?a;ky4n6Ra39cT{%Qm(AJCOcngbbE~+!pI1??U$3T`NDqiWvp1lS9VnxaMV{tDQ"
        "k)3pGU8qixWEr2Mdm=0n-+_*_x(-^<!P5EN>;ubK@wK7%3uSS<D#WWu#$KSG*oF*P6*)Bfw>r7ioQD1xhhA%_MrK|2Ju{J^$b%l%h&>LAD~DuH"
        "npa!SN-yBPgIFZnAvbKg)AQ~-9OdcJ7^lK%mT94fawML6Or-v^jk%7strqB!)~wUjbxU>SX+086ph29jcqDd3&6qU>Syb|n6scj8A}|$H9Qp_m"
        "o7$JS=h%W~D<eb!r03inh*D$>suj8eB9yyZbZslckMII))wQ~G#b55Z+_@lCqHwcsqA~g!b6T6L_U`}o*4e%A;+`&8JBn+Lld6<ba6Y2OG*SRB"
        "ig=P0u?|)A)!da5MajHWGVTV<Z#B)1Y}7!?$j(pL02(8X_lh*Ri*_}sZ0PDDxYBl`h^KKC%W#!W?@DFXJ=(rTy&b3>20q<i&>^lwb|`laUCD#="
        "eC~Kw;u~H-)Sr5nv34JK-<lkaD}F}wqjRrYv_QM~4V?uf&aS#$FUh`$2(CGt(Z|p`)5&?gcLc7FG@Jd%R_9OGUba?h(n`&2z0}a_!(nnxY3}~X"
        "5fS_$bUT+974k)K{w1^Efg8@S^zN-!v9oJ3G7FU=pLBOnZY-!!J5XZ;+cN7ybGHzC^GeiWR;YGoAPu88)kV(U?g-qCLK*asBj|dRUEJ?4rF#);"
        "xGq_t4yz`*ktK`bxI0kyus!A^@rv!agO-;$ixoU&adNpA+b1zZ`oS6(_ci$PHiNPn8gvih{(3Qwcnnq`jLJHoSFom>`E6-NKzfzPxOFSdS<iuU"
        "B-ZsM3-7st*j<ScWKgsQW%s-Lk<~fO^xcB1nnHG^bET@t&gu81dm2wGCa7w1WGEho(-rYx8P1H-BwVP*cAd6m@B%H_sKvBlDQR`>UGWvP2j%vZ"
        "RE>8T&06x-!}4hqt@jl3>TX?_hVh%#xE6ZHHhkuoKujW|+*a2Krp6L4cURd>e6Gf<dcH=Rrf_h*%AD1m<3h$IpW^qu&cQOFykeuWu3r7(5wd;P"
        "e~tq)x}YAz>y2=L9`qh@==Ec-UuJS<0IMM*pf}eKD?M518M!(uEk+5Td8-Z`@r_zhyBdqLC9jr9kHA_h_1=ft#<6X=+9Igdcm`_eJ3BH*cI)*C"
        "S10Fg-&ve(sVvq_0!wpr1zEzUkUdxv)DSnFJuB$iOi%;UqYF0jCd;I@anC9w4L_noRV-J<wSZy~QOtEQlxGB&njF7g9G{c3!(4k_M*de<bo7x%"
        "mxqo>QT0Nns%z)4=*m=|k~NY6XX(`@va~0z?xWY<>(SX6^$k=kT}D@XDUrA%r4Qt@XHf36R}ECX)^5TgU9k^DBWg$FbF<E=9jMOW*S$rt2T9LH"
        "<SO2TcfqF-wqhGzjG>8k(86wE)M>71$x2-&#N8SDx*7SX?#eq342H?vu12jVaO|y;pR;?k$zDYV4PHltnjC{B$4OKJ5@I}dbq+Ol+Ot*bWw#MR"
        "ch|bpT|+e*Q@ckxhj!GZEJnfIUl-6ZcX9F=o-jTJrn2<Tu^6YNUu(`g#TetwS@Y(cLx0wcPPht^3|$S*y+52b9D(Yeh~Z$b)s00smNmy+r`fO="
        "J1x#U^x@I|vLVp+M_0H@*E$goyr;OUpnp%!&&<gj@<SsbNCmrrJL06#13Y@@og-e;`-8qW;*3z-p#*m#h2DzVn9BMJ;x_kgz{tj8>DdC7Vid*r"
        "htTN?I)^SgerSw(AeIFxJ9o;?yxvckE4fCUzWqh3Ykg-iRRV)+Pvq1wzc%y=nHs}gJcx*Q1TxVs;P>vtjq&zA%obwQAG(ZH&cxcSYhI&!2qUZm"
        "Xm{^z@$F#j4@<=|vr%_jLLlmsiTEVupmU^uGp=;AXS)Z~O7zrZM>30hf!fhoS2Ddvo86JklXC>t&i<79EPAfK`%zaTSMGz{d$<EqPQ@}D2W`pj"
        "3h8i*dkSZyt&$(uhmjsr$1!?e&&sZUTvINt3_6C4cUek~X+~s011eF2C}kwPSFOGJExmsCjzjY9lIw`vJFH%j;umXm?`hl{cV5t$tG?dZVFAwX"
        "uJNec@awQ)LBW+6b=SJpMeaK!BkG*s>aJtd#Z^sh&M#Nf!yO$J#OB%Wqb6DVp3h=@QjwJ?5AM5F7sa`|KyQ!j)LgEJs1Z$#W6`oz1<s~xGUDMK"
        "CF5rck**`z$g}UBVQp9DedJa;5yf#=s?G*vmtdR~jXRbM&TEz3hr6*@PzCy|?Ap&63P+V*maRSpVd}Wu*Z=-MvJ!bH",
    "yandere/misto/P":
        "c-n=T&2B8W5rtpH7;QT+|C{ZVF)IVXHDGV<!ZsWZr)QN#5X8wM$-Cz}#U6<>k`U>3Pm5%;s!p9cMd|+g^!L+uJ}swy`YyWV^pDebr*HK2>mMQ4"
        "`0F3n8h7ruxY@`$?q6S~8TZ8o%U|XdZ}TpUX}hQ2zj^!meVQoem-EZCtG`aqZM^&CaXRG9?$u4kZnLpzy`LOz)3bl`<#p`x_>7(UY`L19Z9ktU"
        "+h%pUoqzgrKEM3*Xpo6AEuCHVkM6&{_4{ikw%enbk6fJ*)BZR)koWideKzEI<(HT9i0J$d-u|Dv<AV$X@h7auecIB88Q<UUA=LZ2k+J)}+Y?n@"
        "cX2Pn;LF#^^ZMgEUk}*pJG>`sLO*|;{~7Ry=l1KbW0QZ%{nz32@~t^={RDSEh1$;#?6{qOK7ai(u--mSzq$DcvQHxuAHU#>)zH?y`NW?*XZ<|Y"
        "#wgSF<N4?5&1rQEUw-=j>yLMDwf5uk_VJnAp*|Dt!DZWR8}~ue{+vKp=2Fk+^W?zwp4*w(AF=!>)Y*;p(~R{LY@CqEvnoAvJ6xXAAHyecUd5m}"
        "5l^x>BUT=yuRV+Jyw<gMK3$)Sq0Z|sZ`C_1qMIodC%K5v*8SxT_~U-LSMDPgGp2s_f1OLNobT42QWd_w3)4S3|9W4i@%#+P8$|E#Z!W!2Zw{)?"
        "o~D1jtIY$XNx%K=`%koGpF&8Frk`pheIoDM6!J{-@MvYu<43G`Xr|M8KPqn;iR)Bq`w(vT^1~$b2Mpc4BWZGvp1;T8!`gF?y7F}QAA9~#5%pPs"
        ">t%LpN_4wx&r@AqC!HH%w)5AC>DwpOcKhKYIsfqd<K6)ho>LiyGq)e!W1HXg_Wk2hi|v~s+Wp&?Pdff>e)G@6UHAQjz$eFsgN;uddo8X5z3<;O"
        "i0eH8bDw#wx9jux)=tamcKYrYx4eD(B`k5t%erh_-Y-5bJ};i<Z3)bVCB(&j_#M&`@)F7ts{V1z&3s3{MD|E*$ab+Tab03vl3P+(Qd&}3()zSh"
        "Vt!jP8w9<d&4E1r)up(l_@#uUMA^|ZYuLZ!rL0TAbHA){S<|%TN=)mrZY--|scETYsddR^+1#>uZM_j2&ryR|-Pn>@9LIA9G%j!@uEGT%uHHd&"
        "o1F5V1qA9n3w&LC5CR^^JeYalVPhXOq)&Fh`|4yX;MZ^fTY@XH3amUxd7$#i4@+R?li<WmVhzxFpz@ha<tXRb#0xM*W&<9`?2?P1<_qr@_AbZx"
        "$~cI5AoF16SLRlYZ?af*dBqp?WC<Zq{h*gCrYcTUoB&2I^D+v0eiLh|UBMBgBVP`N0A6sS6JzizfLQ>uAeOBfXFYUdn`pTW02v^k)`4UY%YZKc"
        "RuFgq762^3tPmLktN=&>fC2yo015yUU{lD+zzx7dQE)LwYymUTq9iuuLEHkU08jx^1y~gTDy+-_lEng0VHMXI2bch>0(jWZny>Pac^DSFa;u9q"
        "U=yHL03VrF=0Qwv%OZ4(pcUC6y2FxLpq892*a?Essl>M9c|FD%^J0`yDgs#aBD041861f#28)#f)3Yvi1<$BgtX$({flu&?DqK}Agp6PulYg@e"
        "DI<i8lyanWBZV8mT6Z|VXe6u5ib%?OyVygR%OBMnwHwP}3#|S9`EEncU>_lA1pi1q+Yp<pgv3h#l-Z~hfN3^JW7P_bVLy_9NCKkBso+@^fjbFq"
        "2y?#@Fel(l7*2v%6#;&UBqj)(P{ahTs~)9YDw|{#zm$8hNrY9z-rm(XV~S35+E|}#D#W*HxlJ*Rh4Me?g(#h|@RAfW`QMh)1<n4GUq1Y&_p4qp"
        "XCy|ruJT(xd*iczDzMG;NPFUyl5CjAV{3dCCW{cu|9?X&5X^HjMK8zZ*}4LF=J709(*qVU%e^jC9f|*NOY*Xsgd$KiE+n3kBiR=GFd!RdjJyx6"
        "Rk>9;?Mb_L`n0a~w72(CbbYcyEl}!2B0YH(c`XR-<z#U*AwR511Er5vWIpPrbX@EKXtN#bjhdr+e3B$fSta7h(9iCk2g+tlZsU?c%EwbWDi>dl"
        "aXGmjMpw1Yb&3kSw9XmSHID954R(9EiZ9Y^cNk!N(^ZZOU!3$!%~I+FxK4UKG)_i?&$GeBh;&$#{}OcG)^S0H1t}zGg{Y$iV<=5PWkS-4f-#gO"
        "fK5nJYj<2|qMZu#xmsI1%n3C$IfX<sH|$CtZ$Kuqx{BTL&~WAeD5&qiqEPQ@tE&vXuhMvJ<wtx{>vekzFvg>Y+g+usW*J5Z)-b|o2G#)mA>;Xw"
        "^g3PnXdpT^sncp>J+IcFjykfSqK*~bs*;dmP=QLCv8*wb>LK5Q8;@61*2^TVrhNL;9J^Dj5y)OGnmI5nR{5sbbWdqnEWu_YOo^o&3SP(d)NT~o"
        "b$v9a&MWa<bsW?u7C=ANyUAEhUM1QBP864JODf}`<z<*vElWy;H(n<v{Z2>Il8!Sk2@TS2Zz?PzuJ?28u*YsmbyJhA(%CBM_=dpg#Sq8K_MC=R"
        "19=kUK{Aa4z&<{Y4lDiVvZev26P#Wp_Xlwh^1mVEzo?>4<1Bx&Xeh1UmS0q4ufqw9(pqiUYxwOq@RJ>XQW=wByt5U(gR$ytI38PF83yK5%>uzs"
        "!&s=c3GL!E|5l+%w%Tkfzs-{&FiBF<W*Y|g;G5H=%Bk3-Kdjk1Iw{$PA$%CmmTWS<bA{HOwy`09O+RY{&o}cttPjqyJcD9(-X<Tz>L=^GA&tq$"
        "u=2?yCyz|Thp?g>Y056zq<=RF`?53tV|bpFmSmT0@}8B8{FJrThSP&9OzO;<okfUKrx%ucwNrC0J;dx*P10q(*-sBKyMq<koBg!Cb51dP12^B<"
        "mrkaG*_(6uo<tB5`Lj2-a+rqI8U1F%59y2LWU`urB|bmI=>&p)zg*YfR2l8B{0B+trEEP_$hpTJ`%2D3D{kG_(8fshI}M_8j4Y+|d&*9^w$O5;"
        "^lH=ycaGAolxyhyc4LQ>c6)0td^LN{Nw(U~y)&YH*ok9WEiShW%Z!JO>(W-_yjAurYsIy6NwI^4ma~t&wabU%%z80TiagI~0lx~m($~H1Tfa2^"
        "j8XA~-w;~8))u<sZ%f3bxG!mMvQkQIo9o4%JAUn(Gk@ylwxWGnxbizpac%F89g3~#fwvjsH;s+xGyWJ3T^`nC&(0G)Y9Qa5;kgURl^!f?<-@gV"
        "A7Ow$RNf^~q_vluMFeJnHGA*Z%3pwjG9^#8E+p}cICtLF+rsK9kcif>Y8t{j{HtK2eDK%Oz7_T>6;x;``;D*e%pYQA?`|GeVQY|wI`(n8AJ09r"
        "-;qaU3cL&r%ioTY*4FB!UBj(+#~p6$>2|xM?sojhY_jgktVQAEAM2B1H*AG)T^Ug(48!C5#%>!PVvQ(TE#Shv80*L{I~nrgN$iSResXWv0=G-E"
        "xQv<I^4OFMtZZUU1+$QwVIK5zZ5G9ijF5NnQ8ADU0#i)FO{nFz;_tf4H|!c?`3dZ=!8l2VYBFq{JQ6y}TB}w~>C&{X(5A}vdzF;}P~cA-u#1tT"
        "c*IXmKTSDMUhFvuF~zPms>p)BVyk}2jpr_Ii0vKL$huf|Y1FJZMy22Z^=oxU^}|3X=6Ct9SBvl9e6fmd#zQfu2wm-IkrsJnp0u<pQ|L(*KE22$"
        "V?7%;EAi#D2|e;GpV_l(B&mj-Js0_3I&B1<>Be~F{gOZlY|LvcX?9OQwy$Jc*~FsawaVh1Dr8jmg*;evRKV8psh|w11m1y@@KDc0%hi-SRl#mJ"
        "7sYPA6-80d7jkUY{jR!{TH<&YN0nKJKFZs++cT=Rl1&t%O5s-1mtwq7T}vUPeN;yi8=J9F^Foh3i!xSCEnzTB_j^=5lc$chh|R=^A_-wq4}=%6"
        "AYL)E$j^|B$xfrjxw1FKM|ODODs4d@*sE^l%jgbhMI8z(W-7B{JP3fP;!+)J&4@Qi<sE;PGbIx<gnVuCP*FnxstD^%v8aB9V}=@Jvvs$cK5WuQ"
        "aTvbBR$@fEoLH%M*%`iFt8kX?wb7xRbe?22-Hp%q#ZQt4)=6nD<}qh?*oop5RfokzCo<j^RTDc?6~?z}c4fVfJ9^;c)vaIQA{wQY=8vkDN>{Jh"
        "rQ~}v^}CsR--N!ppKyj(yD(JL+Ftx{#&Vb}bq57dp++>KU8QOuhBfsuX<m~0?aCnxf_t*o(HlHTQrzpvA)HZG=@Kx*#?dW3vy$v6o3Tq*uT_j0"
        "8dIF<H>r|`vT^HDw>?=b;+9l6sZOPP+DAHISx`qd{gNizGZ{-&-5Kon%@l%IgK&q#-Ov+S(kNw88AmPfwyN*RXVBJjQN7cd`{7FvF49_YNp&do"
        "6{}3yZt9DcGy0sVt7(^NrxKHOpJG})`dwAmK&_JXAU)%s*wTz2yP{}12T?NW6d)t?tg@P-lT?Ta<cAvLxsLp7#bU9J#n~iiRy~}1QJ*0ea%Z!q"
        "1jUJ^qq<~4wv;ooSEOyV84q^VixkaRZT(`^iENxPoSoV5f1Kk?;nYEh!u(`6jqgo0wKsXrez0!0eq;<xQl#9RzKWq;O*yUCUw0eXwJ-fk+FPYw"
        "s0`Xl-wawcG}lgI<4jfUyfjWYedJ#1MFj?_gicDTX*)~oVwZ7RT^$S2PHM0>*y+oSv#WZf`jB<-WG5@KZQkg_V~lCRIw`pzPU|c=8HbDBRfn^#"
        "p$;{A6GbWI5hqJGb;7oFA}0*g-;T3~;v@w1mu)ao=K)47FRJW)^ySqUUd$uTZb|QnaY9<$qBgsDp!1LEcDG(&-9da+FTNPU*6B>O(0%2xsmF<n"
        "s?JrX9CdK2Mtk>hdaR}qI<@s}oG6G%N-Gu%-?597TsvzdnlIT_ii4)C>gjfh!-xGcw8g5Jr+qi2RWFuCnXWb|B3fFcP+WICEUH<~WyTxzbYUk>"
        "p=tPa6(fhHHEU?y_U=-bQR(~8mX@q<ON}?RGCKhk<C<orHt45R%BnTeS)|@pgO+#gt(sC~o0zYD*TnYIfBy&Ih0?M",
    "yandere/misto/M":
        "c-qyPUytOtb;ZBRq9@n@h5}P0MN#_@j2ru4#F;f_U)J#27^qdMr#!5UI0;}opFQVysOn}_b+2cgykvS*t)e9I{yF#DL(Tm8;g1hr#V|Z<4`1ax"
        "JpB8^R}WuY{rU8}KgFqLe@^}^-RFGwId%89&-CewxBv9h9}_>md-uCPood?kc}}6t`pvr!A74htlSgCsIr=knPcEN+Y{}By`Sju4<G0^EcJuGu"
        "`MFu}?Kk(PUPdnWhV$**VeMubyEVJ<G`?Zv;^~&!O;;XUO#2X(Z#=j>UETNY-MeodA3r?4ZVQ(7wzSN>e)Tqv|8cSHWwmDKyNel`ZMn-$H~-kL"
        "6+U9-<IDZa_J^0tu{MWq&0SjX*UMtB20ZpbzH;NwefqBr!;_y~7R4HW_UN9w=!b6YH23iHtt}W^w?b;;kKGD=f*q@+cj)|hefd>SmrDu0T>aRx"
        "@t-eF|NI41_4JRA*V*cmd4uQmVkNFTKKAx3`uh0s!@Ij##<x6JuXB5o=lRxs!OuhMvlqAMi}PXFJs|zL`}5RY&EFk4_}KfB=6`tn?(y-P&gIiJ"
        "`Sm_Dus+AX-E)4Ugt|LJGiqrpv|e$Nlejd->+Bu-jD#C9cya3SV~4oY;~USHTcD(aMH?XVhr4^<0C?DM88`F+d4p@>vv<!Wyxj$MzKTs}QL2|G"
        "uI(C6zqw&=?t0ge&)CsXxMqkOI`4zkB_W=k<I|>lzOdd_@4*r`pM3@|5jZ}3dU(1-<~4#D(+ggn*FWD{6w2%57WOxCb$WLdz4;a*N0jbGz}=mp"
        "2i9A#4X;0&mOJ*Gx~#2T>dzh0yYapQ#_iKHUp$YEci=wi_S1iLe0(^!-*)$SdYg#*E_V~Ew{WoDg=Bg?%*%2I%-Drt>-z2KR}G)r;ro}J^*t)W"
        "e_xu~tAIF6`0yICZ|XnZjx6QQuY4Ewa;N1|_ZhDBUk|7o9T9J<zVD^ubl1sFU966XebEQ(=bx@i2b48hJ^ke`hekQw*`C|V@9$)Ax?`ZRBfhzN"
        "_<ViOtIat4>@Kp~orh1iji^_eVY;h{tIKZ?$Jh&${PiEdZE^VU{&ki*u#)-?^kvU_Q|ErUWc)c?@eWr<pZLRXZ^JW|HxRdff7|pA>ipCP<Eua1"
        "(Qkg&VPn5>5HZnI({|+g7r(5XUwxwQVG!R+>#^3azrF_6bK&0U(<?6Q^Vg*M1<<!pZc3=0zwWbnC5yhk1Nitx`&gTVI=$~f_sj79I<q%?mAaUm"
        "k4L_J-RUs((y-HH_4LF1uP;t^K2C4%-)`jn)BU#UyDp;JUDmf>{PuK*z5MGhKZe8Oe9w9R(wFA@e{QZH!t>pSYqIV4S{Jq3x3as2yuZ;}`-YkB"
        "cH&pN^6Qbe_K455uy$GNE4M|o{Op&vtaw#?r|xp<%{VrQ??WTk>x#V%%*(eg-ayU$eyZ;@+Z`h3yRP3G7v7-ByFFUm{`$7QxoLO(#{cPu+xU+;"
        "yuaNnT;=Dj4dD4TIrZxMn7f=G`~M>$zj_!R&JSOGABG?M8HYHeArF&|GR#9AmSNQJIE26JXN<#`G|!lau?%A!^inFuA?6{LA=V*<A!)@lq-jX="
        "km``bkmHckPg+LrxUx(xL#`|`g<%?pDGpN_rp$tQVKx1oreU1<o60aPLkUBPLy@!PbDb>nQ0h>YVIEm)j(9d_R-Y%Yl2~^xHeh5BGe&=Ed>-Zn"
        "cWWGK8fyNV3s&7*hN@JAVHt-d4oe=EGAxz3welE(eYXMn9D^(ivMVI}8;-j;<hwHJl<FqZLuy9dB`@C0;%J{oxyxi@B(ZvwH1buG#>ELPUerq|"
        "sbe~pmAj+Tixpm8N79jHLXNh7RK`c;aLj;3*A%c(0UW2-kuWN+BhF1)a;naOK9inOPR9}tlQQXWOk#^m(KAY+zw=v(9LXekoMi(xDt9BZRe_Zx"
        "bLf&1F;-B_rA0MzZ<Zi6DovyEG%8U{va}#6VdF9%8RIgGFM_3<k1{3_CoSkjm8KYUO*x9HpBVV9f}wz1LAsydtB6LNQ_!N^jdDM#o?^NUT1*6D"
        "I(};=Wh16~fzE_oghXrQ(AHH#qHq#*IjXFpiYh80k%Cgt<D?nnZY*QFUUa{L8|7D2P~)uo2`bOa<w$V|{9xk7Hbp7UOS4b0j;f4UowZn7@bI6D"
        "^Ks|_ML8<ManZ7bSn-Vugd#>EoC;AAR#PZCG%i<?;NA|6Ljl5J0?SHlQlb;j#9Q+iNs&7=6O^Su3wSegK9^e3c`}pfX2my+rCW}S>AEAT#{~1F"
        "j3q@aDXQ%d1<GOnR)o{UIoXD(f+Ls&>ZB;Aa%ZCAp2T3OaCe1x((J@KYI;-%PeONMnz^)S;DMJsOsE`VJN!Mqe7`%iV1=(Whcc0riKHx~MdM4k"
        "XUw#4!0s|jG0Tcs4xkPG&%%CovbZ|yScWVNW?}zj$!20!@-oqV{$8K&$&uzEtY`|&oRzVxjAeD1tY!GTE{v>nWx*~hWmzRLkwu;98I=Lag@y`W"
        "HB5_9-m>Tk+q16aiQgJmzFsWp0;wElRZ3Pav+}5zWfjasyO7_?CLEj#ynP$CT)3I%wBAgRAs3yFG%unEc`DagnaxnY$}6joFpwySqrh2KBC|k{"
        "EB#UPDPdU*lo$G<#+9&k=w5Q9btYU_jwV`&vNMI=x=A^jD5{c<b3LJaVPK&5!nI-*rO!RkMVvw_<>Djr1h)|M>e8K*Jq{QrCB8QssnWth!A;8R"
        "6kBn)5_J%yDfML6sCnZ46wUE8XxdG3@HFL=Qqv$VlBo@4FM%{*{j{_rlQ43MnwWe(<=OV*3Uta{i#s7CV1`KUU6a5uO_$(Jf&!n_J#G>pmgd}4"
        "+S23==uX8t1;HX*@LlWKO&xP+cFp7QTQQb@6G}r6m}c(Lcn!`Q)&ND_EhLa5U?V_a8=beArjnMT)u9=L5++}0X#Cdw;@QkCR5%@jf~H*2Q1IKN"
        "-?4S6+>SJJt>~DWjfz_VDZ~#y6jxs#si9z97A~r($gDDQadxxSqk;*anp8n5YU@RTD#~Gr9gDqk6gWW7iQeaCrc3m4RcI-+LqWYLoF#|n)E9xe"
        "sPu~jX38jo+4KyJ7t?rkR5*$tQ3wZf;=z=DKRi51a{tpf{D1j7HhJ9mBe{Ld04TWuQy<0R8GimhUK*xq1h*UpjBd27+uFbXs+J}Yii8%Eih)!r"
        "|NGTv7lK?v11|0YwuBX@OF+gWIQ+ewsMrK1BqFf=`xaNp)y3;CgX&Brrs`TuT5OG$!<PQ<A?T;ZsQ!kUTdeCVvff*epPc^|^AT5-|IzYZDUWFD"
        "(4;=H2UbO-Hf`pwuqLM!YnVfI)Xw}RA4*jdO}_9`Ksg`#Hm#1rE~7z0_iSP;yFIWaDaWtsUu2bo-5nbkR4y8HUXE*MZrxXN+k7YyKf$a*n#Kjd"
        "xPuU!r5Y>^GR*?3ceD;$Cx4fX%9hpj2xmelP`?7|$8<l%2jH30>YjaN_-xaVSbCuKJ;NEa5*5vvQS5BObxY>E<~P(SGm3s{*U+D6Prgg7L^e~z"
        "muXP>GfJ!Ni`X1|4%{L;9Cn3(J+(Aa-F5P70d`lcKvYx_aT!}Q*k35dae<8Fj@(O%Xi^2VgJuLv(dINh=0kzkBe%16ZpdT>_Qy?3ac+ed%sceS"
        "c)UU&fQgFaZ3V9@65ml-x;LZtqT57M_~kg*?IWq<k=b@6MKw*dlg0L>!qT6YT|$96FGgB^E`d2Zv5Bn~OU`p!iWd$x>$1VPDE{$Y^-oRcBz6t8"
        "w3jk^T$xBq`YiL%sSR*w)T4_`P3|LfQGbDsjCgN*j7-8Vmar}2;QNTIp549s>zRD8v1eYZeJz$gvo<ni3-%yZYQYjS^VW&?NW4j5iO^I@Mqsle"
        "W31b2G!w@grQdc2ykto3O>8geCFS$@&Rg<it!6giW!QYM2(D7iDziKzJ3_OOu%a3XV@-z~LG>?(O(=TW+4OwB?L!ZSw)wRvhr`0(YNgW{E?r5C"
        "z=k2T8i{RB$BrxWwyRq#w>(=GMy6Pf!fA)4Vy4R4Hv00+#CtT_@6mH6QQ+TBZgu;ibvd_3EQ{aD`DF)c#wM}DNxYkzy_0LIo&%+d(w9lOy>prJ"
        "@utLkuD}btiFb@9O#RXm(~l;2nvnSVt)NY%Sz<10bNE%l{GxHlk9QsH{H|=%F{k5qaX*{fS;OHen@a*nH}qasZ^3`uD#0YTo!Z!5mIg$A+bvDJ"
        "v{Lvdc4vz<PzfB#87qO~Fx5~SeH2x98H3fczmt8J97@tDKJcxh(E08fTZzc_wi94$!Q(KKUzwz97CYWu6ir?ddfv*hh)hdL$00)%l5*@ih+)Z>"
        "xawMt$9Z*EBkxcO1PE@B4=TZ;;gT;XEE8-kiT{Hn{`b6gdFcOr;z6&7c}2DSe)t}uzPU*AFU!b9E%?y?za5^WT>PY}|Dpd!kq0w-S&}c#{l(}t"
        "W#TgX;wuL6-nva|gZQrk50buqKgF=Z_|X2jfMJ?!_3(HMCx&_H)`nw0Ogr|%LR`P__TVy~L-xgdJhMMI+;f;TOh0&de6VhrL-EMsky)+%7#YKD"
        "DCWQfi!UA~E@urxQse01i-{w{+W(Eo!>O};gnNRAFUAFi+55CfrhZszdz?L7uA;wkk$rQs=Q=gyP1Q3W>(pbytY<tN8II%KgyPdVdbN0XvMdiS"
        "zByJ8Uj;kqB78bW8xb%5%*XP{%g5<<*lx!1GRzCYIW?>1epn$)4q?3bKps?Ib8;f5OJt`9)9#$T<dm<>#5L95oV~&{b>R^8&N+Ly+`8uA=eEv#"
        "V{A4?rg}T<;7!Yo$GQHV%3c3W|1nxY-j+>o$m(46Mr$jZK10#LXI%9e6z6TO+*2hK6cf(lyq8kKs@L3eTx(tHx@?>;TU_H>%3K*wTiR+KcWLT9"
        "Z3-L{aIUqK{e9f^hEDfStNx`y7j^YGPgqjQrgJ@MdxExRveNhGuxXQ~(aSx0!>2WuZH-$v7tfQ|__Xe8)eF9Lw=c37n{DAXX(icQ%eLydWqZQK"
        "{A3^N`lPcH=GG-(^TfC!fJgK0&x%L$Zfk9o-u5UGTUf$V*1xldb>B5swz^`;xlG)#+vdW0d!Bbz#M)ByeodCjh7~W?x@}J@_A8P)=js}{K1b&$"
        "I3}B|&5mcq&r>DZdPk>G%~Q8>E>G*W?eb_VyH?|y3@EF-l#P**U1yvxvTM(dQuT_}+26@{QC#&uCgj;BFO>N`@7SmakjMSJoy!);+FYF}<7x>;"
        "&WfGwTzJ#n%Vtzm=S8@)^>x$yTR6q@c8Xf*Ow6@beOgcZte<r^VoN2fvdgj3mpyyta@L=dZJvy@q<Mr+Er^}EST_Ax<iBxPPkL6E*G~z=rfkmj"
        "N^BkH((<MAjdM*@7e{Zyi@HYE5&|P=ta`FE?-X-+5r~2A4X1iOuY1dd#yMBC)N6z8Brhv@-vXFazU3+LAxh2>z?A2p;zYi(=E+K0v|p|j>Qd;_"
        "T>5cLp0cwbPpAc3t}`Q<ncFy5$kFZ`?Z(nZMzm9|qEqZw-kFoUZ_1$j6_S}jmTQzKP1)z0ao)zyWNpumUIkIq8Wl>_6lN@bwxMgEjknrr!HB5&"
        "6u0d}@^-3&6>X>H#0%<7SW=eqju#$Z;THUoI8!xIDU)kU=lBJm;rqrooTUDfjn$nzx>htRoS};0Tv=cAJP5I8suFBd9Ez=~p25+@d-G2Ko%~VW"
        ";T+|I+%!I1U^A^tt*x-4W^jDZuqYVR{pLn63<_*{v0uviOdMD}Y=sE8vV-myN_KI?s%R-|8)%$&Tdo)rfBOh$h;<kjUspI#kpMmV=gsOT$OSpI"
        ")w%}1p3JSKsA^S<RGnZglxXiRoLu~yiNa0<^5Iz}Vj9_3f5OGeDtWKYGagU_)Iv4(SL0vkt*ruxr0WZg)m>&kpcsPZm}~UCSS{SH>I}jgw!zJ+"
        "W3ka;^A2B5`D8{RZcp;QAq|g+0NEyA^gYEbg3Qg_Sm8x6=(>Yzeac_qt?ECmXhgkQKI^>FH{cc`G{X@4q?#Zv6<luEaoX{hDy3WDHF0rdz{U;|"
        "h$cJ>BVi-hP_*Q_M}oT*-pV_(bi-k!0@N$3piXT?tYS@=0*;YwQR~Z+r<K}~FBLw*av{87UR>>Z$6v<FDS`m7r*WZGk%_K|l{(g)o1(gdf9?TC"
        "t>PxLkhovH>EL#FPu<U~YbvGQU_9d6dIUXFwiar?u0}%ixjckv;p~Q75XNU_RGFZ1$)IpY7u~5@davvgA8+m})XTo&-A2@R_(>?Cj|b}t{M>eT"
        "%JUh|&S%C|345}Q>fQ~#@(|znWA+d9b9MF=PJ$)q1%!t_2ebLyyxOW;^%DbJZw+BiD=4YDa;Nt6naVoVX7dqkm?e_6-928P!k2TTEP+gFN(`pw"
        "&;wXq!OjLIR2QmJSkC!|tBdmzpht2=oY4cPieKm-@~Es?weSSjkycn>zS<qPLO*H#Ce)gcsi;P3kWQ}d5$&~*DxTAv+!dQ9bSKTuLX_S3XmzO!"
        ";)OFC=<X-=(bfYQC#nfmw8LDW`sf^r(r#XW1;tG$zycHMoO!EjLcX9w$iG-PxXUYwRHyrbRVUEH@^iC)WqhTxZuZ5TJ@2TZ1^uEwPu5?yP#Vx3"
        "d2ei>l@w`LlRMKw(8b{`qxg#sUBF2ht>qjZcTiRl>j^RVxb7$e*LHnssLNK2*}AlX0F-%SSSw?9aiVm5*PK)l8ey_70LiRsB&cr5>SPperS-(d"
        "b>PkT+^uONmcV*25sLC;z0G`!dLVPp-XpBBaSi?pZ}_s0W=rYuT&=QgL2dN{CNxj=U90OQxMrnm@!Kk8rGH7w!9N)UDt9Y)T5-WAioKD)f|3p1"
        "6{=v@runT*_M<OXV_Wl65ipW7eei>-R;yJoul21DtrE#2*(X-EKhhZw`-}HG0rtRGmBQMP4$e^?O$E?%bthi8NH$#^z1KkdiM3HsFee&@yl!TT"
        "7Lk*8aLA?8ezMlpk7{5S`!Ql3*x=yJQ71k^N7G2zO2&4wha+1krLvh%$OVaATlWWV_DIpdPrPWgJnqzuRJW_kI@G%TY4xrI+zEr`_F&CQ1<E?B"
        "z6~rb=IfKW<+OWes$BW!%qRL+l}2yf&EcCBsUpPQ3XEh|VqI-RHS>d(;+<(uji*sl89pE{vfMcaGn2EkxvF4Y@q9s<5W_t?*8={NtDHzGvej7>"
        "ZnzUg%5K^_<=yIi_a4v+2dzQ}VHZQ^Sx~y}Ti}WnVZP+<=AFW3-Z#fC2kz;EYxK^gQ0X8K-t(Tq%DA!g`OF@nsqVUhLuNU0W*rPx$t-m`?`;Pt"
        "-&ohGcPmsJeBnJpL^E%;L-|3^ScRZ1*QPq?yt2l-h7A=uSCrM0cVFyMqfv5jOQF+}1!LIRVI@4mDr$<|(3AUBhKp5MsJ<uf>CH~njHG~o$>N>B"
        "W=&}g%x`_Oy0cY0N2FHkW0bJfT|sN1{ls#@C~JXlFl!`4^28p{I#a$D@0;0mdS}5N$NkBwrp)f;?91RL>n?R9_NrE|$}V*T<4GBwtxV1!S)XDZ"
        "G%6Tl)Vo4Zy5S4Edg~l_*h7t&wHDqj2-*10E*0ym*FD=(zeOqN?6a#H<usZ1KrRSHr=bnpn~patMufH42`w5yMs|hM)5VMB=uO_^So_zes`tEH"
        "c4u3Ao20io=$z^dvzsWqhk--j1a^7!2-i-u4%~>3xPzQ+=5Q-yy)#j71A8cBXJDP(FQ&$e?h8|H%8-1cXQUj|WB1j(w^?6hvw`fwidMlV@0zVc"
        "qHDx^{NwG1eF5=U0zMBWp)QKquX^XIxIg^$e*o#V3Q+",
    "yandere/misto/G":
        "c-rNh-LB+DmYrWkr~?S_AO}rG1cMO`!&6hJ3jsaV4K)nQm{zNX$z)#nLK?U+20ZibUf&949%eGLs#;Rp7giPX<O!0&*n6-2w}Per{pMfa{5F)s"
        "oB7Reb2z;DpKpHq=BtPQef<6}VJOj`!}otVmAL5h9IHq2=5yS9=F9chdsF-V@vFb$zmJ<)Zl3h+<#i?9^7_4>HY@Bl&rP@E*L%xm{P>+O4LdQ~"
        "_u=DTx900J^5%Q@PXE3B9-3^!%gaVnd9#f8c-{SJx4gZ^`^~-66Pf#uUm(w`hM2dO|Nidf-Mg0;1ktbK=7Rk8!)B4^ueXxFd^=qhdL7&@>%5s~"
        "BX-x{UVkgtc81RgW5d+5XV|LpxLxFTI~|{&STgSn`8vx7o3k#S;P~#_Z{NN9{f8&k*o*Y+`}D)+c{g%D7kYEmW`+F*0{ytN;_=<B7OvkLu9laJ"
        "Ca<eG{boBk=y>=0JEYHB-F<lSg!lvyeZGHW_XGsp4eCFB7Sr8ui|^|bmy24qzIf-^o0WIRi!W|R9)6Ec3^Cmz?G6<i?1i$!&u0FRH*s&UkCyrJ"
        "c@;J6rs#h6_5Ik2;3wX=B4@L(xCyf%JXHP<J442s@VLt)Tg|1NhQ?3ntRLFLzS~K0Zh@@9`4SQIdHQgRfagz>lf1jt`76@jefwBpTf6n?lQDYw"
        "{`;-5e)y-oCjWJF!MK}v>u%}8%Ww9&{P&##r;Xa@-+%jVi=E}2|NGF!PP^&)hJ|*%&iBaJ0(~0_+G=avjMN{$+M?(|NV`iS`94FH^ULG#vUT>Y"
        "d1L;&S8uPS$#{IZi(m}{%ZImHmFbe-zg%>3y|nv$84~78XnE*cS8Q$zuC3M{W`fDusoTeghxJMQxWRt2*6~@QyGeQ%!=vSISAcxjmSZ>8J#9nL"
        "y*t(X?oN|0myCOb*tL?mi^B0fjj!O1w}C|uIo(6?rv8~WML~T4w5=*vi#2J^zuAVZZPD|acOQJk^x@8dZqwQ84Yw0r#eG%=w8h3P3j4Qj9|waQ"
        "<Bg9q*G(lqY(hZX*!r}QBz!))t?6U_r>EseSGQjKpP%Ssn=11UYr(mF&iwLjx29!dru-yZpLf-Def+)K>SfzSY@<%uK|b8#?TX%hm)~}uD;lpM"
        "^y(4IeP-K+oW4G;hx&Nu{vYqx7q{yhUN*lpI93J1ZM&6U9vA9idZMZNq(>aS44ZfJjQ7E6b<1(rCGJ+T4f*}J)8@R3KK1tVk$ywDD|7zquE99H"
        "ro__!crSXtt({$Z-vaYN0Uq8xxBFd$Oiy~?X9yp59rtmQDE4y>pR{D&+}q}vcF|;BWAAMs;fANNqc7WDZrXx#{Amm3ZB+U8k`4AT;O=u9(~eJg"
        "gSgYdUMpeu**^*I=jYwu9fBK{#vgCP{av7#w+deirs-Ch|Lv=v?&ISMuC@Go`@44A+m_7cZyr$%*M){%uw8br9Jc-9E?MW@4E;{I@li0iEB%i5"
        "$^E{Gx@!^gF8j`##;>-z`SjI&kKCo(sQOPIA1B>asptRnzOC;4rI>#E(~}Okz6xB+H(!52u3es>>bQ&a-6o#xJ-5F_>SO-u@0y*yxsQqcd=I@k"
        "KhF03>4#6(S#e(}cDtr-rJ}xDE6{!AtYYE&`y_cI;x<K}zkYiOPkZOP>ypBzUyNVi+zoT{AHMm=?s->o+p(=h#PTZX7T10H_>|2!{mWOoT4Bqh"
        "#Fz5#<w>-;$t3S?xPtF@-Wj$@{hP7@*7>%OyaV>Opx>7Sap#T8hi|$co|M`<9oBIZ`Hq`Tbh+t~p73Ko?4fwW&!m?R8!=lXE<gQv|A4-3i}CQ?"
        "miP<Z@7`~SmElSL*u!e8s{TIsm-9DYcOU=lF_m=F=dKiYy>Gf>_|3MEd&VDv(pyG2-bR4e2mQw%pLHZ}zq^SP-~WCKyPvjo-S*7+?HZlG`R1pt"
        "d;8-bcHBeRVdwaV_ucy^mDIe;9H*Dfy4DKi-@f{Xk2_6-CsZ7*_C33GLn3vL^G-bO;$3<Fvei;uefs;Yb{ZJRe<{x-eE;Lu|NPG)qc;iV{K?{C"
        "tHJXh|MFk9?tW4K%h#`6^$npYu65jV(#;MZp3wYtXM}oh%G*}?f9>di&lXt^<Nfr9m&f+(>XR*%JI8!YzF)Toy}d6l`{C`^kHucApZ@Lp_y4#u"
        "1uq|-u!MJP_WeR@<1GGROPD>O{O8-=^-6#CkBYEukM=N7kGr(kKQ0Zo{YmRIw{<}XyBU^G?bpTb(XJQ}d;7a@wspaM-q~6vgm0ejINV8|J_)S;"
        "IeGVJep&G2woHG%K@-1(j7vM(uKOe_I^OOO-dR08=^f)v<I}zE*CKa%+y&m)_`K`e?~01Yf%E;hPpake<NNOIV{Y$RSM|W+`ICFuU;a7V@ve_q"
        "(eT93A@B0QGvlWFl3}e9)1$KDVT0Fi%8-5+n}$u=nQjW0!xI{0erCFF_k_nz|HB{uSl*T=rRed=Q^F3CaYwN|+iQ;ZI$ODfv`KE`^9@G&?X7Xg"
        "T_JkozhCdjx?%Ioc)!xPrC)b}wqG987Apg=o2?JKd(YRV>00TWp4g{*)I8s%z~Kog@MQn<lKyrHdK*pW$D4{bb1q-78+?Am?mT3Dwviw{juv71"
        "_~!8D{N}fR>JER+pZ*XI@sJLK{^Y}`Kjlyly-xIp?r-#`4~IVLNqzEPeW{1g9YQ#SbO`wnM*ppc*dJm%#I#<?+G6<?7ZU3sb%)d+l2kD8x6dpl"
        "jjTrjMSllrsQ6d^P3161Tlp}QL+%c_Kje7G(%pE-8mYf{O{4zyhcO&R3G4-pna{QwEp8mWAel<fOQ>vMKqoU_OLr*YP|~5~L(%YXsQsaaLruR-"
        "QB@P=LoLEaXH9jzj;O=WY)kFCjH>$1HkD;%K`B#TxWgmsUtJf`Uf)$z*$Z(=Miwr5jNK1E4_T~%>3LS@jT?<fM}6RD;n!MO?HCVSpar608^0-<"
        "Pc-c#GDVZXzerg9Ht0zLVlVLYNtdzmq}v3J_}3wzPg*F`4SjpSz#&};Vf~<o4myvTgt9)PV{})6A#28an&P^l9l9S=2tw`9>ZE8SK+=&LIBh)j"
        "BZBDxMW+OszUU!Er;EmgoxXgzFn#6FJQa{8)F~h!Sp^F?cn@fMe2H_pt#@44jV(sTOIx^f5d@8jmAb2VU|-QA^s7kGW(uGQ3rUW^18`x@ML-GB"
        "VubKz@DG9eGKdaB3s@LYRZuhva{s`01th{%1jEHBx`m9U02%8@TQIRLt_M!bHH>Kv*)m8`VOXzGd<lX;7)DECspKL-;U?&PNIv72h(d4>WJ1<6"
        "1e+k(AQqveI>4eI+@SgH&_KRf>_{jk7T30DK_nD@YFzMWhrY}7L8cEFOJSlNa)pkFsj#IeArnN|FJgAZ+o%8$JJ1zn-TXP*L?xrBRYlo7${`~L"
        "&wQ_d9|&g$?W-xG<9EL*T2~?~IN+)glX7TLM0Kv0O`{ANWzZ<&MHwe*>L>$6+**Db<)cyl6=j?#|BNz9ZIK|#Hc_^T5+zFKQ9Azuk$j~VqRfFY"
        "qJSS|kcgYwKMx)qu1JrVMEHn`{ZV2^VI#_Gqr5iCYa<cA60dcw%n@aZC<ly{Os8=HAjur5lZVO{N$!>iy;5!>(xJ!IgZk1il)$=HnY5M^K8L&%"
        "xI>{yPL$+9DXs~&Uz1qE@>i!wh{-LHL$^geh_uW-WM$H_Y>;dN(ul?fvNd4hyB;CsCzQ{5KwlXfUyqR_q<fs%hZY{JNPZGa`_IG#txecZQgkZd"
        "q=jjqG~h_W1`xE3qN9Z%kuU|)$Q()LNCd@oMQw%2E5>Vvj!@bAz<UOnXOMX=W0&!EP6<<H8w4OC(jc=9JyDDA%1x4P;JeVzia#aUAd?O<>EI$_"
        "2;kbuyizWtv88nT)gU<sIm{qK4wOYM%*N(W7Gt;*fyl=7`c9-|OloPr-ygb8PB+Nu$glcLE&dH8+eFD%I9)%RO?9h6=^&I03a3OrO;5olyo@N$"
        "abuu<8?c3RB-a@9a}a_CDk!<`AcwU6W4<oZ!YJ7`A#?~;14|XM2083bC?RZ+n+~kJ1cyI0aXP3STNOKeCc%pD_a|vpPa(cKgATF|!ObB8#7j$+"
        "gPK(FR6&=FlJ&^kjTR;MuS-W1e$PNC)$7q9cPmQf33_A}tg>L0_0UY|hPI=_Ru01@kZU2&rO65hSrE!XZH^SqnubS2m;44A)r<yQr(w4&XyinS"
        "puE-ZDZ8j(8l=G3a_MYiM@w}h(N+?s8;13INhS9uKvky=#hXkePbn`1Wa@be`p;DKdF1FFBeKwtg@!!xeYncRv`RUddfk~<(+d<?pvVG5F8r=@"
        "rCMB!n}z#aiS7C>v*+5Zk}Ko%845Wa%|h>Uqb$yS2As<-@J_)*!i`)^{!(W_cM)7Cf1(AU*Xp@C`!}^3<O8h-htfH)C#lGd?mNhU!o~<L3eAhE"
        "=+GpVdUaVAsz!Q&+#8uALDI#X%GJoZ!E!RjPh?F^6~0;m2n3^zq^rsKJbZM|Gg3f(0(m3xd04+IGK>PtI3x#f1akdvbCDgZ2PFK^KF8LPcKBUt"
        "eb+$otvTfbqXgn71>Y!@j6@I;ED?n$-ErO>1DfC__XtQfj;-hAHi|MqM=Boa`^LxZ&q&?AmKLK_HIBtz=;}GTeP({=!Db=ilpb1=`!$MKd|rm&"
        "ir!!u3#}w6Ob@SNbMU)@OC;U4KsXA2BY2buBzV`6QfUE;r8UcL+gVZR;@U!xhe~%ZQ|YL)(Rx{bSAi;k7M4hs8*Pfx8)-wU_;^lqheDO)c;SMg"
        "^n+8FzKmXak#rZ43T^W$65^E5xw<G)f05D(k0F<5$GJiS(DFJKLoRA^PLxC8VGt7tR;bBt<tofCNS8=)r**`!MM|Nd0A%&%8cp=*x=M+z9eQMH"
        "wRVx!iXL2KoFa*^oM2TH-wI_90=xF;uHOp}%E9(3Qd8mjJTxJt2p_qXz9rj2n9mj@My=!mlz}vg*M(I=Djn+7Z5Y?m6!MBNTZGv{eJZ6F{29>@"
        "q4YNe%xm$IT`lkvS&HIbskULMbO~DaS}45UlKc}0+Lj7^h*t%<s<4L#Rw1pzL+D%<nu@%$N-U01YN>RRLRJ;BY9Ab!T-pE!TeB+U)qZHP`?VdZ"
        "lB@Q`{Yn)wDvl=XRXoi_TmJkJ*JJ&?hL-0jZ}dyuC`u=VuF863jvAw5OBI@G<lML(>N{X$r0gmK4;VRjYt^{UlUfBsa%jn;rT!`)S81{i2qCQv"
        "7d|cXizelPsMKYW%pp}>CA~=Tu!b9M%B5}DM5nv<#gq$uo2@ER)m$xR1$DwyB?byl9`g~ds;CNnRja85gf^$GiUqX{*Oejm1!s>B&0V;UbWthM"
        "$w)A5nh2tdD1o@~Gh*(H{Cd8yz*aw3C^LYnoLy^e@|v#c@N3g&ED4cGF<nQ<>3s;DC<O=Y9KL&tzMkUF-owT*rAA+Gmbk6R?|l&w`z~~UKD;@K"
        "GXDGi@c-xEzOk0Yw3LGZS-=?*O0{vobo~dof${(GYUM^?r#QPi$0sj4wZ_JzHJuOLnjmm+v3r0)r0^!LWw+q}H`hGc?Z?-@EvY7FAGfIp0iEeO"
        "T&@^fRYV3qP&de-$PQ2~i9q-_UvkB7u{kA@{nSct-Pih;CThh^GRxhpa{b$W?K@~YGx6}!x=P81fcm#VQqO{*-$P@4X+Q$p>ga}vAF;b|*lUqE"
        "u1E@-UwvWQm}y!FZ7U+uON{O(=$Bl1!t1B;Z{eAeVQ>(o-eZe^mQyh9Go(ILeL1X@eDCPpzBXHsZk$J6nQ=})+l;XhP~O~e0Yo*R$ofi!CznFM"
        "rZm;d;USfc5O$d$!nF>1^$xN-wQZ+Hk98}3k9J+QH|d5~Hrzy3Z<N7Db6IcBonPA?g(>~s%usOQ@+-+iv*ncDnxg8s8Cz)`=n^2uB?~wi;ucYO"
        "64Io8rN2XC(#!Q|do_vzE3>4FX)2h8E>qvKxd-e-6G9W8e<dpgcvu#1!qDa@7AUyY@ZaI8@ymjt=0})t-H5gY*HGA!8yn-y!Sea3>LSomRnjx0"
        "Sv8BvIScJb)34N*el5R(R8g>q-ij;UsTv!UXk=?EfyZWu2BwSt1Fbzjb$1|btc1SzWOa_5C?iK1A;RcGvZvOam|&+n8R(AEN}My+0tW;vbyv*4"
        "IG9J88JR4$T@CMVw8;DF8cnun)<2j6kMMCYxh1!SvONLaf{?OLlzpOiFqEB`iCqj>U_z%nG*PDEe6*%gZ(@U!#xYwqFiNF{&-LTaPWCuiwb$Zb"
        "#g0U57}ou1Z?r<Kw=IdJ@SGr?+0u5Ykk;>-h?ENlLAoWXYJ~{`6bc+mI2+JsgKshz`3riyGas990Ia4uGCF_Y9^~!r7nC#dl2lsiF^gcfti1|="
        "&Ai**sFQLji?u|0!Aj>!Em6$hV#ik!Iy44`GKi4bjVrlXe9g6e_A@D%pe^DW`Kg{%D)$%1lRkca&`+(XS<zU$ljCd(>#nB+da|x<0=i%5y*n_("
        "wuf<DWmj%`#Mho<d@cANH9K-OdP9&oq!w8Q%9HWe$OFS*da1E5YqT7kzYuHSfLQMw>;}3?>2k=e_aAay+tu`tt9?DnEBSsU);UHKTLU8D83auF"
        "!19Yrk%0|t7e4?9K-G1t8kTV#;ecuoK)PslGt+E$@bC4e_q{OENRpu*dRS^*57_|J##?FO?DgQxmW#=pMokC5=#j%Ouv|7%n=Waahs4HEuXz9%"
        "Ld_!$&lGgBBD%R~=!8}BOg=WTIP7fKb{X!!ODeK9n1H*^?FEs{yEC*Ux#gtsmqnAmUti`(u<W?-!TVMYBE|0;z(@-(xxi9ueP!k3YxinZf`mEf"
        "U`uA?1;3X~pY`zW30!CwSDh5ggnT3VGe5+6Q>==nqteCL|J-~xLT1t}kxhGhnY%xOl(vbgrGs@>8Z<*cShkUO7@(M{Q8hY!tn|C7_Y3{rwi!qh"
        "qteJ2TZ|mztJ&SC`FUgF<s{viS`|Tv8h$}n3HQQ|m|scow#;h4H6@sQ?bnwrUPDala;sl{!mgJf58=m8@*0AUd1!(<ul4JA!=l;M(Ty@ZJ?^UJ"
        "tUs)LI%N9Kl*z0+WOcumjXYpw$N>g>$!i}n7N>=gBo?khgQP-R+^t8v9&9Z#hG&kjIW@1>l#4<x28S%|+E3DKvG*6H$Rd>fOd#T>xos7D7auK#"
        "CKf9%Y)IF2`>UBNuAB;#9Rbc;2*AdI#0SE`&FlIQ*YGp?AvW01=HwA=%W!=yuY^`rexW2K=Igg6Q(+H>aE*%mB98qD3;FGl_PC)vw(ufCDeE?D"
        "fhncx8#vPlXeilo*(T~%!H9Y0>$5B3W<gy?gkTeXxES#AIB({K_U>VB{PdR!IKtjuULS<Vg_tb794PR?02ba7gkSNig6)+9YWM=-qLQnyjZ%X*"
        "VxVBMiz)&KN8!B^UsbLK<*45Bir!$a9YlS$>=b8>ly9<z>krrKjW6w^w;pcdN$sCxJvNT2G*o2)$ZX^?IZIB>^^4f~8X)2MS^N$x#;pDA8yG~y"
        "b&rpOO0?4EdcW`Ws0m^^nBc8aV<n;T#uDU}qbYnnZ&K<yDY8n)3Ue_G=KRTE-4jtOyBO?x<Y5(axaFSjHyd{R_3Q6d;H#}Q3T;CnkJn7jE)qiW"
        "vyL3e7QP6-J*qM#1a&QaWAKHoTGDkvmraOW;d;^i&^9c<;;W=+i<Ha@h;ZX|BW=vP_cC_J9UFfwPc&0|Yqi!!NOWCyA>(^f@GH^oR}&q~z?XL>"
        "F2`{5yXkt(7}mS{3ya^E=SBJEaJ%BS5s+V8{Ey<||3t0yru}oHH@p|i8?jyb^WjgtwD4y8D*hWMX`LN>wyd}HzRk(b<8>Vm9(QJET!_Ao<Mqm!"
        "9`3gf>5tckw6kG*wwpX<y-peL&%%g^`0RW(ZRIi>+6SK)))Ubuc()UYc&VX{&u`k!;t)I>+i*Q|xvL)!Yx;K{@oS168gAB;-?*#S713u`Jy)%V"
        "PG95gt{XLXo#z}@8L8+tYK9qE$Lr1bMa?9X_LTa@ySqA9JbtU^?7KJ}JD(0)olw}SAn}Q~iW&WSpNDQ1+!vq4X0bh~+-spXg{#+>eY)P<ZR5~6"
        "8a))9Z5`>2Uxd^-FC*M6KUzspK!b%2o7EGE^%Ag$<5sBT$l~#|oh+PumR;qPeR_ECEaXe=?)(aqo)@Z%-Gw($wu1RA?+)o*Yfb~!?>q)K-_{L8"
        "Up$7SL-p9r(|a#2`&IKcP2Qu0o%m>s<y$OSxulBd73Q+l2fVi4@%D)en1(klgw&HTJa&6Uz=Z3qaG&1Uq*{yFY8u1+S*l~5wUpzn>v};n6}`n6"
        ")9ZR#I2bMbcx##5=G5D#K6#^=C|EYi$)b-psOx+ZosT|S`t^B=aqO3C+(;-FT;;Zop)J1LEIzI=YjwbK1Fl{YtS^cB<nTJ-`evqw^P}MsHp43j"
        "O6L=|W_AcLj~jh<HFG_B9Hp0bVq<2%&TC}yhRId>7BU>pcu(PGRT>{WzVWv9ifOz2;%(iV^-a_AXOhhHKlDG;mDkL57A>@>)SX2(hB)ihA|3wh"
        "#PsP~oaLK(A4RXHC|^t=ExLa4T~nTOp2E0{WzwtZ>Xy~?hDjXAG%iOGkb3)9Gi!#WU-bI;;-@TO3ezx2IVH|~>aAj3I!xTFalI29J<pIlo;=dA"
        "Duo=)q?dIIpPspRTwRFfDPdyG`jSqiOl3L+WSjycb>{P!7(XWFlZo};)b5&DTk#W<S14wOrv$IOc)WBoE8$b;wHj4Ty64E6WwA0%;Z!V<3gu(c"
        "KN!`_`abi0Dsv~N(sR+-w9M`M?3HMiahYe;#ag-E#wy2zZmUMBbgrNCtQn6|zTS(KEMECy4Nv+k{*-R9SDw9|nUxQgeAXO#dd8-DpLVI;QKQG{"
        "oV_a1AJd|>Ndr8Sr_^~`PSRbTvE|rS+l?NP0)y_Gy`G8Hwkvgwv}jalZsVsr`8w77!icmgD|>wQno~D-Gj`S+s(J;8IrUuWM%u~xM|SxXmPwc7"
        "vu!$egYZ%O2Yt-5{w1dV9H(hP!;1Er!RxeTj}us}8sQl;|H%T2<~eDKG3W^$$n1qn<2HN!$!MSW)XPO+6%1!-Eu#}O#;Q)`eD*q7Wjddadcs*("
        "N#9zT&Ng4LJhQYp6~zWHW{nAxlhzI<C+5}61%00VL_AHtwn#FehZWcPwD5@z({es*?b5Nz_*rY2Ig1A_nn9^jo)<G~6sj~T*)#IuDFdF1G6NX3"
        "jK<Q8Mf9&Y>`jZuGf11tQC=kE%%bU$OV2(|Nb2!3=tL*SbPCw9&RAh8jvG7&G%r{eg!}9Qnn52p0cXaWD7KSYXnDS1jVuYDmvpk#a-Ol3#ureg"
        "*Sxe?tkx`p_RyXFOxRkU3;t1I4)zyEElG;pW%75~PtPt~pR{_}ZL)V~OI)y-WW=Ut+nVngJM*9BS?~o#07bBLkw`el@1>s(^a>ki)|tu~#LOpM"
        "E&NNuXsKu0I(hB0y>IaPhshG@oMglz@)!F~BI>H2Uce`IES_x;YIr6#9+xv#lHafnkf73f;x1n~c|DGANR0>ill4reg?NSiu%Q0QjJ*~a9U=KM"
        "^W0$q<%LxSP|a*cm(c9^yktjV+t)sogkAlanZu}1yj#GQWDq9#j@bkFlm?KLHD}B2l?xArOr)QdMR9Bb*`D7k<GZB8#|ja3w&z9S%LIA^bIk$b"
        "h=^x<m!2a1ke9#}<KRwq#fxWq_e^Y*Ho<&DzGfMSXu@^Vk~5AX5<Zo6UVj`<QbFn#SM@%fvI+MQd-1qcI((40JtL9wNg+q^sTd~xvo==Am0U}X"
        "CKGX1#w^jJ<PoHky#m?6*UORvtKzI?!Z$UWz8Cu`zLSla;>>KENWZ5AztE@VH#*Qf8W+;#Mvk@pg0IMfl*#nAi83NlWR*g;1XDt9A>Lzge99Qj"
        "Cu#uUme_ulWaM9bkBA{Xkc)G64AEPNdPZ`tIXTl2HI>I&UUME9gnG?<mb|ko4d-#|3Opc-R)~gdU+LE}Qqe3(YSh`sEEkcU+6N41eZ=Q^#<E<G"
        "A7rr8kpcDmIX4~ZPqIItO^;;i0_G#``RR(5AWF4^pz4Z79!_nbd}aJGa&o<qmQI^QQ{Zeu&&$ynTb`xL;<WHRcdcpwiCC!F>FgYJvL*}q$*$`P"
        "9_N~Yc-4V!X))uEiI`13Cxer50{Qo(EC<?oB2|Q{9j#cWWmBz3*wkIZv%gaZxf0}AjGTlBtR*Q5RRid0<76(?P#UMYQPr@3i;=6z$I=xM{wVyo"
        "9x7BSjuI2!mH){W#kL@$25LEc4=))V@st~6day&}L@URMDnK|v`h_a2Wt&OY>(e-weHT202!D3Ps|Z(ko}S^@K|E!Zqh-dMrDxZq$WG-_UHwrh"
        "xn`5S`J6Mg%G|lu&7f5EYDa`reVVGPzf`o6nLJPaR7Ep4<PZlGU4%e+i9XQ@S(jYiA{Z9Lp4E9D`@1GO3tE%&kG{*6%j$V}Ve-AKikw)8QQ+z1"
        "SVIJy%96;dldIN~eS^qCci;#%xfaDkg;8hxj%e*vKT!t~Rfs6$EbvUmpr;_JGgI*=_F_Gb!-;C<L_Ic>i%zl%Rh4Q-$%;16kH$5^*lZui<7GwR"
        "gzD#{b*t%8#L3PK;0GMEik7uGJIj*T0`Dc8faw*_PEcZBI(tMQdV1w~aXeErpwp4W$}AZhIZ7zf6UmNL*@|tf^=!{Nw;B*x3KfI|%ft?^LT4Gr"
        "zk+m()aX|J!+Pu$4tTEVTh72P^bFi7_}CAL9{iS^SI`Kt7HqKAV{)}@4_GF5F~RkAvL`1-9Cw1VtLDI?DU_%svhxQ1q{tI|z4R6);@Q}0f7dEe"
        "b-L{(%_?eipo4l)>z#<MvTq=N5=B+<Y2Hg8g9boXa=uY5)X<)>z5FkDWQwjmz-aR$>Lui~x42g!CnN9NG_axv+${KD*SdxZW*n)hE8NY|OUj35"
        "@{J@?jFd|tDbX$@=Vy(gC&}&@*v5^cf|i(}*OTyd`Pv1yAXm@D-;;fAT8u6mwXK2L#j#5$Bgd@v)hzCMoFUR;JtnHDN)_Q=COUrOJJmRJ{cQU-"
        "E4CVJz{=S<BaoAknu^i=jx6g8F66P2YQIrkqk3VP$jLe{P0PYs{|PA+2igd6o+_MZ>4=2g3nRo1H0eqp)ZDTSRTACGxm){hkdQ$Xeuvk9YWEJZ"
        "A-}orb8mHQk#j*`vY`DMd(wXqfx)>mLb>!5RPDqO`@8vsk(d#j%bZ)4DcqrBcgJ4UZw(27`qw-Nk}8TytHe(p-`3*3naDhmwdfP6L9C5pi58+F"
        "F-IBSIZyw-9r?)1bE}h+JO3rQ*PucTYi$#9%UpD{&d5hs+IS7ugDUa1ohv#pY;Iw&=ZcY+tW=YHx-+7~UC1BE;!M4eZRua#u`NW=!R$b@8MQ`s"
        "?cX>MJdEf{CAG2;RMyINuFYoZ>BU?Mk#Oz%gi6fgDo1`x?{I8<4xEzNgB73FoHb8W@!HMjbg4zf$s@tNlJZY<=f+6$en+`n&0aWi!l;DiDe}f#"
        "Th{FGdiMyKj?cb>hUZpcPp%G|9$Ke^j8xQ)HrcU<I5<;pVY}#Rt<6LpH#eXdh7DDTxkhjoLq8)+qdm`DTCdk?t;Sk_zc|;`1KlI|d9H^R)`(v)"
        "3)wj<bGWA_TVyZ^GR+1Qsx>msxpkfN9NFk47TIEOC&-NinTn3w0qaxTF_|lvEh&BmBE-qLx1_%@u3T%FOG(aCxihZ<hB@m<$Pvt@OmGPeDIlN7"
        "Lbk?Utm%Aq_p~@udS$0pJ7qFC-8L1>;L71VHxJ})MG{qLjwjjU$hbgPfC=YcS(5eBKT>0WbN9=Q!wH-rzmF>~loodZ1;2^zG+`sbWHEPVeok6("
        "C*JXy=a!W~>0-`-7~5+VjgeZ+(SZaRB0Fy=8oL^?-mr9XBq7d`y-tfO7O!>XyIlKMX<;!J*J=i=?3H(}oRi~uz@}t4Vn1DAZgzA}H<-DEnZ$Qf"
        ">nQ>lCc6_0TYZiP!5yZihm3UAhO|cA*my5hL2xFm8}3?#+v==|93Eh+$Vb@R70yCWnOlWWoD*l)CazJOUCh`~U7LF}<`?U(#d$p?wXTi2%Q133"
        "8b@@&+{0?=ryB=JK5bPKXGhmOzA`(@Q{%Y*<SZ=0K=mbkC+7xuHdaH$<g8s_7AFEC>?NJPS;rIX;!L(9V%qQMHx=)UvEpni+;U~h(w03p){V8%"
        "L69S6$Nc2HGnG~qV2h(GPr6~V^5&4KHn9;*=IGqnVkWcs8a)$T!8ElB8SS>{PCUcrqjPC7lhk<K#*LE|TJ=tbMpAd4A(+>gUBfkwmyAwEz<;^R"
        "UfWT@8vzMSH?Ko4%9+LN8CEMNql4;(x)PnZPs;XF;lk{t@5YDGg*nM=PA}UdW>5~&U=QRi;^P`FsWx4!lMR~=iSd)KH7C?~T`*+Uj+z-oIhycH"
        "*V?vs^DJUA@tvw4<bY42mpHwNNMe4hIOEU8MrR&-aZWe?T#|Psf{|<<%)FLaWmrKx)bciNYFW9dJiC{KNpz<wf8*LRnOVy2Us9c0kDSeQn`KpG"
        "n;hTpKhTb6gH-qj_Cvs-IgMP}HQBYCwC(zKYQ6Ee@+|Z`#3+-&n%Vq}V=K%|H#_-<hP0KJn_XR$dG&Eu@pHq+;JqTcG4u(8kz6k@o4=b$m=+kA"
        "l~FOfJ-I988$M`Bm(~fjy(wp<?2atB^U8FTu&GpkN0>@i^?fkUGh3fV#+=P8nGJI6m2Js)jcJsPh}(EgLtt_ZkOtQ~^1}``gQribKg@O5`)1dr"
        "&Z??RI@i%?tMR6_Yc)Srka-OFA@8s_Lj=%mF2ekI>p_hiGqK6JizsczV4;c+$;@<zAGf}qNI_rkF5X$3yWFi)5j7TK$&M$*S(4A(IK!Ea8_$8?"
        "@Ta4NdtuE2!$AHf>$%@4jq`Su)w<NlJ*oF}it{MwLoV+rmBkUoeP3~%?_Lj%Ca>KLXm?*sr=Q&`IUlaQiS7ieW{~JQ&2R8bXW_<LxBW7y-MVs|"
        "G`9^OQiw9dIqxr+M{99rt=MzxNW9CFynp9C$D#F--oGgBxQpW?e13EkmlTQm)+{LXW@aDAy&DX;;|aAaIZgW}bkVLNVdGi3xw7CIl8Vu_kt3X|"
        "J^HN0+@l#_J=IYsAH71`w~+tgvgnklpcXUa>WInCiqou;__J0)-nj)cvGL08p2;|_TZ*e&ucn&OSZft$ajfX-!cou_MH$U!vai^p*pYcJIh}rL"
        "LWWikyRHb0X8`SIv*xN6%&rij2iK*}fGAqlnb+DKzRh_py!ns+1Lclkh5",
    "yandere/letras/P":
        "c-n=S?T^&R5yt-&@Q90o9IgAs?QW!#28$0U?5wmTmz7|_cs!mDr$mBNls$<fe|vsUwU<Q+r|gVpJmv0sdFrXEhR@9}%`+F<W@(;<u5JF=JZm25"
        "Z~8QjH@n^8&4=CYujAeH=;3er^kLkMyWMzocldOEdcD7!#_8*`7l-L@<2VlUczqbh-Szn7>dF1{&+l)>=hJj|u{-QoGhY67HND@D$MK_{zj*)j"
        "$?pBMJMV4|SC7ZT;}IXmoAJx-?TddsdUV)bJf6nG4YFx`J>H=GBfk&3=YO7VZy!z1cjM#n%hmY$ZaQ4=Z?3+4+8<s`?(_b`57Xs`pJmbQro-;="
        ">h|{f=KA7d`gHf}r^EQio89g0tMPEP+r62l%W2y0chfZe1v~qnej5+}7%vZVJ0iQeZASaM8L#y9`r~gef4;oq_tUHWZS!P5J$<8xd*bHt?#21~"
        "-7on4^7Zxjwwo@y_fPg!!MJ~V_kJS6yVr-C!+~I)Ozq43ar*G|$8o%E_Ak5X51$X0<D;veE^zPq@>TBk0J{G;P4m_B{fp`1;_&YBNz*px=Goh>"
        "eR#Rnx1sIZ!Cs|xjvp?xWZAbawQgv;@4j4aU1@#SdT;N@KD~T>53SEF90{n8ZAfj%ZIrp_|4UH}ZH#T~+c>nbv^@^sP;c+l_St@xHkl>e%iZMK"
        "6xzhi(5BK3t{uMBJA`&H4Fgf-Hg|3IZH`iol5CH1(oJadV7H|$U0YmRd|RT_7T(~|;dJNjgYE#O1D!5%fldbs4!OfMsc{bUzzi!6c${}!+<W!_"
        "kye0?^FzHYvV|cRSQkRI7W!%n(3FTU$QuWKP5?$HG=lAq$`k0e!BpB6bzzxM9Z<QxnsZ?30Mmh^13j0NUZO~{<`Pe3C1qujJ8d62{jlAj>jv%z"
        "F#;_E7BWjR7C_OS0i**)2Z*j9FUS=e)+(YN^t{l+rUyX}f|gtS^qrn#y@OPc&=a}`OfN7+G_TYl6S?eLAR`Ak4{{#VJW%<7EPk~ZWyw{GAcLzw"
        "F6=xQ`JMoKeCqK9e9RW^cs#D($hA|*5S14oAmNF&-m@Mgd^UT6*8_;hiZ?DmD~YnAL_OemsR0}hIKB*<npo9Bw={hJt>-~-0TH}F5};h5N&_H~"
        ")8Ou7vchw9mzV-@0l<Rq|3_&l^+NeqVNlUhwMDmmm84d(K@?YI_pK3&!bTib;J6WSE)KsNz=M9k4xkZwMbeoc049Q^t$$b)f%*<f->ij}0i=RZ"
        "0IfiA2fz<danqXb=^pA&H5~Dj;ENfNtpM_YOod_*Da0Z^BwCX*3aUyXK`Nc>)dSj7M|0|QpN$hTE3Qap713!SfJB$>p{3jT&XN<of7dog`tF}x"
        "``tHG1z5e*O2~yi*!g?wfA6glQ6*FzdZEuJdqV`EAbcT5*!cSY6_QiHph_qb)rcwY2YbiuMy`6@U=Opz!cA_;)^}BsJrI)`x-^yOS}I13a?}3p"
        "8{6bi>Ch5#N70bE@;&V+RZFJjkVV&NkiiIN?mEgu#ppD%<ZfqSS?dw|kqGk2?M_x)Q2%8qv+G+crb%@t#~mp4>c|$p{59-pIWC$vKGzFlP78Zw"
        "HP&y*<r*%0H3s9qT2fmxMo3;v@!+cWqP2di?G9CY);#7}j@v~%qCeDk3^XS?gPbdpX=-=Y79W@caA`{}HY)kO*rUYgETHxReBK7WCO$Ip%D$B$"
        "<UvUk2vVg%qWPht0okNQcu?8Q)trj$ogEcepwX;3(5nTgb*a`wUlgQZq4*>&ORlV`AG3bYVFS5p5*U2;7M_6h`96D|+2m_ESd3oUinluVMdgt<"
        "Exl<CXb1olI=_8O7PsH`GD-=ug-*4lT36QYQz#&1WBUwFO<CPoM<Nt}TkvU979TD@RO7}*b?x%-%qkd}4pdUxeao3%jT$2&r6o~2De?gN0Z!V("
        "s0(@D)sXscLyOyQedATH=j@YW%@KxTP%`fOQre<Z=&6>4wON*`>&khVRDUdL+ofLQD3GH-*$46ybOy_t?+nOL)Umy~h*>T7<^n0|)pI*rX9OK="
        "8bol=W!vqT8I2-Q$-!Lgs_BTQkt9VioJ2)UPwRxJRer!VlB4LivY>5$q;0=d$ux&%>;L6l`&JB-#71}uCUI?Z+0;4F4<_+#Ga-S=v9G&A+dOV`"
        "R*0#S0L#rMmWbeemE^i9=}7ENQmSIjLT?f{)a)CZ?m%l2jE~KBnn)(`+b-Nm<_^qnZf_;RpBe=u)V9dBI5?Bw(1j$xGenc%&<{2CIP@mLp{H7d"
        ">cLd&--2?Q8ie2`aVC+AaWGq<q9GS!u4_WwMJtWj!k|GkJ4w|0%{nKF=0+0cXtuzhaPx0T)Hbq7%7d+Jl790?xyWW6VmIp+MKSA8y!mnSr&#O|"
        "zIoHwsSb*mBvyYk=h-Db%zx+KylF|PEPd=_S>hU3J~O6g&#RAN3Cob(O3%xjVp3W-Dz6cgIKd_Eb68G(S<Yv=V~lH9q94}OrEbnz)6a>kEQ3$W"
        "><ia%9yp`TS-(zM`qQFaIZ8tx^);-fzvG`AST#?$Od^Z;dyJ>dLOeX>Gk<aI=NymrE2RPLCx1@dFFDS6Sx)OY^$<1BCE-K0;?1jEI%KPSJJCN&"
        "I-A#q!&=OG>a;S?7Ev^OqU4Gfd{)C}mCjrd^A4FI#=UT}Pmq)kC7~zvv;32X=50QMVV-BhQh!61=f`<TCofNiEL00<rA5dQ5$j8Lj1ryCmO(u4"
        "SuC|DqAVaGUB}qZ%Iz^Kt@1M^t)C6_JS(EoS@x5ms#ly95lkTBm3-x;TNX(Mzskb7ba>m%>v2B$b*?@S>+JQpbV9c*1;jxZR8MOr^YRT~qM^9z"
        "9-pv1_%k^jus?Xowcij$7dQw37;Frg&GX6-@pe8&-IF2kInIW5PD%HCf{mg%MoDHv5q6OQ7(-lzofa=TjT`I9iz~#k8n&=|jmn+!G^jd!G{z8-"
        "v1Rtkxb_Qqy+9QtllbEmGr6N)R6zp2x7atkVhwrL)1K(5!~|=W)B$F9PRgKieT>AS?052{pOyO!|K+T;XZX`eQpk}o$@H%w7gZLY>`h?2k{#ie"
        "%r}s*D#%v3SzehZvwRmC#0A@xBhnvLRj>#?h&$4(dZfBxovoa;OZb>v_euAX!Ejk4D`=Zn7(rHHjIcf8O2KykrdCyHOTsxUDM#>sS(Q7gkNhkP"
        "5vrbL0lll(C1#XGdg(&*eT5Fnf>`ZUcj8jTnP3cO^)_R~Dtw6F{5fUyszD4S^X6wfC)MEqU*tczh(b=;Q1<{6>kWxjrjs?)M6_C`mWe<siEEuD"
        "QE!XHE&SC*Lb7}QI9n##L3g6Uln=5`tSQMiy1=?|QY-}l)zXY*@an8i@Em-S^~q%1i;6uh{1?J1jL18@ci2}H@I?KL&S(fP@=C0XUTj)bb6(k3"
        "20)0qJX(b)Q|hv-;8nix>$HMfs=c;mlMc}-?y?w@*`xld>=R)UtNFC2r*$=iR8LD1)94%4k!fPea#B82W$Ie0T6GoGre=ZoJ7iUdkoPmuDcf1`"
        "C~9SvyeHKfdCBTAJvC`Df@+QEoHh@^l@6)TY@e%e;+}pc|Fr`%Ag6koGc(2Rh<Oov<<-f$qq;>&%rDKtB(AFGC}(1kGNLL8R%gOih@EV54i%-d"
        "P0@<pLe3ZKwdR}ondBi)7eysJ)%W76>8$(<Lnfe*UzA_X$3g?|#0LH$q&ipC>)vnva#mbDy<AluGzX%lSirJsPh6s&RGZPPufj*j$P;x}*u|^2"
        "ym(b(S5F1%Sem>x^)#WAO|C^82BpsWaFR!<R_mH=Pgt;?Y!c3PnjqF-bE|S#XmXOz)z4`2qPGF3T{iR2npsq_X6ag)iS<R5RgzHENkX4IovpjV"
        "7qm&IkYqdf%wnCLJ@7}h2ENj^sG}b3WCEu&r>wg&{dGplnmeU4w3AIAa1ru0FJ|L_^~0K_Q&#O*S7f$}r;1wKSBK0q-r_T)0Ts)m3Uscgj()b2"
        "lDZhxWA{2Ccsm!_?%FkVPO!6?H_XL#&SUyi--ElF<=N)QhS6*zZLo8Woh#65rv)li+_RI(sxD+z3FewSTB*C<=88@8)lPQW>+9s5ZC-Q6SZ(rB"
        "=O;TS%+~$XvDKgJ$wKhaLsP95O&s;!VO_05iYZ%_Stq2cblPP--)4=bgKFP8JTj_`4yQV@PM)ljucpUlkSgm4;)CI7{HfDnmHkw^R<sID>L>D3"
        "NUAf)`+z4l>*r$3&>ZAclhjM4v$uIFf2~g}^~9uJq#Uh$%U4ZQ>wY>bYwoSec(Rj~W>7toX!=-}!$X~HK^-4d^XId8n2gnmOVdZZ)@ez-!n&4@"
        "leSj#T{A(ouk&m%j;mjvt+S|C4|%J&+3G0iY(Li?GOIsZ^?^|H<v$Z&Xp#",
    "yandere/letras/M":
        "c-qyOUvJz-mc_qH(j8@X1uje$i^XCvSab+I7_r*}dncpC#4$xt?1x|nkOqU*0ORDd@A;jgWaqy#n3t8rZgw?Ub?>?No_mV=$L_DY&q7`8mfdGD"
        "R=dCLKHGity`O2iJB<3dy}g~LkAD7VnsnKIzh7VMk1wZb8sFUh%;nSF)p0+*x*W$Bx36BzS6AnU!~Hb=#MRUM?9Ev1FJFxNnYmw#<8iz?TwcHV"
        "(bfO^<jK{3I!@!E-@oLtae98Ik7vj6+4y}+{_**f<N5iMC$D$Yet-FwSI5I~JpOS!o5u0=PWQdMxPN!?llkrM<o&bh_3jEBo`c0p+5hb{-oAdl"
        "A78&7r?bb)|8)Fnygz&S=Go<blo{WAGUDbp<Fv}dXXEE*-%g)AI5*xs|NF5TUyU!{>dNW(Tr(bTznu2xS5-CLjnA(x_uI9{>Asr&d))WTdj96B"
        "zY@a7`?JgYyTAP9@b-)G`1Z~1V<4LIai6FC_+@{2x8BLS@%}KDD1Lf%_w<|R$4B_4XVqc)`?!DgRuMZpyd1Y5oqT$D@y%s^`|S99yY|!L^xgR%"
        ">)Yeg*Sq73@BV8q*T&zUpT8L|_lK*ytNj-rKmTalV4KE&e|hm%jy<35zdQWl>decJ`*A$KIDa)AKR%AHws|jK?Z;0q{`%@;1>$VF{j`2NPgie#"
        "f2n9Zzx(q=^=5zk>dWHYwEyhx$&>x%@o;$<4~N6&PxIFY!8T3z$K&A-7n4H!#kWU$r|I|m@uGTmdGU6CHeFsEj)$l9;o^98_U7`Fr>~|b`Ni?_"
        "w#U8aAKmT8&kt{2US8b1x&8dlHy7uB`1EC6AMW?}UtApi^Xl@rKmMCgd;R*OkIpX7WSRnSf6vQ$JSu+<w@=QWPQSZ*`gEEu4z)975*qvJN|D%p"
        "4%76lrjqryw@>QB)#1gtjK96t&p1ubcGd2*`|PW_`la8d3RPRhs?%??{idp~>VN7tS3}ikQq9s<jb`lm6CvoY2~~(yNL9#HTUV{tja8etzRkaB"
        "m3F9NUB#w~UL@)-Rk5#P=C!M<u3<G6OjXxbot)E2u2Nm4P^BmzKg`3_RVh`euhPIueQm$mst;A)vREHkweP%q@?f?#nLn-C>zV;)v;N|*16WK="
        "RTh+WH8j=GRzp_}eKi1W{jj<X&}&o6*P0kMb*u{LwJ_eM(O&};O(Zf+`uRLioYHoE)}gBdC~C%_DT4wThHdetCBD21$+j$5KI<yQ(w6EH1*wS|"
        "R+yrvCguS=8o|{Fpe7DKZB56~*qqLY+x1TCc_?qb34UWxa2PZp!Q~_G@~26RX~AChaH;NSdX4uQmm$oSos2%yIto&wDEx#?nJZ+sLenTV&7kRq"
        "=+st(8ilCj1mCf|U<fs-uRN^dwq({h6`}7`B|)AAg)AsCLAVFu9)x=k?m^WeyF#$1K~)ooz>jPTEl0Dx>jt8tDHRyUs>Q6vMsPtY3oA@Pbre)Z"
        "LGcMHq9EIY0uls#5b8m76FQA`8cPmFNK`QIx?R-}v_cT1e5Fhe{SON{2;(4tLoUG-x*?bJB~bli{sw;oIcR1f$c#$;AY_A(4Fa>(rET5n=ydct"
        "G=?vHrvx{69J;3^fpfhDm$cJ;;fK&M(gyOfw{-xaQ32W1-S<pu1!LPro7XDMTVcoHpa~lvI&YQeZS-uswSv-z&s$%@S3a`gYg6r5wTbighZcI&"
        "0K+hvMP%eWwu!Cc&?*is6A96_Pd4RY?MD*$g}+u|ZZk)3gFqhC#67K2{6~aHpj(9oo)|Wyk~v;;4TVB5MG=Z1SkmK%i(()o@Z)b|y<z0Hr~t<X"
        "SYq>i`ixM2!xdVnG3)x1ngh(Gr9GlARY+0BMU_xgY&kvzn5a0%7UI`Js*~Pfjj$Qj@}pdj#9oL+B1Hp$#B>AQNMVfKMuqxTL>8H=!|Y;F$&8rb"
        "%J(pd5Lmw@fUZ=4IKnm(o#C<PoR*_=RoZ(tso0`ujXWyn<wm$nIFn5x6{v#FCFlnDKr7aa>o1n#rr9dyaVRAKWsv@uOUie(T@A(4PDR?)zL7<`"
        "nhSbk)7AMs;wqMQs^jRUlT8U-Q>H10KAJ4Lrrn4>+xvz?-Ll!T4*YzG)WiFkuNseb#ioTV=gHQAOG^{#$cgp=xvmXPFwW$PTb$ZAr)i^x3^Hms"
        "U0Vo07&^3vn6-;_F-qOfMhUL+E~9}9ZO~D+y2S#eb=&}Kvy%+T$+&drm)3T5rGa;1<&OI3=wRH}{vdgK*B_^fWM{&l^XOC-^vPt@^`!<oWlg8t"
        "=*SH$M1*7nQ!ZYJJ3H8b#--ed&I{|EZs053LIbqCDgCMR({A|HD$}${xsz(^nN+v$lY>rE%~3*|h)45qE*(b-427`ZJf)G%lzT}TAji>bGCnB<"
        "QVDzt`Ri(TEm`~@P4)lf4*`dqfg{}Gqy#Dy0xabEmDepvtz`VyE*+sWv)H2n$>r3)`xCEqbjXUV92AxcR`^#~lAN>h9rZ?k#ti<3QYW@2KY)|o"
        "ohSvA@5*ZxmCE*?TU{lfmYBVe(oAWte5T~<ZIu{*_}A3!#t&`z*qbVv8u5+DmLKq#i0ijn)0fG;kz#M7*_F}_{6$Y29@lH%Tbhr_8<S|W>1Gj0"
        "QYNFAIlApgzU4P0CM|87D7jBI%7LZ>GC*nwlQSo5I$?t+b=!Mi4hoeqlxoj=8JAZIV8elZ;;7$X8-W|Jp!L3!GwAgpgPZhdLXcJnHQMjtGkOL!"
        "t|rAU(&Cb%F9%|W64dq3Ds{*PN%(!BaiMjElnjo=x?~8jOelo5FH5MCgvh%tiZo)ar$`1NA5?V#@<U0YA`=^4-HS-WjYOSlG3M*xiVv`lz0u&l"
        "8*)h`Wa?woLgvuinU;$7)|!Zd0lm(~UgXbql+CDMY!Mmk@C9S5%x@dCxyA)!i(W==hb_j)^!O|GwLCqbnL9pW9gdP+7(3X)7AjQYw=IfXE0FV%"
        "2M)*;Sw=Pqkv8%@`bXCYQ6C=D0jD92JEZhLpxg9e(QOmT+;S-N8-^I!Dj>A{wkP_qb-$T}is#VxNN<7h%ZKJd)Uh!UOSLp=1*DY_`5^m-SnTVI"
        "S?sZFYCCYy^?AY~R#7A)J1#JK&wxmDb1^*D8;&;U;d^8}`hRdQ=mv|a*o5Cyx+pj0M+^__p;P6ghmrM~wdEm@jD+-foCFUl_!#(8NBJIUPubOe"
        "?+bv@tuB68S1fc}lqC?FPtf%;gWW>MIr6yKOk^_>oR2Y;z{dnJ^FC|`8vecOG0zVax&k2g_)*fY*%+w+Q~@()vrNRn?R2P}l}56CT&{Q#ib*Xk"
        "7U#Ge8rI!xvXQYhDmT2lr!93sBk8;&{eTA2(F@Uf!Oa5x^q);E)I1<?i~*+i=;xB3y!$}Sva_cnqfprtFotot6de7g!`WPf3U>^@XqY_jOEWJ`"
        "6_wRKn6@GKPWbQ;z@oYNzG)nym<|og=7ODgw-s7(v~M2~gd7wpcKJVRR$|AB(v79F;&b9rA)=P^q4>{!f*#6_L6<9a_(*wnJ%=u1n?b1#8=Tmg"
        "*#r#bGtXXzVBrt^4{(z4gDE=wNV}BU?wy*Q=g6+Yjt$mN9Pk$@pZs{hYAUf^93GgM4S^)P7$hO;GorF7uy*KvNqY5>#C<%r^nO6s5Pc(p&ewI8"
        "{tu|8Kw?V#-%9*{MJ4X0ot|fCo-Tb|eZ`}c-8ULh&ZHDQGL&ol6xi1Y-`(@w_9UwINbpGF8F9)U>8stBjL4$CT%(!w%l4yhJfMk>JMXGf9~cqq"
        "@AkThO;GQ}6{j+y#d|L<)ZSgwd!(&)XJz81+!T4{udjtjKX|08c6U2JtV<bdc)YS3cjf6;J9uR9NXm~R3h3@nj0nZtdPL^@osp=c^N7s3+-*<X"
        "vPar?Cg<c4+4Eg7a2x2}4fGyJ#RZ|3a+#$!>O9p;xmdHsN~u`@<N*(NB_(PaY@g!2(|<hJ%cdcEq%EGaAL+|Te1u));E~Rrmq#1+N}BpHG}}n;"
        "5yL*%2}zLM+nt}hq`_W@_jmnH`%Si;!6VT#_hPxe_Ug*C-901xAHnkoh271zRzagHYw?({ugge&v{3ZxkrJ))n6LesjGq5T|7Yz(T82gS9ET;Y"
        "<u$H;&3eteDvj$|5Bd5q=RD_mSUA^Rb2s~5z3LHbt&RB7E;%-<gy-5Wa#`s4Jhi%~SsTsjS3OY{eJv7jI_I@r^q+&Q2TpUC^&mu_m~p!%w^~bu"
        "QfAIK;iMntPs^$HxmFe#U_W=&-8@TMt`U3E(&x0y@?%)8aVTELrC#b&&4*s=%f}i!^%z6v*?0A;Uo)%ptG&qfG1;mbtN3QnOkrk4&$^ua6IVTc"
        "h>I*Zow(+DUTU8Uzj?h`*ZFkPBb{1kMvY`%hefXEMK)e@C1|e#JDkd#SQ~6%$g^J~81})~Y6A5Q-3=aDQC#Yqd`dbO5)1KK%ltR?S5eo`teFNy"
        "cBo}x^hoaYdlT?TbQZut0M@hoQ3PbkIy3hm1Tbnz*q}#F3kVzSL@vz$rZt^E##xT&H~D-hQJ#HeL3QzpHFk2Lu+)4)ZBa7LCw(JgtYzD}FvALt"
        "c-gPu#>kMc=O$xw7qKkQihIqueq<oNafR-YuW{8i!bOPYf`{zXz2uOrTFLF}NUZzdtiW2uPX5YTuv!){xyD?5!%BVT95iH4?K;wRJ@_U?J&=jQ"
        "T(Ms8C15{sX<TuRh3?gOat;{D9G%aa>{=enqeN~AsTB-aL!T2qByw0*QeSPU-`ciCTcTMC=8njUM;_r@*~F{oj3A>dO4qVySZ*lzOy1$G{UR&!"
        "YFx3nWS1<LRq{wED<T1p@ON<KDrXj|mOK$xkg=<IU<EmH10U`0e6!wYPP~qKU(yY^D!j0Cvs{?qm!i3@u?LR@zdSy}Hh4-z2J(~4O+H`9F?eEt"
        "sXQK)LG1z#jOUrGxLK*lK^cA%@RPbGXH;Lpeb8L+5%%<oDix>N%G~!@ak4kZQW4@E`LB$M;G>#W^&6{1@W}11<gie*<;r;Czv_O~-9miHTV((&"
        "k;v_3F}m_Y^VE3U&ENoU!-SkGlp4qCGC!=9XKEb#Nnb3b%2Rz4$WSm=jl1#&*BteJN@NGwt%!(|2D5=OEQ8FAd?fF#BRoUZXy)aS_o!a-M62Ee"
        "`Jhik3k*BfpgI=j8jO=zh;J7vMm8+ujhR_7q8F&?t%U_)4EhCVsOqyjz=F3C_JS8RqJbKm#8FxuOL|`kbrC7PCCd2Eb;efyl5dQV)zKYN=fUU6"
        ")nO#fC*fwLtB@^lm9Wv;3#*!Kl*@RTuOk_8J@cxn&-5a?MIY!#;Io*`mPD^OnbY`8cYyciz+BFpWpJl+R}$Xpo9Y36EwzcAxp!RPTC)6ff=h{T"
        "j?VB5(*2gFOO5?YB2VFV`h-S^emoU_g$w-y7M;bxoWrWyc=k1#pLwXn1TWOoyBJSBXX6TGh;zd>fgs3&hwz2rtvC8?RghsVUieo3gi_DD32?Wv"
        "Hx+hKA5;dwk-FDanH&YxZ?IoWsmsz=;W59i_CoeC4r8>!10RV6*N~<7FW+k7<W3zycTjAJ9Y5p}ya)2ZTxungHyuIcs`99*PV=#z_%qNOVfw{P"
        "U<(xm?6Fi@;eVK!t_qqnHG@{6YrD_FW9YOFudNnfC#sU`3dhc?6;y(yh9rq1wv%na8co@wI+Ex1*c~HSkI?DJDXX2pUAhkM=nnEjd8+Kda<Umq"
        "-ThZ9v>FvL2dlW+xXs22JqFtoQ!-k;)vtkB=%LCL>%-Dj-Q`_BVye~kPN%ZE)Bg`s;gxx-Vvvv)TU+4?i%3N(QwFLpn4R>BF0*=Fi_V(S47Ia&"
        "q4J0Td1}R)tuR3$w$_U`!OAKS>%rO&9AIaVN~M0NoP;*U?=mCx;0#f7vrfxK$+0M1m)V%XN;uKkt*;_6RK@7Rl6|m%IKa6HM-}`~EUIxVT8MS9"
        "no431c+OG45^<wZUCboG*}oY7>>Q?32X{|&NQN=skhIVrBRx7(AFWjv*-Lhy4OxqEtzxcIZquPr>Ra{`nO-rzo~>rH(T`RLt2tk<W|tF)UAtqG"
        "VOhO|KBA~6(8dNm5RT|oa+oZj*60Y{S*SK_r`WeMp4e;+u6eQE{aJD38ZzG*j!r<~6Irn#Iv?FaWr6!r7u{_Jsfo???7e{bdyUqC$sH#UyB-FS"
        "#!qx#w356(C2|~8V1R3BMWd3;&jAe+!?kPNonm!=SA~I)waskRL3di%DA2|1FS#nO@sYfB+|2&=&g!VORzF$oY&#=(U2~BMD0*_(+$)ob(qi6c"
        "-J5lAUgJe}^(<DBvUVm`M7W#1iY+pq$f7mEcdEhF+~V4YTRONi!$5RqB7$GZy@tq8l^Su!Jk>X=xdj_mun^D72Dm~$>QeBj^iA5-ra7DnvI0ot"
        "^Wg4{kElm0u@(JvqBkzyh-g>E&SCKkWj_fEd*4B~Kn)m;#nFVhP)Mi|GGvV?LF>}hakM6vc9qImT*baZR*+>yb(^;e*DJE#6S>;d(PlLH$uXfv"
        "B&+Ymsum<rO73(s9cj}fbuRTa7dFGw(w*Gv6L(qrMfladIMH+I6xUuCg~z&z2wK|Ov`3{99jgrY=c3UPqbK8UUF1E2@@K|AGnMeh67yB`E+ARY"
        "Ead$Oz3rV8u{W!)?7ecy+tr#glFRI<9<_H-2+2xdCR?duRc>}v$*V*^MG2URl6U3q>DoKM$*`mlb`NFewD_roB3Qb87fY_9TJ=xTC3weIIvRZh"
        "w8;}HmwYB$%xB(rvZpKhX)sr_#>RDlES2%>!cS(}vPU!1&ZUa|RH0O}R;Rla&a@Kf%dUL(p4z*XY$oZ0S<Y&Q9s)C%R}=i}XEoH-f`{hhxiGGE"
        "j(3!U)en6Q2KJuXT{oACMnfj{o2s&aH{}UWj=OLF56joihX",
    "yandere/letras/G":
        "c-rNgYj4~}zUIG*qaHhFy*(?kSS%I?nVEJ&FAQ6BU?XQVNIat0RO>}%4<H3+;RWoR&%V#^DR%pk#BnaO`(hojn_Vnc{V&h|O6K*+cPD=ed3`dU"
        "{3(U?$$y^w>Ezyz{u{@;+s$UX-QJG+ckdVc8>h|HcDq^)!|?3c<<-U3i+tLxcP~$vzFqBCtJRC~_QiNTZ2n^$w-0}Qg>iHB_w9<Eb&Q+g*@M;U"
        "`Lunw*`AHttB>D5PM4?Ki*d8M)#gv{hSl@c_WASe_SwMw!+81pBe&n3{`*(k?RfrlHI1ha*nRs9CI<bt-QIt;dOBYI)b``k)#`LyzgqqGVR(4?"
        "==R&~?Qs5h81J^{Pj+7oPaiydK0LqLyuSF+`!8Rg{*8UkuQqqv)78Z=oP8s)uO6~}J#L?GU!F*Z=PzHLU!MQ)_V4b7&o%q>@ztB{XWNTsVtDo1"
        "^4FTH$G79Ky?yyoOuT$~d3*1lKe+$mMIKh;qt*JMc0}yk?cL)6&}^Tr-i+fP$G?x;&1>EMe0y*BkbrSJesexvK3#8Dx6ikOc3h9+{y*<;(ZOo?"
        "x0OEr>;7N=yuG-6cs6Z6xcl{X^M})~o}KDO5qQ4ZzS?d;>Uy)?Y)<d4bb9`3e5`AaKD!z}+<UnAVtBf~+-}bvt+vBot}ZnFTOt1YuTRHuxNjD="
        "cNd~*`1kGS=O3EJ_+)jp8eUYRXk4xSdH>a`|KOId1)%L6w_aSVUVZ-L4{z@NupOR!pt`Rvw_lC7x8tdHzqlQ@FaEyWTx_JPcmLfD*Jp2@J(1YH"
        "|A6$<@%6W>%e%9uXU_-7zTC@ZhQocEjqUC9_S<1~H%Mq7$n9_U?*8%J>gnd`uo=F8yczy+mG6&0cG&&-ZhU3NA6DzDH>)S7Z|;pR-e>%LygDEL"
        "+u3lY{Wf>wcb5+zKd4@wEb@BB)~mCJSC7Zlo6pXN)#dwpKiLegyK%U<9{%kcF!k9^>UyvlB!jDmUu>nghu?kq_>rXgdOOs2e|=wW<Lc_(qwS+r"
        "ev_*&pMdG%>Z*F2WukH~a4wr49#@xV<BM(>UJdVYekWS)K9^H^F}%1FsIN9JUtSEkdV2Q9%gcukzqr`K!ytCXS5oc8_U!x9`|sQ?L5!!X?e{O%"
        "vZ#x*$1h(#dwBQk+1aK#fBg8asy4S@4p(2^eR)=$jjQ~8_58D!FJIj|vT*lW7@D44d^^0lI$K?wRoec=FkI!YPtR^2eEoG*4X>v9d^5iIUw^sU"
        "RC)DaINy%<x&?Xv7%pz_w!^pE|Gfp{<Jsr>_;PjkWZ2xk8pn$Vo6Ydq=D~|`+?<^~l1UHp0OP&k)_4E)Zd{#SodV9{TqUpb&E4vJWVNq0Paoe6"
        "cf<d9yt==^*=Jeu%a^);+@2RZeYn0FH!rpqTVo5y_~?Alock>H;_Ug0N4MhWYCOBVFIau$f3nI~+%9pCpO2Wtv(<7xFx?L4lH~Sccz!mX<`*yW"
        "Ca?ZEUaaoFV*_IDp6-46;Pq;ue0$*F(RO%q`!{VizTRH_<%{*Wxp?;N>WguBxH<T*VS9f(S)bgT{OOx&{Y(C<*J0hPqyB4kgmqeX>#Wg!UHyyx"
        "tM$jOwf^F|PU~9x_3KdkFCPBVT9Lb{n9$VgrqLbUx@mt$LK>~CCG$E~rbI$$ASOx@X&pQN)$6uew_zQ_x^35Ow{H7&s@JJmr`Df&-Bs(ZUU$v9"
        "i@%wsu3dKtnmYaU5R@xE3pFAx*XtY*kVurgqD2P9-6FmmxjjpZ{koSPn|0qZ(s#d2RK1qyrM&teu1dnHys>^2TI)*kG&$%rEp(ycxQvv)Wolh%"
        "%y1ACYK_&pvDP?q>tBb!I#h652LPreL(yu`%0VlKLZ=W_HxeT<s~b-d2coh_Tc5R{#-W+MAuT}kS+mgI^xg}ynG^w0LRi0uVoOlVL{T8H)k0g{"
        "HmuCzf?O@k)dF2Dyp?mP5m5Enn<AqZu0)BjSa(`NfULVRs!st6*>_zT=z#CCL*atyx>Mld_+;WUCKHPc@}g*ficRZsujTp(WNQJi7J@?cR-&RN"
        "2u30(RM9_$tsqc^>Tost$jrb;=(50KJs4XeJhf&4g@n3rB<#RM2%pA8z;XifE%n}_!k_|&wuL}EP-B?|<W^wy79`pZp)Ug_mP3=ufm2J%x0aBe"
        "gY+EQa$R>fi!H!P(MV`@Boip*e*zl`-HBAeBqUsDYm$TEqUFk}Nlc}FaVlWqKreL4mjwYRbPLUbO+XKFM?qHM!{?$sH)U?N!wT{@K@KO#;{=H?"
        "^yxj-NcBx+Um^fBRrpz}!23%dmHk-*AObgP8R4`M3Q$0AxGkzcigmLH8d&L8TWz7P;eJ#sXV6HsP3X(F<BP_n)P|rS^M)xiCI@SE>k_6N3*N*~"
        "gQ*Jj4W`=0PtcKB(#)piE(@)e93-a(qizg4`Kv}cUl0yQTDM7ja|Q2`3uh92Bgi!!=Y+CuIZ!iH1LnoZb;ueUSz{w>Y}m3V?#bJUf`giXL{%c9"
        "kQnQq(@~VLBVkiwi1_V-gjgTYB}QYY-dY2uPtcMQV&IxoXOE0a&=@w|pw7O)N$W)g-YDruLUJTHS7tj(?C%~Zt(^0%HSw1X-<q2Um%1OHnfjmc"
        "1>&pYz)R}h&ORY_j%E@ZGz2TC_|b?tz?e+K=wYTjA`Ha55C!^-EM1clqLdI>t51s)W{YK@_=aV%<V$T8%}|RK5GV;g`qi)7x{&%YmRc#Y#V)jv"
        "{WHF`@*#A~EtjB2(k0xqQe-O)wo+6pMYUK9f>?NHafl-CJ=#C==Xu;G>uPcO4)_*o%MlMgp^f#=XCZCG$0-rBeUppyCAdJosOp)*<<11702I+K"
        "sA*BgClda_UrX*MV6|j_HY=g3O(h{EBlxHaQu1dpE?|iJS>xbavdcP^>`g;ZDa^GU*{0{Ww&;&bw=i2Y^Mfe|4ste%j#n1B_aC$KR_?qNT-%aG"
        "w!LGt79#nO$#-^Hq!%TOwel+ozaq&uJ_qXhQpQnzvapi?!t|(hQ;jb5mDi@lep5P5irAnhg^#D*Tu%}+mYqT}blT|n4HK2EI>|Vake!;!K`==>"
        "Nr+97ZL+R477KeVKXnNjNTlLB>Pg4MZ4rL<e88h=2%;tR()R)*EiW9Uf~fkV2}?>$?(B9;>`8KFsjEsv6v1)?J;tpm*=(Q}*>vi-sBNUJB!88#"
        "c>I{of-U-hpOh(Sw6fHf_^pVZB=&^*1@crpU~5>Vo&hbV*xpqJUXXx0g%l2qqpO;qu5|>Bu4<R_QuS2D)tVt~LPjVZwd~o+)H|F<6-s#LdhHTO"
        "90zN&tHTfAZ~yzgAI54r0#R=<EGb>GOgkcQZBIf;V35@YS{Kq!gu!qGp<{b4td!I+l;pZX+6Yg?3s+rZ!aH5=h<vp(%HFyYo1P&8v_R+E4~Kqp"
        "n^x(fkyd`T2BxK9)9gxupIb{u3*r`#UwcUJ2^wwP{Gj|)A=JhrJ1sf9bkd2fa)>A)xFf>44230A9smG&45>`xu-GY)3BK5+x)86_^vG0-?=U5X"
        "fQ#VW3Dg}0wLsfZRo9$rZr2uz;!oQax8DgO9ed#<(NC8--VY_X=Z*|r=<Xzxt|TfXl^vCe78f$Q{(axs_0+Y%fOEweahL_Z=uSnhs1vCe+oJ_#"
        "vQv?s>rhy;a;U0wjp|Z<-XhSE>rw_}5~RN9E*R%^eJJ-8C^B0GTx)yaFMN=iwJxv_NGVHmutUmC^)p_U?bDJ!Wi3vQrfoAfSMeBI;K=@ged59y"
        "SqNN3#?o>w8e+MY7pDly+9eg&s#u3?E4OJWK5%;UJfuC$EDKv1e|cmsCyu(L-2Tfc{DQCz6B(yzN0`$G6Ht~FM$1HG3uoE%1hG(+LkP=4SkBA2"
        "6YFD&cF2W(JgvyND_{A*4}$88)5yJpaqhz}&PL2u-!3`md*O%7;m8YJ8^N|0Y|B^y-htn~Dz3ekB{09Qek8s4X)1c-5bNsEd0<3~)xRpig7%&Q"
        "UPAHWrISOb?PUPH44@and!f5;Xl!XruA`?n1qDj>%RC+AwfI}^6)O8!)^TzF3BvB%_>c9;PR-Om*6aU2|FCbGNsg_QMMPM#sPfn0vx4Il5ib5e"
        "rj|m_X@ILmho+JeI8PzRmLDSRQ&QsmjZ|>$#7ha0OaPBAoBzK_Gi{Y<YL9<;$;zN#uA;Hbn|Ea1SrHEG3Sk-J7T|?%rz`(@`s=FXU(vy;rfF9>"
        "A*{Q%Yyg+;0G)0*FI<(s<Ih?Fr&hQl%b+r)?UoSCzl8SSCOsb0WY&R}68+DLpJYZ&<HPNV13%%NPye-^?i?ooe$L#6C6S=Zqpj?FT&4W}Y_z3+"
        "+L9N`LIvo$rMJ$b5-Ldwv)08Kl7}TKghJ<AK0`U{-Tq$2SWd}zDW<Jd4q9wgVNDTK`uRPX$qvgT_`P$8x+h<yu_s!nW%}&Q(w!m*3_@RHe&V6*"
        "hgh6ccVL2<G>Xa7JkWZ9AczHR6<lreyLXE9yKoX9#8qY~z$k^NE3|V{QvN`)Kx+|ps<&VYwBG3Z(EIlDoZ5^!zdju8a^N#?X!Y_P%XQ`h1UmS!"
        "C@UzHqUHPha90}{F&wI`wy>14zuhT5i2X=2LdOxuLbp2wxUt@SCLe8F&iU3gw`*t?lN0OSzBriBch;QwBBl8~JYA#2y`kMn&Qm)HFGVDuy-(0a"
        "wSGqd4GmvnUQO#57~%qySV-#)&nr2ACpsssa|Ot6#&wSvXmA@8Z>)!4c*5gxU2my-e=~OtOOkn(1{3C0g5uFO;0)04v{1!J<5q-jNE9&Da%j9;"
        "#=Be&nw)-EK{7>}NAjtA$Yf=<4Jm0)=SKqcqe5EB+M5T3L<;JAs*L*AvKBGk;Ldnya-;=)f`4$wxwSKi0S^J!z*f8B<?$MRa>FA?3T4c&UJi7R"
        "ponC;A2-W$-!?9Xu2Hu5;5W^*%G{y7C@IFoljHK3>sRY8cF}FGBUiDrz1bxct;Mb{tqbZhYDN+rdL+sHCX+~s;e##*fJQ3aa*!3N;F2S1X#k?A"
        "<2A;>h#aSt7R_2KLuspnuWakz08Ug?FGpHTu3)p3Zd)m}4LowEF-2&i<*d!op&2TK7Q!_Ty@ECvYWQ6rf4_T_Yg&^KA**b8hKsx8p!#fn4_Db1"
        "_pzjEm6>Xsb4HGA2hh4U)^C#1mZ&B+9i^%tCH?KO=#A&RK>0%!*@xme(P|F%m@T?Xzd1c`6U+7sB3pTfmM4EM5KvUTjERws>$%8S-lFA^f_qyB"
        "2HqYmPZ6=RBUr2V0BWWL?pEHWrRk5*<Z)V>5mj_|3YGT1g)<W8w1hP&0$VBuS8`nJt?g-Gs}ahxGAd>nMyiS&QpNiq`WB9$HSu8b13uqBiX4)X"
        "kwgnunCF{K-6U6JN$ynhC{<t0Z&F+eB?{p7<5CN;6`h}w2`AFmhId)Cxr`u*??j8-3a#uslhB(M^d>irXkPQ+Fj|Q)?Qf5_MKFu&GJ}*{)LbN}"
        "tdX36`swMfO_7tEV{Y7s-hMKyjg{7Nq_^EzgGq5L@f-nSI$GQdTB9@0aCG!^!zB-aEM=P7qEjI}@xU~e5MIDt<ibYmSNo9-fv&?P)uqG5@#`x?"
        "vXZuhfMA0&wJ5MVlvIbbkE_jransef0oT#gq@7L6QPA#c8gsqX*OAn~a$g*O7lPHq5(Wp3Oru&Ql+JQ6F@Wh;aunDl`$Z~N?n`~r9x8Gk4VtTV"
        "NhF;~9|?lE(l+jvqkntQnb#Q32ds8%z?_&4@>sOp(VL_h?H4fYr|F27=KilKUPy;qKe(ea?p6a7hxWh|SnQgmCMMV&`X_jgE(J3H;f0C*hm0lW"
        "(cP|WoMbfC)S_>?2!&0=l$)jP0ZE@+*K|1^&$<%yyMyO*|6M5Q`cmz8J-;;$YC7XCS9T*sVdTd&+A{sbiYLqT8r90E>9IC%`HCf4<eK`gD9=jM"
        "8X1&!%~5&9A^X8?$yv25)50f5H5!xdFYpcu)bPGegS&u(_%^UQdu)&A*aqcD=1q*ITgu4X^zI9nNLBmD@o+Rpoti(|&ODv*d1vPe@0rFw$fGaY"
        "a)=Tjx|F?69ZEIMyEJ(4x7_?xQAa&no>gfxo-ic7+miY$to`6{F7f`6X^I_7x~#CDyZ2Wp!H#x#@Ii3Qt`FmTN0z(IwB6;XvtX8UdlVafmz_AA"
        "nAwLN4(6wl4*!I0@;Dwz3Xz!y6MntmEfeqO4<A1ufiku&Qg_pz7YQ1^JA3^jms+xSDo`J}fA{Dsn&>ptJJ0DW-omWB%@Jb6iJ#O*WmfukGi<7+"
        "p5}$~VnesbXcjgPZ2TY}Jh0f*Ke&ztX+*TnbNZUzxxVqa;<o3(Uf`Q&?rJfzBUBxaTn;3a>oPaecNgb^c`sA#c^gAI?%Q{$_$jWJqj0U(`>k5<"
        "-;hC^3@3gsOYfbkCI1ai&rjZ*_=%MwnMd^h_iRtf1FAN7r1wbUXE-$@N<EHqdf%ldN*-x>nWk<%r2j+c)rlX6C<pLJvp&&V)jYM+Qw5JiZ|^s^"
        ">N2NYpZxiRpFEn-2v5FG&QJVKkkI52t+QfIaQC$KSTq6piD&idJPT((UVG9|^iUCje)85?NFI|6Ht*5SWApcgz{7Gzcsf~xz@u}?)vv>7rOrc="
        "!lhUDt7yH)f{D=Uy%5`!TbqSg+K5$SV#V*tsmGwKF=fgz^b&dzPg8af8D}ScPeMbPAqnB+<;h`|_Z0NXp7gG&LT)H@G=9}Mnx|0o5zRp~6$0uz"
        "Ll#+R-yO1e1kYuCa;b7-w+PmhMN@{pFBqdATD6{s#;v>7?}~W2)Go`>a;sW1n$kPEYs+$-q2ZSfvPn}UKlv};2yLnISpSYVl3AC_W36NbC$rua"
        "3Gtv=L#C`dC@Q&0X3DxEA)ZTW$U0HvLG8Rrrk;jJj^y(;gcTs02m88*?nhawUj#&NyXs7<Ox?({Xgd=oPYpE6Q&3AH7qFD~EXr;1h)$L99%+y0"
        "Yzq`~0s7k!o@f`)@q(Q(!2|A-rzd{ZPQ$&2@<O@Ca+%g2Em=d5$+K|OScZ&4l7NGoC{*EBne>)U5`=e0@J!SH)c-{&M9uxII&kV|y>AxzjQf6$"
        "dw=RFxJD+%_0mo?1)XbV(yu9W`z}v<uUD1hyo*!bPwK#FRx>MojrCrA#@Niw-0eA!d&avxb7UtP)7z6Ww=}C8ucz_)EF)4kBhAdpQ<<rU=XynG"
        "_MGe$vT2iZ2@^DFrpMC^M^oT(Kl8bZH~t4loep^MF5D}s^r6|Di`pb=1D|O&<=K>H&&*-cUV7Xu+A6Ow>s%C9GoQXX`Kqc(Rc?jrFwZyD&5d}M"
        "w07}&e{-W(pCq@r+Q;QQ?@gobQmqDs-Cp4~nNG=5dYPtty}u6PLM$P7)<O&YteKLMzUMhvJCc;NQ}~+nnf;06;V4+Prm#<}k9JjpPIKB%H#gcj"
        "&6Rc%%}7xH5;W`Wk~r<>nK{s-*CnzLlEQ=}Maevgrzy|#b-2!~)9rT?{}suLN>d6A?1(Oqq2;f&+0PQFa@74vyHD&cN^~v?^vN1?#TjxFZmYSP"
        "(~WqY_BZBQ8lSk&GTG~D1?AoT+PmnT0MVT%(}2XQ>%7x!@iqxHdMmD6X(Q9XKRQjO+593&P*<eq`=&h-5p4<HCp0Ww=p5~`yIwM%6T26!37Hdo"
        "K!@gu@@vZsX$z|pQZ!uCb%q{n0C{(N_~XL$UbZI0a=xEtahi~w_Mar>*3`_BMr#deXGvOhsu9~xMmXd9DOh*R(>Yx4B6cKPA>85tlC5tKt{B(L"
        "MZ(%Hiqin68VT?s)CgI8^54!<-oc@eWb9?Akxj`;8r>^RXtj2Vd#KfVS~bl@j(X2hwl6;^+9iJN18vEAk?!CkBAL!s*xCQgm9^uUS}8FiPK8Tx"
        "A$|E%+D0?lHLwy$V-D!=tQ9mUJ?_irwJi4<Txpfweg*#%4?IS2B`ecNn(dtuzDPUk=gp1%$pjj;BlH{JqHu!tX%Ek^hm_-9s-Ca~B;Q#VjIaWq"
        "aqshp^os4^B|xJ`BC_?l{kN!+Ojrwqg9ULdOo^@vi3<sdbu8g*yAJ3MNy}Fv$-S{Ee&w|?o?m)5VkaYE!iVcOR>mDdda}R8#_?bok2)C-vZ}po"
        "MSAMdcSwbXWbJUC!Ed1oe1djeor_oD+}y!?1cyWdctMxlUK9oPl~u^=WV|k)iMy~JWSNOU*igi;%C}UDZ!wy866DQXyaW*hez6&1B9T$EtD6~b"
        "20}Y|Z8V!I$B0S*nDFh67Zq{M@x>D8_SotktX61PctiIUo(GHXL7nDmRmmE^?W+?K!$+Z6B@?m?BA#(EK^u~RFQPNip+mmHIp^7a$)6P?cmq+0"
        "2hI2j@hxN{H)41vKMfM`2k2GY;{`LQ)4P=u_t@J@qQWa4c*ZWET6Ue0Ep(x2a2`z+9<QHqFva^7KhtV=$ASQIu;6T)c0|ByCD4bTQ0&T<wkQF^"
        "(yTOtUUwLI;iz&<u-EA1=ZkjA{M{t`t&%Mry=3PG#zR8pljIfcZHQM`WRk}sUU+v?2ganeOl}giBeAAaG;cI6Uo4M8#J|o&3(eUx4!`Wh%0vVC"
        "CsA}wOiXwwu;a)mTb&)V?PoLtZQwH%&t~>09=}Al>+F0WBW)s%ZOS%|J<Cf6D8Rz^&b3m)ZyA%xUKigYO9!p^MxAHJG@_mItRTIzlQS=5rvFu>"
        "foq|(-s4*<(R97<ob8eMfC#Le^LfT|Ch~~+hP+{KPnpr6!jW={>i|}}uyZDcKkkBcRADPgc0eX%9A*5~e&Svz!kZYk(YTc?j-R9(vP&q!7n46Z"
        "B3IXrCzA4vE|9QhDrdo}@b=D2Gk)?qql@D8$qSs#?wvWL-6YH@?{H>Y5x>X=$)-?AC|NF%(K#xST^=>!$qIUlWnnRs<>ts4Z1u_uK(f#xzbVNl"
        "G8#U?`96ZjK5<oYz)JDq34e!%XXguK8U8e~;NEu`HSC-t+QhTN;Ub3$Uo#Ogz2i;`IbYH^_KV-O-;+F@!4iMvUC5W=ojlfD?D0$ZVEg1$d{psx"
        "wql}RiI#hCg{F!g@uH?&H2brH{++l5$#|h?dqGmWi8FE*Sx2_+Cg*$L-~O3QkH9J6praJ633)APV(&PF?GtD0pZ4%>{~%36o9U4hEdK;0WF&c_"
        "zG!9=ihA!X*!Md#NY2%9_*!pHrggTRTINJPB53EmoTX=@C9+y@HPkr&(Zg=NRUOEGqN@ySM~m+!ECoB4O*@)5_8Sstb(9;qM#AuGysE9A`{N$3"
        "ho1s%z3VYNdd8>kiR0+k^@Xl5x8#&J&Zb@6sFH!s-u_?zH;sInN@8q=I!2a^FJX>wAE2MiuyK{d4CW{j%~-mn>Kq5JxG&?`^DEywCHpY&hFwx|"
        "_%k_nRCu|W+H+6rhW-Oqh(C@gMZ(S|$X%ULRKeK;_GsH&Y6$0vbJ5<8EGrbdZ)5S>CGr(N@0!a#KiRWmv-?<lGno`tXX}<mcK8gkr(7~4&~98Q"
        "lHrxmV>AY8BCb|22JBt-XwA9C&KMR(sa}bPx)YzD9IK(nT$8!VE<l5_e|rIWu&`9M*)?62oXtW%d?jZig)b<Hmb~+*g22f+d1b$}-^GQ;gq7kg"
        "Zou>8>`&Dol=jZ3urKU|xG8^6?dhz=S(zk)X7MVeHgqMd8RD8MlH9=vF7hh&QtGwh$##?D2UVZ-r)tn^&ZW|Ke!H{haV{B?v&XjRt0G?_g4=3S"
        "@x92AI;eF<ZEKNzp;uSCmF>kGksE=GU36Wa+!aY=XFKQJlckuQp}CJ?uLq)#f3fcf&NH6KBg_d<OD2N-5dljL(3ZIDdfz>eJ&3SRAd}3NQXo<i"
        "&E2&q9<8EAbM5Bpkg^-Ea!qb~Lo6e%s6SA2?aqWNTTwmxZs-LS*jZkz0Q+)$kmZ7EXRX=v?~T>Hx7nkG=q?a<2)+1sd42A51SwTRzyqT-#+U4c"
        "9J0FhDl-^J_#t&2@KkZ>2DlO9>^f1Sp;NpQw!w()x^ncVdJpIjd%)Jv7Q2xB6^}k;XW$dr9aaQi**dT-JEOKda_e>QIp~Z07Yc-ey>nin8RSIg"
        "dyZ4?LMe;bmwryEIPgX8*d%vjW@@nFyGo2F>Vj&dPF@63m##@FUKxqHu5pGy>?8iVn#isM=?S36%H9Sy>TEv|?~KNh-5k%YWuiRV@V!g6j-_;^"
        "POOZLY}@g<8rwQ`ZY#R1L2#Jpmf$O#RUz$(C{LGVE>XocOtwCis@7JZ9o_wLY?~aT!IbNH<C+RFMR(PZDm?+bMKhNe)VQ|coT{X8bO2HC0?wDN"
        "NhY_NXUE}ej1g1jopA~#=t!Wq<et{-o&cVkd>lVVB?*e6?G}p=NN1xxqHFqs;0#Krp255GKSq+}S*UUZQx=v=|7$AMizJ6#xIZwvTSb>>MrzK|"
        "rxN$5-dyp`pb0IL$t)2$C3nv(nRG+txHnd{QmF%>D%-2$T^iRoWP@;Yy{8tMoh9zfDR~|FV6ix_U$K5J8J?rnK6du?c#=IUr)W<_wU^4uu1P^?"
        "$#R8o#|rl(oo|u3xdY>IcT`G7<(OJ(Of1MzAb~GXo7_nvK9(!4*^BfNx%xFWD0$F*ppIQSHrbst$=yD-^v&FRQT1tSan;~1$K+~#vgg>jAJvkx"
        "hmzOrT&3CziCOo8+!&)L)-Ih<C`aG+Cl%JKY=_u4Q_0+v_+7b@t;j&hM_JLG)#Tnna>iJC3&|CndlkKFc6ABJ(D$x_T}grX)|rR90sB&cQ0edJ"
        "e3m{{>EM>0WO8;Ah=B9}gL{0=2^0BJ=ZbH3CkHgSnx|HvqNh^MDV2VhxuBX(_*>#x?>O!{dfzz)XV+O&(%E%^yR1c<MttjP+YztSD8YJgZ<)NP"
        "^qEVYU%U(wpe{z&bo*<fC%lmFxm#R1Ji#^u{g&IlbAQ6SP}fgnf6(B{YpEx&OW`P#oS1#D>C5{nnLZg2pYEEd#uNfd<d}&)^vK=Yw6&6HLj#!-"
        "Icn*<!Y|PnOD+|=P*}NJi1i*SuY}D~cjMuA&SU6wW!H$;*i~L?qD)7r^knd<r6YT+aRM3GjVmhG0<Od9Yq{EWRd1Vd4tzt^&odc!iO~yj#Fa%P"
        "Z=-4>Kf>Ni{;&9($!6)?bVjW6b2>G268FwzT~*ViaW9!(yt`+vN$8dF#35oSOT7}DmzHcZx>9hp(3id|d81ZzKIXh~c9-7$<_u==o2J2ir^!7U"
        "IyBTFAca1Xvy0@qm8>K=*TPyS*N<uEEK*S_VFlRnl1Eio+w2b2k~<}@vv=lG?ggj#AP_<1ip6gj?UQ>!?yBI;$Ud&A)~BgN;b>$!elD?95dj~E"
        "N8(8ge$i2zZW4TeSR$Q08J&vKK|td0OGVZ@MmXOn5q5H<pmsdO2;&V~Aiq>xa8Ct)-rL^o^OL>(eDeMO0ln<eod",
}

if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), 1)
