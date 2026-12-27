#!/usr/bin/env bash
# DENTRO do contêiner: monta os pacotes de identidade e o repositório local (/obra/repo).
# Espera /sidera (pasta do Sidera, pela marca) e /pedido (o que o programa sidera-iso preparou: rpms/, sidera.xml, opcoes.sh), só leitura.
set -euo pipefail
REV="${REV:-1}"; . /pedido/opcoes.sh; rm -rf /obra/repo /tmp/r; mkdir -p /obra/repo
for s in sidera-release sidera-logos; do
    rpmbuild -bb --define "_topdir /tmp/r" --define "rev $REV" --define "edicao $SIDERA_EDICAO" --define "codinome $SIDERA_CODINOME" --define "codenome $SIDERA_CODENOME" --define "marca /sidera/assets/marca/Sidera" \
        "/projeto/pacotes/$s.spec" >"/tmp/$s.log" 2>&1 \
        || { tail -20 "/tmp/$s.log"; exit 1; }
done
cp /tmp/r/RPMS/*/*.rpm /obra/repo/
cp /pedido/rpms/*.rpm /obra/repo/
createrepo_c -q /obra/repo; ls -lh /obra/repo
