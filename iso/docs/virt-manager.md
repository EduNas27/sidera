# Testar o Sidera 45 Andrômeda no virt-manager

Precisa de um PC com a virtualização ligada na BIOS (Intel VT-x ou AMD SVM). Sem ela funciona, mas muito devagar.

## Conferir os arquivos (opcional)

Na pasta dos arquivos: `sha256sum -c *.sha256` → tem de aparecer `SUCESSO` (ou `OK`).

## Do jeito rápido: o disco pronto (qcow2)

1. Copie `Sidera-45-Andromeda-teste.qcow2` para `/var/lib/libvirt/images/` (pede a senha de administrador).
   Trabalhe na cópia: a máquina grava dentro do arquivo.
2. virt-manager → **Nova máquina virtual** → **Importar imagem de disco existente** → escolha o arquivo.
3. Sistema operacional: digite `Fedora` e escolha a versão mais nova da lista (ou "Generic Linux").
4. Memória: 4096 MB ou mais. CPUs: 4.
5. Marque **Personalizar configuração antes de instalar** → **Concluir**.
6. Em **Visão geral → Firmware**, escolha **BIOS**. Este disco foi instalado sem UEFI e só inicia assim.
7. Em **Vídeo**, use **Virtio**. Se o PC deixar, marque **Aceleração 3D** e, em **Tela Spice**, marque **OpenGL** e
   "Escutar: Nenhum". Sem isso o desktop abre desenhado pelo processador: funciona, mais pesado.
8. **Iniciar a instalação** (só liga a máquina). Usuário `teste`, senha `teste`.

A senha é pública: use este disco só para experimentar, nunca como sistema de verdade.

## Do jeito completo: a ISO

1. **Nova máquina virtual** → **Mídia de instalação local** → escolha `Sidera-45-Andromeda.iso`.
2. Memória 4096 MB, 4 CPUs, disco de 40 GB. Pode ser BIOS ou UEFI.
3. A live entra sozinha no desktop. O primeiro botão da barra, à direita, instala.
