#!/bin/bash
# Dentro da live: o que a cópia está fazendo. Uso: sudo bash copia.sh <nome>
{ date; uptime; ps -eo pid,etimes,times,pcpu,stat,wchan:22,cmd --sort=-pcpu | grep -v "\]$" | head -12 | cut -c1-200; free -m; grep -E "Dirty|Writeback:" /proc/meminfo; df -h /mnt/sysroot /mnt/sysimage 2>/dev/null; grep " vda" /proc/diskstats; tail -5 /tmp/program.log | cut -c1-400; tail -5 /tmp/packaging.log | cut -c1-300; dmesg | tail -5; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/copia-$1.txt"
