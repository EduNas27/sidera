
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
	# contas novas usam o zsh, como o Sidera espera
	sed -i 's|^SHELL=.*|SHELL=/usr/bin/zsh|' /etc/default/useradd
	# loja: Flathub completo; o Bazaar entra pelo Flatpak
	install -d /etc/flatpak/remotes.d
	curl -fsSL --retry 3 -o /etc/flatpak/remotes.d/flathub.flatpakrepo https://dl.flathub.org/repo/flathub.flatpakrepo
	flatpak install --system --noninteractive -y flathub io.github.kolunmi.Bazaar
	flatpak list --system --columns=application,branch,size

	if [[ "$kiwi_profiles" == *"Live"* ]]; then
		echo 'livesys_session="sidera"' > /etc/sysconfig/livesys
		cat > /usr/libexec/livesys/sessions.d/livesys-sidera <<-'EOF'
		#!/usr/bin/sh
		# Sidera: na live, entra direto no desktop, com o instalador à vista
		cat >> /etc/greetd/config.toml <<-'CONF'

		[initial_session]
		command = "/usr/libexec/sidera/sessao"
		user = "liveuser"
		CONF
		usermod -s /usr/bin/zsh liveuser
		sed -i -e 's/NoDisplay=true/NoDisplay=false/' /usr/share/applications/liveinst.desktop
		# chaveiro sem senha: a live não tem senha, e sem isto apareceria um pedido em inglês
		install -d -m 700 /home/liveuser/.local/share/keyrings
		printf '[keyring]\ndisplay-name=Login\nctime=0\nmtime=0\nlock-on-idle=false\nlock-after=false\n' > /home/liveuser/.local/share/keyrings/login.keyring
		echo login > /home/liveuser/.local/share/keyrings/default
		chmod 600 /home/liveuser/.local/share/keyrings/login.keyring
		EOF
	fi
fi
