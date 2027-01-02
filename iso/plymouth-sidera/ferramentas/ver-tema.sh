#!/usr/bin/env bash
# Roda o tema no Plymouth de verdade, numa tela virtual, e fotografa. Não mexe neste PC.
#   ver-tema.sh <boot|shutdown|reboot|updates> <pasta das fotos> [segundos]     TEMA=sidera-estrela (ou sidera-nanquim-pb, sidera-nanquim-cor) fotografa outro; SENHA=1, a senha do disco
set -euo pipefail
aqui="$(cd "$(dirname "$0")/.." && pwd)"; modo=$1; saida="$(mkdir -p "$2"; cd "$2"; pwd)"; seg=${3:-5}; I=localhost/sidera-plymouth-teste:45
tema="$(mktemp -d)"; trap 'rm -rf "$tema"' EXIT; cp "$aqui"/tema/* "$tema/"; chmod 755 "$tema"
[ "${TEMA:-sidera}" = sidera ] || { rm "$tema/sidera.plymouth"; cp "$aqui/tema-${TEMA#sidera-}"/* "$tema/"; }
podman image exists $I || printf '%s\n' 'FROM registry.fedoraproject.org/fedora:45' \
    'RUN dnf -qy install plymouth plymouth-plugin-script plymouth-plugin-label plymouth-devel xorg-x11-server-Xvfb ImageMagick procps-ng util-linux && dnf clean all' | podman build -q -t $I - >/dev/null
timeout 60 podman run -t --rm --network=none --security-opt label=disable --cap-add=SYS_ADMIN,SYS_TTY_CONFIG -v "$tema:/usr/share/plymouth/themes/${TEMA:-sidera}:ro" -v "$saida:/s" $I bash -c "
mkdir -p /run/plymouth /etc/plymouth; printf '[Daemon]\nTheme=${TEMA:-sidera}\nShowDelay=0\n' > /etc/plymouth/plymouthd.conf
Xvfb :9 -screen 0 1920x1080x24 -ac >/dev/null 2>&1 & sleep 1.5; export DISPLAY=:9
plymouthd --no-daemon --debug --debug-file=/s/$modo.log --mode=$modo --tty=/dev/pts/0 --kernel-command-line='rhgb quiet splash plymouth.ignore-serial-consoles' >/s/$modo.saida 2>&1 & sleep .7
plymouth show-splash; t0=\$(date +%s%N)
if [ $modo = updates ]; then ( for p in 5 13 31 38 64 73 93 100; do sleep 1; plymouth system-update --progress=\$p; done ) & fi
[ -z '${SENHA:-}' ] || { sleep 1; plymouth ask-for-password --prompt='${SENHA_TEXTO:-Senha do disco}' >/dev/null & }
n=0; while [ \$(( (\$(date +%s%N) - t0) / 1000000 )) -lt ${seg}000 ]; do import -window root -resize 50% /s/$modo-\$(printf %02d \$n)-\$(( (\$(date +%s%N) - t0) / 1000000 ))ms.png; n=\$((n+1)); sleep .15; done
plymouth quit; sleep .3"
