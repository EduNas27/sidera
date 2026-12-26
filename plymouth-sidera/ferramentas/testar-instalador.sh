#!/usr/bin/env bash
# Dentro do contêiner: roda instalar-neste-pc.sh numa camada descartável.  testar-instalador.sh <com|sem>  (com ou sem criptografia no initramfs)
set -uo pipefail
R=/obra/sidera-iso/build/image-root; W=/obra/ply-inst-$1; rm -rf "$W"; mkdir -p "$W"/{cima,obra,junto}
mount -t overlay overlay -o "lowerdir=$R,upperdir=$W/cima,workdir=$W/obra" "$W/junto"; J="$W/junto"; k=$(ls "$J/lib/modules")
for d in dev proc sys; do mount --rbind /$d "$J/$d"; done; mount -t tmpfs tmpfs "$J/var/tmp"
rpm --root "$J" -i --nodeps --nosignature /saida/plymouth-script.rpm
printf '#!/bin/bash\n[ "$1" = -r ] && echo %s || /usr/bin/uname "$@"\n' "$k" > "$J/usr/local/bin/uname"; chmod +x "$J/usr/local/bin/uname"
cp -r /projeto/plymouth-sidera "$J/root/ply"; echo original > "$J/boot/initramfs-$k.img"
echo 'hostonly="yes"
hostonly_cmdline="no"' > "$J/etc/dracut.conf.d/t.conf"
[ "$1" = com ] && echo 'add_dracutmodules+=" crypt plymouth "' >> "$J/etc/dracut.conf.d/t.conf" || echo 'omit_dracutmodules+=" crypt "' >> "$J/etc/dracut.conf.d/t.conf"
r() { chroot "$J" env PATH=/usr/local/bin:/usr/bin:/usr/sbin "$@"; }
e() { echo "[$1] $2: tema=$(r plymouth-set-default-theme) boot=$(stat -c %s "$J/boot/initramfs-$k.img") copia=$(cat "$J/var/lib/sidera-boot/initramfs-$k.img" 2>/dev/null | head -c 8) sobras=$(ls -A "$J/boot" | grep -c '^\.initramfs')"; }
e "$1" antes; r bash /root/ply/instalar-neste-pc.sh 2>&1 | grep -vE '^dracut' | tail -4; echo "saída ${PIPESTATUS[0]}"; e "$1" aplicar
[ "$1" = com ] && { r bash /root/ply/instalar-neste-pc.sh voltar 2>&1 | grep -vE '^dracut' | tail -3; e "$1" voltar; }
umount -R "$J" 2>/dev/null || umount -l "$J"; rm -rf "$W"
