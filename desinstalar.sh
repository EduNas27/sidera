#!/usr/bin/env bash
# Sidera — desfaz o que o Sidera colocou fora da pasta pessoal, item por item, com pergunta.
#
# Uso:  ./desinstalar.sh             desfaz o que já tem desinstalação (hoje: página inicial do Firefox e tela de boot)
#       ./desinstalar.sh --dry-run   só mostra o que faria; não muda nada
#       ./desinstalar.sh --sim       responde "sim" às perguntas
#
# Itens:
#   firefox  Página inicial do Firefox: tira sidera-nova-aba.js (defaults/pref) e sidera-nova-aba.cfg
#            da pasta do Firefox (Fedora /usr/lib64/firefox, Arch /usr/lib/firefox) e apaga
#            ~/.config/sidera/nova-aba.conf e ~/.local/share/sidera/nova-aba. O Firefox volta à nova
#            aba e à página inicial padrão (o Sidera só usava defaultPref: nada ficou no perfil).
#            Tarefas, notas e atalhos da página ficam no armazenamento do Firefox até você limpar os
#            dados de sites (ou usar Exportar no ⚙ da página antes).
#   boot     Tela de boot: volta ao tema de antes do Sidera e refaz o initramfs (Fedora).
# O resto do tema (configs, pacotes, ajudantes) ainda não tem desinstalação: o instalar.sh guarda
# o que substituiu em ~/backup-sidera-<data>, e o git do repositório tem o histórico.
set -euo pipefail

R="$(cd "$(dirname "$0")" && pwd)"
C="${XDG_CONFIG_HOME:-$HOME/.config}"
D="${XDG_DATA_HOME:-$HOME/.local/share}"
DRY=false; SIM=false
for a in "$@"; do
    case "$a" in
        --dry-run) DRY=true ;;
        --sim|-y)  SIM=true ;;
        -h|--help) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "opção desconhecida: $a (veja --help)" >&2; exit 2 ;;
    esac
done
SUDO=(sudo); [ "$(id -u)" -eq 0 ] && SUDO=()

aviso() { printf '\n\033[1;34m✦ %s\033[0m\n' "$*"; }
info()  { printf '  %s\n' "$*"; }
faz() {
    if $DRY; then printf '  [dry-run]'; printf ' %q' "$@"; echo; else "$@"; fi
}
tem() { command -v "$1" >/dev/null 2>&1; }
pergunta() {
    if $SIM || $DRY || [ ! -t 0 ]; then return 0; fi
    local r; read -r -p "  $1 [S/n] " r
    [[ ! "$r" =~ ^[nN] ]]
}

# Todas as pastas de Firefox conhecidas (pode haver mais de uma: tira de todas).
firefox_pastas() {
    local p d=""
    p="$(command -v firefox 2>/dev/null)" && d="$(dirname "$(readlink -f "$p")")"
    for p in "$d" /usr/lib64/firefox /usr/lib/firefox /opt/firefox; do   # Arch: /usr/lib64 → /usr/lib
        [ -n "$p" ] && [ -f "$p/application.ini" ] && readlink -f "$p"
    done | sort -u
}

desfaz_firefox() {
    aviso "Página inicial do Firefox"
    local ff alvos=() achou=false
    while IFS= read -r ff; do
        [ -n "$ff" ] || continue
        for f in "$ff/defaults/pref/sidera-nova-aba.js" "$ff/sidera-nova-aba.cfg"; do
            [ -e "$f" ] && alvos+=("$f")
        done
    done < <(firefox_pastas)
    if [ -e "$C/sidera/nova-aba.conf" ] || [ -e "$D/sidera/nova-aba" ]; then achou=true; fi
    if [ "${#alvos[@]}" -eq 0 ] && ! $achou; then info "não está instalada: nada a desfazer"; return 0; fi
    [ "${#alvos[@]}" -gt 0 ] && info "arquivos do autoconfig: ${alvos[*]}"
    pergunta "Devolver o Firefox à nova aba e à página inicial padrão?" || return 0
    if [ "${#alvos[@]}" -gt 0 ]; then
        faz "${SUDO[@]}" rm -f -- "${alvos[@]}"
    fi
    faz rm -f -- "$C/sidera/nova-aba.conf"
    faz rm -rf -- "$D/sidera/nova-aba"
    if pgrep -x firefox >/dev/null 2>&1 || pgrep -f '/firefox(-bin)? ' >/dev/null 2>&1; then
        info "Feche e abra o Firefox para valer."
    fi
    if tem flatpak && flatpak info org.mozilla.firefox >/dev/null 2>&1; then
        info "(o Firefox em Flatpak nunca foi alterado)"
    fi
}

desfaz_boot() {
    aviso "Tela de boot"
    if ! tem plymouth-set-default-theme || [ "$(plymouth-set-default-theme)" != sidera ]; then info "não é a do Sidera: nada a desfazer"; return 0; fi
    pergunta "Voltar à tela de boot anterior (refaz o initramfs, um ou dois minutos)?" || return 0
    faz "${SUDO[@]}" bash "$R/iso/plymouth-sidera/instalar-neste-pc.sh" voltar
}

desfaz_atualizacoes() {
    aviso "Atualizações do Fedora pelo app"
    if rpm -q sidera-app >/dev/null 2>&1 || [ ! -e /usr/libexec/sidera/sidera-atualizador ]; then info "não foram ligadas por aqui: nada a desfazer"; return 0; fi
    pergunta "Tirar o serviço de atualizações e os pontos de restauração que ele guardou?" || return 0
    faz "${SUDO[@]}" bash "$R/sistema/atualizacoes/ligar.sh" desligar
    for u in sidera-avisos.timer sidera-avisos-barra.path; do faz systemctl --user disable --now "$u" || true; done
    faz rm -f -- "$C"/systemd/user/sidera-avisos{.timer,.service,-barra.path,-barra.service}
}

[ -d "$R/sistema/firefox" ] || { echo "rode de dentro do repositório do Sidera" >&2; exit 2; }
$DRY || { [ "${#SUDO[@]}" -gt 0 ] && aviso "Pode pedir a senha (sudo) para tirar arquivos da pasta do Firefox e refazer o boot."; }
desfaz_firefox
desfaz_boot
desfaz_atualizacoes

if $DRY; then aviso "Dry-run concluído: nada foi alterado."
else aviso "Pronto."
fi
