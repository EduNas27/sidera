#!/usr/bin/env bash
# Sidera — instala os pacotes e coloca o tema no lugar, com backup do que já existir.
#
# Uso:  ./instalar.sh               tudo (pacotes, ajustes do sistema e configs)
#       ./instalar.sh --dry-run     só mostra o que faria; não muda nada
#       ./instalar.sh --so-configs  só copia as configs (sem pacotes, sem sudo, sem as ferramentas)
#       ./instalar.sh --pessoa      instalado por RPM: configura só esta pessoa (é o sidera-preparar)
#       ./instalar.sh --configs <pasta>  usa as configurações de outra pasta (o app usa ao restaurar)
#       ./instalar.sh --ferramentas  só liga ~/.local/bin às ferramentas deste repositório
#       ./instalar.sh --sim         responde "sim" às perguntas (paru, zsh)
#       ./instalar.sh --externos    Fedora: aceita repositórios externos sem perguntar
#       ./instalar.sh --sem-externos  Fedora: nunca habilita repositório externo
#       ./instalar.sh --sem-codecs  sem o RPM Fusion e sem os drivers de vídeo com codecs patenteados
#       ./instalar.sh --greeter     troca a tela de login pelo Noctalia Greeter sem perguntar
#       ./instalar.sh --sem-greeter  mantém a tela de login atual (GDM, SDDM…)
#       ./instalar.sh --sem-boot    Fedora: não aplica a tela de boot do Sidera (Órbita, com a Vésper)
#       ./instalar.sh --procurar <pacote…>  Fedora: só procura onde cada pacote existe
#       ./instalar.sh --sem-firefox  não liga a página inicial do Sidera no Firefox
#       Desfazer a página inicial do Firefox (e o que mais o desinstalador souber): ./desinstalar.sh
#
# Fedora: confere o que já está instalado, instala o que falta pelos repositórios
# habilitados e, para o que não existir neles, procura na internet (Terra, RPM Fusion e
# COPR, conferindo se o pacote existe mesmo para esta versão) e pergunta de onde puxar.
#
# Distros: Fedora (dnf + Terra + Flathub) e Arch (pacman + paru/yay para o AUR) são as
# principais. Debian/Ubuntu (apt) e openSUSE (zypper) são tentativa: o que não existir
# lá aparece no fim como "instalar manualmente". Nomes dos pacotes: pacotes.conf.
# Hardware (bateria, leitor de digital, tela e escala) é detectado na hora.
set -euo pipefail

R="$(cd "$(dirname "$0")" && pwd)"
C="${XDG_CONFIG_HOME:-$HOME/.config}"
BK="$HOME/backup-sidera-$(date +%Y-%m-%d-%H%M%S)"
DRY=false; SO_CONFIGS=false; SO_FERRAMENTAS=false; SIM=false; EXTERNOS=perguntar; GREETER=perguntar; PROCURAR=(); FIREFOX=perguntar; BOOT=true; CODECS=true
K="$R"; PESSOA=false; LENDO_CONFIGS=false          # K = de onde vêm config/, estado/ e documentos/
for a in "$@"; do
    if [ "${#PROCURAR[@]}" -gt 0 ] || [ "${PROCURANDO:-}" = 1 ]; then PROCURAR+=("$a"); continue; fi
    if $LENDO_CONFIGS; then K="$(cd "$a" && pwd)"; LENDO_CONFIGS=false; continue; fi
    case "$a" in
        --pessoa)                PESSOA=true ;;
        --configs)               LENDO_CONFIGS=true ;;
        --externos)              EXTERNOS=sim ;;
        --sem-externos)          EXTERNOS=nao ;;
        --greeter)               GREETER=sim ;;
        --sem-greeter)           GREETER=nao ;;
        --sem-firefox)           FIREFOX=nao ;;
        --sem-boot)              BOOT=false ;;
        --sem-codecs)            CODECS=false ;;
        --procurar)              PROCURANDO=1 ;;
        --dry-run)               DRY=true ;;
        --so-configs|--sem-sudo) SO_CONFIGS=true ;;
        --ferramentas)           SO_FERRAMENTAS=true ;;
        --sim|-y)                SIM=true ;;
        -h|--help)               sed -n '2,28p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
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
detecta_gpu() {   # amd | intel | nvidia | outra: fabricante da placa de vídeo principal
    local v f
    for f in /sys/class/drm/card[0-9]/device/vendor; do
        [ -r "$f" ] || continue
        v="$(cat "$f")"
        case "$v" in 0x1002) echo amd; return ;; 0x8086) echo intel; return ;; 0x10de) echo nvidia; return ;; esac
    done
    echo outra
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
GPU="$(detecta_gpu)"
IMAGENS="$(pasta_xdg PICTURES Imagens)"
DOCUMENTOS="$(pasta_xdg DOCUMENTS Documentos)"
PACOTE=false; PROG="$R/bin"; REPO_PESSOA="$R"
if [ -e "$R/VERSAO" ]; then PACOTE=true; PROG=/usr/libexec/sidera; REPO_PESSOA="${XDG_DATA_HOME:-$HOME/.local/share}/sidera/historico"; fi

aviso "Sidera — instalação$($DRY && echo ' (dry-run: nada será alterado)')"
info "distro: $DISTRO · tela: $SAIDA (escala $ESCALA) · bateria: $BATERIA · digital: $DIGITAL · Btrfs: $BTRFS · vídeo: $GPU"
info "imagens: $IMAGENS · documentos: $DOCUMENTOS · repositório: $R"

# ------------------------------------------------------------------ pacotes
condicao_ok() {
    case "$1" in
        -)       return 0 ;;
        btrfs)   [ "$BTRFS" = sim ] ;;
        digital) [ "$DIGITAL" = sim ] ;;
        bateria) [ "$BATERIA" != nenhuma ] ;;
        amd|intel) [ "$GPU" = "$1" ] ;;
        firefox) [ "$FIREFOX" != nao ] ;;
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
        if ! $CODECS && [[ "$item" == video-* ]]; then continue; fi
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

# ------------------------------------------------------------------ Fedora: análise e fontes externas
ARQ="$(uname -m)"
fedora_ver() { rpm -E %fedora 2>/dev/null; }
instalado() { rpm -q --whatprovides "$1" >/dev/null 2>&1; }
# provedor <nome>: nos repositórios habilitados, o pacote que fornece <nome> (renomeado, virtual…)
provedor() {
    dnf -q repoquery --available --whatprovides "$1" --arch "$ARQ,noarch" --qf '%{name}\n' 2>/dev/null | head -n1
}
# repo_tem <id> <url> <pacote>: o repositório tem o pacote para esta arquitetura? (sem habilitar nada)
repo_tem() {
    grep -q . < <(dnf -q repoquery --repofrompath "$1,$2" --repo "$1" --setopt="$1.gpgcheck=0" \
                     --available --arch "$ARQ,noarch" "$3" 2>/dev/null)
}
# Fontes conhecidas: id|nome|urls (separadas por espaço; %V = versão do Fedora, %A = arquitetura)|aviso
FONTES_CONHECIDAS=(
    "terra|Terra (Fyra Labs; já usado pelo Sidera)|https://repos.fyralabs.com/terra%V|"
    "rpmfusion-free|RPM Fusion free (codecs e drivers livres com patente)|https://download1.rpmfusion.org/free/fedora/releases/%V/Everything/%A/os/ https://download1.rpmfusion.org/free/fedora/updates/%V/%A/|"
    "rpmfusion-nonfree|RPM Fusion nonfree (software não livre)|https://download1.rpmfusion.org/nonfree/fedora/releases/%V/Everything/%A/os/ https://download1.rpmfusion.org/nonfree/fedora/updates/%V/%A/|não livre"
)
url_de() { local u="${1//%V/$(fedora_ver)}"; echo "${u//%A/$ARQ}"; }
# copr_busca <pacote>: projetos do COPR (busca na internet) com build para esta versão: dono/projeto|url|descrição
copr_busca() {
    python3 - "$1" "fedora-$(fedora_ver)-$ARQ" <<'PY' 2>/dev/null || true
import json, sys, urllib.parse, urllib.request
nome, chroot = sys.argv[1], sys.argv[2]
url = "https://copr.fedorainfracloud.org/api_3/project/search?" + urllib.parse.urlencode({"query": nome})
try:
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "sidera-instalar"}), timeout=20) as r:
        itens = json.load(r).get("items", [])
except Exception:
    sys.exit(0)
for p in itens[:10]:
    base = (p.get("chroot_repos") or {}).get(chroot)
    if base:
        desc = " ".join((p.get("description") or "").split("[")[0].split())[:60]
        print(f"{p['full_name']}|{base}|{desc}")
PY
}
# fontes_de <pacote>: linhas "tipo|id|nome|aviso" das fontes externas que têm o pacote
fontes_de() {
    local f id nome urls aviso_f u achou n=0 achados=0 linha dono base desc
    for f in "${FONTES_CONHECIDAS[@]}"; do
        IFS='|' read -r id nome urls aviso_f <<< "$f"
        if ! $CODECS && [[ "$id" == rpmfusion-* ]]; then continue; fi
        grep -qE "^${id}[[:space:]]" < <(dnf repolist --enabled 2>/dev/null) && continue   # já habilitado: já foi procurado
        achou=false
        for u in $urls; do repo_tem "sidera-busca-$id" "$(url_de "$u")" "$1" && { achou=true; break; }; done
        $achou && echo "conhecida|$id|$nome|$aviso_f"
    done
    while IFS='|' read -r dono base desc; do
        [ -n "$dono" ] || continue
        n=$((n + 1))
        linha="sidera-copr-$n"
        if repo_tem "$linha" "$base" "$1"; then
            echo "copr|$dono|COPR $dono${desc:+ — $desc}|repositório de um usuário do COPR"
            achados=$((achados + 1)); [ "$achados" -ge 5 ] && break
        fi
    done < <(copr_busca "$1")
}
# O Terra mudou a chave de pasta (31/12/2026) e o .repo dele ainda aponta para a antiga: sem importar, o dnf para no fim.
chave_terra() {
    local c; c="$(rpm -ql terra-gpg-keys 2>/dev/null | grep "terra$(rpm -E %fedora)\$" || true)"
    if [ -n "$c" ]; then faz "${SUDO[@]}" rpm --import "$c"; fi
}
# habilita_fonte <tipo> <id>
habilita_fonte() {
    local v; v="$(fedora_ver)"
    case "$1:$2" in
        conhecida:terra)
            # shellcheck disable=SC2016  # $releasever é do dnf, não do shell
            faz "${SUDO[@]}" dnf install -y --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release; chave_terra ;;
        conhecida:rpmfusion-free|conhecida:rpmfusion-nonfree)
            local tipo="${2#rpmfusion-}"
            faz "${SUDO[@]}" dnf install -y "https://mirrors.rpmfusion.org/$tipo/fedora/rpmfusion-$tipo-release-$v.noarch.rpm" ;;
        copr:*) faz "${SUDO[@]}" dnf copr enable -y "$2" ;;
        *) return 1 ;;
    esac
}
# escolhe <máximo>: número digitado (0 = nenhuma). Sem terminal: 1 com --externos, senão 0.
escolhe() {
    if [ "$EXTERNOS" = sim ]; then echo 1; return; fi
    if [ "$EXTERNOS" = nao ] || [ ! -t 0 ]; then echo 0; return; fi
    local r; read -r -p "  Número da fonte (0 = pular): " r
    if [[ "$r" =~ ^[0-9]+$ ]] && [ "$r" -le "$1" ]; then echo "$r"; else echo 0; fi
}
# procura_externa <pacote…>: para cada pacote, mostra onde existe e instala da fonte escolhida
HABILITADAS=" "
procura_externa() {
    local p fontes i esc tipo id nome aviso_f
    for p in "$@"; do
        info "procurando \"$p\" na internet (Terra, RPM Fusion, COPR)…"
        mapfile -t fontes < <(fontes_de "$p")
        if [ "${#fontes[@]}" -eq 0 ]; then
            info "  não achei \"$p\" para o Fedora $(fedora_ver) ($ARQ) em nenhuma fonte conhecida"
            MANUAL+=("$p (não encontrado no Fedora nem em fontes externas)"); continue
        fi
        i=0
        for f in "${fontes[@]}"; do
            IFS='|' read -r tipo id nome aviso_f <<< "$f"; i=$((i + 1))
            info "  $i) $nome${aviso_f:+  [$aviso_f]}"
        done
        if [ "$EXTERNOS" = perguntar ] && [ ! -t 0 ]; then
            MANUAL+=("$p (existe em: $(IFS='|' read -r _ _ nome _ <<< "${fontes[0]}"; echo "$nome"); rode de novo num terminal ou com --externos)")
            continue
        fi
        esc="$(escolhe "${#fontes[@]}")"
        if [ "$esc" -eq 0 ]; then MANUAL+=("$p (pulado: fonte externa recusada)"); continue; fi
        IFS='|' read -r tipo id nome aviso_f <<< "${fontes[$((esc - 1))]}"
        if [[ "$HABILITADAS" != *" $id "* ]]; then
            info "  habilitando: $nome"
            habilita_fonte "$tipo" "$id" || { MANUAL+=("$p (falhou ao habilitar $nome)"); continue; }
            HABILITADAS+="$id "
        fi
        if ! faz "${SUDO[@]}" dnf install -y "$p"; then
            if pergunta "\"$p\" conflita com pacotes instalados. Trocar os pacotes em conflito (dnf --allowerasing)?"; then
                faz "${SUDO[@]}" dnf install -y --allowerasing "$p" || MANUAL+=("$p (dnf falhou, veja a saída)")
            else
                MANUAL+=("$p (conflito com pacotes instalados)")
            fi
        fi
    done
}
# instala_lote_dnf <pacote…>: tudo de uma vez; se o lote falhar (um conflito derruba o lote inteiro),
# tenta um por um, e o que conflitar com algo instalado é trocado com --allowerasing (pergunta antes).
instala_lote_dnf() {
    faz "${SUDO[@]}" dnf install -y "$@" && return 0
    info "o lote falhou: tentando um pacote por vez"
    local p
    for p in "$@"; do
        instalado "$p" && continue
        faz "${SUDO[@]}" dnf install -y "$p" >/dev/null 2>&1 && { info "  $p: ok"; continue; }
        if pergunta "\"$p\" conflita com pacotes instalados. Trocar os pacotes em conflito (dnf --allowerasing)?"; then
            faz "${SUDO[@]}" dnf install -y --allowerasing "$p" && { info "  $p: ok (trocado)"; continue; }
        fi
        MANUAL+=("$p (o dnf falhou: rode 'sudo dnf install $p' para ver o motivo)")
    done
}
# analisa_fedora: separa QUERO em instalados, a instalar (repositórios habilitados) e sem fonte
analisa_fedora() {
    local p alt inst=() faltam=()
    A_INSTALAR=(); SEM_FONTE=()
    for p in "${QUERO[@]}"; do
        if instalado "$p"; then inst+=("$p"); else faltam+=("$p"); fi
    done
    info "já instalados: ${#inst[@]} de ${#QUERO[@]}"
    [ "${#faltam[@]}" -eq 0 ] && return
    info "faltando: ${faltam[*]}"
    $DRY && { A_INSTALAR=("${faltam[@]}"); return; }
    for p in "${faltam[@]}"; do
        if disponivel "$p"; then A_INSTALAR+=("$p")
        elif alt="$(provedor "$p")" && [ -n "$alt" ]; then info "\"$p\" vem no pacote \"$alt\""; A_INSTALAR+=("$alt")
        else SEM_FONTE+=("$p"); fi
    done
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
            fi; chave_terra ;;
        arch)   $DRY || faz "${SUDO[@]}" pacman -Sy ;;
        debian) faz "${SUDO[@]}" apt-get update ;;
        opensuse) faz "${SUDO[@]}" zypper -n refresh ;;
        desconhecida) info "distro não reconhecida: nenhum pacote será instalado." ;;
    esac
    if [ "$DISTRO" = fedora ]; then
        analisa_fedora
        if [ "${#A_INSTALAR[@]}" -gt 0 ]; then
            info "instalando dos repositórios habilitados: ${A_INSTALAR[*]}"
            instala_lote_dnf "${A_INSTALAR[@]}"
        fi
        if [ "${#SEM_FONTE[@]}" -gt 0 ]; then
            aviso "Fora dos repositórios habilitados: ${SEM_FONTE[*]}"
            procura_externa "${SEM_FONTE[@]}"
        fi
        MANUAL+=("${SEM_NOME[@]}")
        instala_flatpak
        return
    fi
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
    instala_flatpak
}

instala_flatpak() {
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
        faz "${SUDO[@]}" install -D -m 644 "$regra" /etc/udev/rules.d/90-sidera-bateria.rules
        faz "${SUDO[@]}" udevadm control --reload || true
        faz "${SUDO[@]}" udevadm trigger -s platform -s power_supply || true
    fi
    if [ "$BTRFS" = sim ] && [ -d /etc/dnf/libdnf5-plugins/actions.d ]; then
        info "snapshot do snapper antes/depois de cada dnf"
        faz "${SUDO[@]}" install -D -m 644 "$R/sistema/snapper.actions" /etc/dnf/libdnf5-plugins/actions.d/snapper.actions
    fi
    if tem systemd-hwdb; then
        # Só casa com os modelos listados no arquivo (pelo número do produto); nos outros não faz nada.
        info "tecla / ? de teclados ABNT2 da Lenovo (hwdb)"
        faz "${SUDO[@]}" install -D -m 644 "$R/sistema/61-sidera-teclado.hwdb" /etc/udev/hwdb.d/61-sidera-teclado.hwdb
        faz "${SUDO[@]}" systemd-hwdb update || true
        faz "${SUDO[@]}" udevadm trigger -s input || true
    fi
    if [ "$DIGITAL" = sim ] && tem pkexec; then
        # Ajudante root fixo do app (só liga/desliga as linhas do Sidera no PAM e cria/remove contas);
        # o PAM em si só muda quando você liga uma opção em App → Digital.
        info "digital: ajudante do app (pkexec) e regra do polkit"
        faz "${SUDO[@]}" install -D -o root -g root -m 755 "$R/sistema/sidera-digital-root" /usr/local/libexec/sidera-digital-root
        faz "${SUDO[@]}" install -D -o root -g root -m 644 "$R/sistema/org.sidera.digital.policy" /usr/share/polkit-1/actions/org.sidera.digital.policy
    fi
    if [ "$DISTRO" = fedora ] && ! $PACOTE && tem dnf5 && [ ! -e /run/ostree-booted ] && ! rpm -q sidera-app >/dev/null 2>&1; then
        info "atualizações do Fedora pelo app (serviço do sistema)"
        faz "${SUDO[@]}" bash "$R/sistema/atualizacoes/ligar.sh" || MANUAL+=("atualizações do Fedora: App Sidera → Atualizações → Ligar")
    fi
    tem systemctl && { faz "${SUDO[@]}" systemctl enable --now fstrim.timer || true; }
    local zsh; zsh="$(command -v zsh || true)"
    if [ -n "$zsh" ] && [ "$(getent passwd "$USER" 2>/dev/null | cut -d: -f7)" != "$zsh" ]; then
        # usermod (shadow-utils) e não chsh: o chsh pede a senha e nem sempre está instalado
        pergunta "Usar o zsh (com starship) como shell padrão?" && { faz "${SUDO[@]}" usermod -s "$zsh" "${USER:-$(id -un)}" || true; }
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

# ------------------------------------------------------------------ página inicial do Firefox
# Autoconfig (sem extensão): sidera-nova-aba.js em defaults/pref + sidera-nova-aba.cfg na pasta do
# Firefox. O .cfg só age se ~/.config/sidera/nova-aba.conf tiver LIGADO="1" e usa só defaultPref:
# tirar os dois arquivos (./desinstalar.sh) devolve o Firefox ao padrão. Flatpak não aceita autoconfig.
firefox_pasta() {   # Fedora: /usr/lib64/firefox; Arch: /usr/lib/firefox
    local p d=""
    p="$(command -v firefox 2>/dev/null)" && d="$(dirname "$(readlink -f "$p")")"
    for p in "$d" /usr/lib64/firefox /usr/lib/firefox /opt/firefox; do   # Arch: /usr/lib64 → /usr/lib
        [ -n "$p" ] && [ -f "$p/application.ini" ] && [ -d "$p/defaults/pref" ] && { readlink -f "$p"; return 0; }
    done
    return 0
}
firefox_flatpak() { tem flatpak && flatpak info org.mozilla.firefox >/dev/null 2>&1; }

pagina_firefox() {
    aviso "Página inicial do Firefox (nova aba + janela nova)"
    local ff f; ff="$(firefox_pasta)"
    if [ -z "$ff" ]; then
        if firefox_flatpak; then info "Firefox só em Flatpak: o autoconfig não funciona nele (instale o firefox da distro)."
        else info "Firefox não encontrado: pulei."; fi
        return 0
    fi
    info "Firefox em $ff"
    firefox_flatpak && info "aviso: também há um Firefox em Flatpak; a página só vale no da distro"
    for f in "$ff"/defaults/pref/*.js; do
        [ "${f##*/}" = sidera-nova-aba.js ] && continue
        if grep -q "general.config.filename" "$f" 2>/dev/null; then
            info "já existe outro autoconfig ($f): não mexo"; return 0
        fi
    done
    [ "$FIREFOX" = nao ] && { info "pulado (--sem-firefox)"; return 0; }
    pergunta "Usar a página inicial do Sidera na nova aba e na janela nova do Firefox?" || return 0
    faz "${SUDO[@]}" install -D -m 644 "$R/sistema/firefox/sidera-nova-aba.js" "$ff/defaults/pref/sidera-nova-aba.js"
    faz "${SUDO[@]}" install -D -m 644 "$R/sistema/firefox/sidera-nova-aba.cfg" "$ff/sidera-nova-aba.cfg"
    faz python3 "$PROG/sidera_comum.py" nova-aba ligar || true
}

# ------------------------------------------------------------------ tela de login
# Noctalia Greeter (greetd) no lugar do GDM/SDDM, como em /usr/share/doc/noctalia-greeter/installation.md.
# O gerenciador antigo só é DESATIVADO (não removido) e a troca vale no próximo boot (sem --now, não
# derruba a sessão). Volta: Ctrl+Alt+F3 (ou SSH) → sudo systemctl disable greetd;
# sudo systemctl enable --force <antigo>; sudo systemctl reboot. Backup em /root/backup-greeter-<data>.
tela_de_login() {
    tem systemctl || return 0
    local atual; atual="$(basename "$(readlink /etc/systemd/system/display-manager.service 2>/dev/null || true)" .service)"
    if [ "$atual" = greetd ] && grep -q noctalia-greeter-session /etc/greetd/config.toml 2>/dev/null; then
        aviso "Tela de login"; info "já é o Noctalia Greeter"; return 0
    fi
    case "$GREETER" in
        nao) return 0 ;;
        perguntar)
            aviso "Tela de login"
            info "Hoje: ${atual:-nenhum gerenciador de login}. O Sidera usa o Noctalia Greeter (greetd)."
            info "O atual só é desativado; volta: Ctrl+Alt+F3 → sudo systemctl disable greetd && sudo systemctl enable --force ${atual:-gdm}"
            if ! $SIM && ! $DRY && [ ! -t 0 ]; then info "sem terminal: mantive a tela atual (use --greeter)"; return 0; fi
            pergunta "Trocar a tela de login pelo Noctalia Greeter (vale no próximo boot)?" || return 0 ;;
        sim) aviso "Tela de login" ;;
    esac
    if ! tem noctalia-greeter-session && ! $DRY; then
        case "$DISTRO" in
            fedora) faz "${SUDO[@]}" dnf install -y greetd noctalia-greeter ;;
            arch)   faz "${SUDO[@]}" pacman -S --needed --noconfirm greetd
                    if [ -n "${AJUDA:-}" ]; then faz "$AJUDA" -S --needed --noconfirm noctalia-greeter; fi ;;
        esac
        tem noctalia-greeter-session || { MANUAL+=("Noctalia Greeter (greetd + noctalia-greeter): a tela de login ficou a atual"); return 0; }
    fi
    $DRY && ! tem noctalia-greeter-session && info "[dry-run] instalaria greetd + noctalia-greeter"
    local bk gu G=/var/lib/noctalia-greeter
    bk="/root/backup-greeter-$(date +%Y%m%d-%H%M%S)"
    gu="$(sed -n 's/^user *= *"\(.*\)"/\1/p' /etc/greetd/config.toml 2>/dev/null | head -1 || true)"; gu="${gu:-greetd}"
    info "greetd abre o Noctalia Greeter (usuário $gu); backup em $bk"
    faz "${SUDO[@]}" mkdir -p "$bk"
    [ -e /etc/greetd/config.toml ] && faz "${SUDO[@]}" cp -a /etc/greetd/config.toml "$bk/greetd-config.toml"
    # A fonte Outfit tem de ficar no sistema: o usuário do greeter não enxerga o $HOME.
    if [ -e "$HOME/.local/share/fonts/Outfit/Outfit[wght].ttf" ]; then
        faz "${SUDO[@]}" install -D -m 644 "$HOME/.local/share/fonts/Outfit/Outfit[wght].ttf" "/usr/local/share/fonts/Outfit/Outfit[wght].ttf"
        faz "${SUDO[@]}" fc-cache -f /usr/local/share/fonts/Outfit >/dev/null
    fi
    local cfg; cfg="$(mktemp)"
    printf '%s\n' "# Sidera — greetd abre o Noctalia Greeter. Original em $bk/greetd-config.toml" \
        "[terminal]" "vt = 1" "" "[default_session]" 'command = "/usr/bin/noctalia-greeter-session"' "user = \"$gu\"" > "$cfg"
    faz "${SUDO[@]}" install -D -m 644 "$cfg" /etc/greetd/config.toml
    faz "${SUDO[@]}" systemd-tmpfiles --create noctalia-greeter.conf || true
    faz "${SUDO[@]}" noctalia-greeter-apply-appearance --setup-system || true
    sed "s|@USUARIO@|$(esc_sub "${USER:-$(id -un)}")|g" "$R/sistema/greeter.toml" > "$cfg"
    [ -e "$G/greeter.toml" ] && faz "${SUDO[@]}" cp -a "$G/greeter.toml" "$bk/greeter.toml"
    faz "${SUDO[@]}" install -D -m 644 -o "$gu" -g "$gu" "$cfg" "$G/greeter.toml"
    rm -f "$cfg"
    [ -n "$atual" ] && [ "$atual" != greetd ] && { faz "${SUDO[@]}" systemctl disable "$atual.service" || true; }
    faz "${SUDO[@]}" systemctl enable --force greetd.service
    info "Pronto: o Noctalia Greeter aparece no próximo boot. Cores e papel de parede: Configurações do"
    info "Noctalia → Segurança → Noctalia Greeter → Sincronizar agora (com a sessão Umbriel aberta)."
}

# Tela de boot (Plymouth, tema Órbita). O script guarda o initramfs anterior, confere o novo antes de trocar e só
# mexe no kernel do próximo boot. Falhou: o boot fica como estava e a instalação segue.
tela_de_boot() {
    { $BOOT && [ "$DISTRO" = fedora ]; } || return 0
    aviso "Tela de boot (Órbita, com a Vésper)"
    if ! $DRY && ! { tem dracut && tem plymouth-set-default-theme; }; then info "este sistema não usa o Plymouth com o dracut: pulei"; return 0; fi
    $DRY || info "Refazendo o arquivo de boot (initramfs): leva um ou dois minutos. Não desligue."
    faz "${SUDO[@]}" bash "$R/iso/plymouth-sidera/instalar-neste-pc.sh" aplicar \
        || MANUAL+=("tela de boot do Sidera: não foi aplicada, e o boot continua como estava. Tente em App Sidera → Sistema → Tela de boot")
}

# ------------------------------------------------------------------ arquivos do tema
# coloca <origem no repo> <destino>: backup do destino e cópia; arquivos de texto têm os
# marcadores @HOME@ @IMAGENS@ @DOCUMENTOS@ @SAIDA@ trocados pelos valores detectados.
coloca() {
    local o="$K/$1" d="$2"
    case "$1" in aplicativos/*) o="$R/$1" ;; esac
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

# A Vésper que conversa é um programa à parte. Sem ele neste PC, os botões dela na barra e na Central não teriam o que abrir.
tira_companheira() {
    local p
    for p in "$C/systemd/user" /etc/systemd/user /usr/lib/systemd/user; do [ ! -e "$p/sidera-vesper.service" ] || return 0; done
    if $DRY; then info "[dry-run] sem os botões da Vésper que conversa (programa à parte)"; return; fi
    rm -f "$C/noctalia/90-sidera-vesper.toml"
    sed -i -e '/^start = \[/s/, "vesper"//' -e '/{ type = "sidera\/vesper:botao" }/d' -e 's/^enabled = \[ "sidera\/vesper" \]/enabled = [ ]/' \
        "$HOME/.local/state/noctalia/settings.toml"
}

coloca_constelacao() {
    if $DRY; then info "[dry-run] ${1#"$R"/} → $2"; return; fi
    mkdir -p "$(dirname "$2")"; sed "s|@BIN@|$(esc_sub "$HOME/.local/bin/constelacao")|g" "$1" > "$2"
}

# O código das ferramentas é editado neste repositório (a fonte). Em ~/.local/bin ficam
# links simbólicos para cá: o que muda aqui vale na próxima vez que a ferramenta abrir, e o
# commit automático do app nunca copia código de volta (só grava configurações).
links_ferramentas() {
    aviso "Ferramentas: ~/.local/bin → $R/bin (links)"
    local f d n
    for f in "$R"/bin/*; do
        [ -f "$f" ] || continue                          # pula __pycache__
        n="${f##*/}"; d="$HOME/.local/bin/$n"
        if [ "$(readlink "$d" 2>/dev/null)" = "$f" ]; then continue; fi
        if $DRY; then info "[dry-run] link $d → $f"; continue; fi
        if [ -e "$d" ] || [ -L "$d" ]; then
            mkdir -p "$BK/.local/bin"; cp -a "$d" "$BK/.local/bin/$n"
        fi
        mkdir -p "$HOME/.local/bin"; ln -sfn "$f" "$d"
    done
    # links que apontavam para uma ferramenta que saiu do repositório
    for d in "$HOME"/.local/bin/*; do
        [ -L "$d" ] && [ ! -e "$d" ] && case "$(readlink "$d")" in "$R"/bin/*)
            if $DRY; then info "[dry-run] remove link quebrado $d"; else rm -f "$d"; fi ;; esac
    done
    d="$HOME/.local/share/applications/sidera.desktop"
    cmp -s "$R/aplicativos/sidera.desktop" "$d" || coloca aplicativos/sidera.desktop "$d"
    d="$HOME/.local/share/applications/sidera-sobre.desktop"
    cmp -s "$R/aplicativos/sidera-sobre.desktop" "$d" || coloca aplicativos/sidera-sobre.desktop "$d"
    d="$HOME/.local/share/applications/sidera-atualizacoes.desktop"
    cmp -s "$R/aplicativos/sidera-atualizacoes.desktop" "$d" || coloca aplicativos/sidera-atualizacoes.desktop "$d"
    d="$HOME/.local/share/applications/sidera-galeria.desktop"
    cmp -s "$R/aplicativos/sidera-galeria.desktop" "$d" || coloca aplicativos/sidera-galeria.desktop "$d"
    # Constelação, o monitor de sistema: entrada no menu e ícone (o RPM dele já traz os seus)
    if [ -f "$R/constelacao/constelacao.py" ]; then
        coloca_constelacao "$R/constelacao/aplicativos/local.sidera.Constelacao.desktop" "$HOME/.local/share/applications/local.sidera.Constelacao.desktop"
        coloca_constelacao "$R/constelacao/aplicativos/local.sidera.Constelacao.svg" "$HOME/.local/share/icons/hicolor/scalable/apps/local.sidera.Constelacao.svg"
    fi
    # a Galeria aparece no "Abrir com" (não vira o app padrão)
    if tem update-desktop-database; then faz update-desktop-database "$HOME/.local/share/applications" || true; fi
}

instala_ferramentas() {
    if ! $PACOTE; then links_ferramentas; fi      # no RPM os comandos e o menu já estão em /usr
    # página inicial do Firefox: links para paginas/nova-aba + pasta dados/ (não liga nada no Firefox)
    if tem python3; then faz python3 "$PROG/sidera_comum.py" nova-aba preparar >/dev/null || true; fi
    # "Editar na Galeria" no botão direito do Luciole (desliga em App → Arquivos e mídia)
    if tem python3; then faz env PYTHONPATH="$PROG" python3 -B -c 'import sidera_comum as sc; sc.galeria_menu(True)' || true; fi
    # a mascote como foi escolhida na instalação do sistema (só em conta nova: quem já escolheu fica como está)
    if $PACOTE && tem python3; then faz python3 -B "$PROG/sidera_mascote.py" novo || true; fi
    # foto com o nome e a marca, para o estilo Constelação do bloqueio
    if tem python3; then faz env PYTHONPATH="$PROG" python3 -B -c 'import sidera_comum as sc; sc.bloqueio_imagens()' || true; fi
}

instala_configs() {
    aviso "Arquivos do tema (backup do que existir em $BK)"
    local f
    for f in "$K"/config/noctalia/*.toml; do coloca "config/noctalia/${f##*/}" "$C/noctalia/${f##*/}"; done
    for f in "$K"/config/noctalia/palettes/* "$K"/config/noctalia/templates/*; do
        coloca "${f#"$K"/}" "$C/noctalia/${f#"$K"/config/noctalia/}"
    done
    coloca estado/noctalia-settings.toml        "$HOME/.local/state/noctalia/settings.toml"
    tira_companheira
    # o tema já vem escolhido: sem as boas-vindas do Noctalia por cima (o próprio Noctalia cria este arquivo no fim delas)
    [ -e "${XDG_STATE_HOME:-$HOME/.local/state}/noctalia/.setup-complete" ] || faz touch "${XDG_STATE_HOME:-$HOME/.local/state}/noctalia/.setup-complete"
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
    # No sistema Sidera (a ISO), o terminal mostra o símbolo do Sidera; em outra distro, o logo dela.
    if ! $DRY && grep -qs '^ID=sidera$' "${SIDERA_OS_RELEASE:-/etc/os-release}"; then
        sed -i -e 's|^\(  "type": \)"auto"|\1"kitty-direct"|' -e 's|^\(  "source": \)"auto"|\1"/usr/share/pixmaps/sidera-simbolo.png"|' \
            -e 's|^\(  "width": \)30|\128|' "$C/fastfetch/config.jsonc"
        sed -i 's|^Fedora = .*|Fedora = "\\U000F0AE2"|' "$C/starship.toml"
    fi
    coloca config/fontconfig/conf.d/60-sidera.conf "$C/fontconfig/conf.d/60-sidera.conf"
    coloca config/qt5ct/qt5ct.conf              "$C/qt5ct/qt5ct.conf"
    coloca config/qt6ct/qt6ct.conf              "$C/qt6ct/qt6ct.conf"
    coloca config/xdg-terminals.list            "$C/xdg-terminals.list"
    coloca config/mimeapps.list                 "$C/mimeapps.list"
    coloca config/luciole/settings.toml         "$C/luciole/settings.toml"
    coloca documentos/atalhos-sidera.txt        "$DOCUMENTOS/atalhos-sidera.txt"

    # por pacote os atalhos chamam /usr/libexec/sidera; um histórico antigo ainda traz ~/.local/bin
    if $PACOTE; then faz python3 "$PROG/sidera_migrar.py" textos || true; fi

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
            "$(date +%F)" "$REPO_PESSOA" "$SAIDA" "$IMAGENS" "$DOCUMENTOS" > "$C/sidera/instalacao.conf"
    fi

    aviso "Aparência GTK (escuro, cores originais) e ícones"
    if tem gsettings; then
        faz gsettings set org.gnome.desktop.interface color-scheme prefer-dark || true
        faz gsettings set org.gnome.desktop.interface gtk-theme adw-gtk3-dark || true
        faz gsettings set org.gnome.desktop.interface icon-theme Papirus-Dark || true
        faz gsettings set org.gnome.desktop.interface font-name 'Outfit 11' || true
        faz gsettings set org.gnome.desktop.interface monospace-font-name 'JetBrains Mono 11' || true
    else
        info "gsettings não encontrado: pulei o tema GTK"
    fi
}

# Instalado por RPM: o código é do sistema (só leitura). O app grava cada mudança num repositório git só
# desta pessoa, sem remoto, para o Desfazer e o "último funcionando".
historico_pessoa() {
    aviso "Histórico das suas configurações: $REPO_PESSOA"
    if $DRY; then info "[dry-run] criaria o repositório local"; return; fi
    mkdir -p "$REPO_PESSOA"
    cp -R "$K/config" "$K/estado" "$K/documentos" "$REPO_PESSOA/"
    chmod -R u+rwX "$REPO_PESSOA"
    [ -d "$REPO_PESSOA/.git" ] || git -C "$REPO_PESSOA" init -q -b main
    git -C "$REPO_PESSOA" config user.name Sidera
    git -C "$REPO_PESSOA" config user.email sidera@localhost
    git -C "$REPO_PESSOA" add -A
    git -C "$REPO_PESSOA" diff --cached --quiet || git -C "$REPO_PESSOA" commit -qm "Configurações do Sidera $(cat "$R/VERSAO" 2>/dev/null)"
}

recarrega() {
    aviso "Recarregando"
    # Sem -f: refazer o índice de TODAS as fontes atrasava a primeira entrada; só o que mudou basta.
    tem fc-cache && faz fc-cache >/dev/null
    tem umbriel  && { faz umbriel config validate || true; }
    if tem noctalia; then
        faz noctalia config validate || true
        faz noctalia msg config-reload 2>/dev/null || true
        faz noctalia msg templates-apply 2>/dev/null || true
    fi
}

# ------------------------------------------------------------------ execução
if [ "${#PROCURAR[@]}" -gt 0 ] || [ "${PROCURANDO:-}" = 1 ]; then   # --procurar: só procura, não muda nada
    [ "$DISTRO" = fedora ] || { echo "--procurar é só para o Fedora" >&2; exit 2; }
    [ "${#PROCURAR[@]}" -gt 0 ] || { echo "uso: ./instalar.sh --procurar <pacote…>" >&2; exit 2; }
    for p in "${PROCURAR[@]}"; do
        aviso "$p"
        if instalado "$p"; then info "já instalado"; continue; fi
        if disponivel "$p"; then info "nos repositórios habilitados: dnf install $p"; continue; fi
        alt="$(provedor "$p")"; [ -n "$alt" ] && { info "vem no pacote \"$alt\" (repositórios habilitados)"; continue; }
        mapfile -t fontes < <(fontes_de "$p")
        [ "${#fontes[@]}" -eq 0 ] && { info "não encontrado para o Fedora $(fedora_ver) ($ARQ)"; continue; }
        for f in "${fontes[@]}"; do IFS='|' read -r _ id nome aviso_f <<< "$f"; info "• $nome${aviso_f:+  [$aviso_f]}"; done
    done
    exit 0
fi
if $SO_FERRAMENTAS; then
    instala_ferramentas
    [ -d "$BK" ] && info "Backup do que foi substituído: $BK"
    exit 0
fi
if $PESSOA; then
    instala_configs
    historico_pessoa
    instala_ferramentas
    recarrega
    [ -d "$BK" ] && info "Backup do que foi substituído: $BK"
    aviso "Pronto. Entre na sessão Sidera."
    exit 0
fi
if ! $SO_CONFIGS; then
    if [ "${#SUDO[@]}" -gt 0 ] && ! $DRY; then
        aviso "Vou usar sudo para: pacotes, Flathub, ajustes do sistema (bateria, snapper, fstrim), a tela de login, a tela de boot e a página inicial do Firefox."
    fi
    instala_pacotes
    ajustes_sistema
    fonte_outfit
    tela_de_login
fi
instala_configs
$SO_CONFIGS || instala_ferramentas
$SO_CONFIGS || pagina_firefox
$SO_CONFIGS || tela_de_boot
recarrega

if [ "${#MANUAL[@]}" -gt 0 ]; then
    aviso "Instalar manualmente (não encontrados para $DISTRO)"
    printf '  • %s\n' "${MANUAL[@]}"
fi
if $DRY; then aviso "Dry-run concluído: nada foi alterado."
else aviso "Pronto. Saia e entre de novo na sessão (Umbriel) para tudo valer."
    if [ -d "$BK" ]; then info "Backup do que foi substituído: $BK"; fi   # sem backup não é erro
fi
exit 0
