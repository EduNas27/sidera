#!/usr/bin/env bash
# Sidera — instala os pacotes e coloca o tema no lugar, com backup do que já existir.
#
# Uso:  ./instalar.sh               tudo (pacotes, ajustes do sistema e configs)
#       ./instalar.sh --dry-run     só mostra o que faria; não muda nada
#       ./instalar.sh --so-configs  só copia as configs (sem pacotes, sem sudo)
#       ./instalar.sh --sim         responde "sim" às perguntas (paru, zsh)
#
# Distros: Fedora (dnf + Terra + Flathub) e Arch (pacman + paru/yay para o AUR) são as
# principais. Debian/Ubuntu (apt) e openSUSE (zypper) são tentativa: o que não existir
# lá aparece no fim como "instalar manualmente". Nomes dos pacotes: pacotes.conf.
# Hardware (bateria, leitor de digital, tela e escala) é detectado na hora.
set -euo pipefail

R="$(cd "$(dirname "$0")" && pwd)"
C="${XDG_CONFIG_HOME:-$HOME/.config}"
BK="$HOME/backup-sidera-$(date +%Y-%m-%d-%H%M%S)"
DRY=false; SO_CONFIGS=false; SIM=false
for a in "$@"; do
    case "$a" in
        --dry-run)               DRY=true ;;
        --so-configs|--sem-sudo) SO_CONFIGS=true ;;
        --sim|-y)                SIM=true ;;
        -h|--help)               sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "opção desconhecida: $a (veja --help)" >&2; exit 2 ;;
    esac
done
SUDO=(sudo); [ "$(id -u)" -eq 0 ] && SUDO=()

# ------------------------------------------------------------------ utilidades
aviso() { printf '\n\033[1;34m✦ %s\033[0m\n' "$*"; }
info()  { printf '  %s\n' "$*"; }
# faz <comando…>: executa, ou só mostra no --dry-run
faz() {
    if $DRY; then printf '  [dry-run]'; printf ' %q' "$@"; echo; else "$@"; fi
}
tem() { command -v "$1" >/dev/null 2>&1; }
# pergunta "texto" → 0 (sim) / 1 (não). Sem terminal, no --dry-run ou com --sim: sim.
pergunta() {
    if $SIM || $DRY || [ ! -t 0 ]; then return 0; fi
    local r; read -r -p "  $1 [S/n] " r
    [[ ! "$r" =~ ^[nN] ]]
}
# Escapa texto para sed: esc_re (padrão) e esc_sub (substituição), com "|" como separador.
esc_re()  { printf '%s' "$1" | sed -e 's/[]\/$*.^|[]/\\&/g'; }
esc_sub() { printf '%s' "$1" | sed -e 's/[&|\\]/\\&/g'; }

MANUAL=()   # o que não deu para instalar automaticamente

# ------------------------------------------------------------------ distro
detecta_distro() {
    if [ -n "${SIDERA_DISTRO:-}" ]; then echo "$SIDERA_DISTRO"; return; fi
    local ID="" ID_LIKE=""
    # shellcheck disable=SC1091
    [ -r /etc/os-release ] && . /etc/os-release
    case " $ID $ID_LIKE " in
        *" fedora "*)                    echo fedora ;;
        *" arch "*)                      echo arch ;;
        *" debian "*|*" ubuntu "*)       echo debian ;;
        *" opensuse"*|*" suse "*|*" sles "*) echo opensuse ;;
        *)                               echo desconhecida ;;
    esac
}
DISTRO="$(detecta_distro)"

# ------------------------------------------------------------------ hardware
# Tela principal: a interna (eDP/LVDS/DSI) se houver; senão a primeira conectada.
detecta_saida() {
    local d nome melhor=""
    for d in /sys/class/drm/card*-*; do
        [ -r "$d/status" ] && [ "$(cat "$d/status")" = connected ] || continue
        nome="${d##*/}"; nome="${nome#card*-}"
        case "$nome" in eDP-*|LVDS-*|DSI-*) echo "$nome"; return ;; esac
        [ -n "$melhor" ] || melhor="$nome"
    done
    echo "${melhor:-eDP-1}"
}
# Escala pela densidade da tela (pixels ÷ largura física do EDID).
detecta_escala() {
    local saida="$1" d edid modo larg cm dpi
    for d in /sys/class/drm/card*-"$saida"; do
        edid="$d/edid"; [ -s "$edid" ] || continue
        modo="$(head -n1 "$d/modes" 2>/dev/null)"; larg="${modo%%x*}"
        cm="$(od -An -tu1 -j21 -N1 "$edid" | tr -d ' ')"
        if [ -n "$larg" ] && [ "${cm:-0}" -gt 0 ]; then
            dpi=$(( larg * 254 / (cm * 100) ))
            if   [ "$dpi" -lt 135 ]; then echo 1
            elif [ "$dpi" -lt 165 ]; then echo 1.25
            elif [ "$dpi" -lt 200 ]; then echo 1.5
            else echo 2; fi
            return
        fi
    done
    echo 1
}
detecta_bateria() {
    if compgen -G "/sys/bus/platform/drivers/ideapad_acpi/*/conservation_mode" >/dev/null; then echo ideapad
    elif compgen -G "/sys/class/power_supply/BAT*/charge_control_end_threshold" >/dev/null; then echo limite
    else echo nenhuma; fi
}
# Leitor de digital: fabricantes USB conhecidos (Synaptics, Goodix, Validity, Elan,
# EgisTec, FPC, FocalTech, Upek).
detecta_digital() {
    local v
    for v in /sys/bus/usb/devices/*/idVendor; do
        [ -r "$v" ] || continue
        case "$(cat "$v")" in 06cb|27c6|138a|04f3|1c7a|10a5|2808|147e) echo sim; return ;; esac
    done
    echo nao
}
detecta_btrfs() { [ "$(findmnt -no FSTYPE / 2>/dev/null)" = btrfs ] && echo sim || echo nao; }
pasta_xdg() {   # pasta_xdg PICTURES Imagens
    local p=""
    tem xdg-user-dir && p="$(xdg-user-dir "$1" 2>/dev/null)"
    [ -n "$p" ] && [ "$p" != "$HOME" ] && { echo "$p"; return; }
    echo "$HOME/$2"
}

SAIDA="$(detecta_saida)"
ESCALA="$(detecta_escala "$SAIDA")"
BATERIA="$(detecta_bateria)"
DIGITAL="$(detecta_digital)"
BTRFS="$(detecta_btrfs)"
IMAGENS="$(pasta_xdg PICTURES Imagens)"
DOCUMENTOS="$(pasta_xdg DOCUMENTS Documentos)"

aviso "Sidera — instalação$($DRY && echo ' (dry-run: nada será alterado)')"
info "distro: $DISTRO · tela: $SAIDA (escala $ESCALA) · bateria: $BATERIA · digital: $DIGITAL · Btrfs: $BTRFS"
info "imagens: $IMAGENS · documentos: $DOCUMENTOS · repositório: $R"

# ------------------------------------------------------------------ pacotes
condicao_ok() {
    case "$1" in
        -)       return 0 ;;
        btrfs)   [ "$BTRFS" = sim ] ;;
        digital) [ "$DIGITAL" = sim ] ;;
        bateria) [ "$BATERIA" != nenhuma ] ;;
        *)       return 1 ;;
    esac
}
# Lê pacotes.conf e preenche QUERO (nomes da distro) e RESERVA_AUR / SEM_NOME.
QUERO=(); SEM_NOME=(); declare -A AUR_DE=()   # Arch: pacote oficial → reserva no AUR
le_mapa() {
    local item fed arc aur deb sus quando col
    while read -r item fed arc aur deb sus quando; do
        [[ -z "$item" || "$item" == \#* ]] && continue
        condicao_ok "$quando" || continue
        case "$DISTRO" in
            fedora) col="$fed" ;; arch) col="$arc" ;; debian) col="$deb" ;; opensuse) col="$sus" ;; *) col="-" ;;
        esac
        if [ "$col" != "-" ]; then
            IFS=, read -r -a ps <<< "$col"; QUERO+=("${ps[@]}")
            if [ "$DISTRO" = arch ] && [ "$aur" != "-" ]; then AUR_DE["${ps[0]}"]="$aur"; fi
        elif [ "$DISTRO" = arch ] && [ "$aur" != "-" ]; then
            QUERO+=("aur:$aur")
        else
            SEM_NOME+=("$item")
        fi
    done < "$R/pacotes.conf"
}

disponivel() {   # disponivel <pacote> → 0 se o gerenciador da distro o conhece
    case "$DISTRO" in
        fedora)   grep -q . < <(dnf -q repoquery --available "$1" 2>/dev/null) ;;
        arch)     pacman -Si "$1" >/dev/null 2>&1 ;;
        debian)   apt-cache show "$1" >/dev/null 2>&1 ;;
        opensuse) zypper -q -n search -x --match-exact "$1" >/dev/null 2>&1 ;;
    esac
}

AJUDA=""
ajuda_aur() {   # paru ou yay em AJUDA; sem nenhum, oferece instalar o paru
    if tem paru; then AJUDA=paru; return; fi
    if tem yay;  then AJUDA=yay;  return; fi
    if [ "$(id -u)" -eq 0 ]; then info "AUR: rode o instalar.sh como usuário comum (o makepkg não roda como root)"; return 1; fi
    if pergunta "Há pacotes do AUR e nenhum ajudante (paru/yay). Instalar o paru?"; then
        local t; t="$(mktemp -d)"
        faz "${SUDO[@]}" pacman -S --needed --noconfirm base-devel git
        faz git clone https://aur.archlinux.org/paru-bin.git "$t/paru-bin"
        if $DRY; then info "[dry-run] (cd paru-bin && makepkg -si --noconfirm)"; AJUDA=paru; return; fi
        (cd "$t/paru-bin" && makepkg -si --noconfirm) && { AJUDA=paru; return; }
    fi
    return 1
}

instala_pacotes() {
    le_mapa
    local p ok=() aur=() falta=()
    aviso "Pacotes ($DISTRO)"
    case "$DISTRO" in
        fedora)
            if ! grep -q '^terra' < <(dnf repolist --enabled 2>/dev/null); then
                info "habilitando o repositório Terra (Noctalia, Umbriel, Luciole, Nerd Fonts)"
                # shellcheck disable=SC2016  # $releasever é do dnf, não do shell
                faz "${SUDO[@]}" dnf install -y --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
            fi ;;
        arch)   $DRY || faz "${SUDO[@]}" pacman -Sy ;;
        debian) faz "${SUDO[@]}" apt-get update ;;
        opensuse) faz "${SUDO[@]}" zypper -n refresh ;;
        desconhecida) info "distro não reconhecida: nenhum pacote será instalado." ;;
    esac
    for p in "${QUERO[@]}"; do
        if [[ "$p" == aur:* ]]; then IFS=, read -r -a ps <<< "${p#aur:}"; aur+=("${ps[@]}"); continue; fi
        if $DRY || disponivel "$p"; then ok+=("$p"); else falta+=("$p"); fi
    done
    # Arch: o que não está nos repositórios oficiais vai pela reserva do AUR
    if [ "$DISTRO" = arch ] && [ "${#falta[@]}" -gt 0 ]; then
        local resto=()
        for p in "${falta[@]}"; do
            if [ -n "${AUR_DE[$p]:-}" ]; then aur+=("${AUR_DE[$p]}"); else resto+=("$p"); fi
        done
        falta=("${resto[@]}")
    fi
    info "repositórios: ${ok[*]:-nenhum}"
    [ "${#aur[@]}" -gt 0 ] && info "AUR: ${aur[*]}"
    if [ "${#ok[@]}" -gt 0 ]; then
        case "$DISTRO" in
            fedora)   faz "${SUDO[@]}" dnf install -y "${ok[@]}" ;;
            arch)     faz "${SUDO[@]}" pacman -Syu --needed --noconfirm "${ok[@]}" ;;
            debian)   faz "${SUDO[@]}" apt-get install -y "${ok[@]}" ;;
            opensuse) faz "${SUDO[@]}" zypper -n install "${ok[@]}" ;;
        esac || MANUAL+=("(o gerenciador de pacotes falhou: confira a saída acima)")
    fi
    if [ "${#aur[@]}" -gt 0 ]; then
        if ajuda_aur; then faz "$AJUDA" -S --needed --noconfirm "${aur[@]}" || MANUAL+=("${aur[@]}")
        else MANUAL+=("${aur[@]} (AUR)"); fi
    fi
    MANUAL+=("${falta[@]}" "${SEM_NOME[@]}")

    aviso "Flathub (sem filtro) e apps Flatpak"
    if tem flatpak || $DRY; then
        faz "${SUDO[@]}" flatpak remote-add --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
        # o Fedora vem com um Flathub filtrado: libera o catálogo inteiro
        [ "$DISTRO" = fedora ] && faz "${SUDO[@]}" flatpak remote-modify --no-filter --enable flathub
        faz "${SUDO[@]}" flatpak install -y --noninteractive flathub io.github.kolunmi.Bazaar org.gtk.Gtk3theme.adw-gtk3-dark \
            || MANUAL+=("Flatpak: io.github.kolunmi.Bazaar org.gtk.Gtk3theme.adw-gtk3-dark")
    else
        MANUAL+=("flatpak (e depois: Bazaar e o tema adw-gtk3-dark do Flathub)")
    fi
}

ajustes_sistema() {
    aviso "Ajustes do sistema (sudo)"
    if [ "$BATERIA" != nenhuma ]; then
        info "bateria com limite de carga ($BATERIA): regra udev para alternar sem sudo"
        local grupo=wheel regra
        getent group wheel >/dev/null 2>&1 || grupo=sudo       # Debian/Ubuntu: grupo sudo
        info "grupo que pode alternar o limite: $grupo"
        if $DRY; then regra="$R/sistema/90-sidera-bateria.rules"
        else regra="$(mktemp)"; sed "s/chgrp wheel/chgrp $grupo/g" "$R/sistema/90-sidera-bateria.rules" > "$regra"; fi
        faz "${SUDO[@]}" install -m 644 "$regra" /etc/udev/rules.d/90-sidera-bateria.rules
        faz "${SUDO[@]}" udevadm control --reload || true
        faz "${SUDO[@]}" udevadm trigger -s platform -s power_supply || true
    fi
    if [ "$BTRFS" = sim ] && [ -d /etc/dnf/libdnf5-plugins/actions.d ]; then
        info "snapshot do snapper antes/depois de cada dnf"
        faz "${SUDO[@]}" install -m 644 "$R/sistema/snapper.actions" /etc/dnf/libdnf5-plugins/actions.d/snapper.actions
    fi
    if tem systemd-hwdb; then
        # Só casa com os modelos listados no arquivo (pelo número do produto); nos outros não faz nada.
        info "tecla / ? de teclados ABNT2 da Lenovo (hwdb)"
        faz "${SUDO[@]}" install -m 644 "$R/sistema/61-sidera-teclado.hwdb" /etc/udev/hwdb.d/61-sidera-teclado.hwdb
        faz "${SUDO[@]}" systemd-hwdb update || true
        faz "${SUDO[@]}" udevadm trigger -s input || true
    fi
    tem systemctl && { faz "${SUDO[@]}" systemctl enable --now fstrim.timer || true; }
    local zsh; zsh="$(command -v zsh || true)"
    if [ -n "$zsh" ] && [ "$(getent passwd "$USER" 2>/dev/null | cut -d: -f7)" != "$zsh" ]; then
        pergunta "Usar o zsh (com starship) como shell padrão?" && { faz chsh -s "$zsh" || true; }
    fi
}

fonte_outfit() {
    aviso "Fonte Outfit (Google Fonts, licença OFL)"
    local F="$HOME/.local/share/fonts/Outfit"
    if [ -e "$F/Outfit[wght].ttf" ]; then info "já instalada"; return; fi
    faz mkdir -p "$F"
    faz curl -fsSL -o "$F/Outfit[wght].ttf" "https://github.com/google/fonts/raw/main/ofl/outfit/Outfit%5Bwght%5D.ttf" \
        || MANUAL+=("fonte Outfit (https://fonts.google.com/specimen/Outfit)")
    faz curl -fsSL -o "$F/OFL.txt" "https://github.com/google/fonts/raw/main/ofl/outfit/OFL.txt" || true
}

# ------------------------------------------------------------------ arquivos do tema
# coloca <origem no repo> <destino>: backup do destino e cópia; arquivos de texto têm os
# marcadores @HOME@ @IMAGENS@ @DOCUMENTOS@ @SAIDA@ trocados pelos valores detectados.
coloca() {
    local o="$R/$1" d="$2"
    [ -e "$o" ] || return 0
    if $DRY; then info "[dry-run] $1 → $d"; return; fi
    if [ -e "$d" ] || [ -L "$d" ]; then
        mkdir -p "$BK/$(dirname "${d#"$HOME"/}")"; cp -a "$d" "$BK/${d#"$HOME"/}"
    fi
    mkdir -p "$(dirname "$d")"
    if [ -f "$o" ] && grep -Iq . "$o"; then
        sed -e "s|@HOME@|$(esc_sub "$HOME")|g" -e "s|@IMAGENS@|$(esc_sub "$IMAGENS")|g" \
            -e "s|@DOCUMENTOS@|$(esc_sub "$DOCUMENTOS")|g" -e "s|@SAIDA@|$(esc_sub "$SAIDA")|g" "$o" > "$d"
        chmod --reference="$o" "$d"
    else
        cp -a "$o" "$d"
    fi
}

instala_configs() {
    aviso "Arquivos do tema (backup do que existir em $BK)"
    local f
    for f in "$R"/config/noctalia/*.toml; do coloca "config/noctalia/${f##*/}" "$C/noctalia/${f##*/}"; done
    for f in "$R"/config/noctalia/palettes/* "$R"/config/noctalia/templates/*; do
        coloca "${f#"$R"/}" "$C/noctalia/${f#"$R"/config/noctalia/}"
    done
    coloca estado/noctalia-settings.toml        "$HOME/.local/state/noctalia/settings.toml"
    for f in config.toml sidera.toml; do coloca "config/umbriel/$f" "$C/umbriel/$f"; done
    if [ "$ESCALA" != 1 ] && ! $DRY; then      # escala detectada na tela principal
        sed -i "/^\[output\.$(esc_re "$SAIDA")\]/a scale = $ESCALA   # sidera: detectada" "$C/umbriel/sidera.toml"
    fi
    $DRY && [ "$ESCALA" != 1 ] && info "[dry-run] escala $ESCALA em [output.$SAIDA]"
    coloca config/rofi/sidera.rasi              "$C/rofi/sidera.rasi"
    coloca config/rofi/sidera-ajuda.rasi        "$C/rofi/sidera-ajuda.rasi"
    coloca config/kitty/kitty.conf              "$C/kitty/kitty.conf"
    coloca config/shell/zshrc                   "$HOME/.zshrc"
    coloca config/shell/zprofile                "$HOME/.zprofile"
    coloca config/starship.toml                 "$C/starship.toml"
    coloca config/fastfetch/config.jsonc        "$C/fastfetch/config.jsonc"
    coloca config/fontconfig/conf.d/60-sidera.conf "$C/fontconfig/conf.d/60-sidera.conf"
    coloca config/qt5ct/qt5ct.conf              "$C/qt5ct/qt5ct.conf"
    coloca config/qt6ct/qt6ct.conf              "$C/qt6ct/qt6ct.conf"
    coloca config/xdg-terminals.list            "$C/xdg-terminals.list"
    coloca config/mimeapps.list                 "$C/mimeapps.list"
    for f in "$R"/bin/*; do coloca "bin/${f##*/}" "$HOME/.local/bin/${f##*/}"; done
    coloca aplicativos/sidera.desktop           "$HOME/.local/share/applications/sidera.desktop"
    coloca documentos/atalhos-sidera.txt        "$DOCUMENTOS/atalhos-sidera.txt"

    # Imagens do Sidera: só as que ainda não existem (nada é sobrescrito)
    faz mkdir -p "$IMAGENS/Wallpapers"
    faz cp -rn "$R/imagens/Wallpapers/." "$IMAGENS/Wallpapers/"
    if [ ! -e "$HOME/.face" ]; then
        [ -e "$IMAGENS/avatar.png" ] || faz cp "$R/imagens/avatar.png" "$IMAGENS/avatar.png"
        faz ln -s "$IMAGENS/avatar.png" "$HOME/.face"
    fi

    # Valores detectados, lidos pelo app/menu Sidera e pelo sincronizar.sh
    if $DRY; then info "[dry-run] $C/sidera/instalacao.conf (REPO, SAIDA, IMAGENS, DOCUMENTOS)"; else
        mkdir -p "$C/sidera"
        printf '# Gerado pelo instalar.sh do Sidera em %s\nREPO="%s"\nSAIDA="%s"\nIMAGENS="%s"\nDOCUMENTOS="%s"\n' \
            "$(date +%F)" "$R" "$SAIDA" "$IMAGENS" "$DOCUMENTOS" > "$C/sidera/instalacao.conf"
    fi

    aviso "Aparência GTK (escuro, cores originais) e ícones"
    if tem gsettings; then
        faz gsettings set org.gnome.desktop.interface color-scheme prefer-dark
        faz gsettings set org.gnome.desktop.interface gtk-theme adw-gtk3-dark
        faz gsettings set org.gnome.desktop.interface icon-theme Papirus-Dark
        faz gsettings set org.gnome.desktop.interface font-name 'Outfit 11'
        faz gsettings set org.gnome.desktop.interface monospace-font-name 'JetBrains Mono 11'
    else
        info "gsettings não encontrado: pulei o tema GTK"
    fi
}

recarrega() {
    aviso "Recarregando"
    tem fc-cache && faz fc-cache -f >/dev/null
    tem umbriel  && { faz umbriel config validate || true; }
    if tem noctalia; then
        faz noctalia config validate || true
        faz noctalia msg config-reload 2>/dev/null || true
        faz noctalia msg templates-apply 2>/dev/null || true
    fi
}

# ------------------------------------------------------------------ execução
if ! $SO_CONFIGS; then
    if [ "${#SUDO[@]}" -gt 0 ] && ! $DRY; then
        aviso "Vou usar sudo para: pacotes, Flathub e ajustes do sistema (bateria, snapper, fstrim)."
    fi
    instala_pacotes
    ajustes_sistema
    fonte_outfit
fi
instala_configs
recarrega

if [ "${#MANUAL[@]}" -gt 0 ]; then
    aviso "Instalar manualmente (não encontrados para $DISTRO)"
    printf '  • %s\n' "${MANUAL[@]}"
fi
if $DRY; then aviso "Dry-run concluído: nada foi alterado."
else aviso "Pronto. Saia e entre de novo na sessão (Umbriel) para tudo valer."
    [ -d "$BK" ] && info "Backup do que foi substituído: $BK"
fi
