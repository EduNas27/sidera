#!/bin/bash
# Dentro da live: conta o que passou e manda para o PC. Uso: bash live.sh <nome>
{
echo "== $1 $(date -u +%T)"; . /etc/os-release; echo "sistema: $PRETTY_NAME ($ID, parecido com $ID_LIKE)"; cat /etc/system-release
echo "firmware: $([ -d /sys/firmware/efi ] && echo UEFI || echo 'sem UEFI')"; mokutil --sb-state 2>&1 | head -1
echo "selinux: $(getenforce)"; ls -Z /usr/bin/bash /usr/bin/passwd /usr/lib/systemd/system-generators/systemd-clonesetup-generator
echo "sem etiqueta: $(find /usr/bin /usr/lib/systemd /etc -xdev -context '*unlabeled*' 2>/dev/null | wc -l)"
echo "-- serviços com falha"; systemctl --failed --no-legend --plain
echo "-- negados pelo SELinux"; journalctl -b --no-pager 2>/dev/null | grep -c "avc:  denied"; journalctl -b --no-pager | grep "avc:  denied" | sed 's/.*denied//' | sort | uniq -c | sort -rn | head -8
echo "-- marcas do Fedora"; rpm -qa 'fedora-logos*' 'fedora-release*' 'generic-*'
echo "-- sessão"; loginctl list-sessions --no-legend; ps -eo user:12,comm | grep -E "umbriel|noctalia|greetd|sway$|gnome-keyring|anaconda" | sort | uniq -c
echo "-- avisos do Sidera"; tail -5 /home/liveuser/.local/state/sidera/preparar.log 2>/dev/null
echo "-- teclado e idioma"; localectl | head -5
free -m | sed -n 2p; df -h / | tail -1
} > /tmp/r.txt 2>&1
curl -s --data-binary @/tmp/r.txt "http://10.0.2.2:8045/$1.txt"
