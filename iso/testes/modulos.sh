#!/bin/bash
# Dentro da live: por que Kdump e Subscription não abrem. Uso: sudo bash modulos.sh <nome>
{ date; journalctl -b --no-pager -o short | grep -E "Kdump|Subscription" | grep -v "dbus-daemon.*Activating" | tail -40 | cut -c1-240
ps -eo pid,ppid,stat,etimes,cmd | grep -E "dbus-daemon|start-module|kdump|subscription" | grep -v grep
echo "-- log"; tail -4 /tmp/anaconda.log; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/modulos-$1.txt"
