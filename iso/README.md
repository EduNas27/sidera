# Sidera ISO

<p align="center"><img src="../imagens/Wallpapers/Vesper/azul-16-estrela-nas-maos.jpg" width="100%" alt="Vésper com a estrela do Sidera nas mãos"></p>

Gera a ISO do **Sidera 45 Andrômeda** escolhendo o que vai nela, e testa numa máquina virtual. **Nenhuma ISO foi publicada.**

## Usar
`./sidera-iso` abre a janela (com `./sidera-iso atalho`, ela entra no menu de aplicativos como **Sidera ISO**).

1. Em **Montar**, ligue ou desligue as peças. Em **A mais**, ponha pacotes do Fedora ou do Terra, Flatpaks ou um arquivo `.rpm`. As escolhas ficam guardadas para a próxima vez.
2. Clique em **Gerar ISO**. Leva uns 20 minutos, sem senha, e continua se você fechar a janela. Os pacotes do Sidera, da Constelação e da Sidera Música são refeitos com a versão atual.
3. Em **ISOs prontas**, teste na máquina virtual, grave num pendrive (pelo Fedora Media Writer), veja o que mudou ou mande para a lixeira.

Só entra na ISO o que já tem commit no Sidera. Se uma geração falhar ou for cancelada, a ISO anterior continua no lugar.

No terminal: `sidera-iso pecas`, `ligar`, `desligar`, `mais`, `menos`, `conferir`, `gerar [--rapida]`, `lista`, `mudou`, `testar`, `apagar`. `sidera-iso ajuda` explica cada um.

**Compactação:** *Menor* é a de sempre; *Rápida* termina antes e gera um arquivo maior, boa para testar.

## Como é feito
- `receita/`: o que o Sidera acrescenta à receita oficial do Fedora 45 (KIWI, commit fixo em `ferramentas/iso.sh`). `sidera.xml` é a lista completa; `pecas.toml` diz quais podem ser desligadas (peça nova = um bloco ali).
- `pacotes/`: `sidera-release` e `sidera-logos` (identidade).
- `ferramentas/`: `montador.py` (a lógica), `janela.py` (a janela), a geração em contêiner, na sua conta, sem administrador, e os testes em máquina virtual (`vm.sh`).
- `testes/`: `testes.py` (o programa) e `simular.sh` (se a lista de pacotes resolve com tudo desligado), sem gerar ISO.
- `plymouth-sidera/`: a tela de boot Órbita e o instalador dela (`aplicar` ou `voltar`).
- `saida/`: o resultado (fora do git). `Sidera-45-Andromeda.iso` é a última; `geracao-N.iso` são as guardadas, cada uma com a lista de pacotes e as escolhas.

## Tela de boot Órbita

| Ao ligar | Ao atualizar | Ao desligar |
|---|---|---|
| ![Vésper com a estrela nas mãos](../docs/prints/2026-12-26-boot-ligar.webp) | ![Anel de estrelas com a porcentagem](../docs/prints/2026-12-26-boot-atualizar.webp) | ![Vésper de olhos fechados](../docs/prints/2026-12-26-boot-desligar.webp) |
