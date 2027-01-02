<p align="center">
  <img src="assets/readme/banner.svg" alt="Sidera — um produto EduNasc" width="100%">
</p>

<h3 align="center">✦ O desktop azul-noite que se ajusta pela interface ✦</h3>

<p align="center">
  <img src="https://img.shields.io/badge/Fedora-45-4F8CFF?style=for-the-badge&labelColor=0A0E1A" alt="Fedora Linux 45">
  <img src="https://img.shields.io/badge/Arch-suportado-6C7CFF?style=for-the-badge&labelColor=0A0E1A&logo=archlinux&logoColor=8FB8FF" alt="Arch">
  <img src="https://img.shields.io/badge/Noctalia-5.8-8FB8FF?style=for-the-badge&labelColor=0A0E1A" alt="Noctalia 5.8">
  <img src="https://img.shields.io/badge/Umbriel-1.1-8FB8FF?style=for-the-badge&labelColor=0A0E1A" alt="Umbriel 1.1">
  <img src="https://img.shields.io/badge/Wayland-nativo-4F8CFF?style=for-the-badge&labelColor=0A0E1A&logo=wayland&logoColor=8FB8FF" alt="Wayland">
  <img src="https://img.shields.io/badge/licen%C3%A7a-MIT-DCE6FF?style=for-the-badge&labelColor=0A0E1A" alt="MIT">
</p>

<p align="center">
  <a href="#-comece-em-3-comandos"><b>Instalar</b></a> ·
  <a href="https://sidera.boahost.srv.br/#video"><b>Vídeo</b></a> ·
  <a href="docs/Sidera%20%E2%80%94%20Manual%20t%C3%A9cnico%20e%20guia%20r%C3%A1pido.pdf"><b>Manual (PDF)</b></a> ·
  <a href="docs/Sidera%20%E2%80%94%20Apresenta%C3%A7%C3%A3o%20do%20ecossistema.pdf"><b>Ecossistema (PDF)</b></a> ·
  <a href="docs/guia-rapido.md"><b>Guia rápido</b></a> ·
  <a href="#atalhos-principais"><b>Atalhos</b></a> ·
  <a href="#como-restaurar"><b>Restaurar</b></a> ·
  <a href="#identidade-visual"><b>Marca</b></a>
</p>

<p align="center"><img src="assets/readme/divisoria.svg" width="100%" alt=""></p>

<p align="center"><img src="assets/readme/vesper.webp" width="100%" alt="Vésper, a mascote do Sidera"></p>

# ✦ Sidera

**Sidera** é um ambiente de desktop completo para Linux — azul-noite, minimalista e entregue como
código — montado sobre o shell [Noctalia](https://github.com/noctalia-dev/noctalia) e o compositor
Wayland [Umbriel](https://github.com/noctalia-dev/umbriel). Barra em cápsulas, janelas flutuantes,
7 áreas de trabalho, launcher [rofi](https://github.com/davatorium/rofi) com banner, widgets de
citação, música e GIF, tela de bloqueio com relógio grande, login pelo Noctalia Greeter, Kitty com
zsh + starship e um **app próprio** (com versão de terminal) para ajustar tudo sem editar arquivos.

> [!TIP]
> Cada ajuste feito pelo app é **aplicado, validado, desfeito sozinho se der erro e gravado como um
> commit** no seu clone deste repositório. Escala e atalhos entram como prévia: sem confirmação,
> voltam sozinhos em 15 s.

### ✦ Funcionando, do boot ao bloqueio

<p align="center"><a href="https://sidera.boahost.srv.br/#video"><img src="assets/readme/volta.webp" width="100%" alt="Prévia animada do Sidera: boot com a Vésper, login, terminal, launcher, app Sidera mudando papel de parede, bordas e barra na hora, janelas, temas, música, Constelação e bloqueio"></a></p>

<p align="center"><a href="https://sidera.boahost.srv.br/#video"><b>▶ Ver o vídeo completo, em 1080p</b></a> · <sub>Gravações reais, com um usuário de demonstração</sub></p>

| Área de trabalho | Launcher |
|---|---|
| ![Área de trabalho](capturas/desktop.png) | ![Launcher](capturas/launcher.png) |
| **Tela de bloqueio** (prévia no app) | **App Sidera** |
| ![Tela de bloqueio](capturas/bloqueio.png) | ![App Sidera](capturas/app-papel.png) |

### ✦ Vésper, a mascote

**Vésper** é o rosto do Sidera: cabelo de noite, mecha de luar e a estrela de quatro pontas da marca. Ela vem em
**50 papéis de parede** (2560×1440), por roupa, cenário e data, prontos em *App → Papel de parede* e *Tela de bloqueio*. Para montar os seus, com roupa, cabelo, expressão e movimento: *App → Papéis da Vésper*.

| Vestido | Natal |
|---|---|
| ![Área de trabalho com a Vésper](docs/prints/2026-12-25-vesper-vestido.webp) | ![Vésper no Natal](docs/prints/2026-12-25-vesper-natal.webp) |
| **Cabelo curto** | **Yandere** |
| ![Vésper de cabelo curto](docs/prints/2026-12-25-vesper-cabelo-curto.webp) | ![Vésper Yandere](docs/prints/2026-12-25-vesper-yandere.webp) |

<details><summary><b>Ver os papéis de parede do elenco</b></summary>

![Os 18 papéis de parede da Vésper](assets/readme/vesper-papeis.webp)

</details>

Você escolhe onde ela aparece, ou deixa só a estrela: **App → Mascote**.

### ✦ Em números

| 395 | 24 | 15 s | 1 commit |
|:---:|:---:|:---:|:---:|
| ajustes pela interface | seções no app (e na TUI) | de prévia com volta automática | por mudança, com `git revert` |

### ✦ Comece em 3 comandos

```sh
sudo dnf install -y git
git clone https://github.com/sideralinux/sidera.git ~/sidera
~/sidera/instalar-sidera.sh
```

Não precisa de conta no GitHub. Num Fedora limpo, o `instalar-sidera.sh` faz tudo de uma vez, sem perguntas: snapshot
antes, RPM Fusion, Terra, Flathub, `dnf upgrade`, ffmpeg completo e driver de vídeo (troca os pacotes do
Fedora que conflitam), dependências, Noctalia, Umbriel, greeter, app + TUI, configs, fontes, rofi, zsh
como shell, ajudante root, o [Sidera Música](https://github.com/sideralinux/sidera-music) (app e versão de terminal,
comando `sm`) e a Vésper no terminal ao abrir e no `Ctrl+L`. Pode rodar de novo; registro em `~/.local/state/sidera/`.
No fim, aplica a tela de boot do Sidera (Órbita, com a Vésper); para manter a sua, use `--sem-boot`.
Opções: `--dry-run`, `--sem-greeter`, `--sem-musica`, `--sem-vesper-fetch`, `--sem-atualizar`, `--sem-boot`. Outras distros: `./instalar.sh`.

**Já tem o Sidera instalado?** Atualize só o Sidera Música e a Vésper do terminal, sem mexer nas suas configurações:

```sh
cd ~/sidera && git pull && ./instalar-sidera.sh --so-programas
```

Depois, reinicie e entre escolhendo **Umbriel**. Detalhes por distro em [Instalação](#instalação).

## Sumário

- [Documentação](#documentação)
- [Instalação](#instalação)
- [Atalhos principais](#atalhos-principais)
- [App Sidera e menu no terminal](#app-sidera-e-menu-no-terminal)
- [Como restaurar](#como-restaurar)
- [Estrutura](#estrutura)
- [Histórico](#histórico)
- [Identidade visual](#identidade-visual)
- [Licença e créditos](#licença-e-créditos)
- [Atualizações](#atualizações)
- [Sobre o sistema e foto do perfil](#sobre-o-sistema-e-foto-do-perfil)

## Documentação

<table>
<tr>
<td width="96" align="center"><img src="assets/marca/Sidera/Icone-app/sidera-icone-64.png" width="56" alt=""></td>
<td>

**[Sidera — Manual técnico e guia rápido (PDF)](docs/Sidera%20%E2%80%94%20Manual%20t%C3%A9cnico%20e%20guia%20r%C3%A1pido.pdf)** · `SID-MAN-001` v2.8<br>
24 páginas em padrão corporativo: controle do documento, resumo executivo, **guia rápido de operação**
(ferramentas, atalhos, tarefas, socorro) e **referência técnica** (arquitetura, componentes, mapa de
arquivos, gestão de configuração, implantação, segurança e PAM, níveis de recuperação, diagnóstico,
limitações conhecidas, glossário). Gerado por `ferramentas/guia-pdf/manual.py`.

</td>
</tr>
</table>

O mesmo texto em Markdown está aqui (pasta [`docs/`](docs/)) e na **Ajuda** do app (offline,
`Super+I` → Ajuda; no menu de terminal, item Ajuda).

| Guia | Para quê |
|---|---|
| [Apresentação do ecossistema (PDF)](docs/Sidera%20%E2%80%94%20Apresenta%C3%A7%C3%A3o%20do%20ecossistema.pdf) | 22 telas com todas as peças: Sidera, Música, Galeria, Constelação, Vésper, boot, pacotes e ISO; o que funciona e o que falta |
| [Guia rápido](docs/guia-rapido.md) | Uma página: atalhos principais e as tarefas mais comuns |
| [Guia de uso](docs/guia-de-uso.md) | Como usar e ajustar tudo pela interface; desfazer e recuperar |
| [Vésper no terminal](docs/vesper-fetch.md) · [PDF](docs/Sidera%20%E2%80%94%20V%C3%A9sper%20no%20terminal.pdf) | Ativar, desativar e mudar a Vésper ao abrir o terminal e no Ctrl+L |
| [Sidera Música no terminal](https://github.com/sideralinux/sidera-music/blob/main/docs/manual-sidera-musica-tui.md) · [PDF](https://github.com/sideralinux/sidera-music/blob/main/docs/Sidera%20M%C3%BAsica%20%E2%80%94%20Manual%20da%20vers%C3%A3o%20de%20terminal.pdf) | Player no terminal (`sm`): teclas, layouts, playlists, letra e som |
| [O Sidera em pacotes (RPM)](docs/pacotes-rpm.md) | Gerar, instalar em outro Fedora e como funciona |
| [Avaliação da ISO](docs/avaliacao-iso.md) | O que falta para o Sidera virar um sistema instalável |
| [ISO e tela de boot](iso/README.md) | Como gerar e testar a ISO, e o tema de boot Órbita |
| [Constelação](constelacao/README.md) | O monitor de sistema, em janela e no terminal: uso, teclas e RPM |
| [Todas as opções](docs/opcoes.md) | As 395 opções do app, com valores e padrão |
| [Melhorias de 25/12/2026](docs/melhorias-2026-12-25.md) | Análise da interface, o que mudou e o que foi testado |
| [Referência técnica](docs/referencia-tecnica.md) | Arquitetura, arquivos, app e TUI, segurança e recuperação, instalação, o que não muda pela interface |

[Telas](docs/telas.md): prints de cada tela (desktop, launcher em cada modo, visão geral, Central,
cada seção do app). Os de cada mudança (antes/depois) ficam em [`docs/prints/`](docs/prints/).

<p align="center"><img src="assets/readme/divisoria.svg" width="100%" alt=""></p>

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
git clone https://github.com/sideralinux/sidera.git ~/sidera
cd ~/sidera && ./instalar.sh
```

Usa o `dnf`, habilita o repositório [Terra](https://terra.fyralabs.com) (de onde vêm o
Noctalia, o Umbriel, o Luciole e as Nerd Fonts) e o Flathub completo, sem o filtro do Fedora.

Antes de instalar, confere o que já está no sistema e só baixa o que falta. O que não existir
nos repositórios habilitados (por nome ou como "fornecido por") é procurado na internet: Terra,
RPM Fusion free e nonfree, e projetos do [COPR](https://copr.fedorainfracloud.org), conferindo
se o pacote existe mesmo para a sua versão do Fedora e arquitetura. O instalador lista as fontes
e pergunta de qual puxar (0 = pular); nada externo é habilitado sem você escolher. O driver de
vídeo da gravação de tela entra assim: AMD → `mesa-va-drivers-freeworld` (RPM Fusion free),
Intel → `intel-media-driver` (RPM Fusion nonfree; troca o pacote em conflito só se você aceitar).
Para só saber onde um pacote existe, sem mudar nada: `./instalar.sh --procurar <pacote…>`.

**Por pacotes (RPM), no Fedora 45:** os pacotes prontos estão no Release
[Sidera 1.1.1](https://github.com/sideralinux/sidera/releases/tag/sidera-v1.1.1), em nove línguas, com o Constelação 0.3.0:

```sh
mkdir -p ~/sidera-rpm && cd ~/sidera-rpm
curl -fL --remote-name-all "https://github.com/sideralinux/sidera/releases/download/sidera-v1.1.1/{SHA256SUMS,sidera-1.1.1-1.fc45.noarch.rpm,sidera-papeis-1.1.1-1.fc45.noarch.rpm,sidera-arte-vesper-1.1.1-1.fc45.noarch.rpm,constelacao-0.3.0-1.fc45.noarch.rpm}"
sha256sum -c --ignore-missing SHA256SUMS
sudo dnf install --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
sudo rpm --import $(rpm -ql terra-gpg-keys | grep 'terra45$')
sudo dnf install ./sidera-1.1.1-*.rpm ./sidera-papeis-1.1.1-*.rpm ./sidera-arte-vesper-1.1.1-*.rpm ./constelacao-0.3.0-*.rpm
```

A linha `rpm --import` é necessária desde 31/12/2026: o Terra mudou a chave de pasta e, sem ela, o `dnf` para com
“cannot open file … RPM-GPG-KEY-terra45”.

Depois, escolha **Sidera** na tela de login. O que cada pacote traz, como
atualizar e como gerar os seus: [O Sidera em pacotes](docs/pacotes-rpm.md).

### Arch Linux (e derivados)

```sh
sudo pacman -S --needed git
git clone https://github.com/sideralinux/sidera.git ~/sidera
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
| `--ferramentas` | Só liga `~/.local/bin` às ferramentas do repositório (links para `bin/`, com backup do que existir). O código vive no repositório; a instalação completa já faz isso. |
| `--sim` | Responde "sim" às perguntas (instalar o paru, usar o zsh). |
| `--externos` | Fedora: puxa de repositórios externos sem perguntar (a primeira fonte achada: Terra/RPM Fusion antes do COPR). |
| `--sem-externos` | Fedora: nunca habilita repositório externo; o que faltar vai para "instalar manualmente". |
| `--sem-codecs` | Não liga o RPM Fusion nem instala o ffmpeg completo e o driver de vídeo. Alguns codecs têm patente em certos países. Vale também no `instalar-sidera.sh`. |
| `--greeter` | Troca a tela de login (GDM, SDDM…) pelo Noctalia Greeter sem perguntar. O gerenciador antigo só é desativado; vale no próximo boot. Volta: Ctrl+Alt+F3 → `sudo systemctl disable greetd && sudo systemctl enable --force gdm`. |
| `--sem-greeter` | Mantém a tela de login atual. Sem nenhuma das duas, o instalador pergunta. |
| `--sem-boot` | Fedora: não aplica a tela de boot do Sidera. Sem a opção, ela é aplicada; o initramfs anterior fica guardado e os kernels antigos não mudam. Volta: App → Sistema → Tela de boot, ou `./desinstalar.sh`. |
| `--procurar <pacote…>` | Fedora: só mostra onde cada pacote existe (instalado, repositórios habilitados, Terra, RPM Fusion, COPR). |
| `--sem-firefox` | Não liga a página inicial do Sidera no Firefox (sem a opção, pergunta; instala o autoconfig com sudo). |

Para desfazer: `./desinstalar.sh` (com `--dry-run` e `--sim`). Hoje ele devolve o Firefox à nova aba e à página
inicial padrão e a tela de boot anterior; o resto do tema volta pelo backup `~/backup-sidera-<data>` e pelo git.

### O que é detectado na hora

- **Distro**, pelo `/etc/os-release`. Os nomes dos pacotes de cada distro ficam em
  [`pacotes.conf`](pacotes.conf). Inclui o Firefox da distro (menos com `--sem-firefox`) e o que gera
  os PDFs da documentação (`markdown-it-py`, WebKitGTK 6, poppler).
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
| `Ctrl+Shift+Esc` | Constelação, o monitor de sistema |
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
| `Print` | Captura: congela a tela, área/tela/janela, foto ou vídeo, `Enter` captura (de novo, durante a gravação: para) |
| `Super+Print` | Gravar a tela inteira direto (de novo: para) |
| `Ctrl+L` (no terminal) | Limpar a tela e mostrar o fastfetch |
| Mouse no canto superior esquerdo | Visão geral de todas as áreas (em 200 ms; ajustável em App → Janelas) |

No launcher, `←` / `→` trocam de modo e `Enter` abre ou copia.

**Captura** (`Print`): a tela congela com uma barra de vidro embaixo: Área, Tela ou Janela, Foto ou
Vídeo, áudio, cursor; `Enter` captura. Foto vai para a área de transferência e `~/Imagens/Capturas`,
com aviso (Abrir, Pasta, Editar). Feita em GTK4 + `gtk4-layer-shell`.

**Gravação de tela** (Print → Vídeo, sem áudio, com o áudio do sistema, com o microfone
ou os dois; Print de novo ou o ■ ao lado do relógio → Parar) usa o [gpu-screen-recorder](https://git.dec05eba.com/gpu-screen-recorder/about/)
e precisa de codificação de vídeo por hardware. No Fedora, a AMD precisa do
`mesa-va-drivers-freeworld` e a Intel do `intel-media-driver`, os dois do
[RPM Fusion](https://rpmfusion.org); o `instalar.sh` detecta a placa de vídeo e oferece o driver.
Sem ele a opção aparece como indisponível, com o motivo. Comandos manuais testados no Fedora 45
(AMD: `install`, não `swap`) no comentário do `pacotes.conf`.
Microfone estourado na gravação = ganho alto demais: baixe o volume de entrada no painel de áudio
do Noctalia (no ThinkPad L14 AMD, 100% chega a +30 dB e satura; uns 35% ficam limpos).

## App Sidera e menu no terminal

O **app Sidera** (`Super+I`, o botão ⚙ da barra com clique direito, ou "Sidera" no launcher) é
uma janela GTK4/libadwaita. **Cada ajuste vale na hora**, e o aviso embaixo tem **Desfazer** por
alguns segundos; escala, tamanho da interface e **atalhos** são prévias que **voltam sozinhas em
15 s** sem confirmação. **`Ctrl+F`** busca qualquer opção (e atalho) em qualquer seção e leva até
ela. Cada opção tem uma explicação curta, e o ícone ⓘ de cada grupo abre a **Ajuda** offline no
ponto certo. Os ajustes finos ficam em **Mais opções**, no fim de cada grupo, e a seta ↶ volta ao padrão.

| Seção | O que ajusta |
|---|---|
| Papel de parede | Clique numa miniatura para aplicar (com fade). |
| Tela de bloqueio | Fundo, com prévia. |
| Banner do launcher | Imagem e recorte, com prévia no formato do banner. |
| Aparência | Estilos prontos (Sidera, Vidro, Macio, Foco, Leve), paleta e estilo das áreas. |
| Tela e escala | Escala da tela e tamanho da interface (prévia de 15 s). |
| Barra e dock | Altura, texto, cápsulas, margens, relógio, posição, esconder sozinha; itens de cada lado; dock opcional. |
| Animações | Velocidade, mola, abrir, fechar, trocar de área, cada movimento em separado e a visão geral. |
| Painéis e avisos | Fundo, cantos e velocidade dos painéis; avisos de volume, brilho e teclas; Alt+Tab. |
| Mouse e gestos | Touchpad, mouse, gestos de 3 e 4 dedos, cursor e cantos quentes. |
| Launcher | Largura, fonte, itens visíveis, colunas, ícones, cantos e altura do banner; modos e ordem. |
| Janelas | Borda, cantos, espaço, transparência, escurecer, barra de título, brilho, vidro, sombra, foco e encaixe (arrastando e pelo teclado). |
| Widgets | Sistema (CPU e memória), Música, Frase e GIF: liga/desliga, estilo (vidro, sólido, sem fundo), tamanho da Música, comportamento com as janelas, posição e tamanho na tela; texto da frase, GIF e player do launcher. |
| Notificações e Central | Posição, tempo na tela, largura, quantas ao mesmo tempo, nome do app, botões, som; Central de controle: largura, barra lateral, botão de sessão, visualizador. |
| Terminal e shell | Kitty: fonte, tamanho, opacidade, espaço interno, cursor, histórico. zsh: fastfetch ao abrir janela ou aba, Ctrl+L com ou sem fastfetch, prompt (o EDU BLUE ou um preset do starship). |
| Captura | Foto: pasta, PNG ou JPG (qualidade), copiar, salvar, aviso com miniatura, cursor, menu antigo. Vídeo: pasta, áudio padrão, quadros, qualidade. Atalhos do Print. |
| Atalhos | Clique na tecla e aperte a nova combinação; conflitos são avisados, a mudança é validada e vale como prévia de 15 s. Inclui as teclas Fn e de mídia. |
| Atualizações | Segurança, Sistema, Noctalia, Sidera e Aplicativos, cada uma Automática, Avisar ou Desligada; aviso com botões, ícone na barra e kernel só ao reiniciar |
| Navegador | Página inicial do Sidera no Firefox (nova aba e janela nova): ligar/desligar, fundo e avatar (com as cores tiradas da imagem), abrir o ⚙ da página (cores, layout, textos, busca, backup em JSON). |
| Sistema | Teclado (layout, modelo ABNT2, teclados conhecidos, repetição, Caps Lock, passo do volume e do brilho, Alt+Tab, Super, Super+D), touchpad e mouse, bateria, tela de boot, backup e Btrfs Assistant. |
| Sobre e diagnóstico | Versões (Noctalia, Umbriel, rofi, Kitty…), validar tudo, registros, exportar relatório sem dados pessoais, restaurar o último estado que funcionou; perfis por notebook (salvar, exportar, importar). |
| Ajuda | O que cada opção faz, offline. |

**Botão do Sidera na barra** (ícone ⚙ ao lado do layout do teclado; é um `custom_button` nativo
do Noctalia): clique abre as ações rápidas (papel de parede, paleta, escala com prévia, editar e
concluir os widgets, abrir o app, ajuda); clique direito abre o app.

**Perfis por notebook:** o modelo é lido do DMI (`/sys/class/dmi/id`). No login, se o SSD foi
para outro notebook, o Sidera guarda o perfil do anterior e aplica o do modelo atual, se existir
(`~/.config/sidera/perfis/<modelo>.json`). Exportar gera um arquivo `.json` único; importar
aplica parte por parte, com a mesma validação do app.

**Depois de atualizar o Noctalia ou o Umbriel:** no login o Sidera valida a configuração. Se
está tudo certo, marca o commit atual como "último funcionando"; se algo quebrou, mostra uma
notificação com **Restaurar último funcionando** (as configs voltam às desse commit, com backup
do que for substituído) e **Abrir diagnóstico**.

**Importar imagem…** (em Papel de parede, Tela de bloqueio e Banner) abre o seletor de
arquivos do sistema. Se a proporção da imagem não for a do destino (a da tela, ou 2,4:1 no
banner), dá para **recortar** com uma área arrastável e travada na proporção, **preencher**
(corta o excesso pelo centro), **ajustar** (imagem inteira com bordas desfocadas dela mesma)
ou usar como está. O original nunca é alterado: o resultado é uma cópia nova
(`nome-recortada.png`).

![Atalhos no app](capturas/app-atalhos.png)

O **menu no terminal** (`Super+Shift+Enter`, comando `sidera`) tem as mesmas opções em modo
texto (Textual), incluindo a busca (`/`), a ajuda, os perfis e o diagnóstico. Os ajustes têm
Aplicar e Desfazer. Como o terminal não recebe a tecla Super, em Atalhos a combinação é digitada
(por exemplo `Super+Shift+K`). Na importação de imagens ele oferece recorte central, ajuste ou "como está".
`sidera-app <seção>` abre o app direto numa seção: `papel`, `bloqueio`, `banner`, `aparencia`,
`tela`, `barra`, `launcher`, `janelas`, `widgets`, `notificacoes`, `terminal`, `atalhos`,
`sistema`, `sobre` ou `ajuda`.

## Como restaurar

- **O que acabou de mudar no app:** "Desfazer" no aviso embaixo (alguns segundos).
- **Uma atualização do Noctalia/Umbriel quebrou algo:** a notificação do login, ou App → Sobre e
  diagnóstico → Restaurar último funcionando.
- **Um ajuste que não ficou bom:** cada ajuste é um commit. Veja com `git log` no clone e
  volte com `git revert <commit>`, depois rode `./instalar.sh --so-configs`. Código volta sozinho: as
  ferramentas em `~/.local/bin` são links para o repositório.
- **O que existia antes do Sidera:** cada instalação guarda os arquivos substituídos em
  `~/backup-sidera-<data>/`, com os mesmos caminhos a partir da pasta pessoal. Copie de volta
  o que quiser.
- **O sistema todo (Btrfs + snapper):** app Sidera → Sistema → "Criar ponto" antes de mudanças
  grandes. Para voltar, use o Btrfs Assistant (mesma seção) ou `snapper -c root list` e
  `snapper -c root undochange <n>..0`. No Fedora, cada `dnf` também cria um ponto antes e
  depois; no Arch, o `snap-pac` faz o mesmo para o `pacman`.
- **A sessão não abre:** na tela de login escolha outra sessão (GNOME, Plasma…), ou entre no
  console com `Ctrl+Alt+F3` e rode `instalar.sh --so-configs` na pasta do repositório (`~/sidera`, ou a linha `REPO` de `~/.config/sidera/instalacao.conf`) depois de um
  `git checkout` para uma versão anterior.

## Estrutura

| Pasta | Conteúdo |
|---|---|
| `config/` | Noctalia, Umbriel, rofi, Kitty, shell, fontconfig, Qt |
| `estado/` | Camada da interface do Noctalia (widgets da área de trabalho e do bloqueio) |
| `bin/` | App (`sidera-app`), menu (`sidera`), lógica comum (`sidera_comum.py`) e scripts do launcher |
| `bin/idiomas/` | Dicionários das outras línguas (um JSON por língua); `ferramentas/idiomas.py` mostra o que falta |
| `imagens/` | Papéis de parede, banner, GIF e avatar criados para o Sidera |
| `sistema/` | Regra udev da bateria, ações do snapper no dnf, ajudante da digital e o autoconfig do Firefox (`sistema/firefox/`) |
| `paginas/nova-aba/` | Página inicial do navegador, Firefox e Zen (HTML, CSS, JS, estilos e a fonte Outfit) · [guia](docs/pagina-inicial.md) |
| `constelacao/` | Constelação, o monitor de sistema; também tem RPM próprio |
| `pacotes.conf` | Nomes dos pacotes em cada distro |
| `instalar.sh` / `sincronizar.sh` / `desinstalar.sh` | Instalação, cópia das configurações atuais para o repositório (nunca código) e desinstalação |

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

Só por data; o detalhe de cada mudança está no `git log`. Prints em `docs/prints/<data>-<etapa>-*`.

| Data | Mudança | Onde na interface | Como desfazer | Commit | Prints |
|---|---|---|---|---|---|
| 02/01/2027 | Aparência Nanquim, **ainda não publicada**: página de mangá em preto e branco ou colorida, com barra, papéis em faixas, janela de música, bloqueio em quadros e equalizador do sistema. A Sidera continua sendo a de fábrica | App → Aparência → Estilo; App → Som; App → Tela de bloqueio; TUI → Estilo, Som | App → Aparência → Estilo → Sidera | — | — |
| 02/01/2027 | Sidera 1.6.0, **ainda não publicado**: Atualizações também na pasta clonada, serviço do Fedora ligado por um botão e escolha da versão do Sidera | App → Atualizações | `sistema/atualizacoes/ligar.sh desligar` ou `./desinstalar.sh` | [Pacotes](docs/pacotes-rpm.md) | — |
| 01/01/2027 | Sidera 1.5.1 em pacotes separados, **ainda não publicado**: atualizações numa tela só, ponto de restauração, Verificar e reparar, escolha da mascote e só codecs livres | App → Atualizações; App → Mascote | `sudo dnf downgrade` para a versão anterior | [Pacotes](docs/pacotes-rpm.md) | — |
| 01/01/2027 | Pacotes RPM 1.1.1 e Sidera Música 1.4.1, com as licenças de todos os projetos e a paleta Sidera Rosa | [Release](https://github.com/sideralinux/sidera/releases/tag/sidera-v1.1.1); [Sidera Música](https://github.com/sideralinux/sidera-music/releases/tag/v1.4.1) | `sudo dnf downgrade` com os RPMs da 1.1.0 | — | — |
| 01/01/2027 | Licenças e privacidade no app e na TUI, lista de projetos de terceiros, aviso de Fedora Remix e `--sem-codecs` nos instaladores | App → Sobre e diagnóstico; TUI → Sobre e diagnóstico | `git revert` do commit | — | — |
| 01/01/2027 | Paleta opcional renomeada para Sidera Rosa (quem usava a antiga continua com ela, no nome novo) e licença da arte da Vésper explicada em `LICENCA-ARTE` e nos pacotes | App → Aparência; TUI → Aparência | `git revert` do commit | — | — |
| 01/01/2027 | Pacotes RPM 1.1.0: nove línguas, Atualizações, Zen e estilos da página inicial, com o Constelação 0.3.0 | [Release](https://github.com/sideralinux/sidera/releases/tag/sidera-v1.1.0); [instruções](docs/pacotes-rpm.md) | `sudo dnf downgrade` com os RPMs da 1.0.9 | — | — |
| 01/01/2027 | Constelação 0.3.0 em RPM e Sidera Música 1.4.0 no `instalar-sidera.sh` (com a versão de terminal 1.3.0), os dois em nove línguas | [Constelação](https://github.com/sideralinux/sidera/releases/tag/constelacao-v0.3.0); [Sidera Música](https://github.com/sideralinux/sidera-music/releases/tag/v1.4.0) | `sudo dnf downgrade` com o RPM anterior | — | — |
| 01/01/2027 | Instalação nova: os instaladores e as instruções importam a chave do Terra, que mudou de pasta em 31/12 e fazia o `dnf` parar. Manual técnico 2.9 e apresentação em PDF com os pacotes 1.1.0 | `instalar.sh` · `instalar-sidera.sh` · `docs/` | `git revert` do commit | — | — |
| 31/12/2026 | Mais línguas: francês, alemão, italiano, chinês simplificado, japonês e russo, em todos os programas. Os textos desenhados na tela da digital também passam a ser traduzidos | App → Sistema → Idioma; TUI → Idioma dos programas do Sidera | Escolher Português | — | — |
| 31/12/2026 | Outras línguas: o resto dos textos do sistema em inglês e espanhol, com os três guias da Ajuda inteiros (no app e na TUI) e os avisos de cada ajuste. | App → Sistema → Idioma; TUI → Idioma dos programas do Sidera | Escolher Português | 057d6d5 | — |
| 31/12/2026 | Outras línguas: módulo `sidera_lingua.py` com inglês e espanhol no app, na TUI, na Ajuda e no Constelação. O que não tiver tradução aparece em português. Língua nova: `ferramentas/idiomas.py nova fr Français` | App → Sistema → Idioma; TUI → Idioma dos programas do Sidera | Escolher Português | 1ab373c | — |
| 28/12/2026 | Demonstração do Sidera no navegador, no site: boot, login, área de trabalho, app Sidera, Música, Arquivos, Terminal e Constelação, com tour da Vésper. Publicada desativada | Painel do site → Demonstração | Painel do site → Demonstração → Desativar | — | — |
| 27/12/2026 | Papéis animados: escolher se param ou continuam com janela na frente (parar, continuar menos em tela cheia, continuar sempre); vale para o vídeo e para a animação da Vésper | App e TUI → Papéis animados → Com janela na frente | Parar | 25d111f | — |
| 27/12/2026 | Papéis animados ganhou seção própria; na barra lateral do app, "Notificações e Central" virou "Notificações", que cabe ao lado da barra de rolagem | App e TUI → Papéis animados | `git revert` do commit | 74912fe | — |
| 27/12/2026 | Vídeo como papel de parede, em repetição, com som opcional; pausa com a tela coberta, bloqueada ou na bateria. Correção: monitor ligado com a animação rodando também passa a animar | App e TUI → Papéis animados | Vídeo → Nenhum | 20d1be4 | — |
| 27/12/2026 | Sidera ISO edita e envia: nome da edição, papel de parede, teclado, fuso, arquivos e comandos; receitas guardadas; envio para nuvem (OneDrive, Google Drive, Dropbox, MEGA, S3…), servidor ou disco externo, ou só neste PC | Menu → Sidera ISO → Editar e Nuvem; [como usar](iso/README.md) | `git revert` do commit | — | [app](docs/prints/2026-12-27-sidera-iso.webp) |
| 27/12/2026 | Atualizações: pacotes do Fedora por grupo e com notas, só segurança, apps Flatpak, firmware, versão nova do Fedora, instalar ao reiniciar ou na hora, histórico e aviso opcional | App → Atualizações; menu → Atualizações; TUI → Atualizações | `git revert` do commit | — | [app](docs/prints/2026-12-27-atualizacoes.webp) |
| 27/12/2026 | Zen Browser no app Sidera: navegador padrão, cores, fonte, lateral, vidro e cantos, estilos da página, perfis com troca à mão, por horário ou pela área, exportar e importar, reiniciar para aplicar e restaurar o original | App → Navegador; TUI → Navegador: Zen | `git revert` do commit; App → Navegador → Restaurar o Zen original | — | — |
| 27/12/2026 | Vídeo do sistema funcionando no README, com prévia animada e link para o site | [Vídeo](https://sidera.boahost.srv.br/#video) | `git revert` do commit | — | — |
| 27/12/2026 | Launcher: a foto de perfil no banner ficou redonda, com o anel azul da Central (a cor segue a paleta) | A foto troca em App → Sistema → Foto do perfil; TUI → Foto do perfil | `git revert` do commit | 63bfc47 | — |
| 27/12/2026 | Tudo da Vésper que o Sidera usa agora vem no repositório: a arte dos Papéis (`papeis/arte`), o gerador dos papéis prontos e a Vésper no terminal (`vesper-fetch/`). Instala só com `git clone`, sem conta no GitHub. Os botões da Vésper que conversa só entram em quem tem esse programa | `instalar-sidera.sh`; App → Papéis da Vésper; App → Terminal | `git revert` do commit | — | — |
| 26/12/2026 | Correção: trocar o estilo da tela de bloqueio para Constelação (ou mudar Vésper e botões) voltou a funcionar | App → Tela de bloqueio → Estilo; TUI → Tela de bloqueio | `git revert` do commit | a60cde6 | — |
| 26/12/2026 | Programa Sidera ISO: escolher as peças e os programas a mais, gerar, comparar versões, testar na máquina virtual e mandar para o pendrive | Menu → Sidera ISO (depois de `iso/sidera-iso atalho`); [como usar](iso/README.md) | `git revert -m 1` do commit | 5b1c948 | — |
| 26/12/2026 | Perfis do Zen: espaços com contas, atalhos e estilo próprios, com troca à mão, por horário ou pela área de trabalho; atalho para abrir o Zen já pronto para buscar | `Ctrl+Alt+G`; `sidera_zen_perfis.py` | `git revert` do commit | | |
| 26/12/2026 | Página inicial em estilos (Elegante, Minimalista, Completo, Meu, Constelação, Órbita, Visual novel, Diário, Trabalho, Terminal e Yandere): cada módulo liga, move e muda de tamanho na própria página, com desfazer; Vésper, céu do Sidera ou papel de parede atual; cores do tema. Zen Browser: janela de vidro, lateral que some sozinha | Página → ✦ (estilos), ✎ (editar), ⚙; `~/.config/sidera/zen.conf` | `git revert` do commit; `python3 bin/sidera_zen.py restaurar` | cb8d2aa | |
| 26/12/2026 | Manual técnico 2.8 em PDF (24 páginas): Papéis da Vésper, Constelação e pacotes RPM; inventário, arquivos e limitações revistos | [PDF](docs/Sidera%20%E2%80%94%20Manual%20t%C3%A9cnico%20e%20guia%20r%C3%A1pido.pdf); `ferramentas/guia-pdf/manual.py` | `git revert` do commit | e0b04fd | — |
| 26/12/2026 | Apresentação do ecossistema em PDF atualizada e publicada no repositório (22 telas): entram o Constelação, os Papéis da Vésper e os pacotes 1.0.9 | [PDF](docs/Sidera%20%E2%80%94%20Apresenta%C3%A7%C3%A3o%20do%20ecossistema.pdf); `ferramentas/guia-pdf/ecossistema.py` | `git revert` do commit | 62c7912 | [Constelação](docs/prints/2026-12-26-constelacao-visao-geral.webp) |
| 26/12/2026 | Pacotes RPM publicados no Release Sidera 1.0.9, com os Papéis da Vésper e o Constelação 0.2.0 | [Release](https://github.com/sideralinux/sidera/releases/tag/sidera-v1.0.9); [Instalação](#fedora) | `sudo dnf remove sidera constelacao` | 8068005 | — |
| 26/12/2026 | Constelação 0.2.0: o desenho é o notebook de verdade, com a marca e o lugar de cada peça; atalho, entrada no app e na TUI, instalador e ISO | `Ctrl+Shift+Esc`; App → Sistema → Constelação; TUI → Constelação | `git revert` do commit | 7069d6b | [janela](constelacao/capturas/janela-visao-geral.webp) |
| 26/12/2026 | Papéis da Vésper: seis modelos, modo livre por camadas e Meus; cabelo longo ou curto; uso na área de trabalho e no bloqueio; animação em camada própria e troca automática por data, roupa ou horário (desligadas de fábrica); pacote `sidera-arte-vesper` | App → Papéis da Vésper; TUI → Papéis da Vésper | Voltar área de trabalho; Voltar bloqueio; Movimento → Parado | dab05d4 | [movimento](docs/prints/2026-12-26-papeis-movimento-app.webp) |
| 26/12/2026 | Constelação 0.1.0, o monitor de sistema do Sidera, em janela e no terminal, com a Vésper; RPM próprio | `constelacao/instalar.sh`; depois, menu → Constelação | `constelacao/instalar.sh --remover` | dfb2181 | [janela](constelacao/capturas/janela-visao-geral.webp), [terminal](constelacao/capturas/terminal-visao-geral.webp) |
| 26/12/2026 | Banner do launcher com posição livre: arrastar a moldura para qualquer ponto, zoom pelos cantos, setas e + / − no teclado; na TUI, em % | App → Banner do launcher → Livre; TUI → Banner do launcher | `git revert` do commit | a718708 | [banner](docs/prints/2026-12-26-banner-livre.webp) |
| 26/12/2026 | Apresentação do ecossistema em PDF 16:9 (19 telas): Sidera, Música, Galeria, Vésper, tela de boot, instalação e estado de cada peça | `ferramentas/guia-pdf/ecossistema.py` | `git revert` do commit | f98daf1 | [boot](docs/prints/2026-12-26-boot-ligar.webp) |
| 26/12/2026 | Manual do Sidera Música no terminal em PDF (`SID-MUS-001`) e manual técnico 2.7, com o instalador completo, o Sidera Música e o `sm` | `docs/`; App → Ajuda | `git revert` do commit | ad5bbf7 | — |
| 26/12/2026 | O `instalar-sidera.sh` instala o Sidera Música 1.3.2 em RPM, com a versão de terminal 1.2.0 (`sm`), no lugar da AppImage 1.2.0, e a Vésper no terminal, já ligada; arquivos conferidos por sha256; `--so-programas` atualiza só os dois; cursor do Kitty com rastro | Launcher → Sidera Música; terminal: `sm`; App → Terminal e shell | `sudo dnf remove sidera-musica`; `vesper-fetch original`; `git revert` do commit | ec80838 | — |
| 26/12/2026 | Vésper como mascote no app, na TUI, na Galeria vazia e na capa dos PDFs; manual 2.6 | App → Sobre e diagnóstico; Sidera Galeria | `git revert` do commit | 04196b9 | [app](docs/prints/2026-12-26-mascote-app-sobre.webp), [Galeria](docs/prints/2026-12-26-mascote-galeria.webp) |
| 26/12/2026 | Vésper no terminal: animação contínua no GIF e no ASCII, ou parar depois de N segundos; manual 2.5 | App → Terminal e shell; TUI → Shell | ↶ na opção ou `git revert` do commit | c2bef5b | [app](docs/prints/2026-12-26-vesper-terminal-app.webp) |
| 26/12/2026 | Vésper no terminal: escolha entre Vésper, Fastfetch ou nada, ao abrir e no Ctrl+L; [guia](docs/vesper-fetch.md) e PDF; manual 2.4 | App → Terminal e shell; TUI → Shell | ↶ na opção ou `git revert` do commit | a1a68e5 | [app](docs/prints/2026-12-26-vesper-terminal-app.webp) |
| 26/12/2026 | O Kitty respeita a escolha do `vesper-fetch` ao abrir: com Vésper ou nada, o Fastfetch antigo não aparece antes | `vesper-fetch menu` | `vesper-fetch original` ou `git revert` do commit | d5b6332 | — |
| 26/12/2026 | Tela de boot com cenas próprias: ao atualizar, um anel de estrelas acende com a porcentagem; ao desligar, elas entram na estrela, a Vésper fecha os olhos e some | App → Sistema → Tela de boot | Voltar à do sistema, no mesmo lugar | 48dc330 | — |
| 25/12/2026 | No Fedora, a instalação já aplica a tela de boot Órbita (`--sem-boot` pula), também em disco sem criptografia; ela entra na receita da ISO | App → Sistema → Tela de boot; TUI → Tela de boot | Voltar à do sistema, no mesmo lugar | ec5e5b0 | — |
| 25/12/2026 | Tela de boot Órbita, com a Vésper (tema do Plymouth), e a receita da ISO do Sidera 45 Andrômeda, na pasta [`iso/`](iso/README.md) | Só no terminal, com administrador: `sudo bash iso/plymouth-sidera/instalar-neste-pc.sh` | O mesmo comando com `voltar` no fim; sem boot, o [guia do rescue](iso/docs/rescue/index.html) | dddd0ea | — |
| 25/12/2026 | Bloqueio no estilo Constelação e 32 papéis novos da Vésper, em grupos | App → Tela de bloqueio → Estilo; Papel de parede | Estilo → Meu atual | 6e83261 | [bloqueio](docs/prints/2026-12-25-bloqueio-constelacao.webp), [roupas](docs/prints/2026-12-25-papeis-roupas.webp) |
| 25/12/2026 | Sidera em pacotes RPM, com sessão própria na tela de login e configuração na primeira entrada ([detalhes](docs/pacotes-rpm.md)) | Tela de login → Sidera; comando `sidera-preparar` | `sudo dnf remove sidera` e o backup em `~/backup-sidera-<data>` | b800130 | — |
| 25/12/2026 | Vésper como mascote: 18 papéis de parede e README; avaliação da ISO ([documento](docs/avaliacao-iso.md)) | App → Papel de parede, Tela de bloqueio | `git revert` do commit | 09a669e | `docs/prints/2026-12-25-vesper-*` |
| 25/12/2026 | Arquivos e mídia: Luciole, aplicativos padrão, vídeo destacado e moldura; Sidera Galeria com zoom, áudio e editor ([detalhes](docs/melhorias-arquivos-galeria.md)) | App → Arquivos e mídia, Janelas; Sidera Galeria → lápis | ↶ no grupo ou `git revert` do commit | f8d32ac | `docs/prints/2026-12-25-galeria-*` |
| 25/12/2026 | Interface: de 114 para 293 opções, estilos prontos, voltar ao padrão, controles de arrastar, busca sem acento, seções em quatro grupos; Picture-in-Picture pequeno no canto, moldura vermelha ao compartilhar, ponteiro some ao digitar; 4 defeitos corrigidos ([detalhes](docs/melhorias-2026-12-25.md)) | App e TUI, todas as seções | ↶ no grupo ou `git revert` do commit | 960fa0d | `docs/prints/2026-12-25-ajustes-*` |
| 22/12/2026 | Sidera Galeria em .rpm (dnf) e AppImage | `ferramentas/pacotes-galeria/gerar.sh` → `~/.local/opt/sidera-galeria` | `sudo dnf remove sidera-galeria`; apagar a AppImage | df1a55a | — |
| 22/12/2026 | Sidera Galeria: aba Álbuns, cada pasta com capa, nome e quantidade | Sidera Galeria → Álbuns | `git revert` do commit | 30cccd0 | — |
| 22/12/2026 | Sidera Galeria: fotos, GIFs e vídeos da pasta num rolo só, com filtros e reproduzir tudo | Launcher → Sidera Galeria; opções no menu ☰ dela | `git revert` do commit e `./instalar.sh --ferramentas` | b75bad8 | — |
| 21/12/2026 | Instalador do Fedora revisto: 3 comandos com `gh` (repo privado), `dnf upgrade`, ffmpeg completo e driver Intel trocados sem conflito, lote do dnf que falha vira um por um, zsh sem pedir senha, fim sem erro falso; testado num Fedora 45 limpo (container) | `instalar-sidera.sh` (`--sem-atualizar` novo) | `git revert` do commit | 8429c5c | — |
| 21/12/2026 | Atalhos: adicionar (abrir app, rodar comando ou ação do sistema, com nome), editar nome/ação/tecla e remover qualquer atalho do Sidera (antes: só trocar a tecla) | App → Atalhos → Adicionar atalho / ✎; TUI → Atalhos → Adicionar…/Editar…/Remover | Desfazer no aviso do app, ou `git revert` do commit | 4a5fd9f | — |
| 20/12/2026 | Sobre o sistema: um logo por componente (processador e vídeo integrado separados, um por módulo de RAM, rede, bateria…), chave liga/desliga em cada um, busca com termo livre e sugestões do hardware (+ Wikipédia), os dois módulos de RAM lidos pelo udev sem senha (antes: busca só pelo fabricante, ecedc28) | App → Sobre o sistema → Logos…; TUI → Sobre o sistema → Logos… | Chave do logo desligada ou Apagar; `git revert` do commit | b594c47 | — |
| 20/12/2026 | Sobre o sistema (Simples / Com selos, Uso agora, janela própria), foto do perfil em todos os lugares e instalador completo `instalar-sidera.sh` (app de música pelo Release `musica-v1.2.0`) | App → Sobre o sistema (`Super+Shift+I`); App → Sistema → Foto do perfil; TUI: mesmos itens | `git revert` do commit | 1cf130c | — |
| 20/12/2026 | Vídeo do Sidera e do ecossistema inteiro (2min14s): peças (Umbriel, Noctalia, rofi, Kitty, Luciole, Firefox, app, instalador), 22 funcionalidades e a instalação | `ferramentas/video-pitch/gerar.py --completo` → `<Vídeos>/Sidera — ecossistema e funcionalidades.mp4` | `git revert` do commit | 29782ee | — |
| 20/12/2026 | Instalador: Firefox da distro (menos com `--sem-firefox`) e o que gera os PDFs (`markdown-it-py`, WebKitGTK 6, poppler) viram dependências no `pacotes.conf`; manual 2.1 com a página do Firefox; o `sincronizar.sh` não leva mais para o repositório o logo pessoal do fastfetch (fica `"auto"`) | `./instalar.sh` | `git revert` dos commits | 3102b22, 6ed3e1f | — |
| 20/12/2026 | Página inicial do Firefox: controles deslizantes do ⚙ refeitos pela página (o nativo do Firefox não arrastava); também aceitam clique na trilha e setas | ⚙ da página | `git revert` do commit | f797e62 | — |
| 20/12/2026 | Página inicial do Firefox: os controles do ⚙ voltaram a responder (o desfoque do fundo e dos cartões era refeito a cada quadro: 248 → 43 ms; fundo agora em canvas, vidro fosco opcional), textos valem ao digitar, aviso quando o Firefox não guarda dados, e o novo estilo **Minimalista** (só saudação, relógio, busca e atalhos) ao lado do Elegante | ⚙ da página → Elegante / Minimalista; Fundo e cores → Vidro fosco | Escolher Elegante; `git revert` do commit | 02527ea | `docs/prints/2026-12-20-nova-aba-minimalista.png` |
| 20/12/2026 | Página inicial do Sidera no Firefox (nova aba e janela nova, sem extensão: autoconfig com `defaultPref`). Vidro, Outfit, céu estrelado sobre a imagem de fundo; avatar, saudação por horário, relógio, data em pt-BR, busca (DuckDuckGo, Google, Brave ou personalizada), atalhos editáveis e arrastáveis, tarefas, notas e frase do rodapé; ⚙ com 4 abas (Fundo e cores, Layout e widgets, Textos e fonte, Busca e backup). Cores da imagem calculadas pelo app (o `file://` não deixa a página ler pixels). Fedora e Arch; Flatpak só com aviso. Novo `desinstalar.sh` | App → Navegador; TUI → Navegador; ⚙ da página | Desligar no app; `./desinstalar.sh`; `git revert` do commit | 25f8a67 | `docs/prints/2026-12-20-nova-aba-*` |
| 20/12/2026 | Enviar arquivos para o celular pelo KDE Connect no Luciole: botão direito → Scripts → Enviar para <aparelho> (um item por aparelho pareado; o Luciole não tem extensões, o submenu Scripts é o lugar nativo) | App → Sistema → Enviar para o celular; TUI → Enviar para o celular | Desligar no app ou na TUI; `git revert` do commit | 063cd50 | — |
| 20/12/2026 | Fastfetch ao abrir passa a rodar pelo próprio Kitty, antes do zsh (`shell zsh -c '…fastfetch; exec zsh --login'`, como no kitty.conf do Fedora 43). Respeita o liga/desliga do app; o `~/.zshrc` não repete (variável `SIDERA_FF_FEITO`) | App → Terminal e shell → Fastfetch ao abrir | `git revert` do commit | 00ab86f | — |
| 20/12/2026 | Manual técnico e guia rápido em PDF (`SID-MAN-001` v2.2, 20 páginas, padrão corporativo) em `docs/`; README com o tema Sidera (banner, selos, paleta, marca EduNasc). Registrado como limitação aceita: o texto do leitor de digital na tela de login continua em inglês | `ferramentas/guia-pdf/manual.py`, `ferramentas/readme/gerar.py` | `git revert` do commit | e7c6104 | — |
| 20/12/2026 | Instalador troca a tela de login pelo Noctalia Greeter (greetd), antes feito à mão: pergunta (ou `--greeter`/`--sem-greeter`), guarda backup em `/root/backup-greeter-<data>`, põe a fonte Outfit no sistema, configura o greetd e o `greeter.toml` do Sidera (`sistema/greeter.toml`, usuário detectado), desativa o gerenciador antigo e liga o greetd para o próximo boot | `./instalar.sh` | Ctrl+Alt+F3 → `sudo systemctl disable greetd`; `sudo systemctl enable --force gdm`; `git revert` do commit | a6e2f78 | — |
| 20/12/2026 | Indicativo da digital: no bloqueio, a faixa acima da senha volta a aparecer quando a digital está ligada ("Posicione seu dedo no leitor", em português). No login, tentativa de pôr o texto do leitor em português (biblioteca mínima carregada só no greetd); na prática continuou em inglês e ficou assim (decisão de 20/12). Ícone azul com cores por estado (prévia Dig2): não nativo no Noctalia 5.8 nem no Greeter, fica pendente | App → Digital → Onde a digital vale (Tela de bloqueio, Tela de login); avisos com Reaplicar | Desligar a chave no app (tira a faixa ou o drop-in `/etc/systemd/system/greetd.service.d/sidera-idioma.conf`); `git revert` do commit | 53dcbc5 | — |
| 19/12/2026 | Chaveiro pode abrir sozinho no login pela digital: o dedo não leva senha ao PAM e o chaveiro com senha abria travado, com o aviso "Autenticação necessária". A chave nova abre a janela do próprio chaveiro para tirar a senha (o disco segue criptografado). O login continua precisando do Enter vazio: o greeter só começa o PAM no Enter | App → Digital → Chaveiro abre sozinho; TUI → Digital | Desligar a chave e escolher uma senha; `git revert` do commit | bbac162 | — |
| 19/12/2026 | Digital testada de ponta a ponta e corrigida: no sudo o dedo era aceito e o login recusado (as linhas do Sidera pulavam só o primeiro módulo de um `include system-auth`, e o `pam_deny` barrava); agora sudo usa `sufficient` (senha primeiro, Enter vazio = dedo), o login (greetd, `substack`) segue igual e as janelas de administrador pedem o dedo primeiro (a janela do Noctalia não envia campo vazio; a senha vale depois de até 10 s). App avisa linhas no formato antigo; texto da TUI não é mais cortado | App → Digital → Onde a digital vale; TUI → Digital | Desligar a chave no app (volta o arquivo PAM do pacote); `git revert` do commit | 2531830 | `app-digital-maos`, `app-digital-onde`, `tui-digital` |
| 19/12/2026 | Seção Digital: desenho das duas mãos, cadastro com anel de progresso, Testar, apagar dedo ou todos, outras pessoas em contas próprias, onde a digital vale (bloqueio, login, sudo, janelas de administrador), ajudante root instalado pelo app (pkexec) | App → Digital; TUI → Digital | Desligar as chaves de "Onde a digital vale"; `git revert` do commit | 68332a8 | — |
| 19/12/2026 | Brilho de volta na Central (aba Monitor, a única com o slider no Noctalia 5.8; as teclas Fn já mostravam o aviso e mudam o brilho pelo logind, sem root) e miniaturas de vídeo no Luciole (o ffmpeg-free não decodificava H.264/HEVC: trocado pelo ffmpeg do RPM Fusion). Abas, atalhos rápidos e miniaturas (ligar/desligar, limite, limpar cache, corrigir vídeos) ajustáveis | App → Notificações e Central (Central: abas / atalhos rápidos); App → Sistema → Miniaturas; TUI: itens de mesmo nome | Desligar a aba Monitor no app; `sudo dnf swap ffmpeg ffmpeg-free`; `git revert` do commit | d822b56 | `central-*`, `app-central-*`, `app-miniaturas`, `luciole-*`, `tui-central-abas`, `tui-miniaturas` |
| 19/12/2026 | Incidente e correção do commit automático: ao desligar um widget, o app copiou `~/.local/bin` por cima de `bin/` e fez `git add -A`, apagando código não commitado e levando o ajudante da digital para o commit "Widgets: sistema desligado" (7bdfc03). Agora o repositório é a fonte do código (`~/.local/bin` são links, `instalar.sh --ferramentas`), o sync só copia configurações e o commit automático grava só os arquivos de configuração da ação; código pendente fica de fora, com aviso | Aviso do app após cada ajuste | `git revert` do commit e `./instalar.sh --ferramentas` | 3349f23 | — |
| 19/12/2026 | Fastfetch ao abrir o Kitty voltou a aparecer: o Sidera passa a reconhecer o Kitty pelo processo pai (a sessão já passava SHLVL=1 e o teste antigo falhava). `Ctrl+L` segue limpando e mostrando o fastfetch sem o comando visível | App → Terminal e shell | `git revert` do commit | 0578058 | — |
| 19/12/2026 | Guia rápido de consulta em PDF (ferramentas de gerenciamento, onde mudar cada coisa, atalhos, socorro). "A sessão não abre": o caminho do `instalar.sh` passa a valer em qualquer pasta do repositório | `ferramentas/guia-pdf/consulta.py` | `git revert` do commit | 9052e12 | — |
| 19/12/2026 | Instalador no Fedora: confere o que já está instalado, instala o que falta e, para o que não existe no Fedora, procura na internet (Terra, RPM Fusion, COPR, conferindo versão e arquitetura) e pergunta de onde puxar; driver de vídeo da gravação pela placa (AMD/Intel); `--externos`, `--sem-externos`, `--procurar` | `./instalar.sh` | `--sem-externos`; `git revert` do commit | 59a8787 | — |
| 19/12/2026 | Nova ferramenta de captura: tela congelada com seleção azul, barra de vidro (Área, Tela, Janela, Foto, Vídeo, áudio, cursor), foto copiada + salva + aviso com Abrir/Pasta/Editar, gravação de área ou janela com o tempo ao lado do relógio; `Super+Print` grava direto | `Print`; App → Captura; TUI → Captura: foto / vídeo | App → Captura → Usar o menu antigo do Print | 9cc2557 | `captura-comparar-*`, `captura-depois-*` |
| 19/12/2026 | Gerador do vídeo-pitch (cenas animadas com os prints do app, cores e logos da marca, trilha ambiente gerada) | `ferramentas/video-pitch/gerar.py` | `git revert` do commit | 8463854 | — |
| 19/12/2026 | Gerador do guia ilustrado em PDF com o tema Sidera (cores e fontes da marca, capa e contracapa) | `ferramentas/guia-pdf/gerar.py` | `git revert` do commit | 29fa531 | `guia-*` |
| 19/12/2026 | Marca: logos, símbolos, ícones e manual de marca do Sidera e da EduNasc em `assets/marca/` | — | `git revert` do commit | a31f0e3 | — |
| 19/12/2026 | Teclado com luz pelo Scroll Lock: a luz acende sozinha ao conectar e a tecla Scroll Lock liga/desliga (opção xkb `scrolllock:mod3` + LED pelo logind, sem root) | App → Sistema → Teclado → Luz do teclado pelo Scroll Lock | Desligar a opção no app | 46c636f | `teclado-depois-app-luz-scroll` |
| 19/12/2026 | Escala 125% aplicada pela densidade da tela; tela interna detectada na hora (sem nome fixo) e acertada no login | App → Tela e escala | Escolher outra escala (prévia de 15 s) | d332b22 | `escala-depois-*` |
| 19/12/2026 | Teclado: modelo ABNT2; tecla / ? do ThinkPad brasileiro corrigida (hwdb `9d=ro`); teclado externo novo pergunta o layout uma vez e é lembrado pelo nome | App → Sistema → Teclado / Teclados conhecidos | Trocar no app; tirar `/etc/udev/hwdb.d/61-sidera-teclado.hwdb` + `systemd-hwdb update` | 5755632 | `teclado-depois-*` |
| 19/12/2026 | Gravação de tela funcionando: driver VA-API do RPM Fusion (`mesa-va-drivers-freeworld`) instalado e os 4 modos de áudio testados (H.264 1080p60 pela GPU, áudio Opus) | Print → Gravar tela; opções em App → Sistema → Captura | `sudo dnf remove mesa-va-drivers-freeworld` (a opção volta a "indisponível") | a80db31 | `G-depois-gravacao-menu` |
| 19/12/2026 | Revisão final (etapa G): prints de todas as telas em `docs/telas.md`; canto quente e fastfetch já vieram na etapa D | — | `git revert` do commit | 64dab25 | `G-*` |
| 19/12/2026 | Documentação (etapa E): guia rápido, guia de uso e referência técnica em `docs/`, os mesmos na Ajuda do app e da TUI e no doc online; lista do que não muda pela interface | App → Ajuda; TUI → Ajuda | `git revert` do commit | 2f2e5a3 | `E-*` |
| 19/12/2026 | App (etapa D): ajuste vale na hora com Desfazer; atalhos com prévia de 15 s; busca Ctrl+F; seções Tela e escala, Barra, Launcher, Notificações e Central, Terminal e shell, Sobre e diagnóstico, Ajuda; botão do Sidera na barra; perfis por notebook; checagem no login; canto quente 200 ms; fastfetch ao abrir o Kitty | Todas as seções novas; botão ⚙ da barra | Desfazer no app; `git revert` | c410cff | `D-*` |
| 19/12/2026 | Widgets (etapa C): widget Sistema; liga/desliga, estilo, tamanho da Música; comportamento com as janelas; posição em fração da tela; desfoque no estilo vidro | App → Widgets; TUI → Widgets | App → Widgets; `git revert` | 952201f | `C-*` |
| 19/12/2026 | Janelas (etapa B): seção própria; brilho da borda, contorno, sombra, velocidade e tipo das animações; encaixe por zona ao arrastar e pelo teclado | App → Janelas; TUI → Janelas | App → Janelas; `git revert` | f8ad517 | `B-*` |
| 19/12/2026 | Atalhos (etapa A): launcher em Ctrl+Espaço, Super sozinho = área atual, app em Super+I, Super+D, ajuda com busca, menu do Print com gravação, Alt+Tab da área atual, teclas Fn editáveis, passo do volume/brilho, Caps Lock | App → Atalhos e Sistema → Teclas especiais | App → Atalhos; `git revert` | 897ae18 | `A-*` |
| 19/12/2026 | Escala da tela e tamanho da interface com prévia; ajustes de janelas, teclado, touchpad, Kitty e launcher no app | App → Tela e escala, Sistema | Prévia volta sozinha; `git revert` | 48583bd | — |

## Identidade visual

<p align="center"><img src="assets/readme/paleta.svg" width="100%" alt="Paleta Sidera"></p>

| Cor | Hex | Uso |
|---|---|---|
| Noite | `#0A0E1A` | Fundo principal |
| Superfície | `#121829` | Cartões, cápsulas da barra |
| Azul Sidera | `#4F8CFF` | Acento, bordas com foco, seleção |
| Azul estrela | `#8FB8FF` | Títulos, ícones, destaques |
| Índigo | `#6C7CFF` | Detalhes secundários |
| Névoa | `#DCE6FF` | Texto claro |
| Contorno | `#2A3550` | Linhas e bordas |
| Rosa (opcional) | `#E46A9A` | Acento da paleta Rosa |

Fontes: **Outfit** (interface e títulos) e **JetBrains Mono** (código e rótulos técnicos). Logos,
símbolos, ícones e o manual de marca ficam em [`assets/marca/`](assets/marca/). As imagens deste
README são geradas por `ferramentas/readme/gerar.py` a partir dos logos.

## Licença e créditos

A ISO do Sidera é um Fedora Remix: contém software do Fedora® modificado e programas de fora dele. O Sidera não é
fornecido, apoiado nem tem suporte do Projeto Fedora ou da Red Hat. O Fedora oficial, sem modificações, está em
<https://fedoraproject.org/>. Fedora e Fedora Remix são marcas ou marcas registradas da Red Hat, Inc., ou de suas
subsidiárias nos Estados Unidos e em outros países.

O código do Sidera (scripts, configurações e app) é distribuído sob a [licença MIT](LICENSE), sem garantia.
A personagem Vésper e a arte dela, criadas por Eduardo Nascimento com a ajuda do ChatGPT
(papéis de parede, a prévia em vídeo, `papeis/arte`, `vesper-fetch/hd`, `vesper-fetch/ascii`, a tela de boot e imagens do README), não entram na MIT: todos os direitos reservados à EduNasc.
Elas não podem ser redistribuídas sem autorização; veja [LICENCA-ARTE](LICENCA-ARTE). Os nomes e símbolos do Sidera e da EduNasc também ficam fora.
Projetos de terceiros: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Conexões e dados: [Privacidade](docs/privacidade.md).

A marca (logos, símbolos e ícones do Sidera e da EduNasc, o manual de marca em PDF e as fontes
Outfit e JetBrains Mono com as licenças) fica em [`assets/marca/`](assets/marca/); veja o
[LEIA-ME](assets/marca/LEIA-ME.txt) para saber qual arquivo usar em cada lugar.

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

<p align="center"><img src="assets/readme/divisoria.svg" width="100%" alt=""></p>

<p align="center">
  <img src="assets/marca/Sidera/Simbolo/sidera-simbolo-fundo-escuro.svg" width="56" alt="✦"><br>
  <i>“Solidão entre as estrelas. Dentro de mim mesmo me perdi e, dentro de mim mesmo, hei de me encontrar.”</i><br>
  <sub>— EduNasc</sub>
</p>

<p align="center">
  <sub>Sidera é um produto</sub><br>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/marca/EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg">
    <img src="assets/marca/EduNasc/Logo-completo/edunasc-logo-completo-fundo-claro.svg" alt="EduNasc" width="160">
  </picture>
</p>

## Atualizações

App → Atualizações, "Atualizações" no launcher, o ícone na barra, ou a TUI (item "Atualizações").

![A tela de Atualizações do app Sidera](docs/prints/2027-01-01-atualizacoes.webp)

Cada linha pode ficar **Automática** (instala sozinha), **Avisar** (mostra um aviso e espera você) ou **Desligada**:

| Linha | O que traz | De fábrica |
|---|---|---|
| Segurança | Correções urgentes do Fedora | Automática |
| Sistema | Pacotes e kernel do Fedora | Avisar |
| Noctalia | Barra, painéis e menus, já testados no Sidera | Avisar |
| Sidera | Temas, apps e novidades do projeto | Avisar |
| Aplicativos | Programas instalados pelo Flathub | Avisar |

- **Toque no nome da linha** para ver os pacotes, ler o que mudou e instalar só aquela linha.
- **Kernel e partes delicadas** são baixados antes e entram quando você reiniciar, antes de o sistema abrir. O Sidera nunca reinicia sozinho, e quem só desliga não espera nada ao ligar.
- **Se algo precisar de pacotes de outra linha**, o app mostra antes. Se a outra linha estiver Desligada, pergunta. Nas automáticas, só esse item espera o seu ok; o resto entra.
- **O aviso** aparece no canto da tela. **Depois** silencia até o dia seguinte, e a mesma lista não aparece duas vezes no mesmo dia. Com Não perturbe ligado, ele espera.
- **Bateria:** fora da tomada e abaixo de 30%, não instala. **Rede limitada:** nada é baixado sozinho.
- **Ponto de restauração:** em disco Btrfs, o Sidera guarda o sistema antes de cada atualização e fica com os cinco pontos mais novos.
- **Voltar no tempo**, em Mais: o sistema volta a um ponto, com o kernel daquele dia. A sua pasta pessoal não volta. Dá para desistir antes de reiniciar e desfazer depois. As atualizações automáticas param até você retomar.
- **Verificar e reparar**, em Mais: acha arquivos do Sidera faltando ou alterados e reinstala o pacote certo. Suas escolhas não mudam.
- **Versão do Sidera**, em Mais: fique na última ou escolha outra, inclusive mais antiga. Numa antiga, a linha Sidera fica Desligada; escolher a última religa.
- **Sem pacote, pela pasta clonada:** o Sidera e os aplicativos se atualizam direto. No Fedora, toque em **Ligar** uma vez, com a senha, para incluir sistema, Noctalia e segurança. Em outras distros, essa parte abre no terminal.
- **Versão nova do Fedora:** só aparece depois de testada com o Sidera. Trocar de versão pede a senha.
- **Firmware** fica fora das atualizações comuns: o app procura quando você pede e abre o fwupd, que pergunta antes.

Quem administra o computador instala sem digitar a senha, porque só entram pacotes assinados dos repositórios já ligados. As quatro primeiras linhas valem para o computador inteiro; Aplicativos, o ícone e os avisos são de cada pessoa. Nenhum dado de uso é enviado.

## Sobre o sistema e foto do perfil

- **Sobre o sistema**: `Super+Shift+I` (janela própria), App → Sobre o sistema ou TUI. Modelo, nº de série
  (oculto, "mostrar" pede a senha), nome do PC com Renomear, processador, memória, vídeo, disco, sistema,
  bateria, uso agora e rede. Visual **Simples** ou **Com selos** (sua foto do notebook tratada em azul e
  selos do hardware, um por módulo de RAM); **Logos…**: um logo por componente (processador e vídeo
  separados), cada um com chave liga/desliga, busca com termo livre e sugestões do hardware (Simple Icons,
  Wikipédia e Wikimedia Commons) ou um arquivo seu, em `~/.config/sidera/logos/`. Copiar, salvar como PNG
  e verificar atualizações.
- **Foto do perfil**: App → Sistema → Foto do perfil (ou TUI). Uma imagem vale no Noctalia, no login e no
  bloqueio, em `~/.face`/`~/.face.icon`, no rofi e na página nova do Firefox.

Detalhes: [Guia de uso → Sobre o sistema e foto do perfil](docs/guia-de-uso.md#sobre-o-sistema-e-foto-do-perfil).
