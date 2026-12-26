#!/bin/bash
# Na live: nome e tamanho das janelas abertas. Uso: sudo bash tamanho.sh <nome>
U="runuser -u liveuser -- env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 HOME=/home/liveuser"
{ $U umbriel windows; tail -3 /tmp/anaconda.log | cut -c1-200; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/tamanho-$1.txt"
