#!/bin/bash
{ date; ps -eo user:10,pid,etimes,pcpu,cmd --sort=-pcpu | head -14 | cut -c1-150; echo "-- journal"; journalctl -b --no-pager | grep -iE "umbriel|greetd|noctalia|wlroots|session-|coredump" | grep -v "avc:" | tail -40 | cut -c1-220; coredumpctl list --no-pager 2>&1 | tail -5; ls -l /dev/dri; ls -la /home/liveuser/.local/state /home/liveuser/.cache; tail -30 /home/liveuser/.local/state/umbriel/*.log /home/liveuser/.cache/umbriel/*.log 2>/dev/null; journalctl -b -u udisks2 --no-pager | tail -6; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/sessao-$1.txt"
