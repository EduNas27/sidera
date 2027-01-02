#!/usr/bin/env bash
# Gera os RPMs do Sidera num contêiner, sem instalar nem publicar nada.
# Uso: gerar.sh [pasta de saída] [pacote…]   (padrão: ~/.local/opt/sidera-pacotes e todos)
#   pacotes: sidera sidera-login sidera-arte-vesper constelacao sidera-galeria sidera-musica sidera-musica-tui
# Só entra o que está no git (índice atual): arquivos soltos na pasta ficam de fora.
# As novidades (em português, mostradas em "Ver detalhes") ficam em novidades/<pacote>.md e viram o %changelog. Sem a
# versão atual lá, não gera. O Sidera Música vem pronto de ~/Projetos/sidera-musica/dist (ou MUSICA=pasta).
set -euo pipefail
VERSAO=1.6.0
MUSICA_V=1.5.0; TUI_V=1.3.1; LOGIN_V=1.0.0; ARTE_V=1.2.0
FEDORA="${SIDERA_FEDORA:-45}"                              # o sidera-iso pede outro para testar um Fedora novo
IMAGEM=localhost/sidera-montagem:$FEDORA-2               # Fedora + ferramentas de RPM, criada uma vez neste PC
aqui="$(cd "$(dirname "$0")" && pwd)"; repo="$(cd "$aqui/../.." && pwd)"
saida="${1:-$HOME/.local/opt/sidera-pacotes}"; mkdir -p "$saida"; saida="$(cd "$saida" && pwd)"; shift || true
MUSICA="${MUSICA:-$(dirname "$repo")/sidera-musica}"
quais=("$@"); [ $# -gt 0 ] || quais=(sidera sidera-login sidera-arte-vesper constelacao sidera-galeria sidera-musica sidera-musica-tui)
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/fonte" "$tmp/rpm" "$tmp/spec"
podman image exists "$IMAGEM" || printf '%s\n' "FROM registry.fedoraproject.org/fedora:$FEDORA" \
    'RUN dnf -qy install rpm-build desktop-file-utils systemd-rpm-macros gcc python3 createrepo_c rpmlint cpio && dnf clean all' | podman build -q -t "$IMAGEM" -
git -C "$repo" checkout-index -a --prefix="$tmp/fonte/sidera/"
f="$tmp/fonte/sidera"
mv "$f/papeis/arte" "$tmp/fonte/arte"; rm -f "$tmp/fonte/arte/LICENCA"      # o .spec escreve a dele

spec() {   # spec <pacote> <arquivo .spec> <versão> [revisão]: junta as novidades
    python3 - "$1" "$2" "$3" "${4:-1}" "$f/ferramentas/pacotes/novidades/$1.md" > "$tmp/spec/$1.spec" <<'P'
import datetime, re, sys
nome, spec, versao, rev, arq = sys.argv[1:]
sai, achou = [], False
for v, data, corpo in re.findall(r"^## (\S+) \((\d{4}-\d\d-\d\d)\)\n(.*?)(?=^## |\Z)", open(arq).read(), re.M | re.S):
    itens = [l for l in corpo.splitlines() if l.startswith("- ")]
    v = v if "-" in v else f"{v}-1"
    achou |= v == f"{versao}-{rev}" and bool(itens)
    d = datetime.date.fromisoformat(data)
    dia = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[d.weekday()]
    mes = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")[d.month - 1]
    sai.append(f"* {dia} {mes} {d.day:02} {d.year} EduNasc <edunasc@users.noreply.github.com> - {v}\n" + "\n".join(itens).replace("%", "%%") + "\n")
if not achou:
    sys.exit(f"{nome}: falta a versão {versao}-{rev} em novidades/{nome}.md")
print(open(spec).read().rstrip() + "\n\n%changelog\n" + "\n".join(sai))
P
}
montar=()
for q in "${quais[@]}"; do
    case "$q" in
    sidera)             spec $q "$f/ferramentas/pacotes/sidera.spec" $VERSAO; montar+=("$q|$VERSAO|1|/t/fonte") ;;
    sidera-login)       spec $q "$f/ferramentas/pacotes/sidera-login.spec" $LOGIN_V; montar+=("$q|$LOGIN_V|1|/t/fonte") ;;
    sidera-arte-vesper) spec $q "$f/ferramentas/pacotes/sidera-arte-vesper.spec" $ARTE_V; montar+=("$q|$ARTE_V|1|/t/fonte") ;;
    constelacao)
        v="$(sed -n 's/^VERSAO = "\(.*\)"/\1/p' "$f/constelacao/constelacao/__init__.py")"
        spec $q "$f/constelacao/ferramentas/constelacao.spec" "$v" 1; montar+=("$q|$v|1|/t/fonte/sidera/constelacao") ;;
    sidera-galeria)
        v="$(sed -n 's/^VERSAO=//p' "$f/ferramentas/pacotes-galeria/gerar.sh")"; g="$tmp/fonte/galeria"; mkdir -p "$g"
        cp -R "$f/bin/sidera-galeria" "$f/bin/sidera_lingua.py" "$f/bin/idiomas" "$f/LICENSE" "$f/ferramentas/pacotes-galeria/local.sidera.Galeria.svg" "$g/"
        sed -e 's|^Exec=.*|Exec=sidera-galeria %f|' -e 's|^Icon=.*|Icon=local.sidera.Galeria|' "$f/aplicativos/sidera-galeria.desktop" > "$g/sidera-galeria.desktop"
        spec $q "$f/ferramentas/pacotes-galeria/sidera-galeria.spec" "$v"; montar+=("$q|$v|1|/t/fonte/galeria") ;;
    sidera-musica)
        mkdir -p "$tmp/fonte/musica"; cp "$MUSICA/dist/Sidera-Musica-$MUSICA_V-x86_64.rpm" "$tmp/fonte/musica.rpm"; cp "$MUSICA/LICENSE" "$tmp/fonte/musica/"
        python3 "$aqui/licencas.py" npm "$MUSICA" "$tmp/fonte/musica/LICENCAS-npm.txt"
        spec $q "$f/ferramentas/pacotes/sidera-musica.spec" $MUSICA_V 1; montar+=("$q|$MUSICA_V|1|/t/fonte") ;;
    sidera-musica-tui)
        mkdir -p "$tmp/fonte/tui"; cp "$MUSICA/dist/sidera-musica-tui-$TUI_V-1.x86_64.rpm" "$tmp/fonte/tui.rpm"; cp "$MUSICA/LICENSE" "$tmp/fonte/tui/"
        python3 "$aqui/licencas.py" rust "$MUSICA/sidera-musica-tui" "$tmp/fonte/tui/LICENCAS-rust.txt"
        spec $q "$f/ferramentas/pacotes/sidera-musica-tui.spec" $TUI_V 2; montar+=("$q|$TUI_V|2|/t/fonte") ;;
    *) echo "pacote desconhecido: $q" >&2; exit 2 ;;
    esac
done
cat > "$tmp/montar.sh" <<'E2'
set -u; pids=(); nomes=()
for p in musica tui; do [ ! -f /t/fonte/$p.rpm ] || (cd /t/fonte/$p && rpm2cpio ../$p.rpm | cpio -idm --quiet) || exit 1; done
for m in "$@"; do IFS='|' read -r n v r fonte <<< "$m"
    rpmbuild -bb --define "_topdir /tmp/$n" --define '_rpmdir /t/rpm' --define "fonte $fonte" --define "versao $v" --define "revisao $r" \
        --define 'ff /usr/lib64/firefox' --define '_binary_payload w12.zstdio' "/t/spec/$n.spec" > "/t/$n.log" 2>&1 & pids+=($!); nomes+=("$n")
done
ruim=0; for i in "${!pids[@]}"; do wait "${pids[$i]}" || { echo "== falhou: ${nomes[$i]}"; grep -vE '^(\+|warning: line)' "/t/${nomes[$i]}.log" | tail -25; ruim=1; }; done
exit $ruim
E2
podman run --rm --network=none --security-opt label=disable -v "$tmp:/t" "$IMAGEM" bash /t/montar.sh "${montar[@]}"
find "$tmp/rpm" -name '*.rpm' -exec cp -t "$saida/" {} +
find "$tmp/rpm" -name '*.rpm' -printf '%f  %k KB\n' | sort
