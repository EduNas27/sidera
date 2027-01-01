#!/usr/bin/env bash
# DENTRO do contêiner: gera a ISO do Sidera a partir da receita oficial do Fedora + a pasta receita/.
# No Fedora 45 a receita oficial é de um commit fixo; em outro (SIDERA_FEDORA, no opcoes.sh), a mais nova do ramo dele.
set -euo pipefail
. /saida/pedido/opcoes.sh; N="${SIDERA_FEDORA:-45}"
COMMIT=daf3593; NOME=Sidera-$N-Andromeda; CACHE=/obra/cache; ESPELHO="${ESPELHO:-https://fedora.c3sl.ufpr.br/linux}"
[ -d /obra/repo ] || { echo "falta /obra/repo: rode pacotes.sh antes" >&2; exit 1; }
[ -d /obra/receita ] || git clone -q -b f45 https://forge.fedoraproject.org/releng/kiwi-descriptions /obra/receita
if [ "$N" != 45 ]; then
    git -C /obra/receita fetch -q origin "+f$N:refs/heads/f$N"; COMMIT=$(git -C /obra/receita rev-parse "f$N"); CACHE=/obra/cache-$N
    echo "receita oficial do Fedora $N: $COMMIT"
fi
R=/obra/receita-sidera; rm -rf "$R"; git -C /obra/receita worktree prune
git clone -q /obra/receita "$R"; git -C "$R" checkout -qf "$COMMIT"
cp /projeto/receita/Sidera.kiwi "$R/"; cp /saida/pedido/sidera.xml "$R/teams/"; cp /projeto/receita/repositorios.xml "$R/repositories/sidera.xml"
sed -i -e "s|<keytable>.*</keytable>|<keytable>$SIDERA_KEYTABLE</keytable>|; s|<timezone>.*</timezone>|<timezone>$SIDERA_FUSO</timezone>|" \
    -e "s|Sidera 45 Andromeda|Sidera 45 $SIDERA_CODINOME|" "$R/Sidera.kiwi"
if [ "$N" != 45 ]; then
    sed -i "s/\b45\b/$N/g" "$R/Sidera.kiwi"
    sed -i "s|/projeto/receita/RPM-GPG-KEY-terra45|/saida/pedido/RPM-GPG-KEY-terra$N|; s|terra45|terra$N|" "$R/repositories/sidera.xml"
fi
# papel de parede e arquivos escolhidos na aba Editar: o KIWI copia root/ para a imagem, como dono root, antes do config.sh
[ ! -d /saida/pedido/raiz ] || cp -RT /saida/pedido/raiz "$R/root"
# os pacotes extras do Sidera entram antes do fim do config.sh oficial
sed -i '/^exit 0$/d' "$R/config.sh"; cat /saida/pedido/opcoes.sh /projeto/receita/config-sidera.sh >> "$R/config.sh"
sed -i -e "s|https://mirrors.fedoraproject.org/metalink?repo=fedora-\$releasever&amp;arch=\$basearch|$ESPELHO/releases/$N/Everything/x86_64/os/|" \
    -e "s|https://mirrors.fedoraproject.org/metalink?repo=updates-released-f\$releasever&amp;arch=\$basearch|$ESPELHO/updates/$N/Everything/x86_64/|" \
    -e 's| sourcetype="metalink"| sourcetype="baseurl"|' "$R/repositories/core.xml"
sed -i -e 's|publisher="Fedora Project"|publisher="EduNasc"|; s|volid="Fedora_Linux" application_id="Fedora_Linux"|volid="Sidera-'"$N"'" application_id="Sidera-'"$N"'"|' "$R/components/liveinstall.xml"
# um trabalhador por núcleo liberado (o padrão usa todos os do PC e gasta memória à toa)
sed -i "s|fscreateoptions=\"-Efragments|fscreateoptions=\"--workers=$(nproc) -Efragments|" "$R/components/liveinstall.xml"
grep -q -- "--workers=" "$R/components/liveinstall.xml" || { echo "a receita do Fedora mudou: reveja fscreateoptions" >&2; exit 1; }
if [ "${SIDERA_COMPACTAR:-menor}" = rapida ]; then       # para testar: menos espera, arquivo maior
    sed -i 's/lzma,level=[0-9]*/zstd,level=3/g; s/-Efragments //g' "$R/components/liveinstall.xml"
    grep -q "zstd,level=3" "$R/components/liveinstall.xml" || { echo "a receita do Fedora mudou: reveja a compactação" >&2; exit 1; }
fi
sed -i '/name="mediawriter"/d' "$R/components/desktops/common.xml"      # gravador do Fedora: não faz parte do Sidera
sed -i 's/--class fedora/--class sidera/' "$R/grub-x86.cfg.iso-template"
rm -rf /obra/sidera-iso; cd "$R"
python3 /projeto/ferramentas/kiwi-sem-root.py
mkdir -p /obra/tmp; kiwi-ng --debug --temp-dir=/obra/tmp --shared-cache-dir=$CACHE --type=iso --profile=Sidera-Live --kiwi-file=Sidera.kiwi system build --description . --target-dir /obra/sidera-iso
iso=$(ls /obra/sidera-iso/*.iso | head -1); cp "$iso" "/saida/$NOME.parcial"; mv "/saida/$NOME.parcial" "/saida/$NOME.iso"
cp /obra/sidera-iso/*.packages "/saida/$NOME.pacotes.txt"
# de qual código-fonte saiu cada pacote: a ISO só pode ser publicada com ele (ferramentas/fontes.py)
rpm --root /obra/sidera-iso/build/image-root -qa --qf '%{NAME}|%{SOURCERPM}|%{VENDOR}\n' | sort > "/saida/$NOME.fontes.txt" \
    && [ -s "/saida/$NOME.fontes.txt" ] || echo "AVISO: sem a lista de código-fonte. Não publique esta ISO." >&2
cd /saida; sha256sum "$NOME.iso" > "$NOME.iso.sha256"; ls -lh "$NOME.iso"
