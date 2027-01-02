#!/usr/bin/env bash
# Prova dos RPMs como uma pessoa nova. Roda DENTRO de um Fedora de teste com os pacotes instalados,
# como usuário comum: testar.sh. Muda a configuração de quem roda; nunca use na sua conta.
set -uo pipefail
if [ ! -e /run/.containerenv ]; then echo "só dentro de um contêiner de teste" >&2; exit 2; fi
falhas=0
ok() { if eval "$2"; then echo "ok    $1"; else echo "FALHA $1"; falhas=$((falhas + 1)); fi; }
# shellcheck disable=SC2034  # usada dentro das provas (eval)
H="$HOME/.local/share/sidera/historico"
export PYTHONPATH=/usr/libexec/sidera PYTHONDONTWRITEBYTECODE=1
sc() { python3 -c "import sidera_comum as sc; $1"; }

echo "alias meu=ls" > "$HOME/.zshrc"
sidera-preparar --dry-run >/dev/null 2>&1; ok "dry-run não muda nada" '[ ! -e "$HOME/.config/sidera/instalacao.conf" ]'
sidera-preparar >"$HOME/preparar.log" 2>&1; ok "sidera-preparar termina bem" "[ $? = 0 ]"
ok "guardou o .zshrc antigo" 'grep -q "alias meu" "$HOME"/backup-sidera-*/.zshrc'
ok "nenhum marcador sobrou" '! grep -rIlE "@(HOME|IMAGENS|DOCUMENTOS|SAIDA)@" "$HOME/.config" "$HOME/.local/state"'
ok "nenhum programa na pasta pessoal" '[ -z "$(find "$HOME/.local/bin" "$HOME/.local/share/applications" -name "*sidera*" 2>/dev/null)" ]'
ok "atalhos e botões chamam /usr" '! grep -rnE "local/bin/(sidera|constelacao|umbriel)" "$HOME/.config" "$HOME/.local/state" "$HOME/.local/share/luciole" "$H"'
ok "tudo que os atalhos chamam existe" '[ -z "$(grep -rhoE "/usr/libexec/sidera/[A-Za-z_.-]+" "$HOME/.config" "$HOME/.local/state" "$HOME/.local/share/luciole" | sort -u | while read -r p; do [ -x "$p" ] || [ "${p%.py}" != "$p" ] || echo "$p"; done)" ]'
ok "comandos em /usr/bin" 'for c in sidera sidera-app sidera-captura sidera-galeria constelacao sidera-preparar; do [ -x "$(readlink -f /usr/bin/$c)" ] || exit 1; done'
ok "arquivos do sistema são do root e a pessoa não escreve" '[ -z "$(find /usr/libexec/sidera /usr/share/sidera /usr/lib/sidera \( ! -user root -o -writable ! -type l \) -print -quit)" ]'
ok "nenhum link quebrado" '[ -z "$(find "$HOME/.local" "$HOME/.config" -xtype l)" ]'
ok "sem as boas-vindas do Noctalia" '[ -e "$HOME/.local/state/noctalia/.setup-complete" ]'
ok "umbriel aceita" 'umbriel config validate >/dev/null 2>&1'
ok "noctalia aceita" 'noctalia config validate >/dev/null 2>&1'
ok "histórico começa com a fábrica e a mascote, sem remoto" '[ "$(git -C "$H" rev-list --count HEAD)" = 2 ] && [ -z "$(git -C "$H" remote)" ]'
ok "papéis da Vésper" '[ "$(find "$(xdg-user-dir PICTURES)/Wallpapers/Vesper" -name "*.jpg" | wc -l)" = 52 ]'
ok "Papéis da Vésper: arte do pacote, 11 roupas nos dois cabelos" 'sc "import sidera_papeis as sp; assert str(sp.pasta_arte())==\"/usr/share/sidera-arte-vesper\"; r=sp.roupas(); assert len(r)==11 and all(sp.cabelos(k) for k,_ in r), r"'
ok "Papéis da Vésper: monta e salva os seis" 'sc "import sidera_papeis as sp; from pathlib import Path; [sp._salvar(sp.montar(sp.modelo(i),1920,1080), Path.home()/f\"papel-{i}.png\") for i,_ in sp.modelos()]" && [ "$(find "$HOME" -maxdepth 1 -name "papel-*.png" | wc -l)" = 6 ]'
ok "Papéis da Vésper: animação tem o que precisa" 'sc "import sidera_papeis as sp, sidera_papeis_vivo as v; assert any(p[\"parte\"]==\"vesper\" and p[\"pisca\"] for p in v.cena(sp.modelo(\"moldura\"),1280,720,\"completa\")); import ctypes; ctypes.CDLL(\"libgtk4-layer-shell.so.0\"); import gi; gi.require_version(\"Gtk4LayerShell\",\"1.0\")"'
ok "Papéis da Vésper: na conta nova, a troca pela roupa não aparece" 'sc "import sidera_papeis_troca as t; assert t.comando_vesper() is None"'
ok "atualizações: unidades do sistema e da sessão válidas" '[ -z "$(systemd-analyze verify /usr/lib/systemd/system/sidera-atualiz* 2>&1 | grep -i sidera)" ] && [ -z "$(systemd-analyze --user verify /usr/lib/systemd/user/sidera-avisos* 2>&1 | grep -i "sidera-avisos.*:")" ]'
ok "atualizações: o serviço é só do root, e o app acha o serviço" '[ "$(stat -c "%U %a" /usr/libexec/sidera/sidera-atualizador)" = "root 755" ] && sc "import sidera_atualizacoes as sa; assert sa.tem_servico()"'
ok "atualizações: o ícone da barra passa na conferência do Noctalia" 'noctalia plugins lint /usr/share/sidera/sistema/noctalia/atualizacoes >/dev/null 2>&1'
ok "fonte Outfit" 'fc-list | grep -i outfit >/dev/null'
ok "segunda vez não refaz" 'sidera-preparar | grep "Já configurado" >/dev/null'
ok "app acha guias, página e ajudante" 'sc "assert sc.pasta_docs().is_relative_to(\"/usr/share/sidera\"); assert sc.digital_ajudante_situacao()==\"ok\", sc.digital_ajudante_situacao(); assert sc.nova_aba_autoconfig()==\"ok\", sc.nova_aba_autoconfig(); assert sc.PACOTE.exists(); assert sc.constelacao_instalado(); assert sc.BOOT_SCRIPT.name==\"tela-de-boot\" and sc.BOOT_SCRIPT.exists(); assert sc.CHAMA==\"/usr/libexec/sidera\""'
ok "ajuste grava e vira commit" 'sc "ok,m=sc.aplicar_ajustes(\"terminal\",{\"tam_kitty\":15} if any(i[0]==\"tam_kitty\" for i in sc.AJUSTES[\"terminal\"][\"itens\"]) else {next(i[0] for i in sc.AJUSTES[\"terminal\"][\"itens\"] if i[2]==\"int\"):15}); print(m); assert ok and \"commit\" in m, m"'
ok "Nanquim: plugin da barra passa na conferência do Noctalia" 'noctalia plugins lint /usr/share/sidera/nanquim/noctalia >/dev/null 2>&1'
export XDG_RUNTIME_DIR="$(mktemp -d)"                                # aqui não há sessão gráfica; sem a pasta, o noctalia recusa qualquer recado
ok "Nanquim: conta nova começa no Sidera" 'sc "import sidera_nanquim as sn; assert sn.estilo()==\"sidera\""'
ok "Nanquim: liga pelo pacote, sem nada na pasta pessoal, e volta idêntico" 'sc "import sidera_nanquim as sn; a=sn.SETTINGS.read_bytes(); r=sn.usar(\"nanquim\"); assert r[0], r; t=sn.SETTINGS.read_text(); assert \"/usr/libexec/sidera/sidera-nanquim bloqueou\" in t and \"bloqueio-\" in t and \".local/bin\" not in t, t[-900:]; r=sn.usar(\"sidera\"); assert r[0], r; assert sn.SETTINGS.read_bytes()==a"'
ok "Nanquim: Umbriel e Noctalia aceitam a aparência ligada" 'sc "import sidera_nanquim as sn; assert sn.usar(\"nanquim\")[0]" && umbriel config validate >/dev/null 2>&1 && noctalia config validate >/dev/null 2>&1; r=$?; sc "import sidera_nanquim as sn; sn.usar(\"sidera\")"; [ $r = 0 ]'
ok "nove línguas no pacote, e cada uma traduz" 'sc "import sidera_lingua as sl; c=[x for x,_ in sl.linguas()]; assert len(c)==9, c; [sl.usar(x) for x in c if x!=\"pt\" and (sl.usar(x) or sl.tr(\"Papel de parede\"))==\"Papel de parede\" and 1/0]"'
ok "o idioma escolhido vale ao abrir de novo" 'sc "ok,m=sc.aplicar_ajustes(\"idioma\",{\"idioma\":\"ru\"}); assert ok, m" && sc "import sidera_lingua as sl; assert sl.tr(\"Papel de parede\")==\"Обои\", sl.lingua()" && sc "sc.aplicar_ajustes(\"idioma\",{\"idioma\":\"pt\"})"'
ok "histórico só tem configurações" '[ -z "$(git -C "$H" status --porcelain)" ] && [ ! -e "$H/bin" ]'
ok "voltar ao último que funcionou" 'sc "
sc._ULTIMO_OK.write_text(sc.run(\"git\",\"-C\",str(sc.REPO),\"rev-parse\",\"--short\",\"HEAD~1\")[1].strip()+chr(10))
antes=sc.KITTY_CONF.read_text(); r=sc.restaurar_ultimo_funcionando(); print(r); assert r[0], r; assert sc.KITTY_CONF.read_text()!=antes
assert sc._instalacao()[\"REPO\"]==str(sc.REPO)"'
N="$HOME/.local/state/noctalia/settings.toml"
ok "nada da conta de quem desenvolve" '! grep -rIlE "sidera-material|\"sidera/vesper|yandere-04|casal-5" "$HOME/.config" "$HOME/.local/state" "$H"'
ok "mascote: conta nova segue o computador (em todo lugar)" 'sc "import sidera_mascote as m; assert m.modo()==\"todo\" and m.em(\"papel\") and m.em(\"avisos\")" && grep -q "Vesper/azul-01-constelacao.jpg" "$N" && grep -q "bloqueio-01-constelacao-vesper" "$N" && cmp -s /usr/share/sidera/imagens/mascote/launcher-banner.png "$(xdg-user-dir PICTURES)/Wallpapers/launcher-banner.png"'
ok "mascote: só a estrela" 'sc "import sidera_mascote as m; r=m.definir(\"estrela\"); assert r[0], r" && grep -q "Wallpapers/sidera.png" "$N" && ! grep -q "azul-01\|bloqueio-01" "$N" && grep -q escondida "$HOME/.local/share/sidera/nova-aba/dados/vesper.js" && ! grep -q vesper "$HOME/.config/fastfetch/config.jsonc" && noctalia config validate >/dev/null 2>&1'
ok "mascote: voltar ao de fábrica mantém a escolha" 'sidera-preparar --refazer >/dev/null 2>&1; sc "import sidera_mascote as m; assert m.so_estrela()" && ! grep -q "azul-01\|bloqueio-01" "$N"'
ok "refazer" 'sidera-preparar --refazer >/dev/null 2>&1'
mkdir -p "$HOME/clone/bin"; cp "$HOME/.config/sidera/instalacao.conf" "$HOME/ic"; sed -i "s|^REPO=.*|REPO=\"$HOME/clone\"|" "$HOME/.config/sidera/instalacao.conf"
ok "não mexe em quem usa o repositório" 'sidera-preparar --refazer | grep "Não mudei nada" >/dev/null'
cp "$HOME/ic" "$HOME/.config/sidera/instalacao.conf"
echo "$falhas falhas"; [ "$falhas" = 0 ]
