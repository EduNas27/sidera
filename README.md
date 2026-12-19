# ✦ Sidera

Sidera é um tema completo de desktop para Linux, azul-noite e minimalista, montado sobre o
shell [Noctalia](https://github.com/noctalia-dev/noctalia) e o compositor Wayland
[Umbriel](https://github.com/noctalia-dev/umbriel). Ele traz barra em cápsulas, janelas
flutuantes, 7 áreas de trabalho, launcher [rofi](https://github.com/davatorium/rofi) com
banner, citação e GIF na área de trabalho, tela de bloqueio com relógio grande, terminal
Kitty com zsh + starship, e um app próprio (com uma versão de terminal) para ajustar tudo
sem editar arquivos.

Cada ajuste feito pelo app é aplicado, validado, desfeito sozinho se der erro e gravado
como um commit no seu clone deste repositório.

| Área de trabalho | Launcher |
|---|---|
| ![Área de trabalho](capturas/desktop.png) | ![Launcher](capturas/launcher.png) |
| **Tela de bloqueio** (prévia no app) | **App Sidera** |
| ![Tela de bloqueio](capturas/bloqueio.png) | ![App Sidera](capturas/app-papel.png) |

## Instalação

Requisitos: uma sessão Wayland com o Umbriel (o instalador instala o Umbriel e o Noctalia).
O instalador detecta a distro e o hardware, faz backup de tudo o que já existir em
`~/backup-sidera-<data>` antes de sobrescrever e, no fim, lista o que precisa ser instalado
à mão. Pode rodar quantas vezes quiser.

Antes de tudo, veja o que ele faria, sem mudar nada:

```sh
./instalar.sh --dry-run
```

### Fedora

```sh
sudo dnf install -y git
git clone https://github.com/EduNas27/sidera.git ~/sidera
cd ~/sidera && ./instalar.sh
```

Usa o `dnf`, habilita o repositório [Terra](https://terra.fyralabs.com) (de onde vêm o
Noctalia, o Umbriel, o Luciole e as Nerd Fonts) e o Flathub completo, sem o filtro do Fedora.

### Arch Linux (e derivados)

```sh
sudo pacman -S --needed git
git clone https://github.com/EduNas27/sidera.git ~/sidera
cd ~/sidera && ./instalar.sh
```

Usa o `pacman` para os repositórios oficiais (o Noctalia, o Umbriel e o Luciole estão no
`extra`) e o `paru` ou o `yay` para o que só existe no AUR (a fonte Symbola e, se faltar
algo nos oficiais, as versões `-git`). Sem nenhum dos dois, o instalador oferece instalar o
`paru`. Rode como usuário comum, não como root.

### Outras distros

Debian/Ubuntu (`apt`) e openSUSE (`zypper`) são tentativas: o que existir é instalado, e o
que não existir (o Noctalia e o Umbriel, por exemplo) aparece no fim como "instalar
manualmente", sem interromper o resto.

### Opções

| Opção | O que faz |
|---|---|
| `--dry-run` | Só mostra o que faria (pacotes, comandos com sudo, arquivos copiados). |
| `--so-configs` | Só copia as configurações, sem pacotes e sem sudo. |
| `--sim` | Responde "sim" às perguntas (instalar o paru, usar o zsh). |

### O que é detectado na hora

- **Distro**, pelo `/etc/os-release`. Os nomes dos pacotes de cada distro ficam em
  [`pacotes.conf`](pacotes.conf).
- **Tela principal** (a interna do notebook, se houver) e a **escala**, calculada pela
  densidade de pixels.
- **Bateria com limite de carga** (IdeaPad: conservation mode; ThinkPad e outros: limites do
  kernel). Só nesses casos a regra udev é instalada.
- **Leitor de digital**: só com ele o `fprintd` é instalado.
- **Btrfs** na raiz: só assim vêm o snapper e o Btrfs Assistant.
- **Pastas do usuário** (Imagens, Documentos) pelo `xdg-user-dirs`.

Depois de instalar, saia da sessão e entre de novo escolhendo **Umbriel**.

## Atalhos principais

`Super` é a tecla do Windows. **`Super+F1` ou `Super+?` abre a lista de todos os atalhos
ativos, com busca**: ela é lida na hora da configuração do Umbriel, então o que você trocar no
app aparece lá sem editar nada. A colinha fica em `~/Documentos/atalhos-sidera.txt`.

| Tecla | Ação |
|---|---|
| `Ctrl+Espaço` | Launcher (Apps, Arquivos, Área de transferência, Música) |
| `Super` (sozinha) | Visão geral só da área atual |
| `Super+Espaço` | Visão geral de todas as áreas |
| `Super+I` | App Sidera |
| `Super+Shift+Enter` | Menu Sidera no terminal |
| `Super+F1` / `Super+?` | Ajuda: todos os atalhos, com busca |
| `Super+A` | Central de controle |
| `Super+D` | Mostrar a área de trabalho (ou os widgets; escolha no app) |
| `Super+,` | Configurações do Noctalia |
| `Super+V` | Histórico da área de transferência |
| `Alt+Tab` | Alternar entre as janelas da área atual |
| `Super+1` … `7` | Ir direto para a área 1 … 7 |
| `Super+↑` / `Super+↓` | Maximizar / minimizar |
| `Super+←` / `Super+→` | Metade esquerda / direita da tela |
| `Super+Alt+setas` | Focar a janela naquela direção |
| `Super+Ctrl+↑` / `↓` | Área de trabalho anterior / próxima |
| `Super+E` | Arquivos (Luciole) |
| `Ctrl+Alt+T` | Terminal (Kitty) |
| `Super+L` / `Super+S` | Bloquear / suspender |
| `Super+Alt+Espaço` | Trocar o layout do teclado |
| `Print` | Menu de captura: região (com ou sem anotação), tela, janela e gravação de tela |
| `Ctrl+L` (no terminal) | Limpar a tela e mostrar o fastfetch |

No launcher, `←` / `→` trocam de modo e `Enter` abre ou copia.

**Gravação de tela** (Print → Gravar tela, sem áudio, com o áudio do sistema, com o microfone
ou os dois; Print de novo → Parar) usa o [gpu-screen-recorder](https://git.dec05eba.com/gpu-screen-recorder/about/)
e precisa de codificação de vídeo por hardware. No Fedora, a AMD precisa do
`mesa-va-drivers-freeworld` e a Intel do `intel-media-driver`, os dois do
[RPM Fusion](https://rpmfusion.org); sem eles a opção aparece como indisponível, com o motivo.

## App Sidera e menu no terminal

O **app Sidera** (`Super+I`, ou "Sidera" no launcher) é uma janela GTK4/libadwaita com
sete seções:

| Seção | O que ajusta |
|---|---|
| Papel de parede | Clique numa miniatura para aplicar (com fade). |
| Tela de bloqueio | Fundo, com prévia. |
| Banner do launcher | Imagem e recorte, com prévia no formato do banner. |
| Atalhos | Clique na tecla e aperte a nova combinação; conflitos são avisados e a mudança é validada antes de valer. Inclui as teclas Fn e de mídia. |
| Janelas | Borda (espessura, contorno, brilho fixo ou pulsante), cantos, espaço, transparência sem foco, sombra, desfoque, animações (velocidade e tipo ao abrir, fechar e trocar de área) e encaixe: cada borda e canto da tela escolhe o que faz ao arrastar, e cada encaixe pelo teclado (metades, quartos, maximizar, centralizar, voltar) liga e desliga, com a tecla editável. |
| Aparência | Paleta (Sidera, Yuno ou gerada do papel de parede), estilo das áreas, Kitty e launcher. |
| Área de trabalho | Widgets Sistema (CPU e memória), Música, Frase e GIF: cada um liga e desliga, com estilo (vidro com desfoque, fundo sólido ou sem fundo); tamanho da Música (compacto, médio, grande); comportamento com as janelas (atrás, somem com janela maximizada, só no Super+D); editar posição e tamanho na tela. Também a frase, o GIF e o player do launcher. |
| Sistema | Escala da tela e tamanho da interface (com prévia que volta sozinha em 15 s), teclado (layout, repetição, Caps Lock, passo do volume e do brilho, Alt+Tab, Super, Super+D), touchpad e mouse, captura e gravação, bateria, backup e Btrfs Assistant. |

**Importar imagem…** (em Papel de parede, Tela de bloqueio e Banner) abre o seletor de
arquivos do sistema. Se a proporção da imagem não for a do destino (a da tela, ou 2,4:1 no
banner), dá para **recortar** com uma área arrastável e travada na proporção, **preencher**
(corta o excesso pelo centro), **ajustar** (imagem inteira com bordas desfocadas dela mesma)
ou usar como está. O original nunca é alterado: o resultado é uma cópia nova
(`nome-recortada.png`).

![Atalhos no app](capturas/app-atalhos.png)

O **menu no terminal** (`Super+Shift+Enter`, comando `sidera`) tem as mesmas opções em modo
texto (Textual). Como o terminal não recebe a tecla Super, em Atalhos a combinação é digitada
(por exemplo `Super+Shift+K`). Na importação de imagens ele oferece recorte central, ajuste ou "como está".
`sidera-app <seção>` abre o app direto numa seção: `papel`, `bloqueio`, `banner`, `atalhos`,
`janelas`, `aparencia`, `area` ou `sistema`.

## Como restaurar

- **Um ajuste que não ficou bom:** cada ajuste é um commit. Veja com `git log` no clone e
  volte com `git revert <commit>`, depois rode `./instalar.sh --so-configs`.
- **O que existia antes do Sidera:** cada instalação guarda os arquivos substituídos em
  `~/backup-sidera-<data>/`, com os mesmos caminhos a partir da pasta pessoal. Copie de volta
  o que quiser.
- **O sistema todo (Btrfs + snapper):** app Sidera → Sistema → "Criar ponto" antes de mudanças
  grandes. Para voltar, use o Btrfs Assistant (mesma seção) ou `snapper -c root list` e
  `snapper -c root undochange <n>..0`. No Fedora, cada `dnf` também cria um ponto antes e
  depois; no Arch, o `snap-pac` faz o mesmo para o `pacman`.
- **A sessão não abre:** na tela de login escolha outra sessão (GNOME, Plasma…), ou entre no
  console com `Ctrl+Alt+F3` e rode `~/sidera/instalar.sh --so-configs` depois de um
  `git checkout` para uma versão anterior.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `config/` | Noctalia, Umbriel, rofi, Kitty, shell, fontconfig, Qt |
| `estado/` | Camada da interface do Noctalia (widgets da área de trabalho e do bloqueio) |
| `bin/` | App (`sidera-app`), menu (`sidera`), lógica comum (`sidera_comum.py`) e scripts do launcher |
| `imagens/` | Papéis de parede, banner, GIF e avatar criados para o Sidera |
| `sistema/` | Regra udev da bateria e ações do snapper no dnf |
| `pacotes.conf` | Nomes dos pacotes em cada distro |
| `instalar.sh` / `sincronizar.sh` | Instalação, e cópia do estado atual para o repositório |

O repositório guarda marcadores (`@HOME@`, `@IMAGENS@`, `@DOCUMENTOS@`, `@SAIDA@`) no lugar do
que é de cada máquina. O `instalar.sh` troca pelos valores detectados, e o `sincronizar.sh`
faz o caminho inverso.

### Widgets: o que é nativo e o que não existe

Os quatro widgets são do próprio Noctalia. A posição fica guardada em fração da tela
(`~/.config/sidera/widgets.json`), e o `sidera-widgets vigia` (autostart) recoloca os widgets
quando a resolução muda e os esconde quando há janela maximizada, se essa for a escolha. Não
existem no Noctalia 5.8: widget de texto estilo fastfetch (o Sistema usa o monitor nativo),
barra de progresso e fila na Música, e comportamento diferente para cada widget.

### Encaixe de janelas: o que o Umbriel faz

| Recurso | No Umbriel 1.1 | Onde ajustar |
|---|---|---|
| Arrastar até a borda ou o canto (metade, quarto ou maximizar) | Sim, por zona | App → Janelas → Encaixe ao arrastar |
| Metades e quartos pelo teclado | Sim | App → Janelas → Encaixe pelo teclado |
| Maximizar, maximizar sem espaço, tela cheia, minimizar | Sim | idem |
| Centralizar e voltar ao tamanho anterior | Sim | idem |
| Lembrar tamanho e posição de cada app | Não | — |
| Ímã entre janelas, terços, sugerir janela para a metade livre, redimensionar duas juntas | Não | — |

Desligar um encaixe tira o atalho do Sidera; o Umbriel não tem como desativar um atalho do próprio
pacote (por exemplo `Super+M`, maximizar sem espaço).

## Histórico

Só por data; o detalhe de cada mudança está no `git log`.

| Data | Mudança | Como desfazer |
|---|---|---|
| 19/12/2026 | Widgets (etapa C): widget Sistema novo; liga/desliga, estilo e tamanho da Música no app e na TUI; comportamento com as janelas; posição em fração da tela; desfoque no estilo vidro | App → Área de trabalho; ou `git revert` do commit |
| 19/12/2026 | Janelas (etapa B): seção própria no app e na TUI; brilho da borda, contorno, tamanho da sombra, velocidade e tipo das animações; encaixe por zona ao arrastar e pelo teclado, cada um ligável e com tecla editável | App → Janelas; ou `git revert` do commit |
| 19/12/2026 | Atalhos da fase 2 (etapa A): launcher em Ctrl+Espaço, Super sozinho = área atual, app em Super+I, Super+D, ajuda com busca (Super+F1 / Super+?), menu do Print com gravação, Alt+Tab só da área atual, teclas Fn editáveis, passo do volume/brilho, Caps Lock | App → Atalhos e Sistema → Teclas especiais; ou `git revert` do commit |
| 19/12/2026 | Escala da tela e tamanho da interface com prévia; ajustes de janelas, teclado, touchpad, Kitty e launcher no app | App → Sistema / Aparência |

## Licença e créditos

O Sidera (scripts, configurações, app e imagens deste repositório) é distribuído sob a
[licença MIT](LICENSE). As imagens foram geradas para o próprio tema.

O Sidera usa e configura projetos de terceiros, que não estão incluídos aqui e têm as
próprias licenças:

| Projeto | Licença |
|---|---|
| [Noctalia](https://github.com/noctalia-dev/noctalia) (shell) | MIT |
| [Umbriel](https://github.com/noctalia-dev/umbriel) (compositor) e [Luciole](https://github.com/noctalia-dev/luciole) (arquivos) | MIT |
| [rofi](https://github.com/davatorium/rofi) (launcher) | MIT/X11 |
| [Outfit](https://fonts.google.com/specimen/Outfit) (fonte, baixada pelo instalador) | SIL Open Font License 1.1 |
| [JetBrains Mono](https://www.jetbrains.com/lp/mono/) (fonte do terminal) | SIL Open Font License 1.1 |
| [Textual](https://github.com/Textualize/textual), [GTK](https://gtk.org) / [libadwaita](https://gitlab.gnome.org/GNOME/libadwaita) | MIT / LGPL-2.1+ |
