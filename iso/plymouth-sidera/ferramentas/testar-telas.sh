#!/usr/bin/env bash
# Dentro do contêiner de vm-teste.sh, com o projeto em /p: trocas entre as telas com o instalador e o dracut de verdade.
set -uo pipefail
k=$(ls /lib/modules | head -1); I=/p/iso/plymouth-sidera/instalar-neste-pc.sh; r=0; mkdir -p /etc/dracut.conf.d
printf 'hostonly=no\nadd_dracutmodules+=" plymouth crypt "\nomit_dracutmodules+=" network network-manager iscsi nfs multipath lvm mdraid dmsquash-live livenet fcoe nbd cifs pcsc tpm2-tss bluetooth "\ncompress="zstd -1 -T0"\n' > /etc/dracut.conf.d/p.conf
echo 'root=x rd.luks.uuid=y rhgb' > /tmp/c; export SIDERA_CMDLINE=/tmp/c; echo original > "/boot/initramfs-$k.img"
ok() { if eval "$2"; then echo "ok    $1"; else echo "FALHA $1"; r=1; fi; }
tem() { lsinitrd "/boot/initramfs-$k.img" > /tmp/l; grep -q "themes/$1/sidera.script$" /tmp/l && grep -q 'systemd-cryptsetup$' /tmp/l && [ "$(plymouth-set-default-theme)" = "$1" ]; }
antes=$(plymouth-set-default-theme)
ok "aplica a do Nanquim" 'bash $I aplicar sidera-nanquim-cor >/tmp/o 2>&1 && tem sidera-nanquim-cor' || tail -3 /tmp/o
s=$(sha256sum < "/boot/initramfs-$k.img")
ok "sem dizer qual, a do Nanquim fica e nada é refeito" 'bash $I aplicar 2>&1 | grep -q "já está aplicada" && [ "$s" = "$(sha256sum < "/boot/initramfs-$k.img")" ]'
ok "mudar Mascote não tira a do Nanquim" 'python3 -I /p/sistema/sidera-mascote-root boot=0 >/tmp/o 2>&1 && [ "$s" = "$(sha256sum < "/boot/initramfs-$k.img")" ] && grep -q ^BOOT=0 /etc/sidera/mascote.conf' || tail -3 /tmp/o
ok "nome errado é recusado" '! bash $I aplicar ../x >/dev/null 2>&1 && [ "$(plymouth-set-default-theme)" = sidera-nanquim-cor ]'
mv /usr/bin/dracut /usr/bin/dracut.ok; printf '#!/bin/sh\nexit 1\n' > /usr/bin/dracut; chmod 755 /usr/bin/dracut
ok "dracut falhou: a tela e o boot de antes ficam" '! bash $I aplicar sidera-nanquim-pb >/dev/null 2>&1 && [ "$s" = "$(sha256sum < "/boot/initramfs-$k.img")" ] && [ "$(plymouth-set-default-theme)" = sidera-nanquim-cor ]'
mv -f /usr/bin/dracut.ok /usr/bin/dracut
ok "a cópia guardada é a original" '[ "$(cat "/var/lib/sidera-boot/initramfs-$k.img")" = original ]'
ok "volta à do sistema" 'bash $I voltar >/tmp/o 2>&1 && [ "$(plymouth-set-default-theme)" = "$antes" ] && ! tem sidera-nanquim-cor' || tail -3 /tmp/o
exit $r
