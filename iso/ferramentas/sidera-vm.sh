#!/usr/bin/env bash
# Máquinas virtuais prontas para testar a ISO do Sidera em qualquer Linux com virt-manager, sem administrador.
# Uso: sidera-vm.sh live|uefi|seguro|bios [arquivo.iso]  ·  sidera-vm.sh apagar     (MEM=4096 CPUS=4 DISCO=40)
set -euo pipefail
cd "$(dirname "$0")"; modo="${1:-}"; L="qemu:///session"; nome="sidera-teste-$modo"
case "$modo" in
live|uefi) boot=uefi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=no ;;
seguro) boot=uefi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=yes,firmware.feature1.name=enrolled-keys,firmware.feature1.enabled=yes ;;
bios) boot="" ;;
apagar)
    for m in live uefi seguro bios; do
        virsh -c $L dominfo "sidera-teste-$m" >/dev/null 2>&1 || continue
        virsh -c $L destroy "sidera-teste-$m" >/dev/null 2>&1 || true
        # --storage vda: só o disco da VM, nunca a ISO
        d=(); [ "$m" = live ] || d=(--storage vda); n=(); [ "$m" = bios ] || n=(--nvram)
        virsh -c $L undefine "sidera-teste-$m" "${n[@]}" "${d[@]}" >/dev/null && echo "apagada: sidera-teste-$m"
    done; exit ;;
*) sed -n '2,3s/^# //p' "$0"; exit 2 ;;
esac
command -v virt-install >/dev/null && command -v virsh >/dev/null || { echo "Falta o virt-install. No Fedora: sudo dnf install virt-manager virt-install" >&2; exit 1; }
iso="${2:-$(find . -maxdepth 1 -name '*.iso' | sort -V | tail -1)}"; [ -f "$iso" ] || { echo "Não achei a ISO nesta pasta" >&2; exit 1; }
iso="$(realpath "$iso")"
if ! virsh -c $L dominfo "$nome" >/dev/null 2>&1; then
    a=(--connect "$L" --name "$nome" --memory "${MEM:-4096}" --vcpus "${CPUS:-4}" --machine q35 --osinfo detect=on,require=off --import
        --network user,model=virtio --graphics spice --video virtio --input tablet,bus=usb --rng /dev/urandom --sound default --noautoconsole)
    if [ -w /dev/kvm ]; then a+=(--virt-type kvm --cpu host-passthrough); else a+=(--virt-type qemu); echo "Virtualização desligada na BIOS: vai funcionar, mas muito devagar."; fi
    # o disco vem antes: vazio, o PC segue para a ISO; instalado, liga sozinho
    if [ "$modo" = live ]; then a+=(--disk "path=$iso,device=cdrom,bus=sata,readonly=on,boot.order=1")
    else a+=(--disk "size=${DISCO:-40},format=qcow2,bus=virtio,target.dev=vda,boot.order=1" --disk "path=$iso,device=cdrom,bus=sata,readonly=on,boot.order=2"); fi
    [ "$modo" = bios ] || a+=(--boot "$boot")
    virt-install "${a[@]}"
else
    virsh -c $L start "$nome" 2>/dev/null || true
fi
echo "Ligada: $nome"
if command -v virt-manager >/dev/null; then virt-manager --connect $L --show-domain-console "$nome"
elif command -v virt-viewer >/dev/null; then virt-viewer -c $L "$nome" & fi
