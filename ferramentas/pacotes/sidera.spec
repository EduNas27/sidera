# Sidera em partes: o "sidera" é só o metapacote. A lista de novidades entra pelo gerar.sh (novidades/sidera.md).
%global prog %{_libexecdir}/sidera
%global dados %{_datadir}/sidera
%global temas %{_datadir}/plymouth/themes
Name:           sidera
Version:        %{versao}
Release:        1%{?dist}
Summary:        Sidera completo: instala e mantém juntas todas as partes
License:        MIT
URL:            https://github.com/sideralinux/sidera
Vendor:         EduNasc
BuildArch:      noarch
BuildRequires:  desktop-file-utils
BuildRequires:  python3
BuildRequires:  systemd-rpm-macros
Requires:       %{name}-app = %{version}-%{release}
Requires:       %{name}-tema = %{version}-%{release}
Requires:       %{name}-boot = %{version}-%{release}
Recommends:     constelacao
Recommends:     %{name}-papeis = %{version}-%{release}
Recommends:     %{name}-arte-vesper
Recommends:     %{name}-login
Recommends:     sidera-musica
Recommends:     sidera-musica-tui
Suggests:       %{name}-firefox
Suggests:       %{name}-snapshots

%description
Metapacote do Sidera. Na tela de login, escolha "Sidera": a sua conta é
configurada na primeira entrada, com backup do que existir.

%package app
Summary:        App Sidera: ajustes do desktop em janela e no terminal
License:        MIT
Requires:       sidera-galeria >= 1.1.1
Requires:       noctalia >= 5.8
Requires:       umbriel >= 1.1
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       python3-pillow
Requires:       python3-textual
Requires:       gtk4
Requires:       libadwaita >= 1.7
Requires:       gnome-desktop4
Requires:       gtk4-layer-shell
Requires:       glib2
Requires:       git-core
Requires:       rsync
Requires:       procps-ng
Requires:       findutils
Requires:       desktop-file-utils
Requires:       hicolor-icon-theme
Requires:       libnotify
Requires:       playerctl
Requires:       pipewire-utils
Requires:       polkit
Requires:       dnf5
Requires:       python3-libdnf5
Requires:       python3-rpm
# pontos de restauração: só agem em disco Btrfs
Requires:       btrfs-progs
Requires:       grubby
Requires:       systemd
Requires:       grim
Requires:       rofi
Requires:       kitty
Requires:       cliphist
Requires:       wl-clipboard
Requires:       xdg-user-dirs
Requires:       xdg-utils
Recommends:     %{name}-tema = %{version}-%{release}
Recommends:     %{name}-boot = %{version}-%{release}
Recommends:     flatpak
Recommends:     gpu-screen-recorder
Recommends:     gstreamer1-plugin-libav
Recommends:     (ffmpeg or ffmpeg-free)
Recommends:     fprintd
Recommends:     fprintd-pam
Recommends:     dmidecode
Recommends:     pciutils
Recommends:     usbutils
%description app
Papel de parede, bloqueio, atalhos, teclado, bateria, atualizações e o resto
dos ajustes do Sidera, sem editar arquivos.

%package tema
Summary:        Visual, sessão e padrões do Sidera sobre o Noctalia e o Umbriel
License:        MIT AND OFL-1.1
Requires:       %{name}-app = %{version}-%{release}
Requires:       luciole
Requires:       xdg-desktop-portal-umbriel
Requires:       xdg-desktop-portal-gtk
Requires:       gnome-keyring
Requires:       gnome-keyring-pam
Requires:       jetbrains-mono-fonts
Requires:       google-noto-color-emoji-fonts
Requires:       google-noto-sans-symbols-fonts
Requires:       gdouros-symbola-fonts
Requires:       nerdfontssymbolsonly-nerd-fonts
Requires:       papirus-icon-theme
Requires:       adw-gtk3-theme
Requires:       qt5ct
Requires:       qt6ct
Requires:       zsh
Requires:       zsh-autosuggestions
Requires:       zsh-syntax-highlighting
Requires:       starship
Requires:       fastfetch
Recommends:     loupe
Recommends:     showtime
Recommends:     papers
%description tema
Barra em cápsulas, launcher, widgets, tela de bloqueio, fonte e a sessão
"Sidera" da tela de login. Os padrões ficam em /usr/share/sidera; as escolhas
de cada pessoa ficam na conta dela e as atualizações não as trocam.

%package boot
Summary:        Telas de boot do Sidera (Plymouth): Órbita e Nanquim
License:        MIT AND LicenseRef-EduNasc-Todos-os-direitos-reservados
Requires:       plymouth
Requires:       plymouth-scripts
Requires:       plymouth-plugin-script
Requires:       plymouth-plugin-label
Requires:       dracut
%description boot
Traz o tema. Quem liga ou desliga é o App Sidera, em Sistema, Tela de boot:
instalar este pacote não muda o boot nem refaz o initramfs.

%package papeis
Summary:        Papéis de parede da Vésper, a mascote do Sidera
License:        LicenseRef-EduNasc-Todos-os-direitos-reservados
%description papeis
Papéis de parede em 2560x1440 (roupas, datas, Yandere, chibi e o elenco) e fundos de bloqueio.

%package firefox
Summary:        Página inicial do Sidera na nova aba do Firefox
License:        MIT
Requires:       %{name}-app = %{version}-%{release}
Requires:       firefox
%description firefox
Liga a página ao Firefox do Fedora. Só age para quem ligar em App Sidera, Navegador.

%package snapshots
Summary:        Snapshot do sistema antes e depois de cada dnf
License:        MIT
Requires:       snapper
Requires:       libdnf5-plugin-actions
%description snapshots
Para quem usa Btrfs com o snapper já configurado para a raiz.

%install
D=%{buildroot}%{dados}; P=%{buildroot}%{prog}
install -d $D/docs $P %{buildroot}%{_bindir} %{buildroot}%{_datadir}/applications %{buildroot}%{temas}
cd %{fonte}/sidera
cp -R config estado documentos paginas papeis sistema imagens nanquim instalar.sh sincronizar.sh pacotes.conf LICENSE LICENCA-ARTE THIRD_PARTY_NOTICES.md $D/
cp docs/*.md $D/docs/
echo "%{version}" > $D/VERSAO
python3 ferramentas/pacotes/fabrica.py $D                          # o que é da conta de quem desenvolve não vai no pacote

# programas: tudo em /usr/libexec/sidera; em /usr/bin, só os comandos que a pessoa usa
cp -R bin/. $P/
rm -f $P/sidera-galeria $P/sidera-estudio-voz                       # a Galeria tem pacote próprio; o estúdio é ferramenta de quem desenvolve
ln -s /usr/lib/sidera/galeria/sidera-galeria $P/sidera-galeria
for f in sidera sidera-app sidera-ajuda sidera-captura sidera-launcher sidera-navegador sidera-rapido; do ln -s ../libexec/sidera/$f %{buildroot}%{_bindir}/$f; done
install -Dm755 ferramentas/pacotes/sidera-preparar %{buildroot}%{_bindir}/sidera-preparar
install -Dm755 ferramentas/pacotes/sessao $P/sessao
# quem vem da 1.1.0 tem links pessoais para cá até entrar de novo na sessão: sai na 1.3
install -d $D/bin; for f in $P/*; do [ ! -f "$f" ] || ln -s ../../../libexec/sidera/${f##*/} $D/bin/${f##*/}; done

# os padrões chamam os programas do sistema, nunca a pasta pessoal
find $D/config $D/estado -type f -exec sed -i -E 's#(\$HOME|~)/\.local/bin/(sidera[a-z_-]*(\.py)?|constelacao|umbriel-touchpad-toggle)#%{prog}/\2#g' {} +
for f in aplicativos/*.desktop; do
  sed -E -e 's#^Exec=sh -c "exec .*/(sidera-galeria) .*#Exec=\1 %%f#' -e 's#sh -c "[\\]+\$HOME/\.local/bin/([^"]*)"#\1#' $f > %{buildroot}%{_datadir}/applications/${f##*/}
done
rm %{buildroot}%{_datadir}/applications/sidera-galeria.desktop

# ajudante com senha de administrador
sed -i 's|/usr/local/libexec/sidera-digital-root|%{prog}/sidera-digital-root|g' $D/sistema/sidera-digital-root $D/sistema/org.sidera.digital.policy
install -Dm755 $D/sistema/sidera-digital-root $P/sidera-digital-root
install -Dm644 $D/sistema/org.sidera.digital.policy %{buildroot}%{_datadir}/polkit-1/actions/org.sidera.digital.policy

# boot e login com a Vésper ou com a estrela
mv $D/sistema/sidera-mascote-root $P/sidera-mascote-root; chmod 755 $P/sidera-mascote-root
mv $D/sistema/org.sidera.mascote.policy %{buildroot}%{_datadir}/polkit-1/actions/org.sidera.mascote.policy
# estilo da tela de login
mv $D/sistema/sidera-login-root $P/sidera-login-root; chmod 755 $P/sidera-login-root
mv $D/sistema/org.sidera.login.policy %{buildroot}%{_datadir}/polkit-1/actions/org.sidera.login.policy

# atualizações: o serviço do sistema (com polkit), os temporizadores e o aviso na sessão
A=$D/sistema/atualizacoes
install -Dm755 $A/sidera-atualizador $P/sidera-atualizador
install -Dm644 $A/sidera_pontos.py $P/sidera_pontos.py
install -Dm644 -t %{buildroot}%{_unitdir} $A/sidera-atualizador.service $A/sidera-atualizacoes.service $A/sidera-atualizacoes.timer $A/sidera-atualizacoes-reinicio.service
install -Dm644 -t %{buildroot}%{_userunitdir} $A/sidera-avisos.service $A/sidera-avisos.timer $A/sidera-avisos-barra.service $A/sidera-avisos-barra.path
install -Dm644 $A/org.sidera.Atualizacoes1.conf %{buildroot}%{_datadir}/dbus-1/system.d/org.sidera.Atualizacoes1.conf
install -Dm644 $A/org.sidera.Atualizacoes1.service %{buildroot}%{_datadir}/dbus-1/system-services/org.sidera.Atualizacoes1.service
install -Dm644 $A/org.sidera.atualizacoes.policy %{buildroot}%{_datadir}/polkit-1/actions/org.sidera.atualizacoes.policy
install -Dm644 $A/org.sidera.atualizacoes.rules %{buildroot}%{_datadir}/polkit-1/rules.d/org.sidera.atualizacoes.rules
rm -r $A
# ligados de fábrica: quem decide o que acontece são as escolhas no app, não o systemctl
install -d %{buildroot}%{_unitdir}/timers.target.wants %{buildroot}%{_unitdir}/multi-user.target.wants %{buildroot}%{_userunitdir}/graphical-session.target.wants
ln -s ../sidera-atualizacoes.timer %{buildroot}%{_unitdir}/timers.target.wants/
ln -s ../sidera-atualizacoes-reinicio.service %{buildroot}%{_unitdir}/multi-user.target.wants/
ln -s ../sidera-avisos.timer ../sidera-avisos-barra.path %{buildroot}%{_userunitdir}/graphical-session.target.wants/
install -d %{buildroot}%{_sharedstatedir}/sidera/atualizacoes

# tela de boot: os temas já ficam onde o Plymouth procura; quem aplica é o app (ou a ISO)
cp -R iso/plymouth-sidera/tema %{buildroot}%{temas}/sidera
for t in estrela nanquim-pb nanquim-cor; do                    # os outros são o mesmo, com alguns arquivos trocados
    cp -R iso/plymouth-sidera/tema %{buildroot}%{temas}/sidera-$t
    rm %{buildroot}%{temas}/sidera-$t/sidera.plymouth; cp iso/plymouth-sidera/tema-$t/* %{buildroot}%{temas}/sidera-$t/
done
install -Dm755 iso/plymouth-sidera/instalar-neste-pc.sh $P/tela-de-boot

# PC lento ou máquina virtual sem aceleração: preparar o vídeo na 1ª vez passa do limite padrão e a sessão cairia
install -d %{buildroot}%{_userunitdir}/umbriel.service.d
printf '[Service]\nTimeoutStartSec=600\n' > %{buildroot}%{_userunitdir}/umbriel.service.d/10-sidera.conf
install -Dm644 $D/sistema/90-sidera-bateria.rules %{buildroot}%{_udevrulesdir}/90-sidera-bateria.rules
install -Dm644 $D/sistema/61-sidera-teclado.hwdb %{buildroot}%{_udevhwdbdir}/61-sidera-teclado.hwdb
install -Dm644 $D/sistema/snapper.actions %{buildroot}%{_sysconfdir}/dnf/libdnf5-plugins/actions.d/snapper.actions
install -Dm644 $D/sistema/firefox/sidera-nova-aba.js %{buildroot}%{ff}/defaults/pref/sidera-nova-aba.js
install -Dm644 $D/sistema/firefox/sidera-nova-aba.cfg %{buildroot}%{ff}/sidera-nova-aba.cfg
install -Dm644 assets/marca/Fontes/Outfit/Outfit-Variable.ttf %{buildroot}%{_datadir}/fonts/sidera-outfit/Outfit-Variable.ttf
install -Dm644 ferramentas/pacotes/sidera.session %{buildroot}%{_datadir}/wayland-sessions/sidera.desktop
for p in sidera sidera-app sidera-tema sidera-boot sidera-firefox sidera-snapshots; do install -Dm644 LICENSE %{buildroot}%{_licensedir}/$p/LICENSE; done
install -Dm644 assets/marca/Fontes/Outfit/OFL.txt %{buildroot}%{_licensedir}/sidera-tema/OFL.txt
for p in sidera-boot sidera-papeis; do install -Dm644 LICENCA-ARTE %{buildroot}%{_licensedir}/$p/LICENCA-ARTE; done
# os módulos já vão compilados: a pasta é só leitura e o Python não teria onde guardar
python3 -m compileall -q --invalidation-mode unchecked-hash -s %{buildroot} $P

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/*.desktop
! grep -rIlE "/usr/local/libexec/sidera" %{buildroot}%{dados}/sistema %{buildroot}%{_datadir}/polkit-1
# nada do que é instalado pode depender de pasta pessoal
! grep -rInE '/home/[a-z]|/Projetos/|\.local/bin/(sidera|constelacao|umbriel)' %{buildroot}%{dados}/config %{buildroot}%{dados}/estado %{buildroot}%{dados}/sistema %{buildroot}%{_datadir}/applications %{buildroot}%{_datadir}/wayland-sessions
[ -z "$(find %{buildroot} -type l -lname '/home/*')" ]
# nem o que é da conta de quem desenvolve
! grep -rIlE 'sidera-material|sidera/vesper|yandere-04|sidera-vesper\.toml' %{buildroot}%{dados}/config %{buildroot}%{dados}/estado
# nem modelo, chave ou senha
[ -z "$(find %{buildroot} -iname '*.gguf' -o -iname '*.env' -o -iname '*.key' -o -iname '*.pem')" ]

%post app
# num sistema ligado, começa já; numa instalação (ISO), começa no primeiro boot
if [ -d /run/systemd/system ]; then
    systemctl daemon-reload || :
    systemctl start sidera-atualizacoes.timer sidera-atualizacoes-reinicio.service || :
fi

%preun app
if [ $1 -eq 0 ] && [ -d /run/systemd/system ]; then
    systemctl stop sidera-atualizacoes.timer || :
    # sem o Sidera, ninguém mais mostraria nem apagaria os pontos de restauração
    %{prog}/sidera-atualizador limpar-pontos || :
fi

%postun app
if [ $1 -eq 0 ]; then
    rm -rf %{_sharedstatedir}/sidera/atualizacoes %{_sharedstatedir}/sidera/pontos
    rmdir %{_sharedstatedir}/sidera 2>/dev/null || :
fi

%post tema
%udev_hwdb_update
%udev_rules_update

%postun tema
%udev_hwdb_update
%udev_rules_update

%files
%license %{_licensedir}/sidera/LICENSE

%files app
%license %{_licensedir}/sidera-app/LICENSE
%{_bindir}/sidera
%{_bindir}/sidera-app
%{_bindir}/sidera-ajuda
%{_bindir}/sidera-captura
%{_bindir}/sidera-launcher
%{_bindir}/sidera-navegador
%{_bindir}/sidera-rapido
%{prog}
%exclude %{prog}/sessao
%exclude %{prog}/tela-de-boot
%dir %{dados}
%{dados}/VERSAO
%{dados}/bin
%exclude %{dados}/bin/tela-de-boot
%{dados}/docs
%{dados}/LICENSE
%{dados}/LICENCA-ARTE
%{dados}/THIRD_PARTY_NOTICES.md
%{dados}/paginas
%{dados}/papeis
%dir %{dados}/nanquim
%{dados}/nanquim/noctalia
%{dados}/nanquim/miniaturas
%{dados}/nanquim/vazio.png
%{dados}/sistema
%{dados}/sincronizar.sh
%{_datadir}/applications/sidera*.desktop
%{_datadir}/polkit-1/actions/org.sidera.digital.policy
%{_datadir}/polkit-1/actions/org.sidera.mascote.policy
%{_datadir}/polkit-1/actions/org.sidera.login.policy
%{_datadir}/polkit-1/actions/org.sidera.atualizacoes.policy
%{_datadir}/polkit-1/rules.d/org.sidera.atualizacoes.rules
%{_datadir}/dbus-1/system.d/org.sidera.Atualizacoes1.conf
%{_datadir}/dbus-1/system-services/org.sidera.Atualizacoes1.service
%{_unitdir}/sidera-atualizador.service
%{_unitdir}/sidera-atualizacoes*
%{_unitdir}/timers.target.wants/sidera-atualizacoes.timer
%{_unitdir}/multi-user.target.wants/sidera-atualizacoes-reinicio.service
%{_userunitdir}/sidera-avisos*
%{_userunitdir}/graphical-session.target.wants/sidera-avisos*
%dir %{_sharedstatedir}/sidera
%dir %{_sharedstatedir}/sidera/atualizacoes

%files tema
%license %{_licensedir}/sidera-tema/LICENSE
%license %{_licensedir}/sidera-tema/OFL.txt
%{_bindir}/sidera-preparar
%{prog}/sessao
%{dados}/config
%{dados}/estado
%{dados}/documentos
%{dados}/instalar.sh
%{dados}/pacotes.conf
%dir %{dados}/imagens
%{dados}/imagens/avatar.png
%dir %{dados}/imagens/Wallpapers
%{dados}/imagens/Wallpapers/*.png
%{dados}/imagens/Wallpapers/gifs
%{_datadir}/fonts/sidera-outfit
%{_datadir}/wayland-sessions/sidera.desktop
%{_udevrulesdir}/90-sidera-bateria.rules
%{_udevhwdbdir}/61-sidera-teclado.hwdb
%{_userunitdir}/umbriel.service.d/10-sidera.conf

%files boot
%license %{_licensedir}/sidera-boot/LICENSE
%license %{_licensedir}/sidera-boot/LICENCA-ARTE
%dir %{prog}
%{prog}/tela-de-boot
%{temas}/sidera
%{temas}/sidera-estrela
%{temas}/sidera-nanquim-pb
%{temas}/sidera-nanquim-cor

%files papeis
%license %{_licensedir}/sidera-papeis/LICENCA-ARTE
%dir %{dados}
%dir %{dados}/imagens
%dir %{dados}/imagens/Wallpapers
%{dados}/imagens/mascote
%{dados}/imagens/Wallpapers/Vesper
%dir %{dados}/nanquim
%{dados}/nanquim/papeis

%files firefox
%license %{_licensedir}/sidera-firefox/LICENSE
%{ff}/defaults/pref/sidera-nova-aba.js
%{ff}/sidera-nova-aba.cfg

%files snapshots
%license %{_licensedir}/sidera-snapshots/LICENSE
%config(noreplace) %{_sysconfdir}/dnf/libdnf5-plugins/actions.d/snapper.actions
