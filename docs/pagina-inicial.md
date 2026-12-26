# Página inicial do navegador (Firefox e Zen)

Uma página só, em `paginas/nova-aba/`, usada pelos dois navegadores.

| Arquivo | O que faz |
|---|---|
| `pagina.js` | Configuração, cores, fundo, textos, busca, atalhos, painel ⚙ e backup |
| `livre.js` | Posição livre dos módulos, edição na página (✎), Vésper e fala |
| `galeria.js` | Estilos: trocar, prévia, os meus, exportar e importar (✦) |
| `estilos/*.json` | Um arquivo por estilo |

## Criar um estilo

Na página: monte o layout, abra ✦ e use “Salvar atual como meu”. Para vir pronto com o Sidera, ponha um `.json` em
`paginas/nova-aba/estilos/` (copie um existente) e rode `python3 bin/sidera_comum.py nova-aba preparar`. Nenhum código muda.

- `nome`, `resumo`, `ordem`: o que a galeria mostra.
- `config`: só o que difere do padrão (`PADRAO` em `pagina.js`). Posições em % da página: `layout.livre.<módulo> = {x, y, l, a}`.
- `paleta` (opcional): cores próprias, usadas com “Cada estilo com o próprio tema” ligado.
- `falta` (opcional): mostra o estilo na galeria sem deixar usar, com o motivo.

Cada estilo guarda só o que você mudou nele. Nome, frases, busca, atalhos, tarefas e notas valem em todos.

## O que chega de fora (`~/.local/share/sidera/nova-aba/dados/`)

| Arquivo | Quem grava |
|---|---|
| `tema.js` | Noctalia, modelo `nova_aba` (muda com a paleta) |
| `papel.js`, `energia.js` | Ganchos em `config/noctalia/80-navegador.toml` |
| `estilos.js`, `vesper.js`, `vesper/` | `nova-aba preparar` (também ao entrar na sessão) |
| `config.js` | App Sidera |

A página lê tema, papel e energia de novo ao voltar para a aba. Qualquer um pode faltar.

## Janela do Zen

`~/.config/sidera/zen.conf`: `VIDRO` (transparência, 0 a 40 %), `LATERAL` (`some`, `icones`, `aberta`), `CANTOS` (px), `VISUAL`, `FONTE`,
`CORES`, `INICIO`, `NOVA_ABA`. Aplicar com o Zen fechado: `python3 bin/sidera_zen.py aplicar`. Voltar ao original: `restaurar`.
