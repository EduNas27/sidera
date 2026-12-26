#!/usr/bin/env bash
# DENTRO do contêiner: monta os pacotes de identidade e o repositório local (/obra/repo).
# Espera /sidera (pasta do Sidera), /rpms (pacotes do Sidera) e /musica (AppImage), só leitura.
set -euo pipefail
REV="${REV:-1}"; rm -rf /obra/repo /tmp/r; mkdir -p /obra/repo
for s in sidera-release sidera-logos sidera-musica; do
    rpmbuild -bb --define "_topdir /tmp/r" --define "rev $REV" --define "marca /sidera/assets/marca/Sidera" \
        --define "appimage $(ls /musica/Sidera-Musica-*.AppImage | sort -V | tail -1)" "/projeto/pacotes/$s.spec" >"/tmp/$s.log" 2>&1 \
        || { tail -20 "/tmp/$s.log"; exit 1; }
done
cp /tmp/r/RPMS/*/*.rpm /obra/repo/
V=$(sed -n 's/^VERSAO=//p' /sidera/ferramentas/pacotes/gerar.sh)
cp /rpms/sidera-"$V"-*.rpm /rpms/sidera-papeis-"$V"-*.rpm /rpms/sidera-firefox-"$V"-*.rpm /rpms/sidera-snapshots-"$V"-*.rpm /rpms/sidera-arte-vesper-"$V"-*.rpm /obra/repo/
c=$(find /rpms -name "constelacao-*.rpm" | sort -V | tail -1); [ -z "$c" ] || cp "$c" /obra/repo/   # o monitor de sistema
createrepo_c -q /obra/repo; ls -lh /obra/repo
