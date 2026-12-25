#!/bin/bash
# No sistema instalado: por que o login não abriu o cofre de senhas. Uso: sudo bash chaveiro.sh <nome>
{ date; cat /etc/pam.d/greetd; echo ---; ls -la /home/teste/.local/share/keyrings; journalctl -b --no-pager -o short-precise | grep -iE "keyring|gkr|greetd|pam_" | grep -v "avc:.*kmscon" | tail -45 | cut -c1-240; ps -eo pid,ppid,etimes,user:10,cmd | grep -iE "keyring|gcr" | grep -v grep; systemctl --user -M teste@ status gnome-keyring-daemon.service gnome-keyring-daemon.socket --no-pager 2>&1 | head -30; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/chaveiro-$1.txt"
