#!/bin/bash
# Dentro da live: o que o instalador está fazendo agora. Uso: sudo bash anaconda.sh <nome>
{ date; uptime; ps -eo pid,etimes,times,pcpu,stat,wchan:20,label:45,cmd | grep -E "anaconda|dbus" | grep -v grep | cut -c1-210; echo "-- dbus"; tail -30 /tmp/dbus.log | cut -c1-260; echo "-- modulos"; for f in /tmp/anaconda.log /tmp/syslog /tmp/packaging.log /tmp/storage.log; do echo "[$f]"; tail -8 $f 2>/dev/null | cut -c1-220; done
echo "-- pilha"; p=$(pgrep -f pyanaconda.modules.services | head -1); cat /proc/$p/stack /proc/$p/wchan 2>/dev/null; ls -l /proc/$p/fd 2>/dev/null | tail -12; tr '\0' '\n' < /proc/$p/environ | grep -iE "dbus|lang|python"
echo "-- diario"; journalctl -b --since -14min --no-pager | grep -iE "anaconda|dbus|timed out|denied" | grep -v kmscon | tail -45 | cut -c1-260; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/anaconda-$1.txt"
