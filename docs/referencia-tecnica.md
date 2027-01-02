# Referência técnica do Sidera

Arquitetura, arquivos, funcionamento do app e da TUI, segurança e recuperação, instalação e o que
ainda não muda pela interface.

## Sumário

- [Arquitetura](#arquitetura)
- [Arquivos](#arquivos)
- [App e menu no terminal](#app-e-menu-no-terminal)
  - [Teclado e tela](#teclado-e-tela)
  - [Captura](#captura)
  - [Digital](#digital)
  - [Página inicial do Firefox](#página-inicial-do-firefox)
  - [Nanquim e equalizador](#nanquim-e-equalizador)
- [Segurança e recuperação](#segurança-e-recuperação)
- [Instalação](#instalação)
- [O que não muda pela interface](#o-que-não-muda-pela-interface)
- [Histórico e prints](#histórico-e-prints)

## Arquitetura

| Camada | O que faz |
|---|---|
| Umbriel | Compositor Wayland: janelas, áreas de trabalho, atalhos, animações, efeitos, canto quente. |
| Noctalia | Shell: barra, Central de controle, notificações, widgets da área de trabalho, bloqueio, paletas. |
| rofi | Launcher (Apps, Arquivos, Área de transferência, Música), ajuda de atalhos, menu do botão ⚙ e o menu antigo do Print (opcional). |
| `sidera_comum.py` | Toda a lógica: ler, aplicar, validar, desfazer, prévia, commit, perfis, diagnóstico. |
| `sidera_lingua.py` | Outras línguas: troca os textos na hora de mostrar (GTK, terminal e rofi). Dicionários em `bin/idiomas/`. |
| `sidera-app` | App GTK4/libadwaita: só telas, chama o `sidera_comum`. |
| `sidera` | Menu no terminal (Textual): só telas, a mesma lógica. |
| `constelacao` | Abre o Constelação, o monitor de sistema, da pasta `constelacao/` ou do pacote RPM. O app e a TUI usam `sc.constelacao_*`. |
| Scripts | `sidera-launcher`, `sidera-rapido`, `sidera-captura`, `sidera-ajuda`, `sidera-widgets`, `sidera-rofi-*`. |
| `sidera-galeria` | Galeria GTK4: miniaturas do cache do sistema (GnomeDesktop), fotos e GIFs pelo glycin, vídeo por GStreamer (`uridecodebin3` → `gtk4paintablesink`). Zoom no `Quadro` (desenho pela GPU); editor com `ffmpeg`, sempre em cópia; `--editar ARQUIVO` abre direto nele. Opções em `~/.config/sidera/galeria.json` (fora do repo), no app e na TUI. |

Regra do projeto: toda configuração tem controle no app **e** no menu de terminal, ou está nas
Configurações do Noctalia. Ajustes simples são declarados uma vez em `sc.AJUSTES` (com a
explicação em `sc.EXPLICA`) e as duas telas montam os controles sozinhas.

## Arquivos

| O quê | No sistema | No repositório |
|---|---|---|
| Umbriel | `~/.config/umbriel/config.toml` → `sidera.toml` | `config/umbriel/` |
| Noctalia (base) | `~/.config/noctalia/*.toml` | `config/noctalia/` |
| Noctalia (interface, vence a base) | `~/.local/state/noctalia/settings.toml` | `estado/` |
| Launcher | `~/.config/rofi/sidera.rasi` | `config/rofi/` |
| Kitty, zsh, starship, fastfetch | `~/.config/kitty/`, `~/.zshrc`, `~/.config/starship.toml`, `~/.config/fastfetch/` | `config/` |
| Lógica, app, TUI, scripts | `~/.local/bin/` (links para o `bin/` do repositório, criados por `instalar.sh --ferramentas`) | `bin/` (a fonte: o código é editado aqui) |
| Preferências locais | `~/.config/sidera/` (captura, widgets, shell, launcher, perfis, último funcionando) | fora do repo |
| Nanquim e equalizador | `~/.config/sidera/nanquim.json`, `nanquim-launcher.rasi`, `papeis-favoritos.json`, `equalizador*`; imagens feitas na hora em `~/.local/share/sidera/nanquim` | `nanquim/` (plugin do Noctalia, papéis, miniaturas) |
| Prévias pendentes | `~/.cache/sidera/previa-<tipo>.json` | — |
| Página inicial do Firefox | `~/.local/share/sidera/nova-aba/` (`index.html` copiado, o resto links para o repositório, `dados/` do app); `~/.config/sidera/nova-aba.conf`; na pasta do Firefox `defaults/pref/sidera-nova-aba.js` + `sidera-nova-aba.cfg` | `paginas/nova-aba/`, `sistema/firefox/` |
| Guias | `docs/*.md` (lidos pelo app e pela TUI) | `docs/` |
| Marca (logos, ícones, manual, fontes) | — | `assets/marca/` (ver `LEIA-ME.txt`) |
| Vídeo-pitch (1min22s, Full HD) | `<Vídeos>/Sidera — pitch.mp4` | `ferramentas/video-pitch/gerar.py [saida.mp4]` (Pillow + ffmpeg; `--amostra pasta` grava só quadros PNG); usa os prints de `docs/prints/` |
| Vídeo do ecossistema e funcionalidades (2min14s, Full HD) | `<Vídeos>/Sidera — ecossistema e funcionalidades.mp4` | `ferramentas/video-pitch/gerar.py --completo [saida.mp4]` (~3 min para gerar): peças do ecossistema, 22 funcionalidades (inclui Central, digital, terminal, Luciole, Firefox, Ajuda) e a instalação |
| Guia rápido de consulta em PDF (ferramentas, onde mudar, atalhos) | `<Documentos>/Sidera — Guia rápido de consulta.pdf` | `ferramentas/guia-pdf/consulta.py [saida.pdf]` (mesmo visual do guia ilustrado) |
| **Apresentação do ecossistema em PDF** (16:9, 22 telas) | `docs/Sidera — Apresentação do ecossistema.pdf` (publicado no repositório) | `ferramentas/guia-pdf/ecossistema.py [saida.pdf]`; usa prints de `sidera-musica` e `sidera-vesper` na pasta-mãe (ou em `VIZINHOS=pasta`); com o `gs` instalado, sai com uns 3 MB |
| **Manual técnico e guia rápido em PDF** (`SID-MAN-001`, padrão corporativo, 24 páginas) | `docs/Sidera — Manual técnico e guia rápido.pdf` (publicado no repositório) | `ferramentas/guia-pdf/manual.py [saida.pdf]`; mudou um guia → atualizar as seções do manual e conferir que nada invade o rodapé |
| **Página inicial do Firefox em PDF** (`SID-NAV-001`, mesmo padrão do manual, 17 páginas) | `docs/Sidera — Página inicial do Firefox.pdf` | `ferramentas/guia-pdf/nova-aba.py [saida.pdf]` (CSS e estrelas lidos do `manual.py`; prints `docs/prints/2026-12-20-nova-aba-*`) |
| **Sidera Música no terminal em PDF** (`SID-MUS-001`, 10 páginas) | `docs/Sidera Música — Manual da versão de terminal.pdf`, no repositório `sidera-music` | `ferramentas/guia-pdf/musica-tui.py [pasta do sidera-musica] [saida.pdf]`; texto e capturas vêm do manual em Markdown de lá |
| Imagens do README (banner, divisória, paleta) | — | `ferramentas/readme/gerar.py` → `assets/readme/*.svg` (a partir dos logos da marca) |
| Guia ilustrado em PDF (tema Sidera) | `<Documentos>/Sidera — Guia ilustrado (tema Sidera).pdf` | `ferramentas/guia-pdf/gerar.py [saida.pdf]` (precisa do WebKitGTK 6); prints em `docs/prints/*-guia-*` |

Gerados pelos templates do Noctalia (não versionados): as cores do Umbriel, do rofi e do Kitty.

## App e menu no terminal

- **Aplicar:** cada controle chama `aplicar_ajustes(grupo, {item: valor})`. Edições no
  `sidera.toml` trocam só a linha alvo; `_gravar_umbriel` confere que nada mais mudou, valida com
  `umbriel config validate` e desfaz se falhar. No Noctalia, `noctalia msg config-set`.
- **Leitura:** `_lido()` guarda por 1,5 s o que veio em bloco (`umbriel config get <seção>` e `noctalia config export full`).
- **Padrão, estilos e ajustes finos:** `sc.PADRAO`, `sc._ESTILO_OPCOES` (cada estilo parte do padrão), `sc.MAIS` (vai para
  "Mais opções") e `sc.DEPENDE` (apaga o que não faz efeito). `aplicar_varios()` grava vários grupos com um commit só.
- **Desfazer:** o app guarda o valor anterior e reaplica pelo mesmo caminho.
- **Prévia:** escala, tamanho da interface e atalhos gravam `previa-<tipo>.json` e abrem um
  processo vigia; sem confirmação no prazo, o vigia volta. Confirmar e desfazer disputam o arquivo
  por `rename` atômico.
- **Commit:** `commit()` anota as configurações já pendentes no repo, roda `sincronizar.sh` (só
  configurações: `config/`, `estado/` e a colinha, com marcadores no lugar do que é de cada máquina) e
  commita em português apenas os arquivos de configuração que mudaram nessa ação
  (`git commit --only -- <arquivos>`). Código nunca entra: o sync não copia `~/.local/bin` e
  `codigo_pendente()` só conta o que ficou de fora para o aviso. A lista `CONFIG_NO_REPO` tem de
  bater com o `sincronizar.sh`.
- **Atalhos (adicionar, editar, remover):** `atalho_salvar(antigo, novo, ação, nome)` cria
  (`antigo` vazio: linha nova no fim do bloco antes de `# --- Teclas especiais`) ou reescreve só a
  linha do atalho, mantendo as outras opções (`repeat`, `allow_when_locked`…); `atalho_remover(combo)`
  tira a linha e avisa se o padrão do pacote volta a valer. Tipos: app = `spawn gtk-launch <id do
  .desktop>`, comando = `spawn sh -c '<comando>'` (com `shlex.quote`), ação do sistema = lista fechada
  das ações que o pacote ou o Sidera já usam (`acoes_umbriel()`), porque o `umbriel config validate`
  aceita ação inexistente. O nome dado fica no comentário `# nome: …` da linha. Depois de gravar,
  confere em `umbriel config get keybinds` que o Umbriel carregou a ação; senão desfaz.
- **Busca:** `busca_global()` procura em títulos, explicações e atalhos; cada seção declara seus
  grupos e âncoras.
- **Botão da barra:** `custom_button` nativo do Noctalia (`widget.sidera_rapido`).
- **Central (abas e atalhos):** `control_center.hidden_tabs` e `control_center.shortcuts` pelo
  `config-set` (camada da interface). Abas do Noctalia 5.8: media, audio, monitor, network, bluetooth,
  notifications, power, system, weather, calendar, screen-time (a Início não some). O slider de brilho
  existe só na aba Monitor; a Início não tem slider e não há atalho rápido de brilho. Atalhos: até seis,
  tipos fixos. O `config-set` aceita id errado sem erro: o app só oferece a lista conhecida.
- **Brilho:** as teclas Fn chamam `noctalia msg brightness-up/down <passo>`, que mostra o aviso na tela
  (`osd.kinds.brightness`) e grava no backlight (`amdgpu_bl1` no L14 AMD) pelo logind, sem root.
- **Arquivos (Luciole):** a tabela `sc.ARQUIVOS` gera os grupos `arquivos*` a partir das chaves de `[browser]` do
  `settings.toml`; o tipo gravado é o do valor padrão. Cores = modelo `luciole` em `theme.templates.builtin_ids` do Noctalia,
  que escreve `~/.config/luciole/colors.toml`. "Editar na Galeria" = script marcado `# sidera: galeria`.
- **Aplicativos padrão:** `sc.padroes_apps()` lê os `.desktop` e `sc.padrao_app_definir()` chama `xdg-mime default` só com
  os tipos que o programa declara. A Galeria não declara áudio, para não virar o tocador de música sem ninguém pedir.
- **Vídeo destacado e compartilhamento:** `sc.REGRAS`, `regra_valor()` e `regra_trocar()` editam só esses dois blocos
  `[[window_rule]]` do `sidera.toml`, com a validação de sempre.
- **Vésper (mascote):** papéis em `imagens/Wallpapers/Vesper/`, gerados por `ferramentas/papeis-vesper/gerar.py`.
- **Papéis da Vésper montados:** `bin/sidera_papeis.py` (sem GTK; app e TUI chamam dele). Projeto = lista de camadas na base 1600x900
  (`papeis/modelos.json`); `montar(projeto, L, A)` desenha direto no tamanho pedido (cairo e Pillow). `Quadro` adapta a outras proporções sem
  esticar e limita a figura a 100% dos pixels. Arte: `SIDERA_ARTE_VESPER`, `~/.local/share/sidera-arte-vesper`, `/usr/share/sidera-arte-vesper`
  ou `papeis/arte`, no repositório; a lista vem de `camadas/catalogo.json`. Aplicadas em `~/.local/share/sidera/papeis` (o que sai de
  uso é apagado); trocas e papel anterior em `~/.config/sidera/papeis.json`.
- **Papéis da Vésper no bloqueio e cabelo curto:** `usar_bloqueio` monta na resolução do monitor em foco, grava `lockscreen.wallpaper` e desliga
  `lockscreen.blurred_desktop`; os dois valores antigos ficam em `bloqueio_anterior` (`papeis.json`). A limpeza de `~/.local/share/sidera/papeis`
  poupa o que o bloqueio, o "Meu atual" e os perfis usam. Cabelo: campo `curto` de cada roupa no catálogo e `cabelo` na camada; a antiga
  roupa `cabelo_curto` abre como vestido com cabelo curto.
- **Papéis da Vésper animados:** o Noctalia 5.8 não aceita papel animado. `bin/sidera-papel-vivo` (GTK4 + gtk4-layer-shell) põe uma janela
  `sidera-papel-vivo` na camada `background`, acima do papel e abaixo dos widgets, sem receber cliques. A cena vem de `sidera_papeis_vivo.cena`, que
  separa o papel em partes; no instante zero elas somadas são o papel parado. O projeto de cada imagem aplicada fica em `projetos` (`papeis.json`).
  12 quadros por segundo na Leve e 24 na Completa. Tudo por aviso: janelas e camadas por `umbriel subscribe`, bateria pelo UPower, bloqueio pelo
  logind e confirmado em `noctalia msg status` (a marca `LockedHint` sozinha pode ficar presa). Unidade `sidera-papel-vivo.service`, criada ao ligar
  e apagada ao desligar. Medido em 1920x1080 na sessão de teste: 5 a 6% de um núcleo na Completa, 3% na Leve, 0% parada; cerca de 210 MB.
- **Vídeo na área de trabalho:** o mesmo `sidera-papel-vivo` abre um `mpvpaper` por monitor (camada `background`) e manda tocar ou pausar pelo canal
  JSON do mpv (`$XDG_RUNTIME_DIR/sidera-video-<monitor>-<pid>-<n>.sock`). Opções `video`, `video_som` e `janelas` (`parar`, `manter`, `sempre`) em `papeis.json`; cópias em
  `~/.local/share/sidera/videos`, miniaturas em `.miniaturas`. Com dois monitores, só o primeiro tem som. Se o Noctalia reabre, o vídeo reabre para ficar
  acima do papel. Medido na sessão de teste (1080p60 H.264, VA-API): 13% de um núcleo tocando, perto de 0% pausado, cerca de 185 MB. Teste: `telas.py video`.
- **Papéis da Vésper, troca automática:** `bin/sidera_papeis_troca.py`, sem processo rodando: `sidera-papel-troca.timer` nas horas das regras e
  `.path` nas opções da Vésper chamam `agora`. Cada regra tem uma chave e só há troca quando ela muda. A roupa vem de `vesper roupa`. Quando nenhuma
  regra vale mais, volta o papel de antes, se ninguém trocou à mão. As trocas automáticas não fazem commit.
- **Papéis da Vésper, modo livre:** `bin/sidera_papeis_livre.py`. `Edicao` guarda projeto, seleção, desfazer/refazer e as regras (limite de 100%,
  apoio embaixo, `evita`); `campos(camada)` descreve os controles e app e TUI só os desenham. `validar` conserta projeto estragado; `adaptar`
  reescreve posições para o monitor (em pé: base 900x1600). Prévia = `montar(..., real=(L, A))`, com cache por camada. Projetos em
  `~/.config/sidera/papeis/p-*.json`, o aberto em `rascunho.json`. Cenários: imagens em `papeis/cenarios` ou `~/.local/share/sidera/cenarios`
  (nomes em `cenarios.json`); sem nenhum, a opção não aparece. Marca sem fundo: `papeis/marca/*.webp`, do SVG oficial.
- **Miniaturas (Luciole):** `~/.config/luciole/settings.toml` → `[browser] thumbnail_policy`
  (`never`/`local`/`all`) e `thumbnail_max_file_mib` (1–1024; vídeo e áudio não têm limite), validado
  com `luciole config validate`. Vídeo = FFmpeg do sistema: o `ffmpeg-free` do Fedora não decodifica
  H.264/HEVC (e o `noopenh264` é vazio), então `sc.miniaturas_corrigir_video()` faz
  `pkexec dnf swap ffmpeg-free ffmpeg --allowerasing` (RPM Fusion free). Cache = `~/.cache/thumbnails`
  (normal, large, x-large, xx-large, fail); "Limpar" apaga tudo.
- **Enviar para o celular (KDE Connect no Luciole):** o Luciole não aceita extensões no menu; o lugar
  nativo é o submenu **Scripts** (executáveis de `~/.local/share/luciole/scripts/`, recebem os arquivos
  selecionados como argumentos). `sc.kdeconnect_aplicar(True)` escreve um script "Enviar para <nome>" por
  aparelho pareado (`deviceNames(false, true)` do kdeconnectd), marcado com `# sidera: kdeconnect`; o script
  confere se o aparelho está conectado, manda cada arquivo com `kdeconnect-cli -d <id> --share`, ignora
  pastas e avisa por notificação. Desligar apaga só os marcados. O submenu não é dinâmico: pareou ou
  renomeou um aparelho → **Atualizar aparelhos**. (O Nautilus tem a extensão nativa `kde-connect-nautilus`.)

### Teclado e tela

- **Tela interna:** `sc.SAIDA` é lida na hora em `/sys/class/drm` (eDP/LVDS/DSI; sem ela, a do
  `instalacao.conf` ou a primeira conectada). No login, `tela_garantir()` troca o `[output.<nome>]`
  do `sidera.toml` se ele aponta para uma tela que não existe neste notebook e, sem `scale`
  gravada, aplica a escala pela densidade do EDID (< 135 ppp = 100%, < 165 = 125%, < 200 = 150%).
  A linha leva `# sidera: desta tela` e não vai para o repositório.
- **Modelo e layout:** `[input.keyboard]` com `model = "abnt2"` e `layout = "br,us"`; no console e
  na tela de login, `localectl set-x11-keymap br abnt2`.
- **Teclados conhecidos:** `~/.config/sidera/teclados.json` (fora do repo: nomes de aparelhos)
  gera `~/.config/umbriel/sidera-teclados.toml`, um `[[input.device]]` (layout, variant, model)
  por teclado que não é ABNT2. O `vigia-teclados` (autostart do Umbriel) escuta
  `udevadm monitor --udev --subsystem-match=input`; teclado novo = com LEDs (`EV=120013`), fora do
  i8042, e sem nome na lista → `notify-send` com os layouts.
- **Luz pelo Scroll Lock:** a opção xkb nativa `scrolllock:mod3` (`input.keyboard.options`) faz a
  tecla Scroll Lock travar um modificador; o LED do Scroll Lock segue esse estado em todos os
  teclados, e o wlroots não o apaga mais ao mexer no Caps Lock. Ao conectar um teclado externo, o
  `vigia-teclados` acende o LED dele pelo logind (`SetBrightness` da sessão, sem root). Controle:
  `luz_scroll` em `sc.AJUSTES["teclado"]` (origem `caps` com prefixo `scrolllock:`).
- **Tecla / ? (Lenovo ABNT2):** no ThinkPad L14 Gen 1 AMD brasileiro ela manda o scancode `0x9d`
  (o kernel lê `KEY_RIGHTCTRL`; o teclado não tem Ctrl direito). `sistema/61-sidera-teclado.hwdb`
  troca por `ro` (a tecla ABNT2), como o systemd já faz para o T14 Gen 1 AMD brasileiro. Casa pelo
  número do produto, então o mesmo modelo com teclado US não é afetado. Para outro modelo: confira
  o keycode (`evdev 97` num teste de teclas = Ctrl direito) e acrescente o `pn` do
  `/sys/class/dmi/id/modalias` no arquivo. Aplicar: `systemd-hwdb update && udevadm trigger -s input`.

### Captura

- **Por que própria:** a captura nativa do Noctalia (`screenshot-region`) só congela, escurece e põe
  borda; não tem barra, modos nem vídeo. A ferramenta `bin/sidera-captura` é GTK4 + PyGObject numa
  camada `overlay` do `gtk4-layer-shell` (namespace `sidera-captura`, teclado exclusivo). O script
  se reexecuta com `LD_PRELOAD=libgtk4-layer-shell.so.0` (a biblioteca precisa vir antes da
  libwayland). Sem o pacote, o Print cai no menu antigo (rofi), com aviso.
- **Congelar:** `grim -o <tela>` e `grim -c` (com cursor); a imagem é desenhada num widget próprio
  (`do_snapshot`) com o escurecimento, a borda `#4F8CFF`, as alças e o vidro da barra (desfoque da
  própria imagem atrás dela). O recorte é feito na resolução física (escala = largura da imagem ÷
  largura lógica). Janela: `umbriel subscribe windows,workspaces` (posição, tamanho, área visível).
- **Depois:** `sc.captura_destino` (nome `Captura AAAA-MM-DD HH-MM-SS.png`), `sc.captura_copiar`
  (`wl-copy`), aviso pelo `notify-send -w` com ações (Editar = `noctalia msg annotate <arquivo>`).
- **Vídeo:** `sc.gravacao_iniciar(audio, regiao, cursor)` → `gpu-screen-recorder -w region -region
  LxA+X+Y` em pontos lógicos (o arquivo sai na resolução física). A pílula (`sidera-captura pilula`,
  camada `sidera-gravando`) fica à esquerda do relógio e some quando a gravação acaba; `Print` com
  gravação ativa = parar. `Super+Print` = `sidera-captura gravar` (tela inteira, áudio padrão).
- **Opções:** `~/.config/sidera/captura.conf` (grupos `captura` e `gravacao` de `sc.AJUSTES`; app →
  Captura; TUI → Captura: foto / vídeo). `MODO`, `TIPO`, `AUDIO`, `CURSOR` e `REGIAO` guardam a
  última escolha. `MENU_ANTIGO="1"` volta ao menu rofi.
- **Testes:** `SIDERA_CAPTURA_FUNDO=<png>` usa uma imagem no lugar da tela (prints sem nada
  pessoal); `SIDERA_CAPTURA_DEMO=capturar` captura sozinho; `=audio` abre o seletor de áudio.

### Digital

- **Leitor e cadastro:** fprintd (+ `fprintd-pam`); o app chama `fprintd-enroll`/`fprintd-verify`
  e traduz as mensagens (`sc.DIGITAL_MSG`). Dedos de outra conta: o fprintd pede a senha de
  administrador. Contas novas: `useradd` + `chpasswd` pelo ajudante.
- **Estilo do bloqueio:** `sc.bloqueio_estilo` (estados em `~/.config/sidera/bloqueio.json`, com o bloqueio anterior inteiro em
  `guardado`). A Constelação usa só widgets nativos `constelacao_*`; foto, nome e marca são PNGs em `~/.local/share/sidera/bloqueio`
  (o nome nunca entra na configuração). Falha no meio volta ao que estava.
- **Bloqueio:** `lockscreen.fingerprint` do Noctalia, que fala direto com o fprintd (sem PAM): dedo
  e senha ao mesmo tempo. O aviso do dedo aparece na faixa acima da senha (`show_unlock_hint` de cada caixa
  `lockscreen-login-box@<tela>`), que o app liga junto com a chave; só texto, nas cores da paleta (o Noctalia 5.8
  não tem ícone nem cor da digital).
- **Idioma no login:** o greetd não chama `setlocale()`, então o `pam_fprintd` falava inglês. Ao ligar o
  login, o ajudante (`greetd-idioma`) compila uma biblioteca de fonte fixa com o `gcc`, instala em
  `/usr/local/lib64/sidera/greetd-idioma.so` e cria `/etc/systemd/system/greetd.service.d/sidera-idioma.conf`
  (`LD_PRELOAD` + `/etc/locale.conf`). Ela só age no processo `greetd`; vale no próximo boot. Desligar o login
  apaga os dois. **Na prática não resolveu: o texto do leitor no login continua em inglês, e ficou assim
  (decisão de 20/12/2026; bloqueio e sudo seguem em português).**
- **Login, sudo, janelas de administrador:** linhas do Sidera nos arquivos PAM `greetd`, `sudo` e
  `polkit-1`, logo acima da linha do `system-auth` e com um comentário `# sidera-digital` acima.
  São três formas, conforme o arquivo (`pam.d(5)`: num `substack` o arquivo incluído conta como
  um módulo no salto; num `include` cada módulo conta sozinho):

| Arquivo | Linha do system-auth | Linhas do Sidera | Efeito |
|---|---|---|---|
| `greetd` | `auth substack system-auth` | `[success=2 default=ignore] pam_unix.so nodelay` e `[success=1 default=ignore] pam_fprintd.so` | Senha certa ou dedo pulam a pilha de senha; o chaveiro (`pam_gnome_keyring`) continua rodando depois. |
| `sudo` | `auth include system-auth` | `sufficient pam_unix.so nodelay` e `sufficient pam_fprintd.so` | Senha primeiro; Enter vazio cai no leitor. Com o salto num `include`, o `pam_deny` do system-auth recusava até o dedo aceito (corrigido em 19/12). |
| `polkit-1` | `auth include system-auth` | só `sufficient pam_fprintd.so` | A janela do Noctalia não envia campo vazio: o dedo vem primeiro; sem dedo em 10 s (ou 3 erros), vale a senha. |

  `pam_fprintd` usa `max-tries=3 timeout=10`. O `authselect` fica sem `with-fingerprint` (senão o
  `system-auth` faria a senha esperar o dedo em todo lugar).
- **Ajudante root:** `/usr/local/libexec/sidera-digital-root` (de `sistema/`), chamado por `pkexec`
  (ação `org.sidera.digital`, `auth_admin_keep`). Só faz operações fechadas: liga/desliga as linhas
  do Sidera (valida a posição, snapshot do snapper e cópia em `/var/lib/sidera/pam-backup` antes),
  liga o Enter vazio do greeter (`allow_empty_password`), tira a digital do authselect e cria/remove
  contas. Desligado e igual ao do pacote, o arquivo de `/etc/pam.d` some e volta o de `/usr/lib/pam.d`.
- **Estado:** `sc.digital_estado()` lê os arquivos PAM (legíveis por todos) e
  `~/.config/sidera/digital.conf` (o que foi ligado). Linhas sumidas (atualização), `.rpmnew`, linhas
  no formato antigo ou `with-fingerprint` no authselect → aviso com Reaplicar. Ajudante instalado
  diferente do repositório → "Atualizar ajudante".
- **Teste sem mexer no sistema:** `pam_start_confdir` (libpam) com cópias dos arquivos numa pasta
  dá para conferir uma pilha nova antes de instalar, com o dedo de verdade:
  `PAM_PASTA=<pasta> ferramentas/digital/testar-pam.py sudo "$USER" ""` (`""` = Enter vazio).
- **Chaveiro:** pela digital o `pam_gnome_keyring` recebe senha vazia, e um chaveiro com senha abre
  travado (aviso "Autenticação necessária"). Nenhuma janela do chaveiro aceita o dedo, porque a senha
  é a chave da criptografia. `sc.chaveiro_situacao()` lê `~/.local/share/keyrings/*.keyring`
  (cabeçalho `GnomeKeyring\n\r\0\n` = com senha; texto = sem senha). `sc.chaveiro_definir_sem_senha()`
  chama `ChangeWithPrompt` (interface interna do gnome-keyring) em cada chaveiro e espera o
  `Completed` do prompt. A senha é digitada só na janela do gnome-keyring. O greeter só começa o PAM no
  Enter (`create_session`), então não há login sem Enter.

### Página inicial do Firefox

- **Página:** HTML, CSS e JS puros (`paginas/nova-aba/`), sem rede além da busca e dos ícones dos
  atalhos (pedidos ao próprio site, `/favicon.ico`). Ajustes, atalhos, tarefas, notas e imagens
  escolhidas na página ficam no `localStorage` do Firefox (`sidera-nova-aba:*`); Exportar/Importar
  levam tudo num JSON. `#config` abre o ⚙; `#config-layout`, `#config-textos`, `#config-busca` abrem a aba.
- **Ligação com o Firefox (sem extensão):** autoconfig. `defaults/pref/sidera-nova-aba.js` aponta
  `general.config.filename` para `sidera-nova-aba.cfg` (com `sandbox_enabled=false`). O `.cfg` lê
  `~/.config/sidera/nova-aba.conf` (`LIGADO`, `URL`) e, ligado, faz `defaultPref("browser.startup.homepage")`
  (janela nova e página inicial) e `AboutNewTab.newTabURL` (nova aba, reaplicado em
  `browser-delayed-startup-finished`). Só `defaultPref`: nada vai para o `prefs.js` do perfil, então
  tirar os dois arquivos (ou `LIGADO="0"`) devolve o padrão. Pasta: a do binário real do `firefox`
  (`readlink -f`) ou `/usr/lib64/firefox` (Fedora), `/usr/lib/firefox` (Arch), `/opt/firefox`. Se já
  houver outro autoconfig (`general.config.filename` em outro `.js`), o Sidera não mexe. Flatpak: só aviso.
- **Por que a paleta vem do app:** em `file://` o Firefox trata cada arquivo como uma origem própria,
  então um `<canvas>` que desenha uma imagem de outro arquivo (mesmo da mesma pasta) fica "tainted" e
  `getImageData` falha; `fetch()` de um JSON local também é recusado. Por isso o app copia a imagem
  para `dados/` (nome com hash, sem cache velho), calcula as cores com o Pillow (`sc.paleta_imagem`:
  caixas de cor, as mais distintas, a mais viva primeiro, clareadas em HSL até contraste 4,5:1 com o
  vidro) e grava tudo em `dados/config.js` (`window.SIDERA_NOVA_ABA`), carregado por `<script src>`,
  que funciona em `file://`. Imagem escolhida dentro da página vira `data:` URL, que o canvas lê: aí a
  página faz a mesma conta. Imagem clara → a página engrossa o vidro e escurece atrás do texto.
- **Desempenho (20/12):** a imagem de fundo é desenhada num `<canvas>` com `ctx.filter = blur()`,
  uma vez por mudança (meia resolução quando desfocada); desenhar uma imagem de outro arquivo é
  permitido em `file://`, só ler os pixels não. Antes, `filter: blur()` no fundo e `backdrop-filter`
  em cada cartão eram refeitos a cada quadro (as estrelas animam por baixo): 248 ms por quadro ao
  mexer num controle (medido sem placa de vídeo), a página parecia não responder. Agora ~43 ms. O
  `backdrop-filter` só volta com **Vidro fosco** (`body.fosco`). Mexer num controle aplica no próximo
  quadro (`aplicar()` junta vários movimentos) e grava 300 ms depois (e no `pagehide`); atalhos só são
  redesenhados quando mudam. Estilo: `cfg.estilo` = `elegante`|`minimalista` (`body.minimalista`).
- **Controle deslizante próprio:** o `<input type="range">` dentro do painel (envolto em `<label>`) não
  arrastava no Firefox do usuário (no teste automatizado arrastava). `deslizar()` agora monta um
  `div role="slider"` que segue o ponteiro (`setPointerCapture`), aceita clique na trilha, setas,
  PageUp/PageDown e Home/End, e anuncia o valor (`aria-valuenow`).
- **Armazenamento:** na abertura a página testa o `localStorage` (gravar e ler); recusado (dados de
  sites bloqueados, janela privativa) → aviso laranja no painel e nada é gravado.
- **Teste com mouse e teclado de verdade:** WebDriver BiDi (`firefox --headless --remote-debugging-port
  9333`, websocket `/session`: `session.new`, `browsingContext.navigate`, `input.performActions`,
  `script.evaluate`). Tempo por quadro: `requestAnimationFrame` enquanto um `input` muda o controle.
- **`index.html` é cópia, não link:** o Firefox segue o link de um `file://` e procuraria `dados/` no
  repositório. `sc.nova_aba_preparar()` recopia quando o do repositório muda (chamado pelo app, pela
  TUI e pelo `instalar.sh --ferramentas`).
- **Avatar do sistema:** `~/.face`, `/var/lib/AccountsService/icons/$USER` e `shell.avatar_path` do
  Noctalia, nessa ordem; a cópia em `dados/` é renovada se o original mudar.
- **App ↔ página:** `config.js` tem `eventos.fundo`/`eventos.avatar` (data da última troca no app). A
  página guarda o que já viu: troca nova no app vence o que foi escolhido na página.
- **Teste sem root:** copie `/usr/lib64/firefox` para uma pasta, ponha os dois arquivos nela e rode
  `XDG_CONFIG_HOME=<pasta> MOZ_HEADLESS=1 <cópia>/firefox --no-remote -profile <perfil novo>`; um trecho a
  mais no `.cfg` da cópia pode escrever com `dump()` a URL da nova aba (perfil com
  `browser.dom.window.dump.enabled`). Prints: `firefox --headless --screenshot arquivo.png <url>`.

### Atualizações

O app, a TUI, o aviso e o ícone da barra são só clientes. Quem busca e instala é o `sidera-atualizador`, um serviço do sistema que acorda pelo D-Bus (`org.sidera.Atualizacoes1`) e dorme sozinho. Nenhuma janela roda como root.

| Parte | Onde |
|---|---|
| Serviço | `/usr/libexec/sidera/sidera-atualizador`, `sidera-atualizador.service` |
| Busca e instalação automática | `sidera-atualizacoes.timer`, de hora em hora; procura a cada 6 horas |
| Parte delicada, ao reiniciar | `sidera-atualizacoes-reinicio.service` arma o `dnf offline` no reinício. Só desligar não arma |
| Quem pode | polkit: `org.sidera.atualizacoes.*`. Administradores na frente do PC configuram e instalam sem senha; trocar o Fedora pede |
| Aviso e ícone | `sidera-avisos.timer` e `sidera-avisos-barra.path`, na sessão; o ícone é um plugin do Noctalia em `/usr/share/sidera/sistema/noctalia` |
| Escolhas e lista do computador | `/var/lib/sidera/atualizacoes` |
| Registro da última instalação | `/run/sidera/atualizar.log` |

- O serviço só aceita nomes de linhas, nunca comandos nem nomes de pacotes vindos do app. Os pacotes vêm dos repositórios ligados, com a assinatura conferida pelo dnf.
- Se alguém usar o `dnf` depois do download, o dnf recusa o que estava preparado. O serviço percebe e prepara de novo.
- O que conta como parte delicada está na expressão `CRITICO`, no começo do `sidera-atualizador`.
- O Fedora seguinte só aparece quando `/usr/share/sidera-repo/fedora-liberado` permite. Esse arquivo vem no `sidera-release-repo`.

**Pontos de restauração** (`sidera_pontos.py`): retratos Btrfs em `sidera-pontos/`, no topo do disco. Antes de cada um, o `/boot` é copiado para `/var/lib/sidera/pontos/boot`, dentro do retrato, porque costuma ser outra partição. Para voltar, o serviço põe no `/boot` os kernels do ponto, cria um sistema novo a partir do retrato e troca os dois nomes de uma vez (`renameat2`). O sistema que sai vira um ponto. Pelo terminal: `sidera-atualizador pontos`, `voltar <id>` e `desistir`. Exige a raiz num subvolume chamado pelo nome, como o Fedora instala.

**Verificar e reparar:** `rpm -V` nos pacotes do Sidera e `dnf reinstall` só dos que têm estrago. Configuração mudada e data de arquivo não contam.

Provas, sem instalar nada no PC:

```sh
dbus-run-session -- python3 ferramentas/sessao-teste/servico-atualizacoes.py
ferramentas/sessao-teste/sessao.sh python3 ferramentas/sessao-teste/atualizacoes.py app     # ou aviso, ou tui
```

### Nanquim e equalizador

- `sidera_nanquim.py`: a troca de estilo. Guarda o `settings.toml` do Noctalia antes de ligar, escreve só as chaves do estilo e, ao voltar, devolve o arquivo
  idêntico se nada mais mudou; senão, devolve chave por chave e mantém o que a pessoa mudou. Se o Noctalia recusar, volta o arquivo de antes.
- `sidera_nanquim_arte.py` desenha (Cairo) o papel, a página do bloqueio, o disco e a retícula. Retícula: preencher fileira por fileira; num traçado só, o Cairo leva segundos.
- `sidera_nanquim_janelas.py`, `_papeis.py` e `_musica.py`: as janelas de `sidera-nanquim papeis|musica` (gtk4-layer-shell, por `LD_PRELOAD`).
- `sidera_nanquim_bloqueio.py`: a página é a imagem de fundo do bloqueio; hora, clima, botões e senha são widgets do Noctalia. `sidera-nanquim bloqueou`,
  chamado pelo gancho `session_locked`, desenha sistema, avisos e disco em `$XDG_RUNTIME_DIR/sidera-nanquim-bloqueio` (memória, pasta 0700) e troca o
  `image_path` do widget; o Noctalia não relê o mesmo arquivo. Sai no `session_unlocked` e apaga as figuras. Os avisos são lidos pelo `busctl monitor` da
  sessão, só com a tela bloqueada; com "Ocultar o conteúdo", o texto nem é guardado.
- `sidera_som.py`: um `filter-chain` do PipeWire com `filter.smart`, no serviço de usuário `sidera-equalizador.service`. O ganho geral desce só o que a curva
  passa de 0 dB. Desligado, o serviço não existe.
- Saídas sempre prontas: `~/.config/wireplumber/wireplumber.conf.d/60-sidera-som.conf` com `session.suspend-timeout-seconds = 0` e `node.always-process = true` nas saídas ALSA. Ligar ou desligar reinicia o WirePlumber (`sidera_som.py acordada sim|nao`).
- Testes, todos em sessão isolada (`ferramentas/sessao-teste/`): `sessao.sh python3 nanquim.py troca|opcoes|paletas|app|papeis|musica|modular PASTA`, `som.sh`, e
  `bloqueio.sh PASTA` (`VERSAO=pb|cor` para dividir), que trava a tela com um PAM de mentira, num espaço de nomes próprio: a senha errada do teste nunca chega à sua conta.

## Segurança e recuperação

- Nada pessoal no repositório: caminhos viram marcadores (`@HOME@`, `@IMAGENS@`, …), a escala
  desta tela fica fora, prints são recortados nas janelas. Antes de publicar: gitleaks, busca por
  IPs, e-mails e `/home/`, shellcheck e instalação de teste em containers.
- Cada instalação guarda o que substituir em `~/backup-sidera-<data>/`.
- Snapper (Btrfs) cria pontos antes e depois de cada `dnf`; o app cria pontos manuais.
- No login (10 s depois), `checar-login` aplica o perfil do notebook e valida Umbriel, Noctalia,
  rofi e zsh. Tudo válido → o commit atual vira o "último funcionando". Algo quebrado (por exemplo
  depois de atualizar o Noctalia ou o Umbriel) → notificação com **Restaurar último funcionando**,
  que reinstala as configs daquele commit (worktree temporário + `instalar.sh --so-configs`).
- O relatório de diagnóstico troca a pasta pessoal por `~` e o nome do usuário por `<usuário>`.
- `sudo` nunca roda sozinho: o instalador pede, e o app só usa o que a regra udev permite.

## Instalação

**Por RPM** ([detalhes](pacotes-rpm.md)): `sc.DADOS` = onde estão código, guias e páginas (`/usr/share/sidera`); `sc.REPO` = histórico
git da pessoa (`~/.local/share/sidera/historico`, só configurações). Num clone, os dois são a mesma pasta. `sidera-preparar` chama
`instalar.sh --pessoa`; a sessão `sidera.desktop` faz isso na primeira entrada e abre o Umbriel. O ajudante root fica em
`/usr/libexec/sidera/`.

**Fedora, tudo de uma vez:** `./instalar-sidera.sh` faz snapshot, repositórios, `dnf upgrade`, codecs, o `instalar.sh`, o Sidera Música
em RPM (app e versão de terminal, comando `sm`) e a Vésper no terminal. Os dois últimos vêm dos Releases, conferidos por sha256.
Opções: `--dry-run`, `--so-programas` (só o Sidera Música e a Vésper), `--sem-musica`, `--sem-vesper-fetch`, `--sem-greeter`, `--sem-atualizar`, `--sem-boot`.

`./instalar.sh` detecta a distro (Fedora e Arch principais; Debian/Ubuntu e openSUSE como
tentativa), a tela e a escala, a bateria, o leitor de digital, o Btrfs e as pastas do usuário.
Opções: `--dry-run`, `--so-configs` (só configs), `--ferramentas` (só os links de `~/.local/bin`
para `bin/`, com backup do que existir e remoção de links quebrados; também coloca a página inicial do Firefox no lugar), `--sim`, `--sem-firefox` (não liga a página inicial no Firefox; sem a opção, pergunta e instala o autoconfig com sudo). `--greeter`/`--sem-greeter`: troca (ou não) a tela de login pelo Noctalia Greeter
(`tela_de_login`: greetd → `noctalia-greeter-session`, `sistema/greeter.toml` com o usuário, fonte Outfit em
`/usr/local/share/fonts`, gerenciador antigo só desativado, backup em `/root/backup-greeter-<data>`; sem a opção, pergunta). Os nomes dos pacotes por distro estão em
`pacotes.conf` (item `firefox`, condição `firefox` = sem `--sem-firefox`; item `documentos` = `markdown-it-py`,
WebKitGTK 6 e poppler para `ferramentas/guia-pdf/`).

No Fedora, `instala_pacotes` faz: `rpm -q --whatprovides` (já instalado) → `dnf repoquery
--available` nos repositórios habilitados (ou `--whatprovides`, para nome renomeado/virtual) →
o resto vai para `procura_externa`: cada fonte conhecida (Terra, RPM Fusion free/nonfree) e até
10 projetos da busca do COPR (`api_3/project/search`, só os com build `fedora-<versão>-<arq>`)
são conferidos SEM habilitar nada, com `dnf repoquery --repofrompath <id>,<url> --repo <id>`.
A lista mostra no máximo 5 do COPR; o usuário escolhe pelo número (0 pula). Sem terminal, pula e
anota em "instalar manualmente", a menos que `--externos`. Conflito na instalação → pergunta
antes de `--allowerasing`. `--procurar <pacote…>` roda só a busca. Gravação de tela no Fedora
precisa do driver VA-API do RPM Fusion (`mesa-va-drivers-freeworld` na AMD, `intel-media-driver`
na Intel): itens `video-amd`/`video-intel` do `pacotes.conf`, condição pela placa (`detecta_gpu`,
`/sys/class/drm/card*/device/vendor`).
Na AMD é `dnf install`, não `swap`: os arquivos vão para `/usr/lib64/dri-freeworld` e não
conflitam com o `mesa-dri-drivers` (o dnf só atualiza o mesa para a mesma versão). Conferir com
`vainfo` (linhas `VAEntrypointEncSlice`) e `gpu-screen-recorder --info` (seção `video_codecs`).
O ffmpeg do Fedora não decodifica H.264 (só o openh264): para inspecionar uma gravação use o
`ffprobe -hide_banner arquivo` (o modo JSON falha) ou um player como o mpv/Celluloid.

**Tela de boot (Fedora):** `tela_de_boot` roda `iso/plymouth-sidera/instalar-neste-pc.sh aplicar` no fim da instalação (`--sem-boot` pula).
O script instala o `plymouth-plugin-script` e o `plymouth-plugin-label` (sem o segundo, o Plymouth cai com um tema de roteiro), guarda o initramfs em `/var/lib/sidera-boot` e refaz só o do kernel do próximo boot (o padrão do
GRUB). Só troca se o novo tiver o tema e, com disco criptografado, a criptografia. No app: `sc.boot_status`, `sc.boot_aplicar(escolha)` (pkexec), `sc.BOOT_TELAS`; a escolha fica em
`~/.config/sidera/boot.json`. Telas: `sidera`, `sidera-estrela`, `sidera-nanquim-pb` e `sidera-nanquim-cor` (as duas últimas saem de `iso/plymouth-sidera/ferramentas/nanquim.py`).
Provas: `iso/plymouth-sidera/ferramentas/vm-teste.sh <pasta>` (máquina virtual com disco criptografado), `testar-telas.sh` (trocas, no contêiner) e `nanquim.py boot` (a opção).

**Tela de login:** `bin/sidera_login.py` (desenho, `status`, `aplicar`, `lembrete`) e `sistema/sidera-login-root` (pkexec, `org.sidera.login`). O Noctalia Greeter só aceita cores,
cantos, relógio e fundo: os quadros são desenhados numa imagem do tamanho da tela, em `/usr/local/share/sidera/login`. O ajudante recebe cores e imagem pela entrada, confere tudo, troca
só a aparência em `greeter.toml` (bloco marcado, no fim), repete o fundo nos monitores que o Sync do Noctalia configurou e guarda o que trocou em `/var/lib/sidera-login/antes.json`.
O que está aplicado fica em `/etc/sidera/login.conf`. Provas: `sessao.sh python3 login.py opcao|telas` (o greeter de verdade com um greetd de mentira).

**Desinstalar:** `./desinstalar.sh` (`--dry-run`, `--sim`) desfaz, com pergunta, o que já tem
desinstalação: hoje a página inicial do Firefox (tira os dois arquivos do autoconfig de toda pasta de
Firefox encontrada, apaga `nova-aba.conf` e `~/.local/share/sidera/nova-aba`). Tarefas e notas ficam
no armazenamento do Firefox até limpar os dados de sites. O resto do tema ainda volta pelo backup
`~/backup-sidera-<data>` e pelo git.

## O que não muda pela interface

| Item | Motivo | Plano |
|---|---|---|
| Desligar um atalho que vem do pacote do Umbriel | O Umbriel 1.1 não tem "desligar atalho" | Esperar suporte no Umbriel |
| Autostart e variáveis de ambiente do Umbriel | Erro aqui impede a sessão de abrir | Editor com validação e prévia |
| Outras regras de janela por app e desfoque por camada | Opções avançadas, pouco usadas | Editor de regras |
| TrackPoint | Depende do hardware | Controle quando for mexido |
| Teclas do rofi | Mudam o layout do tema | Controle quando forem mexidas |
| Aliases do zsh, conteúdo do starship e do fastfetch | Vêm de outro repositório do usuário | Ajustar lá; o Sidera só escolhe o prompt |
| Aliases de fonte (fontconfig) e Qt (qt6ct) | Qt tem app próprio | Fica no qt6ct |
| Regra udev da bateria, ações do snapper | Precisam de root | Ficam no instalador |
| Lembrar tamanho/posição por app, ímã, terços, redimensionar duas juntas | Não existem no Umbriel 1.1 | Esperar o Umbriel |
| Progresso e fila na Música, texto estilo fastfetch, comportamento por widget | Não existem no Noctalia 5.8 | Esperar o Noctalia |
| Altura e alinhamento da Central de controle | Não existem no Noctalia 5.8 | Esperar o Noctalia |
| Driver de gravação de tela | Instala pacote com sudo e repositório externo | `instalar.sh` oferece (pergunta); comandos manuais no `pacotes.conf` (testado no Fedora 45) |
| Tela de login (greeter) | Troca o GDM; só com confirmação explícita | `instalar.sh` pergunta (`--greeter`/`--sem-greeter`) |
| Texto do leitor de digital no login em inglês | O greetd não ativa o idioma; a biblioteca `greetd-idioma` não resolveu | Aceito como está (20/12/2026) |

O resto do Noctalia (barra, notificações, Central…) que o app não cobre está nas Configurações do
Noctalia (`Super+,`).

## Histórico e prints

Cada mudança registra uma linha no histórico (README e doc online): data, o que mudou, commit,
como desfazer e onde fica na interface. Prints antes/depois ficam em
`docs/prints/AAAA-MM-DD-<etapa>-{antes,depois}-*.png`, recortados nas janelas.
