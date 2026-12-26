#!/usr/bin/env python3
"""Guia do Estúdio de Voz da Vésper em PDF: arquitetura, ativar, desativar, apagar e reinstalar.

Uso: ferramentas/guia-pdf/voz.py [saida.pdf]
Sem argumento, grava em "<Documentos>/Sidera — Estúdio de Voz da Vésper.pdf".
O visual (CSS, estrelas, grade, img) vem do consulta.py; aqui ficam só os textos.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
base = {"__file__": str(AQUI / "consulta.py"), "__name__": "consulta"}
exec((AQUI / "consulta.py").read_text().split("\ndef rodape(")[0], base)
R, P, M, md, img, grade, estrelas = (base[k] for k in ("R", "P", "M", "md", "img", "grade", "estrelas"))

CMD = f"~/{R.relative_to(Path.home())}/bin/sidera-estudio-voz"
CSS = base["CSS"] + """
.cmd { font-family: JBM; font-size: 9.4pt; color: #DCE6FF; background: #0d1326; border: 1px solid #4F8CFF; border-radius: 8px; padding: 2.6mm 4mm; margin: 1.5mm 0 3.5mm; }
.fluxo { margin: 3mm 0 4mm; }
.cx { background: #121829; border: 1px solid #2A3550; border-radius: 9px; padding: 2.8mm 4mm; font-size: 9pt; line-height: 1.4; }
.cx b { display: block; color: #DCE6FF; font-size: 10.6pt; font-weight: 600; }
.seta { text-align: center; color: #8FB8FF; font-size: 8.6pt; padding: 1.4mm 0; }
.cont { border: 1.5px solid #4F8CFF; border-radius: 12px; padding: 3.5mm 4mm; background: rgba(79,140,255,.06); }
.cont > .t { font-family: JBM; font-size: 7.6pt; letter-spacing: .1em; color: #8FB8FF; margin-bottom: 2.5mm; }
.lado { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; }
"""


def cmd(arg=""):
    return f'<div class="cmd">{CMD}{" " + arg if arg else ""}</div>\n\n'


def cx(titulo, texto):
    return f'<div class="cx"><b>{titulo}</b>{texto}</div>'


DIAGRAMA = f"""<div class="fluxo">
{cx("Você, no Firefox", "Página em http://127.0.0.1:8765: Criar voz, Minhas vozes e Testar fala.")}
<div class="seta">↓ só dentro deste computador ↓</div>
<div class="cont"><div class="t">CONTÊINER vesper-estudio (PODMAN, SEM ROOT, ATÉ 14 GB DE MEMÓRIA)</div>
{cx("Servidor (servidor.py)", "Entrega a página, guarda a fila e faz uma geração por vez. É leve: não carrega nenhum modelo.")}
<div class="seta">↓ liga cada motor só quando precisa e desliga após 5 minutos sem uso ↓</div>
<div class="lado">{cx("Motor de criação (motor_vox.py)", "VoxCPM2: inventa uma voz a partir da descrição.")}{cx("Motor de fala (motor_fala.py)", "Kokoro fala o texto; OpenVoice V2 aplica o timbre da voz escolhida.")}</div></div>
<div class="seta">↓ duas pastas ligadas ao contêiner ↓</div>
<div class="lado">{cx("Volume vesper-modelos", "Os modelos (5,4 GB). O contêiner só lê.")}{cx("~/Projetos/sidera-material/vesper/vesper-vozes", "Seus áudios e as receitas. Ficam fora do contêiner.")}</div>
</div>"""

PAGINAS = [
    ("01 · RESUMO", "O estúdio em uma página", f"""
O Estúdio de Voz cria vozes a partir de uma descrição e deixa você testar cada uma falando qualquer texto. Tudo roda neste computador, sem conta e, depois de instalado, sem internet.

### Os quatro comandos
Abra o terminal com <code>Ctrl+Alt+T</code>, digite o comando e aperte Enter.

| Quero… | Comando |
|---|---|
| **Ativar** e abrir a página | <code>{CMD}</code> |
| **Desativar** e liberar a memória | <code>{CMD} parar</code> |
| Ver o **espaço** usado | <code>{CMD} espaco</code> |
| **Apagar** contêiner e modelos | <code>{CMD} remover</code> |

Para **reinstalar**, use o primeiro comando de novo: ele percebe o que falta e baixa.

### Números deste ThinkPad
| O quê | Medida |
|---|---|
| Criar uma voz de 13 a 16 s, qualidade normal | 4 min 30 s a 5 min 40 s |
| Criar uma voz de 11 a 14 s, qualidade alta | 6 a 8 min |
| Carregar o modelo de criação | cerca de 1 min |
| Começar a falar, com a sua voz | 1,6 a 2,9 s |
| Começar a falar, com o Kokoro Voz 3 | 0,7 a 1,6 s |
| Espaço em disco | 8,8 GB (modelos 5,4 e contêiner 3,4) |

<p class="nota">O estúdio não inicia com o sistema. Depois de reiniciar o computador, ele fica desligado até você ativar.</p>
"""),
    ("02 · ARQUITETURA", "Como as partes se ligam", DIAGRAMA + """

### O caminho de uma voz nova
1. Você descreve a voz e clica em **Gerar**. O pedido entra na fila do servidor.
2. O servidor confere a memória livre e liga o motor de criação.
3. O áudio vai para a pasta das vozes, junto com a receita: descrição, texto, semente e qualidade.
4. A fila é do servidor, não da página. **Fechar o navegador não interrompe a geração.**

**Cancelar** encerra o motor na hora e devolve a memória.
"""),
    ("03 · MODELOS", "Os modelos e a memória", """
| Modelo | Para que serve | Licença |
|---|---|---|
| **VoxCPM2** (4,96 GB) | Criar vozes a partir da descrição | Apache 2.0 |
| **Kokoro 82M** | Falar o texto em português do Brasil | Apache 2.0 |
| **OpenVoice V2** | Passar o timbre da sua voz para a fala do Kokoro | MIT |

Kokoro e OpenVoice somam cerca de 460 MB. Nenhum pede conta nem token. O **Kokoro Voz 3** é a mistura de 60% <code>pf_dora</code> com 40% <code>af_bella</code>, em velocidade 0,92.

### Por que não o Pocket TTS
A versão dele que imita vozes exige login no Hugging Face. Kokoro com OpenVoice faz esse papel sem conta.

<p class="nota">Limite dessa troca: na aba Testar fala, só o <b>timbre</b> é o da sua voz. O ritmo e o sotaque são do Kokoro, então a fala não sai igual ao áudio original.</p>

### Memória
| Situação | O que acontece |
|---|---|
| Estúdio aberto, sem gerar | Uso pequeno: nenhum modelo carregado |
| Criando voz | Cerca de 11 GB em uso |
| Testando fala | Cerca de 2 GB em uso |
| 5 minutos sem uso | O modelo sai da memória sozinho |
| Falta memória para os dois | O estúdio desliga um motor antes de ligar o outro |
| Menos de 10 GB livres ao criar | Ele avisa e não começa; feche programas e tente de novo |

### Segurança
- A página só atende em <code>127.0.0.1</code>: outros aparelhos da rede não chegam nela.
- Outros sites abertos no navegador não conseguem mandar comandos ao estúdio.
- O contêiner roda sem root, sem privilégios extras, e só enxerga a pasta das vozes e os modelos.
"""),
    ("04 · USAR", "As três abas", img(P / "2026-12-23-voz-criar.png", "CRIAR VOZ", largura=112) + """

**Criar voz.** Descreva como ela soa, acrescente ajustes como *mais natural* e clique em **Gerar**. Para refazer uma voz igual, marque **Repetir uma semente** e mantenha a descrição, o texto e a qualidade.

""" + '<div class="dupla">' + img(P / "2026-12-23-voz-vozes.png", "MINHAS VOZES") + img(P / "2026-12-23-voz-falar.png", "TESTAR FALA") + """</div>

**Minhas vozes.** Ouça, renomeie, favorite, baixe ou exclua. **Usar como voz da Vésper** salva uma cópia como <code>vesper.wav</code> e guarda a anterior como <code>vesper-anterior-(data).wav</code>.

**Testar fala.** Escolha uma voz, digite e clique em **Falar**. A tabela ao lado compara os tempos com o Kokoro Voz 3.
"""),
    ("05 · ATIVAR E DESATIVAR", "Ligar e desligar", """
### Ativar
""" + cmd() + """
1. O comando liga o contêiner e espera ele ficar pronto.
2. O Firefox abre na página do estúdio.
3. Pode fechar o terminal: o estúdio continua ligado.

O endereço costuma ser <code>http://127.0.0.1:8765</code>. Se essa porta estiver ocupada, o estúdio usa a próxima livre e mostra o endereço no terminal. O endereço só funciona com o estúdio ativo.

### Desativar
""" + cmd("parar") + """
Desliga o contêiner e libera a memória. Vozes, modelos e a voz escolhida continuam no disco, e ativar de novo leva segundos.

<p class="nota">Espere a fila terminar antes de desativar. A geração em andamento e as que estão esperando se perdem; as vozes prontas, não.</p>

### Conferir se está ligado
<div class="cmd">podman ps</div>

Se aparecer <code>vesper-estudio</code> na lista, está ativo. Lista vazia quer dizer desligado.

### Fechar a página não desativa
Fechar a aba só fecha a janela. O estúdio segue ligado, com pouca memória, até você usar <code>parar</code> ou desligar o computador.
"""),
    ("06 · APAGAR E REINSTALAR", "Remover, voltar e restaurar", """
### Apagar
""" + cmd("remover") + """
O comando **não pede confirmação**. Ele age assim:

| Apaga | Mantém |
|---|---|
| Contêiner e programas (3,4 GB) | Áudios e receitas em <code>~/Projetos/sidera-material/vesper/vesper-vozes</code> |
| Modelos (5,4 GB) | A voz escolhida, <code>vesper.wav</code> |
| | A cópia em <code>~/Documentos/Vozes da Vésper</code> |

A imagem básica do Python (124 MB) pode continuar no Podman.

### Reinstalar
""" + cmd() + """
1. Tenha internet e pelo menos 25 GB livres: o comando confere o espaço e para se faltar.
2. São cerca de 7 GB de download. Deixe o terminal aberto até a página abrir.
3. Se a internet cair, rode o mesmo comando de novo.

A reinstalação usa os arquivos de <code>""" + f"~/{R.relative_to(Path.home())}" + """</code>. Não apague essa pasta.

### Restaurar as vozes da cópia
Só é preciso se você apagar a pasta de Downloads. Com o estúdio desativado:

<div class="cmd">mkdir -p ~/Projetos/sidera-material/vesper/vesper-vozes<br>cp -rn ~/Documentos/"Vozes da Vésper"/. ~/Projetos/sidera-material/vesper/vesper-vozes/</div>

O comando não substitui arquivos que já existem. As receitas ficam na pasta oculta <code>.fichas</code>; no gerenciador de arquivos, <code>Ctrl+H</code> mostra.

<p class="nota">A cópia em Documentos é de 23/12/2026 e não se atualiza sozinha. Vozes criadas depois ficam só em Downloads até você copiar de novo.</p>
"""),
    ("07 · SOCORRO", "Se algo der errado", f"""
| Situação | O que fazer |
|---|---|
| A página não abre | O estúdio está desligado: ative pelo comando |
| "O estúdio não respondeu" | Desative, ative de novo e recarregue a página |
| "Pouca memória" | Feche programas pesados, como navegador com muitas abas, e gere de novo |
| "O motor parou: faltou memória" | Igual ao item acima; as outras vozes não são afetadas |
| "Há uma geração em andamento" | Espere terminar ou cancele em Criar voz: é uma por vez |
| A primeira fala demora 20 s | É o modelo carregando; as próximas começam em 1 a 3 s |
| Erro ao baixar os modelos | Confira a internet e ative de novo |
| Nada resolve | <code>remover</code> e depois ative: reinstala do zero, sem perder as vozes |

Para ver as mensagens internas com o estúdio ativo:
<div class="cmd">podman logs vesper-estudio</div>

### Onde fica cada coisa
| O quê | Onde |
|---|---|
| Vozes em uso | <code>~/Projetos/sidera-material/vesper/vesper-vozes</code> |
| Receitas das vozes | <code>~/Projetos/sidera-material/vesper/vesper-vozes/.fichas</code> |
| Cópia guardada | <code>~/Documentos/Vozes da Vésper</code> |
| Comando | <code>{CMD}</code> |
| Código do estúdio | <code>~/{R.relative_to(Path.home())}/ferramentas/estudio-voz</code> |
| Modelos | volume <code>vesper-modelos</code> do Podman |
| Programas | imagem <code>vesper-estudio:1</code> do Podman |

### Ainda não existe
- Atalho "Estúdio de Voz da Vésper" no menu de aplicativos.
- Botões em Vésper > Voz no app Sidera: o app ainda não tem a seção da Vésper.
"""),
]


def rodape(n, total):
    return (f'<div class="rodape"><span>Sidera · Estúdio de Voz da Vésper · um produto EduNasc</span>'
            f'<span>{n:02d} / {total:02d}</span></div>')


total = len(PAGINAS) + 1
partes = [f"""<section class="pagina capa">{estrelas(23)}<div class="centro">
<img class="logo" src="{(M / 'Sidera/Logo-completo/sidera-logo-completo-fundo-escuro.svg').as_uri()}">
<div class="eyebrow">GUIA DO ESTÚDIO</div><h1>Estúdio de Voz<br>da Vésper</h1>
<div class="sub">Como funciona por dentro e como ativar, desativar, apagar e reinstalar. Dezembro de 2026.</div>
</div><div class="produto"><span>UM PRODUTO</span>
<img src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>"""]
for i, (rot, tit, corpo) in enumerate(PAGINAS, start=2):
    partes.append(f'<section class="pagina"><div class="rotulo">{rot}</div><h1 class="titulo">{tit}</h1>'
                  f'{md.render(corpo)}{rodape(i, total)}</section>')
html = f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(partes)}</body></html>'

if len(sys.argv) > 1:
    saida = Path(sys.argv[1]).resolve()
else:
    d = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True).stdout.strip()
    saida = Path(d or Path.home() / "Documentos") / "Sidera — Estúdio de Voz da Vésper.pdf"
with tempfile.TemporaryDirectory() as tmp:
    arq = Path(tmp) / "guia.html"
    arq.write_text(html)
    amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")   # nome da impressora do GTK é traduzido
    r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida)], env=amb)
sys.exit(r.returncode)
