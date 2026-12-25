#!/bin/bash
# No sistema instalado: conferência completa + registro das senhas recusadas na vez anterior. Uso: sudo bash tudo-instalado.sh <nome>
curl -s 10.0.2.2:8045/instalado.sh -o /tmp/i.sh; bash /tmp/i.sh "$1"
{ cat /etc/pam.d/system-auth; ls -l /run/faillock 2>&1; journalctl -b -1 --no-pager -o short-precise | grep -E "greetd\[|login\[|unix_chkpwd|pam_unix|pam_systemd_home|homed|Accepted|USER_AUTH|USER_LOGIN" | tail -60 | cut -c1-330; } > /tmp/r2 2>&1
curl -s --data-binary @/tmp/r2 "http://10.0.2.2:8045/anterior-$1.txt"
