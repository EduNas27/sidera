#!/bin/bash
# Prova da correção: mais tempo para o Umbriel iniciar
mkdir -p /etc/systemd/user/umbriel.service.d; printf '[Service]\nTimeoutStartSec=600\n' > /etc/systemd/user/umbriel.service.d/10-sidera.conf
systemctl --user -M liveuser@ daemon-reload; rm -f /run/greetd.run; systemctl restart greetd
