#!/bin/bash
# No sistema instalado: modo de abertura (gráfico ou texto), opções de boot e portas abertas. Uso: sudo bash alvo.sh <nome>
{ date; systemctl get-default; ls -l /etc/systemd/system/default.target; cat /proc/cmdline; cat /etc/default/grub; systemctl is-enabled greetd sshd firewalld; ss -tlnp; firewall-cmd --get-default-zone; firewall-cmd --list-all; cat /etc/greetd/config.toml; cat /etc/vconsole.conf /etc/locale.conf; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/alvo-$1.txt"
