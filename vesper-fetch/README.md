# vesper-fetch: a Vésper no terminal

<p align="center">
  <img src="previas/terminal-azul.webp" width="48%" alt="Vésper animada, roupa azul">
  <img src="previas/terminal-yandere.webp" width="48%" alt="Vésper animada, roupa yandere">
</p>

<p align="center"><sub>Os 60 quadros da animação: roupas <code>azul</code> e <code>yandere</code>.</sub></p>

Mostra a Vésper animada ao lado do Fastfetch, em GIF ou em caracteres. O guia de uso (ligar, desligar, Ctrl+L, app)
fica em [`docs/vesper-fetch.md`](../docs/vesper-fetch.md). Aqui fica o código.

| Arquivo | O que é |
|---|---|
| `__main__.py` | O programa inteiro. Para rodar, só usa Python 3 e o Fastfetch |
| `hd/<roupa>/<P ou M>/` | 60 quadros PNG da arte original (GIF) |
| `ascii/<roupa>/<estilo>/<P, M ou G>.xz` | 60 quadros de cada desenho em caracteres, gerados |
| `gerar_quadros.py` | Refaz a pasta `ascii/`. Precisa do Kitty, do numpy e da fonte JetBrains Mono |
| `empacotar.py` | Junta tudo em `build/vesper-fetch.pyz` |

## Gerar e instalar

```bash
cd vesper-fetch
kitty +launch gerar_quadros.py     # só se mudou a arte, a classe Cena ou o ciclo
python3 empacotar.py
python3 build/vesper-fetch.pyz --instalar
```

O `instalar-sidera.sh` já faz isso. O mesmo código gera sempre o mesmo sha256. A pasta `build/` não vai para o git. Ao mudar qualquer quadro, aumente
`VERSAO` em `__main__.py`: os quadros montados ficam em `~/.local/share/vesper-fetch/<VERSAO>/`.

## Como a animação roda

- **No Kitty,** o programa entrega 60 quadros, liga a repetição (`s=3,v=1`, sem fim) e termina. Quem anima é o Kitty.
- **O ASCII também é imagem no Kitty.** Cada letra é desenhada pelo próprio Kitty (`render_string`) na célula de
  12x27 px, com as cores misturadas em luz linear, como na tela. O fundo é transparente.
- **O ciclo tem 4,98 s e fecha sem salto** (`Cena.ciclo`): a luz começa e termina fora do desenho, cada estrela dá um
  número inteiro de voltas e as duas piscadas ficam no meio.
- **Os `.xz` guardam pontos RGBA,** com os 60 quadros juntos, porque um repete quase todo o anterior: 86 MB em PNG viram
  8,5 MB. Os PNGs são montados na primeira vez, sem Pillow.
- **Um número de imagem por janela** (`IMAGEM`): a animação nova apaga a anterior, e a memória não cresce.
- **Fora do Kitty,** o texto é redesenhado até alguém apertar uma tecla, que fica para o prompt.

`segundos` (ASCII) e `segundos_imagem` (GIF) valem 0 por padrão: sem parar. `parar_depois` só lembra o último tempo
escolhido no app Sidera.

## Medições (26/12/2026, ThinkPad L14, Kitty 0.48.2, tamanho M)

| Situação | CPU (de 1 núcleo) | Memória do Kitty (RSS) | Quadros em disco |
|---|---|---|---|
| 1 janela sem animação | 0,0% | 122 MB | 0 |
| 1 janela, GIF ou ASCII | 1,3% | 134 MB | 31 MB |
| 5 janelas, GIF ou ASCII | 5,3% | 648 MB (280 MB sem contar em dobro o que elas dividem) | 155 MB |
| Janela coberta por outra | cerca de 0% | igual | igual |

Medido por 30 s em sessão isolada com as janelas visíveis. Cada modo também rodou 3 minutos sem parar. Oito Ctrl+L seguidos
não aumentaram a memória. Fora do Kitty, o programa usa cerca de 0,9% enquanto anima.
