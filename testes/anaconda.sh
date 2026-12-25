#!/bin/bash
{ date; ps -eo etimes,pcpu,pmem,stat,cmd | grep -E "anaconda|firefox|cockpit" | grep -v grep | cut -c1-140; free -m; echo; tail -25 /tmp/anaconda.log; echo "-- dbus"; tail -15 /tmp/dbus.log; echo "-- journal"; journalctl -b --no-pager | grep -iE "anaconda|oom|killed" | grep -v "avc:\|audit" | tail -25 | cut -c1-220; journalctl -b --no-pager | grep "avc:  denied" | grep -v kmscon | tail -5; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/anaconda-$1.txt"
