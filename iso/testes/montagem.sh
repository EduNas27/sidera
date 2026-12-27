#!/usr/bin/env bash
# Prova, sem gerar ISO (~1 min), que as escolhas da aba Editar chegam aos pacotes de identidade e à receita do KIWI.
# Uso: testes/montagem.sh   Precisa dos dois contêineres e da receita do Fedora já baixados (vêm com a primeira geração).
set -euo pipefail
raiz="$(cd "$(dirname "$0")/.." && pwd)"; T="$(mktemp -d)"; V=sidera-iso-prova-$$; trap 'rm -rf "$T"; podman volume rm -f $V >/dev/null' EXIT
mkdir -p "$T/pedido/rpms" "$T/minha/etc/sidera-prova" "$T/obra" "$T/saida"; echo oi > "$T/minha/etc/sidera-prova/a"; chmod 700 "$T/minha/etc"
SIDERA="$(PYTHONDONTWRITEBYTECODE=1 XDG_CONFIG_HOME="$T/vazio" python3 - "$raiz" "$T" <<'P'
import sys
from pathlib import Path
raiz, t = sys.argv[1:]; sys.path.insert(0, raiz + "/ferramentas")
import montador as m
e = m.escolhas() | {"edicao": "Pégaso Azul", "teclado": "intl", "fuso": "America/Manaus", "pasta_sistema": t + "/minha", "papel": str(m.SIDERA / "imagens/Wallpapers/sidera.png"), "comandos": "echo 'fim' > /etc/prova-fim"}
p = Path(t) / "pedido"
(p / "sidera.xml").write_text(m.receita(e, [])); (p / "opcoes.sh").write_text(m.opcoes(e)); m.sobrepor(e, p / "raiz")
print(m.SIDERA)
P
)"
podman run --rm --network=none --security-opt label=disable -v "$raiz:/projeto:ro" -v "$SIDERA:/sidera:ro" -v "$T/pedido:/pedido" localhost/sidera-iso-pacotes:45 bash -c '
    set -e
    sed "s|cp /pedido/rpms/\*.rpm /obra/repo/||" /projeto/ferramentas/pacotes.sh > /tmp/p.sh; bash /tmp/p.sh >/dev/null
    cd /tmp; rpm2cpio /obra/repo/sidera-release-*.rpm | cpio -idm --quiet; grep -E "^(VERSION|PRETTY|VERSION_CODENAME)" usr/lib/os-release; cat usr/lib/fedora-release'
cat > "$T/prova.sh" <<'P'
set -euo pipefail
mkdir -p /obra/repo /tmp/b /saida; cp -a /velha/receita /obra/receita; cp -r /pedido /saida/pedido
printf '#!/bin/bash\nexit 77\n' > /tmp/b/kiwi-ng; chmod +x /tmp/b/kiwi-ng
PATH=/tmp/b:$PATH bash /projeto/ferramentas/iso.sh >/tmp/l 2>&1 && r=0 || r=$?; [ $r = 77 ] || { tail /tmp/l; exit 1; }
cd /obra/receita-sidera; grep -E "keytable|timezone|specification" Sidera.kiwi; bash -n config.sh; tail -8 config.sh
mkdir -p /obra/img/etc; 
python3 - <<'Y'
from kiwi.utils.sync import DataSync
import logging; logging.disable()
DataSync('/obra/receita-sidera/root/', '/obra/img').sync_data(options=['-r','-p','-t','-D','-H','-X','-A','--one-file-system','--links'])
Y
find /obra/img -printf '%m %u:%g %P\n' | sort -k3
P
podman run --rm --network=none --security-opt label=disable -v "$raiz:/projeto:ro" -v "$T/pedido:/pedido:ro" -v "$T/prova.sh:/prova.sh:ro" -v "$V:/obra" -v sidera-iso-obra:/velha:ro localhost/sidera-iso-ferramentas:45 bash /prova.sh
