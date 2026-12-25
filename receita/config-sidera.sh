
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
	printf 'XKBLAYOUT=br\nXKBMODEL=abnt2\n' >> /etc/vconsole.conf
	# o Cockpit vem junto com o instalador: sem o convite dele acima do login de texto
	ln -sf /dev/null /etc/issue.d/cockpit.issue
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
		# botão "Instalar o Sidera" na barra, só na live
		install -d /home/liveuser/.config/systemd/user/graphical-session.target.wants
		printf '[Unit]\nDescription=Botão de instalar\nAfter=graphical-session.target\n[Service]\nExecStart=/usr/bin/python3 /usr/libexec/sidera/live-botao\n' > /home/liveuser/.config/systemd/user/sidera-instalar.service
		ln -sf ../sidera-instalar.service /home/liveuser/.config/systemd/user/graphical-session.target.wants/sidera-instalar.service
		# chaveiro sem senha: a live não tem senha, e sem isto apareceria um pedido em inglês
		install -d -m 700 /home/liveuser/.local/share/keyrings
		printf '[keyring]\ndisplay-name=Login\nctime=0\nmtime=0\nlock-on-idle=false\nlock-after=false\n' > /home/liveuser/.local/share/keyrings/login.keyring
		echo login > /home/liveuser/.local/share/keyrings/default
		chmod 600 /home/liveuser/.local/share/keyrings/login.keyring
		EOF
		cat > /usr/libexec/sidera/live-botao <<-'EOF'
		# Só na live: põe "Instalar o Sidera" na barra e avisa uma vez.
		import subprocess, sys, time
		sys.path.insert(0, "/usr/share/sidera/bin")
		import sidera_comum as sc
		for _ in range(120):
		    if sc.nmsg("config-get", "bar")[0]: break
		    time.sleep(5)
		W = "sidera_instalar"
		for chave, lit in (("type", '"custom_button"'), ("glyph", '"device-desktop-down"'),
		                   ("tooltip", '"Instalar o Sidera neste computador"'), ("actions.left", '"exec liveinst"')):
		    sc.cfg_set_literal(f"widget.{W}.{chave}", lit)
		lados = sc.barra_widgets()
		if not any(W in ws for ws in lados.values()):
		    lados["end"].insert(0, W)
		    print(sc.barra_definir(lados, "botão de instalar"))
		subprocess.run(["notify-send", "-a", "Sidera", "Bem-vindo ao Sidera", "Você está só experimentando: nada muda no computador. Para instalar, use o primeiro botão da barra, à direita."])
		EOF
	fi
fi
