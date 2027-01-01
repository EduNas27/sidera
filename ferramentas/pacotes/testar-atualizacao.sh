#!/usr/bin/env bash
# Prova da atualização. Roda DENTRO de um Fedora de teste, como usuário comum, em duas vezes:
#   testar-atualizacao.sh antes    com o pacote antigo: configura a conta e faz escolhas próprias
#   testar-atualizacao.sh depois   já com os pacotes novos: confere a passagem e as escolhas
#   testar-atualizacao.sh clone    conta que usava uma pasta clonada (~/clone) passa para o pacote
set -uo pipefail
[ -e /run/.containerenv ] || { echo "só dentro de um contêiner de teste" >&2; exit 2; }
falhas=0; G="$HOME/guardado"; export PYTHONDONTWRITEBYTECODE=1
ok() { if eval "$2"; then echo "ok    $1"; else echo "FALHA $1"; falhas=$((falhas + 1)); fi; }
# o que a pessoa escolheu: tudo, menos o caminho dos programas
escolhas() { cat "$HOME"/.config/{umbriel/sidera.toml,kitty/kitty.conf,noctalia/20-widgets.toml,rofi/sidera.rasi,starship.toml} "$HOME/.zshrc" "$HOME/.local/state/noctalia/settings.toml" \
    | sed -E 's#(\$HOME/\.local/bin|~/\.local/bin|/usr/libexec/sidera)/#PROG/#g'; }
muda() {
    sed -i -E 's/^font_size +.*/font_size 17/' "$HOME/.config/kitty/kitty.conf"; grep -q '^font_size 17' "$HOME/.config/kitty/kitty.conf" || echo "FALHA a preparação do teste"; echo "# linha minha" >> "$HOME/.config/umbriel/sidera.toml"
    echo "alias meu=ls" >> "$HOME/.zshrc"; mkdir -p "$HOME/.local/bin"
    printf '#!/bin/sh\n' > "$HOME/.local/bin/sidera-outro"; chmod +x "$HOME/.local/bin/sidera-outro"
    printf '[keybinds]\n"Mod+Shift+V" = { action = "spawn sh -c '"'"'$HOME/.local/bin/sidera-outro conversa'"'"'", repeat = false }\n' > "$HOME/.config/umbriel/meu.toml"
    mkdir -p "$G"; escolhas > "$G/escolhas"
}
confere() {
    ok "as escolhas são as mesmas" 'diff <(escolhas) "$G/escolhas"'
    ok "nenhum atalho do Sidera aponta para a pasta pessoal" '! grep -rnE "local/bin/(sidera-app|sidera-launcher|sidera_|constelacao)|share/sidera/bin|clone/bin" "$HOME/.config" "$HOME/.local/state"'
    ok "o programa de outro projeto ficou como estava" 'grep -q "HOME/.local/bin/sidera-outro" "$HOME/.config/umbriel/meu.toml" && [ -x "$HOME/.local/bin/sidera-outro" ]'
    ok "links e atalhos antigos saíram" '[ -z "$(find "$HOME/.local/bin" -type l ! -name sidera-estudio-voz)" ] && [ ! -L "$HOME/.local/bin/sidera-estudio-voz" -o -d "$HOME/clone" ] && [ ! -e "$HOME/.local/share/applications/sidera.desktop" ]'
    ok "há backup" 'ls "$HOME"/backup-sidera-*/.config/umbriel/sidera.toml >/dev/null'
    ok "umbriel e noctalia aceitam" 'umbriel config validate >/dev/null 2>&1 && noctalia config validate >/dev/null 2>&1'
    ok "o app abre o código do sistema e grava no histórico" 'PYTHONPATH=/usr/libexec/sidera python3 -c "import sidera_comum as sc; assert str(sc.DADOS)==\"/usr/share/sidera\"; assert sc.REPO.name==\"historico\", sc.REPO; ok,m=sc.aplicar_ajustes(\"terminal\",{next(i[0] for i in sc.AJUSTES[\"terminal\"][\"itens\"] if i[2]==\"int\"):16}); assert ok and \"commit\" in m, m"'
    ok "nenhum link quebrado" '[ -z "$(find "$HOME/.local" "$HOME/.config" -xtype l)" ]'
}
case "${1:-}" in
antes)  sidera-preparar > "$HOME/preparar.log" 2>&1; muda; ok "a conta antiga usa links" '[ -L "$HOME/.local/bin/sidera-app" ]' ;;
depois)
    ok "antes de entrar de novo, os links antigos ainda servem" '[ -x "$(readlink -f "$HOME/.local/bin/sidera-app")" ]'
    sidera-preparar --se-preciso; confere
    escolhas > "$G/2"; sidera-preparar --se-preciso; ok "a segunda entrada não muda nada" 'diff <(escolhas) "$G/2"' ;;
clone)
    cp -R /fonte "$HOME/clone"; git -C "$HOME/clone" init -q; (cd "$HOME/clone" && ./instalar.sh --so-configs --sim && ./instalar.sh --ferramentas --sim) > "$HOME/clone.log" 2>&1; muda
    antes="$(cd "$HOME/clone" && find . -path ./.git -prune -o -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum)"
    ok "sem pedir, não mexe" 'sidera-preparar | grep -q "Não mudei nada"'
    sidera-preparar --migrar; confere
    ok "o clone ficou intacto" '[ "$(cd "$HOME/clone" && find . -path ./.git -prune -o -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum)" = "$antes" ]' ;;
*) sed -n '2,6p' "$0"; exit 2 ;;
esac
echo "$falhas falhas"; [ "$falhas" = 0 ]
