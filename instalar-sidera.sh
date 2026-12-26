#!/usr/bin/env bash
# Sidera — instalação completa num Fedora limpo, de uma vez (o repositório é privado: o gh faz o login):
#   sudo dnf install -y git gh && gh auth login
#   gh repo clone EduNas27/sidera ~/sidera && ~/sidera/instalar-sidera.sh
#
# Faz, nesta ordem: snapshot do snapper (antes de tudo), repositórios (RPM Fusion free e nonfree,
# Terra, Flathub sem filtro), atualização do sistema, codecs (ffmpeg completo) e driver de vídeo,
# todas as dependências (dnf, flatpak, pip só se faltar algum módulo),
# e então o ./instalar.sh sem perguntas (Noctalia, Umbriel, Noctalia Greeter, app Sidera + TUI,
# configs, fontes, temas, rofi, tela de boot), o ajudante root/polkit do app e o app de música (AppImage do
# Release do GitHub, com atalho no menu). Pode rodar de novo: o que já existe é pulado.
# Registro em ~/.local/state/sidera/instalar-<data>.log. No fim: o que precisa de ação manual.
# Nada de BIOS/firmware.
#
# Uso: ./instalar-sidera.sh [--dry-run] [--sem-greeter] [--sem-musica] [--sem-atualizar] [--sem-boot]
set -uo pipefail

R="$(cd "$(dirname "$0")" && pwd)"
LOGDIR="${XDG_STATE_HOME:-$HOME/.local/state}/sidera"
LOG="$LOGDIR/instalar-$(date +%Y-%m-%d-%H%M%S).log"
REPO_GH="EduNas27/sidera"
MUSICA_TAG="musica-v1.2.0"
MUSICA_ARQ="Sidera-Musica-1.2.0-x86_64.AppImage"
MUSICA_DIR="$HOME/.local/opt/sidera-musica"
DRY=false; GREETER=--greeter; MUSICA=true; ATUALIZAR=true; BOOT=true
for a in "$@"; do
    case "$a" in
        --dry-run) DRY=true ;;
        --sem-greeter) GREETER=--sem-greeter ;;
        --sem-musica) MUSICA=false ;;
        --sem-atualizar) ATUALIZAR=false ;;
        --sem-boot) BOOT=false ;;
        -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "opção desconhecida: $a (veja --help)" >&2; exit 2 ;;
    esac
done

mkdir -p "$LOGDIR"
exec > >(tee -a "$LOG") 2>&1

aviso() { printf '\n\033[1;34m✦ %s\033[0m\n' "$*"; }
info()  { printf '  %s\n' "$*"; }
faz()   { if $DRY; then printf '  [dry-run]'; printf ' %q' "$@"; echo; else "$@"; fi; }
tem()   { command -v "$1" >/dev/null 2>&1; }
MANUAL=()

# ------------------------------------------------------------------ conferências
# shellcheck disable=SC1091
. /etc/os-release
[ "${ID:-}" = fedora ] || { echo "Este instalador é para o Fedora (outras distros: ./instalar.sh)." >&2; exit 1; }
[ "$(id -u)" -ne 0 ] || { echo "Rode como o seu usuário (o sudo é pedido quando precisar)." >&2; exit 1; }
aviso "Sidera — instalação completa (Fedora $(rpm -E %fedora)). Registro: $LOG"
$DRY || sudo -v || { echo "sem sudo, não dá para continuar" >&2; exit 1; }
# mantém o sudo vivo enquanto o script roda
$DRY || { while sleep 50; do sudo -n true 2>/dev/null || exit; kill -0 $$ 2>/dev/null || exit; done & }

# ------------------------------------------------------------------ 1. snapshot antes
aviso "Snapshot antes de mexer"
if [ "$(findmnt -no FSTYPE / 2>/dev/null)" = btrfs ]; then
    tem snapper || faz sudo dnf install -y snapper libdnf5-plugin-actions
    snapper list-configs 2>/dev/null | grep '^root ' >/dev/null || faz sudo snapper -c root create-config /
    if [ "$(findmnt -no FSTYPE /home 2>/dev/null)" = btrfs ]; then
        snapper list-configs 2>/dev/null | grep '^home ' >/dev/null || faz sudo snapper -c home create-config /home
    fi
    for c in root home; do
        snapper list-configs 2>/dev/null | grep "^$c " >/dev/null || $DRY || continue
        faz sudo snapper -c "$c" create -d "Sidera: antes do instalar-sidera.sh" && { $DRY || info "$c: snapshot criado"; }
    done
else
    info "a raiz não é Btrfs: sem snapshot (o instalar.sh faz backup das configs em ~/backup-sidera-<data>)"
fi

# ------------------------------------------------------------------ 2. repositórios
aviso "Repositórios: RPM Fusion, Terra e Flathub"
habilitado() { dnf repolist --enabled 2>/dev/null | grep "^$1[[:space:]]" >/dev/null; }
v="$(rpm -E %fedora)"
for t in free nonfree; do
    if habilitado "rpmfusion-$t"; then info "RPM Fusion $t: já habilitado"
    else faz sudo dnf install -y "https://mirrors.rpmfusion.org/$t/fedora/rpmfusion-$t-release-$v.noarch.rpm"; fi
done
if habilitado terra; then info "Terra: já habilitado"
else
    # shellcheck disable=SC2016  # $releasever é do dnf
    faz sudo dnf install -y --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
fi
tem flatpak || faz sudo dnf install -y flatpak
faz sudo flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
faz sudo flatpak remote-modify --no-filter --enable flathub

# ------------------------------------------------------------------ 2b. sistema atualizado, codecs e vídeo
# Atualizar antes evita conflito de versão (o driver de vídeo do RPM Fusion puxa o mesa junto).
if $ATUALIZAR; then
    aviso "Atualizando o sistema (dnf upgrade)"
    faz sudo dnf upgrade --refresh -y || MANUAL+=("dnf upgrade falhou: rode 'sudo dnf upgrade --refresh' e de novo este script")
fi
aviso "Codecs e driver de vídeo (RPM Fusion)"
# ffmpeg-free (Fedora) não decodifica H.264/HEVC: miniaturas de vídeo no Luciole e gravação. Troca, não install.
if rpm -q ffmpeg >/dev/null 2>&1; then info "ffmpeg completo: já instalado"
elif rpm -q ffmpeg-free >/dev/null 2>&1; then faz sudo dnf swap -y ffmpeg-free ffmpeg --allowerasing || MANUAL+=("ffmpeg completo: sudo dnf swap ffmpeg-free ffmpeg --allowerasing")
else faz sudo dnf install -y ffmpeg || MANUAL+=("ffmpeg (RPM Fusion)"); fi
# Intel: o Workstation traz libva-intel-media-driver, que conflita com o intel-media-driver (com H.264).
for f in /sys/class/drm/card[0-9]/device/vendor; do
    [ "$(cat "$f" 2>/dev/null)" = 0x8086 ] || continue
    if rpm -q libva-intel-media-driver >/dev/null 2>&1 && ! rpm -q intel-media-driver >/dev/null 2>&1; then
        faz sudo dnf swap -y libva-intel-media-driver intel-media-driver --allowerasing \
            || MANUAL+=("driver de vídeo Intel: sudo dnf swap libva-intel-media-driver intel-media-driver")
    else info "Intel: driver de vídeo ok"; fi
    break
done
# AMD: mesa-va-drivers-freeworld vem pelo pacotes.conf (install comum, não conflita).

# ------------------------------------------------------------------ 3. dependências extras
# (as do tema estão no pacotes.conf e vão pelo instalar.sh; estas são do instalador completo,
# do Sobre o sistema e do app de música)
aviso "Dependências extras (dnf)"
EXTRAS=(git gh dmidecode pciutils usbutils NetworkManager bluez gnome-software fuse-libs polkit python3-pip desktop-file-utils)
FALTA=()
for p in "${EXTRAS[@]}"; do rpm -q --whatprovides "$p" >/dev/null 2>&1 || FALTA+=("$p"); done
if [ "${#FALTA[@]}" -gt 0 ]; then faz sudo dnf install -y "${FALTA[@]}" || MANUAL+=("dnf install ${FALTA[*]}")
else info "todas presentes"; fi

# ------------------------------------------------------------------ 4. o tema inteiro (instalar.sh)
aviso "Tema, Noctalia, Umbriel, greeter, app + TUI, configs, fontes, rofi (./instalar.sh)"
ARGS=(--externos --sim "$GREETER")
$DRY && ARGS+=(--dry-run)
$BOOT || ARGS+=(--sem-boot)
if ! "$R/instalar.sh" "${ARGS[@]}"; then MANUAL+=("o ./instalar.sh terminou com erro: veja o registro $LOG"); fi

# ------------------------------------------------------------------ 5. módulos Python (pip só se faltar)
aviso "Módulos Python do app e da TUI"
for par in "textual:textual" "PIL:pillow" "gi:PyGObject" "cairo:pycairo"; do
    mod="${par%%:*}"; pip_nome="${par#*:}"
    if python3 -c "import $mod" 2>/dev/null; then info "$mod: ok"
    else faz python3 -m pip install --user "$pip_nome" || MANUAL+=("módulo Python $mod (pip install --user $pip_nome)"); fi
done

# ------------------------------------------------------------------ 6. ajudante root/polkit
aviso "Ajudante root do app (digital, contas, nº de série e memória no Sobre o sistema)"
A=/usr/local/libexec/sidera-digital-root P=/usr/share/polkit-1/actions/org.sidera.digital.policy
if cmp -s "$R/sistema/sidera-digital-root" "$A" && cmp -s "$R/sistema/org.sidera.digital.policy" "$P"; then
    info "já instalado e igual ao do repositório"
else
    faz sudo install -D -o root -g root -m 755 "$R/sistema/sidera-digital-root" "$A"
    faz sudo install -D -o root -g root -m 644 "$R/sistema/org.sidera.digital.policy" "$P"
    tem restorecon && faz sudo restorecon "$A" "$P"
fi

# ------------------------------------------------------------------ 7. app de música (AppImage do Release)
baixa_musica() {   # baixa o asset do Release (repositório privado: gh ou o token do git)
    local destino="$1" tmp; tmp="$(mktemp -d)"
    if tem gh && gh auth status >/dev/null 2>&1; then
        gh release download "$MUSICA_TAG" -R "$REPO_GH" -p "$MUSICA_ARQ" -D "$tmp" && mv "$tmp/$MUSICA_ARQ" "$destino" && return 0
    fi
    local token id
    token="$(printf 'protocol=https\nhost=github.com\n\n' | GIT_TERMINAL_PROMPT=0 git credential fill 2>/dev/null | sed -n 's/^password=//p')"
    [ -n "$token" ] || { rm -rf "$tmp"; return 1; }
    id="$(curl -fsSL -H "Authorization: token $token" "https://api.github.com/repos/$REPO_GH/releases/tags/$MUSICA_TAG" \
          | python3 -c "import json,sys; print(next(a['id'] for a in json.load(sys.stdin)['assets'] if a['name']=='$MUSICA_ARQ'))")" \
        || { rm -rf "$tmp"; return 1; }
    curl -fL --progress-bar -H "Authorization: token $token" -H "Accept: application/octet-stream" \
        -o "$tmp/$MUSICA_ARQ" "https://api.github.com/repos/$REPO_GH/releases/assets/$id" && mv "$tmp/$MUSICA_ARQ" "$destino"
    local ok=$?; rm -rf "$tmp"; return $ok
}
if $MUSICA; then
    aviso "App de música (Sidera Música, AppImage)"
    if [ -x "$MUSICA_DIR/$MUSICA_ARQ" ]; then info "já instalado: $MUSICA_ARQ"
    elif $DRY; then info "[dry-run] baixaria $MUSICA_ARQ do Release $MUSICA_TAG para $MUSICA_DIR"
    else
        mkdir -p "$MUSICA_DIR"
        if baixa_musica "$MUSICA_DIR/$MUSICA_ARQ"; then chmod +x "$MUSICA_DIR/$MUSICA_ARQ"; info "baixado do Release $MUSICA_TAG"
        else MANUAL+=("app de música: não consegui baixar do Release $MUSICA_TAG (repositório privado: rode 'gh auth login' e de novo este script)"); fi
    fi
    if [ -x "$MUSICA_DIR/$MUSICA_ARQ" ] || $DRY; then
        faz ln -sfn "$MUSICA_ARQ" "$MUSICA_DIR/Sidera-Musica.AppImage"
        D="$HOME/.local/share/applications/sidera-musica.desktop"
        $DRY || cat > "$D" <<EOF
[Desktop Entry]
Type=Application
Name=Sidera Música
Comment=Player de música do Sidera
Exec=$MUSICA_DIR/Sidera-Musica.AppImage %U
Icon=multimedia-audio-player
Terminal=false
Categories=AudioVideo;Audio;Player;
EOF
        $DRY || { tem update-desktop-database && update-desktop-database "$HOME/.local/share/applications" >/dev/null 2>&1; }
        info "atalho no menu: Sidera Música"
    fi
fi

# ------------------------------------------------------------------ 8. o que fica para você
aviso "Ação manual"
if [ -d /sys/class/fingerprint ] || { tem lsusb && lsusb | grep -iE 'fingerprint|synaptics|goodix|elan.*fp|validity' >/dev/null; }; then
    MANUAL+=("Digital: cadastre os dedos em App Sidera (Super+I) → Digital e escolha onde vale (login, sudo, janelas de senha)")
else
    MANUAL+=("Digital: nenhum leitor encontrado; se o notebook tiver, cadastre em App Sidera → Digital")
fi
MANUAL+=("Reinicie (sudo systemctl reboot): o Noctalia Greeter aparece no próximo boot; entre na sessão Umbriel"
         "Foto do perfil: App Sidera → Sistema → Foto do perfil"
         "Página inicial do Firefox: App Sidera → Navegador (se a instalação pediu e você pulou)")
printf '  • %s\n' "${MANUAL[@]}"
aviso "Fim. Registro completo: $LOG"
