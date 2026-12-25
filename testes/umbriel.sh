#!/bin/bash
{ ls -la /home/liveuser/.cache/umbriel; tail -60 /home/liveuser/.cache/umbriel/*; } >/tmp/r 2>&1
curl -s --data-binary @/tmp/r "http://10.0.2.2:8045/umbriel.txt"
