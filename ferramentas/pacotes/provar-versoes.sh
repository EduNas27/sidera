#!/usr/bin/env bash
# Num contêiner sem internet, com systemd, D-Bus e dnf de verdade e pacotes de mentira:
#   1. o ligar.sh põe o serviço num Fedora sem o pacote do Sidera, e o desligar tira tudo;
#   2. escolher a versão do Sidera, mais antiga e mais nova, entrando ao reiniciar.
# Uso: provar-versoes.sh      Imagem: localhost/sidera-prova:150 (ver provar.sh)
set -euo pipefail
raiz="$(cd "$(dirname "$0")/../.." && pwd)"
if [ "${1:-}" != dentro ]; then
    t="$(mktemp -d -p /var/tmp)"; c="sidera-versoes-$$"; trap 'podman rm -f -t 0 "$c" >/dev/null 2>&1 || true; rm -rf "$t"' EXIT
    mkdir -p "$t"/{repo,at}; cp "$raiz"/sistema/atualizacoes/* "$t/at/"; cp "$0" "$t/prova.sh"
    podman run --rm --network=none --security-opt label=disable -v "$t:/t" localhost/sidera-montagem:45-3 bash -euc '
        for v in 1.5 1.5.1 1.10; do for n in sidera sidera-app sidera-boot; do
            r="Requires: sidera-boot = $v"; [ $n = sidera ] && r="Requires: sidera-app = $v, sidera-boot = $v"; [ $n = sidera-boot ] && r=
            printf "%s\n" "Name: $n" "Version: $v" "Release: 1%{?dist}" "Summary: prova" "License: MIT" "BuildArch: noarch" "$r" "%description" prova "%install" "install -d %{buildroot}/usr/share/prova; echo $v > %{buildroot}/usr/share/prova/$n" "%files" "/usr/share/prova/$n" > /tmp/$n-$v.spec
            rpmbuild -bb --define "_topdir /tmp/$n-$v" --define "_rpmdir /t/repo" /tmp/$n-$v.spec >/dev/null 2>&1 & done; done; wait
        createrepo_c -q /t/repo'
    podman run -d --name "$c" --systemd=always --network=none --security-opt label=disable -v "$t:/t:ro" localhost/sidera-prova:150 /sbin/init > /dev/null; sleep 3
    log="$(mktemp)"
    podman exec "$c" bash /t/prova.sh dentro antes 2>&1 | tee -a "$log" || true     # o reinício derruba este comando
    # reiniciar desliga o contêiner; ao ligar, o systemd instala o que estava pronto e desliga de novo; na terceira vez, abre normal
    for n in 1 2; do
        for _ in $(seq 60); do [ "$(podman inspect -f '{{.State.Running}}' "$c")" = true ] || break; sleep .5; done
        [ "$(podman inspect -f '{{.State.Running}}' "$c")" = true ] && { echo "FALHA o computador não reiniciou ($n)"; podman exec "$c" journalctl -b --no-pager -n 25; break; }
        podman start "$c" > /dev/null; sleep 2
    done
    podman exec "$c" bash /t/prova.sh dentro depois 2>&1 | tee -a "$log"
    n=$(grep -c '^FALHA' "$log" || true); echo "$n falhas"; rm "$log"; [ "$n" = 0 ]; exit
fi
set +e
ch() { busctl call --json=short --timeout=5min org.sidera.Atualizacoes1 /org/sidera/Atualizacoes1 org.sidera.Atualizacoes1 "$@" 2>&1 | python3 -c 'import json,sys; t=sys.stdin.read()
try: print(json.loads(t)["data"][0])
except Exception: print(json.dumps({"erro": t}))'; }
j() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }
ok() { if eval "$2"; then echo "ok    $1"; else echo "FALHA $1"; [ -z "${3:-}" ] || eval "$3"; fi; }
v() { rpm -q --qf '%{VERSION}' "$1"; }
espera() { for _ in $(seq 60); do [ "$(ch Estado | j 'd.get("fase")')" = "" ] && return; sleep .5; done; }
if [ "$2" = antes ]; then
    # o polkit da imagem não sobe sem as proteções do systemd, que o contêiner não dá: a mesma coisa, sem elas
    printf '[Unit]\nDescription=p\n[Service]\nType=dbus\nBusName=org.freedesktop.PolicyKit1\nExecStart=/usr/lib/polkit-1/polkitd --no-debug\n' > /etc/systemd/system/polkit.service
    systemctl daemon-reload; systemctl reset-failed; systemctl start polkit
    rpm -e --nodeps $(rpm -qa 'sidera*'); rm -rf /usr/libexec/sidera /var/lib/sidera
    ok "sem o pacote, não há serviço" '[ "$(ch Estado | j "\"erro\" in d")" = True ]'
    bash /t/at/ligar.sh > /tmp/l 2>&1; ok "liga" '[ $? = 0 ] && [ "$(ch Estado | j "d[\"versao\"]")" = 45 ]' 'cat /tmp/l; ch Estado'
    ok "fica ligado ao reiniciar" 'systemctl is-enabled -q sidera-atualizacoes.timer sidera-atualizacoes-reinicio.service && systemctl is-active -q sidera-atualizacoes.timer'
    useradd -m ana
    ok "conta comum, de fora, não instala" '[ "$(runuser -u ana -- busctl call --json=short org.sidera.Atualizacoes1 /org/sidera/Atualizacoes1 org.sidera.Atualizacoes1 TrocarVersao s x 2>&1 | grep -c sem_permissao)" = 1 ] && systemctl is-active -q polkit'
    bash /t/at/ligar.sh desligar > /tmp/l 2>&1; ok "desliga sem deixar nada" '[ -z "$(find /usr /etc /var/lib -name "*sidera-atual*" -o -name "org.sidera.[Aa]tualizacoes*" -o -name "sidera_pontos*" | grep -v __pycache__)" ]' 'find /usr /etc /var/lib -name "*sidera-atual*" -o -name "org.sidera.[Aa]tualizacoes*"'
    bash /t/at/ligar.sh > /tmp/l 2>&1
    rm -f /etc/yum.repos.d/* /usr/share/dnf5/repos.d/*; printf '[sidera]\nname=prova\nbaseurl=file:///t/repo\ngpgcheck=0\nenabled=1\n' > /etc/yum.repos.d/sidera.repo
    dnf5 -y install sidera-1.5.1 > /tmp/l 2>&1; [ "$(v sidera-app)" = 1.5.1 ] || { echo "FALHA preparo"; tail /tmp/l; }
    ok "com o pacote, o ligar.sh não mexe" '! bash /t/at/ligar.sh >/dev/null 2>&1'
    ch Versoes > /tmp/v
    ok "versões em ordem: 1.10 é a mais nova" '[ "$(j "[(x[\"versao\"],x[\"mais_nova\"],x[\"ultima\"]) for x in d[\"versoes\"]]" < /tmp/v)" = "[('"'1.10', True, True), ('1.5.1', False, False), ('1.5', False, False)"']" ]' 'cat /tmp/v'
    id() { j "next(x['id'] for x in d['versoes'] if x['versao']=='$1')" < /tmp/v; }
    ok "versão inventada é recusada" 'ch TrocarVersao s "9.9-1; rm" | grep -q versao_sumiu'
    ch TrocarVersao s "$(id 1.5)" > /tmp/l; espera
    ok "antiga: baixada, e nada mudou ainda" '[ "$(ch Estado | j "d[\"preparado\"]")" = 45 ] && [ "$(v sidera)" = 1.5.1 ]' 'cat /tmp/l; ch Estado; cat /run/sidera/atualizar.log'
    ok "a linha Sidera fica desligada" '[ "$(ch Estado | j "d[\"config\"][\"sidera\"]")" = desligada ]'
    ok "outra troca espera a primeira" 'ch TrocarVersao s "$(id 1.10)" | grep -q ja_baixado'
    ch Descartar > /tmp/l; ok "descartar religa a linha" '[ "$(ch Estado | j "d[\"config\"][\"sidera\"], d[\"preparado\"]")" = "avisar 0" ] || [ "$(ch Estado | j "(d[\"config\"][\"sidera\"], d[\"preparado\"])")" = "('"'avisar', 0"')" ]' 'cat /tmp/l; ch Estado'
    ch TrocarVersao s "$(id 1.5)" > /tmp/l; espera; ch Reiniciar > /tmp/l; sleep 2
else
    for _ in $(seq 20); do systemctl is-system-running 2>/dev/null | grep -q "running\|degraded" && break; sleep 1; done; systemctl start polkit
    ok "ao reiniciar, a 1.5 entrou inteira" '[ "$(v sidera) $(v sidera-app) $(v sidera-boot)" = "1.5 1.5 1.5" ]' 'rpm -qa "sidera*"; ch Estado'
    ch Procurar b true > /tmp/l
    ok "sem dizer que falhou, e a linha continua desligada" '[ "$(ch Estado | j "(d[\"config\"][\"sidera\"], \"falha\" in (d[\"ultimo\"] or {}))")" = "('"'desligada', False"')" ]' 'ch Estado'
    ch Versoes > /tmp/v; ch TrocarVersao s "$(j "d['versoes'][0]['id']" < /tmp/v)" > /tmp/l; espera
    ok "ir para a última religa a linha e deixa a 1.10 pronta" '[ "$(ch Estado | j "(d[\"config\"][\"sidera\"], d[\"preparado\"])")" = "('"'avisar', 45"')" ]' 'cat /tmp/l; ch Estado'
fi
exit 0
