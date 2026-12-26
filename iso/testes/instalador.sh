#!/bin/bash
# Na live, com o instalador gráfico aberto: processos, registros e erros. Uso: sudo bash instalador.sh <nome>
{ date; ps -eo pid,etimes,times,stat,user:10,cmd | grep -iE "anaconda|liveinst|cockpit|webui|firefox|slitherer|pkexec|polkit" | grep -v grep | cut -c1-230; echo "-- telas"; tail -25 /tmp/anaconda.log | cut -c1-220; echo "-- webui"; tail -15 /tmp/anaconda-webui.log 2>/dev/null | cut -c1-220; echo "-- journal"; journalctl -b --no-pager --since "-12min" | grep -vE "avc:|kmscon" | grep -iE "anaconda|liveinst|cockpit|webui|polkit|pkexec|slitherer|error|falh" | tail -30 | cut -c1-230; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/instalador-$1.txt"
