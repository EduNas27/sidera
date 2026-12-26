#!/usr/bin/env bash
# Do zero à ISO, na sua conta: pacotes de identidade + ISO. Uso: tudo.sh   (~25 min; log em saida/sidera-iso.log)
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"; cd "$raiz"; mkdir -p saida
SIDERA="${SIDERA:-$HOME/Projetos/sidera-dotfiles}"; REV="$(git rev-list --count HEAD)"
podman run --rm --network=none --cap-add=all --security-opt label=disable -e REV="$REV" -v sidera-iso-obra:/obra -v "$raiz:/projeto:ro" \
    -v "$SIDERA:/sidera:ro" -v "$HOME/.local/opt/sidera-pacotes:/rpms:ro" -v "$HOME/.local/opt/sidera-musica:/musica:ro" \
    localhost/sidera-iso-pacotes:45 /projeto/ferramentas/pacotes.sh > saida/pacotes.log 2>&1 || { tail -20 saida/pacotes.log; exit 1; }
ferramentas/conteiner.sh bash /projeto/ferramentas/iso.sh > saida/sidera-iso.log 2>&1 || {
    grep -n " x \|Error:" saida/sidera-iso.log | head -8 | cut -c1-300; grep -A25 "Failed to resolve" saida/sidera-iso.log | cut -c1-250; exit 1; }
tail -2 saida/sidera-iso.log
