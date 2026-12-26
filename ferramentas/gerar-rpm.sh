#!/usr/bin/env bash
# Gera o RPM do Constelação num contêiner, sem instalar nem publicar nada. Só entra o que está no git (índice).
# Uso: gerar-rpm.sh [pasta de saída]   (padrão: ~/.local/opt/sidera-pacotes)
set -euo pipefail
IMAGEM=localhost/sidera-montagem:45                      # a mesma dos RPMs do Sidera
raiz="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
VERSAO="$(sed -n 's/^VERSAO = "\(.*\)"/\1/p' "$raiz/constelacao/__init__.py")"
saida="${1:-$HOME/.local/opt/sidera-pacotes}"; mkdir -p "$saida"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/fonte" "$tmp/rpm"
podman image exists "$IMAGEM" || printf '%s\n' 'FROM registry.fedoraproject.org/fedora:45' \
    'RUN dnf -qy install rpm-build desktop-file-utils systemd-rpm-macros && dnf clean all' | podman build -q -t "$IMAGEM" -
(cd "$raiz" && git ls-files -z . | git checkout-index -z --stdin --prefix="$tmp/fonte/")
fonte="$(dirname "$(find "$tmp/fonte" -maxdepth 3 -name constelacao.py)")"
podman run --rm --network=none --security-opt label=disable -v "$tmp:/t" "$IMAGEM" rpmbuild -bb --define '_rpmdir /t/rpm' \
    --define "fonte /t/${fonte#"$tmp"/}" --define "versao $VERSAO" "/t/${fonte#"$tmp"/}/ferramentas/constelacao.spec" > "$tmp/rpm.log" 2>&1 \
    || { tail -30 "$tmp/rpm.log"; exit 1; }
cp "$tmp"/rpm/noarch/*.rpm "$saida/"
ls -lh "$saida/constelacao-$VERSAO"*.rpm
