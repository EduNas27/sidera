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
ignoredisk --only-use=vda
K
systemctl stop greetd   # a sessão gráfica por software come o processador emulado
( while sleep 30; do { date; uptime; tail -34 /tmp/anaconda-tela.log; echo ---; tail -3 /tmp/anaconda.log; } 2>&1 | curl -s --data-binary @- "http://10.0.2.2:8045/andamento-$1.txt"; done ) & vigia=$!
# pela live o Anaconda ignora --kickstart e lê só o padrão dele: troca o padrão (só na memória desta máquina)
cp /tmp/ks.cfg /usr/share/anaconda/interactive-defaults.ks
# gerações até a 3: espera de 10 min por dois módulos que desistem
P=/etc/anaconda/profile.d/sidera.conf; grep -q forbidden_modules $P || printf '\n[Anaconda]\nforbidden_modules =\n    org.fedoraproject.Anaconda.Modules.Subscription\n    org.fedoraproject.Anaconda.Addons.Kdump\n' >> $P
rm -f /tmp/anaconda-tela.log /tmp/anaconda.log /tmp/program.log /tmp/teclas; mkfifo /tmp/teclas
# o PC vê a tela (respostas/tela-<nome>.txt) e responde pelo arquivo testes/teclas-<nome>.txt, no formato "nº texto"
( exec 3<>/tmp/teclas; u=0; while sleep 3; do
    l=$(curl -s "http://10.0.2.2:8045/teclas-$1.txt"); q=${l%% *}
    if [ -n "$q" ] && [ "$q" != 0 ] && [ "$q" != "$u" ]; then u=$q; printf '%s\n' "${l#* }" >&3; sleep 4; fi
    tail -c 2500 /tmp/anaconda-tela.log 2>/dev/null | curl -s --data-binary @- "http://10.0.2.2:8045/tela-$1.txt"
  done ) & dedo=$!
# precisa de uma sessão D-Bus: sem ela o Anaconda cai, e o liveinst devolve 0 mesmo assim
dbus-run-session -- liveinst --text > /tmp/anaconda-tela.log 2>&1 < /tmp/teclas; r=$?; kill $dedo
# por isso a prova é o disco: partições criadas e nenhum erro fatal na tela
if [ ! -b /dev/vda2 ] || grep -qE "Traceback|GError|exceptionhandler" /tmp/anaconda-tela.log; then r=99; fi
{ echo "rc $r"; lsblk -o NAME,FSTYPE,SIZE,FSUSED,MOUNTPOINTS /dev/vda; tail -40 /tmp/anaconda-tela.log; echo "== program"; tail -40 /tmp/program.log; echo "== anaconda"; grep -E "ERR|CRT|WRN" /tmp/anaconda.log | tail -40; } > /tmp/r.txt 2>&1
curl -s --data-binary @/tmp/r.txt "http://10.0.2.2:8045/instalar-$1.txt"
kill $vigia; sync; [ $r = 0 ] && systemctl poweroff
