#!/usr/bin/env python3
"""Guia ilustrado do Sidera em PDF, com as cores e as fontes da marca (A4, página por página).

Uso: ferramentas/guia-pdf/gerar.py [saida.pdf]
Sem argumento, grava em "<Documentos>/Sidera — Guia ilustrado (tema Sidera).pdf".
Precisa de python3-markdown-it-py (vem com o Textual) e do WebKitGTK 6 (webkitgtk6.0 no Fedora,
webkitgtk-6.0 no Arch). O texto é o mesmo do guia online; os prints ficam em docs/prints/.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

AQUI = Path(__file__).resolve().parent
R = AQUI.parents[1]                     # raiz do repositório
P = R / "docs/prints"
M = R / "assets/marca"


def _g(nome):                           # prints do app tirados para o guia
    return P / f"2026-12-19-guia-{nome}.png"


md = MarkdownIt("commonmark").enable("table")


def img(arq, legenda, altura=None, largura=None):
    est = []
    if altura:
        est.append(f"max-height:{altura}mm")
    if largura:
        est.append(f"max-width:{largura}mm")
    st = f' style="{";".join(est)}"' if est else ""
    return (f'<figure><img src="{Path(arq).as_uri()}"{st}>'
            f'<figcaption>{legenda}</figcaption></figure>')


def dupla(a, b):
    return f'<div class="dupla">{a}{b}</div>'


# (rótulo, título, corpo) — corpo mistura markdown e figuras HTML
PAGINAS = [
    ("01 · PORTAS", "Onde se muda cada coisa", f"""
Três portas levam a todos os ajustes. O **app Sidera** é a principal; o **menu de terminal** tem as mesmas opções, para quando a tela estiver estranha.

| Porta | Como abrir | Para quê |
|---|---|---|
| **App Sidera** | `Super+I`, ou clique direito no botão ⚙ da barra | Todos os ajustes do Sidera, com busca (`Ctrl+F`) |
| **Menu de terminal** | `Super+Shift+Enter` | As mesmas opções do app, pelo teclado (`/` busca) |
| **Configurações do Noctalia** | `Super+,` | Detalhes da barra, notificações e Central que o app não cobre |
| **Botão ⚙ da barra** | Clique esquerdo | Ações rápidas: papel de parede, paleta, widgets, app |

{img(P / "2026-12-19-escala-depois-desktop-125.png", "A área de trabalho do Sidera: barra, widgets de Música, Sistema e Frase", 100)}
"""),
    ("02 · MAPA", "O que mudar e onde", """
| Quero mudar… | Onde no app (`Super+I`) |
|---|---|
| Papel de parede | Papel de parede |
| Fundo e relógio da tela de bloqueio | Tela de bloqueio |
| Imagem do topo do launcher | Banner do launcher |
| Cores do tema, estilo das áreas de trabalho | Aparência |
| Tamanho de tudo (escala), tamanho só da barra e painéis | Tela e escala |
| Altura, posição e itens da barra | Barra |
| Largura, fonte, modos e ordem do launcher | Launcher |
| Bordas, brilho, cantos, espaços, transparência, animações, encaixe, canto quente | Janelas |
| Widgets da área de trabalho (Sistema, Música, Frase, GIF) | Widgets |
| Posição, tempo e som das notificações; Central de controle | Notificações e Central |
| Fonte, cores e cursor do terminal; fastfetch e prompt | Terminal e shell |
| Qualquer atalho de teclado | Atalhos |
| Teclado, teclados externos, luz pelo Scroll Lock, teclas Fn, Caps Lock, touchpad, mouse, gravação, bateria, backup | Sistema |
| Versões, validação, perfis por notebook, restaurar | Sobre e diagnóstico |
| Guias e explicação de cada opção | Ajuda |

### Como todo ajuste funciona

1. **Vale na hora.** Mexeu, já aplicou; números esperam meio segundo depois do último clique.
2. **Desfazer.** Um aviso aparece embaixo da janela com o botão Desfazer por alguns segundos.
3. **Prévia de 15 s.** Escala, tamanho da interface e atalhos aplicam como teste: aperte **Manter** para ficar; sem resposta, volta sozinho.
4. **Validado antes de ficar.** O Sidera confere a configuração com o Umbriel e o Noctalia; se algo não passa, desfaz e avisa.
5. **Busca.** `Ctrl+F` no app (ou `/` no menu de terminal) acha qualquer opção pelo nome.
6. **Explicação.** Cada opção tem uma linha dizendo o que faz; o ⓘ de cada grupo abre a Ajuda no assunto.
"""),
    ("03 · APARÊNCIA", "Papel de parede e bloqueio", f"""
### Papel de parede
App → **Papel de parede**. Clique numa imagem e ela entra com transição suave. **Importar imagem…** traz uma foto de qualquer pasta (recortar, preencher, ajustar ou original); o Sidera faz uma cópia em `~/Imagens/Wallpapers` e não mexe no original.

{img(_g("papel"), "App → Papel de parede", 80)}

### Tela de bloqueio
App → **Tela de bloqueio**. Escolha uma imagem, veja a prévia com o relógio e aperte **Usar esta**. Bloquear: `Super+L`.

{img(_g("bloqueio"), "App → Tela de bloqueio, com a prévia", 80)}
"""),
    ("03 · APARÊNCIA", "Banner e paleta", f"""
### Banner do launcher
App → **Banner do launcher**. A prévia já mostra o recorte no formato do banner (2,4:1). Ajuste o lado, a altura e a largura, depois **Recortar e aplicar**. Vale na próxima vez que o launcher abrir (`Ctrl+Espaço`).

{img(_g("banner"), "App → Banner do launcher", 84)}

### Paleta e áreas de trabalho
App → **Aparência**. **Paleta:** Sidera (azul-noite), Sidera Rosa ou gerada do papel de parede; bordas, Kitty, launcher e o app acompanham. **Áreas de trabalho:** pontos, números ou símbolos na barra.

{img(_g("aparencia"), "App → Aparência", 84)}
"""),
    ("04 · TELA", "Escala e barra", f"""
### Tela e escala
1. App → **Tela e escala** → **Escala da tela** (100, 125, 150% ou personalizado) → **Testar**.
2. Gostou: **Manter**. Não gostou ou não consegue ler: não faça nada, em 15 s volta sozinho.
3. **Tamanho da interface** faz o mesmo só com a barra, os painéis e os menus. Deixe em 100% se já usa a escala da tela: os dois se somam.

{img(_g("tela"), "App → Tela e escala", 78)}

### Barra
App → **Barra**: altura, texto, opacidade das cápsulas, posição e esconder sozinha. Nos itens, ↑ ↓ mudam a ordem, ← → trocam de lado e — tira; **Adicionar item** traz de volta. O botão ⚙ fica antes da bandeja: clique esquerdo = ações rápidas, direito = app.

{img(_g("barra"), "App → Barra", 78)}
"""),
    ("04 · LAUNCHER E JANELAS", "Launcher e janelas", f"""
### Launcher
App → **Launcher** (abre com `Ctrl+Espaço`): largura, fonte e os modos Apps, Arquivos, Área de transferência e Música. Ligue, desligue e mude a ordem; o primeiro ligado é o que abre. No launcher, ← e → trocam de modo.

{img(_g("launcher"), "App → Launcher", 84)}

### Janelas
App → **Janelas**: borda, contorno, brilho, cantos, espaço, opacidade sem foco, sombra, desfoque, animações e o canto quente (mouse no canto superior esquerdo = visão geral, 200 ms).

{img(_g("janelas"), "App → Janelas", 84)}
"""),
    ("05 · JANELAS E WIDGETS", "Encaixe e widgets", f"""
### Encaixar janelas
- **Ao arrastar:** leve a janela até uma borda ou um canto. Em Janelas → Encaixe ao arrastar, cada borda e canto pode encaixar, maximizar ou não fazer nada.
- **Pelo teclado:** em Janelas → Encaixe pelo teclado, ligue metades e quartos e escolha a tecla de cada um. Já vêm prontos `Super+←` / `→`, `Super+↑` (maximizar) e `Super+↓` (minimizar).

### Widgets da área de trabalho
App → **Widgets**: Sistema (CPU e memória), Música, Frase e GIF, todos nativos do Noctalia.

1. **Com as janelas:** ficar atrás, sumir com janela maximizada ou só aparecer no `Super+D`.
2. **Cada widget:** liga, desliga e escolhe o estilo (vidro, sólido ou só texto). A Música tem tamanho; o GIF aceita **Adicionar GIF…**.
3. **Posição:** **Editar na tela**, arraste e aperte **Concluir e guardar**. Fica guardada em fração da tela: volta ao mesmo lugar em qualquer resolução.

{img(_g("widgets"), "App → Widgets", 110)}
"""),
    ("06 · NOTIFICAÇÕES E TERMINAL", "Notificações, Central e terminal", f"""
### Notificações e Central de controle
App → **Notificações e Central**: posição, tempo na tela, largura, quantas ao mesmo tempo, nome do app, botões de ação e som. Central (`Super+A`): largura, barra lateral, botão de sessão e visualizador.

{img(_g("notificacoes"), "App → Notificações e Central", 80)}

### Terminal e shell
App → **Terminal e shell**. Kitty: fonte, tamanho, opacidade, espaço interno, cursor, histórico. zsh: fastfetch ao abrir, `Ctrl+L` limpa e mostra o fastfetch, e o prompt (EDU BLUE ou outros presets).

{img(_g("terminal"), "App → Terminal e shell", 80)}
"""),
    ("07 · ATALHOS", "Trocar um atalho", f"""
App → **Atalhos**. Cada linha mostra o que o atalho faz e a tecla atual.

1. Clique na tecla do atalho (por exemplo, **Ctrl+Espaço** do launcher).
2. Aperte a combinação nova. Se já é de outro atalho do Sidera, o app recusa; se é de um atalho do pacote, avisa.
3. O atalho novo vale na hora, como teste. Aperte **Manter** em até 15 s; sem resposta, volta ao anterior.

Todos os atalhos com busca: `Super+F1` ou `Super+?`. Teclas Fn e o passo de volume e brilho: Sistema → Teclas especiais.

{dupla(img(_g("atalhos"), "App → Atalhos"), img(P / "2026-12-19-D-depois-app-atalho-15s.png", "A prévia de 15 s: Manter ou Voltar"))}
"""),
    ("07 · CAPTURAS", "Capturas e gravação de tela", f"""
Aperte `Print` e escolha:

| Opção | O que faz |
|---|---|
| Região (com anotação) | Seleciona uma área e abre para desenhar e escrever |
| Região | Seleciona uma área |
| Tela inteira | A tela toda |
| Janela em foco | Só a janela ativa |
| Gravar tela | Sem áudio, áudio do sistema, microfone ou os dois |

Durante a gravação, `Print` mostra **Parar gravação** com o tempo. Pasta, quadros por segundo e qualidade: App → Sistema → Captura.

{img(P / "2026-12-19-G-depois-gravacao-menu.png", "O menu do Print", 80)}
"""),
    ("08 · SISTEMA", "Teclado e teclados externos", f"""
App → **Sistema**. Cada grupo vale na hora.

- **Layouts:** só ABNT2, ou ABNT2 + US Internacional (`Super+Alt+Espaço` alterna; o atual aparece na barra, "PT").
- **Modelo e repetição:** modelo (ABNT2 por padrão), atraso e velocidade da tecla segurada, Num Lock ao entrar.

{img(_g("sistema"), "App → Sistema: layouts e teclados conhecidos", 92)}

### Teclados externos
1. Conecte um teclado que o Sidera nunca viu: uma notificação pergunta o layout. Fechar sem escolher deixa ABNT2.
2. A resposta fica lembrada pelo nome. Em **Teclados conhecidos**: trocar o layout, esquecer ou desligar a pergunta.

{img(P / "2026-12-19-teclado-depois-pergunta-teclado-novo.png", "A pergunta ao conectar um teclado novo", 40)}
"""),
    ("08 · SISTEMA", "Luz, teclas, touchpad e bateria", f"""
### Luz do teclado pelo Scroll Lock
Muitos teclados USB com luz acendem pela luz do Scroll Lock. Com **Luz do teclado pelo Scroll Lock** ligado (o padrão), a luz acende sozinha ao conectar e a tecla Scroll Lock liga e desliga. Logo depois de conectar, o primeiro toque deixa a luz acesa; dali em diante alterna.

{img(P / "2026-12-19-teclado-depois-app-luz-scroll.png", "App → Sistema → Teclado", 100)}

### Teclas especiais, touchpad e mouse
- **Teclas especiais:** passo do volume e do brilho, o que o Caps Lock faz, Alt+Tab e Super só com a área atual, o que o `Super+D` mostra.
- **Touchpad:** tocar para clicar, tocar e arrastar, rolagem natural, desligar enquanto digita, velocidade. **Mouse:** rolagem e velocidade.

### Captura, bateria e backup
- **Captura:** pasta, quadros e qualidade das gravações.
- **Bateria:** limite de carga (ThinkPad 75–80%; IdeaPad modo conservação).
- **Backup:** pontos do snapper e Btrfs Assistant para voltar o sistema inteiro.
"""),
    ("09 · DIAGNÓSTICO", "Sobre, diagnóstico e ajuda", f"""
### Sobre e diagnóstico
Versões, **Validar** tudo de uma vez, registros e relatório, **perfis por notebook** (salvar, exportar `.json`, importar; trocou o SSD de notebook, o perfil entra no login) e **Restaurar último funcionando**.

{img(_g("sobre"), "App → Sobre e diagnóstico", 82)}

### Ajuda
Guia rápido, guia de uso, referência técnica e "O que cada opção faz", sem internet. O ⓘ de cada grupo abre a Ajuda no assunto certo.

{img(_g("ajuda"), "App → Ajuda", 82)}
"""),
    ("10 · TERMINAL E NOCTALIA", "Menu de terminal e Noctalia", f"""
### Menu de terminal
`Super+Shift+Enter` abre o menu **sidera** no terminal, com as mesmas opções do app. Setas e Enter; `/` busca. O terminal não recebe a tecla Super, então atalhos são digitados por extenso (`Super+?`). É a saída quando a tela ficou estranha.

{img(P / "2026-12-19-teclado-depois-tui-teclados.png", "Menu de terminal → Teclado", 95)}

### Configurações do Noctalia
`Super+,` abre as Configurações do Noctalia, o shell que desenha a barra, a Central, as notificações, os widgets e o bloqueio. Vá lá para o que o app não cobre:

- Detalhes de cada item da barra (relógio, bateria, rede, bandeja).
- O resto das notificações e da Central.
- **Aparência → Escala da Interface:** o mesmo "Tamanho da interface" do app; deixe em 100% se usa a escala da tela.
"""),
    ("11 · RECUPERAÇÃO", "Se algo der errado", """
| Situação | O que fazer |
|---|---|
| Acabei de mudar algo | **Desfazer** no aviso embaixo da janela do app |
| Escala ou atalho deixou a tela ruim | Não confirme: volta sozinho em 15 s |
| O app ficou difícil de usar | `Super+Shift+Enter` abre o menu de terminal |
| Atualizei o sistema e algo quebrou | Notificação do login → **Restaurar último funcionando**, ou App → Sobre e diagnóstico |
| Quero voltar o sistema inteiro | App → Sistema → Backup: snapper e Btrfs Assistant |
| A sessão não abre | `Ctrl+Alt+F3`, entrar e rodar `instalar.sh --so-configs` na pasta do repositório (linha `REPO` de `~/.config/sidera/instalacao.conf`) |

### Atalhos que mais se usa

| Tecla | O que faz |
|---|---|
| `Ctrl+Espaço` | Launcher: apps, arquivos, área de transferência e música |
| `Super` | Janelas da área atual |
| `Super+Espaço` | Visão geral de todas as áreas |
| `Super+I` | App Sidera |
| `Super+A` | Central de controle |
| `Super+D` | Mostrar a área de trabalho |
| `Super+1` … `7` | Ir para a área 1 … 7 |
| `Print` | Capturas e gravação |
| `Super+L` | Bloquear |
| `Super+F1` ou `Super+?` | Todos os atalhos, com busca |
"""),
]

CSS = f"""
@font-face {{ font-family: Outfit; src: url('{(M / "Fontes/Outfit/Outfit-Variable.ttf").as_uri()}'); font-weight: 100 900; }}
@font-face {{ font-family: JBM; src: url('{(M / "Fontes/JetBrains-Mono/JetBrainsMono-Variable.ttf").as_uri()}'); font-weight: 100 800; }}
@page {{ size: A4; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: #0A0E1A; }}
body {{ font-family: Outfit; color: #C9D4F2; font-size: 10.2pt; line-height: 1.5; }}
.pagina {{ width: 210mm; height: 296mm; padding: 16mm 17mm 18mm; position: relative; overflow: hidden;
  page-break-after: always; break-after: page;
  background: radial-gradient(ellipse 90% 45% at 85% 0%, #16204a 0%, rgba(10,14,26,0) 70%), #0A0E1A; }}
.rotulo {{ font-family: JBM; font-size: 7.5pt; letter-spacing: .32em; color: #8FB8FF; margin-bottom: 2mm; }}
h1.titulo {{ font-size: 25pt; font-weight: 700; color: #DCE6FF; margin: 0 0 5mm; line-height: 1.1; }}
h3 {{ font-size: 12.5pt; font-weight: 600; color: #8FB8FF; margin: 4mm 0 1.5mm; }}
p {{ margin: 0 0 2.5mm; }}
strong {{ color: #DCE6FF; font-weight: 600; }}
code {{ font-family: JBM; font-size: 8.4pt; color: #8FB8FF; background: #121829; border: 1px solid #2A3550;
  border-radius: 4px; padding: 0 1.2mm; white-space: nowrap; }}
ul, ol {{ margin: 0 0 2.5mm; padding-left: 5.5mm; }}
li {{ margin-bottom: 1mm; }}
li::marker {{ color: #4F8CFF; font-weight: 600; }}
table {{ width: 100%; border-collapse: separate; border-spacing: 0; margin: 2mm 0 4mm; font-size: 9.4pt;
  background: #121829; border: 1px solid #2A3550; border-radius: 8px; overflow: hidden; }}
th {{ text-align: left; font-family: JBM; font-size: 7.4pt; letter-spacing: .12em; text-transform: uppercase;
  color: #8FB8FF; background: #161e36; padding: 2.2mm 3mm; border-bottom: 1px solid #2A3550; }}
td {{ padding: 1.8mm 3mm; border-bottom: 1px solid #1d2640; vertical-align: top; }}
tr:last-child td {{ border-bottom: 0; }}
figure {{ margin: 2.5mm 0 4mm; text-align: center; }}
figure img {{ max-width: 100%; border-radius: 9px; border: 1px solid #2A3550;
  box-shadow: 0 0 0 4px rgba(79,140,255,.06); }}
figcaption {{ font-family: JBM; font-size: 7pt; letter-spacing: .08em; color: #6C7CFF; margin-top: 1.5mm; }}
.dupla {{ display: flex; gap: 5mm; align-items: flex-start; }}
.dupla figure {{ flex: 1; }}
.rodape {{ position: absolute; left: 17mm; right: 17mm; bottom: 9mm; display: flex; justify-content: space-between;
  font-family: JBM; font-size: 7pt; color: #56628a; border-top: 1px solid #1d2640; padding-top: 2.5mm; }}
/* capa e contracapa */
.capa {{ background: radial-gradient(ellipse 80% 55% at 50% 38%, #1b2a66 0%, #0f1736 45%, #0A0E1A 80%); }}
.capa .centro {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }}
.capa .logo {{ width: 128mm; }}
.capa .mascote {{ width: 76mm; margin-top: 6mm; }}
.pagina.capa:not(.contra) .logo {{ width: 84mm; }}
.pagina.capa:not(.contra) .eyebrow {{ margin-top: 5mm; }}
.pagina.capa:not(.contra) .centro {{ bottom: 34mm; }}
.capa .eyebrow {{ font-family: JBM; font-size: 8pt; letter-spacing: .45em; color: #8FB8FF; margin-top: 16mm; }}
.capa h1 {{ font-size: 30pt; color: #DCE6FF; margin: 4mm 0 3mm; font-weight: 700; line-height: 1.1; }}
.capa .sub {{ font-size: 11.5pt; color: #9fb0dc; max-width: 130mm; }}
.capa .produto {{ position: absolute; bottom: 22mm; left: 0; right: 0; text-align: center; }}
.capa .produto span {{ display: block; font-family: JBM; font-size: 7.5pt; letter-spacing: .35em; color: #6C7CFF; margin-bottom: 3mm; }}
.capa .produto img {{ width: 52mm; }}
.pagina:last-child {{ page-break-after: auto; break-after: auto; }}
.estrelas {{ position: absolute; inset: 0; opacity: .55; }}
.contra .citacao {{ font-size: 15pt; color: #DCE6FF; max-width: 135mm; line-height: 1.45; }}
.contra .autor {{ font-family: JBM; color: #8FB8FF; letter-spacing: .2em; font-size: 8pt; margin-top: 5mm; }}
.paleta {{ display: flex; gap: 3mm; margin-top: 14mm; }}
.paleta div {{ width: 14mm; height: 9mm; border-radius: 3px; border: 1px solid #2A3550; }}
"""


def estrelas(semente):
    import random
    rnd = random.Random(semente)
    pts = "".join(
        f'<circle cx="{rnd.uniform(0, 210):.1f}" cy="{rnd.uniform(0, 297):.1f}" r="{rnd.choice([0.18, 0.25, 0.35, 0.5])}" '
        f'fill="#DCE6FF" opacity="{rnd.uniform(0.25, 0.9):.2f}"/>' for _ in range(140))
    return f'<svg class="estrelas" viewBox="0 0 210 297" preserveAspectRatio="none">{pts}</svg>'


def rodape(n, total):
    return (f'<div class="rodape"><span>Sidera · Guia ilustrado · um produto EduNasc</span>'
            f'<span>{n:02d} / {total:02d}</span></div>')


total = len(PAGINAS) + 2
partes = [f"""<section class="pagina capa">{estrelas(7)}<div class="centro">
<img class="logo" src="{(M / 'Sidera/Logo-completo/sidera-logo-completo-fundo-escuro.svg').as_uri()}">
<img class="mascote" src="{(R / 'imagens/mascote/vesper-acenando.png').as_uri()}">
<div class="eyebrow">GUIA ILUSTRADO</div>
<h1>Como alterar tudo<br>pela interface</h1>
<div class="sub">Tela por tela, como mudar cada parte do ambiente desktop sem abrir arquivo nenhum: app Sidera, menu de terminal e Configurações do Noctalia.</div>
</div><div class="produto"><span>UM PRODUTO</span>
<img src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>"""]
for i, (rot, tit, corpo) in enumerate(PAGINAS, start=2):
    partes.append(f'<section class="pagina"><div class="rotulo">{rot}</div><h1 class="titulo">{tit}</h1>'
                  f'{md.render(corpo)}{rodape(i, total)}</section>')
cores = "".join(f'<div style="background:{c}"></div>' for c in
                ("#0A0E1A", "#121829", "#4F8CFF", "#8FB8FF", "#6C7CFF", "#DCE6FF", "#2A3550"))
partes.append(f"""<section class="pagina capa contra">{estrelas(11)}<div class="centro">
<img style="width:34mm" src="{(M / 'Sidera/Simbolo/sidera-simbolo-fundo-escuro.svg').as_uri()}">
<p class="citacao" style="margin-top:12mm">“Solidão entre as estrelas. Dentro de mim mesmo me perdi e, dentro de mim mesmo, hei de me encontrar.”</p>
<div class="autor">— EDUNASC</div><div class="paleta">{cores}</div></div>
<div class="produto"><img style="width:44mm" src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>""")

html = f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><style>{CSS}</style></head><body>{"".join(partes)}</body></html>'


def documentos() -> Path:
    try:
        d = subprocess.run(["xdg-user-dir", "DOCUMENTS"], capture_output=True, text=True).stdout.strip()
    except OSError:
        d = ""
    return Path(d) if d else Path.home() / "Documentos"


saida = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else documentos() / "Sidera — Guia ilustrado (tema Sidera).pdf"
with tempfile.TemporaryDirectory() as tmp:
    arq = Path(tmp) / "guia.html"
    arq.write_text(html)
    # a impressora "Print to File" do GTK tem o nome traduzido: imprime com o locale C
    amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")
    r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida)], env=amb)
sys.exit(r.returncode)
