#!/usr/bin/env bash
# Tela de boot do Sidera ("Órbita") neste PC.   sudo bash instalar-neste-pc.sh [aplicar|voltar]
# Guarda o initramfs atual antes. Não mexe no GRUB, no kernel, na criptografia nem na entrada de recuperação.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Rode com sudo." >&2; exit 1; }
aqui="$(cd "$(dirname "$0")" && pwd)"; tema=/usr/share/plymouth/themes/sidera; g=/var/lib/sidera-boot
k="$(uname -r)"; img="/boot/initramfs-$k.img"; novo="/boot/.initramfs-$k.sidera"
trap 'rm -f "$novo"' EXIT
gerar() {   # gera ao lado, confere e só então troca
    dracut --force "$novo" "$k"
    lsinitrd "$novo" > "$g/lista.txt"
    grep -q 'systemd-cryptsetup$' "$g/lista.txt" || { echo "O initramfs novo saiu sem a criptografia. Nada foi trocado." >&2; return 1; }
    [ -z "${1:-}" ] || grep -q "$1" "$g/lista.txt" || { echo "O initramfs novo saiu sem o tema. Nada foi trocado." >&2; return 1; }
    chmod 600 "$novo"; mv -f "$novo" "$img"; restorecon "$img" 2>/dev/null || true; sync
}
mkdir -p "$g"
case "${1:-aplicar}" in
aplicar)
    [ -f "$img" ] || { echo "Não achei $img" >&2; exit 1; }
    [ "$(df --output=avail -m /boot | tail -1)" -gt 300 ] || { echo "Pouco espaço em /boot." >&2; exit 1; }
    rpm -q plymouth-plugin-script >/dev/null || dnf install -y plymouth-plugin-script
    antes="$(plymouth-set-default-theme)"; [ "$antes" = sidera ] || echo "$antes" > "$g/tema-anterior"
    [ -f "$g/initramfs-$k.img" ] || cp -a "$img" "$g/initramfs-$k.img"
    install -d "$tema"; install -m644 "$aqui"/tema/* "$tema/"; restorecon -R "$tema" 2>/dev/null || true
    plymouth-set-default-theme sidera
    gerar 'themes/sidera/sidera.script$' || { plymouth-set-default-theme "$(cat "$g/tema-anterior")"; exit 1; }
    echo; echo "Pronto: a Vésper aparece no próximo boot. Cópia do anterior em $g"
    echo "Para desfazer: sudo bash $aqui/instalar-neste-pc.sh voltar" ;;
voltar)
    plymouth-set-default-theme "$(cat "$g/tema-anterior" 2>/dev/null || echo bgrt)"
    for m in /lib/modules/*/vmlinuz; do                    # todos os kernels: no rescue, "uname -r" pode ser outro
        k="$(basename "$(dirname "$m")")"; img="/boot/initramfs-$k.img"; novo="/boot/.initramfs-$k.sidera"
        [ -f "$img" ] || continue
        echo "Refazendo $k…"; gerar ""
    done
    echo "Tela de boot anterior de volta." ;;
*) echo "Uso: instalar-neste-pc.sh [aplicar|voltar]" >&2; exit 2 ;;
esac
