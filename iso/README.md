# Sidera ISO

<p align="center"><img src="../imagens/Wallpapers/Vesper/azul-16-estrela-nas-maos.jpg" width="100%" alt="Vésper com a estrela do Sidera nas mãos"></p>

Gera a ISO do **Sidera 45 Andrômeda** e o disco de teste para o virt-manager. A receita fica no repositório do Sidera, na pasta `iso/`; **a ISO pronta não foi publicada**.

## Como é feito
- `receita/`: o que o Sidera acrescenta à receita oficial do Fedora 45 (KIWI, commit fixo em `ferramentas/iso.sh`).
- `pacotes/`: `sidera-release` e `sidera-logos` (identidade) e `sidera-musica`.
- `ferramentas/`: geração em contêiner, na sua conta, sem administrador; e testes em máquina virtual (`vm.sh`).
- `plymouth-sidera/`: a tela de boot Órbita e o instalador dela (`aplicar` ou `voltar`).
- `saida/`: o resultado (fora do git).

## Tela de boot Órbita

| Ao ligar | Ao atualizar | Ao desligar |
|---|---|---|
| ![Vésper com a estrela nas mãos](../docs/prints/2026-12-26-boot-ligar.webp) | ![Anel de estrelas com a porcentagem](../docs/prints/2026-12-26-boot-atualizar.webp) | ![Vésper de olhos fechados](../docs/prints/2026-12-26-boot-desligar.webp) |
