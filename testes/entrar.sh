#!/usr/bin/env bash
# No PC: entra na tty3 da máquina com esperas longas e roda um teste com sudo. Uso: entrar.sh <nome> <usuário> <senha|-> <teste.sh> <resposta>
cd "$(dirname "$0")"; V=../ferramentas/vm.sh; n=$1; r="../saida/respostas/$5-$n.txt"; rm -f "$r"
$V tecla "$n" ctrl+alt+f3; sleep 70                       # deixa vencer uma tentativa pela metade
$V texto "$n" $'\n'; sleep 15; $V texto "$n" "$2"$'\n'; sleep 25
[ "$3" = - ] || { $V texto "$n" "$3"$'\n'; sleep 60; }
$V texto "$n" "curl -s 10.0.2.2:8045/$4 -o t.sh; sudo bash t.sh $n"$'\n'; sleep 15
[ "$3" = - ] || $V texto "$n" "$3"$'\n'
for _ in $(seq "${VOLTAS:-30}"); do sleep 5; [ -s "$r" ] && { cat "$r"; exit 0; }; done; $V foto "$n" "$XDG_RUNTIME_DIR/entrar-$n.png"; echo "sem resposta: veja $XDG_RUNTIME_DIR/entrar-$n.png"; exit 1
