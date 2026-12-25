#!/bin/bash
{ systemctl get-default; systemctl status greetd --no-pager -l | head -20; journalctl -b -u greetd -u livesys --no-pager | tail -30; cat /etc/greetd/config.toml; ls -lZ /etc/greetd /var/lib/noctalia-greeter; journalctl -b --no-pager | grep "avc:  denied" | sed 's/.*denied//' | sort | uniq -c | sort -rn | head; id greetd; systemctl list-jobs --no-pager | head; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/login-$1.txt"
