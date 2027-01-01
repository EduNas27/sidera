# Sidera ISO

Gera a ISO do **Sidera 45 Andrômeda** escolhendo e editando o que vai nela, testa numa máquina virtual e guarda aqui ou manda para a nuvem. **Nenhuma ISO foi publicada.**

## Usar
`./sidera-iso` abre a janela (com `./sidera-iso atalho`, ela entra no menu de aplicativos como **Sidera ISO**).

1. Em **Montar**, ligue ou desligue as peças. Em **A mais**, ponha pacotes do Fedora ou do Terra, Flatpaks ou um arquivo `.rpm`. As escolhas ficam guardadas para a próxima vez.
2. Em **Editar** (opcional), mude o nome da edição, o papel de parede, o teclado e o fuso, inclua arquivos seus e comandos que rodam no fim. As escolhas podem ser guardadas como **receitas**, para ter mais de uma ISO.
3. Em **Nuvem** (opcional), adicione um destino e escolha o que acontece quando a ISO fica pronta: **deixar só neste PC** ou **enviar**.
4. Clique em **Gerar ISO**. Leva uns 20 minutos, sem senha, e continua se você fechar a janela. Os pacotes do Sidera, da Constelação e da Sidera Música são refeitos com a versão atual.
5. Em **ISOs prontas**, teste na máquina virtual deste PC ou, abrindo a geração, em **Testar em outro PC** ([guia](docs/testar-em-outro-pc.md)), envie, grave num pendrive (pelo Fedora Media Writer), veja o que mudou ou mande para a lixeira.

Só entra na ISO o que já tem commit no Sidera. Se uma geração falhar ou for cancelada, a ISO anterior continua no lugar.

No terminal: `sidera-iso pecas`, `ligar`, `desligar`, `mais`, `menos`, `conferir`, `gerar [--rapida]`, `lista`, `mudou`, `testar`, `outro-pc`, `apagar`, `editar`, `receita`, `destinos`, `conectar`, `depois`, `enviar`, `envio`, `link`. `sidera-iso ajuda` explica cada um.

**Compactação:** *Menor* é a de sempre; *Rápida* termina antes e gera um arquivo maior, boa para testar.

## Antes de publicar uma ISO
O Sidera é um Fedora Remix. As [regras de marca do Fedora](https://docs.fedoraproject.org/en-US/legal/trademarks/) e as licenças livres pedem:

1. Nenhum `fedora-logos`, `fedora-release` ou `fedora-release-notes` na lista de pacotes (`testes/instalado.sh` confere).
2. O aviso de Fedora Remix, com o link do Fedora oficial, perto do download.
3. O código-fonte de cada pacote publicado junto: `ferramentas/fontes.py saida/<nome>.fontes.txt`, depois `--conferir` e, para o que não tem link, `--baixar PASTA --sem-link`. ISOs antigas não têm esse arquivo: gere de novo.
4. Nada do RPM Fusion nem driver proprietário na imagem.

## Nuvem
Destinos: OneDrive, Google Drive, Dropbox, pCloud, Box, MEGA, Nextcloud ou WebDAV, S3 (Cloudflare R2, AWS, Magalu…), Backblaze B2, servidor por SSH e pasta ou disco externo.

- Vão a ISO, o `.sha256` e a lista de pacotes, com o nome da edição e o número da geração. A cópia deste PC nunca é apagada.
- Uma ISO já pronta também pode ser enviada, em **ISOs prontas**. Ali também se cria o link de download, nos serviços que oferecem (quem tiver o link baixa).
- Os serviços usam o [rclone](https://rclone.org). Se o PC não tem, o programa tira o binário do pacote assinado do Fedora para a sua conta, sem instalar nada no sistema. SSH e pasta usam o rsync.
- Se o envio parar no meio, SSH e pasta continuam de onde pararam; os outros recomeçam o arquivo.
- As chaves de acesso ficam em `~/.config/sidera-iso/nuvem.conf`, que só a sua conta lê.
- **Google Drive:** o Google está encerrando o acesso comum que o rclone empresta. Se a entrada for recusada, [crie um ID seu](https://rclone.org/drive/#making-your-own-client-id) e preencha na conexão.

## Como é feito
- `receita/`: o que o Sidera acrescenta à receita oficial do Fedora 45 (KIWI, commit fixo em `ferramentas/iso.sh`). `sidera.xml` é a lista completa; `pecas.toml` diz quais podem ser desligadas (peça nova = um bloco ali).
- `pacotes/`: `sidera-release` e `sidera-logos` (identidade).
- `ferramentas/`: `montador.py` (a lógica), `nuvem.py` (os destinos e o envio), `janela.py`, `tela_editar.py` e `tela_nuvem.py` (a janela), a geração em contêiner, na sua conta, sem administrador, e os testes em máquina virtual (`vm.sh`).
- `testes/`: `testes.py` (o programa e os envios), `janela.py` (a janela, na sessão isolada do Sidera), `montagem.sh` (se as edições chegam à receita) e `simular.sh` (se a lista de pacotes resolve com tudo desligado), sem gerar ISO.
- `saida/`: o resultado (fora do git). `Sidera-45-Andromeda.iso` é a última; `geracao-N.iso` são as guardadas, cada uma com a lista de pacotes e as escolhas.
