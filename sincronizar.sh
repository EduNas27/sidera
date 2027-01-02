#!/usr/bin/env bash
# Sidera — copia as configurações ATUAIS do sistema para este repositório.
# Chamado pelo app/menu Sidera antes de cada commit automático. Não apaga nada fora daqui.
#
# Só configurações: config/, estado/ e a colinha (documentos/atalhos-sidera.txt); a lista
# CONFIG_NO_REPO do sidera_comum.py tem de bater com isto. Código (bin/, aplicativos/,
# sistema/) NUNCA vem para cá: ele é editado no repositório, que é a fonte, e instalado
# com ./instalar.sh --ferramentas (links em ~/.local/bin).
#
# O repositório guarda marcadores no lugar do que é desta máquina: @HOME@, @IMAGENS@,
# @DOCUMENTOS@ e @SAIDA@ (o instalar.sh troca pelos valores detectados). Imagens
# importadas, avatar e player escolhido são pessoais e não vêm para cá.
set -euo pipefail
R="${1:-$(cd "$(dirname "$0")" && pwd)}"          # instalado por RPM, o app passa a pasta do histórico
C="${XDG_CONFIG_HOME:-$HOME/.config}"
mkdir -p "$R/estado" "$R/documentos"
cp_if() { if [ -e "$1" ]; then mkdir -p "$(dirname "$2")"; cp -a "$1" "$2"; fi; }

# Valores desta máquina (gravados pelo instalar.sh; senão, os padrões)
SAIDA="" IMAGENS="" DOCUMENTOS=""
# shellcheck disable=SC1091
[ -r "$C/sidera/instalacao.conf" ] && . "$C/sidera/instalacao.conf"
SAIDA="${SAIDA:-eDP-1}"
IMAGENS="${IMAGENS:-$(xdg-user-dir PICTURES 2>/dev/null || echo "$HOME/Imagens")}"
DOCUMENTOS="${DOCUMENTOS:-$(xdg-user-dir DOCUMENTS 2>/dev/null || echo "$HOME/Documentos")}"
esc_re() { printf '%s' "$1" | sed -e 's/[]\/$*.^|[]/\\&/g'; }

# marcadores <arquivo…>: caminhos e nome da tela desta máquina → @MARCADORES@
marcadores() {
    local f
    for f in "$@"; do
        [ -f "$f" ] || continue
        sed -i \
            -e "s|$(esc_re "$IMAGENS")|@IMAGENS@|g"     -e "s|~/$(esc_re "${IMAGENS#"$HOME"/}")|@IMAGENS@|g" \
            -e "s|$(esc_re "$DOCUMENTOS")|@DOCUMENTOS@|g" -e "s|~/$(esc_re "${DOCUMENTOS#"$HOME"/}")|@DOCUMENTOS@|g" \
            -e "s|$(esc_re "$HOME")|@HOME@|g" \
            -e "s|\\b$(esc_re "$SAIDA")\\b|@SAIDA@|g" \
            -e '/# sidera: detectada$/d' -e '/# sidera: desta tela$/d' \
            "$f"
    done
}

# Noctalia: arquivos (camada base) + camada da interface (o que a UI/IPC grava)
mkdir -p "$R/config/noctalia"
cp -a "$C"/noctalia/*.toml "$R/config/noctalia/"
rsync -a --delete --exclude 'ThinkBlue.json' "$C/noctalia/palettes/"  "$R/config/noctalia/palettes/"
rsync -a --delete "$C/noctalia/templates/" "$R/config/noctalia/templates/"
cp_if "$HOME/.local/state/noctalia/settings.toml" "$R/estado/noctalia-settings.toml"
# com a aparência Nanquim em uso, o repositório guarda a do Sidera: a outra é feita na hora pelo sidera_nanquim.py
NQ="$(dirname "$(readlink -f "$0")")/bin/sidera_nanquim.py"; [ -f "$NQ" ] || NQ=/usr/libexec/sidera/sidera_nanquim.py
if grep -qs '"estilo": "nanquim"' "$C/sidera/nanquim.json" && [ -f "$NQ" ]; then
    python3 "$NQ" sem "$HOME/.local/state/noctalia/settings.toml" > "$R/estado/noctalia-settings.toml.novo" \
        && mv "$R/estado/noctalia-settings.toml.novo" "$R/estado/noctalia-settings.toml"
fi

# Umbriel (sidera-colors.toml e noctalia.toml são gerados pelos templates; o layout por
# teclado, sidera-teclados.toml, é desta máquina)
for f in config.toml sidera.toml; do cp_if "$C/umbriel/$f" "$R/config/umbriel/$f"; done
sed -i 's/, *"sidera-nanquim\.toml"//' "$R/config/umbriel/config.toml"

cp_if "$C/rofi/sidera.rasi"                    "$R/config/rofi/sidera.rasi"
cp_if "$C/rofi/sidera-ajuda.rasi"              "$R/config/rofi/sidera-ajuda.rasi"
cp_if "$C/kitty/kitty.conf"                    "$R/config/kitty/kitty.conf"

# Shell (zsh + starship + fastfetch)
cp_if "$HOME/.zshrc"                           "$R/config/shell/zshrc"
# os blocos do vesper-fetch (pacote à parte) são postos por ele mesmo em cada PC
[ -f "$R/config/shell/zshrc" ] && \
    sed -i -e '/^# >>> vesper-fetch >>>$/,/^# <<< vesper-fetch <<<$/d' "$R/config/shell/zshrc" && \
    sed -i -e '/./,$!d' "$R/config/shell/zshrc" && \
    sed -i -e :a -e '/^\n*$/{$d;N;ba' -e '}' "$R/config/shell/zshrc"
cp_if "$HOME/.zprofile"                        "$R/config/shell/zprofile"
cp_if "$C/starship.toml"                       "$R/config/starship.toml"
cp_if "$C/fastfetch/config.jsonc"              "$R/config/fastfetch/config.jsonc"
# logo do fastfetch apontando para uma imagem pessoal (fora do repositório): no repositório fica "auto"
[ -f "$R/config/fastfetch/config.jsonc" ] && \
    sed -i -E -e "s|(\"source\":[[:space:]]*)\"($(esc_re "$HOME")\|~)/[^\"]*\"|\1\"auto\"|" \
        -e '/"source":[[:space:]]*"auto"/,+0 b' \
        -e 's|("type":[[:space:]]*)"(kitty[a-z-]*\|sixel\|iterm\|chafa\|file[a-z-]*\|data[a-z-]*)"|\1"auto"|' \
        "$R/config/fastfetch/config.jsonc"   # sem imagem própria: logo da distro
cp_if "$C/fontconfig/conf.d/60-sidera.conf"    "$R/config/fontconfig/conf.d/60-sidera.conf"
cp_if "$C/qt5ct/qt5ct.conf"                    "$R/config/qt5ct/qt5ct.conf"
cp_if "$C/qt6ct/qt6ct.conf"                    "$R/config/qt6ct/qt6ct.conf"
cp_if "$C/xdg-terminals.list"                  "$R/config/xdg-terminals.list"
cp_if "$C/mimeapps.list"                       "$R/config/mimeapps.list"
cp_if "$C/luciole/settings.toml"               "$R/config/luciole/settings.toml"   # miniaturas etc. (app → Sistema)

cp_if "$DOCUMENTOS/atalhos-sidera.txt"         "$R/documentos/atalhos-sidera.txt"

marcadores "$R"/config/noctalia/*.toml "$R/estado/noctalia-settings.toml" "$R"/config/umbriel/*.toml \
           "$R/config/rofi/sidera.rasi" "$R/config/kitty/kitty.conf" "$R/documentos/atalhos-sidera.txt" \
           "$R/config/luciole/settings.toml"
# papel montado pelo app (Papéis da Vésper): a imagem só existe neste PC; o repositório leva um que vem junto
sed -i -E 's#^(wallpaper = )"[^"]*/sidera/papeis/[^"/]*\.png"#\1"@IMAGENS@/Wallpapers/Vesper/bloqueio-01-constelacao-vesper.jpg"#' "$R/estado/noctalia-settings.toml"
sed -i -E 's#"[^"]*/sidera/papeis/[^"/]*\.png"#"@IMAGENS@/Wallpapers/Vesper/azul-01-constelacao.jpg"#' "$R/estado/noctalia-settings.toml"
