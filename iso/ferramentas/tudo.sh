#!/usr/bin/env bash
# Repositório local + ISO, a partir de saida/pedido (~20 min). Quem prepara o pedido e chama isto é o programa: ./sidera-iso
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"; cd "$raiz"
[ -n "${SIDERA_CONTINUA:-}" ] && [ -f saida/pedido/sidera.xml ] || { echo "use ./sidera-iso gerar: ele prepara os pacotes antes" >&2; exit 2; }
REV="$(git rev-list --count HEAD)"
podman run --rm --name "${SIDERA_NOME:-sidera-iso-obra}" --network=none --cap-add=all --security-opt label=disable -e REV="$REV" -v sidera-iso-obra:/obra -v "$raiz:/projeto:ro" \
    -v "$SIDERA:/sidera:ro" -v "$raiz/saida/pedido:/pedido:ro" "localhost/sidera-iso-pacotes:${SIDERA_FEDORA:-45}" /projeto/ferramentas/pacotes.sh
exec ferramentas/conteiner.sh bash /projeto/ferramentas/iso.sh
