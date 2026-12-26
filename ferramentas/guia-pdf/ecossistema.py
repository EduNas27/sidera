#!/usr/bin/env python3
"""Apresentação do ecossistema Sidera em PDF 16:9 (uma tela por página).

Uso: ferramentas/guia-pdf/ecossistema.py [saida.pdf]
Sem argumento, grava em "docs/Sidera — Apresentação do ecossistema.pdf" (vai para o GitHub).
Usa prints deste repositório e dos vizinhos sidera-musica e sidera-vesper (mesma pasta-mãe).
Os textos ficam em TELAS. Números e estado das peças: conferir nos READMEs antes de gerar de novo.
"""
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

AQUI = Path(__file__).resolve().parent
R = AQUI.parents[1]
P, M, W = R / "docs/prints", R / "assets/marca", R / "imagens/Wallpapers/Vesper"
VIZINHOS = Path(os.environ.get("VIZINHOS") or R.parent)      # onde ficam sidera-musica e sidera-vesper
CST = R / "constelacao/capturas"
MUS, VES = VIZINHOS / "sidera-musica", VIZINHOS / "sidera-vesper/docs/previas"
SIDERA = M / "Sidera/Logo-completo/sidera-logo-completo-fundo-escuro.svg"
EDUNASC = M / "EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg"


LEVES = tempfile.TemporaryDirectory()


def u(arq):
    """URI da imagem; foto e print entram em JPEG de até 1600 px, para o PDF caber no GitHub."""
    arq = Path(arq)
    if not arq.exists():
        sys.exit(f"falta a imagem {arq}")
    if arq.suffix not in (".png", ".webp", ".jpg"):
        return arq.as_uri()
    im = Image.open(arq)
    if im.mode in ("RGBA", "LA", "P") and im.convert("RGBA").getchannel("A").getextrema()[0] < 255:
        return arq.as_uri()                            # tem transparência
    im = im.convert("RGB")
    im.thumbnail((1600, 1600), Image.LANCZOS)
    leve = Path(LEVES.name) / f"{abs(hash(str(arq)))}.jpg"
    im.save(leve, quality=86, optimize=True)
    return leve.as_uri()


def img(arq, leg="", cls=""):
    cap = f"<figcaption>{leg}</figcaption>" if leg else ""
    return f'<figure class="{cls}"><img src="{u(arq)}">{cap}</figure>'


def lista(*itens):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in itens) + "</ul>"


def lado(texto, figura, cls=""):
    return f'<div class="lado {cls}"><div class="txt">{texto}</div><div class="fig">{figura}</div></div>'


def cartoes(itens, cls=""):
    return f'<div class="cartoes {cls}">' + "".join(
        f'<div class="cartao"><b>{t}</b><p>{d}</p></div>' for t, d in itens) + "</div>"


def numeros(*itens):
    return '<div class="numeros">' + "".join(f"<div><b>{n}</b><span>{t}</span></div>" for n, t in itens) + "</div>"


def camada(nome, *pecas):
    return f'<div class="camada"><b>{nome}</b><div>' + "".join(f"<span>{p}</span>" for p in pecas) + "</div></div>"


# (rótulo, título, corpo)
TELAS = [
    ("O QUE É", "Um desktop Linux completo, que se ajusta pela interface", lado(
        "<p class='lead'>O Sidera reúne barra, janelas, launcher, bloqueio, login e aplicativos num visual só. "
        "Você muda tudo por um app, sem abrir arquivos de configuração.</p>"
        + numeros(("395", "ajustes pela interface"), ("24", "seções no app"), ("50", "papéis de parede da Vésper"),
                  ("15 s", "para confirmar escala e atalhos, ou eles voltam")),
        img(P / "2026-12-25-vesper-vestido.webp", "Área de trabalho com a Vésper, a mascote"))),
    ("O ECOSSISTEMA", "Um desktop no centro, e peças que se encaixam nele", """<div class="mapa">
<div class="nucleo"><img src="%s"><b>Sidera</b><p>O ambiente: visual, janelas, atalhos, app de ajustes e instalador</p></div>
<div class="grupos">
<div><h3>Aplicativos</h3><p><b>Sidera Música</b> player no desktop e no terminal</p><p><b>Sidera Galeria</b> fotos, vídeos, áudio e editor</p><p><b>Constelação</b> monitor de sistema</p><p><b>Página inicial</b> nova aba do Firefox</p></div>
<div><h3>Vésper</h3><p><b>Mascote</b> boot, bloqueio e papéis que você monta</p><p><b>Companheira</b> conversa e roda só no computador</p><p><b>No terminal</b> animada ao lado do Fastfetch</p><p><b>Estúdio de Voz</b> cria e testa a voz dela</p></div>
<div><h3>Sistema</h3><p><b>Tela de boot</b> Órbita: ligar, atualizar, desligar</p><p><b>Pacotes RPM</b> no GitHub, com sessão no login</p><p><b>Sidera 45 Andrômeda</b> a ISO instalável</p></div>
</div></div>""" % u(M / "Sidera/Simbolo/sidera-simbolo-fundo-escuro.svg")),
    ("DESKTOP", "Barra em cápsulas, janelas livres e 7 áreas de trabalho", """<div class="tres desk">%s%s%s</div>%s""" % (
        img(R / "capturas/launcher.png", "Launcher: apps, arquivos e música"),
        img(R / "capturas/desktop.png", "Área de trabalho limpa"),
        img(P / "2026-12-19-G-tela-ajuda-de-atalhos.png", "Todos os atalhos, com busca"),
        cartoes([("Encaixe de janelas", "Metades, quartos e maximizar, arrastando ou pelo teclado."),
                 ("Captura de tela", "Foto ou vídeo da área, da janela ou da tela inteira, com áudio."),
                 ("Widgets", "Sistema, música, frase e GIF na área de trabalho."),
                 ("Leitor de digital", "No bloqueio, no login e nas janelas de administrador.")], "q4"))),
    ("APP SIDERA", "Um lugar só para mudar tudo", lado(
        lista("<b>Vale na hora:</b> cada mudança aparece enquanto você mexe.",
              "<b>Estilos prontos:</b> Sidera, Vidro, Macio, Foco e Leve.",
              "<b>Busca:</b> <code>Ctrl+F</code> acha qualquer opção ou atalho.",
              "<b>Ajuda offline:</b> cada opção explica o que faz.",
              "<b>Também no terminal:</b> o menu <code>sidera</code> tem as mesmas opções."),
        img(P / "2026-12-25-ajustes-estilos.png", "App Sidera, seção Aparência", "zoom"))),
    ("SEGURANÇA PARA MEXER", "Toda mudança tem volta",
        '<div class="passos">' + "".join(f'<div><i>{n}</i><b>{t}</b><p>{d}</p></div>' for n, t, d in (
            ("1", "Aplica", "A mudança vale na hora."),
            ("2", "Valida", "Se der erro, é desfeita sozinha."),
            ("3", "Registra", "Vira um commit no histórico local."),
            ("4", "Desfaz", "Um clique no aviso, ou a seta ↶ para o padrão."))) + "</div>"
        + cartoes([("Prévia de 15 segundos", "Escala e atalhos voltam sozinhos se você não confirmar."),
                   ("Último estado que funcionou", "Se uma atualização quebrar algo, o login oferece restaurar."),
                   ("Snapshots do sistema", "Com Btrfs e snapper, dá para voltar o sistema inteiro.")])),
    ("IDENTIDADE", "A Vésper dá um rosto ao Sidera", '<div class="quatro">' + "".join(
        img(a, t) for a, t in ((P / "2026-12-25-bloqueio-constelacao.webp", "Bloqueio Constelação"),
                               (P / "2026-12-25-vesper-natal.webp", "Natal"),
                               (P / "2026-12-25-vesper-cabelo-curto.webp", "Cabelo curto"),
                               (W / "roupa-06-nerd.jpg", "Biblioteca"))) + "</div>"
        + "<p class='nota'>São 50 papéis de parede, por roupa, cenário e data, em 2560×1440.</p>"),
    ("PAPÉIS DA VÉSPER", "Monte o papel de parede com ela, sem sair do app", '<div class="meio larga"><div>'
        + img(P / "2026-12-26-papeis-livre-app.webp", "Modo livre: texto, Vésper, constelação, lua e céu em camadas") + "</div><div>"
        + lista("<b>Seis modelos:</b> Luar, Natal, Lado B, Duas Vésper, Moldura e Minha imagem.",
                "<b>Do seu jeito:</b> roupa, cabelo longo ou curto, expressão e texto.",
                "<b>Onde quiser:</b> área de trabalho, bloqueio ou PNG.",
                "<b>Com movimento:</b> ela respira e pisca. É opcional e para quando uma janela cobre a tela.",
                "<b>Troca sozinha:</b> por data, roupa ou horário, se você ligar.") + "</div></div>"),
    ("CONSTELAÇÃO", "O seu notebook por dentro, com a marca de cada peça", '<div class="meio larga"><div>'
        + img(P / "2026-12-26-constelacao-visao-geral.webp", "Constelação 0.2.0 num ThinkPad L14 Gen 1") + "</div><div>"
        + "<p class='lead'>O monitor de sistema do Sidera. Abre com <code>Ctrl+Shift+Esc</code>.</p>"
        + lista("Marca e modelo de cada peça, lidos do próprio computador",
                "No ThinkPad L14 Gen 1, cada uma no lugar real; nos outros aparelhos, a posição é ilustrativa",
                "Clique numa peça e o gráfico dela aparece na tela do desenho",
                "Economia, Equilíbrio ou Desempenho num clique") + "</div></div>"),
    ("CONSTELAÇÃO", "Ele avisa quando algo passa do limite", '<div class="tres cst">'
        + img(CST / "janela-calor-simulado.webp", "A Vésper aponta o programa que esquenta (simulação)")
        + img(CST / "janela-hardware.webp", "Saúde da bateria e do SSD, com relatório")
        + img(CST / "terminal-visao-geral.webp", "As mesmas telas no terminal") + "</div>"
        + cartoes([("Programas", "Veja quanto cada um usa, pause ou encerre."),
                   ("Histórico", "Calor, memória e bateria por hora, dia e semana."),
                   ("Com a janela fechada", "Se você ligar, ele continua anotando e avisa de calor, memória cheia e bateria baixa.")])),
    ("SIDERA MÚSICA", "O player do desktop, só com os seus arquivos", lado(
        "<p class='lead'>Sem conta e sem internet: ele lê as suas pastas de música.</p>"
        + lista("Álbuns, artistas, gêneros, compositores e pastas",
                "Letras sincronizadas e playlists M3U",
                "Equalizador de 10 bandas e velocidade de 0,5× a 2×",
                "Capa e controles no painel de mídia do Noctalia",
                "RPM para Fedora e AppImage para outras distros"),
        img(MUS / "capturas/tocando-agora.png", "Tocando agora")
        + '<div class="dois">' + img(MUS / "capturas/biblioteca.png", "Biblioteca")
        + img(MUS / "capturas/estatisticas.png", "Estatísticas") + "</div>", "pilha")),
    ("SIDERA MÚSICA NO TERMINAL", "O mesmo player, inteiro no teclado", '<div class="quatro">' + "".join(
        img(MUS / f"assets/capturas/tui-{a}.png", t) for a, t in (
            ("layout-centralizado", "Centralizado, com fila e playlists"), ("layout-letra", "Letra sincronizada"),
            ("layout-palco", "Palco, com o visualizador"), ("equalizador", "Equalizador"))) + "</div>"
        + "<p class='nota'>Abre com o comando <code>sm</code>. São cinco layouts, e todas as teclas podem ser trocadas.</p>"),
    ("GALERIA E NAVEGADOR", "Fotos, vídeos e a nova aba no mesmo visual", '<div class="meio"><div>'
        + img(P / "2026-12-25-galeria-video.webp", "Editor da Sidera Galeria (vídeo de teste)")
        + "<h3>Sidera Galeria</h3><p>Fotos, GIFs, vídeos e áudios num rolo só, com álbuns e zoom. O editor corta, gira "
          "e ajusta luz e cor, e salva sempre uma cópia.</p></div><div>"
        + img(P / "2026-12-20-nova-aba-pagina.png", "Página inicial do Firefox")
        + "<h3>Página inicial do Firefox</h3><p>Saudação, relógio, busca, atalhos, tarefas e notas. As cores podem vir "
          "da imagem de fundo, e não precisa de extensão.</p></div></div>"),
    ("VÉSPER", "Uma companheira que vive no seu computador", lado(
        lista("<b>Conversa</b> por texto ou voz e lembra do que você conta.",
              "<b>Ajuda no computador:</b> volume, brilho, programas, lembretes e timers.",
              "<b>Espia</b> pela beirada da tela, e some quando você está ocupado.",
              "<b>É opcional:</b> o Sidera funciona igual sem ela."),
        img(VES / "capa.webp") + img(VES / "chibi.webp", "A versão chibi, em várias roupas e atividades"), "pilha")),
    ("VÉSPER", "Doze roupas, muitas expressões e o seu jeito", '<div class="meio">'
        + img(VES / "roupas.webp", "Guarda-roupa: fixa, uma por dia ou por horário")
        + img(VES / "expressoes.webp", "O rosto muda conforme o que ela diz") + "</div>"
        + "<p class='nota'>Carinho, humor e sinceridade têm controles separados. Nas datas especiais, ela se veste para a ocasião.</p>"),
    ("PRIVACIDADE", "A conversa com a Vésper fica com você", cartoes([
        ("IA local", "O modelo roda no computador, num contêiner sem rede."),
        ("Internet desligada", "Vem desligada. Se você ligar, sai só a pergunta ou a cidade."),
        ("Voz sem gravação", "O som da sua fala vira texto e é descartado."),
        ("Nada é executado", "O texto do modelo só é mostrado, nunca roda como comando."),
        ("Você decide", "Cada tipo de ação pode ser direto, com pergunta ou nunca."),
        ("Dados locais", "Conversas e lembranças ficam na sua pasta, só para o seu usuário. Não são cifradas.")], "t3")),
    ("VÉSPER ALÉM DA TELA", "No terminal e com voz própria", '<div class="meio"><div>'
        + img(P / "2026-12-26-vesper-fetch-azul.png", "", "arte")
        + "<h3>Vésper no terminal</h3><p>Aparece animada ao lado do Fastfetch, ao abrir o terminal e no "
          "<code>Ctrl+L</code>. Funciona em GIF ou em caracteres.</p></div><div>"
        + img(P / "2026-12-23-voz-falar.png", "", "arte")
        + "<h3>Estúdio de Voz</h3><p>Cria vozes a partir de uma descrição, compara e testa a fala. "
          "Também roda só no computador.</p></div></div>"),
    ("TELA DE BOOT", "Órbita: o Sidera começa antes do login", '<div class="tres boot">'
        + img(P / "2026-12-26-boot-ligar.webp", "Ao ligar")
        + img(P / "2026-12-26-boot-atualizar.webp", "Ao atualizar, com a porcentagem")
        + img(P / "2026-12-26-boot-desligar.webp", "Ao desligar") + "</div>"
        + "<p class='nota'>No Fedora, o instalador já aplica. Dá para voltar à tela anterior pelo app.</p>"),
    ("POR DENTRO", "Feito sobre projetos abertos", '<div class="camadas">'
        + camada("O que você usa", "App Sidera", "Menu de terminal", "Música", "Galeria", "Constelação", "Vésper")
        + camada("Ambiente", "Noctalia: barra e painéis", "rofi: launcher", "Kitty e zsh", "Luciole: arquivos")
        + camada("Janelas", "Umbriel: compositor Wayland")
        + camada("Entrada", "Órbita: boot", "Noctalia Greeter: login")
        + camada("Base", "Fedora 45", "Arch Linux") + "</div>"
        + "<p class='nota'>O app e o menu de terminal usam o mesmo código para aplicar, validar e registrar cada mudança.</p>"),
    ("INSTALAÇÃO", "Do Fedora limpo ao Sidera em 3 comandos",
        "<pre>sudo dnf install -y git gh &amp;&amp; gh auth login\ngh repo clone EduNas27/sidera ~/sidera\n~/sidera/instalar-sidera.sh</pre>"
        + cartoes([("Fedora", "O instalador completo cuida de drivers, programas, visual, Música e tela de boot."),
                   ("Arch Linux", "O <code>instalar.sh</code> usa o pacman e o AUR."),
                   ("Pacotes RPM", "Prontos para o Fedora 45, no Release 1.0.9 do GitHub. Instale e escolha Sidera no login."),
                   ("ISO", "Sidera 45 Andrômeda: experimentar sem instalar, ou instalar do zero. Ainda não publicada.")], "q4")
        + "<p class='nota'>O repositório do Sidera é privado: instalar e baixar os pacotes pede uma conta do GitHub com acesso.</p>"),
    ("ONDE ESTAMOS", "O que já funciona e o que vem a seguir", """<table>
<tr><th>Peça</th><th>Hoje</th><th>Falta</th></tr>
<tr><td>Sidera</td><td>Em uso no Fedora; pacotes 1.0.9 no GitHub; o instalador também atende o Arch</td><td>Assinar os pacotes e ter um repositório do <code>dnf</code></td></tr>
<tr><td>Constelação</td><td>0.2.0, em uso, com RPM no GitHub</td><td>A planta de outros aparelhos e o desenho de PC de mesa</td></tr>
<tr><td>Sidera Música</td><td>App 1.3.2 e terminal 1.2.0, com download no GitHub</td><td>Pacote para Arch</td></tr>
<tr><td>Sidera Galeria</td><td>1.1.0, em RPM e AppImage</td><td>Publicar os pacotes</td></tr>
<tr><td>Vésper</td><td>0.16.1, em uso</td><td>Perfis e rotinas, parte dos rostos por idade e a licença</td></tr>
<tr><td>Tela de boot</td><td>Em uso, com três cenas</td><td>—</td></tr>
<tr><td>ISO Sidera 45</td><td>Testada em máquina virtual; a receita já inclui o Constelação</td><td>Gerar de novo com as novidades, e publicar</td></tr>
</table>"""),
]

CSS = f"""
@font-face {{ font-family: Outfit; src: url('{u(M / "Fontes/Outfit/Outfit-Variable.ttf")}'); font-weight: 100 900; }}
@font-face {{ font-family: JBM; src: url('{u(M / "Fontes/JetBrains-Mono/JetBrainsMono-Variable.ttf")}'); font-weight: 100 800; }}
@page {{ size: 320mm 180mm; margin: 0; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: #0A0E1A; }}
body {{ font-family: Outfit; color: #C9D4F2; font-size: 15pt; line-height: 1.4; }}
.tela {{ width: 320mm; height: 179.6mm; padding: 13mm 18mm 15mm; position: relative; overflow: hidden; break-after: page;
  display: flex; flex-direction: column;
  background: radial-gradient(ellipse 70% 60% at 90% 0%, #16204a 0%, rgba(10,14,26,0) 70%), #0A0E1A; }}
.tela:last-child {{ break-after: auto; }}
.rotulo {{ font-family: JBM; font-size: 9.5pt; letter-spacing: .28em; color: #8FB8FF; }}
h1 {{ font-size: 31pt; font-weight: 650; color: #DCE6FF; margin: 1.5mm 0 7mm; line-height: 1.12; }}
h3 {{ font-size: 17pt; font-weight: 600; color: #8FB8FF; margin: 3mm 0 1mm; }}
p {{ margin: 0; }} b {{ color: #DCE6FF; font-weight: 600; }}
.corpo {{ flex: 1; min-height: 0; display: flex; flex-direction: column; justify-content: center; gap: 6mm; padding-bottom: 5mm; }}
.lead {{ font-size: 18pt; color: #DCE6FF; margin-bottom: 6mm; }}
code {{ font-family: JBM; font-size: .85em; color: #8FB8FF; background: #121829; border: 1px solid #2A3550; border-radius: 4px; padding: 0 1.2mm; }}
pre {{ font-family: JBM; font-size: 14pt; line-height: 1.6; color: #8FB8FF; background: #121829; border: 1px solid #2A3550; border-radius: 10px; margin: 0; padding: 5mm 7mm; }}
ul {{ margin: 0; padding-left: 6mm; }} li {{ margin-bottom: 3mm; }} li::marker {{ color: #4F8CFF; }}
figure {{ margin: 0; }} figure img {{ width: 100%; display: block; border-radius: 9px; border: 1px solid #2A3550; }}
figcaption {{ font-size: 11.5pt; color: #9fb0dc; margin-top: 1.5mm; }}
.lado {{ display: grid; grid-template-columns: 104mm 1fr; gap: 12mm; align-items: center; }}
.pilha .fig {{ width: 146mm; justify-self: end; display: flex; flex-direction: column; gap: 3mm; }}
.lado.pilha {{ grid-template-columns: 124mm 1fr; }}
.dois, .meio {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; }}
.meio {{ gap: 12mm; align-items: center; }}
.larga {{ grid-template-columns: 158mm 1fr; gap: 10mm; }}
.cst figure img {{ height: 58mm; object-fit: cover; object-position: top; }}
.dois figure img {{ height: 31mm; object-fit: cover; object-position: top; }}
.pilha .fig > figure:first-child img {{ max-height: 72mm; object-fit: cover; }}
.tres {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 6mm; }}
.quatro {{ display: grid; grid-template-columns: repeat(2, 84mm); gap: 3mm 12mm; justify-content: center; }}
.corpo:has(.quatro) {{ gap: 3mm; }} .quatro + .nota {{ text-align: center; }}
.desk figure img {{ height: 64mm; object-fit: cover; }}
.boot figure img {{ height: 92mm; object-fit: cover; }}
.zoom img {{ height: 108mm; object-fit: cover; object-position: 38% 50%; }}
.quatro figure img {{ height: 46mm; object-fit: cover; }}
.arte img {{ height: 78mm; object-fit: contain; background: #0c1122; }}
.numeros {{ display: grid; grid-template-columns: 1fr 1fr; gap: 5mm 7mm; }}
.numeros b {{ display: block; font-size: 30pt; color: #8FB8FF; line-height: 1.1; }} .numeros span {{ font-size: 13pt; }}
.cartoes {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5mm; }} .cartoes.q4 {{ grid-template-columns: repeat(4, 1fr); }}
.cartao {{ background: #121829; border: 1px solid #2A3550; border-radius: 10px; padding: 4.5mm 5mm; }}
.cartao b {{ font-size: 16pt; }} .cartao p {{ font-size: 13pt; margin-top: 1mm; }} .t3 .cartao {{ min-height: 40mm; }}
.passos {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 5mm; }}
.passos div {{ border-top: 2px solid #4F8CFF; padding-top: 4mm; }}
.passos i {{ font-style: normal; font-family: JBM; color: #8FB8FF; margin-right: 3mm; }} .passos b {{ font-size: 20pt; }}
.nota {{ font-size: 14pt; color: #9fb0dc; }}
.mapa {{ display: grid; grid-template-columns: 74mm 1fr; gap: 10mm; align-items: stretch; }}
.nucleo {{ border: 1.5px solid #4F8CFF; border-radius: 14px; background: #14204a; padding: 8mm 7mm; text-align: center; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 3mm; }}
.nucleo img {{ width: 30mm; }} .nucleo b {{ font-size: 26pt; }}
.grupos {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5mm; }}
.grupos > div {{ background: #121829; border: 1px solid #2A3550; border-radius: 12px; padding: 4mm 5mm 5mm; }}
.grupos p {{ font-size: 13pt; margin-top: 3.5mm; }} .grupos p b {{ display: block; font-size: 15pt; }}
.camadas {{ display: flex; flex-direction: column; gap: 3mm; }}
.camada {{ display: grid; grid-template-columns: 52mm 1fr; align-items: center; background: #121829; border: 1px solid #2A3550; border-radius: 10px; padding: 3.2mm 6mm; }}
.camada > div {{ display: flex; gap: 3mm; }} .camada span {{ font-size: 13.5pt; background: #1b2750; border-radius: 6px; padding: 1.2mm 3.5mm; color: #DCE6FF; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13.5pt; }}
th {{ text-align: left; color: #8FB8FF; font-weight: 600; }} th, td {{ padding: 2.6mm 4mm; border-bottom: 1px solid #2A3550; vertical-align: top; }}
td:first-child {{ color: #DCE6FF; font-weight: 600; white-space: nowrap; }}
.rodape {{ position: absolute; left: 18mm; right: 18mm; bottom: 6mm; display: flex; justify-content: space-between; font-size: 10pt; color: #7886b3; }}
.capa {{ justify-content: center; }} .capa {{ background: #000; }} .capa .fundo {{ position: absolute; left: 76mm; top: 0; height: 100%; }}
.capa::after {{ content: ""; position: absolute; left: 75mm; top: 0; width: 70mm; height: 100%; background: linear-gradient(90deg, #000 4%, rgba(0,0,0,0)); }}
.capa .sobre {{ position: relative; z-index: 1; width: 142mm; }} .capa .logo {{ width: 104mm; }}
.capa h1 {{ font-size: 36pt; margin: 11mm 0 4mm; }} .capa .edu {{ width: 44mm; margin-top: 15mm; }}
.fim {{ align-items: center; text-align: center; justify-content: center; }} .fim .logo {{ width: 98mm; }}
.fim .cit {{ font-size: 21pt; color: #DCE6FF; max-width: 205mm; margin: 13mm 0 3mm; }} .fim .edu {{ width: 48mm; margin-top: 14mm; }}
.estrelas {{ position: absolute; inset: 0; width: 100%; height: 100%; opacity: .55; }}
"""


def estrelas(semente):
    rnd = random.Random(semente)
    return '<svg class="estrelas" viewBox="0 0 320 180">' + "".join(
        f'<circle cx="{rnd.uniform(0, 320):.1f}" cy="{rnd.uniform(0, 180):.1f}" r="{rnd.choice([.2, .3, .45])}" '
        f'fill="#DCE6FF" opacity="{rnd.uniform(.25, .9):.2f}"/>' for _ in range(130)) + "</svg>"


total = len(TELAS) + 2
partes = [f"""<section class="tela capa"><img class="fundo" src="{u(W / 'azul-16-estrela-nas-maos.jpg')}"><div class="sobre">
<img class="logo" src="{u(SIDERA)}"><h1>Um céu inteiro para deixar do seu jeito</h1>
<p class="lead">Apresentação do ecossistema<br>Dezembro de 2026</p><img class="edu" src="{u(EDUNASC)}"></div></section>"""]
for n, (rot, tit, corpo) in enumerate(TELAS, 2):
    partes.append(f'<section class="tela"><div class="rotulo">{rot}</div><h1>{tit}</h1><div class="corpo">{corpo}</div>'
                  f'<div class="rodape"><span>Sidera · um produto EduNasc</span><span>{n} / {total}</span></div></section>')
partes.append(f"""<section class="tela fim">{estrelas(11)}<img class="logo" src="{u(SIDERA)}">
<p class="cit">“Solidão entre as estrelas. Dentro de mim mesmo me perdi e, dentro de mim mesmo, hei de me encontrar.”</p>
<p class="nota">EduNasc</p><img class="edu" src="{u(EDUNASC)}"></section>""")
html = f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Sidera — Apresentação do ecossistema</title><style>{CSS}</style></head><body>{"".join(partes)}</body></html>'


saida = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "docs/Sidera — Apresentação do ecossistema.pdf"
with tempfile.TemporaryDirectory() as tmp:
    arq = Path(tmp) / "apresentacao.html"
    arq.write_text(html)
    amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")   # "Print to File" tem o nome traduzido
    r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida), "320x180"], env=amb)
if r.returncode == 0 and shutil.which("gs"):              # a impressão grava as imagens sem compressão: 25 MB viram uns 3. Só 1.7 + RGB: outras opções quebram o degradê ou o perfil de cor
    menor = saida.with_suffix(".menor.pdf")
    g = subprocess.run(["gs", "-q", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite", "-dCompatibilityLevel=1.7", "-sColorConversionStrategy=RGB", "-dPDFSETTINGS=/printer",
                        "-dColorImageResolution=200", "-dDownsampleColorImages=true", f"-sOutputFile={menor}", str(saida)])
    if g.returncode == 0 and menor.stat().st_size < saida.stat().st_size:
        menor.replace(saida)
    menor.unlink(missing_ok=True)
sys.exit(r.returncode)
