#!/usr/bin/env bash
# Instala os RPMs gerados em contêineres de teste, sem internet, e roda as provas ao mesmo tempo (uns 2 minutos).
# Uso: provar.sh <pasta com os .rpm> [nova|atualizar|clone|pacotes…]
# A imagem sidera-prova:140 é um Fedora 45 com o Sidera 1.1.0 e as dependências da 1.4.0 (python3-libdnf5, grubby e btrfs-progs) já instaladas.
set -uo pipefail
IMAGEM="${IMAGEM:-localhost/sidera-prova:140}"
aqui="$(cd "$(dirname "$0")" && pwd)"; repo="$(cd "$aqui/../.." && pwd)"; rpms="$(cd "$1" && pwd)"; shift
quais=("$@"); [ $# -gt 0 ] || quais=(nova atualizar clone pacotes)
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/fonte"; git -C "$repo" checkout-index -a --prefix="$tmp/fonte/"
cat > "$tmp/prova.sh" <<'P'
como() { runuser -l nova -s /bin/bash -c "$*"; }
novos() { dnf -y --disablerepo='*' install /novo/*.rpm > /tmp/dnf.log 2>&1 || { tail -30 /tmp/dnf.log; echo "FALHA a instalação"; exit 1; }; }
useradd -m nova; r=0
case "$1" in
nova)      novos; como /t/testar.sh || r=1 ;;
atualizar) como /t/testar-atualizacao.sh antes || r=1; novos; como /t/testar-atualizacao.sh depois || r=1 ;;
clone)     novos; como /t/testar-atualizacao.sh clone || { r=1; tail -5 /home/nova/clone.log; } ;;
pacotes)
    ok() { if eval "$2"; then echo "ok    $1"; else echo "FALHA $1"; r=1; fi; }
    novos; nomes="$(rpm -qp --qf '%{NAME}\n' /novo/*.rpm)"
    ok "todos os arquivos como no pacote" 'rpm -V $nomes'
    ok "Noctalia, Umbriel e Greeter intactos" 'for p in $(rpm -qa "noctalia*" "umbriel*"); do rpm -V "$p" || exit 1; done'
    ok "nada sem dono nas pastas do Sidera" '[ -z "$(find /usr/libexec/sidera /usr/lib/sidera /usr/share/sidera | while read -r f; do rpm -qf "$f" >/dev/null 2>&1 || echo "$f"; done | tee /dev/stderr)" ]'
    ok "todos têm licença e novidades" 'for p in $nomes; do [ -n "$(rpm -qL "$p")" ] && [ "$(rpm -q --changelog "$p" | grep -c "^- ")" -gt 0 ] || { echo "$p"; exit 1; }; done'
    dnf -y --disablerepo='*' remove $nomes > /tmp/rm.log 2>&1
    ok "remover não deixa restos" '! ls -d /usr/libexec/sidera /usr/lib/sidera /usr/share/sidera /usr/bin/sidera* /usr/bin/constelacao 2>/dev/null' ;;
esac
exit $r
P
ruim=0; pids=()
for q in "${quais[@]}"; do
    podman run --rm --network=none --security-opt label=disable -v "$rpms:/novo:ro" -v "$tmp/fonte:/fonte:ro" -v "$aqui:/t:ro" -v "$tmp/prova.sh:/prova.sh:ro" \
        "$IMAGEM" bash /prova.sh "$q" > "$tmp/$q.log" 2>&1 & pids+=($!)
done
for i in "${!quais[@]}"; do wait "${pids[$i]}" || ruim=1; echo "===== ${quais[$i]}"; cat "$tmp/${quais[$i]}.log"; done
exit $ruim
