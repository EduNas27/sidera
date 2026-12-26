#!/bin/bash
# Na live emulada: limpa uma tentativa anterior do instalador e aumenta a espera da janela. Uso: sudo bash espera.sh <nome>
{ pkill -f pyanaconda.modules; systemctl stop webui-cockpit-ws; rm -f /run/anaconda/liveinst.lock /run/anaconda/webui_script.pid
sed -i 's/^\( *\)timeout=60$/\1timeout=1800/' /usr/libexec/anaconda/webui-desktop; grep -n "timeout=" /usr/libexec/anaconda/webui-desktop
grep -n "lock" /usr/bin/liveinst; runuser -u liveuser -- env XDG_RUNTIME_DIR=/run/user/1000 systemctl --user show-environment | grep -E "DISPLAY|DBUS|RUNTIME"; ls /run/anaconda; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/espera-$1.txt"
