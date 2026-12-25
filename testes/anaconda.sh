#!/bin/bash
# Dentro da live: o que o instalador está fazendo agora. Uso: sudo bash anaconda.sh <nome>
{ date; uptime; ps -eo etimes,times,pcpu,stat,wchan:20,cmd --sort=-pcpu | grep -v "\]$" | head -25 | cut -c1-150; echo "-- log"; tail -12 /tmp/anaconda.log | cut -c1-200; echo "-- dbus"; tail -14 /tmp/dbus.log | cut -c1-160; echo "-- diario"; journalctl -b --since -9min --no-pager | grep -vE "avc:|audit" | tail -30 | cut -c1-200; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/anaconda-$1.txt"
