#!/usr/bin/env bash
# DENTRO do contêiner: monta os pacotes de identidade e o repositório local (/obra/repo).
# Espera /sidera (pasta do Sidera, pela marca) e /pedido (o que o programa sidera-iso preparou: rpms/, sidera.xml, opcoes.sh), só leitura.
set -euo pipefail
REV="${REV:-1}"; . /pedido/opcoes.sh; N="${SIDERA_FEDORA:-45}"; rm -rf /obra/repo /tmp/r; mkdir -p /obra/repo
for s in sidera-release sidera-logos; do
    sed "s/45/$N/g; s/^SUPPORT_END=.*/SUPPORT_END=${SIDERA_FIM:-2027-12-08}/" "/projeto/pacotes/$s.spec" > "/tmp/$s.spec"      # os .spec são escritos para o 45
    rpmbuild -bb --define "_topdir /tmp/r" --define "rev $REV" --define "edicao $SIDERA_EDICAO" --define "codinome $SIDERA_CODINOME" --define "codenome $SIDERA_CODENOME" --define "marca /sidera/assets/marca/Sidera" \
        "/tmp/$s.spec" >"/tmp/$s.log" 2>&1 \
        || { tail -20 "/tmp/$s.log"; exit 1; }
done
cp /tmp/r/RPMS/*/*.rpm /obra/repo/
cp /pedido/rpms/*.rpm /obra/repo/
createrepo_c -q /obra/repo; ls -lh /obra/repo
