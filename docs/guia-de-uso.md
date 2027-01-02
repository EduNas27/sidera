# Guia de uso do Sidera

Como usar e ajustar o Sidera pela interface: o app (`Super+I`), o menu no terminal
(`Super+Shift+Enter`) e o botão ⚙ da barra. Nada aqui pede para editar arquivo.

## Sumário

- [Como o app funciona](#como-o-app-funciona)
- [Botão do Sidera na barra](#botão-do-sidera-na-barra)
- [Seções do app](#seções-do-app)
- [Menu no terminal](#menu-no-terminal)
- [Idioma](#idioma)
- [Teclado](#teclado)
- [Digital](#digital)
- [Página inicial do Firefox](#página-inicial-do-firefox)
- [Sidera Galeria](#sidera-galeria)
- [Arquivos (Luciole)](#arquivos-luciole)
- [Vésper, a mascote](#vésper-a-mascote)
- [Aparência Nanquim](#aparência-nanquim)
- [Equalizador](#equalizador)
- [Bloqueio Constelação](#bloqueio-constelação)
- [Constelação, o monitor de sistema](#constelação-o-monitor-de-sistema)
- [Perfis por notebook](#perfis-por-notebook)
- [Desfazer e recuperar](#desfazer-e-recuperar)
- [O que não muda pela interface](#o-que-não-muda-pela-interface)
- [Atualizações](#atualizações)
- [Sobre o sistema e foto do perfil](#sobre-o-sistema-e-foto-do-perfil)

## Como o app funciona

- **Vale na hora.** Cada ajuste é aplicado assim que você muda o controle (números esperam você
  parar de clicar). O aviso embaixo tem **Desfazer** por alguns segundos.
- **Voltar ao padrão.** A seta ↶ aparece ao lado do que mudou; a do título do grupo volta tudo dele.
- **Mais opções.** Os ajustes finos ficam recolhidos no fim de cada grupo. A lista completa está em
  [Todas as opções](opcoes.md).
- **Prévia de 15 s.** Escala da tela, tamanho da interface e atalhos perguntam "Manter?". Sem
  resposta, voltam sozinhos, mesmo que o app feche.
- **Validado.** Antes de ficar, a configuração é conferida pelo Umbriel ou pelo Noctalia; se
  falhar, volta ao que era e o aviso diz o motivo.
- **Gravado.** Cada mudança vira um commit no clone do Sidera (o histórico completo).
- **Busca.** `Ctrl+F` acha qualquer opção ou atalho e leva até ela, com destaque.
- **Ajuda.** Toda opção tem uma explicação curta; o ícone ⓘ de cada grupo abre esta ajuda.

## Botão do Sidera na barra

O ícone ⚙ ao lado do layout do teclado. Clique: ações rápidas (papel de parede, paleta, escala
com prévia, editar e concluir os widgets, abrir o app, ajuda). Clique direito: abre o app. Se ele
sumir da barra: App → Barra e dock → Botão do Sidera → Pôr na barra.

## Seções do app

| Seção | O que dá para fazer |
|---|---|
| Mascote | A Vésper em todo lugar, só a estrela ou uma chave para cada lugar. |
| Papel de parede | Clicar numa miniatura aplica. Importar imagem: recortar, preencher, ajustar ou usar como está; o original não muda. Transição, encaixe e troca automática. |
| Papéis da Vésper | Seis modelos prontos, modo livre por camadas e os que você guardou, montados na resolução da sua tela. Use na área de trabalho ou no bloqueio, volte ao de antes ou salve em PNG. Em Movimento, animação e troca automática. |
| Papéis animados | Um vídeo em repetição como papel de parede, com som opcional. Pausa sozinho com a tela coberta, bloqueada ou na bateria. |
| Tela de bloqueio | Estilo (Meu atual ou Constelação, com ou sem a Vésper e os botões de energia), fundo com prévia, editor, aparência (desfoque, escurecer) e bloquear, apagar ou suspender sozinho. |
| Banner do launcher | Imagem do topo do launcher: posições prontas ou modo Livre, em que você arrasta a moldura para qualquer ponto e puxa os cantos para o zoom (setas, + e − no teclado). No menu de terminal, os mesmos ajustes em %. |
| Aparência | Estilo Sidera ou Nanquim ([detalhes](#aparência-nanquim)), estilos prontos (Sidera, Vidro, Macio, Foco, Leve), paleta e estilo das áreas. |
| Tela e escala | Escala da tela e tamanho da interface, com prévia; luz noturna. |
| Barra e dock | Altura, texto, cápsulas, margens, relógio, posição, esconder sozinha; itens de cada lado; dock opcional. |
| Launcher | Largura, fonte, itens visíveis, colunas, ícones, cantos e altura do banner; modos e ordem. |
| Janelas | Borda, cantos, espaço, transparência, escurecer, barra de título, brilho, vidro, sombra, foco e encaixe (arrastando e pelo teclado). |
| Animações | Velocidade, mola, abrir, fechar, trocar de área, cada movimento em separado e a visão geral. |
| Painéis e avisos | Fundo, cantos e velocidade dos painéis; avisos de volume, brilho e teclas; Alt+Tab. |
| Mouse e gestos | Touchpad, mouse, gestos de 3 e 4 dedos, cursor e cantos quentes. |
| Widgets | Sistema, Música, Frase e GIF: ligar, estilo, tamanho, comportamento com as janelas, posição na tela; texto da frase, GIF e player do launcher. |
| Som | Equalizador de dez faixas para o sistema todo, com ajustes prontos e os seus. |
| Notificações e Central | Posição, tempo, largura, limite, nome do app, botões, som; Central: largura, barra lateral, botão de sessão, visualizador, quais abas aparecem (o brilho da tela fica na aba Monitor) e os até seis atalhos rápidos da aba Início. |
| Terminal e shell | Kitty (fonte, tamanho, opacidade, espaço interno, cursor, histórico) e zsh (Vésper ou fastfetch ao abrir e no Ctrl+L, prompt). |
| Captura | Foto (pasta, formato PNG/JPG, copiar, salvar, avisar com miniatura, cursor, menu antigo) e vídeo (pasta, áudio padrão, quadros por segundo, qualidade); atalhos do Print. |
| Digital | Desenho das duas mãos: clicar num dedo cadastra (anel com os toques) ou testa; apagar um dedo ou todos; outras pessoas em contas próprias; onde a digital vale (bloqueio, login, sudo, janelas de administrador). |
| Atalhos | Adicionar atalho (abrir um app, rodar um comando ou uma ação do sistema, com nome opcional); ✎ edita nome, ação e tecla ou remove (com Desfazer); clicar na tecla só troca a combinação (prévia de 15 s), inclusive Fn e mídia; conflitos são avisados. |
| Navegador | Página inicial do Sidera no Firefox (nova aba e janela nova): ligar/desligar, instalar a ligação com o Firefox (senha uma vez), fundo (imagem, papel de parede atual ou nenhum, com as cores tiradas dela), avatar (do sistema, imagem ou nenhum) e abrir as configurações da página. |
| Sistema | Teclado (modelo, layouts, teclados conhecidos), repetição, Caps Lock, teclas especiais (passo e aviso na tela do brilho), sons, bateria, tela de boot, foto do perfil, backup. |
| Arquivos e mídia | Gerenciador de arquivos (Luciole), Sidera Galeria, aplicativos padrão, miniaturas (limite, limpar cache, corrigir vídeos) e enviar para o celular pelo KDE Connect. |
| Sobre e diagnóstico | Versões, validar tudo, registros, relatório sem dados pessoais, restaurar o último funcionando, perfis. |
| Ajuda | Este guia, o guia rápido, a referência técnica e o que cada opção faz. |

**Captura (`Print`).** A tela congela, escurece e a área escolhida fica clara, com borda azul e o
tamanho em cima. Arraste para criar outra área, o meio para mover e as bordas ou cantos para
mudar o tamanho. Na barra de vidro: Área, Tela, Janela (passe o mouse sobre a janela e clique),
o círculo que captura, Foto ou Vídeo, o áudio (no Vídeo), o cursor e o ✕. `Enter` captura, `Esc`
cancela; o último modo fica lembrado. Depois da foto vem um aviso com miniatura: Abrir, Pasta ou
Editar (abre a anotação do Noctalia). Gravando, um ponto vermelho, o tempo e o ■ aparecem ao lado
do relógio; `Print` de novo também para. `Super+Print` grava a tela inteira direto.

O fastfetch ao abrir o terminal roda pelo próprio Kitty, antes do zsh, e só aparece no Kitty aberto direto: não em ssh, no terminal do
VS Code, em scripts ou num zsh dentro de outro.
Para trocar pelo desenho da Vésper ou deixar o terminal limpo, mude **Vésper: o que aparece ao abrir** e **no Ctrl+L** nessa seção
(ou use o comando `vesper-fetch`). Tudo sobre isso: [Vésper no terminal](https://github.com/sideralinux/sidera/blob/main/docs/vesper-fetch.md).

O comando `sm` abre o Sidera Música no terminal. `?` mostra as teclas. Passo a passo:
[manual do Sidera Música no terminal](https://github.com/sideralinux/sidera-music/blob/main/docs/manual-sidera-musica-tui.md).

## Menu no terminal

`Super+Shift+Enter` (comando `sidera`): as mesmas opções em modo texto. `/` busca; cada tela de
ajustes tem Aplicar, Desfazer e Preencher com o padrão. Como o terminal não recebe a tecla Super, atalhos são digitados
(por exemplo `Super+Shift+K`). Em "Atalhos": Adicionar…, Editar… e Remover (clique duas vezes para
confirmar).

## Idioma

**App → Sistema → Idioma** (no terminal, "Idioma dos programas do Sidera"): o português, outra língua da lista ou a mesma do sistema. Vale quando cada programa abre.

Muda o app, o menu no terminal, a Ajuda, as outras ferramentas, o Constelação e o Sidera Música. O que ainda não foi traduzido aparece em português. A barra, as notificações do sistema e os outros programas seguem a língua do Fedora.

## Teclado

- **Padrão: ABNT2** em todos os teclados (modelo e layout em App → Sistema → Teclado).
- **Teclado externo novo:** ao conectar um teclado que o Sidera nunca viu, uma notificação pergunta
  o layout (ABNT2, US ou US Internacional). A resposta fica lembrada pelo nome do aparelho; fechar
  sem escolher deixa ABNT2.
- **Teclados conhecidos** (App → Sistema; no menu de terminal, Teclado): trocar o layout de cada
  um, esquecer (ele pergunta de novo) e ligar ou desligar a pergunta.
- **Luz pelo Scroll Lock:** muitos teclados USB com luz (os "gamer" baratos) acendem a luz pelo
  LED do Scroll Lock, que o Wayland deixa apagado. Com "Luz do teclado pelo Scroll Lock" ligado
  (App → Sistema → Teclado; ligado por padrão), a luz acende sozinha ao conectar o teclado e a tecla
  Scroll Lock liga e desliga. Logo depois de conectar, a primeira vez que se aperta Scroll Lock a luz
  continua acesa; da segunda em diante ela alterna.
- **Tecla / ? do ThinkPad brasileiro:** alguns notebooks Lenovo mandam essa tecla como se fosse o
  Ctrl direito. O instalador corrige no sistema (regra do udev); veja a
  [referência técnica](referencia-tecnica.md#teclado-e-tela).

## Digital

Para notebooks com leitor de digital (no ThinkPad L14, o leitor fica no botão de ligar). App →
Digital (no menu de terminal, Digital).

- **Cadastrar:** clique num dedo do desenho e encoste o dedo várias vezes, mudando um pouco a
  posição, até o anel fechar. Os dedos acesos já estão cadastrados; clicar num deles oferece
  Testar e Apagar. Cabem 10 dedos por conta.
- **Outras pessoas:** "+ Adicionar pessoa" cria uma conta própria no sistema (com a senha dela) e
  ela cadastra os dedos dela ali.
- **Onde vale** (a senha sempre continua funcionando):

| Lugar | Como usar |
|---|---|
| Tela de bloqueio | Encoste o dedo ou digite a senha, o que vier primeiro. A faixa acima da senha mostra "Posicione seu dedo no leitor". |
| Tela de login | Digite a senha, ou aperte Enter com o campo vazio e encoste o dedo. O texto do leitor sai em português a partir do boot seguinte ao ligar. |
| sudo no terminal | Digite a senha, ou aperte Enter com o campo vazio e encoste o dedo. |
| Janelas de senha de administrador | Encoste o dedo assim que a janela abrir. Para usar a senha, espere uns 10 s (ou erre o dedo 3 vezes) e digite. A janela do Noctalia não aceita Enter vazio, por isso ali o dedo vem primeiro. |

- **Chaveiro:** a digital não guarda a sua senha, então não consegue abrir o chaveiro (senhas do
  Wi-Fi, do navegador…): entrando pela digital, ele pede a senha uma vez. Para ele abrir sozinho,
  ligue **Chaveiro abre sozinho (sem senha)**. Abre a janela do chaveiro: digite a senha atual e
  deixe a nova em branco (uma janela por chaveiro). As senhas salvas passam a ficar protegidas só
  pela criptografia do disco. Para voltar, desligue a chave e escolha uma senha (a mesma da conta
  abre o chaveiro sozinho no login por senha).
- Na primeira vez, o app pede para instalar o **ajudante da digital** (pede a senha de
  administrador uma vez). Se uma atualização do sistema desfizer algo, aparece um aviso com
  **Reaplicar**.

## Página inicial do Firefox

A nova aba e a janela nova do Firefox abrem a página do Sidera: avatar e saudação com o seu nome,
relógio grande, data, busca, atalhos, tarefas, notas e uma frase no rodapé, em vidro sobre a
imagem de fundo e um céu estrelado discreto.

- **Ligar:** App → Navegador → Usar a página do Sidera. Da primeira vez, toque em **Instalar** (a
  ligação com o Firefox pede a senha uma vez). Vale ao fechar e abrir o Firefox.
- **Fundo e avatar pelo app:** Navegador → Trocar fundo (ou Usar o papel de parede atual) e Avatar
  (do sistema, imagem ou nenhum). As cores da imagem são tiradas pelo app e aparecem nos botões de cor.
- **Ajustar a página:** o ⚙ no canto (ou App → Navegador → Configurações da página) abre um painel
  à direita. Tudo muda na hora (textos enquanto você digita); **Restaurar padrão** volta ao início
  e **Pronto** fecha.
  - *Estilo (no topo do painel):* **Elegante** (vidro, cartões, tarefas, notas, frase, estrelas) ou
    **Minimalista** (só saudação, relógio, busca numa linha e atalhos em círculos, sem cartões). O
    Minimalista esconde tarefas, notas, frase, botões de cor e estrelas; dá para religar cada um em
    Layout e widgets. Voltar ao Elegante mostra tudo de novo.
  - *Fundo e cores:* imagem, ajuste (preencher, ajustar, centralizar), desfoque, escurecimento,
    estrelas, cor de destaque (Azul, Rosa, Da imagem ou Personalizada), cores da imagem, vidro
    (transparência, arredondamento e **Vidro fosco**, que desfoca atrás dos cartões: mais bonito com
    fundo nítido, mais pesado).
  - *Layout e widgets:* ligar e reordenar cada item, avatar, botões de cor, tamanho do relógio,
    atalhos por linha, tarefas e notas no meio ou numa coluna, posição, altura e largura do bloco, escala.
  - *Textos e fonte:* nome, avatar (fonte, tamanho, borda), saudações por horário (`{nome}` vira o
    seu nome), frases do rodapé (uma por linha), 12h/24h, segundos, data, fonte e tamanho.
  - *Busca e backup:* DuckDuckGo, Google, Brave ou um endereço com `%s`; atalhos na mesma aba ou em
    nova; Exportar/Importar tudo num arquivo JSON.
- **Atalhos:** passe o mouse: ✎ edita, ✕ remove; arraste para mudar a ordem; "+ Adicionar atalho"
  aparece embaixo. Ícone em letras ou o do próprio site.
- **Botões de cor:** os três círculos no topo trocam Azul, Rosa e Da imagem (dá para esconder).
- **Desligar:** App → Navegador → desligue a chave (o Firefox volta ao padrão ao reabrir).
  `./desinstalar.sh` tira também a ligação com o Firefox.
- Só o Firefox da distro (Fedora ou Arch). O Firefox em Flatpak não aceita a ligação: o app avisa.
- **Aviso laranja no painel** ("Este Firefox não deixa a página guardar dados"): o Firefox está
  bloqueando os dados de sites (ou é uma janela privativa). A página funciona, mas esquece os ajustes
  ao fechar a aba; fundo e avatar escolhidos pelo app continuam valendo.

## Sidera Galeria

Fotos, GIFs, vídeos e áudios da pasta num rolo só, como a galeria do celular, com zoom e editor. Abra **Sidera Galeria** no
launcher; a pasta 🗀 escolhe outro lugar (fica lembrado) e Tudo, Fotos, Vídeos e GIFs filtram.
A aba **Álbuns** mostra cada pasta como um álbum, com capa, nome e quantidade; o álbum aberto tem os
mesmos filtros e o mesmo ▶. Clique numa miniatura e deslize: vídeo e GIF já saem tocando. **Reproduzir tudo** (▶ na grade)
passa a pasta inteira sozinho e recomeça no fim. O menu ☰ tem *Incluir subpastas* e *Segundos por foto*.

| Tecla | O que faz |
|---|---|
| `N` / `M` ou `←` / `→` | Anterior / próximo; na tela inicial, aba Fotos / Álbuns |
| `Espaço` | Pausar ou continuar o vídeo |
| `,` / `.` | Voltar / avançar 5 s |
| `C` / `V`, `X` | Volume − / +, mudo |
| `B` | Reproduzir tudo |
| `A` / `S`, roda com `Ctrl`, pinça | Zoom − / +, em fotos e vídeos (na grade, muda o tamanho das miniaturas) |
| `Z` ou dois cliques, `0`, `1` | Aproximar ou voltar, ajustar à janela, tamanho real |
| `D` ou `E` | Editar |
| `F` ou `F11`, `Esc` | Tela cheia, voltar |
| `F5` | Reler a pasta |

Com a imagem aproximada, arraste para andar por ela. **Áudios** têm filtro próprio na grade.

### Editar

Abra o arquivo e clique no lápis, ou use o botão direito no Luciole → **Scripts → Editar na Galeria**.
O original nunca muda: **Salvar cópia** (`Ctrl+S`) cria "nome (editado)" na mesma pasta.

| Arquivo | O que dá para fazer |
|---|---|
| Foto | Girar, espelhar, recortar (livre ou em proporção), brilho, contraste, cor, tamanho e formato (JPG, PNG, WebP) |
| Vídeo | Tudo da foto, mais: ficar com um trecho ou tirar um pedaço, velocidade, som (volume, igualar, diminuir chiado, sem som), começo e fim suaves, salvar como GIF ou só o som, guardar um quadro como foto |
| Áudio | Trecho, velocidade, volume, igualar, diminuir chiado, começo e fim suaves e formato (MP3, M4A, Opus, FLAC, WAV) |

No editor: `N` e `M` marcam começo e fim, `Espaço` toca, `,` e `.` andam um pouco, `Esc` sai. *Cortar sem
reconverter* é rápido e não perde qualidade, mas o corte pode começar um pouco antes. A cópia de uma foto
sai sem os dados da câmera e do local. Precisa do `ffmpeg`.

As preferências ficam em **App → Arquivos e mídia → Sidera Galeria**.

## Arquivos (Luciole)

**App → Arquivos e mídia** reúne o gerenciador de arquivos:

- **Exibição:** lista, grade ou colunas, tamanho dos ícones, ordem, ocultos, prévia, datas.
- **Uso:** um ou dois cliques, o que acontece ao digitar e ao arrastar, confirmações, abas.
- **Aparência:** cores da paleta do Sidera, opacidade, barra lateral e botões.
- **Colunas** da lista e a **janela de escolher arquivo** dos programas.
- **Aplicativos padrão:** qual programa abre fotos, vídeos, músicas, PDF, texto, compactados e links.
- **Miniaturas** e **Enviar para o celular**.

## Vésper, a mascote

A Vésper tem 50 papéis de parede em **App → Papel de parede**, nos grupos Vésper, Natal e Yandere. Mais dois
fundos feitos para o bloqueio aparecem só em **Tela de bloqueio**. Ela também recebe você em **App → Sobre e
diagnóstico**, na Galeria quando a pasta está vazia, na tela de boot, na capa dos guias em PDF e, se quiser, no terminal.

### Onde ela aparece

**App → Mascote** (no menu do terminal, "Mascote"):

| Modo | O que acontece |
|---|---|
| Em todo lugar | Ela aparece em todas as telas previstas |
| Só a estrela | Nenhuma imagem ou fala dela; a estrela do Sidera fica no lugar |
| Escolher onde | Uma chave para cada lugar. As chaves ficam guardadas se você mudar de modo e voltar |

- **Da sua conta:** bloqueio, launcher, papel de parede padrão, avisos e apps, página inicial do navegador e Fastfetch. Muda na hora. Papel de parede e banner que você escolheu não são trocados.
- **Do computador inteiro:** boot e login. Pedem a senha de administrador; o boot leva cerca de um minuto. Se falhar, o anterior continua.
- **Na instalação pela ISO**, você escolhe entre as duas primeiras, e isso vira o padrão do computador e das contas novas. Quem já usa o Sidera não vê mudança até escolher.

### Papéis montados

**App → Papéis da Vésper** (no menu do terminal, "Papéis da Vésper"). Funciona sem internet: só precisa dos desenhos dela (pacote `sidera-arte-vesper`). [In English](vesper-wallpapers.en.md).

- **Modelos:** Luar, Natal, Lado B, Duas Vésper, Moldura e Minha imagem. Suas trocas ficam guardadas em cada um; **Voltar ao modelo original** desfaz.
- **Livre:** o seu papel por camadas: Vésper (normal ou chibi), texto, marca do Sidera, lua, constelação, brilho e poeira, moldura, céu e imagens suas.
  - Arraste para mover e puxe os cantos para mudar o tamanho; perto das bordas e do centro ela encaixa, com uma guia. Setas andam 1 pixel; com Shift, 10.
  - Ctrl+Z desfaz, Ctrl+Shift+Z refaz, Ctrl+D duplica e Delete apaga. Na lista, o olho esconde e o cadeado bloqueia.
  - O tracejado mostra o que a barra e os widgets cobrem. Não sai na imagem; em **Mostrar**, troque para o bloqueio ou desligue.
  - **Outro céu** (com a camada Céu escolhida) sorteia estrelas e cores.
  - O app avisa quando ela fica solta no ar (**Encostar embaixo** resolve), quando o texto some no fundo e quando uma imagem vai borrar.
  - O que está aberto fica guardado ao fechar o app. No terminal, cada campo é mudado pelo valor.
- **Meus:** o que você guardou com **Guardar em Meus**. Abra, renomeie, duplique, apague (com confirmação), use ou salve em PNG.
- **Cabelo:** longo ou curto, em todas as roupas, nos modelos e no Livre.
- **Usar no bloqueio:** põe o papel como fundo da tela de bloqueio. Relógio, senha e estilo continuam os mesmos; **Voltar bloqueio** devolve o fundo anterior. No Livre, escolha **Mostrar: bloqueio** para ver onde ficam o relógio e a senha.
- **Movimento:** aba com a animação e a troca automática, as duas desligadas de fábrica.
  - Animação **Leve** (estrelas piscando) ou **Completa** (ela também respira e pisca, e a poeira sobe). Só anima papéis aplicados por esta seção.
    Para com janela cobrindo a tela, tela cheia, tela bloqueada e, se você deixar assim, na bateria.
  - Troca automática **por data** ou **por horário**, nesta ordem de força.
    Se você trocar à mão, o seu papel fica até a próxima mudança.
- **Usar na área de trabalho:** em todos os monitores ou em um só. O login não muda.
- **Voltar área de trabalho** (no terminal, **Voltar ao de antes**): devolve o papel anterior. Clicar de novo desfaz a volta.
- **Sem borrar:** o desenho dela nunca é ampliado. Numa tela 4K ela aparece menor, e o app avisa.

## Papéis animados

App → **Papéis animados** (na TUI, o mesmo nome): um vídeo seu em repetição na área de trabalho.

- **Adicionar vídeo…** aceita mp4, webm, mkv e mov e guarda uma cópia; o original não muda. Clique na miniatura para usar.
- A lista se atualiza sozinha, também com vídeos copiados direto para `~/.local/share/sidera/videos`.
- O vídeo fica por cima do papel de parede e da animação da Vésper até você escolher **Nenhum**.
- **Com janela na frente:** **Parar** (de fábrica) pausa quando as janelas cobrem a tela; **Continuar, menos em tela cheia** e **Continuar sempre**
  deixam ver o movimento por trás do vidro, e gastam mais. **Na bateria** escolhe parar ou manter. As duas valem também para a animação da Vésper.
- Com a tela bloqueada, sempre pausa.
- O som vem desligado. Com dois monitores, só um toca o som.
- Precisa do `mpvpaper`; se faltar, o app oferece **Instalar**. Gasta mais bateria que a animação.

## Aparência Nanquim

**App → Aparência → Estilo** (no menu do terminal, "Estilo: Sidera ou Nanquim"). Uma segunda aparência inteira, como página de mangá: traço,
retícula e cantos retos, em **Preto e branco** ou **Colorida** (esta segue a paleta). A Sidera continua sendo a de fábrica.

- A troca vale na hora e continua depois de reiniciar. Cada estilo guarda os próprios ajustes: ao voltar para o Sidera, tudo fica como estava.
- **Opções:** versão, destaque (dourado ou a cor da paleta), retícula, cantos, pontas da barra e contorno claro na Vésper.
- **Usar em:** barra e painéis, música, papéis de parede e bloqueio. O que for desligado fica como no Sidera.
- **Papéis de parede em faixas:** `Super+Shift+W`. Digite para buscar, setas para passar, `Enter` aplica, `Ctrl+D` favorita.
- **Música:** clique na música da barra ou `Super+Shift+M`. Disco, controles e o equalizador.
- **Tela de boot** (Sistema → Tela de boot): acompanhar o tema, sempre Sidera, sempre Nanquim (preto e branco ou colorida) ou a do sistema. O boot nunca muda sozinho:
  quando o tema troca, o Sidera avisa, e você toca em **Aplicar**. Pede a senha de administrador e leva um ou dois minutos.
- **Tela de login** (Sistema → Tela de login): acompanhar o tema, sempre Sidera ou sempre Nanquim. Funciona como a de boot, mas troca na hora: aparece na próxima vez que você sair
  ou ligar. Lá a hora, a senha e os botões de energia são do Noctalia Greeter; clima, música e avisos não aparecem antes de entrar na conta.
- **Cada parte liga separada** ("Usar em"): barra, painéis e avisos, launcher, janelas, música, papéis de parede e bloqueio. O que ficar desligado continua como no Sidera.
- **Versões misturadas** (Mais opções): launcher, música, papel de parede e bloqueio podem usar Preto e branco ou Colorida, diferente do resto. Barra, painéis, terminal e
  bordas dividem a mesma paleta e seguem a versão do estilo.
- Com o Nanquim em uso, cantos, borda, sombra e desfoque mudados em **Janelas** ficam guardados só para ele.
- Os dois atalhos só existem com o Nanquim em uso, e não entram se você já usa a combinação para outra coisa.
- A Vésper segue a escolha em **Mascote** e nunca muda de cor.

**Tela de bloqueio:** quatro quadros em volta da hora e da senha. Em **App → Tela de bloqueio** (no menu do terminal, "Estilo: quadros do bloqueio no Nanquim"):

- **Cada quadro** mostra o que você escolher: clima, sistema, notificações, música, citação ou nada. Escolher algo que já está em outro quadro troca os dois de lugar.
- **Centro:** a lua de nanquim ou o seu papel de parede. **Hora** e **data** ligam separadas.
- **Editar na tela** abre o editor do Noctalia: arraste, redimensione, apague ou acrescente widgets. A posição fica guardada, mesmo indo ao Sidera e voltando.
  **Voltar às posições do Nanquim** desfaz só isso.
- **Ocultar o conteúdo das notificações** vem ligado.

Quem pede a senha e lê a digital é o Noctalia, como no Sidera.
Sistema, notificações e disco vêm de um ajudante que só funciona com a tela bloqueada. Se ele falhar, esses quadros ficam vazios e a senha continua funcionando.
O quadro das notificações mostra o que chegou **depois** do bloqueio. O clima usa a cidade escolhida nas Configurações do Noctalia → Localização.

## Equalizador

**App → Som** (no menu do terminal, "Som: equalizador") ou a janela de música do Nanquim. Dez faixas, de −12 a +12 dB, para o som do sistema todo.
Segue a saída em uso (alto-falante, fone ou Bluetooth). Desligado, o som passa direto, sem processamento. Mexer numa faixa muda para **Meu ajuste**;
**Salvar como…** guarda com um nome. Precisa do PipeWire (pacote `pipewire-utils`).

**Saídas sempre prontas** (na mesma página): de fábrica, o sistema desliga a saída depois de 5 segundos sem som, e alguns fones USB demoram a acordar.
Ligada, o som começa na hora ao conectar o fone ou depois de um tempo parado. Gasta um pouco mais de bateria e não vale para Bluetooth.

## Bloqueio Constelação

**App → Tela de bloqueio → Estilo** (no menu do terminal, "Tela de bloqueio: estilo, Vésper e botões").

- **Constelação:** relógio, planeta, sua foto com o nome, a marca do Sidera e a música, quando houver.
- **Mostrar a Vésper:** com ela ou só o céu.
- **Botões de energia:** Suspender, Reiniciar e Desligar. Funcionam sem senha; desligue se outras pessoas ficam perto do PC.
- **Meu atual:** volta ao bloqueio que você tinha, inteiro. O que você mudar na Constelação pelo editor se perde ao trocar de estilo.

O Noctalia 5.8 não tem senha em estrelas: ela aparece em círculos ou ícones (Configurações do Noctalia → Estilo da Senha).

Se a tela não destravar: `Ctrl+Alt+F3`, entre com a sua conta e rode `loginctl list-sessions`, depois
`loginctl unlock-session <número da sessão com seat0>`.

Para outro computador: `ferramentas/pacotes-galeria/gerar.sh` gera o `.rpm` (`sudo dnf install ./arquivo.rpm`)
e a AppImage em `~/.local/opt/sidera-galeria`. A AppImage usa o GTK 4, o GStreamer e o glycin do sistema e
avisa o que falta.

## Constelação, o monitor de sistema

`Ctrl+Shift+Esc`, "Constelação" no launcher, ou **App → Sistema → Constelação** (no menu do terminal, item "Constelação").
No terminal: `constelacao terminal`.

- **Visão geral:** o seu notebook por dentro, com a marca e o modelo de cada peça. Clique numa delas para ver o gráfico.
- **Programas:** o que cada um usa, com pausar e encerrar.
- **Histórico:** calor, processador, memória e bateria por hora, dia e semana.
- **Hardware:** peças, saúde da bateria e do SSD, e relatório em texto.
- **Registrar com a janela fechada** vem desligado. Ligado, guarda o histórico e avisa de calor, memória cheia e bateria baixa.

Os logos nas peças são os que você escolheu em Sobre o sistema → Logos…; sem eles, aparece o nome da marca. Teclas e detalhes: [Constelação](../constelacao/README.md).

## Perfis por notebook

O Sidera reconhece o modelo do notebook. Ao levar o SSD para outro notebook, no login ele guarda
o perfil do anterior e aplica o do atual, se existir. Em App → Sobre e diagnóstico: salvar o
perfil deste notebook, exportar (um arquivo `.json` em Documentos) e importar.

## Desfazer e recuperar

| Situação | O que fazer |
|---|---|
| Acabei de mudar algo | Desfazer no aviso do app (ou Desfazer na tela do menu de terminal). |
| Escala ou atalho deixou a tela ruim | Não confirme: volta sozinho em 15 s. |
| Atualizei o sistema e algo quebrou | Notificação do login → Restaurar último funcionando, ou App → Sobre e diagnóstico. |
| Quero voltar o sistema inteiro | App → Sistema → Backup: pontos do snapper e Btrfs Assistant. |
| Brilho sumiu da Central | App → Notificações e Central → Central: abas → ligue a aba Monitor (o slider de brilho só existe nela). As teclas Fn de brilho funcionam sempre. |
| Vídeos sem miniatura no Luciole | App → Arquivos e mídia → Miniaturas: se aparecer "Vídeo H.264: NÃO", clique em Corrigir (troca o ffmpeg-free pelo ffmpeg do RPM Fusion, pede a senha); depois Limpar cache e reabra a pasta. |
| A digital parou no sudo, no login ou nas janelas de administrador | App → Digital: se houver aviso, clique em Reaplicar (e em Atualizar ajudante, se aparecer). A senha sempre funciona. Para desligar, use as chaves de "Onde a digital vale". |
| Gravação aparece como indisponível | Falta o driver de vídeo do RPM Fusion: veja [Instalação](referencia-tecnica.md#instalação). |
| Microfone chiando ou estourado na gravação | Baixe o volume de entrada no painel de áudio do Noctalia (uns 35%). |
| A sessão não abre | Entre em outra sessão ou no console (`Ctrl+Alt+F3`) e rode `instalar.sh --so-configs` (e `instalar.sh --ferramentas`, se faltar algum programa do Sidera) na pasta do repositório (`~/sidera` se instalou pelo README; o caminho está na linha `REPO` de `~/.config/sidera/instalacao.conf`). |

## O que não muda pela interface

A lista completa, com o motivo e o plano de cada item, está na
[Referência técnica](referencia-tecnica.md#o-que-não-muda-pela-interface).

## Atualizações

App → Atualizações, "Atualizações" no launcher, o ícone na barra, ou a TUI (item "Atualizações").

![A tela de Atualizações do app Sidera](prints/2027-01-01-atualizacoes.webp)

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
- **Versão nova do Fedora:** só aparece depois de testada com o Sidera. Trocar de versão pede a senha.
- **Firmware** fica fora das atualizações comuns: o app procura quando você pede e abre o fwupd, que pergunta antes.

Quem administra o computador instala sem digitar a senha, porque só entram pacotes assinados dos repositórios já ligados. As quatro primeiras linhas valem para o computador inteiro; Aplicativos, o ícone e os avisos são de cada pessoa. Nenhum dado de uso é enviado. Precisa do Sidera instalado por pacote, no Fedora.

## Sobre o sistema e foto do perfil

**Sobre o sistema** (seção do app, `Super+Shift+I` ou "Sobre o sistema" no launcher, que abre numa
janela própria; na TUI, item "Sobre o sistema") mostra o computador lido na hora: marca, linha e
modelo (DMI), nº de série oculto (**mostrar** pede a senha de administrador), nome do PC com
**Renomear**, o logo do Fedora do próprio sistema e os cartões Processador, Memória, Vídeo e tela,
Armazenamento (disco, Btrfs + snapshots, LUKS), Sistema (kernel, Umbriel, Noctalia, Sidera),
Bateria (carga, saúde, limite), Uso agora e Rede (Wi-Fi, IP local, Bluetooth, VPN se houver).

- **Uso agora** (chave no topo) mostra ou esconde o cartão de uso; sem ele, os outros esticam.
- **Visual: Simples** = desenho de notebook e dados em lista. **Com selos** = sua foto do notebook
  (**Escolher foto**: tratada uma vez em azul Sidera, com cantos arredondados) e selos em
  Processador, Memória, Vídeo e Armazenamento, montados do hardware detectado.
- Memória: cada módulo de RAM aparece com o seu selo (fabricante, linha, tamanho, tipo e velocidade),
  lidos sem senha (o fabricante vem do código JEDEC quando o BIOS diz "Unknown"). Se não aparecerem,
  **Detectar** tenta pelo dmidecode (pede a senha).
- **Logos…** (visual Com selos): **um logo por componente**: marca, linha, sistema, processador, vídeo
  (separado do processador), cada módulo de RAM, armazenamento, rede sem fio, bateria, kernel,
  Umbriel, Noctalia e Sidera. Em cada um:
  - **chave** liga ou desliga só aquele logo (desligado = selo de texto), mesmo com o visual Com
    selos; **Ligar todos** / **Desligar todos** no topo;
  - **busca com termo livre** (ex.: "AMD Ryzen 5 PRO", "Radeon Vega", "Kingston FURY") ou uma das
    **sugestões** tiradas do hardware, da mais específica à mais genérica; fontes: Simple Icons (cor da
    marca, branco ou azul Sidera), Wikipédia (logo do artigo) e Wikimedia Commons. Só o termo sai do
    computador; a mesma busca no mesmo dia não sai de novo. Se a Wikimedia limitar ("muitas buscas"),
    espere 2 minutos;
  - **Arquivo…** (um seu) ou **Apagar**.
  Os arquivos ficam em `~/.config/sidera/logos/<vaga>.png|svg` (`cpu`, `video`, `ram-1`, `ram-2`,
  `disco`, `rede`, `bateria`, `marca`, `linha`, `os`, `kernel`, `umbriel`, `noctalia`, `sidera`);
  chaves e termos em `~/.config/sidera/sobre-logos.json`. Na TUI: Sobre o sistema → Logos… (vaga,
  chave, termo, `s1`/`s2`… para as sugestões e o nº da variação).
- Botões: **Copiar informações** (texto sem nº de série nem IP), **Salvar como imagem** (PNG na
  pasta Imagens) e **Verificar atualizações** (abre o GNOME Software em Atualizações).
- As duas escolhas ficam em `~/.config/sidera/sobre.conf`; a TUI tem as mesmas opções.

**Foto do perfil** (App → Sistema → Foto do perfil; TUI → "Sistema: foto do perfil"): escolha uma
imagem; ela é recortada em quadrado, copiada para `~/.local/share/sidera/avatar.png` e aplicada no
Noctalia, na tela de login e no bloqueio (AccountsService), em `~/.face` e `~/.face.icon`, no rofi e
na página nova do Firefox. A prévia e a linha "Aplicado em: …" mostram o resultado de cada lugar.
