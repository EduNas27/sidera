#!/bin/bash
# Na live ou no sistema instalado: o app Sidera abre? Uso: sudo bash app.sh <nome>
U=$(ps -eo user:20,comm | awk '$2=="noctalia"{print $1; exit}'); I=$(id -u "$U"); H=$(getent passwd "$U" | cut -d: -f6)
{ date; uptime; echo "-- processos"; ps -eo pid,etimes,times,stat,user:10,cmd | grep -iE "sidera|rofi|spawn" | grep -v grep | cut -c1-170
echo "-- diário"; journalctl -b --no-pager --since "-10min" | grep -vE "avc:|kmscon" | grep -iE "sidera|traceback|error|umbriel|gtk" | tail -25 | cut -c1-260
echo "-- atalho"; grep -n "sidera-app" "$H"/.config/umbriel/*.toml | head; ls -l "$H/.local/bin/sidera-app" /usr/bin/sidera-app 2>&1
echo "-- abrindo"; W=$(basename "$(ls /run/user/"$I"/wayland-? | head -1)"); s=$(date +%s)
runuser -u "$U" -- env HOME="$H" XDG_RUNTIME_DIR="/run/user/$I" WAYLAND_DISPLAY="$W" DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$I/bus" bash -lc 'timeout 240 sidera-app sobre' > /tmp/app.log 2>&1 &
sleep 200; echo "após $(($(date +%s)-s)) s:"; tail -15 /tmp/app.log | cut -c1-260; ps -eo pid,times,stat,cmd | grep "sidera-app" | grep -v grep | cut -c1-120; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/app-$1.txt"
