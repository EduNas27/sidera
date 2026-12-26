#!/usr/bin/env bash
# Dentro do contêiner: initramfs de teste com o tema, sobre uma camada descartável da imagem da ISO.
set -euo pipefail
R=/obra/sidera-iso/build/image-root; W=/obra/ply-teste; rm -rf "$W"; mkdir -p "$W"/{cima,obra,junto}
mount -t overlay overlay -o "lowerdir=$R,upperdir=$W/cima,workdir=$W/obra" "$W/junto"; J="$W/junto"
for d in dev proc sys; do mount --rbind /$d "$J/$d"; done; mount -t tmpfs tmpfs "$J/var/tmp"
chroot "$J" rpm -q plymouth-plugin-script >/dev/null || rpm --root "$J" -i --nodeps --nosignature /saida/plymouth-script.rpm
mkdir -p "$J/usr/share/plymouth/themes/sidera"; cp /projeto/plymouth-sidera/tema/* "$J/usr/share/plymouth/themes/sidera/"
chroot "$J" plymouth-set-default-theme sidera; k=$(ls "$J/lib/modules")
chroot "$J" dracut -q --force --no-hostonly --no-hostonly-cmdline -a "crypt plymouth" -o "network network-manager iscsi nfs multipath lvm mdraid dmsquash-live livenet fcoe nbd cifs pcsc tpm2-tss bluetooth resume" --compress "zstd -3 -T0" /var/tmp/i.img "$k"
cp "$J/var/tmp/i.img" /saida/ply-initrd.img; cp "$J/lib/modules/$k/vmlinuz" /saida/ply-vmlinuz
chroot "$J" lsinitrd /var/tmp/i.img | grep -E "plymouth|ttf|otf" | awk '{print $5,$NF}'
umount -R "$J" 2>/dev/null || umount -l "$J"; rm -rf "$W"
