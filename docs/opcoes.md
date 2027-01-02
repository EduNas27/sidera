# Todas as opções do Sidera

São 440 opções em 46 grupos. Lista gerada por `ferramentas/doc-opcoes.py`: não edite à mão.

O sinal + marca o que fica em **Mais opções** no app. No terminal (`sidera`) aparece tudo.

## Janelas

Bordas, cantos, espaço e transparência. Vale na hora.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Espessura da borda (px) | 0 a 8 | 2 | Linha colorida em volta de cada janela; a da janela em foco usa a cor de destaque da paleta. |
|  | Cantos arredondados (px) | 0 a 30 | 10 | Raio dos cantos das janelas. 0 = cantos retos. |
|  | Espaço entre janelas (px) | 0 a 40 | 12 | Distância entre janelas lado a lado e até a borda da tela. |
|  | Opacidade das janelas sem foco | 50% a 100% | 92% | Transparência das janelas fora de foco. 100% = todas opacas. |
|  | Escurecer as janelas sem foco | 0% a 60% | 0% | Deixa as outras janelas mais escuras, para destacar a que você usa. 0 = desligado. |
| + | Contorno externo (px) | 0 a 8 | 0 | Contorno fino por fora da borda, para separar janelas de fundo parecido. 0 = sem contorno. |
| + | Barra de título | Sem barra, Nos apps que pedem, Em todas | Sem barra | Barra com nome e botões desenhada pelo Umbriel. Muitos apps já têm a própria: em todas, eles ficam com duas. |
| + | Barra de título: altura (px) | 20 a 48 | 28 | Altura da barra de título do Umbriel. |
| + | Barra de título: lado dos botões | Esquerda, Direita | Direita | De que lado ficam fechar, maximizar e minimizar. |

## Brilho da borda

Luz em volta da janela, na cor da paleta.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Brilho da borda | Desligado, Fixo, na cor do tema, Pulsante, na cor do tema | Desligado | Efeito de luz na borda da janela em foco: fixo ou pulsando devagar (shader do Umbriel). |
|  | Intensidade do brilho | 0,2 a 3 | 1,2 | Quanto o brilho aparece. Baixo = discreto. |
| + | Alcance do brilho (px) | 8 a 96 | 48 | Até onde a luz se espalha em volta da janela. |
| + | Também nas janelas sem foco | liga ou desliga | desligado | Desligado, só a janela em foco brilha. Ligado, gasta mais GPU. |

## Vidro e sombra

Desfoque atrás do que é transparente e sombra das janelas.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Desfoque (vidro) | liga ou desliga | ligado | Fundo desfocado atrás de janelas e painéis transparentes (efeito vidro). Gasta um pouco de GPU. |
|  | Força do desfoque | 1 a 16 | 5 | Quanto o fundo fica borrado atrás do vidro. |
|  | Sombra | liga ou desliga | ligado | Sombra atrás das janelas. |
|  | Tamanho da sombra (px) | 0 a 60 | 22 | Quanto a sombra se espalha. |
| + | Suavidade do desfoque | 1 a 5 | 2 | Mais passes = borrado mais liso e mais trabalho para a GPU. |
| + | Vidro: luminosidade | 0,5 a 1,5 | 0,9 | Abaixo de 1 escurece o vidro; acima, clareia. |
| + | Vidro: contraste | 0,5 a 1,5 | 0,9 | Diferença entre claro e escuro atrás do vidro. |
| + | Vidro: força das cores | 0 a 2 | 1,1 | Cores mais vivas ou mais apagadas atrás do vidro. 0 = cinza. |
| + | Vidro: granulado | 0 a 0,1 | 0,02 | Textura fina, como vidro jateado. Evita faixas na cor. |
| + | Sombra: deslocar para baixo (px) | -20 a 30 | 4 | Positivo joga a sombra para baixo, como luz vinda de cima. |
| + | Sombra: deslocar para o lado (px) | -20 a 20 | 0 | Positivo joga a sombra para a direita. |

## Animações

Movimento das janelas, dos diálogos e das áreas.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Animações | liga ou desliga | ligado | Liga ou desliga todas as animações de janela e de área. |
|  | Velocidade das animações | Lenta, Normal, Rápida, Muito rápida | Normal | Rapidez das animações (a mola do Umbriel). |
|  | Firmeza da mola | 0,4 a 1,5 | 1 | Em 1 a janela chega e para. Menos que isso, passa um pouco e volta, como uma mola. |
|  | Animação ao abrir | Surgir, Zoom, Deslizar, Esmaecer, Sem animação | Surgir | Como a janela aparece ao abrir. |
|  | Animação ao fechar | Encolher, Zoom, Deslizar, Esmaecer | Encolher | Como a janela some ao fechar. |
|  | Animação ao trocar de área | Deslizar (vertical), Revelar | Deslizar (vertical) | Movimento ao trocar de área de trabalho (vertical, como as áreas). |
| + | Animar ao mover | liga ou desliga | ligado | Deslizar até o lugar novo ao encaixar ou mover pelo teclado. |
| + | Animar ao mudar de tamanho | liga ou desliga | ligado | Crescer e encolher aos poucos. |
| + | Animar ao minimizar | liga ou desliga | ligado | Movimento ao minimizar e restaurar. |
| + | Animar a troca de área | liga ou desliga | ligado | Desligado, a área nova aparece de uma vez. |
| + | Animar a visão geral | liga ou desliga | ligado | Movimento ao abrir e fechar a visão geral. |
| + | Animar menus e launcher | liga ou desliga | desligado | Também anima o launcher e os painéis. O Noctalia já anima os dele: pode ficar duplicado. |
| + | Janela elástica ao arrastar | liga ou desliga | desligado | A janela balança enquanto você arrasta, com uma física de mola. |
| + | Escurecer a janela atrás de um diálogo | 0% a 80% | 30% | Destaca a janelinha de "Salvar como" e parecidas. |

## Visão geral

Super (janelas da área) e Super+Espaço (todas as áreas).

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Tamanho das áreas | 20% a 75% | 50% | Tamanho de cada área na visão geral. |
|  | Mostrar o nome das janelas | liga ou desliga | ligado | Nome embaixo de cada janela na visão geral. |
|  | Botão de fechar em cada janela | liga ou desliga | ligado | Dá para fechar janelas sem sair da visão geral. |
| + | Faixa de áreas junto das janelas | liga ou desliga | ligado | No Super sozinho, mostra as áreas para pular ou soltar janelas. |
| + | Papel de parede em cada área | liga ou desliga | ligado | Desligado, cada área fica com uma cor lisa. |
| + | Desfocar o fundo | liga ou desliga | ligado | Papel de parede borrado atrás das áreas. |

## Foco das janelas

Qual janela recebe o que você digita.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Foco com o mouse | Só com clique, Ao passar o mouse, Sempre a janela sob o mouse | Só com clique | Clique é o jeito comum. Ao passar o mouse, o foco muda sem clicar. |
|  | Trazer para a frente ao focar com o mouse | liga ou desliga | ligado | Só vale com o foco pelo mouse. |
| + | Espera para trazer (ms) | 0 a 1500 | 0 | Evita que as janelas pulem para a frente enquanto o mouse só passa. |
| + | Deixar apps puxarem o foco | liga ou desliga | desligado | Desligado, um app não rouba o teclado enquanto você digita em outro. |

## Cantos quentes

Encoste o mouse no canto da tela para fazer algo.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Superior esquerdo | Visão geral de todas as áreas, Janelas da área atual, Abrir o launcher, Central de controle, Desligado | Visão geral de todas as áreas | Canto superior esquerdo: encostar o mouse ali abre a visão geral de todas as áreas. |
|  | Superior esquerdo: espera (ms) | 0 a 1500 | 200 | Tempo com o mouse no canto até abrir (evita abrir sem querer). |
|  | Superior direito | Visão geral de todas as áreas, Janelas da área atual, Abrir o launcher, Central de controle, Desligado | Desligado | O que acontece ao encostar o mouse no canto superior direito. |
| + | Superior direito: espera (ms) | 0 a 1500 | 500 | Tempo com o mouse no canto até acontecer. |
|  | Inferior esquerdo | Visão geral de todas as áreas, Janelas da área atual, Abrir o launcher, Central de controle, Desligado | Desligado | O que acontece ao encostar o mouse no canto inferior esquerdo. |
| + | Inferior esquerdo: espera (ms) | 0 a 1500 | 500 | Tempo com o mouse no canto até acontecer. |
|  | Inferior direito | Visão geral de todas as áreas, Janelas da área atual, Abrir o launcher, Central de controle, Desligado | Desligado | O que acontece ao encostar o mouse no canto inferior direito. |
| + | Inferior direito: espera (ms) | 0 a 1500 | 500 | Tempo com o mouse no canto até acontecer. |

## Cursor

Tamanho e comportamento do ponteiro.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Tamanho (px) | 16 a 64 | 24 | Tamanho do ponteiro. Apps já abertos podem precisar reabrir. |
|  | Esconder enquanto digita | liga ou desliga | ligado | O ponteiro some ao digitar e volta ao mexer o mouse. |
|  | Esconder depois de parado (s, 0 = nunca) | 0 a 30 | 0 | Some depois desse tempo sem mexer. |
|  | Efeito | Desligado, Brilho em volta, Rastro curto, Rastro longo | Desligado | Efeito de luz do Umbriel no ponteiro. Gasta GPU enquanto ele se move. |
| + | Levar o cursor até a janela focada | liga ou desliga | desligado | Ao trocar de janela pelo teclado, o ponteiro vai junto. |

## Gestos no touchpad

O que cada deslize faz, por dedos e direção.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | 3 dedos para cima | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Trocar de área | Deslizar 3 dedos para cima. |
|  | 3 dedos para baixo | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Trocar de área | Deslizar 3 dedos para baixo. |
|  | 3 dedos para a esquerda | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Trocar de área | Deslizar 3 dedos para a esquerda. |
|  | 3 dedos para a direita | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Trocar de área | Deslizar 3 dedos para a direita. |
|  | 4 dedos para cima | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Visão geral de todas as áreas | Deslizar 4 dedos para cima. |
|  | 4 dedos para baixo | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Janelas da área atual | Deslizar 4 dedos para baixo. |
|  | 4 dedos para a esquerda | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Nada | Deslizar 4 dedos para a esquerda. |
|  | 4 dedos para a direita | Trocar de área, Visão geral de todas as áreas, Janelas da área atual, Nada | Nada | Deslizar 4 dedos para a direita. |

## Widgets

Cada widget liga e desliga, com estilo próprio. O comportamento com as janelas vale para todos.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Com as janelas | Atrás das janelas (sempre), Somem quando há janela maximizada, Só no Super+D (por cima de tudo) | Atrás das janelas (sempre) | O que os widgets fazem quando há janelas: ficar atrás, sumir com janela maximizada, ou só aparecer no Super+D. |
|  | Sistema (CPU e memória) | liga ou desliga | desligado | Gráfico de CPU e memória na área de trabalho. |
|  | Sistema: estilo | Vidro com desfoque, Fundo sólido, Sem fundo (só o conteúdo) | Vidro com desfoque | Vidro = fundo translúcido e desfocado; Sólido = fundo opaco; Só texto = sem fundo. |
|  | Música | liga ou desliga | ligado | Mostra a música tocando, com capa e controles. |
|  | Música: tamanho | Compacto, Médio, com a capa de fundo, Grande, vertical, com capa e visualizador | Médio, com a capa de fundo | Compacto (uma linha), médio (com capa) ou grande (capa e visualizador). |
|  | Música: estilo | Vidro com desfoque, Fundo sólido, Sem fundo (só o conteúdo) | Vidro com desfoque | Vidro, sólido ou só texto. |
|  | Frase | liga ou desliga | ligado | Uma frase e o autor na área de trabalho. |
|  | Frase: estilo | Vidro com desfoque, Fundo sólido, Sem fundo (só o conteúdo) | Sem fundo (só o conteúdo) | Vidro, sólido ou só texto. |
|  | GIF ou imagem | liga ou desliga | ligado | Um GIF ou imagem fixa na área de trabalho. |
|  | GIF ou imagem: estilo | Vidro com desfoque, Fundo sólido, Sem fundo (só o conteúdo) | Sem fundo (só o conteúdo) | Vidro, sólido ou sem fundo. |

## Barra

Altura, posição e aparência da barra do Noctalia.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Altura (px) | 28 a 64 | 42 | Altura da barra do topo, em pixels. |
|  | Tamanho do texto | 0,8 a 1,5 | 1 | Tamanho do texto da barra (1,0 = normal). |
|  | Opacidade das cápsulas | 20% a 100% | 72% | Transparência das cápsulas que agrupam os itens da barra. |
|  | Posição | Em cima, Embaixo, Esquerda, Direita | Em cima | Borda da tela onde a barra fica. |
|  | Esconder sozinha | liga ou desliga | desligado | A barra some e volta quando o mouse chega na borda. |
|  | Relógio | sex 25 dez • 14:30, 14:30, 14:30:05, 25/12 • 14:30, sexta-feira, 25 de dezembro • 14:30 | sex 25 dez • 14:30 | O que o relógio da barra mostra. |
|  | Distância da borda da tela (px) | 0 a 30 | 8 | 0 = barra encostada na borda. |
|  | Distância das laterais (px) | 0 a 300 | 12 | Espaço vazio nas duas pontas da barra. |
|  | Espaço entre itens (px) | 0 a 30 | 6 | Distância entre as cápsulas. |
| + | Contorno das cápsulas (px) | 0 a 3 | 1 | Linha em volta de cada cápsula. 0 = sem linha. |
| + | Altura das cápsulas | 50% a 100% | 86% | Quanto da altura da barra a cápsula ocupa. |
| + | Opacidade do fundo da barra | 0% a 100% | 0% | 0% = só as cápsulas aparecem. |
| + | Cantos do fundo da barra (px) | 0 a 40 | 0 | Só aparece com o fundo da barra visível. |
| + | Sombra | liga ou desliga | desligado | Sombra embaixo da barra. Só aparece com o fundo visível. |
| + | Peso da letra | Leve, Normal, Média, Seminegrito, Negrito | Média | Letra mais fina ou mais grossa. |
| + | Dica ao parar o mouse | liga ou desliga | ligado | Mostra uma explicação ao deixar o mouse em cima do item. |
| + | Realce ao passar o mouse | liga ou desliga | ligado | O item clareia ao passar o mouse. |
| + | Esconder só quando uma janela encosta | liga ou desliga | desligado | Vale com Esconder sozinha: a barra fica visível enquanto nada encosta nela. |
| + | Guardar o espaço da barra | liga ou desliga | ligado | Desligado, as janelas passam por baixo da barra. |

## Dock

Fila de ícones dos apps abertos. Clique direito num ícone fixa o app.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Mostrar a dock | liga ou desliga | desligado | Desligada no Sidera: a barra e o Super já mostram os apps. |
|  | Posição | Embaixo, Esquerda, Direita, Em cima | Embaixo | Borda da tela onde a dock fica. |
|  | Tamanho dos ícones (px) | 24 a 96 | 48 | Tamanho de cada ícone. |
|  | Esconder sozinha | liga ou desliga | desligado | Some e volta quando o mouse chega na borda. |
|  | Ampliar ao passar o mouse | liga ou desliga | ligado | Os ícones crescem perto do mouse. |
|  | Quanto amplia | 1 a 2 | 1,45 | Tamanho do ícone ampliado (1 = não cresce). |
|  | Opacidade do fundo | 0% a 100% | 88% | Transparência do fundo da dock. |
| + | Cantos (px) | 0 a 40 | 16 | Arredondamento do fundo. |
| + | Distância da borda (px) | 0 a 40 | 0 | 0 = encostada na borda. |
| + | Espaço entre ícones (px) | 0 a 24 | 6 | Distância entre os ícones. |
| + | Mostrar apps abertos | liga ou desliga | ligado | Desligado, só os fixados aparecem. |
| + | Pontinhos dos apps abertos | liga ou desliga | desligado | Um ponto por janela aberta. |
| + | Esconder só quando uma janela encosta | liga ou desliga | desligado | Vale com Esconder sozinha: só some se uma janela encostar. |
| + | Guardar o espaço da dock | liga ou desliga | ligado | Desligado, as janelas passam por baixo. |
| + | Botão do launcher | Sem botão, No começo, No fim | Sem botão | Ícone que abre o launcher do Noctalia (não o do Sidera). |

## Painéis e menus

Central, sessão, área de transferência e as outras janelas do Noctalia.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Fundo dos painéis | Vidro, Leve, Sólida | Vidro | Vidro mostra o fundo desfocado; sólida é a mais legível. |
|  | Cantos arredondados | 0 a 2 | 1 | 1 = normal, 0 = retos. |
|  | Animações dos painéis | liga ou desliga | ligado | Movimento ao abrir e fechar painéis. |
|  | Velocidade dos painéis | 0,5 a 3 | 1,3 | 1 = velocidade original; mais = mais rápido. |
|  | Tamanho do texto nos painéis | 0,8 a 1,5 | 1 | Só o texto dos painéis. O tamanho geral fica em Tela e escala. |
|  | Onde a Central abre | Colado na barra, Flutuando | Colado na barra | Saindo da barra ou solta no meio da tela. |
|  | Onde o menu de sessão abre | Colado na barra, Flutuando | Colado na barra | Saindo da barra ou solto no meio da tela. |
| + | Contorno dos painéis | liga ou desliga | ligado | Linha fina em volta dos painéis. |
| + | Força das sombras | 0% a 100% | 40% | Sombra de painéis e menus. |
| + | Alto contraste | liga ou desliga | desligado | Textos e bordas mais fortes. |
| + | Arredondar os cantos da tela | liga ou desliga | desligado | Cantos pretos arredondados nas pontas da tela. |
| + | Cantos da tela: tamanho (px) | 8 a 64 | 32 | Tamanho desse arredondamento. |

## Avisos de volume, brilho e teclas

O cartãozinho que aparece ao mudar algo.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Mostrar esses avisos | liga ou desliga | ligado | Desligado, nenhum desses avisos aparece. |
|  | Posição | Em cima, no meio, Em cima, à direita, Em cima, à esquerda, Embaixo, no meio, Embaixo, à direita, Embaixo, à esquerda | Em cima, no meio | Lugar da tela. |
|  | Tempo na tela (s) | 0,5 a 5 | 1,4 | Segundos até sumir. |
|  | Tamanho | 0,7 a 1,8 | 1 | 1 = normal. |
|  | Opacidade | 30% a 100% | 97% | Transparência do cartão. |
|  | Formato | Deitado, Em pé | Deitado | Barra deitada ou em pé. |
| + | Avisar: volume | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: microfone | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: Caps Lock e Num Lock | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: layout do teclado | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: luz do teclado | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: música que começou | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: Wi-Fi | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: Bluetooth | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: perfil de energia | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: luz noturna | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: não perturbe | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |
| + | Avisar: câmera, microfone e tela em uso | liga ou desliga | ligado | Mostra um aviso curto quando isso muda. |

## Alt+Tab

Aparência do alternador de janelas.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Estilo | Carrossel, Grade, Compacto, Só ícones | Carrossel | Carrossel, grade ou lista curta. |
|  | Última janela usada primeiro | liga ou desliga | desligado | Um Alt+Tab rápido volta para a janela anterior. |
| + | Mostrar o nome da janela | liga ou desliga | ligado | Título embaixo da janela. |
| + | Mostrar o ícone do app | liga ou desliga | ligado | Ícone do app sobre a miniatura. |
| + | Mostrar quantas janelas há | liga ou desliga | ligado | Número de janelas abertas. |

## Troca do papel de parede

Transição, encaixe e troca automática pela pasta de imagens.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Transição | Esmaecer, Varrer, Disco, Zoom, Pixel, Favo de mel, Listras, Diamante, Vórtice | Esmaecer | Efeito ao trocar de imagem. |
|  | Duração da transição (s) | 0,2 a 5 | 0,9 | Quanto a transição demora. |
|  | Como a imagem ocupa a tela | Cortar para preencher, Caber inteira, Esticar, Centralizar, Repetir | Cortar para preencher | Quando a imagem não tem o formato da tela. |
|  | Trocar sozinho | liga ou desliga | desligado | Muda de imagem sozinho, usando a pasta de papéis de parede. |
|  | Trocar a cada (min) | 1 a 720 | 30 | Tempo entre uma imagem e outra. |
| + | Ordem | Aleatória, Alfabética | Aleatória | Sorteada ou pelo nome do arquivo. |
| + | Pausar com app em tela cheia | liga ou desliga | desligado | Não troca durante jogos e vídeos. |

## Luz noturna

Deixa a tela mais quente. O botão rápido fica na Central.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Ligada agora | liga ou desliga | desligado | Liga a cor quente até você desligar. |
|  | Cor à noite (K, menor = mais quente) | 1500 a 5000 | 4000 | 4000 é o normal. Perto de 2000 fica bem laranja. |
| + | Cor de dia (K) | 5100 a 6500 | 6500 | 6500 é a cor natural da tela. |

## Quando você fica parado

Tudo desligado = a tela nunca apaga sozinha. Vídeo e a Cafeína seguram.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Bloquear sozinho | liga ou desliga | desligado | Pede a senha depois de um tempo sem uso. |
|  | Bloquear depois de (min) | 1 a 120 | 5 | Minutos sem mexer até bloquear. |
|  | Apagar a tela sozinho | liga ou desliga | desligado | Economiza bateria. Qualquer toque acende. |
|  | Apagar a tela depois de (min) | 1 a 120 | 6 | Minutos sem mexer até apagar. |
|  | Bloquear e suspender sozinho | liga ou desliga | desligado | Bloqueia e põe o computador para dormir. |
|  | Suspender depois de (min) | 1 a 240 | 15 | Minutos sem mexer até dormir. |
| + | Escurecer antes, como aviso (s) | 0 a 10 | 2 | A tela escurece aos poucos; mexer no mouse cancela. |

## Aparência do bloqueio

Vale no próximo bloqueio (Super+L).

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Usar suas janelas desfocadas como fundo | liga ou desliga | desligado | Mostra as janelas borradas no lugar da imagem. Formas e cores ainda dão para notar. |
|  | Força do desfoque | 0% a 100% | 50% | Quanto o fundo fica borrado (com a opção acima). |
|  | Escurecer o fundo | 0% a 90% | 0% | Escurece o fundo para o relógio aparecer melhor. |
| + | Não perturbe enquanto bloqueado | liga ou desliga | desligado | Nada toca nem aparece enquanto está bloqueado. |
| + | Voltar sem senha até (s) | 0 a 60 | 0 | Segundos em que mexer no mouse desbloqueia sem senha. 0 = sempre pede. |
| + | Bloquear antes de suspender | liga ou desliga | ligado | Recomendado: a senha é pedida ao acordar. |

## Sons do sistema

Efeitos curtos do Noctalia. Não mexe na música.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Sons | liga ou desliga | ligado | Liga ou desliga todos os efeitos. |
|  | Volume dos sons | 0% a 100% | 50% | Só dos efeitos, não do computador. |
|  | Notificações | liga ou desliga | ligado | Som quando chega uma notificação. |
| + | Teclas de volume | liga ou desliga | ligado | Um clique ao mudar o volume. |
| + | Captura de tela | liga ou desliga | ligado | Som da câmera na captura do Noctalia. |
| + | Ligar e tirar o carregador | liga ou desliga | ligado | Som ao conectar e tirar o carregador. |
| + | Deixar o volume passar de 100% | liga ou desliga | desligado | Aumenta além do máximo. Pode distorcer o som. |

## Notificações

Onde aparecem, por quanto tempo e o que mostram.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Posição | Em cima, à direita, Em cima, no centro, Em cima, à esquerda, Embaixo, à direita, Embaixo, no centro, Embaixo, à esquerda | Em cima, à direita | Canto da tela onde aparecem as notificações. |
|  | Tempo na tela (s) | 2 a 30 | 8 | Segundos até a notificação sumir sozinha (fica no histórico). |
|  | Largura (px) | 280 a 500 | 360 | Largura do cartão da notificação. |
|  | Quantas ao mesmo tempo (0 = sem limite) | 0 a 10 | 0 | Limite de notificações na tela ao mesmo tempo. |
|  | Mostrar o nome do app | liga ou desliga | ligado | Mostra o nome do app que mandou a notificação. |
|  | Mostrar os botões de ação | liga ou desliga | ligado | Mostra os botões que o app oferece (Responder, Abrir…). |
|  | Tocar som | liga ou desliga | ligado | Toca um som a cada notificação. |
|  | Opacidade | 30% a 100% | 72% | Transparência do cartão. |
| + | Tamanho | 0,7 a 1,5 | 1 | 1 = normal. |
|  | Juntar as do mesmo app | liga ou desliga | ligado | Várias do mesmo app viram uma pilha. |
| + | Barra do tempo restante | liga ou desliga | ligado | Linha que mostra quanto falta para sumir. |
| + | Contorno | liga ou desliga | ligado | Linha fina em volta do cartão. |
| + | A mais nova perto da borda | liga ou desliga | desligado | Ligado, a mais nova entra perto da borda e empurra as outras. |
| + | Apagar do histórico depois de (h, 0 = nunca) | 0 a 720 | 0 | Limpa sozinho o que é antigo na Central. |
| + | Distância da lateral (px) | 0 a 200 | 20 | Afasta da lateral da tela. |
| + | Distância de cima ou de baixo (px) | 0 a 200 | 8 | Afasta da borda de cima ou de baixo. |

## Central de controle

Super+A ou botão direito na barra.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Largura (px) | 600 a 900 | 600 | Largura do painel da Central de controle (600 px é o mínimo). |
|  | Barra lateral | Só ícones, Ícones e nomes, Sem barra lateral | Só ícones | Barra lateral de abas da Central: só ícones, ícones e nomes, ou nenhuma. |
|  | Botão de sessão (desligar, sair) | liga ou desliga | ligado | Botão de desligar/sair no topo da Central. |
|  | Visualizador na aba Mídia | liga ou desliga | ligado | Barras animadas do áudio na aba de mídia. |

## Central: abas

Quais abas aparecem na barra lateral da Central. O brilho da tela fica na aba Monitor.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Aba Mídia | liga ou desliga | ligado | Música e vídeo tocando, com controles. |
|  | Aba Áudio | liga ou desliga | ligado | Volume e saída/entrada de som por app. |
|  | Aba Monitor (brilho da tela) | liga ou desliga | ligado | Slider do brilho da tela (e resolução). É o único lugar da Central com o brilho. |
|  | Aba Rede | liga ou desliga | ligado | Wi-Fi, redes salvas e VPN. |
|  | Aba Bluetooth | liga ou desliga | ligado | Aparelhos Bluetooth. |
|  | Aba Notificações | liga ou desliga | ligado | Histórico de notificações. |
|  | Aba Energia e bateria | liga ou desliga | desligado | Bateria, saúde da bateria e perfil de energia. |
|  | Aba Sistema (CPU e memória) | liga ou desliga | desligado | Uso de CPU, memória e temperatura. |
|  | Aba Clima | liga ou desliga | desligado | Previsão do tempo (precisa da localização nas Configurações do Noctalia). |
|  | Aba Calendário | liga ou desliga | desligado | Calendário do mês e eventos. |
|  | Aba Tempo de tela | liga ou desliga | desligado | Tempo de uso por app (só aparece com o Tempo de tela ligado nas Configurações do Noctalia). |

## Central: atalhos rápidos

Os botões redondos da aba Início, na ordem (até seis). Nenhum = vaga vazia.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Atalho 1 | Nenhum, Wi-Fi, Bluetooth, Áudio, Microfone (mudo), Mídia, Não perturbe, Perfil de energia, Luz noturna, Cafeína (não deixa dormir), Modo escuro/claro, Layout do teclado, Área de transferência, Papel de parede, Tempo de tela, Sistema, Clima, Sessão (desligar, sair) | do aparelho | Botão 1 da aba Início. |
|  | Atalho 2 | Nenhum, Wi-Fi, Bluetooth, Áudio, Microfone (mudo), Mídia, Não perturbe, Perfil de energia, Luz noturna, Cafeína (não deixa dormir), Modo escuro/claro, Layout do teclado, Área de transferência, Papel de parede, Tempo de tela, Sistema, Clima, Sessão (desligar, sair) | do aparelho | Botão 2 da aba Início. |
|  | Atalho 3 | Nenhum, Wi-Fi, Bluetooth, Áudio, Microfone (mudo), Mídia, Não perturbe, Perfil de energia, Luz noturna, Cafeína (não deixa dormir), Modo escuro/claro, Layout do teclado, Área de transferência, Papel de parede, Tempo de tela, Sistema, Clima, Sessão (desligar, sair) | do aparelho | Botão 3 da aba Início. |
|  | Atalho 4 | Nenhum, Wi-Fi, Bluetooth, Áudio, Microfone (mudo), Mídia, Não perturbe, Perfil de energia, Luz noturna, Cafeína (não deixa dormir), Modo escuro/claro, Layout do teclado, Área de transferência, Papel de parede, Tempo de tela, Sistema, Clima, Sessão (desligar, sair) | do aparelho | Botão 4 da aba Início. |
|  | Atalho 5 | Nenhum, Wi-Fi, Bluetooth, Áudio, Microfone (mudo), Mídia, Não perturbe, Perfil de energia, Luz noturna, Cafeína (não deixa dormir), Modo escuro/claro, Layout do teclado, Área de transferência, Papel de parede, Tempo de tela, Sistema, Clima, Sessão (desligar, sair) | do aparelho | Botão 5 da aba Início. |
|  | Atalho 6 | Nenhum, Wi-Fi, Bluetooth, Áudio, Microfone (mudo), Mídia, Não perturbe, Perfil de energia, Luz noturna, Cafeína (não deixa dormir), Modo escuro/claro, Layout do teclado, Área de transferência, Papel de parede, Tempo de tela, Sistema, Clima, Sessão (desligar, sair) | do aparelho | Botão 6 da aba Início. |

## Vídeo destacado e tela compartilhada

Picture-in-Picture do navegador e a moldura de quem está sendo gravado. Vale para as próximas janelas.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Canto do vídeo destacado | Embaixo, à direita, Embaixo, à esquerda, Em cima, à direita, Em cima, à esquerda | Embaixo, à direita | Onde o vídeo do navegador aparece ao ser destacado. |
|  | Tamanho do vídeo destacado | 15% a 60% | 28% | Parte da tela que o vídeo destacado ocupa ao abrir. |
|  | Em todas as áreas | liga ou desliga | ligado | O vídeo destacado acompanha você ao trocar de área. |
|  | Ir para o vídeo ao abrir | liga ou desliga | desligado | Desligado, ele abre sem tirar você do que está digitando. |
|  | Moldura da janela compartilhada | Sem moldura, Vermelha, Laranja, Verde, Roxa | Vermelha | Cor em volta da janela que está sendo compartilhada ou gravada. Só você vê. |

## Arquivos: exibição

Como as pastas aparecem no Luciole. Vale para as próximas pastas abertas.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Ver as pastas em | Lista, Grade, Colunas | Grade | Lista com detalhes, grade de ícones ou colunas lado a lado. |
|  | Tamanho dos ícones na grade | 32 px, 48 px, 64 px, 80 px, 96 px, 128 px, 160 px, 192 px, 256 px | 96 px | Tamanho inicial; Ctrl e a roda do mouse mudam na hora. |
|  | Ordenar por | Nome, Data, Tamanho, Tipo, Criação, Último acesso | Nome | Ordem inicial dos arquivos. |
|  | Ordem invertida | liga ou desliga | desligado | Do maior para o menor, ou do mais novo para o mais antigo. |
|  | Mostrar arquivos ocultos | liga ou desliga | ligado | Os que começam com ponto. Ctrl+H alterna na hora. |
|  | Prévia ao lado | liga ou desliga | ligado | Painel com a imagem e os dados do arquivo selecionado. |
|  | Espaço entre as linhas | Compacto, Confortável | Compacto | Confortável deixa as linhas mais altas. |
|  | Agrupar por | Não agrupar, Tipo, Data | Não agrupar | Separa os arquivos com títulos. |
|  | Pastas primeiro | liga ou desliga | ligado | Pastas antes dos arquivos. |
| + | Lembrar a visão de cada pasta | liga ou desliga | desligado | Cada pasta guarda a própria ordem e o próprio modo. |
| + | Ocultos no fim | liga ou desliga | desligado | Os ocultos ficam depois dos outros. |
| + | Mostrar cópias de segurança | liga ou desliga | ligado | Arquivos que terminam com ~. |
| + | Largura da prévia (px) | 208 a 800 | 320 | Largura do painel de prévia. |
| + | Ícones na lista | Automático, 16 px, 20 px, 24 px, 28 px, 32 px, 40 px, 48 px, 64 px | Automático | Tamanho dos ícones no modo lista. |
| + | Ícones nas colunas | Automático, 16 px, 20 px, 24 px, 28 px, 32 px, 40 px, 48 px, 64 px | Automático | Tamanho dos ícones no modo colunas. |
| + | Largura das colunas (px) | 180 a 800 | 260 | Largura de cada coluna no modo colunas. |
| + | Abrir pastas dentro da lista | liga ou desliga | desligado | Uma seta abre a pasta ali mesmo, no modo lista. |
| + | Nome comprido | Corta o meio, Corta o fim | Corta o meio | Cortar o meio deixa à vista o começo e a extensão. |
| + | Datas | 2026-12-25 14:30, Hoje, 14:30, Há 5 minutos | 2026-12-25 14:30 | Jeito de escrever as datas nas listas. |
| + | Relógio | 24 horas, 12 horas | 24 horas | Formato da hora dos arquivos. |
| + | Tamanho embaixo do nome | liga ou desliga | desligado | Só no modo grade. |
| + | Tipo embaixo do nome | liga ou desliga | desligado | Só no modo grade. |
| + | Data embaixo do nome | liga ou desliga | desligado | Só no modo grade. |
| + | Emblemas nos ícones | liga ou desliga | ligado | Sinais de atalho, sem permissão e outros. |
| + | Espaço entre os selecionados | liga ou desliga | ligado | Desligado, a seleção vira um bloco só. |

## Arquivos: uso

O que os cliques, o teclado e o arrastar fazem no Luciole. Vale na hora.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Abrir com | Dois cliques, Um clique | Dois cliques | Quantos cliques abrem um arquivo ou uma pasta. |
|  | Ao digitar na pasta | Buscar em tudo, Filtrar esta pasta, Pular para o nome | Buscar em tudo | Buscar em tudo olha também as subpastas. |
|  | Ao arrastar e soltar | Perguntar, Copiar, Mover | Perguntar | Ctrl, Shift e Alt continuam escolhendo na hora. |
|  | Abrir zip como pasta | liga ou desliga | ligado | Desligado, abre no programa de compactados. |
|  | Confirmar antes de apagar de vez | liga ou desliga | ligado | Pergunta antes de apagar sem passar pela lixeira. |
|  | Confirmar antes de ejetar | liga ou desliga | ligado | Pergunta antes de desmontar pendrive ou disco. |
|  | Reabrir as últimas abas | liga ou desliga | desligado | Volta com as abas da última janela fechada. |
|  | Uma janela só | liga ou desliga | desligado | Tudo abre em abas da mesma janela. |
| + | Ir para a aba nova | liga ou desliga | ligado | Ao abrir uma pasta em outra aba, já muda para ela. |
| + | Mostrar “Apagar de vez” no menu | liga ou desliga | desligado | Aparece junto de “Mover para a lixeira”. |
| + | Lembrar os arquivos recentes | liga ou desliga | ligado | Guarda o que você abriu na lista Recentes. |
| + | Calcular o tamanho das pastas | liga ou desliga | ligado | Desligar poupa disco em pastas enormes. |
| + | Limite por pasta | 10 mil itens, 100 mil, 1 milhão, 10 milhões, Sem limite | 1 milhão | Acima disso o tamanho aparece parcial, com ≥. |
| + | Editar o caminho com um clique | liga ou desliga | desligado | Clique no caminho lá em cima para digitar. |

## Arquivos: aparência

Cores, barra de cima e barra lateral do Luciole. Vale na hora.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Cores do Sidera | liga ou desliga | ligado | O Luciole acompanha a paleta escolhida em Aparência. Desligado, usa as cores próprias dele. |
|  | Opacidade da janela | 30% a 100% | 100% | Com menos de 100%, aparece o vidro das janelas do Sidera. |
|  | Cantos arredondados por dentro | 0 a 2 | 1 | 0 = retos; 1 = normal; 2 = bem redondos. |
|  | Barra lateral | liga ou desliga | ligado | Lugares, pastas fixadas e discos. |
|  | Largura da barra lateral (px) | 160 a 400 | 206 | Largura da barra lateral. |
|  | Árvore de pastas na lateral | liga ou desliga | desligado | Mostra as pastas em forma de árvore. |
| + | Discos na lateral | liga ou desliga | ligado | Discos, pendrives e pastas de rede. |
| + | Rede na lateral | liga ou desliga | ligado | O item Rede. |
| + | Recentes na lateral | liga ou desliga | ligado | O item Recentes. |
| + | Barra de baixo sempre à vista | liga ou desliga | desligado | Quantidade de itens e espaço livre. |
| + | Abas sempre à vista | liga ou desliga | ligado | Mostra a barra de abas mesmo com uma aba só. |
| + | Abas no meio | liga ou desliga | desligado | Centraliza as abas. |
| + | Caminho completo | liga ou desliga | desligado | Mostra o endereço inteiro da pasta, pronto para copiar. |
| + | Botão da barra lateral | liga ou desliga | ligado | Na barra de cima. |
| + | Botão da pasta de cima | liga ou desliga | ligado | Na barra de cima. Alt+↑ continua valendo. |
| + | Campo de busca | liga ou desliga | ligado | Na barra de cima. Ctrl+F continua valendo. |
| + | Botão Nova pasta | liga ou desliga | ligado | Na barra de cima. Ctrl+Shift+N continua valendo. |
| + | Botão Ordenar | liga ou desliga | ligado | Na barra de cima. |
| + | Botões de visão | liga ou desliga | ligado | Lista, grade e colunas. Ctrl+1, 2 e 3 continuam valendo. |
| + | Botão de cópias em andamento | Sempre, Só quando copia, Nunca | Sempre | Mostra as cópias e as mudanças de lugar. |
| + | Menus compactos | liga ou desliga | ligado | Linhas mais baixas no botão direito. |
| + | Ícones nos menus | liga ou desliga | ligado | Desenhos ao lado das ações do botão direito. |
| + | Botões de fechar | liga ou desliga | ligado | O ✕ das abas, painéis e janelas internas. |
| + | Nome da pasta no título | liga ou desliga | ligado | Ajuda a achar a janela no Alt+Tab. |
| + | Moldura do Umbriel | liga ou desliga | ligado | Desligado, o próprio Luciole desenha a moldura. |
| + | Menos animações | liga ou desliga | desligado | Tira os efeitos de abrir pasta e de rolar. |

## Arquivos: colunas da lista

Quais dados aparecem no modo lista. O nome aparece sempre.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Tipo | liga ou desliga | ligado | Coluna tipo no modo lista. |
|  | Tamanho | liga ou desliga | ligado | Coluna tamanho no modo lista. |
|  | Data | liga ou desliga | ligado | Coluna data no modo lista. |
| + | Criação | liga ou desliga | desligado | Coluna criação no modo lista. |
| + | Último acesso | liga ou desliga | desligado | Coluna último acesso no modo lista. |
| + | Dono | liga ou desliga | desligado | Coluna dono no modo lista. |
| + | Grupo | liga ou desliga | desligado | Coluna grupo no modo lista. |
| + | Permissões | liga ou desliga | desligado | Coluna permissões no modo lista. |
| + | Local | liga ou desliga | desligado | Coluna local no modo lista. |
| + | Itens | liga ou desliga | desligado | Coluna itens no modo lista. |

## Janela de escolher arquivo

A que abre quando um programa pede um arquivo ou uma pasta.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Ver em | Lista, Grade, Colunas | Lista | Separado da visão normal do Luciole. |
|  | Prévia ao lado | liga ou desliga | desligado | Ajuda a escolher a foto certa. |
|  | Começar em | Pasta pessoal, Última pasta usada | Pasta pessoal | Só quando o programa não indica uma pasta. |
|  | Ordenar por | Nome, Data, Tamanho, Tipo, Criação, Último acesso | Nome | Ordem dos arquivos nesta janela. |
| + | Ordem invertida | liga ou desliga | desligado | Com Data, os mais novos ficam em cima. |
| + | Mostrar arquivos ocultos | liga ou desliga | desligado | Só nesta janela. |
| + | Tamanho dos ícones na grade | 32 px, 48 px, 64 px, 80 px, 96 px, 128 px, 160 px, 192 px, 256 px | 96 px | Só nesta janela. |

## Sidera Galeria

Fotos, GIFs, vídeos e áudios, com zoom e editor. Vale na próxima vez que ela abrir.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | “Editar na Galeria” no botão direito | liga ou desliga | ligado | No Luciole: botão direito → Scripts → Editar na Galeria. |
|  | Dois cliques aproximam | Tamanho real, 1,5×, 2×, 3×, 4× | Tamanho real | Quanto aproximar com dois cliques ou com a tecla Z. |
|  | Tamanho das miniaturas (px) | 90 a 400 | 170 | Na grade da Galeria. Lá dentro, Ctrl e a roda do mouse também mudam. |
|  | Incluir subpastas | liga ou desliga | ligado | A aba Fotos mostra também o que está nas pastas de dentro. |
|  | Segundos por foto | 1 a 60 | 4 | Tempo de cada foto em “Reproduzir tudo”. |
| + | Vídeos começam sem som | liga ou desliga | desligado | Vídeos e áudios abrem no mudo; X liga o som. |
|  | Editor: salvar foto em | Igual ao original, JPG, PNG, WebP | Igual ao original | Formato já escolhido ao editar uma foto. Dá para trocar na hora. |
|  | Editor: salvar vídeo em | Vídeo MP4, GIF animado, Só o som, MP3, Só o som, M4A | Vídeo MP4 | Formato já escolhido ao editar um vídeo. Dá para trocar na hora. |
|  | Editor: salvar áudio em | Igual ao original, MP3, M4A (AAC), Opus, FLAC, WAV | Igual ao original | Formato já escolhido ao editar um áudio. Dá para trocar na hora. |
|  | Editor: qualidade do vídeo | Alta, Boa, Arquivo menor | Boa | Alta gera arquivos grandes; Menor serve para mandar por mensagem. |

## Miniaturas de arquivos (Luciole)

Prévias de fotos, vídeos e PDFs no gerenciador de arquivos. Vale ao reabrir a pasta.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Miniaturas | Ligadas (inclui pastas de rede), Só neste computador, Desligadas | do aparelho | Prévia de fotos, vídeos e PDFs no Luciole. Desligadas = só ícones (mais leve). |
|  | Tamanho máximo de foto ou PDF (MiB) | 1 a 1024 | 64 | Fotos e PDFs maiores que isto ficam sem miniatura. Vídeo e áudio não têm limite. |
| + | Espaço para guardar miniaturas (MiB) | 16 a 8192 | 1024 | Passou disso, as miniaturas mais antigas são apagadas. |

## Shell (zsh)

Vale no próximo terminal aberto. Só no Kitty interativo: nada muda em ssh, scripts, terminal do VS Code ou zsh dentro de zsh.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Vésper: o que aparece ao abrir | Vésper, Fastfetch de sempre, Nada, terminal limpo | Fastfetch de sempre | Vésper animada, o fastfetch ou nada ao abrir o terminal. Vésper e Nada valem em qualquer terminal. Precisa do vesper-fetch. |
|  | Vésper: o que aparece no Ctrl+L | Vésper, Fastfetch de sempre, Nada, terminal limpo | Fastfetch de sempre | O mesmo para o Ctrl+L. Roupa, tamanho e GIF ou ASCII: comando vesper-fetch menu. |
|  | Vésper: animação contínua | liga ou desliga | ligado | A Vésper não para de se mexer. No Kitty o prompt fica livre; nos outros terminais, qualquer tecla encerra. |
|  | Vésper: parar depois de (segundos) | 5 a 3600 | 60 | Só com a animação contínua desligada: depois desse tempo ela fica parada na tela. |
|  | Fastfetch ao abrir janela ou aba | liga ou desliga | ligado | Mostra o fastfetch (logo e dados do sistema) ao abrir uma janela ou aba nova do Kitty. |
|  | Ctrl+L limpa e mostra o fastfetch | liga ou desliga | ligado | Ctrl+L limpa o terminal e mostra o fastfetch; desligado, só limpa. |
|  | Prompt (starship) | EDU BLUE (o seu, padrão do Sidera), Pure (mínimo), Só texto, Ícones Nerd Font, Tokyo Night, Pastel powerline, Gruvbox rainbow, Jetpack | EDU BLUE (o seu, padrão do Sidera) | Visual do prompt (starship). O seu EDU BLUE fica guardado; os outros são presets oficiais. |

## Encaixe ao arrastar

Arraste a janela até a borda ou o canto da tela. Cada zona pode encaixar, maximizar ou não fazer nada.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Encaixar ao arrastar até a borda | liga ou desliga | ligado | Arrastar uma janela até a borda ou o canto da tela a encaixa ali. |
|  | Borda de cima | Encaixar (metade ou quarto), Maximizar, Nada | Maximizar | O que acontece ao soltar a janela na borda de cima. |
|  | Borda esquerda | Encaixar (metade ou quarto), Maximizar, Nada | Encaixar (metade ou quarto) | O que acontece ao soltar a janela na borda esquerda. |
|  | Borda direita | Encaixar (metade ou quarto), Maximizar, Nada | Encaixar (metade ou quarto) | O que acontece ao soltar a janela na borda direita. |
|  | Borda de baixo | Encaixar (metade ou quarto), Maximizar, Nada | Nada | O que acontece ao soltar a janela na borda de baixo. |
|  | Canto superior esquerdo | Encaixar (metade ou quarto), Maximizar, Nada | Encaixar (metade ou quarto) | O que acontece ao soltar a janela no canto superior esquerdo. |
|  | Canto superior direito | Encaixar (metade ou quarto), Maximizar, Nada | Encaixar (metade ou quarto) | O que acontece ao soltar a janela no canto superior direito. |
|  | Canto inferior esquerdo | Encaixar (metade ou quarto), Maximizar, Nada | Encaixar (metade ou quarto) | O que acontece ao soltar a janela no canto inferior esquerdo. |
|  | Canto inferior direito | Encaixar (metade ou quarto), Maximizar, Nada | Encaixar (metade ou quarto) | O que acontece ao soltar a janela no canto inferior direito. |
|  | Opacidade da janela sendo arrastada | 30% a 100% | 75% | Transparência da janela enquanto você arrasta. |

## Teclado: modelo e repetição

Modelo de todos os teclados (um externo diferente tem o seu em Teclados conhecidos), a tecla segurada e a luz pelo Scroll Lock.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Modelo do teclado | ABNT2 (brasileiro), Internacional (pc105), Americano (pc104) | do aparelho | Formato físico do teclado. ABNT2 é o brasileiro, com a tecla / ? ao lado do Shift direito. Vale para todos os teclados; um externo diferente ganha o seu em Teclados conhecidos. |
|  | Atraso para repetir (ms) | 150 a 1000 | 400 | Tempo segurando uma tecla até ela começar a repetir. |
|  | Repetições por segundo | 10 a 80 | 30 | Quantas vezes por segundo a tecla repete. |
|  | Num Lock ligado ao entrar | liga ou desliga | ligado | Liga o Num Lock ao entrar na sessão. |
|  | Luz do teclado pelo Scroll Lock | liga ou desliga | do aparelho | Para teclados cuja luz acende pela luz do Scroll Lock (comum nos teclados gamer USB). Ligado: a luz acende sozinha ao conectar e a tecla Scroll Lock liga e desliga. |

## Touchpad e mouse

Vale na hora.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Touchpad: tocar para clicar | liga ou desliga | ligado | Um toque no touchpad vale um clique. |
|  | Touchpad: tocar e arrastar | liga ou desliga | ligado | Toque duplo e segurar arrasta. |
|  | Touchpad: rolagem natural | liga ou desliga | ligado | Rolagem como no celular (o conteúdo segue o dedo). |
|  | Touchpad: desligar enquanto digita | liga ou desliga | ligado | Ignora o touchpad enquanto você digita. |
|  | Touchpad: velocidade (-1 a 1) | -1 a 1 | do aparelho | Velocidade do ponteiro no touchpad. |
|  | Mouse: rolagem natural | liga ou desliga | desligado | Rolagem invertida também no mouse. |
|  | Mouse: velocidade (-1 a 1) | -1 a 1 | do aparelho | Velocidade do ponteiro do mouse. |
|  | Touchpad: velocidade da rolagem | 0,1 a 3 | 1 | 1 = normal. Menos = mais devagar. |
|  | Mouse: velocidade da rolagem | 0,1 a 3 | 1 | 1 = normal. Quanto cada giro da roda anda. |
| + | Touchpad: aceleração | Adaptável (mais rápido = mais longe), Constante | Adaptável (mais rápido = mais longe) | Constante: a mesma distância do dedo dá sempre a mesma distância na tela. |
| + | Mouse: aceleração | Adaptável (mais rápido = mais longe), Constante | Adaptável (mais rápido = mais longe) | Constante é a preferida em jogos. |
| + | Touchpad: botão direito e do meio | Pelo número de dedos, Pela região do touchpad | Pelo número de dedos | Dois dedos = botão direito, três = meio; ou cantos de baixo do touchpad. |
| + | Touchpad: como rolar | Dois dedos, Pela borda, Desligada | Dois dedos | Com dois dedos, ou deslizando um dedo na borda direita. |
| + | Touchpad: soltar o que está arrastando | Solta ao levantar o dedo, Espera um instante, Só solta com outro toque | Solta ao levantar o dedo | Se o arrasto termina ao tirar o dedo ou espera você continuar. |
| + | Touchpad: desligar com mouse conectado | liga ou desliga | desligado | O touchpad para quando há um mouse conectado. |
| + | Mouse: trocar os botões (canhoto) | liga ou desliga | desligado | O botão direito passa a ser o principal. |
| + | Colar com o botão do meio | liga ou desliga | ligado | O botão do meio cola o último texto selecionado. |

## Terminal (Kitty)

Os terminais abertos recarregam na hora (a fonte nova vale em janelas novas).

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Tamanho da fonte (pt) | 8 a 20 | 12 | Tamanho do texto no terminal. |
|  | Opacidade do fundo | 50% a 100% | 90% | Transparência do fundo do terminal. |
|  | Fonte | fontes monoespaçadas instaladas | JetBrains Mono | Fonte do terminal (só fontes monoespaçadas). Vale em janelas novas. |
|  | Espaço interno (px) | 0 a 30 | 14 | Espaço entre o texto e a borda da janela do terminal. |
|  | Cursor | Bloco, Barra fina, Sublinhado | Barra fina | Formato do cursor de texto. |
|  | Linhas de histórico | 1000 a 100000 | 20000 | Quantas linhas antigas dá para rolar para cima. |
|  | Abas: estilo | Powerline, Separador, Inclinadas, Esmaecidas, Escondidas | Powerline | Desenho das abas do terminal. |
|  | Abas: posição | Em cima, Embaixo | Em cima | Em cima ou embaixo da janela. |
| + | Cursor piscando | Parado, Piscando | Parado | Cursor de texto parado ou piscando. |
| + | Rastro do cursor | Desligado, Suave, Sempre | Desligado | O cursor deixa um rastro ao pular longe. |
| + | Altura da linha | Normal, Um pouco mais, Espaçoso, Bem espaçoso | Normal | Mais espaço entre as linhas, mais fácil de ler. |
| + | Texto dos painéis sem foco | 40% a 100% | 100% | Apaga o texto das divisões que você não está usando. |
| + | Copiar ao selecionar | Não, Sim | Não | Selecionar com o mouse já copia. |
| + | Perguntar ao fechar com algo rodando | Sim, Não | Não | Evita fechar sem querer um comando em andamento. |
| + | Som de alerta | Não, Sim | Não | O bipe do terminal. |

## Teclas especiais e comportamento

Passo do volume/brilho nas teclas Fn, Caps Lock, Alt+Tab, Super sozinho e Super+D.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Passo do volume (%) | 1 a 25 | 5 | Quanto o volume muda a cada toque nas teclas de volume. |
|  | Passo do brilho (%) | 1 a 25 | 5 | Quanto o brilho muda a cada toque nas teclas de brilho. |
|  | Aviso na tela ao mudar o brilho | liga ou desliga | ligado | Mostra a barrinha de brilho no topo da tela ao usar as teclas Fn de brilho. |
|  | Caps Lock | Normal (maiúsculas), Vira Esc, Vira Ctrl, Vira Backspace, Desligado | Normal (maiúsculas) | O que a tecla Caps Lock faz. |
|  | Alt+Tab: só janelas da área atual | liga ou desliga | ligado | Alt+Tab mostra só as janelas da área atual. |
|  | Super sozinho: só janelas da área atual | liga ou desliga | ligado | Super sozinho mostra só as janelas da área atual. |
|  | Super+D faz | Mostrar a área de trabalho (minimiza as janelas), Mostrar/esconder os widgets, Área de trabalho e widgets juntos | Mostrar a área de trabalho (minimiza as janelas) | O que o Super+D faz: área de trabalho, widgets, ou os dois. |

## Nanquim

Vale na hora. Os ajustes ficam guardados quando você volta ao Sidera.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Versão | Preto e branco, Colorida | Preto e branco | Só tinta e papel, ou a paleta em uso. A Vésper não muda de cor. |
|  | Destaque | Dourado, Cor da paleta | Dourado | A cor do item ativo, na Colorida. Dourado não muda com a paleta. |
|  | Retícula (pontinhos) | Desligada, Suave, Forte | Forte | Os pontinhos de quadrinho na lua, nos quadros e no equalizador. |
|  | Cantos | Retos, Levemente arredondados | Retos | Barra, painéis, janelas e avisos. |
|  | Barra | Pontas inclinadas, Retas | Pontas inclinadas | O corte dos dois blocos claros da barra. |
|  | Posição da barra | Em cima, Embaixo, Esquerda, Direita | Em cima | Borda da tela onde a barra fica. |
|  | Contorno claro na Vésper | liga ou desliga | desligado | Uma linha clara em volta dela, para destacar do fundo nos papéis do Nanquim. |
|  | Usar em: barra | liga ou desliga | ligado | A barra do estilo, no lugar da barra e da dock do Sidera. |
|  | Usar em: painéis e avisos | liga ou desliga | ligado | Central, painéis e avisos com traço grosso e fundo liso. |
|  | Usar em: launcher | liga ou desliga | ligado | Launcher, ações rápidas e ajuda de atalhos. |
|  | Usar em: janelas | liga ou desliga | ligado | Cantos, borda, sombra e desfoque. O que você mudar em Janelas fica guardado só para o Nanquim. |
|  | Usar em: música | liga ou desliga | ligado | O clique na música da barra abre a janela com o disco e o equalizador. |
|  | Usar em: papéis de parede | liga ou desliga | ligado | Papel de parede próprio do estilo e o seletor em faixas. |
|  | Usar em: bloqueio | liga ou desliga | ligado | A tela de bloqueio em quadros de mangá. |
|  | Widgets da área de trabalho | liga ou desliga | desligado | Relógio, música, citação e GIF da área de trabalho. De fábrica, o Nanquim os esconde. |
| + | Versão do launcher | A mesma do estilo, Preto e branco, Colorida | A mesma do estilo | Use Preto e branco ou Colorida só aqui, diferente do resto. |
| + | Versão da música | A mesma do estilo, Preto e branco, Colorida | A mesma do estilo | Use Preto e branco ou Colorida só aqui, diferente do resto. |
| + | Versão do papel de parede | A mesma do estilo, Preto e branco, Colorida | A mesma do estilo | Use Preto e branco ou Colorida só aqui, diferente do resto. |
| + | Versão do bloqueio | A mesma do estilo, Preto e branco, Colorida | A mesma do estilo | Use Preto e branco ou Colorida só aqui, diferente do resto. |

## Quadros do bloqueio (Nanquim)

Vale no próximo bloqueio, com a aparência Nanquim em uso.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Quadro de cima, à esquerda | Clima, Sistema, Notificações, Música, Citação, Vazio | Clima | Escolher algo que já está em outro quadro troca os dois de lugar. |
|  | Quadro de baixo, à esquerda | Clima, Sistema, Notificações, Música, Citação, Vazio | Sistema | Escolher algo que já está em outro quadro troca os dois de lugar. |
|  | Quadro de cima, à direita | Clima, Sistema, Notificações, Música, Citação, Vazio | Notificações | Escolher algo que já está em outro quadro troca os dois de lugar. |
|  | Quadro de baixo, à direita | Clima, Sistema, Notificações, Música, Citação, Vazio | Música | Escolher algo que já está em outro quadro troca os dois de lugar. |
|  | Centro | Lua de nanquim, Seu papel de parede | Lua de nanquim | Atrás da hora e da senha. O papel de parede é o da aparência Sidera; no Preto e branco, ele fica sem cor. |
|  | Hora | liga ou desliga | ligado | A hora grande no centro. |
|  | Data | liga ou desliga | ligado | O dia da semana e a data, embaixo da hora. |
|  | Ocultar o conteúdo das notificações | liga ou desliga | ligado | Mostra só o nome do app e quantas chegaram. |

## Idioma

Língua dos programas do Sidera. Vale quando cada um abre.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Idioma dos programas | Português, Deutsch, English, Español, Français, Italiano, 日本語, Русский, 简体中文, O mesmo do sistema | Português | Muda os textos do app, do menu no terminal e das outras ferramentas. O que ainda não foi traduzido aparece em português. |

## Como atualizar

As quatro primeiras e o ponto de restauração valem para o computador inteiro; o resto, só para você.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Segurança | Automática, Avisar, Desligada | Automática | Correções urgentes do Fedora |
|  | Sistema | Automática, Avisar, Desligada | Avisar | Pacotes e kernel do Fedora |
|  | Noctalia | Automática, Avisar, Desligada | Avisar | Barra, painéis e menus, já testados no Sidera |
|  | Sidera | Automática, Avisar, Desligada | Avisar | Temas, apps e novidades do projeto |
|  | Aplicativos | Automática, Avisar, Desligada | Avisar | Programas instalados pelo Flathub |
|  | Ponto de restauração | liga ou desliga | ligado | Guarda o sistema antes de atualizar, para poder voltar |
|  | Ícone na barra | liga ou desliga | ligado | Mostra quantas atualizações estão esperando |
|  | Vésper nos avisos | liga ou desliga | desligado | Ela aparece no pop-up para avisar |

## Zen: janela e página

Aparência do Zen Browser e onde a página do Sidera aparece. Vale ao reiniciar o Zen.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Cores do Sidera | liga ou desliga | ligado | O Zen segue a paleta em uso. Desligado, ficam as cores do próprio Zen. |
|  | Fonte do Sidera | liga ou desliga | ligado | Outfit nas abas, nos menus e na barra de endereço. Os sites não mudam. |
|  | Página do Sidera ao abrir | liga ou desliga | ligado | A página do Sidera aparece ao abrir o Zen e no botão de início. |
|  | Página do Sidera em nova aba | liga ou desliga | ligado | Ctrl+T abre a página do Sidera, com o cursor pronto para digitar. |
|  | Barra lateral | Some sozinha, Só ícones, Sempre aberta | Some sozinha | Onde ficam as abas. “Some sozinha” volta ao encostar o mouse na borda. |
|  | Transparência do vidro (%) | 0 a 40 | 30 | Quanto o papel de parede aparece atrás da barra lateral. 0 = cor sólida. |
|  | Cantos iguais aos das outras janelas | liga ou desliga | desligado | Usa o mesmo raio escolhido em Janelas e acompanha quando ele mudar. |
|  | Cantos da página (px) | 0 a 32 | 12 | Raio dos cantos do site dentro da janela. A borda e o brilho da janela ficam em Janelas. |
| + | Abas e busca no visual do Sidera | liga ou desliga | ligado | Aba ativa em azul translúcido e busca flutuante no centro. |

## Foto

Onde a foto fica e o que acontece depois da captura. Vale na próxima captura.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Pasta das capturas | texto | do aparelho | Onde as capturas de tela são salvas. |
|  | Formato | PNG (sem perda), JPG (arquivo menor) | PNG (sem perda) | PNG guarda a imagem sem perda; JPG faz arquivos menores. |
|  | Qualidade do JPG (%) | 50 a 100 | 90 | Só para JPG: mais alto = melhor imagem e arquivo maior. |
|  | Copiar para a área de transferência | liga ou desliga | ligado | Depois da captura, a imagem vai para a área de transferência (Ctrl+V cola). |
|  | Salvar na pasta | liga ou desliga | ligado | Depois da captura, a imagem é salva na pasta das capturas. |
|  | Avisar com miniatura (Abrir, Pasta, Editar) | liga ou desliga | ligado | Depois da captura, um aviso com miniatura e os botões Abrir, Pasta e Editar. |
|  | Mostrar o cursor | liga ou desliga | desligado | Valor inicial do botão do cursor na barra da captura (fotos e vídeos). |
|  | Usar o menu antigo do Print | liga ou desliga | desligado | Ligado: o Print volta a abrir a lista antiga (rofi) no lugar da tela de captura. |

## Vídeo

Em Vídeo, o círculo vermelho grava. Durante a gravação, o tempo aparece ao lado do relógio; Print de novo para.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Pasta das gravações | texto | do aparelho | Onde as gravações de tela são salvas. |
|  | Áudio padrão | Sem áudio, Sistema, Microfone, Sistema + microfone | Sistema | O áudio que vem marcado ao trocar para Vídeo (a captura lembra a última escolha). |
|  | Quadros por segundo | 30, 60 | 60 | Quadros por segundo das gravações. |
|  | Qualidade | Média (arquivo menor), Alta, Muito alta | Alta | Qualidade do vídeo (mais alta = arquivo maior). |

## Launcher (rofi)

Vale na próxima vez que o launcher abrir.

| | Opção | Valores | Padrão | O que faz |
|---|---|---|---|---|
|  | Largura (% da tela) | 30 a 80 | 46 | Largura do launcher (Super sozinho → Ctrl+Espaço), em % da tela. |
|  | Tamanho da fonte (pt) | 8 a 16 | 11 | Tamanho do texto no launcher. |
|  | Itens visíveis | 3 a 14 | 6 | Quantos itens aparecem sem rolar. |
|  | Altura do banner (px) | 140 a 320 | 200 | Altura da imagem do topo. |
| + | Colunas | 1 a 4 | 1 | Uma lista ou várias colunas. |
| + | Tamanho dos ícones (px) | 16 a 64 | 26 | Tamanho dos ícones dos apps. |
| + | Cantos (px) | 0 a 40 | 16 | Arredondamento da janela do launcher. |
