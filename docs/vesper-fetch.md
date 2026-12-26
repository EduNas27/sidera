# Vésper no terminal (vesper-fetch)

O `vesper-fetch` mostra a Vésper animada ao lado das informações do Fastfetch. Você escolhe se ela
aparece ao abrir o terminal, no Ctrl+L, nos dois ou em nenhum. [Este guia em PDF](Sidera%20%E2%80%94%20V%C3%A9sper%20no%20terminal.pdf).

| ![Vésper, roupa azul](prints/2026-12-26-vesper-fetch-azul.png) | ![Vésper, roupa yandere](prints/2026-12-26-vesper-fetch-yandere.png) |
|---|---|
| `azul` | `yandere` |

## Ligar e desligar

### Nos dois lugares de uma vez

| Quero… | Comando |
|---|---|
| **Ativar** a Vésper ao abrir e no Ctrl+L | `vesper-fetch ligar` |
| **Voltar** ao Fastfetch de antes | `vesper-fetch original` |
| **Terminal limpo**, sem nada | `vesper-fetch desligar` |
| Escolher tudo respondendo a perguntas | `vesper-fetch menu` |

### Pelo Sidera

App (`Super+I`) → **Terminal e shell** → **Vésper: o que aparece ao abrir** e **Vésper: o que aparece no Ctrl+L**.
No menu de terminal (`sidera`), o item **Shell** tem as mesmas opções.

[Ver a tela do app](prints/2026-12-26-vesper-terminal-app.webp).

### Um lugar de cada vez

| Onde | Comando |
|---|---|
| Só ao abrir o terminal | `vesper-fetch --inicio vesper` |
| Só no Ctrl+L | `vesper-fetch --ctrl-l vesper` |

No lugar de `vesper` também valem `original` e `nada`.

### Quando passa a valer

A escolha vale no próximo terminal que você abrir. Se um Kitty já estava aberto quando o `kitty.conf`
mudou, aperte `Ctrl+Shift+F5` nele uma vez, ou feche e abra de novo.

### O que aparece em cada terminal

| Modo | Kitty: ao abrir | Kitty: Ctrl+L | Outro terminal: ao abrir | Outro terminal: Ctrl+L |
|---|---|---|---|---|
| `ligar` | Vésper | Vésper | Vésper | Vésper |
| `original` | Fastfetch | Fastfetch | nada | Fastfetch |
| `desligar` | limpo | limpo | limpo | limpo |

Em `original`, os outros terminais abrem sem nada porque o Sidera só mostra o Fastfetch de abertura no
Kitty. A tabela foi testada com zsh no Kitty e no Ptyxis.

## Mudar a aparência

| Quero… | Comando |
|---|---|
| Imagem animada em HD (só no Kitty) | `vesper-fetch gif` |
| Desenho feito com caracteres | `vesper-fetch ascii` |
| Trocar roupa, tamanho e estilo | `vesper-fetch menu` |
| Mostrar agora, sem mudar nada | `vesper-fetch` |

### Só para uma vez

Estas opções não ficam guardadas:

| Opção | Valores |
|---|---|
| `--roupa` | `azul`, `yandere` |
| `--tamanho` | `auto`, `P`, `M`, `G` (`G` só em caracteres) |
| `--estilo` | `imagem`, `misto`, `limpo`, `letras` |
| `--segundos` | duração da animação; `0` não para |
| `--parada` | sem animação |

Exemplo: `vesper-fetch --roupa yandere --parada`.

- Com a imagem, o prompt volta na hora. Com caracteres, qualquer tecla encerra a animação.
- Fora do Kitty, no tmux ou por SSH, a imagem dá lugar à versão em blocos.
- Em janela estreita, as informações vão para baixo do desenho.

## Como funciona

1. A escolha fica em `~/.config/sidera/vesper-fetch.json`, nos campos `inicio` e `ctrl_l`.
2. No Kitty, a linha `shell` do `kitty.conf` roda o Fastfetch antes do zsh. Ela lê esse arquivo e **pula** o
   Fastfetch se `inicio` for `vesper` ou `nada`.
3. O `.zshrc` e o `.bashrc` têm dois blocos marcados com `>>> vesper-fetch >>>`. O do começo segura o Fastfetch
   antigo; o do fim mostra a Vésper e cuida do Ctrl+L.
4. Em `original`, o Ctrl+L chama a função que já existia. Sem o arquivo de escolha, nada muda no Sidera.

### Relação com o app Sidera

As opções da Vésper no app gravam o mesmo arquivo do comando: dá para usar os dois. As chaves **Fastfetch ao abrir**
e **Ctrl+L limpa e mostra o fastfetch** só valem quando a escolha é o Fastfetch. Roupa, tamanho e estilo ficam no
`vesper-fetch menu`.

### Onde fica cada coisa

| O quê | Onde |
|---|---|
| Comando | `~/.local/bin/vesper-fetch` |
| Escolhas | `~/.config/sidera/vesper-fetch.json` |
| Quadros da animação | `~/.local/share/vesper-fetch` |
| Cópia do shell antes da primeira mudança | `~/.zshrc.antes-da-vesper`, `~/.bashrc.antes-da-vesper` |

## Instalar, remover e resolver problemas

### Instalar ou atualizar

O programa é um arquivo só, `vesper-fetch.pyz`, e não vem no repositório do Sidera. Na pasta onde ele está:

    python3 vesper-fetch.pyz --instalar
    vesper-fetch menu

Baixar uma versão nova não atualiza a instalada: rode o `--instalar` de novo.

### Remover

    vesper-fetch --desinstalar

Apaga o comando, as escolhas e os blocos do `.zshrc` e do `.bashrc`. O Fastfetch volta a aparecer como antes.

### Se algo der errado

| Situação | O que fazer |
|---|---|
| O menu não pergunta "O que aparece ao abrir o terminal?" | A versão instalada é antiga: rode `--instalar` com o arquivo novo |
| O Fastfetch antigo ainda aparece ao abrir o Kitty | Aperte `Ctrl+Shift+F5` ou abra o Kitty de novo; confira se a linha `shell` do `kitty.conf` cita `vesper-fetch.json` |
| A escolha não mudou nada | Abra um terminal novo: os já abertos seguem como estavam |
| Aparece em caracteres, não em imagem | A imagem só funciona no Kitty, fora do tmux e do SSH: rode `vesper-fetch gif` |
| Quero tudo como era | `vesper-fetch original` |

### O problema corrigido em 26/12/2026

A versão instalada era antiga e não tinha as perguntas novas. Além disso, o `kitty.conf` rodava o Fastfetch antes
do zsh, então `desligar` não limpava a abertura do Kitty. A versão certa foi instalada e a linha `shell` passou a
respeitar a escolha (commit `d5b6332`).
