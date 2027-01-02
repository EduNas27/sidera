#!/usr/bin/env bash
# Sidera — instalação completa num Fedora limpo, de uma vez:
#   sudo dnf install -y git
#   git clone https://github.com/sideralinux/sidera.git ~/sidera && ~/sidera/instalar-sidera.sh
#
# Faz, nesta ordem: snapshot do snapper (antes de tudo), repositórios (RPM Fusion free e nonfree,
# Terra, Flathub sem filtro), atualização do sistema, codecs (ffmpeg completo) e driver de vídeo,
# todas as dependências (dnf, flatpak, pip só se faltar algum módulo),
# e então o ./instalar.sh sem perguntas (Noctalia, Umbriel, Noctalia Greeter, app Sidera + TUI,
# configs, fontes, temas, rofi, tela de boot), o ajudante root/polkit do app, o Sidera Música (app e versão de
# terminal, no mesmo RPM, baixado do Release público e conferido por sha256) e a Vésper no terminal (vesper-fetch, no
# lugar do fastfetch ao abrir e no Ctrl+L), montada da pasta vesper-fetch/. Pode rodar de novo: o que já existe é pulado.
# Registro em ~/.local/state/sidera/instalar-<data>.log. No fim: o que precisa de ação manual.
# Nada de BIOS/firmware.
#
# Uso: ./instalar-sidera.sh [--dry-run] [--sem-greeter] [--sem-musica] [--sem-vesper-fetch] [--sem-atualizar] [--sem-boot] [--sem-codecs]
#      --sem-codecs: não liga o RPM Fusion nem instala ffmpeg completo e driver de vídeo (alguns codecs têm patente em certos
#      países). Miniaturas e gravação de vídeo em H.264/HEVC ficam de fora. O Terra é necessário: traz parte do desktop.
#      ./instalar-sidera.sh --so-programas   só o Sidera Música e o vesper-fetch, com as dependências deles
set -uo pipefail

R="$(cd "$(dirname "$0")" && pwd)"
LOGDIR="${XDG_STATE_HOME:-$HOME/.local/state}/sidera"
LOG="$LOGDIR/instalar-$(date +%Y-%m-%d-%H%M%S).log"
# programas dos Releases: versão nova = trocar a tag, o arquivo e o sha256
MUSICA_GH="sideralinux/sidera-music"; MUSICA_VER="1.4.1"; MUSICA_TAG="v1.4.1"
MUSICA_ARQ="Sidera-Musica-1.4.1-x86_64.rpm"
MUSICA_SHA="5c3127a1959f3f75566beceb8af3e8d6242b2c33a6f685f2e399967d359b32c5"
DRY=false; GREETER=--greeter; MUSICA=true; VESPER_FETCH=true; ATUALIZAR=true; BOOT=true; CODECS=true; SO_PROGRAMAS=false
for a in "$@"; do
    case "$a" in
        --dry-run) DRY=true ;;
        --sem-greeter) GREETER=--sem-greeter ;;
        --sem-musica) MUSICA=false ;;
        --sem-vesper-fetch) VESPER_FETCH=false ;;
        --so-programas) SO_PROGRAMAS=true ;;
        --sem-atualizar) ATUALIZAR=false ;;
        --sem-boot) BOOT=false ;;
        --sem-codecs) CODECS=false ;;
        -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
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

if ! $SO_PROGRAMAS; then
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
if $CODECS; then aviso "Repositórios de terceiros: RPM Fusion, Terra e Flathub (não são do Projeto Fedora)"
else aviso "Repositórios de terceiros: Terra e Flathub (não são do Projeto Fedora)"; fi
# O Terra mudou a chave de pasta (31/12/2026) e o .repo dele ainda aponta para a antiga: sem importar, o dnf para no fim.
chave_terra() {
    local c; c="$(rpm -ql terra-gpg-keys 2>/dev/null | grep "terra$(rpm -E %fedora)\$" || true)"
    if [ -n "$c" ]; then faz sudo rpm --import "$c"; fi
}
habilitado() { dnf repolist --enabled 2>/dev/null | grep "^$1[[:space:]]" >/dev/null; }
v="$(rpm -E %fedora)"
for t in free nonfree; do
    $CODECS || break
    if habilitado "rpmfusion-$t"; then info "RPM Fusion $t: já habilitado"
    else faz sudo dnf install -y "https://mirrors.rpmfusion.org/$t/fedora/rpmfusion-$t-release-$v.noarch.rpm"; fi
done
if habilitado terra; then info "Terra: já habilitado"
else
    # shellcheck disable=SC2016  # $releasever é do dnf
    faz sudo dnf install -y --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
fi
chave_terra
tem flatpak || faz sudo dnf install -y flatpak
faz sudo flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
faz sudo flatpak remote-modify --no-filter --enable flathub

# ------------------------------------------------------------------ 2b. sistema atualizado, codecs e vídeo
# Atualizar antes evita conflito de versão (o driver de vídeo do RPM Fusion puxa o mesa junto).
if $ATUALIZAR; then
    aviso "Atualizando o sistema (dnf upgrade)"
    faz sudo dnf upgrade --refresh -y || MANUAL+=("dnf upgrade falhou: rode 'sudo dnf upgrade --refresh' e de novo este script")
fi
if $CODECS; then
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
fi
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
$CODECS || ARGS+=(--sem-codecs)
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

fi   # --so-programas

# ------------------------------------------------------------------ 7. Sidera Música (Release) e vesper-fetch (deste repositório)
confere() { echo "$2  $1" | sha256sum -c --status 2>/dev/null; }
baixa_release() {   # baixa_release <dono/repo> <tag> <arquivo> <sha256> <destino>
    local repo="$1" tag="$2" arq="$3" sha="$4" destino="$5"
    curl -fL --retry 2 --progress-bar -o "$destino" "https://github.com/$repo/releases/download/$tag/$arq" 2>/dev/null \
        || { rm -f "$destino"; info "não consegui baixar $arq de $repo ($tag)"; return 1; }
    confere "$destino" "$sha" || { rm -f "$destino"; info "$arq: o sha256 não confere, descartei"; return 1; }
}
TMP_REL="$(mktemp -d)"; chmod 755 "$TMP_REL"; trap 'rm -rf "$TMP_REL"' EXIT

if $MUSICA || $VESPER_FETCH; then
    aviso "Dependências do Sidera Música e da Vésper no terminal"
    DEPS=(curl python3 fastfetch kitty)
    # símbolos da versão de terminal, PCs da rede, senhas no chaveiro, teclas de mídia
    $MUSICA && DEPS+=(alsa-lib fontconfig google-noto-sans-symbols-fonts google-noto-sans-symbols2-fonts gvfs-smb libsecret playerctl)
    FALTA=()
    for p in "${DEPS[@]}"; do rpm -q --whatprovides "$p" >/dev/null 2>&1 || FALTA+=("$p"); done
    if [ "${#FALTA[@]}" -gt 0 ]; then faz sudo dnf install -y "${FALTA[@]}" || MANUAL+=("dnf install ${FALTA[*]}")
    else info "todas presentes"; fi
fi

if $MUSICA; then
    aviso "Sidera Música $MUSICA_VER (app e versão de terminal)"
    if [ "$(rpm -q --qf '%{VERSION}' sidera-musica 2>/dev/null)" = "$MUSICA_VER" ]; then info "já instalado"
    elif $DRY; then info "[dry-run] baixaria $MUSICA_ARQ de $MUSICA_GH ($MUSICA_TAG) e instalaria com o dnf"
    elif baixa_release "$MUSICA_GH" "$MUSICA_TAG" "$MUSICA_ARQ" "$MUSICA_SHA" "$TMP_REL/$MUSICA_ARQ"; then
        # o RPM do app já traz a versão de terminal: o pacote só dela sai, para não ficar uma cópia velha na frente
        if rpm -q sidera-musica-tui >/dev/null 2>&1; then sudo dnf remove -y sidera-musica-tui; fi
        if sudo dnf install -y "$TMP_REL/$MUSICA_ARQ"; then info "instalado: Sidera Música no menu, sidera-musica-tui (ou sm) no terminal"
        else MANUAL+=("Sidera Música: o dnf não instalou o $MUSICA_ARQ (https://github.com/$MUSICA_GH/releases)"); fi
    else MANUAL+=("Sidera Música: baixe o RPM em https://github.com/$MUSICA_GH/releases"); fi
    # atalho antigo, da AppImage: ficaria na frente do atalho do RPM no menu
    D="$HOME/.local/share/applications/sidera-musica.desktop"
    if rpm -q sidera-musica >/dev/null 2>&1 && grep -qs '^Exec=.*/sidera-musica/Sidera-Musica\.AppImage' "$D"; then
        faz rm -f "$D"; info "atalho da AppImage antiga removido (o arquivo ficou em ~/.local/opt/sidera-musica)"
    fi
fi

if $VESPER_FETCH; then
    aviso "Vésper no terminal (vesper-fetch)"
    VF_BIN="$HOME/.local/bin/vesper-fetch" VF_CONF="${XDG_CONFIG_HOME:-$HOME/.config}/sidera/vesper-fetch.json"
    # quem já escolheu o que aparece continua com a escolha; na primeira vez, a Vésper nos dois lugares
    vf_escolha() { python3 -c 'import json,sys
try: v = json.load(open(sys.argv[1])).get(sys.argv[2])
except Exception: v = None
print(v if v in ("vesper", "original", "nada") else "vesper")' "$VF_CONF" "$1"; }
    VF=""
    if $DRY; then info "[dry-run] montaria a Vésper de $R/vesper-fetch em $VF_BIN"
    elif python3 "$R/vesper-fetch/empacotar.py" "$TMP_REL/vesper-fetch.pyz" >/dev/null; then
        VF="$TMP_REL/vesper-fetch.pyz"
        if cmp -s "$VF" "$VF_BIN"; then info "já instalado"; VF="$VF_BIN"; fi
    else MANUAL+=("Vésper no terminal: a pasta $R/vesper-fetch está incompleta; rode git pull e ./instalar-sidera.sh --so-programas"); fi
    if [ -n "$VF" ]; then   # põe também os blocos no ~/.zshrc, que o instalar.sh acabou de gravar
        faz python3 "$VF" --instalar --inicio "$(vf_escolha inicio)" --ctrl-l "$(vf_escolha ctrl_l)" \
            || MANUAL+=("Vésper no terminal: vesper-fetch ligar")
    fi
fi

if $SO_PROGRAMAS; then
    [ "${#MANUAL[@]}" -eq 0 ] || { aviso "Ação manual"; printf '  • %s\n' "${MANUAL[@]}"; }
    aviso "Fim. Abra um terminal novo. Registro: $LOG"
    [ "${#MANUAL[@]}" -eq 0 ]; exit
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
