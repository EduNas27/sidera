#!/usr/bin/env bash
# Mede o equalizador num PipeWire à parte, com duas saídas de mentira (caixa e fone). O som do computador não é tocado.
set -euo pipefail
aqui="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
d="$(mktemp -d /tmp/sidera-som.XXXXXX)"; chmod 700 "$d"; mkdir -p "$d"/{rt,cfg/pipewire/pipewire.conf.d,cfg/wireplumber/wireplumber.conf.d,est}; chmod 700 "$d/rt"
trap 'rm -rf -- "$d"' EXIT
cat > "$d/cfg/wireplumber/wireplumber.conf.d/teste.conf" <<'C'
wireplumber.profiles = { main = { hardware.audio = disabled hardware.bluetooth = disabled hardware.video-capture = disabled } }
C
cat > "$d/cfg/pipewire/pipewire.conf.d/teste.conf" <<'C'
context.objects = [
  { factory = adapter args = { factory.name = support.null-audio-sink node.name = caixa media.class = Audio/Sink audio.position = [ FL FR ] priority.session = 1000 monitor.channel-volumes = true } }
  { factory = adapter args = { factory.name = support.null-audio-sink node.name = fone media.class = Audio/Sink audio.position = [ FL FR ] priority.session = 900 monitor.channel-volumes = true } }
]
C
export XDG_RUNTIME_DIR="$d/rt" XDG_CONFIG_HOME="$d/cfg" XDG_STATE_HOME="$d/est" SIDERA_SOM_DIRETO=1 PYTHONDONTWRITEBYTECODE=1
unset PIPEWIRE_RUNTIME_DIR PIPEWIRE_REMOTE PULSE_SERVER WAYLAND_DISPLAY DISPLAY
dbus-run-session -- bash -c 'pipewire >"$1/pw.log" 2>&1 & a=$!; sleep .7; wireplumber >"$1/wp.log" 2>&1 & b=$!; trap "kill $b $a 2>/dev/null" EXIT; sleep 1.5; python3 "$2/som.py" "$1" || { tail -5 "$1"/*.log; exit 1; }' _ "$d" "$aqui"
