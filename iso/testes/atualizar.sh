#!/bin/bash
# No sistema instalado: o que uma atualização completa faria e se a identidade fica. Uso: sudo bash atualizar.sh <nome>
{ date; dnf -q repolist; timeout 1500 dnf upgrade --refresh --assumeno > /tmp/up 2>&1; echo "rc $?"; grep -ciE "x86_64|noarch" /tmp/up; tail -14 /tmp/up
echo "-- marcas que entrariam ou sairiam"; grep -E "(fedora|generic|sidera)-(release|logos|snapshots|musica)|^ *sidera |system-logos" /tmp/up
echo "-- só a identidade, de verdade"; dnf -y upgrade sidera-release sidera-logos fedora-repos fedora-gpg-keys 2>&1 | tail -12; . /etc/os-release; echo "$PRETTY_NAME"; cat /etc/system-release; rpm -qa "*-release*" "*-logos*"; date; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/atualizar-$1.txt"
