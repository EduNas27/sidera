#!/usr/bin/env python3
"""Manual técnico e guia rápido do Sidera em PDF (padrão corporativo: controle do documento,
sumário, guia rápido de operação e referência técnica completa).

Uso: ferramentas/guia-pdf/manual.py [saida.pdf]
Não rode junto com o ecossistema.py: os dois usam a mesma janela de impressão e um sai velho.
Sem argumento, grava em "<repositório>/docs/Sidera — Manual técnico e guia rápido.pdf" (a cópia
publicada no GitHub). Precisa de python3-markdown-it-py e do WebKitGTK 6, como o consulta.py.
Cada página tem altura fixa: depois de mudar um texto, confira que nada invade o rodapé
(pdftoppm -r 50 … e olhar as páginas).
"""
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt

AQUI = Path(__file__).resolve().parent
R = AQUI.parents[1]
M = R / "assets/marca"
CAP = R / "capturas"

VERSAO = "2.9"
DATA = "01/01/2027"
CODIGO = "SID-MAN-001"
PLATAFORMA = "Fedora 45 · Noctalia 5.8 · Umbriel 1.1"


def _commit():
    try:
        return subprocess.run(["git", "-C", str(R), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True).stdout.strip() or "—"
    except OSError:
        return "—"


COMMIT = _commit()
md = MarkdownIt("commonmark").enable("table")


def k(t):
    return f"<code>{t}</code>"


def img(arq, legenda, altura=None):
    st = f' style="max-height:{altura}mm"' if altura else ""
    return f'<figure><img src="{Path(arq).as_uri()}"{st}><figcaption>{legenda}</figcaption></figure>'


def grade(*cols, classe="grade"):
    return f'\n\n<div class="{classe}">' + "".join(f"<div>\n\n{c}\n\n</div>" for c in cols) + "</div>\n\n"


def caixa(tipo, titulo, texto):
    return f'\n\n<div class="caixa {tipo}"><b>{titulo}</b> {texto}</div>\n\n'


def kpi(numero, rotulo):
    return f'<div class="kpi"><div class="kn">{numero}</div><div class="kr">{rotulo}</div></div>'


def ferr(icone, nome, tecla, faz):
    return (f'<div class="ferr"><div class="fi">{icone}</div><div><div class="fn">{nome}</div>'
            f'<div class="ft">{tecla}</div><div class="fd">{faz}</div></div></div>')


# ---------------------------------------------------------------- conteúdo
FERR = "".join([
    ferr("✦", "App Sidera", "Super+I · clique direito no ⚙ da barra",
         "Todos os ajustes, em 24 seções. <code>Ctrl+F</code> busca qualquer opção; o ⓘ abre a Ajuda no ponto certo."),
    ferr("▤", "Menu de terminal", "Super+Shift+Enter · comando sidera",
         "As mesmas opções do app pelo teclado (Textual). <code>/</code> busca, <code>Esc</code> volta. Plano B se a tela ficar ruim."),
    ferr("⚙", "Botão ⚙ da barra", "clique esquerdo",
         "Ações rápidas: papel de parede, paleta, escala com prévia, editar widgets, ajuda."),
    ferr("◐", "Configurações do Noctalia", "Super+,",
         "Detalhes de cada item da barra, resto das notificações e da Central."),
    ferr("◎", "Central de controle", "Super+A",
         "Mídia, áudio, Wi-Fi, Bluetooth, brilho (aba Monitor) e notificações."),
    ferr("?", "Ajuda de atalhos", "Super+F1 · Super+?",
         "Todos os atalhos ativos, com busca, lidos na hora da configuração."),
    ferr("⌕", "Launcher", "Ctrl+Espaço",
         "Apps, Arquivos, Área de transferência e Música; <code>←</code> <code>→</code> trocam o modo."),
    ferr("◰", "Captura", "Print · Super+Print",
         "Área, tela ou janela; foto ou vídeo com áudio. Gravando: Print de novo para."),
])

# (id no sumário, rótulo, título, corpo); id None = não entra no sumário
SECOES = []


def secao(sid, rotulo, titulo, corpo, parte=None):
    SECOES.append({"id": sid, "rotulo": rotulo, "titulo": titulo, "corpo": corpo, "parte": parte})


secao("1", "1 · RESUMO EXECUTIVO", "Resumo executivo", f"""
O **Sidera** é um ambiente de desktop completo para Linux, entregue como código: tema visual
azul-noite, configurações do shell **Noctalia** e do compositor Wayland **Umbriel**, um aplicativo
próprio de administração (GTK4/libadwaita) com equivalente em terminal (Textual), ferramentas de
captura, widgets, um monitor de sistema (**Constelação**) e um instalador que detecta distribuição e hardware.

<div class="kpis">{kpi("395", "ajustes declarados<br>em 41 grupos")}{kpi("24", "seções no app,<br>espelhadas na TUI")}{kpi("15 s", "prévia com volta<br>automática")}{kpi("1 commit", "por alteração<br>feita pela interface")}</div>

### Princípios de projeto
| Princípio | Como é garantido |
|---|---|
| **Tudo pela interface** | Toda configuração tem controle no app **e** no menu de terminal, ou está nas Configurações do Noctalia. Nada depende de editar arquivo. |
| **Mudança segura** | Cada ajuste é aplicado, validado pelo próprio compositor/shell e desfeito automaticamente se falhar. Escala e atalhos entram como prévia de 15 s. |
| **Rastreabilidade** | Cada ajuste gera um commit em português no clone do repositório: auditoria e reversão por `git revert`. |
| **Recuperação em camadas** | Desfazer imediato → "último funcionando" no login → backups do instalador → snapshots Btrfs (snapper). |
| **Privacidade** | Nada pessoal no repositório: caminhos viram marcadores, escala por tela fica fora, varredura com gitleaks antes de publicar. |
| **Portabilidade** | Sem nada fixo de um notebook: tela interna, escala, bateria, leitor de digital e teclado detectados na hora; perfis por modelo (DMI). |

### Escopo deste documento
A **Parte I** é o guia rápido de operação, para quem usa o desktop no dia a dia. A **Parte II** é a
referência técnica: arquitetura, componentes, implantação, gestão de configuração, segurança,
continuidade e limitações conhecidas, para quem instala, mantém ou audita o ambiente.
""")

secao("2", "PARTE I · 2 · FERRAMENTAS", "Ferramentas de gerenciamento", f"""
Toda alteração entra por uma destas portas, sem abrir arquivo. O que muda vale na hora e tem
**Desfazer**; o que pode deixar a tela inutilizável (escala, atalhos) volta sozinho em 15 s sem confirmação.

<div class="ferrs">{FERR}</div>

### Quero mudar… → onde
| Quero mudar… | App Sidera (Super+I) | Menu de terminal |
|---|---|---|
| Papel de parede, bloqueio, banner | Papel de parede · Bloqueio · Banner | idem |
| Paleta de cores, estilo das áreas | Aparência | Aparência |
| Escala da tela, tamanho da interface | Tela e escala | Tela |
| Barra: altura, posição, itens e ordem | Barra e dock | Barra |
| Bordas, sombra, vidro, encaixe | Janelas | Janelas |
| Widgets (Sistema, Música, Frase, GIF) | Widgets | Widgets |
| Notificações e Central de controle | Notificações e Central | Notificações |
| Kitty, Vésper ou fastfetch, prompt | Terminal e shell | Shell |
| Qualquer atalho de teclado | Atalhos | Atalhos |
| Página inicial do Firefox (nova aba) | Navegador (+ ⚙ da página) | Navegador |
| Teclado, idioma, bateria, backup, Constelação | Sistema | Teclado · Sistema |
| Captura: pasta, formato; áudio e qualidade do vídeo | Captura | Captura: foto / vídeo |
| Leitor de digital: dedos e onde vale | Digital | Digital |
| Versões, validar, perfis por notebook, restaurar | Sobre e diagnóstico | Sobre |
""", parte="I")

secao("3", "PARTE I · 3 · ATALHOS", "Atalhos de teclado", grade(f"""
### Essenciais
| Tecla | Ação |
|---|---|
| {k("Ctrl+Espaço")} | Launcher |
| {k("Super")} | Janelas da área atual |
| {k("Super+Espaço")} | Visão geral de todas as áreas |
| {k("Super+I")} | App Sidera |
| {k("Super+Shift+Enter")} | Menu de terminal |
| {k("Super+,")} | Configurações do Noctalia |
| {k("Super+A")} | Central de controle |
| {k("Super+D")} | Mostrar a área de trabalho |
| {k("Super+V")} | Histórico da área de transferência |
| {k("Super+F1")} · {k("Super+?")} | Todos os atalhos, com busca |
| {k("Alt+Tab")} | Janelas da área atual |
| {k("Alt+F4")} | Fechar a janela |

### Sistema
| Tecla | Ação |
|---|---|
| {k("Print")} | Captura (foto ou vídeo) |
| {k("Super+Print")} | Gravar a tela direto |
| {k("Super+L")} · {k("Super+S")} | Bloquear · suspender |
| {k("Super+Alt+Espaço")} | ABNT2 ⇄ US Internacional |
| {k("Ctrl+Shift+Esc")} | Constelação, o monitor de sistema |
| {k("Scroll Lock")} | Luz do teclado |
""", f"""
### Janelas
| Tecla | Ação |
|---|---|
| {k("Super")} + arrastar | Mover a janela |
| {k("Super+↑")} / {k("↓")} | Maximizar / minimizar |
| {k("Super+←")} / {k("→")} | Metade esquerda / direita |
| {k("Super+Alt+")}setas | Focar na direção |
| {k("F11")} | Tela cheia |
| Arrastar até a borda | Encaixar (metade, quarto) |
| Canto superior esquerdo | Visão geral (200 ms) |

### Áreas de trabalho (7)
| Tecla | Ação |
|---|---|
| {k("Super+1")} … {k("7")} | Ir para a área |
| {k("Super+Shift+1")} … {k("7")} | Levar a janela |
| {k("Super+Ctrl+↑")} / {k("↓")} | Área anterior / próxima |
| Touchpad, 3 dedos | Trocar de área |

### Apps e terminal
| Tecla | Ação |
|---|---|
| {k("Super+E")} | Arquivos (Luciole) |
| {k("Ctrl+Alt+T")} | Terminal (Kitty) |
| {k("Ctrl+L")} no Kitty | Limpa e mostra o fastfetch (ou a Vésper) |
| {k("sm")} no terminal | Sidera Música TUI ({k("?")} = teclas) |
| {k("Ctrl+Alt+A")} | AyuGram (reservado) |
""") + caixa("info", "Trocar qualquer tecla:", "App → Atalhos → clique na tecla → nova combinação → Manter (prévia de 15 s; conflito com o Sidera é recusado). Teclas Fn e passo de volume/brilho: App → Sistema → Teclas especiais."),
    parte="I")

secao("4", "PARTE I · 4 · OPERAÇÃO", "Tarefas comuns e socorro", grade("""
### Procedimentos
1. **Qualquer ajuste:** `Super+I` → `Ctrl+F` → digite o nome ("sombra") → mexa: vale na hora. Não gostou: **Desfazer** no aviso.
2. **Escala:** App → Tela e escala → escolha → **Testar** → **Manter**. Sem resposta, volta em 15 s.
3. **Atalho:** App → Atalhos → clique na tecla → aperte a nova → **Manter**.
4. **Imagens:** App → Papel de parede / Tela de bloqueio / Banner → clique; **Importar imagem…** recorta numa cópia (o original fica intacto).
5. **Barra:** App → Barra e dock: ↑ ↓ ordem, ← → lado, — tira; **Adicionar item** traz de volta.
6. **Widgets:** App → Widgets → **Editar na tela** → arraste → **Concluir e guardar** (posição em fração da tela).
7. **Digital:** App → Digital → clique num dedo e encoste até o anel fechar. No sudo e no login, Enter vazio usa o dedo.
8. **Teclado externo:** ao conectar, uma notificação pergunta o layout (fechar = ABNT2).
9. **Trocar de notebook:** App → Sobre e diagnóstico → Perfis (salvar, exportar `.json`, importar). O perfil do modelo entra no login.
""", """
### Socorro
| Situação | Ação |
|---|---|
| Acabei de mudar algo | **Desfazer** no aviso do app |
| Escala ou atalho deixou a tela ruim | Não confirme: volta em 15 s |
| O app ficou difícil de usar | `Super+Shift+Enter` (menu de terminal) |
| Atualizei e o Sidera quebrou | Notificação do login → **Restaurar último funcionando** |
| Voltar o sistema inteiro | App → Sistema → Backup (snapper, Btrfs Assistant) |
| A sessão não abre | `Ctrl+Alt+F3`, entrar e rodar `instalar.sh --so-configs` na pasta do repositório |
| Microfone estourado na gravação | Baixe a entrada na Central (~35%) |
| Notebook quente ou lento | `Ctrl+Shift+Esc` → Programas |
| Esqueci uma tecla | `Super+F1` |
""") + caixa("aviso", "Antes de mudanças grandes", "(atualização de sistema, driver, PAM): App → Sistema → Backup → <b>Criar ponto</b>. No Fedora, cada <code>dnf</code> já cria um ponto antes e depois."),
    parte="I")

secao("4.1", "PARTE I · 4.1 · PAPÉIS DA VÉSPER", "Papéis da Vésper", """
Em **App → Papéis da Vésper** você monta o papel de parede com a mascote, na resolução da sua tela. Funciona sem internet e
sem a companheira instalada; só precisa dos desenhos dela (pacote `sidera-arte-vesper`). O menu de terminal tem a mesma seção.
""" + img(R / "docs/prints/2026-12-26-papeis-livre-app.webp", "Modo livre: cada elemento é uma camada", 64) + """

| Aba | O que faz |
|---|---|
| **Modelos** | Luar, Natal, Lado B, Duas Vésper, Moldura e Minha imagem. Troque roupa, cabelo, expressão e texto; **Voltar ao modelo original** desfaz |
| **Livre** | Camadas de Vésper, texto, marca, lua, constelação, brilho, moldura, céu e imagens suas. O tracejado mostra o que a barra e os widgets cobrem |
| **Meus** | O que você guardou: abrir, renomear, duplicar, apagar, usar ou salvar em PNG |
| **Movimento** | Animação e troca automática. As duas vêm desligadas |

### Usar e voltar
- **Área de trabalho:** em todos os monitores ou em um só. **Voltar área de trabalho** devolve o papel anterior.
- **Bloqueio:** muda só o fundo; relógio, senha e estilo continuam. **Voltar bloqueio** devolve o de antes.
- **Animação:** Leve (estrelas piscando) ou Completa (ela também respira e pisca). Para com janela cobrindo a tela, tela cheia ou bloqueada e, se você deixar assim, na bateria.
- **Troca automática:** por data, junto com a roupa da Vésper ou por horário, nesta ordem de força. Trocou à mão, o seu papel fica até a próxima mudança.

### Teclas do modo livre
| Tecla | Ação |
|---|---|
| Setas · `Shift` + setas | Mover 1 · 10 pixels |
| `Ctrl+Z` · `Ctrl+Shift+Z` | Desfazer · refazer |
| `Ctrl+D` · `Delete` | Duplicar · apagar a camada |
""", parte="I")

secao("4.2", "PARTE I · 4.2 · CONSTELAÇÃO", "Constelação, o monitor de sistema", """
Abre com `Ctrl+Shift+Esc`, pelo launcher ou em **App → Sistema → Constelação**. No terminal: `constelacao terminal`.
""" + img(R / "docs/prints/2026-12-26-constelacao-visao-geral.webp", "Visão geral num ThinkPad L14 Gen 1", 72) + """

| Tela | O que mostra |
|---|---|
| **Visão geral** | O notebook por dentro, com a marca e o modelo de cada peça. Clique numa delas para ver o gráfico |
| **Programas** | O que cada um usa, com pausar, continuar e encerrar. O que derruba a sessão é protegido |
| **Histórico** | Última hora, dia, semana e mês, com os avisos marcados. Guarda 35 dias |
| **Hardware** | Peças, saúde da bateria e do SSD, e relatório em texto |

### Bom saber
- **Posição das peças:** é a real no ThinkPad L14 Gen 1. Nos outros aparelhos, a marca e o modelo são os seus, mas a posição é ilustrativa.
- **Registrar com a janela fechada:** vem desligado. Ligado, guarda o histórico e avisa de calor, memória cheia e bateria baixa.
- **Privacidade:** roda sem root e sem internet. O que o aparelho não informa aparece como "—".
- **Logos:** são os que você escolheu em Sobre o sistema → Logos…; sem eles, aparece o nome da marca.

### Teclas e comandos
| Tecla ou comando | Ação |
|---|---|
| `a` `s` `d` `f` | Trocar de tela |
| `j` `k` · `n` | Escolher · procurar |
| `z` · `v` | Pausar · encerrar o programa |
| `x` · `h` · `c` | Perfil de energia · ajuda · sair |
| `constelacao relatorio` | Só o texto do hardware |
| `constelacao registro ligar` · `desligar` | Registro com a janela fechada |
""", parte="I")

DIAGRAMA = """
<div class="camadas">
  <div class="cam usuario"><b>Usuário</b><span>teclado · mouse · touchpad · leitor de digital</span></div>
  <div class="cam telas"><div class="cx"><b>sidera-app</b><span>GTK4 + libadwaita</span></div>
       <div class="cx"><b>sidera</b><span>TUI · Textual</span></div>
       <div class="cx"><b>scripts</b><span>captura · launcher · widgets · ajuda · rápido</span></div></div>
  <div class="cam logica"><b>sidera_comum.py</b><span>toda a lógica: AJUSTES · aplicar · validar · desfazer · prévia · commit · perfis · diagnóstico</span></div>
  <div class="cam base"><div class="cx"><b>Umbriel 1.1</b><span>compositor Wayland: janelas, áreas, atalhos, efeitos</span></div>
       <div class="cx"><b>Noctalia 5.8</b><span>shell: barra, Central, notificações, widgets, bloqueio</span></div>
       <div class="cx"><b>rofi · Kitty · zsh</b><span>launcher, terminal, prompt</span></div></div>
  <div class="cam so"><b>Sistema</b><span>systemd-logind · PipeWire · fprintd/PAM · greetd · udev/hwdb · Btrfs/snapper · git</span></div>
</div>

"""

secao("5", "PARTE II · 5 · ARQUITETURA", "Arquitetura da solução", DIAGRAMA + """
| Camada | Responsabilidade | Interface usada pelo Sidera |
|---|---|---|
| **Umbriel** | Composição Wayland, janelas, áreas de trabalho, atalhos, animações, canto quente | `sidera.toml` incluído no `config.toml`; `umbriel config validate/set`; `umbriel subscribe` (eventos) |
| **Noctalia** | Barra, Central, notificações, OSD, widgets, bloqueio, paletas | `noctalia msg config-set` (camada da interface, vence os arquivos); `noctalia config validate` |
| **sidera_comum.py** | Única fonte de lógica (≈7 100 linhas); app e TUI só desenham | Funções `sc.*`; ajustes declarativos em `sc.AJUSTES` + `sc.EXPLICA` |
| **sidera-app / sidera** | Telas: 24 seções, busca global, Ajuda offline (lê `docs/*.md`) | Chamam `sc.aplicar_ajustes(grupo, {item: valor})` |
| **Ajudante root** | Operações privilegiadas fechadas (PAM, contas, greetd) | `pkexec` → `/usr/local/libexec/sidera-digital-root`, ação polkit `org.sidera.digital` |
| **Repositório git** | Fonte do código e histórico das configurações | `~/.local/bin/*` são links para `bin/`; commit automático por ação |

**Modelo declarativo.** Um ajuste simples é uma entrada em `sc.AJUSTES` (tipo, faixa ou lista fechada
de valores, origem: `umbriel`, `noctalia`, `kitty`, `rasi`, `conf`, `caps`, `acao`…) com explicação em
`sc.EXPLICA`. O app e a TUI montam os controles, a busca e a Ajuda a partir dessa declaração.
""", parte="II")

secao("6", "PARTE II · 6 · COMPONENTES", "Inventário de componentes", """
| Componente | Tipo | Função | Origem |
|---|---|---|---|
| Umbriel 1.1 | Compositor | Sessão Wayland, janelas, efeitos | Terra (Fedora) · extra (Arch) |
| Noctalia 5.8 | Shell | Barra, Central, widgets, bloqueio | Terra · extra |
| Noctalia Greeter + greetd | Login | Tela de login com o tema (opcional) | Terra · extra |
| Luciole | Arquivos | Gerenciador de arquivos, miniaturas | Terra · extra |
| rofi | Launcher | Launcher, ajuda de atalhos, menu rápido | Repositório oficial |
| Kitty · zsh · starship · fastfetch | Terminal | Terminal e prompt | Repositório oficial |
| gpu-screen-recorder | Gravação | Vídeo H.264 pela GPU (VA-API) | Terra / RPM Fusion (driver) |
| grim · wl-clipboard · cliphist | Captura | Captura e área de transferência | Repositório oficial |
| gtk4-layer-shell · PyGObject · Textual | Bibliotecas | App, captura, TUI | Repositório oficial |
| Firefox (autoconfig) | Navegador | Página inicial do Sidera na nova aba e janela nova | Repositório oficial |
| fprintd · fprintd-pam | Biometria | Leitor de digital (se presente) | Repositório oficial |
| snapper · Btrfs Assistant | Backup | Snapshots (só com raiz Btrfs) | Repositório oficial |
| Constelação 0.3.0 | Monitor | Processador, memória, calor, bateria, disco e programas | Repositório do Sidera (RPM próprio) |
| Outfit · JetBrains Mono · Symbola | Fontes | Interface, código, símbolos | Instalador / AUR |

### Artefatos do repositório
| Artefato | Linhas | Papel |
|---|---|---|
| `bin/sidera_comum.py` | ≈7 100 | Lógica comum |
| `bin/sidera-app` | ≈4 500 | App GTK4 |
| `bin/sidera` | ≈2 500 | Menu de terminal |
| `bin/sidera-captura` | ≈780 | Captura e gravação |
| `instalar.sh` · `sincronizar.sh` | ≈810 · ≈90 | Implantação e sincronização |
| `bin/sidera_papeis*.py` | ≈2 300 | Papéis da Vésper: montar, modo livre, movimento e troca |
| `constelacao/` | — | Monitor de sistema, com versão própria |
| `sistema/sidera-digital-root` | ≈340 | Ajudante root (PAM, contas, greetd) |
| `sistema/*` (udev, hwdb, polkit, snapper, greeter) | — | Integração com o sistema |
| `docs/*.md` | — | Guias, lidos também pela Ajuda do app e da TUI |
| `assets/marca/` | — | Logos, ícones, manual de marca, fontes (OFL) |
""", parte="II")

secao("7", "PARTE II · 7 · ARQUIVOS", "Mapa de arquivos", """
| O quê | No sistema | No repositório |
|---|---|---|
| Umbriel | `~/.config/umbriel/config.toml` → `sidera.toml` | `config/umbriel/` |
| Noctalia (base) | `~/.config/noctalia/*.toml` (ordem alfabética) | `config/noctalia/` |
| Noctalia (interface — **vence a base**) | `~/.local/state/noctalia/settings.toml` | `estado/` |
| Launcher | `~/.config/rofi/sidera.rasi` | `config/rofi/` |
| Kitty, zsh, starship, fastfetch | `~/.config/kitty/`, `~/.zshrc`, `~/.config/starship.toml`… | `config/` |
| Lógica, app, TUI, scripts | `~/.local/bin/` (links) | `bin/` (fonte) |
| Preferências locais | `~/.config/sidera/` (captura, widgets, shell, perfis…) | fora do repositório |
| Instalação | `~/.config/sidera/instalacao.conf` (REPO, SAIDA, IMAGENS, DOCUMENTOS) | — |
| Prévias pendentes | `~/.cache/sidera/previa-<tipo>.json` | — |
| Último estado bom | `~/.config/sidera/ultimo-funcionando` | — |
| Digital (o que foi ligado) | `~/.config/sidera/digital.conf` | — |
| PAM (linhas do Sidera) | `/etc/pam.d/{greetd,sudo,polkit-1}` | — |
| Ajudante root e policy | `/usr/local/libexec/sidera-digital-root`, `/usr/share/polkit-1/actions/` | `sistema/` |
| Tecla / ? (Lenovo ABNT2) | `/etc/udev/hwdb.d/61-sidera-teclado.hwdb` | `sistema/` |
| Bateria | regra udev `90-sidera-bateria.rules` | `sistema/` |
| Tela de login | `/etc/greetd/`, `greeter.toml` | `sistema/greeter.toml` |
| Página inicial do Firefox | `~/.local/share/sidera/nova-aba/` · `<firefox>/sidera-nova-aba.cfg` | `paginas/nova-aba/` · `sistema/firefox/` |
| Papéis da Vésper | `~/.config/sidera/papeis.json`, `~/.config/sidera/papeis/` · montados em `~/.local/share/sidera/papeis` | `papeis/` |
| Constelação | `~/.config/sidera/constelacao.json` · histórico em `~/.local/state/constelacao/` | `constelacao/` |
| Backups do instalador | `~/backup-sidera-<data>/` · `/root/backup-greeter-<data>/` | — |

**Gerados (não versionados):** cores do Umbriel, do rofi e do Kitty, produzidas pelos templates do
Noctalia a cada troca de paleta.

**Marcadores.** O repositório guarda `@HOME@`, `@IMAGENS@`, `@DOCUMENTOS@` e `@SAIDA@` no lugar do que é
de cada máquina. `instalar.sh` substitui pelos valores detectados; `sincronizar.sh` faz o inverso e
retira linhas marcadas `# sidera: detectada` e `# sidera: desta tela`.
""", parte="II")

FLUXO = """<div class="fluxo">
<div><b>1 · Controle</b><span>app ou TUI</span></div><i>→</i>
<div><b>2 · Aplicar</b><span>só a linha alvo</span></div><i>→</i>
<div><b>3 · Validar</b><span>umbriel / noctalia</span></div><i>→</i>
<div><b>4 · Desfazer?</b><span>falhou = volta</span></div><i>→</i>
<div><b>5 · Sincronizar</b><span>configs → repo</span></div><i>→</i>
<div><b>6 · Commit</b><span>só os arquivos da ação</span></div>
</div>

"""

secao("8", "PARTE II · 8 · CONFIGURAÇÃO", "Gestão de configuração e mudanças", FLUXO + """
| Etapa | Implementação |
|---|---|
| **Aplicar** | `aplicar_ajustes(grupo, {item: valor})`. Edições no `sidera.toml` trocam só a linha/valor alvo (nunca regex que engula o arquivo); `_gravar_umbriel` confere que nada mais mudou e espera o recarregamento (~0,6 s). No Noctalia, `config-set`, só com listas fechadas de valores conhecidos (ele aceita valor inválido sem erro). |
| **Validar** | `umbriel config validate`, `noctalia config validate`, `rofi -dump-theme`, `zsh -n`. Falha → o valor anterior é regravado. |
| **Desfazer** | O app guarda o valor anterior e reaplica pelo mesmo caminho (aviso com Desfazer por alguns segundos). |
| **Prévia** | Escala, tamanho da interface e atalhos: override em memória (`umbriel config set`) + arquivo `previa-<tipo>.json` + processo vigia. Sem confirmação em 15 s, o vigia volta. Confirmar e desfazer disputam o arquivo por `rename` atômico (só um vence). |
| **Sincronizar** | `sincronizar.sh` copia só configurações (`config/`, `estado/`, colinha), com marcadores. Nunca copia código. |
| **Commit** | `git commit --only -- <arquivos da ação>`, mensagem em português. Código pendente fica de fora e o aviso diz quantos arquivos. |
| **Publicar** | Push só do `main`, a pedido, depois das verificações da seção 10. |

### Ciclo de vida do código
O repositório é a fonte: `bin/`, `aplicativos/` e `sistema/` são editados no clone; `~/.local/bin/*` são
links (`./instalar.sh --ferramentas`). Uma alteração de código passa por teste isolado (cópia do app com
outro `APP_ID`, `SIDERA_SEM_COMMIT=1`; TUI por `App.run_test()`), validação, print antes/depois em
`docs/prints/`, commit em português e atualização da documentação (guias, README, colinha, doc online).

### Ajuste novo (para mantenedores)
1. Item em `sc.AJUSTES[grupo]` (tipo `int`/`float`/`bool`/`escolha`/`texto`, origem, faixa).
2. Explicação obrigatória em `sc.EXPLICA` (aparece no app, na TUI e na Ajuda).
3. Grupo em `Secao.GRUPOS` de uma seção do app e em `GRUPOS_PERFIL` (perfis por notebook).
4. Controles fora de `AJUSTES` entram em `sc.EXTRAS_BUSCA` para a busca global.
""", parte="II")

secao("9", "PARTE II · 9 · IMPLANTAÇÃO", "Instalação e implantação", grade("""
### Requisitos
| Item | Mínimo |
|---|---|
| Distribuição | Fedora 45 ou Arch (principais); Debian/Ubuntu e openSUSE como tentativa |
| Sessão | Wayland (o instalador traz Umbriel e Noctalia) |
| Vídeo | GPU com VA-API H.264 para gravar (AMD/Intel) |
| Acesso | Usuário comum com sudo (nunca rodar como root) |
| Rede | Para pacotes; o resto é offline |

### Procedimento
```
git clone https://github.com/EduNas27/sidera.git ~/sidera
cd ~/sidera
./instalar.sh --dry-run   # ver o que faria
./instalar.sh             # instalar
```
Saia da sessão e entre escolhendo **Umbriel**. O instalador é idempotente: pode rodar quantas vezes quiser.
""", """
### Opções
| Opção | Efeito |
|---|---|
| `--dry-run` | Só mostra (pacotes, sudo, arquivos) |
| `--so-configs` | Só configurações, sem pacotes e sem sudo |
| `--ferramentas` | Só os links de `~/.local/bin` |
| `--sim` | Responde sim às perguntas |
| `--externos` · `--sem-externos` | Fedora: repositórios externos sem perguntar · nunca |
| `--greeter` · `--sem-greeter` | Trocar · manter a tela de login |
| `--sem-firefox` | Não liga a página inicial no Firefox |
| `--procurar <pac…>` | Fedora: só diz onde o pacote existe |

### Detecção automática
Distro (`/etc/os-release`), tela interna e escala pela densidade do EDID (&lt; 135 ppp = 100%,
&lt; 165 = 125%, &lt; 200 = 150%), bateria com limite de carga, leitor de digital, raiz Btrfs, placa de
vídeo (driver VA-API), pastas do usuário (`xdg-user-dirs`).
""") + """
### Resolução de pacotes no Fedora
`rpm -q --whatprovides` (já instalado) → `dnf repoquery --available` nos repositórios habilitados →
para o que faltar, busca **sem habilitar nada** (`dnf repoquery --repofrompath`) no Terra, RPM Fusion
free/nonfree e até 10 projetos do COPR com build para a versão e arquitetura → o operador escolhe a fonte
(0 pula). Conflito → pergunta antes de `--allowerasing`. Sem terminal, vai para "instalar manualmente".
Arch: `pacman` para os oficiais e `paru`/`yay` para o AUR (oferece instalar o `paru`).
""" + caixa("info", "Backup:", "tudo o que o instalador substituir vai para <code>~/backup-sidera-&lt;data&gt;/</code> com os mesmos caminhos; a troca do login guarda <code>/root/backup-greeter-&lt;data&gt;/</code>."),
    parte="II")

secao("9.1", "PARTE II · 9.1 · INSTALADOR COMPLETO", "Instalador do Fedora e Sidera Música", """
Num Fedora limpo, o `instalar-sidera.sh` faz tudo de uma vez, sem perguntas. Ele chama o `instalar.sh` da
seção 9 e acrescenta o que é do sistema e os programas do Sidera.

```
sudo dnf install -y git
git clone https://github.com/EduNas27/sidera.git ~/sidera
~/sidera/instalar-sidera.sh
```

| Etapa | O que faz |
|---|---|
| 1 | Snapshot do snapper antes de mexer em qualquer coisa |
| 2 | RPM Fusion, Terra e Flathub; `dnf upgrade`; ffmpeg completo e driver de vídeo |
| 3 | Dependências, `instalar.sh`, zsh como shell e ajudante root |
| 4 | Sidera Música em RPM, conferido por sha256, e Vésper no terminal |
| 5 | Tela de boot Órbita e a lista do que fica para você fazer |

### Opções
| Opção | Efeito |
|---|---|
| `--dry-run` | Só mostra o que faria |
| `--so-programas` | Só o Sidera Música e a Vésper no terminal, com as dependências deles |
| `--sem-musica` · `--sem-vesper-fetch` | Pula um dos dois |
| `--sem-greeter` · `--sem-boot` | Mantém a tela de login · a tela de boot atual |
| `--sem-atualizar` | Não roda o `dnf upgrade` |

### Sidera Música
| Item | Valor |
|---|---|
| Pacote | `sidera-musica` 1.4.1 (RPM), com o app e a versão de terminal 1.3.1 |
| Abrir | Launcher → Sidera Música · no terminal, `sidera-musica-tui` ou `sm` |
| Dependências | O `dnf` instala junto; o script acrescenta fontes de símbolos, `gvfs-smb`, `libsecret` e `playerctl` |
| Origem e manual | Releases e pasta `docs/` de github.com/EduNas27/sidera-music (público) |
| Remover | `sudo dnf remove sidera-musica` |

### Vésper no terminal
Vem na pasta `vesper-fetch/` do repositório, e o instalador monta o programa. Na primeira vez, a
Vésper aparece ao abrir o terminal e no `Ctrl+L`; uma escolha já feita é mantida. `vesper-fetch original` volta ao Fastfetch.
""" + caixa("info", "Já tem o Sidera instalado?", "Na pasta do repositório: <code>git pull && ./instalar-sidera.sh --so-programas</code>. As suas configurações não mudam."),
    parte="II")

secao("9.2", "PARTE II · 9.2 · PACOTES RPM", "Pacotes RPM do Fedora", """
Os pacotes instalam o Sidera como uma sessão da tela de login, sem clonar o repositório. Ficam no Release `sidera-v1.1.1` de
`EduNas27/sidera`.

| Pacote | O que traz | Precisa? |
|---|---|---|
| `sidera` | App, menu de terminal, configurações, fonte, sessão e dependências | Sim |
| `sidera-papeis` | Papéis de parede da Vésper | Vem junto; pode tirar |
| `sidera-arte-vesper` | Desenhos em camadas para os Papéis da Vésper | Vem junto; pode tirar |
| `constelacao` | Monitor de sistema, com versão própria | Recomendado |
| `sidera-firefox` | Liga a página inicial ao Firefox | Opcional |
| `sidera-snapshots` | Snapshot antes e depois de cada `dnf` | Só com Btrfs e snapper prontos |

### Instalar no Fedora 45
```
mkdir -p ~/sidera-rpm && cd ~/sidera-rpm
R=https://github.com/EduNas27/sidera/releases/download/sidera-v1.1.1
curl -fL --remote-name-all "$R/{SHA256SUMS,sidera-1.1.1-1.fc45.noarch.rpm}" \\
  "$R/sidera-{papeis,arte-vesper}-1.1.1-1.fc45.noarch.rpm" \\
  "$R/constelacao-0.3.0-1.fc45.noarch.rpm"
sha256sum -c --ignore-missing SHA256SUMS
sudo dnf install --nogpgcheck \\
  --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
sudo rpm --import $(rpm -ql terra-gpg-keys | grep 'terra45$')
sudo dnf install ./sidera-1.1.1-*.rpm ./sidera-papeis-*.rpm \\
  ./sidera-arte-vesper-*.rpm ./constelacao-*.rpm
```
Saia da sessão e escolha **Sidera** no login. O que existia vai para `~/backup-sidera-<data>`.

### Operação
| Tarefa | Como |
|---|---|
| Atualizar | Baixar o Release novo e instalar todos os `sidera-*` juntos, na mesma versão; o `dnf` recusa versões misturadas |
| Configurar a conta | `sidera-preparar` (`--dry-run` só mostra) |
| Voltar ao de fábrica | `sidera-preparar --refazer`, com backup |
| Remover | `sudo dnf remove sidera constelacao`; as configurações da conta ficam |
| Gerar os pacotes | `ferramentas/pacotes/gerar.sh` e `constelacao/ferramentas/gerar-rpm.sh`, em contêiner |

O código fica em `/usr/share/sidera` e atualiza pelo `dnf`; as configurações são de cada pessoa e não mudam. O histórico para
desfazer fica em `~/.local/share/sidera/historico`, só no computador.
""" + caixa("aviso", "Fica com o instalador:", "tela de login, codecs e drivers do RPM Fusion, zsh como shell, Sidera Música e Vésper no terminal (seção 9.1). A tela de boot vem no pacote, mas só é aplicada em App → Sistema → Tela de boot."),
    parte="II")

secao("10", "PARTE II · 10 · SEGURANÇA", "Segurança e controle de acesso", """
### Modelo de privilégios
| Operação | Privilégio | Controle |
|---|---|---|
| Ajustes do desktop (app, TUI) | Usuário | Sem root; tudo em `~/.config`, `~/.local` |
| Brilho, LED do teclado | Usuário via logind | `SetBrightness` da sessão, sem root |
| PAM, contas, greetd | Root via `pkexec` | Ajudante com operações fechadas, ação `org.sidera.digital` (`auth_admin_keep`) |
| Pacotes, udev, hwdb, snapper | Root via `sudo` | Só no instalador, com confirmação; nunca em segundo plano |

### Biometria (PAM)
O ajudante insere linhas marcadas `# sidera-digital` logo acima da linha do `system-auth`, depois de
snapshot do snapper e cópia em `/var/lib/sidera/pam-backup`.

| Arquivo | Linhas do Sidera | Comportamento |
|---|---|---|
| `greetd` (`substack`) | `[success=2] pam_unix nodelay` · `[success=1] pam_fprintd` | Senha ou dedo; o chaveiro roda depois |
| `sudo` (`include`) | `sufficient pam_unix nodelay` · `sufficient pam_fprintd` | Senha primeiro; Enter vazio = dedo |
| `polkit-1` (`include`) | `sufficient pam_fprintd` | Dedo primeiro; senha após 10 s ou 3 erros |

`pam_fprintd` com `max-tries=3 timeout=10`. O `authselect` fica **sem** `with-fingerprint`. O bloqueio de
tela usa o fprintd direto (sem PAM). Desligado, o arquivo do pacote em `/usr/lib/pam.d` volta a valer.
O estado é verificado a cada abertura: linhas sumidas, `.rpmnew` ou formato antigo → aviso com **Reaplicar**.

### Proteção de dados
- Repositório sem dados pessoais: marcadores no lugar de caminhos; `CLAUDE.md`, especificação, teclados,
  player e perfis fora do git (`.gitignore`). Branch `historico-local` nunca é enviado.
- Antes de cada publicação: **gitleaks**, busca por IPs, e-mails e `/home/`, **shellcheck** e
  `instalar.sh --dry-run` em containers Fedora e Arch.
- Relatório de diagnóstico troca a pasta pessoal por `~` e o usuário por `<usuário>`.
- Chaveiro: o login pelo dedo não leva senha; o chaveiro sem senha é opção explícita (o disco segue
  criptografado).
""", parte="II")

secao("11", "PARTE II · 11 · CONTINUIDADE", "Continuidade e recuperação", """
### Níveis de recuperação
| Nível | Cenário | Mecanismo | Tempo |
|---|---|---|---|
| **N1** | Ajuste recém-feito não agradou | **Desfazer** no aviso do app | segundos |
| **N2** | Escala/atalho deixou a tela inutilizável | Prévia não confirmada volta sozinha | 15 s |
| **N3** | Ajuste antigo indesejado | `git revert <commit>` + `./instalar.sh --so-configs` | minutos |
| **N4** | Atualização do Noctalia/Umbriel quebrou a config | `checar-login` → **Restaurar último funcionando** (worktree do commit bom + `--so-configs`) | 1 min |
| **N5** | Arquivos anteriores ao Sidera | `~/backup-sidera-<data>/` | minutos |
| **N6** | Sistema inteiro (pacotes, PAM, /etc) | snapper + Btrfs Assistant; pontos automáticos a cada `dnf` | minutos + reboot |
| **N7** | Sessão gráfica não abre | `Ctrl+Alt+F3` → `git checkout <versão>` → `./instalar.sh --so-configs` | minutos |

### Verificação no login
10 s depois de entrar, `sidera_comum.py checar-login` aplica o perfil do notebook (modelo do DMI),
confere a tela interna (`tela_garantir`) e valida Umbriel, Noctalia, rofi e zsh. Tudo válido → o commit
atual vira o **último funcionando**. Falha → notificação com **Restaurar** e **Abrir diagnóstico**.

### Runbooks
**Tela de login quebrada** — `Ctrl+Alt+F3`, entrar, e:
```
sudo systemctl disable greetd
sudo systemctl enable --force gdm
sudo reboot
```
**Digital recusando sudo** — App → Digital → desligar "sudo" (volta o arquivo PAM do pacote). Sem
sessão gráfica: snapshot do snapper anterior ou `/var/lib/sidera/pam-backup/`.

**Troca de notebook** — o SSD pode ir para outro modelo: no primeiro login a tela interna é renomeada,
a escala é calculada pelo EDID e o perfil do modelo (se existir) é aplicado.
""", parte="II")

secao("12", "PARTE II · 12 · DIAGNÓSTICO", "Diagnóstico e solução de problemas", """
| Sintoma | Causa provável | Verificação · correção |
|---|---|---|
| Opção "Gravar" indisponível | Sem driver VA-API com H.264 | `gpu-screen-recorder --info` (`video_codecs` vazio) · AMD: `mesa-va-drivers-freeworld`; Intel: `intel-media-driver` (RPM Fusion) |
| Miniaturas de vídeo não aparecem | `ffmpeg-free` não decodifica H.264/HEVC | App → Arquivos e mídia → Miniaturas → Corrigir vídeos (`dnf swap` para o ffmpeg do RPM Fusion) |
| Tecla / ? gera Ctrl | Scancode 0x9d no Lenovo ABNT2 | hwdb `61-sidera-teclado.hwdb`; `systemd-hwdb update && udevadm trigger -s input` |
| Fastfetch não aparece no Kitty | Teste de shell errado | O Sidera reconhece o Kitty pelo processo pai; App → Terminal e shell |
| Mudança no `.rasi` não aparece | rofi só lê ao abrir | Abrir o launcher de novo; `rofi -theme <arq> -dump-theme` |
| Fonte nova não aparece na barra | Noctalia lê fontes ao iniciar | Reiniciar o Noctalia (sair e entrar) |
| Widgets fora do lugar | Resolução mudou | O vigia recoloca; App → Widgets → Editar na tela |
| Barra/painéis grandes demais | Escala da tela + escala da interface somam | Configurações do Noctalia → Aparência → Escala da Interface = 100% |
| Microfone saturado | Ganho ALSA alto (100% ≈ +30 dB) | Entrada em ~35% na Central |
| Ctrl+Espaço não chega a um app | O compositor captura | Trocar o atalho do launcher em App → Atalhos |

### Ferramentas de diagnóstico
- **App → Sobre e diagnóstico:** versões, **Validar tudo**, registros, relatório anonimizado, restaurar.
- **Linha de comando:** `umbriel config validate`, `noctalia config validate`, `luciole config validate`,
  `journalctl --user -b`, `git -C <repo> log --oneline`.
- **Teste de PAM sem mexer no sistema:** `PAM_PASTA=<pasta> ferramentas/digital/testar-pam.py sudo "$USER" ""`.
""", parte="II")

secao("13", "PARTE II · 13 · LIMITAÇÕES", "Limitações conhecidas", """
| Item | Situação | Decisão / plano |
|---|---|---|
| **Texto do leitor na tela de login em inglês** | O greetd não ativa o idioma; a biblioteca `greetd-idioma` (LD_PRELOAD) não resolveu na prática | **Aceito como está** (decisão de 20/12/2026). Bloqueio de tela e sudo seguem em português |
| Ícone/cor da digital no bloqueio | Noctalia 5.8 só tem texto na faixa da senha; bloqueio e Greeter não aceitam plugin | Aguardar suporte no Noctalia |
| Login sem Enter pelo dedo | O greeter só inicia o PAM no Enter | Limitação do Greeter |
| Desligar atalho do pacote do Umbriel | Umbriel 1.1 não tem "desligar atalho" | Aguardar Umbriel |
| Ação de cada atalho | Ação errada pode travar a sessão; o app troca só a tecla | Lista validada pelo schema |
| Autostart e ambiente do Umbriel | Erro impede a sessão de abrir | Editor com validação e prévia |
| TrackPoint, regras por app, blur por camada | Avançados, só por arquivo | Controle quando forem alterados |
| Lembrar posição por app, ímã, terços | Não existem no Umbriel 1.1 | Aguardar Umbriel |
| Progresso/fila na Música, widget estilo fastfetch | Não existem no Noctalia 5.8 | Aguardar Noctalia |
| Altura/alinhamento da Central; slider de brilho na Início | Não existem no Noctalia 5.8 | Brilho fica na aba Monitor |
| Botão do app nos atalhos rápidos da Central | Tipos fixos na 5.8 | Aguardar Noctalia |
| Aliases do zsh, starship, fastfetch | Vêm de outro repositório do usuário | Ajustar lá; o Sidera escolhe o prompt |
| Posição das peças no Constelação | Real só no ThinkPad L14 Gen 1; nos outros, ilustrativa. O sistema não diz o encaixe de cada memória | Incluir a planta de outros modelos |
| Pacotes RPM | Sem assinatura e sem repositório do `dnf`; testados em contêiner | Assinar e criar o repositório |
| Udev da bateria, ações do snapper | Precisam de root | Ficam no instalador |

### Compatibilidade
| Plataforma | Estado |
|---|---|
| Fedora 45 (x86_64) | **Suportado e testado** (ThinkPad L14 Gen 1 AMD; IdeaPad S145) |
| Arch Linux | Suportado (dry-run em container a cada publicação) |
| Debian/Ubuntu, openSUSE | Tentativa: o que faltar vai para "instalar manualmente" |
""", parte="II")

secao("14", "PARTE II · 14 · GLOSSÁRIO", "Glossário e referências", grade("""
### Glossário
| Termo | Significado |
|---|---|
| **Área** | Área de trabalho (7, símbolos ●) |
| **Camada da interface** | `settings.toml` do Noctalia; vence os arquivos |
| **Central** | Painel de controle do Noctalia (Super+A) |
| **Commit automático** | Registro git de cada ajuste |
| **Greeter** | Tela de login (Noctalia Greeter sobre greetd) |
| **Marcador** | `@HOME@` etc.: lugar do que é de cada máquina |
| **Perfil** | Ajustes de um modelo de notebook (DMI) |
| **Prévia** | Mudança provisória que volta em 15 s |
| **TUI** | Menu de terminal `sidera` |
| **Último funcionando** | Commit validado no login |
| **Vigia** | Processo que espera e reverte prévias / widgets / teclados |
""", """
### Referências
| Recurso | Onde |
|---|---|
| Repositório | github.com/EduNas27/sidera |
| Guia rápido | `docs/guia-rapido.md` |
| Guia de uso | `docs/guia-de-uso.md` |
| Referência técnica | `docs/referencia-tecnica.md` |
| Prints de cada tela | `docs/telas.md` |
| Colinha de atalhos | `<Documentos>/atalhos-sidera.txt` |
| Página do Firefox | `docs/Sidera — Página inicial do Firefox.pdf` |
| Apresentação do ecossistema | `docs/Sidera — Apresentação do ecossistema.pdf` |
| Constelação | `constelacao/README.md` |
| Pacotes RPM | `docs/pacotes-rpm.md` |
| Vésper no terminal | `docs/Sidera — Vésper no terminal.pdf` |
| Sidera Música no terminal | github.com/EduNas27/sidera-music, pasta `docs/` |
| Manual de marca | `assets/marca/` |
| Noctalia · Umbriel | github.com/noctalia-dev |

### Licenças
Sidera e Constelação: **MIT**. Arte da Vésper: todos os direitos reservados. Marca Sidera e EduNasc: `assets/marca/`. Fontes Outfit e JetBrains Mono: **SIL OFL 1.1**.
Noctalia, Umbriel, Luciole, rofi, Textual: MIT; GTK/libadwaita: LGPL-2.1+.
"""), parte="II")

# ---------------------------------------------------------------- estilo
CSS = f"""
@font-face {{ font-family: Outfit; src: url('{(M / "Fontes/Outfit/Outfit-Variable.ttf").as_uri()}'); font-weight: 100 900; }}
@font-face {{ font-family: JBM; src: url('{(M / "Fontes/JetBrains-Mono/JetBrainsMono-Variable.ttf").as_uri()}'); font-weight: 100 800; }}
@page {{ size: A4; margin: 0; }}
* {{ font-variant-ligatures: none; }}
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: #fff; }}
body {{ font-family: Outfit; color: #26314f; font-size: 9.3pt; line-height: 1.45; }}
.pagina {{ width: 210mm; height: 296mm; padding: 27mm 16mm 20mm; position: relative; overflow: hidden;
  page-break-after: always; break-after: page; background: #fff; }}
.pagina:last-child {{ page-break-after: auto; break-after: auto; }}
.topo {{ position: absolute; top: 0; left: 0; right: 0; height: 15mm; background: #0A0E1A; display: flex;
  align-items: center; justify-content: space-between; padding: 0 16mm; }}
.topo img {{ height: 6mm; }}
.topo span {{ font-family: JBM; font-size: 6.8pt; letter-spacing: .22em; color: #8FB8FF; }}
.topo::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: -1.2mm; height: 1.2mm;
  background: linear-gradient(90deg, #4F8CFF, #6C7CFF 60%, #8FB8FF); }}
.rotulo {{ font-family: JBM; font-size: 7pt; letter-spacing: .3em; color: #4F8CFF; margin-bottom: 1.5mm; }}
h1.titulo {{ font-size: 21pt; font-weight: 700; color: #0A0E1A; margin: 0 0 4mm; line-height: 1.1; }}
h3 {{ font-size: 11pt; font-weight: 650; color: #1b2a66; margin: 4mm 0 1.6mm; padding-left: 2.5mm;
  border-left: 2.5px solid #4F8CFF; }}
p {{ margin: 0 0 2.2mm; }}
strong, b {{ color: #0A0E1A; font-weight: 650; }}
code {{ font-family: JBM; font-size: 7.6pt; color: #1b3fa0; background: #eef3ff; border: 1px solid #d6e1fb;
  border-radius: 3px; padding: 0 .9mm; }}
pre {{ background: #0A0E1A; color: #DCE6FF; border-radius: 6px; padding: 3mm 4mm; margin: 1.5mm 0 3mm;
  border-left: 3px solid #4F8CFF; }}
pre code {{ background: none; border: 0; color: #DCE6FF; font-size: 7.8pt; padding: 0; }}
ul, ol {{ margin: 0 0 2.2mm; padding-left: 5mm; }}
li {{ margin-bottom: .9mm; }}
li::marker {{ color: #4F8CFF; font-weight: 700; }}
table {{ width: 100%; border-collapse: collapse; margin: 1.5mm 0 3.5mm; font-size: 8.4pt; }}
th {{ text-align: left; font-family: JBM; font-size: 6.6pt; letter-spacing: .1em; text-transform: uppercase;
  color: #fff; background: #121829; padding: 1.8mm 2.4mm; }}
td {{ padding: 1.4mm 2.4mm; border-bottom: 1px solid #e3e9f7; vertical-align: top; }}
tr:nth-child(even) td {{ background: #f6f8fe; }}
.rodape {{ position: absolute; left: 16mm; right: 16mm; bottom: 9mm; display: flex; justify-content: space-between;
  font-family: JBM; font-size: 6.6pt; color: #7a86a8; border-top: 1px solid #e3e9f7; padding-top: 2.2mm; }}
.grade {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6mm; }}
.grade > div > h3:first-child {{ margin-top: 0; }}
.caixa {{ font-size: 8.6pt; border-radius: 6px; padding: 2.6mm 3.4mm; margin: 2mm 0 3mm; }}
.caixa.info {{ background: #eef3ff; border-left: 3px solid #4F8CFF; }}
.caixa.aviso {{ background: #fff6e8; border-left: 3px solid #e39b2d; }}
.kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; margin: 3mm 0 3mm; }}
.kpi {{ background: #0A0E1A; border-radius: 8px; padding: 3.2mm 3.5mm; border-top: 2px solid #4F8CFF; }}
.kn {{ font-size: 17pt; font-weight: 700; color: #8FB8FF; line-height: 1.1; }}
.kr {{ font-size: 7.6pt; color: #C9D4F2; margin-top: 1mm; line-height: 1.3; }}
.ferrs {{ display: grid; grid-template-columns: 1fr 1fr; gap: 2.6mm; margin: 2mm 0 3mm; }}
.ferr {{ display: flex; gap: 3mm; border: 1px solid #dfe6f6; border-radius: 7px; padding: 2.4mm 3mm; background: #fbfcff; }}
.ferr:first-child {{ border-color: #4F8CFF; background: #eef3ff; }}
.fi {{ flex: none; width: 8mm; height: 8mm; border-radius: 6px; background: #0A0E1A; color: #8FB8FF;
  font-family: JBM; font-size: 11pt; display: flex; align-items: center; justify-content: center; }}
.fn {{ font-weight: 650; color: #0A0E1A; font-size: 9.8pt; }}
.ft {{ font-family: JBM; font-size: 7pt; color: #4F8CFF; margin: .3mm 0 .8mm; }}
.fd {{ font-size: 8.2pt; line-height: 1.35; }}
.camadas {{ display: flex; flex-direction: column; gap: 1.8mm; margin: 2mm 0 4mm; }}
.cam {{ border-radius: 7px; padding: 2.4mm 3.5mm; display: flex; gap: 3mm; align-items: baseline; }}
.cam > span, .cx span {{ font-size: 7.8pt; }}
.cam > b {{ min-width: 30mm; }}
.cam.usuario, .cam.so {{ background: #f1f4fb; border: 1px dashed #b9c6e6; }}
.cam.telas, .cam.base {{ padding: 0; gap: 1.8mm; }}
.cx {{ flex: 1; border-radius: 7px; padding: 2.4mm 3.5mm; display: flex; flex-direction: column; }}
.cam.telas .cx {{ background: #eef3ff; border: 1px solid #c9d8fb; }}
.cam.logica {{ background: #0A0E1A; color: #C9D4F2; border: 1px solid #4F8CFF; }}
.cam.logica b {{ color: #8FB8FF; }}
.cam.base .cx {{ background: #121829; color: #C9D4F2; }}
.cam.base .cx b {{ color: #DCE6FF; }}
.fluxo {{ display: flex; align-items: center; gap: 1.2mm; margin: 1mm 0 4mm; }}
.fluxo div {{ flex: 1; background: #0A0E1A; border-radius: 6px; padding: 2.2mm 2mm; text-align: center;
  border-bottom: 2px solid #4F8CFF; }}
.fluxo b {{ display: block; color: #DCE6FF; font-size: 8.4pt; }}
.fluxo span {{ color: #8FB8FF; font-size: 6.9pt; font-family: JBM; }}
.fluxo i {{ color: #4F8CFF; font-style: normal; font-weight: 700; }}
/* sumário */
.toc {{ margin-top: 2mm; }}
.toc .parte {{ font-family: JBM; font-size: 7.4pt; letter-spacing: .28em; color: #4F8CFF; margin: 6mm 0 2mm; }}
.toc .lin {{ display: flex; align-items: baseline; gap: 2mm; padding: 2mm 0; border-bottom: 1px solid #edf1fa; font-size: 10.5pt; }}
.toc .n {{ font-family: JBM; color: #4F8CFF; width: 10mm; font-size: 9pt; }}
.toc .t {{ flex: 1; color: #0A0E1A; }}
.toc .p {{ font-family: JBM; color: #7a86a8; font-size: 9pt; }}
.parte-intro {{ font-size: 9pt; color: #56628a; margin: -1mm 0 0 12mm; }}
/* capa e contracapa (escuras) */
.escura {{ background: radial-gradient(ellipse 80% 55% at 50% 36%, #1b2a66 0%, #0f1736 45%, #0A0E1A 80%); color: #C9D4F2; padding: 0; }}
.estrelas {{ position: absolute; inset: 0; opacity: .55; }}
.capa .centro {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }}
.capa .logo {{ width: 120mm; }}
.capa .mascote {{ width: 76mm; margin-top: 6mm; }}
.pagina.capa:not(.contra) .logo {{ width: 84mm; }}
.pagina.capa:not(.contra) .eyebrow {{ margin-top: 5mm; }}
.pagina.capa:not(.contra) .centro {{ bottom: 34mm; }}
.capa .eyebrow {{ font-family: JBM; font-size: 7.8pt; letter-spacing: .45em; color: #8FB8FF; margin-top: 14mm; }}
.capa h1 {{ font-size: 30pt; color: #DCE6FF; margin: 4mm 0 3mm; font-weight: 700; line-height: 1.1; }}
.capa .sub {{ font-size: 11pt; color: #9fb0dc; max-width: 135mm; }}
.capa .meta {{ display: flex; gap: 8mm; margin-top: 12mm; font-family: JBM; font-size: 7.4pt; color: #8FB8FF; letter-spacing: .12em; }}
.capa .meta span b {{ color: #DCE6FF; font-weight: 500; }}
.capa .produto {{ position: absolute; bottom: 20mm; left: 0; right: 0; text-align: center; }}
.capa .produto span {{ display: block; font-family: JBM; font-size: 7.2pt; letter-spacing: .35em; color: #6C7CFF; margin-bottom: 3mm; }}
.capa .produto img {{ width: 50mm; }}
.contra .citacao {{ font-size: 15pt; color: #DCE6FF; max-width: 135mm; line-height: 1.45; }}
.contra .autor {{ font-family: JBM; color: #8FB8FF; letter-spacing: .2em; font-size: 8pt; margin-top: 5mm; }}
.paleta {{ display: flex; gap: 3mm; margin-top: 14mm; }}
.paleta div {{ width: 14mm; height: 9mm; border-radius: 3px; border: 1px solid #2A3550; }}
.divisoria .centro {{ position: absolute; inset: 0; display: flex; flex-direction: column; justify-content: center; padding: 0 24mm; }}
.divisoria .np {{ font-family: JBM; font-size: 9pt; letter-spacing: .5em; color: #8FB8FF; }}
.divisoria h1 {{ font-size: 40pt; color: #DCE6FF; margin: 4mm 0 5mm; line-height: 1.05; }}
.divisoria p {{ font-size: 12pt; color: #9fb0dc; max-width: 140mm; }}
.divisoria ul {{ list-style: none; padding: 0; margin-top: 8mm; font-family: JBM; font-size: 9pt; color: #C9D4F2; }}
.divisoria li {{ padding: 1.6mm 0; border-bottom: 1px solid rgba(143,184,255,.15); }}
.divisoria li span {{ color: #4F8CFF; margin-right: 4mm; }}
"""


def estrelas(semente):
    rnd = random.Random(semente)
    pts = "".join(
        f'<circle cx="{rnd.uniform(0, 210):.1f}" cy="{rnd.uniform(0, 297):.1f}" r="{rnd.choice([0.18, 0.25, 0.35, 0.5])}" '
        f'fill="#DCE6FF" opacity="{rnd.uniform(0.25, 0.9):.2f}"/>' for _ in range(140))
    return f'<svg class="estrelas" viewBox="0 0 210 297" preserveAspectRatio="none">{pts}</svg>'


SIMB = (M / "Sidera/Logo-completo/sidera-logo-completo-fundo-escuro.svg").as_uri()


def topo(texto):
    return f'<div class="topo"><img src="{SIMB}"><span>{texto}</span></div>'


def rodape(n, total):
    return (f'<div class="rodape"><span>{CODIGO} · Sidera — Manual técnico e guia rápido · v{VERSAO} · {DATA}</span>'
            f'<span>Público · um produto EduNasc</span><span>{n:02d} / {total:02d}</span></div>')


def pagina(conteudo, n, total, cabecalho="MANUAL TÉCNICO E GUIA RÁPIDO"):
    return f'<section class="pagina">{topo(cabecalho)}{conteudo}{rodape(n, total)}</section>'


# ---------------------------------------------------------------- montagem
# ordem: capa, controle, sumário, resumo(1), divisória I, 2–4, divisória II, 5–14, contracapa
ordem = ["capa", "controle", "sumario", "1", "parte-I"]
ordem += [s["id"] for s in SECOES if s["parte"] == "I"]
ordem += ["parte-II"] + [s["id"] for s in SECOES if s["parte"] == "II"] + ["contra"]
total = len(ordem)
num = {o: i for i, o in enumerate(ordem, start=1)}
por_id = {s["id"]: s for s in SECOES}

capa = f"""<section class="pagina escura capa">{estrelas(7)}<div class="centro">
<img class="logo" src="{SIMB}">
<img class="mascote" src="{(R / 'imagens/mascote/vesper-acenando.png').as_uri()}">
<div class="eyebrow">DOCUMENTAÇÃO OFICIAL</div>
<h1>Manual técnico<br>e guia rápido</h1>
<div class="sub">Arquitetura, implantação, operação, segurança e recuperação do ambiente de desktop Sidera.</div>
<div class="meta"><span>CÓDIGO <b>{CODIGO}</b></span><span>VERSÃO <b>{VERSAO}</b></span><span>DATA <b>{DATA}</b></span></div>
</div><div class="produto"><span>UM PRODUTO</span>
<img src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>"""

controle = f"""<div class="rotulo">CONTROLE DO DOCUMENTO</div><h1 class="titulo">Controle do documento</h1>
""" + md.render(f"""
| Campo | Valor |
|---|---|
| Título | Sidera — Manual técnico e guia rápido |
| Código | {CODIGO} |
| Versão | {VERSAO} |
| Data | {DATA} |
| Classificação | Público |
| Produto | Sidera (ambiente de desktop) · EduNasc |
| Plataforma de referência | {PLATAFORMA} |
| Base de código | repositório `EduNas27/sidera`, branch `main`, commit `{COMMIT}` |
| Licença | MIT (código e configurações) · marca em `assets/marca/` |
| Gerado por | `ferramentas/guia-pdf/manual.py` |

### Histórico de revisões
| Versão | Data | Descrição |
|---|---|---|
| 2.9 | 01/01/2027 | Pacotes 1.1.0 e a chave do Terra (9.2); programas em nove línguas |
| 2.8 | 26/12/2026 | Papéis da Vésper (4.1), Constelação (4.2) e pacotes RPM (9.2); inventário, arquivos e limitações revistos |
| 2.6–2.7 | 26/12/2026 | Instalador completo do Fedora e Sidera Música no terminal (9.1); Vésper no terminal (395 opções) |
| 2.2–2.3 | 25/12/2026 | Estilos prontos, volta ao padrão, arquivos e mídia, editor da Galeria, aplicativos padrão e Vésper como mascote (391 opções) |
| 2.1 | 20/12/2026 | Página inicial do Firefox (seção Navegador, `--sem-firefox`) e ferramentas de PDF no instalador |
| 2.0 | 20/12/2026 | Manual unificado: guia rápido e referência técnica; tela de login pelo instalador |
| 1.0–1.1 | 19/12/2026 | Guias em Markdown (`docs/`), Ajuda do app e da TUI, guia ilustrado; guia rápido de consulta em PDF |

### Público-alvo
| Perfil | Leitura recomendada |
|---|---|
| Usuário do desktop | Parte I (seções 2 a 4.2) |
| Instalação e suporte | Seções 1, 9 a 9.2, 11, 12 e 13 |
| Mantenedor / desenvolvedor | Parte II completa |
| Segurança / auditoria | Seções 5, 8, 10 e 11 |

### Convenções
- `Super` é a tecla do Windows. `App → Seção` indica um caminho no app Sidera (`Super+I`).
- `<repo>` é a pasta do clone (linha `REPO` de `~/.config/sidera/instalacao.conf`).
- Texto em `monoespaçado` é comando, tecla, chave de configuração ou caminho.
- Fonte única: este manual resume `docs/*.md`; em caso de divergência, vale o repositório.
""")

linhas = []
for o in ordem:
    if o.startswith("parte-"):
        p = o.split("-")[1]
        nome = "Guia rápido de operação" if p == "I" else "Referência técnica"
        linhas.append(f'<div class="parte">PARTE {p} · {nome.upper()}</div>')
    elif o in por_id:
        s = por_id[o]
        linhas.append(f'<div class="lin"><span class="n">{s["id"]}</span><span class="t">{s["titulo"]}</span>'
                      f'<span class="p">{num[o]:02d}</span></div>')
sumario = ('<div class="rotulo">SUMÁRIO</div><h1 class="titulo">Sumário</h1><div class="toc">'
           f'<div class="lin"><span class="n">—</span><span class="t">Controle do documento</span><span class="p">{num["controle"]:02d}</span></div>'
           + "".join(linhas) + "</div>")


def divisoria(p, titulo, texto, itens, semente):
    lis = "".join(f'<li><span>{s["id"].rjust(2, "0")}</span>{s["titulo"]}</li>' for s in itens)
    return (f'<section class="pagina escura divisoria">{estrelas(semente)}<div class="centro">'
            f'<div class="np">PARTE {p}</div><h1>{titulo}</h1><p>{texto}</p><ul>{lis}</ul></div></section>')


partes = []
for o in ordem:
    n = num[o]
    if o == "capa":
        partes.append(capa)
    elif o == "controle":
        partes.append(pagina(controle, n, total))
    elif o == "sumario":
        partes.append(pagina(sumario, n, total))
    elif o == "parte-I":
        partes.append(divisoria("I", "Guia rápido<br>de operação",
                                "Para quem usa o desktop: as ferramentas, onde mudar cada coisa, todos os atalhos e o que fazer quando algo dá errado.",
                                [s for s in SECOES if s["parte"] == "I"], 3))
    elif o == "parte-II":
        partes.append(divisoria("II", "Referência<br>técnica",
                                "Para quem instala, mantém ou audita: arquitetura, componentes, arquivos, gestão de configuração, implantação, segurança, continuidade e limitações.",
                                [s for s in SECOES if s["parte"] == "II"], 5))
    elif o == "contra":
        cores = "".join(f'<div style="background:{c}"></div>' for c in
                        ("#0A0E1A", "#121829", "#4F8CFF", "#8FB8FF", "#6C7CFF", "#DCE6FF", "#2A3550"))
        partes.append(f"""<section class="pagina escura capa contra">{estrelas(11)}<div class="centro">
<img style="width:30mm" src="{(M / 'Sidera/Simbolo/sidera-simbolo-fundo-escuro.svg').as_uri()}">
<p class="citacao" style="margin-top:12mm">“Solidão entre as estrelas. Dentro de mim mesmo me perdi e, dentro de mim mesmo, hei de me encontrar.”</p>
<div class="autor">— EDUNASC</div><div class="paleta">{cores}</div></div>
<div class="produto"><img style="width:44mm" src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>""")
    else:
        s = por_id[o]
        cab = {"I": "PARTE I · GUIA RÁPIDO", "II": "PARTE II · REFERÊNCIA TÉCNICA"}.get(s["parte"], "MANUAL TÉCNICO E GUIA RÁPIDO")
        partes.append(pagina(f'<div class="rotulo">{s["rotulo"]}</div><h1 class="titulo">{s["titulo"]}</h1>'
                             f'{md.render(s["corpo"])}', n, total, cab))

html = (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Sidera — Manual técnico e guia rápido</title>'
        f'<style>{CSS}</style></head><body>{"".join(partes)}</body></html>')

saida = (Path(sys.argv[1]).resolve() if len(sys.argv) > 1
         else R / "docs" / "Sidera — Manual técnico e guia rápido.pdf")
if os.environ.get("SIDERA_MANUAL_HTML"):          # depuração: grava o HTML ao lado
    Path(os.environ["SIDERA_MANUAL_HTML"]).write_text(html)
with tempfile.TemporaryDirectory() as tmp:
    arq = Path(tmp) / "manual.html"
    arq.write_text(html)
    amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")
    r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida)], env=amb)
sys.exit(r.returncode)
