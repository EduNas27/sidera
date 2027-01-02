#!/usr/bin/env bash
# Prova a tela de boot numa máquina virtual com disco criptografado: senha errada, senha certa, atualização e desligar. Não mexe neste PC.
#   vm-teste.sh <pasta> [tema…]     uns 90 s; as fotos ficam em <pasta>/<tema>/fotos. Sem /dev/kvm, emula.
set -uo pipefail
aqui="$(cd "$(dirname "$0")/.." && pwd)"; mkdir -p "$1"; saida="$(cd "$1" && pwd)"; shift; [ $# -gt 0 ] || set -- sidera-nanquim-pb sidera-nanquim-cor
I="${IMAGEM:-localhost/sidera-plymouth-vm:45}"
podman image exists "$I" || printf '%s\n' 'FROM registry.fedoraproject.org/fedora:45' \
    'RUN dnf -qy install kernel-core kernel-modules-core dracut cryptsetup e2fsprogs plymouth plymouth-scripts plymouth-plugin-script plymouth-plugin-label fontconfig adwaita-mono-fonts zstd && dnf clean all' | podman build -q -t "$I" - >/dev/null || exit 1
um() {
    local d="$saida/$1"; mkdir -p "$d"
    podman run --rm --network=none --security-opt label=disable -v "$aqui:/p:ro" -v "$d:/s" "$I" bash /p/ferramentas/vm-preparar.sh "$1" provaboot > "$d/preparar.log" 2>&1 \
        || { echo "FALHA preparar"; tail -5 "$d/preparar.log"; return 1; }
    timeout 200 python3 -u "$aqui/ferramentas/vm-teste.py" "$d" provaboot 110
}
for t in "$@"; do um "$t" > "$saida/$t.log" 2>&1 & done; wait
r=0; for t in "$@"; do echo "== $t"; cat "$saida/$t.log"; grep -q '^0 falhas' "$saida/$t.log" || r=1; done; exit $r
