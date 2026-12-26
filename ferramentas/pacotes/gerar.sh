#!/usr/bin/env bash
# Gera os RPMs do Sidera num contêiner, sem instalar nem publicar nada.
# Uso: gerar.sh [pasta de saída]   (padrão: ~/.local/opt/sidera-pacotes)
# Só entra o que está no git (índice atual): arquivos soltos na pasta ficam de fora.
# A arte em camadas vem do repositório da Vésper, ao lado deste (VESPER=pasta para outro lugar); sem ele, o pacote dela não é gerado.
set -euo pipefail
VERSAO=1.0.8
IMAGEM=localhost/sidera-montagem:45                      # Fedora 45 + rpm-build, criada uma vez neste PC
aqui="$(cd "$(dirname "$0")" && pwd)"; repo="$(cd "$aqui/../.." && pwd)"
saida="${1:-$HOME/.local/opt/sidera-pacotes}"; mkdir -p "$saida"; saida="$(cd "$saida" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/fonte" "$tmp/rpm"
podman image exists "$IMAGEM" || printf '%s\n' 'FROM registry.fedoraproject.org/fedora:45' \
    'RUN dnf -qy install rpm-build desktop-file-utils systemd-rpm-macros && dnf clean all' | podman build -q -t "$IMAGEM" -
git -C "$repo" checkout-index -a --prefix="$tmp/fonte/sidera/"
especs="sidera"
vesper="${VESPER:-$repo/../sidera-vesper}"
if git -C "$vesper" rev-parse >/dev/null 2>&1; then
    git -C "$vesper" ls-files -z assets/camadas assets/personagem/chibi | git -C "$vesper" checkout-index -z --stdin --prefix="$tmp/fonte/vesper/"
    python3 "$aqui/arte_vesper.py" "$tmp/fonte/vesper/assets" "$tmp/fonte/arte"
    especs="$especs sidera-arte-vesper"
else
    echo "sem o repositório da Vésper: sidera-arte-vesper fica de fora" >&2
fi
podman run --rm --network=none --security-opt label=disable -v "$tmp:/t" "$IMAGEM" bash -c "
    set -e; for s in $especs; do rpmbuild -bb --define '_rpmdir /t/rpm' --define 'fonte /t/fonte' --define 'versao $VERSAO' \
        --define 'ff /usr/lib64/firefox' /t/fonte/sidera/ferramentas/pacotes/\$s.spec; done" > "$tmp/rpm.log" 2>&1 \
    || { tail -30 "$tmp/rpm.log"; exit 1; }
cp "$tmp"/rpm/noarch/*.rpm "$saida/"
ls -lh "$saida"/*"$VERSAO"*.rpm
