#!/usr/bin/env python3
"""Página inicial do Firefox do Sidera em PDF (manual técnico e guia rápido, padrão corporativo:
capa, controle do documento, sumário, Parte I guia rápido, Parte II referência técnica, contracapa).

Uso: ferramentas/guia-pdf/nova-aba.py [saida.pdf]
Sem argumento, grava em "<repositório>/docs/Sidera — Página inicial do Firefox.pdf".
O visual (CSS, estrelas, logos) vem do manual.py: mudou lá, muda aqui. Páginas de altura fixa:
depois de mudar um texto, `pdftoppm -r 50` e olhar se nada invade o rodapé.
Prints: docs/prints/2026-12-20-nova-aba-* (gerados com dados de demonstração, sem nada pessoal).
"""
import os
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from markdown_it import MarkdownIt
from PIL import Image

AQUI = Path(__file__).resolve().parent
R = AQUI.parents[1]
M = R / "assets/marca"
PR = R / "docs/prints"

VERSAO = "1.2"
DATA = "26/12/2026"
CODIGO = "SID-NAV-001"
TITULO = "Página inicial do Firefox"
PLATAFORMA = "Fedora 45 · Arch Linux · Firefox 158"


def _commit():
    try:
        return subprocess.run(["git", "-C", str(R), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True).stdout.strip() or "—"
    except OSError:
        return "—"


COMMIT = _commit()
md = MarkdownIt("commonmark").enable("table")

# CSS, estrelas() e SIMB vêm do manual.py (mesmo padrão visual, uma fonte só)
_fonte = (AQUI / "manual.py").read_text()
_bloco = _fonte[_fonte.index("# ---------------------------------------------------------------- estilo"):
                _fonte.index("def topo(")]
_ns = {"M": M, "random": random}
exec(_bloco, _ns)
CSS, estrelas, SIMB = _ns["CSS"], _ns["estrelas"], _ns["SIMB"]
CSS += """
figure { margin: 1.5mm 0 3mm; }
figure img { width: 100%; border-radius: 6px; border: 1px solid #dfe6f6; display: block; }
figcaption { font-size: 7.4pt; color: #7a86a8; margin-top: 1.2mm; font-family: JBM; }
.abas { display: grid; grid-template-columns: repeat(4, 1fr); gap: 2.4mm; margin: 2mm 0 3mm; }
.abas figure { margin: 0; }
.abas img { border-radius: 5px; }
.fluxo.v { flex-direction: column; align-items: stretch; }
.fluxo.v i { text-align: center; }
.marca { font-family: JBM; color: #4F8CFF; }
"""

TMP = Path(tempfile.mkdtemp(prefix="sidera-pdf-"))


def recorte(arq, caixa, nome):
    """Recorta um print (só no PDF; o original fica como está)."""
    d = TMP / nome
    with Image.open(PR / arq) as im:
        im.crop(caixa).save(d)
    return d


def img(arq, legenda, altura=None):
    arq = Path(arq) if Path(arq).is_absolute() else PR / arq
    st = f' style="max-height:{altura}mm;object-fit:cover;object-position:top"' if altura else ""
    return f'<figure><img src="{arq.as_uri()}"{st}><figcaption>{legenda}</figcaption></figure>'


def grade(*cols):
    return '\n\n<div class="grade">' + "".join(f"<div>\n\n{c}\n\n</div>" for c in cols) + "</div>\n\n"


def caixa(tipo, titulo, texto):
    return f'\n\n<div class="caixa {tipo}"><b>{titulo}</b> {texto}</div>\n\n'


def kpi(numero, rotulo):
    return f'<div class="kpi"><div class="kn">{numero}</div><div class="kr">{rotulo}</div></div>'


SECOES = []


def secao(sid, rotulo, titulo, corpo, parte=None):
    SECOES.append({"id": sid, "rotulo": rotulo, "titulo": titulo, "corpo": corpo, "parte": parte})


# ---------------------------------------------------------------- conteúdo
secao("1", "1 · RESUMO EXECUTIVO", "Resumo executivo", f"""
A **página inicial do Sidera** substitui a nova aba e a janela nova do Firefox por uma página no
estilo do desktop: vidro translúcido, fonte Outfit, céu estrelado discreto sobre uma imagem de fundo
escolhida por você. Ela reúne avatar e saudação, relógio, data, busca, atalhos, tarefas, notas e
uma frase no rodapé. Funciona no Fedora e no Arch, **sem extensão**, e é ligada, desligada e
ajustada pela interface.

<div class="kpis">{kpi("0", "extensões: autoconfig<br>do próprio Firefox")}{kpi("9", "itens na página,<br>cada um liga e desliga")}{kpi("4", "abas no painel ⚙,<br>mudanças ao vivo")}{kpi("2", "distros testadas:<br>Fedora 45 e Arch")}</div>

{img("2026-12-20-nova-aba-pagina.png", "Figura 1 — A página com o fundo do Sidera (dados de demonstração).", 98)}

### Princípios
| Princípio | Como é garantido |
|---|---|
| **Tudo pela interface** | Ligar, fundo, avatar e abrir o ⚙: App → Navegador e TUI → Navegador. O resto: ⚙ da própria página. |
| **Volta ao padrão** | O Firefox recebe só valores padrão (`defaultPref`): nada vai para o perfil. Desligar ou `./desinstalar.sh` devolve o original. |
| **Legível com qualquer imagem** | Cores clareadas até contraste 4,5:1; vidro mais denso e sombra atrás do texto quando a imagem é clara. |
| **Privacidade** | Sem serviço de terceiros: só a busca escolhida e o ícone pedido ao próprio site do atalho. Dados ficam no computador. |
""")

secao("2", "PARTE I · 2 · A PÁGINA", "O que aparece na página", f"""
Cada item pode ser ligado, desligado e reordenado em ⚙ → Layout e widgets.

| Item | O que faz |
|---|---|
| **Avatar e saudação** | Avatar redondo (do sistema, imagem ou nenhum), saudação por horário com o seu nome e a data em português. |
| **Relógio** | Grande, 24 h ou 12 h (AM/PM), com ou sem segundos (na cor de destaque). |
| **Busca** | DuckDuckGo (padrão), Google, Brave ou um endereço seu com `%s`. Um endereço digitado (`site.com`) abre direto. |
| **Atalhos** | Grade de sites; ícone em letras ou o do próprio site. Editar, remover, arrastar e adicionar na própria página. |
| **Tarefas** | Escrever e Enter adiciona; marcar risca; ✕ apaga. |
| **Notas** | Texto livre, salvo sozinho enquanto você digita. |
| **Frase do rodapé** | Sorteada a cada aba, de uma lista que você edita. |
| **Botões de cor** | Três círculos no topo: Azul (`#7aa7ff`), Rosa (`#ff7aa8`) e Da imagem. Podem ser escondidos. |
| **⚙** | Abre o painel de configurações pela direita. |

<div class="grade">{img("2026-12-20-nova-aba-colorida.png", "Figura 2 — Elegante, com uma imagem colorida.")}{img("2026-12-20-nova-aba-minimalista.png", "Figura 3 — Minimalista: sem cartões, só o essencial.")}</div>

**Dois estilos** (no topo do ⚙): **Elegante** mostra tudo em cartões de vidro; **Minimalista** deixa
saudação, relógio, busca numa linha e atalhos em círculos, e esconde tarefas, notas, frase, botões de
cor e estrelas (cada um pode ser religado em Layout e widgets).
""", parte="I")

secao("3", "PARTE I · 3 · LIGAR E ESCOLHER", "Ligar, fundo e avatar", f"""
{img("2026-12-20-nova-aba-app.png", "Figura 4 — App Sidera → Navegador.", 112)}
""" + grade("""
### Ligar e desligar
1. `Super+I` → **Navegador**.
2. Da primeira vez: **Instalar** a ligação com o Firefox (pede a senha uma vez).
3. Ligue **Usar a página do Sidera**.
4. Feche e abra o Firefox: nova aba (`Ctrl+T`) e janela nova (`Ctrl+N`) abrem a página.

Desligar: a mesma chave. O Firefox volta à nova aba padrão ao reabrir.

### No menu de terminal
`Super+Shift+Enter` → **Navegador**: ligar/desligar, instalar a ligação, fundo e avatar por
caminho, papel de parede atual, avatar do sistema e abrir as configurações.
""", """
### Fundo
**Trocar fundo** (escolher imagem), **Usar o papel de parede atual** ou **Sem imagem** (céu do
Sidera). O app copia a imagem e tira as cores dela, que aparecem como bolinhas ao lado.

### Avatar
**Usar avatar do sistema**: procura `~/.face`, depois
`/var/lib/AccountsService/icons/<usuário>` e por fim o avatar do Noctalia. Ou **Escolher imagem**
(recortada em círculo), ou **Sem avatar**.

### Configurações da página
**Abrir** leva ao Firefox com o ⚙ já aberto. Fundo e avatar trocados no app valem na próxima
aba, e vencem o que tiver sido escolhido dentro da página.
"""), parte="I")

_abas = [recorte(f"2026-12-20-nova-aba-config-{a}.png", (1440, 0, 1920, 1080), f"{a}.png")
         for a in ("fundo", "layout", "textos", "busca")]
secao("4", "PARTE I · 4 · CONFIGURAÇÕES", "Painel de configurações (⚙)", """
O ⚙ no canto superior direito abre o painel deslizando da direita. No topo, o **estilo**
(Elegante ou Minimalista); embaixo, quatro abas. Toda mudança vale na hora (textos enquanto você digita).
**Restaurar padrão** volta aparência, layout, textos e busca ao início (atalhos, tarefas e notas
ficam); **Pronto** fecha (ou `Esc`, ou clique fora).

<div class="abas">""" + "".join(
    f'<figure><img src="{p.as_uri()}"><figcaption>{n}</figcaption></figure>'
    for p, n in zip(_abas, ("Fundo e cores", "Layout e widgets", "Textos e fonte", "Busca e backup"))) + """</div>

| Aba | Ajustes |
|---|---|
| **Fundo e cores** | Trocar imagem; ajuste (preencher, ajustar, centralizar); desfoque (0–30 px); escurecimento (0–90%); estrelas; cor de destaque (Azul, Rosa, Da imagem, Personalizada); cores da imagem; transparência do vidro; arredondamento; vidro fosco (desfoca atrás dos cartões, mais pesado). |
| **Layout e widgets** | Ligar e reordenar cada item (arrastar ou setas); avatar; botões de cor; tamanho do relógio; atalhos por linha (3–10); tarefas e notas no meio ou numa coluna à esquerda/direita; posição (esquerda, centro, direita), altura e largura do bloco central; escala geral (60–160%). |
| **Textos e fonte** | Nome; avatar (fonte, tamanho, borda na cor de destaque); saudações de madrugada, manhã, tarde e noite (`{nome}` vira o seu nome); frases do rodapé (uma por linha); 12 h/24 h; segundos; formato da data; fonte (Outfit, do sistema, serifa, monoespaçada) e tamanho do texto. |
| **Busca e backup** | Buscador; abrir atalhos na mesma aba ou em nova; **Exportar** e **Importar** tudo num arquivo JSON. |
""", parte="I")

secao("5", "PARTE I · 5 · USO E SOCORRO", "Atalhos, backup e socorro", grade("""
### Atalhos
- **Editar / remover:** passe o mouse no atalho: ✎ e ✕.
- **Adicionar:** "+ Adicionar atalho" aparece embaixo da grade.
- **Reordenar:** arraste um atalho sobre outro.
- **Ícone:** *Letras* (iniciais na cor de destaque) ou *Ícone do site*; sem ícone, ficam as letras.
- Endereço sem `https://` é completado; `javascript:` e afins são recusados.

### Backup
⚙ → Busca e backup → **Exportar** gera `sidera-nova-aba-<data>.json` com aparência, textos,
atalhos, tarefas, notas e as imagens escolhidas na página. **Importar** aplica tudo de volta (em
outro computador também).

### Onde ficam os seus dados
Atalhos, tarefas, notas e ajustes ficam no armazenamento do Firefox para a página
(`localStorage`). Limpar os dados de sites do Firefox apaga tudo: exporte antes.
""", """
### Se algo der errado
| Sintoma | O que fazer |
|---|---|
| Nova aba ainda é a do Firefox | Feche **todas** as janelas e abra o Firefox. Confira em App → Navegador: ligada e "Ligação instalada". |
| App diz "desatualizada" | **Atualizar** (pede a senha): o Firefox ou o Sidera mudou os arquivos. |
| Firefox em Flatpak | Não aceita a ligação; instale o Firefox da distro. |
| "Outro autoconfig" | A instalação já tem um autoconfig de outro programa; o Sidera não mexe nele. |
| Fundo sumiu ou cores estranhas | App → Navegador → Trocar fundo de novo. |
| Página sem estilo | App → Navegador (refaz os arquivos) ou `./instalar.sh --ferramentas`. |
| Quero o Firefox como era | Desligue no app, ou `./desinstalar.sh`. |
"""), parte="I")

secao("6", "PARTE II · 6 · ARQUITETURA", "Arquitetura", """
Três peças, sem extensão e sem servidor: os arquivos de **autoconfig** na pasta do Firefox (root,
instalados uma vez), a **página** na pasta de dados do usuário e o **app** que grava escolhas e cores.

<div class="camadas">
  <div class="cam usuario"><b>Usuário</b><span>Ctrl+T · Ctrl+N · abrir o Firefox · ⚙ da página · App → Navegador</span></div>
  <div class="cam telas"><div class="cx"><b>sidera-app / sidera</b><span>Navegador: ligar, fundo, avatar</span></div>
       <div class="cx"><b>sidera_comum.py</b><span>nova_aba_* · paleta_imagem · avatar_do_sistema</span></div>
       <div class="cx"><b>instalar.sh / desinstalar.sh</b><span>põe e tira tudo</span></div></div>
  <div class="cam logica"><b>~/.config/sidera/nova-aba.conf</b><span>LIGADO="1" · URL="file:///…/index.html" (o app escreve, o autoconfig lê)</span></div>
  <div class="cam base"><div class="cx"><b>Autoconfig (root)</b><span>defaults/pref/sidera-nova-aba.js → sidera-nova-aba.cfg</span></div>
       <div class="cx"><b>Firefox</b><span>browser.startup.homepage · AboutNewTab.newTabURL</span></div>
       <div class="cx"><b>Página</b><span>index.html · estilo.css · pagina.js · dados/config.js</span></div></div>
  <div class="cam so"><b>Armazenamento</b><span>dados/ (fundo, avatar, paleta) · localStorage do Firefox (ajustes, atalhos, tarefas, notas)</span></div>
</div>

### Ao abrir o Firefox
<div class="fluxo"><div><b>Firefox inicia</b><span>lê defaults/pref</span></div><i>→</i>
<div><b>.cfg roda</b><span>sandbox desligada</span></div><i>→</i>
<div><b>lê nova-aba.conf</b><span>LIGADO e URL</span></div><i>→</i>
<div><b>defaultPref</b><span>homepage</span></div><i>→</i>
<div><b>newTabURL</b><span>reaplicado no início</span></div></div>

### Ao abrir uma aba
<div class="fluxo"><div><b>index.html</b><span>cópia local</span></div><i>→</i>
<div><b>dados/config.js</b><span>fundo, avatar, paleta, nome</span></div><i>→</i>
<div><b>localStorage</b><span>ajustes da página</span></div><i>→</i>
<div><b>pagina.js</b><span>aplica e desenha</span></div></div>

Ligar e desligar depois da instalação não pede senha: só o `nova-aba.conf` muda, e vale ao reabrir
o Firefox.
""", parte="II")

secao("7", "PARTE II · 7 · FIREFOX", "Integração com o Firefox", grade("""
### Arquivos do autoconfig
`<firefox>/defaults/pref/sidera-nova-aba.js`:
```
pref("general.config.filename",
     "sidera-nova-aba.cfg");
pref("general.config.obscure_value", 0);
pref("general.config.sandbox_enabled", false);
```
`<firefox>/sidera-nova-aba.cfg` (primeira linha é comentário, como o Firefox exige):
1. lê `$XDG_CONFIG_HOME/sidera/nova-aba.conf` (ou `~/.config`);
2. só segue com `LIGADO="1"` e uma `URL` `file:///` de caracteres seguros;
3. `defaultPref("browser.startup.homepage", URL)`: página inicial e janela nova;
4. `AboutNewTab.newTabURL = URL` (módulo `AboutNewTab.sys.mjs`): nova aba; reaplicado em
   `final-ui-startup` e `browser-delayed-startup-finished`.

### Por que só `defaultPref`
Valor padrão não é gravado no `prefs.js` do perfil. Sem os arquivos (ou com `LIGADO="0"`), o
Firefox volta exatamente ao que era. Uma página inicial escolhida por você nas Configurações do
Firefox continua valendo por cima.
""", """
### Onde está o Firefox
| Distro | Pasta |
|---|---|
| Fedora | `/usr/lib64/firefox` |
| Arch | `/usr/lib/firefox` (`/usr/lib64` é link) |
| Manual | `/opt/firefox` |

Ordem: a pasta real do binário `firefox` (`readlink -f`), depois a tabela. O caminho é resolvido
(sem link), e a pasta precisa ter `application.ini` e `defaults/pref`.

### Situações tratadas
| Situação | Resultado |
|---|---|
| Firefox só em Flatpak | Aviso: pasta somente leitura, sem autoconfig. |
| Flatpak + distro | Instala no da distro e avisa. |
| Outro `general.config.filename` | Não mexe; avisa "outro autoconfig". |
| Arquivos diferentes do repositório | "Atualizar" no app. |
| Firefox aberto | Avisa para fechar e abrir. |

### Instalação dos arquivos
`pkexec /bin/sh -c 'install -D -o root -g root -m 644 …'` copia os dois arquivos do repositório
(`sistema/firefox/`) e acerta o SELinux (`restorecon`). Não fica ajudante root instalado.
"""), parte="II")

secao("8", "PARTE II · 8 · CORES", "Cores da imagem e legibilidade", """
### O problema: canvas "tainted" em `file://`
Para tirar as cores de uma imagem, a página precisaria desenhá-la num `<canvas>` e ler os pixels
(`getImageData`). Em `file://`, o Firefox trata **cada arquivo como uma origem própria**: uma
imagem de outro arquivo, **mesmo da mesma pasta**, deixa o canvas "tainted", e a leitura falha.
`fetch()` de um JSON local também é recusado.
""" + caixa("info", "Solução escolhida.",
            "O app copia a imagem para <code>dados/</code> e <b>calcula a paleta ele mesmo</b> (Pillow), "
            "gravando tudo em <code>dados/config.js</code> (<code>window.SIDERA_NOVA_ABA = {…}</code>), que a "
            "página carrega por <code>&lt;script src&gt;</code>, algo que funciona em <code>file://</code>. Só copiar a "
            "imagem para a pasta não bastaria (mesma pasta ainda é outra origem), e um servidor local seria "
            "um processo a mais rodando.") + grade("""
### Cálculo da paleta (`sc.paleta_imagem`)
1. Reduz a imagem a 64 px.
2. Agrupa os pixels em caixas de cor (3 bits por canal) e tira a média de cada.
3. Escolhe até 6 cores bem diferentes entre si (distância > 60), das mais frequentes.
4. Ordena pela vivacidade: croma² × √frequência (azul-marinho quase preto não conta como vivo).
5. Clareia cada uma em HSL, mantendo o tom, até contraste **4,5:1** com o vidro (`#0b1020`).
6. Guarda também a luminância média da imagem.

A primeira cor é a sugerida para o destaque no modo **Da imagem**.
""", """
### Imagem escolhida dentro da página
Vira `data:` URL (reduzida a 2200 px, JPEG 86%), que o canvas lê sem bloqueio. A página faz a
mesma conta em JavaScript. O avatar escolhido na página é recortado em 256 px.

### Legibilidade com qualquer imagem
- Texto claro (`#eef2ff`) com sombra dupla.
- Cor de destaque (inclusive a personalizada) clareada até 4,5:1.
- Imagem clara (luminância alta): o vidro fica mais denso e uma sombra radial escurece atrás do bloco central.
- Escurecimento e desfoque ajustáveis por você.

### Desempenho (v1.1)
O fundo é desenhado num canvas, desfocado **uma vez** por mudança; os cartões não desfocam o que está
atrás (só com Vidro fosco). Antes, o navegador refazia os dois desfoques a cada quadro, e a página
parecia travada ao mexer num controle.

### Nomes com hash
`fundo-<sha1>.jpg`, `avatar-<sha1>.png`: trocar a imagem muda o nome, e o Firefox nunca mostra uma
cópia velha do cache.
"""), parte="II")

secao("9", "PARTE II · 9 · ARQUIVOS", "Arquivos e dados", """
| O quê | Onde | Quem escreve |
|---|---|---|
| Código da página | `<repo>/paginas/nova-aba/` (`index.html`, `estilo.css`, `pagina.js`, `fontes/`) | repositório |
| Página instalada | `~/.local/share/sidera/nova-aba/`: `index.html` **cópia**, o resto links para o repo | `nova_aba_preparar()` |
| Dados do app | `…/nova-aba/dados/`: `fundo-*.jpg`, `avatar-*.png`, `avatar-sistema-*.png`, `config.js` | app / TUI |
| Liga/desliga | `~/.config/sidera/nova-aba.conf` (`LIGADO`, `URL`) | app / TUI / instalador |
| Autoconfig | `<firefox>/defaults/pref/sidera-nova-aba.js`, `<firefox>/sidera-nova-aba.cfg` | pkexec / instalador |
| Fonte do autoconfig | `<repo>/sistema/firefox/` | repositório |
| Ajustes da página | `localStorage` do Firefox: `sidera-nova-aba:config`, `:atalhos`, `:tarefas`, `:notas`, `:imagens`, `:app-vistos` | a página |
""" + caixa("aviso", "Por que index.html é cópia.",
            "O Firefox segue o link simbólico de um <code>file://</code>: a base da página viraria a pasta do "
            "repositório, e <code>dados/</code> seria procurado lá. Os outros arquivos podem ser links (mudanças no "
            "repositório valem na próxima aba); o <code>index.html</code> é recopiado quando muda.") + grade("""
### `dados/config.js`
| Campo | Conteúdo |
|---|---|
| `nome` | primeiro nome do GECOS |
| `fundo`, `fundoNome` | caminho relativo e nome original |
| `paleta` | `cores[]` e `luminancia` |
| `avatarFonte` | `sistema`, `imagem` ou `nenhum` |
| `avatarImagem`, `avatarSistema` | caminhos relativos |
| `eventos` | data (ms) da última troca de fundo e avatar |
""", """
### App ↔ página
A página guarda em `:app-vistos` os `eventos` que já viu. Uma troca nova no app (fundo ou avatar)
**vence** o que foi escolhido dentro da página; depois disso, escolhas na página voltam a valer.
Várias abas abertas se acompanham pelo evento `storage`.

### Linha de comando
```
sidera_comum.py nova-aba preparar
sidera_comum.py nova-aba ligar
sidera_comum.py nova-aba desligar
sidera_comum.py nova-aba status
```
`#config` na URL abre o ⚙; `#config-layout`, `#config-textos`, `#config-busca` abrem a aba.
"""), parte="II")

secao("10", "PARTE II · 10 · IMPLANTAÇÃO", "Instalação, desinstalação e testes", grade("""
### Instalação (`instalar.sh`)
- `--ferramentas` (e a instalação completa): põe a página no lugar (`nova-aba preparar`), sem
  ligar nada no Firefox.
- Instalação completa: etapa **Página inicial do Firefox**: detecta a pasta, avisa sobre
  Flatpak e outro autoconfig, **pergunta**, instala os dois arquivos com `sudo` e liga.
- `--sem-firefox`: pula a pergunta. `--dry-run`: só mostra.

### Desinstalação (`desinstalar.sh`)
- Novo script, com `--dry-run` e `--sim`; pergunta antes.
- Tira os dois arquivos de **toda** pasta de Firefox encontrada (sem repetir pastas com link),
  apaga `nova-aba.conf` e `~/.local/share/sidera/nova-aba`.
- O Firefox volta à nova aba e à página inicial padrão.
- Tarefas e notas ficam no Firefox até limpar os dados de sites.
- Hoje só desfaz esta página; os outros itens do tema estão como pendência.
""", """
### Testes feitos (20/12/2026)
| Teste | Resultado |
|---|---|
| Autoconfig numa cópia do Firefox 158, perfil novo: abertura, nova aba, janela nova | página do Sidera nos três |
| O mesmo com `LIGADO="0"` | nova aba e página do Fedora (padrão) |
| Preferência no perfil (`prefHasUserValue`) | `false`: nada gravado |
| Arquivos reais instalados em `/usr/lib64/firefox` | iguais ao repositório; abertura, nova aba e janela nova OK |
| Container **Fedora 45** + `firefox` | detecta `/usr/lib64/firefox`; instala, liga, `--dry-run`, desinstala |
| Container **Arch** + `firefox` | detecta `/usr/lib/firefox`; instala, liga, desinstala |
| Página: 14 testes de lógica | 14 ✓, sem erro de JavaScript |
| v1.1: mouse e teclado reais (WebDriver BiDi): arrastar, chaves, digitar, estilos | tudo aplica e grava |
| v1.1: tempo por quadro ao mexer num controle | 248 → 43 ms |
| v1.1: 11 controles deslizantes (próprios) arrastados, clique e setas | todos mudam e gravam |
| Fundos claro, escuro e colorido | texto legível nos três |
| TUI (Textual pilot) e app (GTK, foto da janela) | telas e ações OK |
| `shellcheck` dos dois scripts | sem avisos |
"""), parte="II")

secao("11", "PARTE II · 11 · SEGURANÇA", "Segurança, privacidade e limitações", grade("""
### Segurança
- O `.cfg` roda com privilégio do navegador (`sandbox_enabled=false`), por isso é **fixo**,
  root:root 644, copiado do repositório, e não executa nada vindo do usuário: só lê duas chaves do
  `nova-aba.conf` e aceita a URL apenas se for `file:///` com caracteres seguros.
- A senha é pedida só para instalar ou remover os dois arquivos (`pkexec`).
- Atalhos aceitam só `http`, `https`, `file` e `ftp`; importação de backup valida cada campo e só
  aceita imagens `data:image/…`.
- Textos do usuário entram na página como texto, nunca como HTML.

### Privacidade
- Nenhum serviço de terceiros: o ícone de um atalho é pedido ao **próprio site**
  (`/favicon.ico`, sem referer).
- A busca vai ao buscador escolhido; nada mais sai do computador.
- Os prints deste documento usam dados de demonstração.
""", """
### Limitações conhecidas
| Limitação | Motivo |
|---|---|
| Ligar/desligar vale só ao reabrir o Firefox | O autoconfig roda na abertura. |
| Firefox Flatpak não aceita | Pasta de instalação somente leitura. |
| A barra de endereço mostra `file:///…` | Página local; o Firefox não esconde. |
| Primeira abertura de um perfil novo mostra a boas-vindas | Comportamento do Firefox. |
| Aviso laranja "não deixa a página guardar dados" | Dados de sites bloqueados ou janela privativa: ajustes só até fechar a aba. |
| Página inicial escolhida nas Configurações do Firefox vence | `defaultPref` não sobrescreve escolha do usuário (de propósito). |
| Dados no `localStorage` somem ao limpar os dados de sites | Exporte o backup antes. |
| `desinstalar.sh` só desfaz esta página | Outros itens: pendência. |
| Outros navegadores (Chromium, Brave) | Fora do escopo; a página abre neles como arquivo, sem ser a nova aba. |
"""), parte="II")


# ---------------------------------------------------------------- páginas
def topo(texto):
    return f'<div class="topo"><img src="{SIMB}"><span>{texto}</span></div>'


def rodape(n, total):
    return (f'<div class="rodape"><span>{CODIGO} · Sidera — {TITULO} · v{VERSAO} · {DATA}</span>'
            f'<span>Público · um produto EduNasc</span><span>{n:02d} / {total:02d}</span></div>')


def pagina(conteudo, n, total, cabecalho=TITULO.upper()):
    return f'<section class="pagina">{topo(cabecalho)}{conteudo}{rodape(n, total)}</section>'


ordem = ["capa", "controle", "sumario", "1", "parte-I"]
ordem += [s["id"] for s in SECOES if s["parte"] == "I"]
ordem += ["parte-II"] + [s["id"] for s in SECOES if s["parte"] == "II"] + ["contra"]
total = len(ordem)
num = {o: i for i, o in enumerate(ordem, start=1)}
por_id = {s["id"]: s for s in SECOES}

capa = f"""<section class="pagina escura capa">{estrelas(13)}<div class="centro">
<img class="logo" src="{SIMB}">
<img class="mascote" src="{(R / 'imagens/mascote/vesper-acenando.png').as_uri()}">
<div class="eyebrow">DOCUMENTAÇÃO OFICIAL</div>
<h1>Página inicial<br>do Firefox</h1>
<div class="sub">Nova aba e janela nova do Sidera: guia rápido de uso e referência técnica da integração com o Firefox.</div>
<div class="meta"><span>CÓDIGO <b>{CODIGO}</b></span><span>VERSÃO <b>{VERSAO}</b></span><span>DATA <b>{DATA}</b></span></div>
</div><div class="produto"><span>UM PRODUTO</span>
<img src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>"""

controle = f"""<div class="rotulo">CONTROLE DO DOCUMENTO</div><h1 class="titulo">Controle do documento</h1>
""" + md.render(f"""
| Campo | Valor |
|---|---|
| Título | Sidera — {TITULO} |
| Código | {CODIGO} |
| Versão | {VERSAO} |
| Data | {DATA} |
| Classificação | Público |
| Produto | Sidera (ambiente de desktop) · EduNasc |
| Plataforma de referência | {PLATAFORMA} |
| Base de código | repositório `sideralinux/sidera`, branch `main`, commit `{COMMIT}` |
| Documento relacionado | `SID-MAN-001` — Manual técnico e guia rápido do Sidera |
| Gerado por | `ferramentas/guia-pdf/nova-aba.py` |

### Histórico de revisões
| Versão | Data | Descrição |
|---|---|---|
| 1.2 | 26/12/2026 | Vésper, a mascote do Sidera, na capa |
| 1.1 | 20/12/2026 | Estilos Elegante e Minimalista; fundo em canvas e vidro sem desfoque por padrão (controles voltaram a responder); controle deslizante próprio; textos valem ao digitar; aviso quando o Firefox não guarda dados |
| 1.0 | 20/12/2026 | Primeira versão: página inicial (nova aba + janela nova), seção Navegador do app e da TUI, autoconfig, `desinstalar.sh` (commits `25f8a67`, `cbc11df`) |

### Público-alvo
| Perfil | Leitura recomendada |
|---|---|
| Usuário do desktop | Parte I (seções 2 a 5) |
| Instalação e suporte | Seções 1, 5, 7 e 10 |
| Mantenedor / desenvolvedor | Parte II completa |
| Segurança / auditoria | Seções 7 e 11 |

### Convenções
- `App → Navegador` indica um caminho no app Sidera (`Super+I`); ⚙ é o botão da própria página.
- `<repo>` é a pasta do clone; `<firefox>` é a pasta de instalação do Firefox (seção 7).
- Texto em `monoespaçado` é comando, tecla, chave ou caminho.
- Fonte única: `docs/*.md` do repositório; em caso de divergência, vale o repositório.
""")

linhas = []
for o in ordem:
    if o.startswith("parte-"):
        p = o.split("-")[1]
        nome = "Guia rápido de uso" if p == "I" else "Referência técnica"
        linhas.append(f'<div class="parte">PARTE {p} · {nome.upper()}</div>')
    elif o in por_id:
        s = por_id[o]
        linhas.append(f'<div class="lin"><span class="n">{s["id"]}</span><span class="t">{s["titulo"]}</span>'
                      f'<span class="p">{num[o]:02d}</span></div>')
sumario = ('<div class="rotulo">SUMÁRIO</div><h1 class="titulo">Sumário</h1><div class="toc">'
           f'<div class="lin"><span class="n">—</span><span class="t">Controle do documento</span><span class="p">{num["controle"]:02d}</span></div>'
           + "".join(linhas) + "</div>")


def divisoria(p, titulo, texto, itens, semente):
    lis = "".join(f'<li><span>{s["id"].rjust(2, "0")}</span>{s["titulo"]}</li>' for s in itens)
    return (f'<section class="pagina escura divisoria">{estrelas(semente)}<div class="centro">'
            f'<div class="np">PARTE {p}</div><h1>{titulo}</h1><p>{texto}</p><ul>{lis}</ul></div></section>')


partes = []
for o in ordem:
    n = num[o]
    if o == "capa":
        partes.append(capa)
    elif o == "controle":
        partes.append(pagina(controle, n, total))
    elif o == "sumario":
        partes.append(pagina(sumario, n, total))
    elif o == "parte-I":
        partes.append(divisoria("I", "Guia rápido<br>de uso",
                                "Para quem usa: o que a página mostra, como ligar, trocar fundo e avatar, o painel ⚙ e o que fazer quando algo dá errado.",
                                [s for s in SECOES if s["parte"] == "I"], 17))
    elif o == "parte-II":
        partes.append(divisoria("II", "Referência<br>técnica",
                                "Para quem instala, mantém ou audita: arquitetura, integração com o Firefox, cálculo das cores, arquivos, implantação, testes e segurança.",
                                [s for s in SECOES if s["parte"] == "II"], 19))
    elif o == "contra":
        cores = "".join(f'<div style="background:{c}"></div>' for c in
                        ("#0A0E1A", "#121829", "#4F8CFF", "#7aa7ff", "#ff7aa8", "#DCE6FF", "#2A3550"))
        partes.append(f"""<section class="pagina escura capa contra">{estrelas(23)}<div class="centro">
<img style="width:30mm" src="{(M / 'Sidera/Simbolo/sidera-simbolo-fundo-escuro.svg').as_uri()}">
<p class="citacao" style="margin-top:12mm">“O céu não tem pressa, e mesmo assim as estrelas chegam.”</p>
<div class="autor">— FRASE DO RODAPÉ DA PÁGINA</div><div class="paleta">{cores}</div></div>
<div class="produto"><img style="width:44mm" src="{(M / 'EduNasc/Logo-completo/edunasc-logo-completo-fundo-escuro.svg').as_uri()}"></div></section>""")
    else:
        s = por_id[o]
        cab = {"I": "PARTE I · GUIA RÁPIDO", "II": "PARTE II · REFERÊNCIA TÉCNICA"}.get(s["parte"], TITULO.upper())
        partes.append(pagina(f'<div class="rotulo">{s["rotulo"]}</div><h1 class="titulo">{s["titulo"]}</h1>'
                             f'{md.render(s["corpo"])}', n, total, cab))

html = (f'<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Sidera — {TITULO}</title>'
        f'<style>{CSS}</style></head><body>{"".join(partes)}</body></html>')

saida = (Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else R / "docs" / f"Sidera — {TITULO}.pdf")
if os.environ.get("SIDERA_MANUAL_HTML"):
    Path(os.environ["SIDERA_MANUAL_HTML"]).write_text(html)
arq = TMP / "nova-aba.html"
arq.write_text(html)
amb = dict(os.environ, LANG="C", LC_ALL="C", LANGUAGE="C")
r = subprocess.run([sys.executable, "-I", str(AQUI / "imprimir.py"), str(arq), str(saida)], env=amb)
for f in TMP.iterdir():
    f.unlink()
TMP.rmdir()
sys.exit(r.returncode)
