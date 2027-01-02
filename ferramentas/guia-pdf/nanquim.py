#!/usr/bin/env python3
"""Registro da aparência Nanquim em PDF: o que foi feito, comparação com as prévias, testes, pendências e como desfazer.

Uso: ferramentas/guia-pdf/nanquim.py PASTA [saida.pdf]
PASTA tem previas/ e capturas/ (pb-1.png … cor-4.png). Sem saída, grava em "<Documentos>/Sidera — Aparência Nanquim.pdf".
O visual vem do manual.py. Páginas de altura fixa: mudou um texto, confira se nada invade o rodapé.
"""
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt
from PIL import Image

AQUI = Path(__file__).resolve().parent
R = AQUI.parents[1]
M = R / "assets/marca"
if len(sys.argv) < 2:
    sys.exit(__doc__)
P = Path(sys.argv[1]).resolve()
DOCS = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True).stdout.strip() or str(Path.home())
SAIDA = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(DOCS) / "Sidera — Aparência Nanquim.pdf"
DATA, CODIGO = "02/01/2027", "SID-NAN-001"
_f = (AQUI / "manual.py").read_text()
_ns = {"M": M, "random": random}
exec(_f[_f.index("# ---------------------------------------------------------------- estilo"):_f.index("def topo(")], _ns)
CSS, estrelas, SIMB = _ns["CSS"], _ns["estrelas"], _ns["SIMB"]
CSS += """
.par { display: grid; grid-template-columns: 1fr 1fr; gap: 1.5mm 4mm; }
.par img { width: 100%; display: block; border: 1px solid #dfe6f6; }
.par b { font-family: JBM; font-size: 7pt; letter-spacing: .15em; color: #4F8CFF; }
.par .n { grid-column: 1 / 3; font-weight: 650; color: #0A0E1A; font-size: 9pt; margin-top: .6mm; }
"""
md = MarkdownIt("commonmark", {"html": True}).enable("table")
TMP = tempfile.TemporaryDirectory(prefix="sidera-pdf-")
T = Path(TMP.name)


def foto(arq: Path) -> str:
    d = T / f"{arq.parent.name}-{arq.stem.replace(' ', '-')}.jpg"
    with Image.open(arq) as im:
        im.convert("RGB").resize((1200, 675), Image.LANCZOS).save(d, quality=88)
    return f'<img src="{d.as_uri()}">'


def comparar(v: str, pre: str) -> str:
    s = '<div class="par"><b>PRÉVIA</b><b>CAPTURA REAL</b>'
    for i, (arq, nome) in enumerate((("area de trabalho", "Área de trabalho"), ("musica", "Música e equalizador"),
                                     ("papeis de parede", "Papéis de parede"), ("bloqueio", "Tela de bloqueio")), 1):
        s += f'<div class="n">{i}. {nome}</div>' + foto(P / "previas" / f"{pre} {i} {arq}.png") + foto(P / "capturas" / f"{v}-{i}.png")
    return s + "</div>"


PAGINAS = [("RESUMO", "O que foi feito", """
A **Nanquim** é uma segunda aparência inteira do Sidera, como página de mangá, em **Preto e branco** ou **Colorida** (esta segue a paleta).
A aparência Sidera continua igual e é a de fábrica. A troca é feita no app.

| Parte | O que ganhou |
|---|---|
| Estilo | Escolha em App → Aparência → Estilo, com miniaturas, opções e Restaurar padrão. Cada estilo guarda os próprios ajustes. |
| Barra e painéis | Blocos inclinados, cantos retos, sem vidro nem desfoque. |
| Papéis de parede | Lua de nanquim, com ou sem a Vésper, e o seletor em faixas com filtros, busca e favoritos. |
| Música | Janela com disco, controles e equalizador. |
| Som | Equalizador de dez faixas, de −12 a +12 dB, para o som do sistema todo. |
| Bloqueio | Cinco quadros: clima, sistema, hora e senha, notificações e música. |
| Terminal | As mesmas opções no comando `sidera`. |
| Línguas | Textos novos traduzidos para as outras oito línguas do Sidera. |

### Situação em 02/01/2027

- Disponível neste PC, com a aparência **Sidera ainda em uso** até você trocar.
- Nada foi publicado nem enviado ao GitHub.
- **Ainda não testado na tela real:** o bloqueio e a volta depois de reiniciar.
- Código no ramo `nanquim`, em `~/Projetos/sidera-dotfiles-nanquim`.

### Atalhos (só com a Nanquim em uso)

| Tecla | O que faz |
|---|---|
| `Super+Shift+W` | Papéis de parede em faixas: digite para buscar, setas passam, `Enter` aplica, `Ctrl+D` favorita |
| `Super+Shift+M` | Música, com o disco e o equalizador |
"""),
("COMPARAÇÃO", "Preto e branco", comparar("pb", "Nanquim")),
("COMPARAÇÃO", "Colorida", comparar("cor", "Nanquim colorida")),
("COMPARAÇÃO", "O que difere das prévias", """
| Item | Como ficou | Por quê |
|---|---|---|
| Vésper | A arte oficial, de frente e nas cores dela | O pedido não permite usar a personagem da prévia |
| Senha | Campo do Noctalia, com pontos em vez de estrelas e fundo escuro | A autenticação é a que já existia; não foi escrita outra |
| Clima | Previsão por dia, não por hora | É o que o Noctalia oferece no bloqueio |
| Notificações | Só as que chegam depois do bloqueio; conteúdo oculto de fábrica | O Noctalia não entrega as anteriores |
| Disco no bloqueio | Não gira | É uma figura atualizada de tempos em tempos |

As capturas vieram da sessão de teste. Por isso o equalizador, a música e os valores do sistema não são os mesmos das prévias. O clima da Colorida usou
São Paulo só como exemplo; na Preto e branco aparece o aviso de quando não há cidade escolhida, que é o caso deste PC.

### Como funciona o bloqueio

- Quem bloqueia, pede a senha e lê a digital é o **Noctalia**. A página é a imagem de fundo; hora, clima, botões e senha são widgets dele.
- Sistema, notificações e disco vêm de um ajudante que só funciona com a tela bloqueada. Se ele falhar, esses quadros ficam vazios e a senha continua valendo.
- As figuras ficam só na memória e são apagadas ao desbloquear. Com o conteúdo oculto, o texto das notificações nem é guardado.
"""),
("TESTES", "O que foi testado", """
Primeiro em sessão isolada e em contêiner. Depois, em 02/01/2027, também na sessão real, menos o bloqueio.

| Teste | Resultado |
|---|---|
| Sidera → Nanquim → Sidera | Configurações idênticas ao voltar |
| Opções e paletas | Todos os controles aplicam; as paletas disponíveis ficam legíveis na Colorida |
| Telas do app e do terminal | Abrem e aplicam sem falha |
| Seletor de papéis e janela de música | Sem falha |
| Equalizador | A curva medida confere, segue a troca de saída e, desligado, o som passa direto |
| Bloqueio | Aceita a senha certa, recusa a errada, avisa do Caps Lock e abre mesmo com os quadros quebrados |
| Na sessão real: as duas versões, papéis e música | Abrem e fecham; a volta ao Sidera não deixa diferença em nenhum arquivo |
| Equalizador no alto-falante e no áudio USB | Curva igual à esperada; liga e desliga com som tocando |
| Instalação do zero pelo pacote | 40 verificações, sem falha |

O bloqueio foi testado com uma **autenticação de teste**, não com a sua conta.

### Corrigido durante os testes

- A primeira troca levava quase 8 s por causa do desenho do bloqueio. Caiu para cerca de 2 s.
- O seletor podia ler uma miniatura ainda sendo gravada. Agora ela é gravada de uma vez.
- Na sessão real, voltar ao Sidera podia deixar a barra e o papel do Nanquim na tela. Agora o Sidera confere se o Noctalia releu a configuração.
- Desligar o equalizador podia deixar mudo o que estivesse tocando. Agora o som passa para a saída antes de o filtro ser encerrado.

<div class="caixa aviso"><b>Incidente.</b> O primeiro teste isolado do bloqueio usou o leitor de digital real e marcou a sessão como bloqueada por um tempo.
O teste foi encerrado, a marca voltou ao normal e os seguintes ficaram separados da conta.</div>
"""),
("PRÓXIMOS PASSOS", "Falta você testar", """
1. Entre com a sua conta em outro terminal (`Ctrl+Alt+F3`) e volte à sessão gráfica (`Ctrl+Alt+F1`).
2. Abra **App → Aparência → Estilo** e escolha **Nanquim**.
3. Bloqueie e teste a senha certa, **uma** senha errada e a digital. Se puder, repita com o Wi-Fi desligado.
4. Ouça o equalizador num fone Bluetooth.
5. Reinicie e veja se a Nanquim continua em uso.
6. Para o quadro do clima, escolha a cidade em Configurações do Noctalia → Localização.

<div class="caixa aviso"><b>Se a tela não destravar:</b> no outro terminal, rode <code>loginctl list-sessions</code> e depois
<code>loginctl unlock-session &lt;número da sessão com tty1&gt;</code>.</div>

### Pendências

- Atualizar o documento no claude.ai e os manuais em PDF que já existiam.
- Gerar o pacote de novo antes de publicar: três correções vieram depois da última montagem.
- Confirmar a versão. A Nanquim está na 1.5.1, ainda não publicada.
- Publicar só com a sua aprovação.

### Como desfazer

| O que | Como |
|---|---|
| Aparência | App → Aparência → Estilo → Sidera |
| Programas | `~/Projetos/sidera-dotfiles/instalar.sh --ferramentas` (também desfaz a 1.5.1, que veio junto) |
| Configurações | `~/backup-sidera-nanquim-2027-01-02-0029/voltar.sh` |
""")]

total = len(PAGINAS) + 1
partes = [f"""<section class="pagina escura capa">{estrelas(31)}<div class="centro"><img class="logo" src="{SIMB}">
<div class="eyebrow">REGISTRO DO PROJETO</div><h1>Aparência Nanquim</h1>
<div class="sub">O que foi feito, comparação com as prévias, testes, pendências e como desfazer.</div>
<div class="meta"><span>CÓDIGO <b>{CODIGO}</b></span><span>DATA <b>{DATA}</b></span></div></div>
<div class="produto"><img src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>"""]
for n, (rot, tit, corpo) in enumerate(PAGINAS, 2):
    partes.append(f'<section class="pagina"><div class="topo"><img src="{SIMB}"><span>APARÊNCIA NANQUIM</span></div>'
                  f'<div class="rotulo">{rot}</div><h1 class="titulo">{tit}</h1>{corpo if corpo.startswith("<div") else md.render(corpo)}'
                  f'<div class="rodape"><span>{CODIGO} · {DATA}</span><span>{n} / {total}</span></div></section>')
arq = T / "nanquim.html"
arq.write_text(f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Sidera — Aparência Nanquim</title><style>{CSS}</style></head><body>{"".join(partes)}</body></html>')
r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(SAIDA)], env=dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C"))
if r.returncode == 0 and shutil.which("gs"):                # as capturas em JPEG: de 12 MB para bem menos
    menor = T / "menor.pdf"
    if subprocess.run(["gs", "-q", "-dNOPAUSE", "-dBATCH", "-sDEVICE=pdfwrite", "-dPDFSETTINGS=/printer", f"-sOutputFile={menor}", str(SAIDA)]).returncode == 0:
        shutil.copyfile(menor, SAIDA)
sys.exit(r.returncode)
