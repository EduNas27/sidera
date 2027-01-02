#!/usr/bin/env bash
# Dentro do contêiner (ver vm-teste.sh): aplica a tela com o instalador de verdade e monta um disco pequeno com senha.
#   vm-preparar.sh <tema> <senha>     deixa em /s: vmlinuz, initrd.img, disco.img, uuid
set -euo pipefail; rm -f /s/{vmlinuz,initrd.img,disco.img,uuid}
k=$(ls /lib/modules | head -1); mkdir -p /etc/dracut.conf.d /tmp/r
printf 'hostonly=no\nhostonly_cmdline=no\nadd_dracutmodules+=" plymouth crypt "\nomit_dracutmodules+=" network network-manager iscsi nfs multipath lvm mdraid dmsquash-live livenet fcoe nbd cifs pcsc tpm2-tss bluetooth resume "\ncompress="zstd -3 -T0"\n' > /etc/dracut.conf.d/prova.conf
echo 'root=x rd.luks.uuid=y rhgb quiet' > /tmp/cmdline; echo original > "/boot/initramfs-$k.img"
SIDERA_CMDLINE=/tmp/cmdline bash /p/instalar-neste-pc.sh aplicar "$1" 2>&1 | grep -v '^dracut' | tail -3
cp "/boot/initramfs-$k.img" /s/initrd.img; cp "/lib/modules/$k/vmlinuz" /s/vmlinuz
# uma raiz mínima: prova que o disco abriu, mostra a atualização e desliga
R=/tmp/r; mkdir -p $R/{proc,sys,dev,run,tmp,etc,usr/bin,usr/lib64,usr/lib,usr/sbin}; for l in bin sbin lib lib64; do ln -s usr/$l $R/$l; done
cp /etc/os-release $R/etc/
for b in bash sleep mount cat plymouth; do cp "$(command -v $b)" $R/usr/bin/; ldd "$(command -v $b)" | grep -o '/[^ ]*' | while read -r f; do cp -Ln "$f" $R/usr/lib64/; done; done
# como num sistema de verdade: o Plymouth relê o tema, o componente de texto e a fonte quando o modo muda
mkdir -p $R/usr/share/plymouth/themes $R/etc/plymouth; cp -r "/usr/share/plymouth/themes/$1" $R/usr/share/plymouth/themes/; cp /etc/plymouth/plymouthd.conf $R/etc/plymouth/
cp -r /usr/lib64/plymouth $R/usr/lib64/; cp -r /usr/share/plymouth/. $R/usr/share/plymouth/; cp -rL /etc/fonts $R/etc/
for f in "$(fc-match -f %{file})" "$(fc-match -f %{file} monospace)"; do mkdir -p "$R$(dirname "$f")"; cp -L "$f" "$R$f"; done
find /usr/lib64/plymouth -name '*.so' | xargs ldd | sed -n 's/.*=> \(\/[^ ]*\) (.*/\1/p' | sort -u | while read -r f; do cp -Ln "$f" $R/usr/lib64/; done
cat > $R/usr/sbin/init <<'I'
#!/usr/bin/bash
mount -t proc proc /proc 2>/dev/null; mount -t sysfs sys /sys 2>/dev/null; mount -t devtmpfs dev /dev 2>/dev/null
echo "PROVA raiz aberta: $(cat /proc/mounts | while read -r d m r; do [ "$m" = / ] && echo "$d"; done)" > /dev/ttyS0
plymouth --ping && echo "PROVA plymouth vivo" > /dev/ttyS0; sleep 5
plymouth change-mode --updates; for p in 10 35 60 85 100; do plymouth system-update --progress=$p; echo "PROVA atualizar $p" > /dev/ttyS0; sleep 4; done
plymouth change-mode --shutdown; echo "PROVA desligar" > /dev/ttyS0; sleep 8
plymouth --ping && echo "PROVA ainda vivo" > /dev/ttyS0
plymouth quit; echo "PROVA fim" > /dev/ttyS0; echo 1 > /proc/sys/kernel/sysrq; echo o > /proc/sysrq-trigger; sleep 60
I
chmod 755 $R/usr/sbin/init; ln -s ../sbin/init $R/usr/lib/init
truncate -s 128M /s/disco.img; mkfs.ext4 -q -d $R /s/disco.img 96M
printf %s "$2" > /tmp/senha
cryptsetup reencrypt --encrypt --type luks2 --pbkdf pbkdf2 --pbkdf-force-iterations 20000 --reduce-device-size 32M --batch-mode --key-file /tmp/senha /s/disco.img
cryptsetup luksUUID /s/disco.img > /s/uuid; cryptsetup luksDump /s/disco.img | grep -E 'Version|cipher' | head -3
