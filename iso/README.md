# Sidera ISO

Gera a ISO do **Sidera 45 Andrômeda** e o disco de teste para o virt-manager. Projeto separado do Sidera, só neste PC: **nada aqui foi publicado**.

## Como é feito
- `receita/`: o que o Sidera acrescenta à receita oficial do Fedora 45 (KIWI, commit fixo em `ferramentas/iso.sh`).
- `pacotes/`: `sidera-release` e `sidera-logos` (identidade) e `sidera-musica`.
- `ferramentas/`: geração em contêiner, na sua conta, sem administrador; e testes em máquina virtual (`vm.sh`).
- `saida/`: o resultado (fora do git).
