#!/usr/bin/env bash
# Dentro do contêiner: roda instalar-neste-pc.sh numa camada descartável.
#   testar-instalador.sh com     disco com criptografia: aplica, repete (não faz nada) e volta
#   testar-instalador.sh sem     disco sem criptografia: também aplica
#   testar-instalador.sh recusa  precisa de criptografia e o initramfs novo sai sem ela: tem de recusar e não trocar
# O "uname -r" responde um kernel antigo, como logo depois de um dnf upgrade.
set -uo pipefail
R=/obra/sidera-iso/build/image-root; W=/obra/ply-inst-$1; rm -rf "$W"; mkdir -p "$W"/{cima,obra,junto}
mount -t overlay overlay -o "lowerdir=$R,upperdir=$W/cima,workdir=$W/obra" "$W/junto"; J="$W/junto"; k=$(ls "$J/lib/modules")
for d in dev proc sys; do mount --rbind /$d "$J/$d"; done; mount -t tmpfs tmpfs "$J/var/tmp"
r() { chroot "$J" env PATH=/usr/local/bin:/usr/bin:/usr/sbin SIDERA_CMDLINE=/root/cmdline "$@"; }
r rpm -q plymouth-plugin-script >/dev/null || rpm --root "$J" -i --nodeps --nosignature /saida/plymouth-script.rpm
r plymouth-set-default-theme bgrt; rm -rf "$J/usr/share/plymouth/themes/sidera"
printf '#!/bin/bash\n[ "$1" = -r ] && echo 1.0.0-antigo || /usr/bin/uname "$@"\n' > "$J/usr/local/bin/uname"; chmod +x "$J/usr/local/bin/uname"
cp -r /projeto/plymouth-sidera "$J/root/ply"; echo original > "$J/boot/initramfs-$k.img"
[ "$1" = sem ] && echo "root=x rhgb quiet" > "$J/root/cmdline" || echo "root=x rd.luks.uuid=y rhgb quiet" > "$J/root/cmdline"
echo 'hostonly="yes"
hostonly_cmdline="no"' > "$J/etc/dracut.conf.d/t.conf"
[ "$1" = com ] && echo 'add_dracutmodules+=" crypt plymouth "' >> "$J/etc/dracut.conf.d/t.conf" || echo 'add_dracutmodules+=" plymouth "
omit_dracutmodules+=" crypt systemd-cryptsetup "' >> "$J/etc/dracut.conf.d/t.conf"
e() { echo "[$1] $2: tema=$(r plymouth-set-default-theme) boot=$(stat -c %s "$J/boot/initramfs-$k.img") copia=$(head -c 8 "$J/var/lib/sidera-boot/initramfs-$k.img" 2>/dev/null) sobras=$(ls -A "$J/boot" | grep -c '^\.initramfs')"; }
i() { r bash /root/ply/instalar-neste-pc.sh "$@" 2>&1 | grep -vE '^dracut' | tail -4; echo "saída ${PIPESTATUS[0]}"; }
e "$1" antes; i; e "$1" aplicar
[ "$1" = com ] && { i; e "$1" repetir; i voltar; e "$1" voltar; }
umount -R "$J" 2>/dev/null || umount -l "$J"; rm -rf "$W"
