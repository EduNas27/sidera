# Testar a ISO do Sidera em outro PC

Nada aqui mexe no sistema do PC: tudo fica dentro da máquina virtual (VM).

## Antes
- Copie a pasta inteira para o outro PC e confira: `sha256sum -c *.sha256` tem de dizer `SUCESSO` (ou `OK`).
- Ligue a virtualização na BIOS (Intel VT-x, ou AMD-V/SVM). Sem ela funciona, mas a instalação leva horas.
- Espaço livre: 25 GB. Memória do PC: 8 GB ou mais.

## Linux: pronto para usar
Precisa do virt-manager. No Fedora: `sudo dnf install virt-manager virt-install`. Depois, na pasta copiada:

| Comando | O que testa |
|---|---|
| `bash sidera-vm.sh live` | Só experimentar, sem disco |
| `bash sidera-vm.sh uefi` | Instalar num PC comum (comece por este) |
| `bash sidera-vm.sh seguro` | Instalar com Secure Boot ligado |
| `bash sidera-vm.sh bios` | Instalar num PC antigo, sem UEFI |
| `bash sidera-vm.sh apagar` | Apaga as VMs deste script e os discos delas; a ISO fica |

A VM abre em uma janela e fica guardada no virt-manager, em **Sessão do usuário QEMU/KVM**. Para mudar: `MEM=8192 CPUS=6 DISCO=60 bash sidera-vm.sh uefi`.

## Windows, VirtualBox ou outro programa: configure assim

| Opção | Valor |
|---|---|
| Sistema | Linux, Fedora 64 bits |
| Memória | 4096 MB ou mais |
| Processadores | 4 |
| Disco | 40 GB, novo e vazio |
| Firmware | UEFI (EFI). Para Secure Boot, ligue a opção do programa |
| Vídeo | 128 MB e aceleração 3D ligada, se houver (no VirtualBox: VMSVGA) |
| Rede | NAT |
| CD/DVD | O arquivo `.iso` |
| VirtualBox | Desmarque ou pule a instalação automática ("unattended") |

Se a tela ficar preta ou com defeito, desligue a aceleração 3D.

## O que conferir
**No modo de teste:** aparece a Vésper ao ligar, o desktop abre sozinho, o app Sidera abre com Super+I, a internet funciona.

**Instalando:** use o primeiro botão da barra, à direita. Escolha o disco da VM, crie uma conta e termine. Desligue a VM e ligue de novo.

**No sistema instalado:**
1. Liga sem a ISO e a tela de login aceita a senha.
2. O desktop já vem pronto, e não aparece pedido de senha do cofre.
3. Firefox, Arquivos, Terminal, Sidera Música e a loja (Bazaar) abrem.
4. App → Sobre e diagnóstico → licenças e privacidade abrem.
5. No terminal, `sudo dnf upgrade` funciona.
6. Depois de reiniciar, tudo continua como estava.

Som, Wi-Fi, digital, bateria e vídeo de verdade a VM não mostra: para isso, grave um pendrive e teste no modo live.

## Se der errado
Anote em que passo parou e tire uma foto. No sistema aberto, este comando guarda o registro: `journalctl -b > registro.txt`.
