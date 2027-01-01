
#======================================
# Sidera
#--------------------------------------
if [[ "$kiwi_profiles" == *"Sidera"* ]]; then
	# tela de login: Noctalia Greeter
	cat > /etc/greetd/config.toml <<-'EOF'
	# Sidera: o greetd abre o Noctalia Greeter
	[terminal]
	vt = 1

	[default_session]
	command = "/usr/bin/noctalia-greeter-session"
	user = "greetd"
	EOF
	systemd-tmpfiles --create noctalia-greeter.conf || :
	install -d -o greetd -g greetd /var/lib/noctalia-greeter
	sed -e '/^\[user\]/,/^$/d' -e 's/^default = "Umbriel"/default = "Sidera"/' \
		/usr/share/sidera/sistema/greeter.toml > /var/lib/noctalia-greeter/greeter.toml
	chown greetd:greetd /var/lib/noctalia-greeter/greeter.toml
	systemctl enable --force greetd.service
	# o keytable da receita só vale para o console antigo; os terminais de texto e a tela de login leem o XKB
	sed -i '/^XKB/d' /etc/vconsole.conf
	printf 'XKBLAYOUT=%s\nXKBMODEL=%s\n' "$SIDERA_XKB" "$SIDERA_XKB_MODELO" >> /etc/vconsole.conf
	[ -z "$SIDERA_XKB_VARIANTE" ] || echo "XKBVARIANT=$SIDERA_XKB_VARIANTE" >> /etc/vconsole.conf
	# o mesmo teclado no desktop e na tela de login (os valores vêm da aba Editar do programa sidera-iso)
	sed -i "/^\[input.keyboard\]/,/^\[input.touchpad\]/{s/^layout .*/layout       = \"$SIDERA_DESKTOP\"/;s/^variant .*/variant      = \"$SIDERA_DESKTOP_VARIANTE\"/;s/^model .*/model        = \"$SIDERA_XKB_MODELO\"/}" \
		/usr/share/sidera/config/umbriel/sidera.toml
	sed -i "/^\[keyboard\]/,/^\[idle\]/s/^layout .*/layout = \"$SIDERA_XKB\"/" /var/lib/noctalia-greeter/greeter.toml
	# acesso remoto (SSH) desligado, como manda a regra de desktop do Fedora; quem precisar liga depois
	systemctl disable sshd.service sshd.socket || :
	# o instalador regrava o vconsole.conf só com KEYMAP: sem o XKB, o terminal de texto e a tela de login ficam em inglês
	install -d /usr/share/anaconda/post-scripts
	cat > /usr/share/anaconda/post-scripts/90-sidera-teclado.ks <<-'EOF'
	%post --log=/root/sidera-teclado.log
	V=/etc/vconsole.conf
	K=$(sed -n 's/^KEYMAP=//p' $V | tr -d '"' | tail -1)
	if [ -n "$K" ] && ! grep -q '^XKBLAYOUT=' $V; then
	    awk -v k="$K" '$1 == k { print "XKBLAYOUT=\"" $2 "\""; if ($3 != "-") print "XKBMODEL=\"" $3 "\""; if ($4 != "-") print "XKBVARIANT=\"" $4 "\""; if ($5 != "-") print "XKBOPTIONS=\"" $5 "\""; exit }' /usr/share/systemd/kbd-model-map >> $V
	fi
	cat $V
	%end
	EOF
	# as escolhas da janela do Sidera que abre antes do instalador (bin/sidera-instalar): da live para o disco
	cat > /usr/share/anaconda/post-scripts/91-sidera-escolhas.ks <<-'EOF'
	%post --nochroot --log=/tmp/sidera-escolhas.log
	D="${ANA_INSTALL_PATH:-/mnt/sysroot}"
	[ -d "$D/etc" ] || exit 0
	install -d -m755 "$D/etc/sidera"
	for f in mascote.conf codecs.conf; do
	    [ ! -f "/etc/sidera/$f" ] || install -m644 -o root -g root "/etc/sidera/$f" "$D/etc/sidera/$f"
	done
	%end
	%post --log=/root/sidera-escolhas.log
	C=/etc/sidera/mascote.conf; M=/usr/libexec/sidera/sidera-mascote-root
	# com a Vésper é como a imagem já vem; só a estrela troca o login e refaz o initramfs (se falhar, fica o de antes)
	if [ -x $M ] && grep -qs '^MODO=estrela' $C; then
	    $M modo=estrela login=0 boot=0 || true
	fi
	restorecon -R /etc/sidera 2>/dev/null || true
	cat $C
	%end
	EOF
	# login com a Vésper, como o boot; quem escolher a estrela na instalação troca os dois
	/usr/libexec/sidera/sidera-mascote-root modo=todo login=1
	# o Cockpit vem junto com o instalador: sem o convite dele acima do login de texto
	ln -sf /dev/null /etc/issue.d/cockpit.issue
	# tela de boot Órbita (vem no pacote sidera-boot); o initramfs da live e o do instalado são gerados depois daqui
	# até o 1.1.0 o tema vinha em /usr/share/sidera/iso; desde o 1.2.0 o pacote sidera-boot já o põe no lugar
	if [ -d /usr/share/sidera/iso/plymouth-sidera/tema ]; then
	install -d /usr/share/plymouth/themes/sidera
	install -m644 /usr/share/sidera/iso/plymouth-sidera/tema/* /usr/share/plymouth/themes/sidera/
	fi
	plymouth-set-default-theme sidera
	# contas novas usam o zsh, como o Sidera espera
	sed -i 's|^SHELL=.*|SHELL=/usr/bin/zsh|' /etc/default/useradd
	# loja: Flathub completo; o Bazaar entra pelo Flatpak (SIDERA_FLATPAKS vem do pedido; vazio = sem loja)
	if [ -n "$SIDERA_FLATPAKS" ]; then
	install -d /etc/flatpak/remotes.d
	curl -fsSL --retry 3 -o /etc/flatpak/remotes.d/flathub.flatpakrepo https://dl.flathub.org/repo/flathub.flatpakrepo
	flatpak install --system --noninteractive -y flathub $SIDERA_FLATPAKS
	flatpak list --system --columns=application,branch,size
	fi

	if [[ "$kiwi_profiles" == *"Live"* ]]; then
		echo 'livesys_session="sidera"' > /etc/sysconfig/livesys
		# fuso sugerido pelo instalador: sem isto aparece Nova York (dá para trocar na tela "Data e hora")
		echo "timezone $SIDERA_FUSO --utc" >> /usr/share/anaconda/interactive-defaults.ks
		# a janela do instalador desiste em 60 s se ele demorar a preparar (PC ou pendrive lento, VM sem aceleração)
		sed -i 's/^\( *\)timeout=60$/\1timeout=1800/' /usr/libexec/anaconda/webui-desktop
		grep -q 'timeout=1800' /usr/libexec/anaconda/webui-desktop || echo "AVISO: o instalador mudou, reveja a espera da janela"
		cat > /usr/libexec/livesys/sessions.d/livesys-sidera <<-'EOF'
		#!/usr/bin/sh
		# Sidera: na live, entra direto no desktop, com o instalador à vista
		cat >> /etc/greetd/config.toml <<-'CONF'

		[initial_session]
		command = "/usr/libexec/sidera/live-sessao"
		user = "liveuser"
		CONF
		usermod -s /usr/bin/zsh liveuser
		# o terminal de texto do 1º boot abre antes de o serviço de idioma responder: fixa o layout (só na live)
		printf 'xkb-layout=br\nxkb-model=abnt2\n' > /etc/kmscon/kmscon.conf
		sed -i -e 's/NoDisplay=true/NoDisplay=false/' -e 's|^Exec=.*|Exec=/usr/libexec/sidera/sidera-instalar|' /usr/share/applications/liveinst.desktop
		# a janela que vem antes do instalador grava as escolhas aqui (só na live)
		install -d -o liveuser -g liveuser /etc/sidera; chown liveuser:liveuser /etc/sidera/*.conf 2>/dev/null || true
		# chaveiro sem senha: a live não tem senha, e sem isto apareceria um pedido em inglês
		install -d -m 700 /home/liveuser/.local/share/keyrings
		printf '[keyring]\ndisplay-name=Login\nctime=0\nmtime=0\nlock-on-idle=false\nlock-after=false\n' > /home/liveuser/.local/share/keyrings/login.keyring
		echo login > /home/liveuser/.local/share/keyrings/default
		chmod 600 /home/liveuser/.local/share/keyrings/login.keyring
		EOF
		sed -i "s/xkb-layout=br.nxkb-model=abnt2/xkb-layout=$SIDERA_XKB\\\\nxkb-model=$SIDERA_XKB_MODELO${SIDERA_XKB_VARIANTE:+\\\\nxkb-variant=$SIDERA_XKB_VARIANTE}/" /usr/libexec/livesys/sessions.d/livesys-sidera
		cat > /usr/libexec/sidera/live-sessao <<-'EOF'
		#!/usr/bin/bash
		# Só na live: prepara a conta, põe "Instalar o Sidera" na barra e abre o desktop.
		# O botão entra no arquivo antes de o Noctalia abrir: num PC lento, pedir a ele falha.
		L="$HOME/.local/state"; mkdir -p "$L/sidera"
		/usr/bin/sidera-preparar --se-preciso >>"$L/sidera/preparar.log" 2>&1 || true
		S="$L/noctalia/settings.toml"
		if [ -f "$S" ] && ! grep -q sidera_instalar "$S"; then
		    sed -i '0,/^end = \[ /s//end = [ "sidera_instalar", /' "$S"
		    printf '\n[widget.sidera_instalar]\nglyph = "device-desktop-down"\ntooltip = "Instalar o Sidera neste computador"\ntype = "custom_button"\n\n[widget.sidera_instalar.actions]\nleft = "exec /usr/libexec/sidera/sidera-instalar"\n' >> "$S"
		fi
		# a janela do instalador nasce pequena demais: abre centralizada, ocupando quase a tela toda
		U="$HOME/.config/umbriel/sidera.toml"
		if [ -f "$U" ] && ! grep -q liveinst "$U"; then
		    printf '\n[[window_rule]]\nmatch.app_id = "^liveinst$"\ndefault_floating = true\ndefault_floating_size = { width = 0.9, height = 0.86 }\ndefault_position = { x = 0, y = 0, anchor = "center" }\n' >> "$U"
		fi
		( for _ in $(seq 60); do sleep 5; notify-send -a Sidera "Bem-vindo ao Sidera" "Você está só experimentando: nada muda no computador. Para instalar, use o primeiro botão do lado direito da barra." && break; done ) &
		exec /usr/libexec/sidera/sessao
		EOF
		chmod 755 /usr/libexec/sidera/live-sessao
	fi
	# comandos da pessoa (aba Editar): rodam por último; se um falhar, a geração para
	if [ -n "$SIDERA_COMANDOS" ]; then
		echo "$SIDERA_COMANDOS" | base64 -d > /tmp/sidera-comandos.sh
		bash -e /tmp/sidera-comandos.sh || { echo "Error: um dos comandos da aba Editar falhou"; exit 1; }
		rm -f /tmp/sidera-comandos.sh
	fi
fi
