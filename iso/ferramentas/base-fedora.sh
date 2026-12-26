#!/usr/bin/env bash
# DENTRO do contêiner: gera uma live do Fedora 45 com a receita oficial, sem mudanças (só o espelho é fixo).
set -euo pipefail
PERFIL="${1:-Sway-Live}"; COMMIT=daf3593
ESPELHO="${ESPELHO:-https://fedora.c3sl.ufpr.br/linux}"
cd /obra
[ -d receita ] || git clone -q -b f45 https://forge.fedoraproject.org/releng/kiwi-descriptions receita
git -C receita checkout -qf "$COMMIT"
sed -i -e "s|https://mirrors.fedoraproject.org/metalink?repo=fedora-\$releasever&amp;arch=\$basearch|$ESPELHO/releases/45/Everything/x86_64/os/|" \
    -e "s|https://mirrors.fedoraproject.org/metalink?repo=updates-released-f\$releasever&amp;arch=\$basearch|$ESPELHO/updates/45/Everything/x86_64/|" \
    -e 's| sourcetype="metalink"| sourcetype="baseurl"|' receita/repositories/core.xml receita/repositories/core-nonrawhide.xml
rm -rf "/obra/$PERFIL" "/obra/$PERFIL-build"
cd receita
sed -i "s/ --color-output//" kiwi-build          # o KIWI 11.1.31 não tem mais essa opção
python3 /projeto/ferramentas/kiwi-sem-root.py
mkdir -p /obra/tmp; sed -i "s#kiwi-ng ..debug.#& --temp-dir=/obra/tmp#" kiwi-build
./kiwi-build --image-type=iso --image-profile="$PERFIL" --output-dir="/obra/$PERFIL" --image-release=0 --debug
ls -lh "/obra/$PERFIL"
