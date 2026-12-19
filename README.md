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

`Super` é a tecla do Windows. `Super+/` mostra todos os atalhos ativos na tela, e a colinha
completa fica em `~/Documentos/atalhos-sidera.txt`.

| Tecla | Ação |
|---|---|
| `Super` (sozinha) | Launcher (Apps, Arquivos, Área de transferência, Música) |
| `Super+Shift+,` | App Sidera |
| `Super+Shift+Enter` | Menu Sidera no terminal |
| `Super+Espaço` | Visão geral das janelas |
| `Super+A` | Central de controle |
| `Super+,` | Configurações do Noctalia |
| `Super+V` | Histórico da área de transferência |
| `Alt+Tab` | Alternar entre janelas |
| `Super+↑` / `Super+↓` | Maximizar / minimizar |
| `Super+←` / `Super+→` | Metade esquerda / direita da tela |
| `Super+Alt+setas` | Focar a janela naquela direção |
| `Super+Ctrl+↑` / `↓` | Área de trabalho anterior / próxima |
| `Super+E` | Arquivos (Luciole) |
| `Ctrl+Alt+T` | Terminal (Kitty) |
| `Super+L` / `Super+S` | Bloquear / suspender |
| `Super+Alt+Espaço` | Trocar o layout do teclado |
| `Print` | Captura de região com anotação |
| `Ctrl+L` (no terminal) | Limpar a tela e mostrar o fastfetch |

No launcher, `←` / `→` trocam de modo e `Enter` abre ou copia.

## App Sidera e menu no terminal

O **app Sidera** (`Super+Shift+,`, ou "Sidera" no launcher) é uma janela GTK4/libadwaita com
sete seções:

| Seção | O que ajusta |
|---|---|
| Papel de parede | Clique numa miniatura para aplicar (com fade). |
| Tela de bloqueio | Fundo, com prévia. |
| Banner do launcher | Imagem e recorte, com prévia no formato do banner. |
| Atalhos | Clique na tecla e aperte a nova combinação; conflitos são avisados e a mudança é validada antes de valer. |
| Aparência | Paleta (Sidera, Yuno ou gerada do papel de parede) e estilo das áreas: pontos, números ou símbolos. |
| Área de trabalho | Frase do widget, GIF e player de música do launcher. |
| Sistema | Layout do teclado, limite da bateria, backup (snapshot + commit) e Btrfs Assistant. |

**Importar imagem…** (em Papel de parede, Tela de bloqueio e Banner) abre o seletor de
arquivos do sistema. Se a proporção da imagem não for a do destino (a da tela, ou 2,4:1 no
banner), dá para **recortar** com uma área arrastável e travada na proporção, **preencher**
(corta o excesso pelo centro), **ajustar** (imagem inteira com bordas desfocadas dela mesma)
ou usar como está. O original nunca é alterado: o resultado é uma cópia nova
(`nome-recortada.png`).

![Atalhos no app](capturas/app-atalhos.png)

O **menu no terminal** (`Super+Shift+Enter`, comando `sidera`) tem as mesmas opções em modo
texto (Textual). Na importação de imagens ele oferece recorte central, ajuste ou "como está".
`sidera-app <seção>` abre o app direto numa seção: `papel`, `bloqueio`, `banner`, `atalhos`,
`aparencia`, `area` ou `sistema`.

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
