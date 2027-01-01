#!/usr/bin/env bash
# Instala os RPMs gerados em contêineres de teste, sem internet, e roda as provas ao mesmo tempo (uns 2 minutos).
# Uso: provar.sh <pasta com os .rpm> [nova|atualizar|clone|pacotes|mascote…]
# A imagem sidera-prova:150 é um Fedora 45 com o Sidera 1.1.0 e as dependências da 1.4.0 (python3-libdnf5, grubby e btrfs-progs) já instaladas, mais kernel-core e cryptsetup para a prova do boot.
set -uo pipefail
IMAGEM="${IMAGEM:-localhost/sidera-prova:150}"
aqui="$(cd "$(dirname "$0")" && pwd)"; repo="$(cd "$aqui/../.." && pwd)"; rpms="$(cd "$1" && pwd)"; shift
quais=("$@"); [ $# -gt 0 ] || quais=(nova atualizar clone pacotes mascote)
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
mascote)   # escolha da instalação: conta nova com a estrela, login, e a troca do boot com o dracut de verdade
    ok() { if eval "$2"; then echo "ok    $1"; else echo "FALHA $1"; r=1; fi; }
    novos; M=/usr/libexec/sidera/sidera-mascote-root; G=/var/lib/noctalia-greeter/greeter.toml
    mkdir -p ${G%/*}; cp /usr/share/sidera/sistema/greeter.toml $G; chown nobody $G; chmod 640 $G
    k=$(basename /lib/modules/*); plymouth-set-default-theme sidera; mkdir -p /etc/dracut.conf.d
    # como num disco com senha; sem hostonly porque o contêiner não tem disco
    printf 'hostonly=no\nadd_dracutmodules+=" plymouth crypt "\ncompress=zstd\n' > /etc/dracut.conf.d/prova.conf
    dracut --force /boot/initramfs-$k.img $k > /tmp/d.log 2>&1; antes=$(sha256sum < /boot/initramfs-$k.img)
    tem() { lsinitrd /boot/initramfs-$k.img > /tmp/l; grep -q "$1" /tmp/l; }
    ok "antes: a Vésper e a senha do disco" 'tem themes/sidera/sidera.script$ && grep -q systemd-cryptsetup$ /tmp/l'
    mv /usr/bin/dracut /usr/bin/dracut.ok; printf '#!/bin/sh\nexit 1\n' > /usr/bin/dracut; chmod 755 /usr/bin/dracut
    ok "dracut falhou: nada muda" '! $M modo=estrela boot=0 login=0 >/tmp/f.log 2>&1 && [ "$antes" = "$(sha256sum < /boot/initramfs-$k.img)" ] && [ "$(plymouth-set-default-theme)" = sidera ] && grep -q "^BOOT=1" /etc/sidera/mascote.conf && grep -q "^LOGIN=0" /etc/sidera/mascote.conf'
    mv -f /usr/bin/dracut.ok /usr/bin/dracut
    ok "só a estrela: tema, senha do disco e escolha" '$M boot=0 >/tmp/f.log 2>&1 && tem themes/sidera-estrela/sidera.script$ && grep -q systemd-cryptsetup$ /tmp/l && grep -q "^BOOT=0" /etc/sidera/mascote.conf && [ "$(plymouth-set-default-theme)" = sidera-estrela ]' || cat /tmp/f.log
    ok "login com a estrela, dono e permissão de antes" 'grep -q bloqueio-02-constelacao $G && [ "$(stat -c "%U %a" $G)" = "nobody 640" ]'
    como 'sidera-preparar >/dev/null 2>&1; PYTHONPATH=/usr/libexec/sidera python3 -B -c "import sidera_mascote as m; assert m.so_estrela()"' && ! grep -q "azul-01\|bloqueio-01" /home/nova/.local/state/noctalia/settings.toml && echo "ok    conta nova com a estrela" || { echo "FALHA conta nova com a estrela"; r=1; }
    ok "volta: a Vésper no boot e no login" '$M modo=todo boot=1 login=1 >/tmp/f.log 2>&1 && tem themes/sidera/sidera.script$ && grep -q bloqueio-01 $G' || cat /tmp/f.log ;;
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
