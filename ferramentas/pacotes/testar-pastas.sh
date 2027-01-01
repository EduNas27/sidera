#!/usr/bin/env bash
# Prova: com Projetos e Downloads movidos e renomeados, os apps do Sidera abrem. Roda DENTRO de um Fedora de teste com os pacotes, como usuário comum.
# Uso: testar-pastas.sh [pasta das fotos]      Precisa da placa de vídeo: podman run --device /dev/dri …
[ -e /run/.containerenv ] || { echo "só dentro de um contêiner de teste" >&2; exit 2; }
fotos="${1:-/tmp}"; cd "$HOME" || exit 1; falhas=0
mkdir -p Projetos/meu Downloads; echo x > Projetos/meu/a; sidera-preparar > p.log 2>&1
baixa="$(xdg-user-dir DOWNLOAD)"; mkdir -p "$baixa" Guardados; mv Projetos Guardados/Obras; mv "$baixa" Guardados/Baixados
export XDG_RUNTIME_DIR="$HOME/rt" WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 GTK_A11Y=none; mkdir -pm700 "$XDG_RUNTIME_DIR"
cat > dentro.sh <<'D'
umbriel > umbriel.log 2>&1 & for _ in $(seq 60); do s=$(cd "$XDG_RUNTIME_DIR" && ls -d wayland-* 2>/dev/null | grep -v lock | head -1); [ -n "$s" ] && break; sleep .2; done
[ -n "$s" ] || { echo "FALHA a sessão não abriu"; tail -5 umbriel.log; exit 1; }; export WAYLAND_DISPLAY=$s; sleep 4; r=0
abre() { n=$1; shift; "$@" > "$n.log" 2>&1 & p=$!; sleep 7; if kill -0 $p 2>/dev/null && ! grep -qE "Traceback|ModuleNotFound|cannot open shared object" "$n.log"; then echo "ok    $n abre"; else echo "FALHA $n"; tail -4 "$n.log"; r=1; fi; grim "$FOTOS/$n.png" 2>/dev/null; kill $p 2>/dev/null; sleep .5; }
abre sidera-app sidera-app; abre constelacao constelacao; abre galeria sidera-galeria; abre musica env XDG_SESSION_TYPE=wayland sidera-musica --no-sandbox
timeout 20 constelacao --help >/dev/null 2>&1 && echo "ok    constelacao no terminal"
exit $r
D
FOTOS="$fotos" dbus-run-session -- bash dentro.sh || falhas=1
exit $falhas
