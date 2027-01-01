#!/usr/bin/env bash
# Tela de boot do Sidera ("Órbita"), só para o Fedora.   sudo bash instalar-neste-pc.sh [aplicar|voltar]
# Muda só o kernel que vai ligar no próximo boot e guarda o initramfs dele antes; os kernels antigos e a entrada de
# recuperação ficam como estão. Não mexe no GRUB, no kernel nem na criptografia. Já aplicada: não faz nada.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Rode com sudo." >&2; exit 1; }
aqui="$(cd "$(dirname "$0")" && pwd)"; tema=/usr/share/plymouth/themes/sidera; origem="$aqui/tema"; g=/var/lib/sidera-boot
[ -d "$origem" ] || origem="$tema"                       # por RPM (sidera-boot) o tema já está no lugar
cmdline="${SIDERA_CMDLINE:-/proc/cmdline}"              # outro arquivo só nos testes
tmp=""; trap 'rm -f "$tmp"' EXIT
do_kernel() { k="$1"; img="/boot/initramfs-$k.img"; tmp="/boot/.initramfs-$k.sidera"; }
kernel_do_boot() {   # o padrão do GRUB (depois de um dnf upgrade não é o que está em uso); sem ele, o mais novo
    local v; v="$(grubby --default-kernel 2>/dev/null || true)"; v="${v##*/vmlinuz-}"
    if [ -n "$v" ] && [ -f "/boot/initramfs-$v.img" ]; then echo "$v"; return; fi
    for v in $(ls /lib/modules | sort -rV); do [ ! -f "/boot/initramfs-$v.img" ] || { echo "$v"; return; }; done
}
tem_cripto() { grep -q 'systemd-cryptsetup$' "$1"; }
gerar() {   # gera ao lado, confere e só então troca   gerar <o que precisa existir dentro, ou vazio>
    local cripto=false
    lsinitrd "$img" > "$g/lista-antes.txt" 2>/dev/null || true
    if grep -q 'rd\.luks' "$cmdline" || tem_cripto "$g/lista-antes.txt"; then cripto=true; fi
    dracut --force "$tmp" "$k" || { echo "O dracut falhou. Nada foi trocado." >&2; return 1; }
    lsinitrd "$tmp" > "$g/lista.txt" || { echo "O initramfs novo não abre. Nada foi trocado." >&2; return 1; }
    if $cripto && ! tem_cripto "$g/lista.txt"; then echo "O initramfs novo saiu sem a criptografia. Nada foi trocado." >&2; return 1; fi
    [ -z "$1" ] || grep -q "$1" "$g/lista.txt" || { echo "O initramfs novo saiu sem o tema. Nada foi trocado." >&2; return 1; }
    chmod 600 "$tmp" && mv -f "$tmp" "$img" || return 1
    restorecon "$img" 2>/dev/null || true; sync
}
command -v dracut >/dev/null && command -v plymouth-set-default-theme >/dev/null || { echo "Este sistema não usa o Plymouth com o dracut: a tela de boot fica como está." >&2; exit 1; }
mkdir -p "$g"; chmod 700 "$g"
case "${1:-aplicar}" in
aplicar)
    do_kernel "$(kernel_do_boot)"
    [ -n "$k" ] && [ -f "$img" ] || { echo "Não achei o initramfs em /boot: a tela de boot fica como está." >&2; exit 1; }
    antes="$(plymouth-set-default-theme)"
    if [ "$antes" = sidera ] && diff -rq "$origem" "$tema" >/dev/null 2>&1 && lsinitrd "$img" 2>/dev/null | grep 'themes/sidera/sidera.script$' >/dev/null; then
        echo "A tela de boot do Sidera já está aplicada."; exit 0
    fi
    [ "$(df --output=avail -m /boot | tail -1)" -gt 300 ] || { echo "Pouco espaço em /boot (preciso de 300 MB livres)." >&2; exit 1; }
    rpm -q plymouth-plugin-script >/dev/null || dnf install -y plymouth-plugin-script
    [ "$antes" = sidera ] || echo "$antes" > "$g/tema-anterior"
    [ -f "$g/initramfs-$k.img" ] || cp -a "$img" "$g/initramfs-$k.img"
    [ "$origem" = "$tema" ] || { install -d "$tema"; install -m644 "$origem"/* "$tema/"; }
    restorecon -R "$tema" 2>/dev/null || true
    plymouth-set-default-theme sidera
    gerar 'themes/sidera/sidera.script$' || { plymouth-set-default-theme "$antes"; exit 1; }
    echo; echo "Pronto: a Vésper aparece no próximo boot (kernel $k). Cópia do anterior em $g"
    grep -qw rhgb "$cmdline" || echo "Aviso: o boot deste PC está sem a opção rhgb, então a tela pode não aparecer."
    echo "Para desfazer: sudo bash $(readlink -f "$0") voltar" ;;
voltar)
    t="$(cat "$g/tema-anterior" 2>/dev/null || true)"; [ -n "$t" ] && [ -d "/usr/share/plymouth/themes/$t" ] || t=bgrt
    plymouth-set-default-theme "$t"
    for m in /lib/modules/*/vmlinuz; do                    # todos os kernels: no rescue, "uname -r" pode ser outro
        do_kernel "$(basename "$(dirname "$m")")"
        [ -f "$img" ] || continue
        echo "Refazendo $k…"; gerar ""
    done
    echo "Tela de boot anterior de volta." ;;
*) echo "Uso: instalar-neste-pc.sh [aplicar|voltar]" >&2; exit 2 ;;
esac
