#!/usr/bin/env bash
# Prova, sem gerar nada, que a lista de pacotes resolve com TODAS as peças desligadas e nenhuma volta (~1 min).
# Uso: testes/simular.sh   Precisa dos RPMs da última geração, em saida/pedido/rpms.
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
PYTHONDONTWRITEBYTECODE=1 XDG_CONFIG_HOME="$T/vazio" python3 - "$raiz" "$T" <<'P'
import sys, xml.etree.ElementTree as ET
raiz, t = sys.argv[1:]; sys.path.insert(0, raiz + "/ferramentas")
import montador as m
e = m.escolhas()
for p in m.pecas():
    m.ligar(e, p["id"], False)
r = ET.fromstring(m.receita(e, []))
open(t + "/base", "w").write("\n".join(x.get("name") for x in r.iter("package") if x.get("name") not in ("sidera-release", "sidera-logos")) + "\n")
open(t + "/fora", "w").write(",".join(x.get("name") for x in r.iter("ignore")))
P
podman run --rm -v "$T:/s:ro" -v "$raiz/saida/pedido/rpms:/rpms:ro" --security-opt label=disable localhost/sidera-iso-pacotes:45 bash -c '
    mkdir /tmp/repo; cp /rpms/*.rpm /tmp/repo; createrepo_c -q /tmp/repo
    dnf install --assumeno --installroot=/tmp/raiz --use-host-config --releasever=45 --nogpgcheck --repofrompath "loc,file:///tmp/repo" \
        --repofrompath "terra,https://repos.fyralabs.com/terra45" --setopt=excludepkgs="$(cat /s/fora)" @core $(cat /s/base) 2>&1 || true' > "$T/r"
grep -q "Transaction Summary" "$T/r" || { echo "FALHA: não resolve"; grep -A20 "Problem\|Failed\|No match" "$T/r" | head -30; exit 1; }
falhas=0; for p in $(tr , ' ' < "$T/fora"); do if grep -qE "^ +$p +(x86_64|noarch) " "$T/r"; then echo "FALHA: $p voltou"; falhas=1; fi; done
grep -A3 "Transaction Summary" "$T/r"; [ $falhas = 0 ] && echo "ok: resolve e nenhuma peça desligada voltou"
