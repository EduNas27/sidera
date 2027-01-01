#!/usr/bin/env bash
# Gera o .rpm (dnf) e a AppImage da Sidera Galeria em contêineres, sem instalar nada no sistema.
# Uso: gerar.sh [pasta de saída]   (padrão: ~/.local/opt/sidera-galeria)
set -euo pipefail
VERSAO=1.1.2
APPIMAGETOOL=https://github.com/AppImage/appimagetool/releases/download/1.9.0/appimagetool-x86_64.AppImage
IMAGEM=registry.fedoraproject.org/fedora:45
aqui="$(cd "$(dirname "$0")" && pwd)"; repo="$(cd "$aqui/../.." && pwd)"
saida="${1:-$HOME/.local/opt/sidera-galeria}"; mkdir -p "$saida"; saida="$(cd "$saida" && pwd)"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/fonte" "$tmp/rpm" "$tmp/AppDir/usr/bin"

cp "$repo/bin/sidera-galeria" "$repo/LICENSE" "$aqui/local.sidera.Galeria.svg" "$aqui/sidera-galeria.spec" "$repo/bin/sidera_lingua.py" "$tmp/fonte/"
cp -R "$repo/bin/idiomas" "$tmp/fonte/"
sed -e 's|^Exec=.*|Exec=sidera-galeria %f|' -e 's|^Icon=.*|Icon=local.sidera.Galeria|' \
    "$repo/aplicativos/sidera-galeria.desktop" > "$tmp/fonte/sidera-galeria.desktop"
cp -R "$tmp/fonte/sidera-galeria" "$tmp/fonte/sidera_lingua.py" "$tmp/fonte/idiomas" "$tmp/AppDir/usr/bin/"
cp "$tmp/fonte/sidera-galeria.desktop" "$tmp/fonte/local.sidera.Galeria.svg" "$aqui/AppRun" "$tmp/AppDir/"

conteiner() { podman run --rm --security-opt label=disable -v "$tmp:/t" "$IMAGEM" bash -c "$1"; }
conteiner "dnf -qy install rpm-build desktop-file-utils >/dev/null 2>&1 &&
    rpmbuild -bb --define '_rpmdir /t/rpm' --define 'fonte /t/fonte' --define 'versao $VERSAO' /t/fonte/sidera-galeria.spec" \
    > "$tmp/rpm.log" 2>&1 & p1=$!
{ curl -fsSL -o "$tmp/appimagetool" "$APPIMAGETOOL" && chmod +x "$tmp/appimagetool" &&
  conteiner "dnf -qy install file desktop-file-utils >/dev/null 2>&1; cd /t &&
    ARCH=x86_64 ./appimagetool --appimage-extract-and-run --no-appstream AppDir galeria.AppImage"; } \
    > "$tmp/appimage.log" 2>&1 & p2=$!
ok=0
wait $p1 || { echo "falhou o rpm:"; tail -20 "$tmp/rpm.log"; ok=1; }
wait $p2 || { echo "falhou a AppImage:"; tail -20 "$tmp/appimage.log"; ok=1; }
[ $ok = 0 ] || exit 1
cp "$tmp"/rpm/noarch/*.rpm "$saida/"
install -m755 "$tmp/galeria.AppImage" "$saida/Sidera-Galeria-$VERSAO-x86_64.AppImage"
ln -sfn "Sidera-Galeria-$VERSAO-x86_64.AppImage" "$saida/Sidera-Galeria.AppImage"
ls -lh "$saida"
