#!/usr/bin/env bash
# No PC: digita uma linha no instalador em texto da máquina e mostra a tela depois. Uso: diga.sh <nome> <texto>
cd "$(dirname "$0")" || exit 1; f=teclas-$1.txt; r=../saida/respostas/tela-$1.txt; n=$(cut -d' ' -f1 "$f"); a=$(md5sum < "$r")
echo "$((n + 1)) $2" > "$f"
for _ in $(seq 20); do sleep 3; [ "$(md5sum < "$r")" != "$a" ] && break; done; sleep 9; tail -22 "$r"
