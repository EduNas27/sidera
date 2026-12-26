#!/usr/bin/env bash
# No PC: liga uma máquina com a ISO, em modo texto, e instala sozinho no disco virtual.
# Uso: auto-instalar.sh <nome> <bios|uefi|seguro> <iso> <disco.qcow2> [cifrar]     (JALIGADA=1: já está no editor do GRUB)
set -euo pipefail
cd "$(dirname "$0")/.."; nome=$1 modo=$2 iso=$3 disco=$4 cifrar=${5:-}; V=ferramentas/vm.sh; S="$XDG_RUNTIME_DIR/sidera-vm/$nome/serial.log"
echo "0 " > "testes/teclas-$nome.txt"; rm -f "saida/respostas/tela-$nome.txt" "saida/respostas/instalar-$nome.txt" "saida/respostas/andamento-$nome.txt"
if [ -z "${JALIGADA:-}" ]; then
    [ -e "$disco" ] || qemu-img create -q -f qcow2 "$disco" 40G
    $V ligar "$nome" "$modo" --iso "$iso" --disco "$disco"
    if [ "$modo" = bios ]; then sleep "${ESPERA:-8}"; else for _ in $(seq 60); do grep -aq "Start Sidera" "$S" && break; sleep 1; done; fi
    $V tecla "$nome" up; sleep .5; $V tecla "$nome" e; sleep 3
fi
$V tecla "$nome" down down end; TECLADO=us $V texto "$nome" ' 3 console=tty0 console=ttyS0 loglevel=6 systemd.log_target=kmsg'; $V tecla "$nome" ctrl+x
espera() { for _ in $(seq "$2"); do grep -aqE "$1" "$S" && return 0; sleep 5; done; echo "não apareceu: $1"; $V foto "$nome" "$PWD/saida/respostas/$nome.png"; return 1; }
espera "login:|plymouth-quit" 200; echo "login $(date +%T)"; sleep 90
# tty3 e não tty1: abre na hora, já com o teclado certo
$V tecla "$nome" ctrl+alt+f3; sleep 20
$V texto "$nome" $'liveuser\n'; sleep "${CALMA:-45}"
$V texto "$nome" "curl -s 10.0.2.2:8045/instalar.sh -o /tmp/l; sudo bash /tmp/l $nome $cifrar"$'\n'
for _ in $(seq 360); do
    [ -s "saida/respostas/instalar-$nome.txt" ] && { head -12 "saida/respostas/instalar-$nome.txt"; grep -q '^rc 0' "saida/respostas/instalar-$nome.txt"; exit; }
    sleep 10
done
echo "1 h sem terminar"; cat "saida/respostas/andamento-$nome.txt"; exit 1
