#!/usr/bin/env python3
"""Guia rápido de consulta do Sidera em PDF: ferramentas de gerenciamento, onde mudar cada coisa e atalhos.

Uso: ferramentas/guia-pdf/consulta.py [saida.pdf]
Sem argumento, grava em "<Documentos>/Sidera — Guia rápido de consulta.pdf".
Precisa de python3-markdown-it-py (vem com o Textual) e do WebKitGTK 6 (webkitgtk6.0 no Fedora,
webkitgtk-6.0 no Arch). Mesmo visual do gerar.py (guia ilustrado); o texto fica em PAGINAS, aqui.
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


# (rótulo, título, corpo)
def grade(*cols):
    return '<div class="grade">' + "".join(f"<div>\n\n{c}\n\n</div>" for c in cols) + "</div>"


def ferr(icone, nome, tecla, faz, quando):
    return (f'<div class="ferr"><div class="fi">{icone}</div><div><div class="fn">{nome}</div>'
            f'<div class="ft">{tecla}</div><div class="fd">{faz}</div><div class="fq">{quando}</div></div></div>')


FERR = "".join([
    ferr("✦", "App Sidera", "<code>Super+I</code> · clique direito no ⚙ da barra",
         "Todos os ajustes do Sidera, em 15 seções. <code>Ctrl+F</code> busca qualquer opção; o ⓘ de cada grupo abre a Ajuda.",
         "A porta principal: comece sempre por aqui."),
    ferr("▤", "Menu de terminal <span>sidera</span>", "<code>Super+Shift+Enter</code>",
         "As mesmas opções do app, pelo teclado. Setas e Enter; <code>/</code> busca; <code>Esc</code> volta.",
         "Quando a tela ficou estranha ou o app não abre."),
    ferr("⚙", "Botão ⚙ da barra", "clique esquerdo",
         "Ações rápidas: papel de parede, paleta, escala, editar widgets, abrir o app, ajuda.",
         "Para a troca rápida do dia a dia."),
    ferr("◐", "Configurações do Noctalia", "<code>Super+,</code>",
         "O shell que desenha barra, Central, notificações, OSD, widgets e bloqueio. Detalhes de cada item da barra, resto das notificações e da Central.",
         "Para o que o app Sidera não cobre."),
    ferr("◎", "Central de controle", "<code>Super+A</code> · clique direito na barra",
         "Início, Mídia, Áudio, Wi-Fi, Bluetooth e Notificações.",
         "Rede, som e Bluetooth na hora."),
    ferr("?", "Ajuda de atalhos", "<code>Super+F1</code> ou <code>Super+?</code>",
         "Lista de TODOS os atalhos ativos, com busca, lida na hora da configuração.",
         "Esqueceu uma tecla? Comece aqui."),
    ferr("⌕", "Launcher", "<code>Ctrl+Espaço</code> · ✦ da barra",
         "Modos Apps, Arquivos, Área de transferência e Música. <code>←</code> <code>→</code> trocam de modo.",
         "Abrir apps, achar arquivos, colar do histórico."),
    ferr("◰", "Captura", "<code>Print</code>",
         "Tela congelada: Área, Tela ou Janela; Foto ou Vídeo (com áudio); <code>Enter</code> captura. Gravando: <code>Print</code> de novo ou o ■ ao lado do relógio para.",
         "Capturas e vídeos da tela."),
    ferr("⟲", "Backup do sistema", "App → Sistema → Backup",
         "Pontos do snapper e o Btrfs Assistant para voltar o sistema inteiro.",
         "Atualização quebrou algo além do Sidera."),
])

PAGINAS = [
    ("01 · FERRAMENTAS", "As ferramentas de gerenciamento", f"""
Tudo no Sidera se muda por uma destas portas, sem abrir arquivo. Toda mudança vale na hora, tem **Desfazer**, e o que pode deixar a tela inutilizável (escala, atalhos) volta sozinho em 15 s se você não confirmar.

<div class="ferrs">{FERR}</div>
"""),
    ("02 · ONDE MUDAR", "Quero mudar… → onde", """
| Quero mudar… | App Sidera (<code>Super+I</code>) | Menu de terminal |
|---|---|---|
| Papel de parede, importar foto | Papel de parede | Papel de parede |
| Fundo e relógio do bloqueio | Tela de bloqueio | Tela de bloqueio |
| Imagem do topo do launcher | Banner do launcher | Banner |
| Paleta de cores, estilo das áreas | Aparência | Aparência |
| Escala da tela, tamanho da interface | Tela e escala | Tela |
| Altura, posição e itens da barra | Barra | Barra |
| Largura, fonte e modos do launcher | Launcher | Launcher |
| Bordas, brilho, cantos, sombra, animações, encaixe, canto quente | Janelas | Janelas |
| Widgets (Sistema, Música, Frase, GIF) e posição | Widgets | Widgets |
| Notificações e Central de controle | Notificações e Central | Notificações |
| Kitty, fastfetch, <code>Ctrl+L</code>, prompt | Terminal e shell | Shell |
| Qualquer atalho de teclado | Atalhos | Atalhos |
| Teclado, teclados externos, luz pelo Scroll Lock, Fn, Caps Lock | Sistema | Teclado |
| Pasta, formato e aviso das capturas; áudio e qualidade do vídeo | Captura | Captura: foto / vídeo |
| Touchpad, mouse, bateria, backup | Sistema | Sistema |
| Versões, validar, perfis por notebook, restaurar | Sobre e diagnóstico | Sobre |
| Guias e "o que cada opção faz" | Ajuda | Ajuda |

### Só nas Configurações do Noctalia (<code>Super+,</code>)
- Detalhes de cada item da barra: relógio, bateria, rede, bandeja.
- O resto das notificações e da Central de controle.
- **Aparência → Escala da Interface** é o mesmo "Tamanho da interface" do app: deixe em 100% se já usa a escala da tela (os dois se somam).

### Abrir o app direto numa seção
<code>sidera-app papel</code> · <code>bloqueio</code> · <code>banner</code> · <code>aparencia</code> · <code>tela</code> · <code>barra</code> · <code>launcher</code> · <code>janelas</code> · <code>widgets</code> · <code>notificacoes</code> · <code>terminal</code> · <code>captura</code> · <code>atalhos</code> · <code>sistema</code> · <code>sobre</code> · <code>ajuda</code>
"""),
    ("03 · ATALHOS", "Sumário de atalhos", grade("""
### Essenciais
| Tecla | O que faz |
|---|---|
| <code>Ctrl+Espaço</code> | Launcher |
| <code>Super</code> | Janelas da área atual |
| <code>Super+Espaço</code> | Visão geral de todas as áreas |
| <code>Super+I</code> | App Sidera |
| <code>Super+Shift+Enter</code> | Menu de terminal |
| <code>Super+,</code> | Configurações do Noctalia |
| <code>Super+A</code> | Central de controle |
| <code>Super+D</code> | Mostrar a área de trabalho |
| <code>Super+V</code> | Histórico da área de transferência |
| <code>Super+F1</code> · <code>Super+?</code> | Todos os atalhos |
| <code>Alt+Tab</code> | Janelas da área atual |
| <code>Alt+F4</code> | Fechar a janela |

### Sistema
| Tecla | O que faz |
|---|---|
| <code>Print</code> | Captura (foto ou vídeo) |
| <code>Super+Print</code> | Gravar a tela direto |
| <code>Super+L</code> | Bloquear |
| <code>Super+S</code> | Suspender |
| <code>Super+Alt+Espaço</code> | ABNT2 ⇄ US Internacional |
| Botão ⏻ da barra | Bloquear, reiniciar, desligar, sair |
""", """
### Janelas
| Tecla | O que faz |
|---|---|
| <code>Super</code> + arrastar | Mover a janela |
| <code>Super+↑</code> / <code>↓</code> | Maximizar / minimizar |
| <code>Super+←</code> / <code>→</code> | Metade esquerda / direita |
| <code>Super+Alt+</code>setas | Focar a janela naquela direção |
| <code>F11</code> | Tela cheia |
| Arrastar até a borda | Encaixar (metade, quarto, maximizar) |
| Canto superior esquerdo | Visão geral (200 ms) |

### Áreas de trabalho (7)
| Tecla | O que faz |
|---|---|
| <code>Super+1</code> … <code>7</code> | Ir para a área |
| <code>Super+Shift+1</code> … <code>7</code> | Levar a janela para a área |
| <code>Super+Ctrl+↑</code> / <code>↓</code> | Área anterior / próxima |
| Touchpad 3 dedos | Trocar de área (4 dedos: visão geral) |

### Apps e terminal
| Tecla | O que faz |
|---|---|
| <code>Super+E</code> | Arquivos |
| <code>Ctrl+Alt+T</code> · <code>Ctrl+Alt+F</code> | Kitty · Firefox |
| <code>Ctrl+L</code> (no Kitty) | Limpa e mostra o fastfetch |
| <code>←</code> <code>→</code> (no launcher) | Trocar de modo |
""") + """
<p class="nota">Trocar qualquer tecla: App → <b>Atalhos</b> (prévia de 15 s). Teclas Fn e o passo do volume e do brilho: App → Sistema → Teclas especiais.</p>
"""),
    ("04 · COMO MODIFICAR", "Como mudar as coisas", grade("""
### Um ajuste qualquer
1. <code>Super+I</code> e <code>Ctrl+F</code>: digite o nome (ex.: "sombra").
2. Mexa no controle: **vale na hora**.
3. Não gostou: **Desfazer** no aviso embaixo da janela.

### Escala da tela
1. App → Tela e escala → escolha 100, 125, 150% ou personalizado.
2. **Testar**, depois **Manter**. Sem resposta, volta em 15 s.

### Trocar um atalho
1. App → Atalhos → clique na tecla atual.
2. Aperte a combinação nova (conflito com o Sidera é recusado).
3. **Manter** em até 15 s.

### Papel de parede, bloqueio, banner
1. App → a seção → clique na imagem.
2. **Importar imagem…** traz uma foto de qualquer pasta; o original fica intacto.
""", """
### Barra
App → Barra: <code>↑</code> <code>↓</code> mudam a ordem, <code>←</code> <code>→</code> trocam de lado, <code>—</code> tira; **Adicionar item** traz de volta.

### Widgets na tela
1. App → Widgets → **Editar na tela**.
2. Arraste e aperte **Concluir e guardar**: a posição vale em qualquer resolução.

### Teclado novo
Conecte: uma notificação pergunta o layout (fechar = ABNT2). Mudar depois: App → Sistema → Teclados conhecidos.

### Pelo menu de terminal
<code>Super+Shift+Enter</code> → setas e Enter, <code>/</code> busca. Atalhos são digitados por extenso (<code>Super+?</code>): o terminal não recebe a tecla Super.

### Trocou de notebook
App → Sobre e diagnóstico → Perfis: salvar, exportar <code>.json</code> e importar. O perfil do modelo entra no login.
""")),
    ("05 · SOCORRO", "Se algo der errado", """
| Situação | O que fazer |
|---|---|
| Acabei de mudar algo | **Desfazer** no aviso embaixo da janela do app |
| Escala ou atalho deixou a tela ruim | Não confirme: volta sozinho em 15 s |
| O app ficou difícil de usar | <code>Super+Shift+Enter</code> abre o menu de terminal |
| Atualizei e algo do Sidera quebrou | Notificação do login → **Restaurar último funcionando**, ou App → Sobre e diagnóstico |
| Quero voltar o sistema inteiro | App → Sistema → Backup: snapper e Btrfs Assistant |
| A sessão não abre | <code>Ctrl+Alt+F3</code>, entrar e rodar <code>~/Projetos/sidera-dotfiles/instalar.sh --so-configs</code> |
| Microfone estourado na gravação | Baixe a entrada no painel de áudio da Central (~35%) |

### Onde fica cada coisa (para consulta)
| O quê | Onde |
|---|---|
| Repositório (configs, scripts, docs, marca) | <code>~/Projetos/sidera-dotfiles</code> |
| Guias de ajuda (os mesmos do app) | <code>~/Projetos/sidera-dotfiles/docs/</code> |
| Colinha de atalhos em texto | <code>~/Documentos/atalhos-sidera.txt</code> |
| Ajustes próprios do Sidera | <code>~/.config/sidera/</code> |
| Scripts e app | <code>~/.local/bin/</code> (<code>sidera</code>, <code>sidera-app</code>, <code>sidera_comum.py</code>) |
| Compositor Umbriel | <code>~/.config/umbriel/sidera.toml</code> |
| Noctalia (o que a janela de Configurações grava) | <code>~/.local/state/noctalia/settings.toml</code> |
| Papéis de parede | <code>~/Imagens/Wallpapers</code> |
| Capturas e gravações | <code>~/Imagens/Capturas</code> e <code>~/Vídeos/Gravações</code> (mudam em App → Captura) |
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
.grade {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; }}
.grade table {{ font-size: 8.8pt; }}
.grade td, .grade th {{ padding: 1.4mm 2.4mm; }}
.grade h3:first-child {{ margin-top: 0; }}
.nota {{ font-size: 9pt; color: #9fb0dc; border-left: 2px solid #4F8CFF; padding-left: 3mm; margin-top: 2mm; }}
.ferrs {{ display: grid; grid-template-columns: 1fr 1fr; gap: 3.2mm; margin-top: 4mm; }}
.ferr {{ display: flex; gap: 3.5mm; background: #121829; border: 1px solid #2A3550; border-radius: 9px; padding: 3.2mm 3.8mm; }}
.ferr:first-child {{ grid-column: 1 / 3; border-color: #4F8CFF; box-shadow: 0 0 0 3px rgba(79,140,255,.10); }}
.fi {{ flex: none; width: 9mm; height: 9mm; border-radius: 7px; background: rgba(79,140,255,.14); border: 1px solid rgba(79,140,255,.5);
  color: #8FB8FF; font-family: JBM; font-size: 13pt; display: flex; align-items: center; justify-content: center; }}
.fn {{ font-weight: 600; color: #DCE6FF; font-size: 11pt; }}
.fn span {{ font-family: JBM; font-size: 9pt; color: #8FB8FF; }}
.ft {{ font-size: 8.6pt; color: #8FB8FF; margin: .6mm 0 1mm; }}
.fd {{ font-size: 9pt; line-height: 1.42; }}
.fq {{ font-size: 8.4pt; color: #6C7CFF; margin-top: 1mm; font-family: JBM; letter-spacing: .02em; }}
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
    return (f'<div class="rodape"><span>Sidera · Guia rápido de consulta · um produto EduNasc</span>'
            f'<span>{n:02d} / {total:02d}</span></div>')


total = len(PAGINAS) + 2
partes = [f"""<section class="pagina capa">{estrelas(7)}<div class="centro">
<img class="logo" src="{(M / 'Sidera/Logo-completo/sidera-logo-completo-fundo-escuro.svg').as_uri()}">
<img class="mascote" src="{(R / 'imagens/mascote/vesper-acenando.png').as_uri()}">
<div class="eyebrow">GUIA RÁPIDO DE CONSULTA</div>
<h1>Ferramentas de<br>gerenciamento</h1>
<div class="sub">App Sidera, menu de terminal, Noctalia, Central de controle, launcher e Print: para que serve cada um, onde mudar cada coisa e todos os atalhos.</div>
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


saida = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else documentos() / "Sidera — Guia rápido de consulta.pdf"
with tempfile.TemporaryDirectory() as tmp:
    arq = Path(tmp) / "guia.html"
    arq.write_text(html)
    # a impressora "Print to File" do GTK tem o nome traduzido: imprime com o locale C
    amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")
    r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida)], env=amb)
sys.exit(r.returncode)
