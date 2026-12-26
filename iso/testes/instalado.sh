#!/bin/bash
# Dentro do sistema instalado (usuário teste): conferência completa. Uso: sudo bash instalado.sh <nome>
U=teste; H=/home/$U
ok() { if eval "$2" >/dev/null 2>&1; then echo "ok    $1"; else echo "FALHA $1"; fi; }
{
echo "== $1 $(date)"; . /etc/os-release; echo "$PRETTY_NAME · $([ -d /sys/firmware/efi ] && echo UEFI || echo 'sem UEFI') · $(mokutil --sb-state 2>&1 | head -1)"
ok "identidade Sidera" '[ "$ID" = sidera ] && grep -q "^Sidera" /etc/system-release'
ok "nenhum pacote de marca do Fedora" '[ -z "$(rpm -qa "fedora-logos*" "fedora-release*" "generic-*")" ]'
ok "SELinux ativo" '[ "$(getenforce)" = Enforcing ]'
ok "raiz em Btrfs com subvolumes" 'findmnt -no FSTYPE,OPTIONS / | grep "btrfs.*subvol="'
ok "home em subvolume próprio" 'findmnt -no OPTIONS /home | grep subvol='
ok "tela de login ligada" 'systemctl is-active greetd'
ok "conta usa zsh" 'getent passwd $U | grep -q zsh'
ok "conta preparada" '[ -e $H/.config/sidera/instalacao.conf ]'
ok "Umbriel aberto" 'pgrep -u $U -x umbriel'
ok "Noctalia aberto" 'pgrep -u $U -x noctalia'
ok "cofre de senhas criado no login" '[ -e $H/.local/share/keyrings/login.keyring ]'
ok "nenhum pedido de senha do cofre" '! pgrep -f gcr-prompter'
ok "nada da live sobrou" '! id liveuser && ! grep -q initial_session /etc/greetd/config.toml'
ok "Bazaar e Flathub" 'flatpak list --system --app | grep -q Bazaar && flatpak remotes --system | grep -q flathub'
for p in firefox kitty luciole loupe showtime papers gnome-calculator gnome-system-monitor libreoffice-writer vesktop qbittorrent sidera-musica; do ok "programa: $p" "rpm -q $p"; done
ok "abre no modo gráfico" '[ "$(systemctl get-default)" = graphical.target ]'
ok "teclado do terminal e do login" 'grep -q "^XKBLAYOUT=" /etc/vconsole.conf'
ok "acesso remoto (SSH) desligado" '! systemctl is-enabled sshd.service && ! ss -tln | grep -q ":22 "'
ok "repositório local da ISO não ficou" '! grep -rqs sidera-local /etc/yum.repos.d /usr/share/dnf5/repos.d'
ok "dnf entende a versão 45" 'dnf -q repolist | grep -qi "fedora"'
echo "-- disco"; lsblk -o NAME,FSTYPE,SIZE,MOUNTPOINTS; df -h / | tail -1
echo "-- boot"; grubby --info=DEFAULT | grep -E "title|args"; command -v efibootmgr >/dev/null && efibootmgr 2>/dev/null | head -8
echo "-- falhas"; systemctl --failed --no-legend --plain
echo "-- SELinux negou"; journalctl -b --no-pager | grep "avc:  denied" | sed 's/.*denied//;s/pid=[0-9]*//;s/ino=[0-9]*//' | sort | uniq -c | sort -rn | head -6
} > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/instalado-$1.txt"
