#!/usr/bin/env bash
# Trava e destrava a tela na sessão isolada, com um PAM de mentira (a senha é "certa"): a sua conta, a digital e o logind ficam de fora.
set -euo pipefail
aqui="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
if [[ ${1:-} != --dentro ]]; then exec unshare -Urm bash "$0" --dentro "$(id -u)" "$(id -g)" "$@"; fi
uid=$2 gid=$3; shift 3
d="$(mktemp -d /tmp/sidera-pam.XXXXXX)"; mkdir "$d/pam.d"
printf '#!/bin/sh\nread -r s; [ "$s" = certa ]\n' > "$d/confere"; chmod 755 "$d" "$d/confere"
for f in /etc/pam.d/*; do printf 'auth required pam_exec.so quiet expose_authtok %s/confere\naccount required pam_permit.so\nsession required pam_permit.so\npassword required pam_deny.so\n' "$d" > "$d/pam.d/${f##*/}"; done
mount --bind "$d/pam.d" /etc/pam.d
export DBUS_SYSTEM_BUS_ADDRESS="unix:path=$d/nenhum"
rc=0; unshare -U --map-user="$uid" --map-group="$gid" "$aqui/sessao.sh" python3 "$aqui/nanquim.py" bloqueio "$@" || rc=$?
rm -rf -- "$d"; exit $rc
