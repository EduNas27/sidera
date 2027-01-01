#!/usr/bin/env bash
# Gera o RPM do Constelação num contêiner, sem instalar nem publicar nada. Só entra o que está no git (índice).
# Uso: gerar-rpm.sh [pasta de saída]   (padrão: ~/.local/opt/sidera-pacotes)
set -euo pipefail
exec "$(dirname "$(readlink -f "$0")")/../../ferramentas/pacotes/gerar.sh" "${1:-$HOME/.local/opt/sidera-pacotes}" constelacao
