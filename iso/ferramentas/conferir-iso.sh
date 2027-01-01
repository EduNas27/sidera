#!/usr/bin/env bash
# DENTRO do contêiner das ferramentas: confere uma ISO pronta sem ligá-la. Uso: conferir-iso.sh ISO   Linha "RUIM: …" = problema.
set -uo pipefail
iso=$1; ruim() { echo "RUIM: $*"; exit 1; }
b=$(xorriso -indev "$iso" -report_el_torito plain 2>/dev/null)
grep -q "BIOS" <<< "$b" && grep -q "UEFI" <<< "$b" || ruim "a ISO não inicia nos dois tipos de PC (BIOS e UEFI)"
lba=$(xorriso -indev "$iso" -find /LiveOS/squashfs.img -exec report_lba 2>/dev/null | awk -F, '/File data lba/ {gsub(/ /, "", $2); print $2; exit}')
[ -n "$lba" ] || ruim "não achei a imagem do sistema na ISO"
o=$((lba * 2048)); fsck.erofs --offset=$o --extract "$iso" > /tmp/f 2>&1 || { tail -3 /tmp/f; ruim "a imagem do sistema está estragada"; }
for a in /usr/bin/noctalia /usr/bin/umbriel /usr/bin/sidera /usr/libexec/sidera/sidera-instalar /usr/share/plymouth/themes/sidera/sidera.script /etc/greetd/config.toml /usr/share/anaconda/post-scripts/91-sidera-escolhas.ks; do
    dump.erofs --offset=$o --path="$a" "$iso" > /dev/null 2>&1 || ruim "falta $a na ISO"
done
echo "ok"
