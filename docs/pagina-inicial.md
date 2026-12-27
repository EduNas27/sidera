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

No app Sidera ou na TUI: **Navegador**. Além das opções abaixo, lá ficam o navegador padrão, a galeria e a troca de estilo da página, os perfis,
exportar e importar (opções, nomes dos perfis e regras; nunca contas ou senhas), o **Reiniciar o Zen**, que só aparece quando há mudança
esperando e traz as abas de volta, e o **Restaurar o Zen original**. O Sidera nunca fecha o Zen sem você pedir.

`~/.config/sidera/zen.conf`: `VIDRO` (transparência, 0 a 40 %), `LATERAL` (`some`, `icones`, `aberta`), `CANTOS` (px), `IGUAL` (1 = cantos iguais aos das janelas), `VISUAL`, `FONTE`,
`CORES`, `INICIO`, `NOVA_ABA`. Aplicar com o Zen fechado: `python3 bin/sidera_zen.py aplicar`. Voltar ao original: `restaurar`.

## Perfis do Zen

Um perfil é um espaço do Zen com um contêiner só dele: abas, logins, atalhos, estilo e layout da página ficam separados, porque o
navegador guarda os dados da página por contêiner. Favoritos, senhas, extensões e histórico são os mesmos em todos.

`python3 ~/.local/bin/sidera_zen_perfis.py`:

| Comando | O que faz |
|---|---|
| `iniciar` | Cria Pessoal (Elegante), Trabalho e Leitura (Minimalista). O espaço vazio de fábrica vira o Pessoal |
| `criar NOME`, `renomear PERFIL NOVO`, `apagar PERFIL` | Apagar perde as abas e os logins daquele perfil |
| `trocar PERFIL` | Troca no Zen aberto. Nunca fecha abas |
| `modo manual\|horario\|area` | Forma de troca. As regras ficam em `~/.config/sidera/zen-perfis.json` |

- Não há extensão: `sistema/zen/sidera.cfg` dá ao Zen o comando `zen --sidera busca | perfil=<id> | pagina=<tela> | sincronizar | sair`.
  `pagina` abre a página no perfil em uso: `estilos`, `editar`, `config-fundo`, `config-vesper`, `config-busca` ou `usar=<estilo>`.
- Pedidos feitos com o Zen fechado esperam a próxima abertura (`sidera-perfis.json`, ao lado do `sidera.cfg`).
- A troca automática é um serviço pequeno (`sidera-zen-perfis.service`), que só existe quando ligada. Age uma vez a cada mudança de área ou de
  hora; o que você trocar à mão depois fica.
- `Ctrl+Alt+G` (`bin/sidera-navegador`): abre ou traz o Zen, com uma nova aba e o cursor na barra. A tecla muda no app, em Atalhos.
