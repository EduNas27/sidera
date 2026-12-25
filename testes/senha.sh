#!/bin/bash
# No sistema instalado: por que a tela de login recusou a senha. Uso: sudo bash senha.sh <nome>
{ date; cat /etc/pam.d/system-auth; faillock --user teste; journalctl -b --no-pager -o short-precise --since "-14min" | grep -iE "greet|pam_|unix_chkpwd|AVC.*(greet|chkpwd|shadow)|keyboard|login" | grep -v kmscon | tail -40 | cut -c1-260; ps -eo pid,etimes,user:10,cmd | grep -iE "greet|keyring|umbriel" | grep -v grep | cut -c1-160; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/senha-$1.txt"
