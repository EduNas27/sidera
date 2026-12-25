# Análise e melhorias da interface (25/12/2026)

O app passou de 114 opções em 17 grupos para **293 opções em 34 grupos**, com seções organizadas, estilos prontos e volta ao padrão. Tudo usa opções nativas do Umbriel 1.1, do Noctalia 5.8, do Kitty e do rofi, sem plugin.

![Estilos prontos no app](prints/2026-12-25-ajustes-estilos.png)

## O que a análise achou

| Problema | O que mudou |
|---|---|
| 19 seções em uma lista corrida | 22 seções em quatro grupos: Visual, Uso, Computador e Sidera |
| Número só com − e + | Controle de arrastar ao lado, sem perder o ajuste fino |
| Não havia como voltar ao padrão | Seta ↶ na opção que mudou e outra no grupo inteiro |
| Opções sem efeito pareciam ativas | Ficam apagadas (ex.: intensidade com o brilho desligado) |
| A busca não entendia palavra sem acento | "animacoes" acha "Animações" e abre o lugar certo |
| Muita coisa só mudava por arquivo | Ver a tabela abaixo |

## Controles novos

| Seção do app | O que dá para ajustar agora |
|---|---|
| Aparência | Estilos prontos: Sidera, Vidro, Macio, Foco e Leve |
| Papel de parede | Transição, duração, encaixe e troca automática |
| Janelas | Escurecer sem foco, barra de título, alcance do brilho, vidro completo, posição da sombra e foco com o mouse |
| Animações | Firmeza da mola, cada movimento em separado, janela elástica e visão geral |
| Barra e dock | Margens, espaços, contorno, peso da letra, relógio, esconder esperto e a dock opcional |
| Painéis e avisos | Fundo, cantos, velocidade e texto dos painéis; avisos de volume e brilho, um a um; Alt+Tab |
| Mouse e gestos | Gestos de 3 e 4 dedos, rolagem, aceleração, cursor e os quatro cantos da tela |
| Notificações | Opacidade, tamanho, agrupar, histórico e distância das bordas |
| Terminal e launcher | Abas, rastro do cursor, altura da linha; itens visíveis, banner, ícones e cantos |
| Tela e bloqueio | Luz noturna, aparência do bloqueio e bloquear, apagar ou suspender sozinho |
| Sistema | Sons |

Todas, com valores e padrão, estão em [Todas as opções](opcoes.md). No terminal (`sidera`) elas têm os mesmos nomes.

## O que mudou no ambiente

| Mudança | Antes | Como desfazer |
|---|---|---|
| Vídeo destacado (Picture-in-Picture) abre pequeno, no canto, em todas as áreas e sem tirar o foco | Abria no centro, com 60% da tela | Tirar a regra do `sidera.toml` |
| Moldura vermelha na janela que está sendo compartilhada ou gravada | Nenhum sinal na janela | Tirar a regra do `sidera.toml` |
| O ponteiro some enquanto você digita | Ficava em cima do texto | App → Mouse e gestos → Cursor |

As duas regras de janela ainda não têm controle no app.

## Defeitos corrigidos

- Trocar o prompt do terminal pela segunda vez falhava.
- A animação "Revelar", ao trocar de área, era recusada pelo Umbriel.
- A largura das notificações ia até 560, mas o Noctalia aceita até 500.
- A opacidade das cápsulas não mudava a cápsula do Wi-Fi, volume e bateria.

## Como foi testado

- **Cada opção:** 1.376 valores gravados e lidos de volta, sem falha, em uma sessão isolada com cópias das configurações.
- **App:** as 22 seções abertas; mudar, voltar ao padrão, buscar e aplicar um estilo.
- **Terminal:** todas as telas abertas; gravar e voltar ao padrão em uma delas.
- **Não testado:** gestos e touchpad com a mão, os sons, bloquear e suspender sozinho, a moldura em um compartilhamento real, dois monitores e o gasto de bateria de cada estilo.

Para repetir, sem mexer na sua sessão:

```
ferramentas/sessao-teste/sessao.sh python3 ferramentas/sessao-teste/ajustes.py 0/4   # e 1/4, 2/4, 3/4
ferramentas/sessao-teste/sessao.sh python3 ferramentas/sessao-teste/telas.py app     # ou tui
```

## O que ficou de fora

| Item | Motivo |
|---|---|
| Programas do início da sessão e variáveis | Um erro impede a sessão de abrir |
| Regras por app | Pedem um editor próprio |
| Posição por app, ímã entre janelas, terços | Não existem no Umbriel 1.1 |
