#!/usr/bin/bash
# Liga, num Fedora, o serviço de atualizações para quem usa o Sidera pela pasta clonada. Roda como root (o app chama pelo pkexec).
#   ligar.sh            copia o serviço para os mesmos lugares do pacote e o inicia; rodar de novo atualiza
#   ligar.sh desligar   tira tudo o que foi posto
# No Sidera instalado por RPM não faz nada: lá, quem cuida destes arquivos é o pacote, que também os assume se for instalado depois.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin LC_ALL=C.UTF-8
A="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
[ "$(id -u)" -eq 0 ] || { echo "precisa de administrador" >&2; exit 1; }
! rpm -q sidera-app >/dev/null 2>&1 || { echo "o pacote do Sidera já traz este serviço" >&2; exit 1; }
P=/usr/libexec/sidera U=/usr/lib/systemd/system S=/usr/share
ARQS=("755 sidera-atualizador $P" "644 sidera_pontos.py $P"
    "644 sidera-atualizador.service $U" "644 sidera-atualizacoes.service $U" "644 sidera-atualizacoes.timer $U" "644 sidera-atualizacoes-reinicio.service $U"
    "644 org.sidera.Atualizacoes1.conf $S/dbus-1/system.d" "644 org.sidera.atualizacoes.policy $S/polkit-1/actions"
    "644 org.sidera.atualizacoes.rules $S/polkit-1/rules.d" "644 org.sidera.Atualizacoes1.service $S/dbus-1/system-services")
vivo() { [ -d /run/systemd/system ]; }
if [ "${1:-}" = desligar ]; then
    if [ -x $P/sidera-atualizador ]; then $P/sidera-atualizador limpar-pontos || true; fi
    ! vivo || systemctl disable --now sidera-atualizacoes.timer sidera-atualizacoes-reinicio.service || true
    ! vivo || systemctl stop sidera-atualizador.service || true
    for x in "${ARQS[@]}"; do read -r _ n d <<< "$x"; rm -f "$d/$n"; done
    rmdir $P 2>/dev/null || true
    rm -rf /var/lib/sidera/atualizacoes /var/lib/sidera/pontos
    ! vivo || systemctl daemon-reload
    exit 0
fi
command -v dnf5 >/dev/null && [ ! -e /run/ostree-booted ] || { echo "este serviço é para o Fedora com dnf" >&2; exit 1; }
deps=(python3-libdnf5 python3-gobject-base python3-rpm btrfs-progs grubby)
rpm -q --quiet "${deps[@]}" || dnf5 -y install "${deps[@]}"
for x in "${ARQS[@]}"; do [ -f "$A/$(cut -d' ' -f2 <<< "$x")" ] || { echo "falta $x" >&2; exit 1; }; done
novos=()
for x in "${ARQS[@]}"; do                                   # o do D-Bus é o último: é por ele que o app sabe que está pronto
    read -r m n d <<< "$x"
    install -D -o root -g root -m "$m" "$A/$n" "$d/$n"; novos+=("$d/$n")
done
install -d -m 755 /var/lib/sidera /var/lib/sidera/atualizacoes
! command -v restorecon >/dev/null || restorecon -F $P "${novos[@]}" /var/lib/sidera /var/lib/sidera/atualizacoes || true
vivo || exit 0
systemctl daemon-reload
busctl call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig >/dev/null || true
systemctl enable sidera-atualizacoes-reinicio.service sidera-atualizacoes.timer
systemctl start sidera-atualizacoes-reinicio.service sidera-atualizacoes.timer
# o serviço antigo sai sozinho quando fica sem uso; com uma atualização em andamento, não se mexe nele
