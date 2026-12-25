#!/bin/bash
# Dentro da live, como root: instala no disco virtual /dev/vda pelo Anaconda, sem perguntas. Uso: instalar.sh <nome> [cifrar]
[ -b /dev/vda ] && [ "$(systemd-detect-virt)" != none ] || { echo "só em máquina virtual, no /dev/vda" >&2; exit 2; }
C=""; [ "$2" = cifrar ] && C="--encrypted --passphrase=teste-sidera"
cat > /tmp/ks.cfg <<K
lang pt_BR.UTF-8
keyboard --vckeymap=br-abnt2 --xlayouts='br'
timezone America/Sao_Paulo --utc
rootpw --lock
user --name=teste --password=teste --plaintext --groups=wheel --gecos="Teste" --shell=/usr/bin/zsh
zerombr
clearpart --all --initlabel --drives=vda
bootloader --boot-drive=vda
autopart --type=btrfs $C
poweroff
K
systemctl stop greetd   # a sessão gráfica por software come o processador emulado
( while sleep 30; do { date; uptime; tail -4 /tmp/anaconda-tela.log; tail -2 /tmp/anaconda.log; } 2>&1 | curl -s --data-binary @- "http://10.0.2.2:8045/andamento-$1.txt"; done ) & vigia=$!
# precisa de uma sessão D-Bus: sem ela o Anaconda cai, e o liveinst devolve 0 mesmo assim
dbus-run-session -- liveinst --text --kickstart=/tmp/ks.cfg > /tmp/anaconda-tela.log 2>&1; r=$?
# por isso a prova é o disco: partições criadas e nenhum erro fatal na tela
if [ ! -b /dev/vda2 ] || grep -qE "Traceback|GError|exceptionhandler" /tmp/anaconda-tela.log; then r=99; fi
{ echo "rc $r"; lsblk -o NAME,FSTYPE,SIZE,FSUSED,MOUNTPOINTS /dev/vda; tail -40 /tmp/anaconda-tela.log; echo "== program"; tail -40 /tmp/program.log; echo "== anaconda"; grep -E "ERR|CRT|WRN" /tmp/anaconda.log | tail -40; } > /tmp/r.txt 2>&1
curl -s --data-binary @/tmp/r.txt "http://10.0.2.2:8045/instalar-$1.txt"
kill $vigia; sync; [ $r = 0 ] && systemctl poweroff
