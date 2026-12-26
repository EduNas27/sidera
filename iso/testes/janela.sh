#!/bin/bash
# Na live: por que a janela do instalador gráfico não abriu. Uso: sudo bash janela.sh <nome>
{ date; journalctl -b --no-pager -o short-precise | grep -vE "avc:|kmscon|Modules\.|DEBUG|dbus-daemon" | grep -iE "webui|liveinst|firefox|cockpit|pkexec|xhost|slitherer|runuser|su\[|anaconda|systemd-coredump|timeout|noctalia|umbriel" | tail -70 | cut -c1-260; coredumpctl list --no-pager 2>&1 | tail -5; ls -la /tmp /run/anaconda /run/user/1000 2>&1 | head -60; } > /tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/janela-$1.txt"
