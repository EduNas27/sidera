#!/usr/bin/env bash
# No PC: entra na tty3 da máquina e roda um teste com sudo; se o login não pegar, tenta de novo (até 4 vezes).
# Uso: entrar.sh <nome> <usuário> <senha|-> <teste.sh> <resposta>     (resposta "." = respostas/<nome>.txt)
cd "$(dirname "$0")" || exit 1; V=../ferramentas/vm.sh; R=../saida/respostas; n=$1; r="$R/$5-$n.txt"; [ "$5" = . ] && r="$R/$n.txt"
P="$R/entrou-$n.txt"; rm -f "$r" "$P"; entrou=0
$V tecla "$n" ctrl+alt+f3; sleep 8
for _ in 1 2 3 4; do
    # já dentro de uma sessão? o aviso responde na hora
    $V texto "$n" "curl -s --data ok 10.0.2.2:8045/entrou-$n.txt"$'\n'; for _ in $(seq 6); do sleep 4; [ -s "$P" ] && break; done
    [ -s "$P" ] && { entrou=1; break; }
    sleep 65; $V texto "$n" $'\n'; sleep 12; $V texto "$n" "$2"$'\n'; sleep 20      # 60 s: o login vence e começa limpo
    [ "$3" = - ] || { $V texto "$n" "$3"$'\n'; sleep 40; }
done
[ $entrou = 1 ] || { $V foto "$n" "$XDG_RUNTIME_DIR/entrar-$n.png"; echo "não entrou: veja $XDG_RUNTIME_DIR/entrar-$n.png"; exit 1; }
rm -f "$P"; $V texto "$n" "curl -s 10.0.2.2:8045/$4 -o t.sh; sudo bash t.sh $n"$'\n'; sleep 15
[ "$3" = - ] || $V texto "$n" "$3"$'\n'
for _ in $(seq "${VOLTAS:-30}"); do sleep 5; [ -s "$r" ] && { cat "$r"; exit 0; }; done
$V foto "$n" "$XDG_RUNTIME_DIR/entrar-$n.png"; echo "sem resposta: veja $XDG_RUNTIME_DIR/entrar-$n.png"; exit 1
