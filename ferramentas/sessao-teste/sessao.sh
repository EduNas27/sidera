#!/usr/bin/env bash
# Ambiente Sidera completo (Umbriel + Noctalia) sem monitor, com CÓPIAS das configurações: nada da sessão real muda.
# Uso: sessao.sh COMANDO...   (o comando recebe SIDERA_TESTE=<pasta temporária>)
set -euo pipefail
[[ $# -gt 0 ]] || { sed -n 2,3p "$0"; exit 2; }
aqui="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"
cfg="${XDG_CONFIG_HOME:-$HOME/.config}"; est="${XDG_STATE_HOME:-$HOME/.local/state}"
d="$(mktemp -d /tmp/sidera-teste.XXXXXX)"; chmod 700 "$d"; mkdir -p "$d"/{cfg,est/noctalia,cache,rt}; chmod 700 "$d/rt"
for p in "$cfg"/*; do n="$(basename "$p")"; case "$n" in umbriel|noctalia|rofi|kitty|sidera|luciole|wireplumber|mimeapps.list) cp -RL "$p" "$d/cfg/";; *) ln -s "$p" "$d/cfg/$n";; esac; done
dados="${XDG_DATA_HOME:-$HOME/.local/share}"; mkdir "$d/dados"
for p in "$dados"/*; do n="$(basename "$p")"; if [[ $n = luciole || $n = sidera || $n = noctalia ]]; then cp -RL "$p" "$d/dados/"; else ln -s "$p" "$d/dados/$n"; fi; done
cp -L "$est/noctalia/settings.toml" "$d/est/noctalia/" 2>/dev/null || true
export SIDERA_TESTE="$d" SIDERA_SEM_COMMIT=1 PYTHONPATH="$aqui/bin" PYTHONDONTWRITEBYTECODE=1
python3 - "$d" <<'P'
import pathlib, re, sys
d = pathlib.Path(sys.argv[1]); u = d / "cfg/umbriel/sidera.toml"; t = u.read_text()
t = re.sub(r"^autostart\s*=.*$", 'autostart = ["noctalia"]', t, count=1, flags=re.M)
saida = re.search(r"^\[output\.([\w-]+)\]", t, re.M); nome = saida.group(1) if saida else "eDP-1"
u.write_text(t.replace(f"[output.{nome}]", '[output.HEADLESS-1]\nmode = "1920x1080"'))
c = d / "cfg/umbriel/config.toml"; c.write_text(c.read_text().replace("~/.config/umbriel/", f"{d}/cfg/umbriel/"))      # senão ele leria (e rodaria) o de verdade
for c in (d / "cfg/noctalia").glob("*.toml"):      # modelos que gravam na pasta de dados: vão para a cópia
    c.write_text(c.read_text().replace('"~/.local/share/sidera/', f'"{d}/dados/sidera/'))
(d / "cfg/noctalia/99-teste.toml").write_text("[shell]\nsetup_wizard_enabled = false\n")
s = d / "est/noctalia/settings.toml"
if s.exists():
    t = s.read_text().replace(f'"{nome}"', '"HEADLESS-1"').replace(f"@{nome}", "@HEADLESS-1")
    s.write_text(re.sub(r"^(\s*enable_community_templates\s*=).*$", r"\1 false", t, flags=re.M))      # eles gravam no perfil real do navegador
P
real="$XDG_RUNTIME_DIR"
export XDG_CONFIG_HOME="$d/cfg" XDG_STATE_HOME="$d/est" XDG_CACHE_HOME="$d/cache" XDG_DATA_HOME="$d/dados" XDG_RUNTIME_DIR="$d/rt" PIPEWIRE_RUNTIME_DIR="$real"
export WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 GSETTINGS_BACKEND=memory GTK_A11Y=none
unset WAYLAND_DISPLAY DISPLAY UMBRIEL_SOCKET
cat > "$d/dentro.sh" <<'E2'
umbriel > "$SIDERA_TESTE/umbriel.log" 2>&1 & u=$!
trap 'kill $u 2>/dev/null; wait $u 2>/dev/null || true' EXIT
for _ in $(seq 80); do s="$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -name 'wayland-*' ! -name '*.lock' -printf '%f\n' | head -1)"; [[ $s ]] && break; sleep .1; done
[[ $s ]] || { tail -20 "$SIDERA_TESTE/umbriel.log" >&2; exit 1; }
export WAYLAND_DISPLAY="$s"
UMBRIEL_SOCKET="$(find "$XDG_RUNTIME_DIR" -maxdepth 1 -name 'umbriel-*.sock' | head -1)"; export UMBRIEL_SOCKET
for _ in $(seq 60); do noctalia msg config-get bar.default.thickness >/dev/null 2>&1 && break; sleep .2; done
sleep 1.5
"$@"
E2
# O Noctalia de teste avisa o logind de verdade quando trava a tela: no fim, a marca volta ao que era.
marca="$(loginctl show-session auto -p LockedHint --value 2>/dev/null || true)"
rc=0; dbus-run-session -- bash "$d/dentro.sh" "$@" || rc=$?
if [[ $marca = no && "$(loginctl show-session auto -p LockedHint --value)" = yes ]]; then
    busctl call org.freedesktop.login1 /org/freedesktop/login1/session/auto org.freedesktop.login1.Session SetLockedHint b false || true
fi
for _ in 1 2 3 4 5; do rm -rf -- "$d" 2>/dev/null && break; sleep .4; done      # um serviço da sessão ainda pode estar gravando
[ ! -e "$d" ] || echo "sobrou: $d" >&2
exit $rc
