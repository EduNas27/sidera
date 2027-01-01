Name:           sidera
Version:        %{versao}
Release:        1%{?dist}
Summary:        Desktop azul-noite sobre o Noctalia e o Umbriel, ajustável pela interface
License:        MIT AND OFL-1.1 AND LicenseRef-EduNasc-Todos-os-direitos-reservados
URL:            https://github.com/EduNas27/sidera
BuildArch:      noarch
BuildRequires:  desktop-file-utils
BuildRequires:  systemd-rpm-macros

# desktop (umbriel, luciole, o portal, o gravador e as Nerd Fonts vêm do repositório Terra)
Requires:       noctalia >= 5.8
Requires:       umbriel >= 1.1
Requires:       luciole
Requires:       xdg-desktop-portal-umbriel
Requires:       xdg-desktop-portal-gtk
Requires:       rofi
Requires:       kitty
Requires:       gnome-keyring
Requires:       gnome-keyring-pam
Requires:       cliphist
Requires:       wl-clipboard
Requires:       playerctl
Requires:       grim
Requires:       gtk4-layer-shell
Requires:       libnotify
Requires:       polkit
Requires:       xdg-user-dirs
Requires:       xdg-utils
# app, menu do terminal e galeria
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       python3-pillow
Requires:       python3-textual
Requires:       gtk4
Requires:       libadwaita >= 1.7
Requires:       glycin-gtk4-libs
Requires:       gnome-desktop4
Requires:       gstreamer1-plugin-gtk4
Requires:       gstreamer1-plugins-good
Requires:       glib2
Requires:       git-core
Requires:       rsync
Requires:       procps-ng
Requires:       findutils
Requires:       desktop-file-utils
# aparência e terminal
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
Recommends:     %{name}-papeis = %{version}-%{release}
Recommends:     constelacao
Recommends:     sidera-arte-vesper
Recommends:     gpu-screen-recorder
Recommends:     gstreamer1-plugin-libav
Recommends:     (ffmpeg or ffmpeg-free)
Recommends:     loupe
Recommends:     showtime
Recommends:     papers
Recommends:     fprintd
Recommends:     fprintd-pam
Recommends:     dmidecode
Recommends:     pciutils
Recommends:     usbutils
Suggests:       %{name}-firefox

%description
Barra em cápsulas, launcher, widgets, tela de bloqueio, app próprio e menu de
terminal para ajustar tudo sem editar arquivos. Na tela de login, escolha
"Sidera": a sua conta é configurada na primeira entrada, com backup do que
existir. Em outra sessão, rode sidera-preparar.

%package papeis
Summary:        Papéis de parede da Vésper, a mascote do Sidera
License:        LicenseRef-EduNasc-Todos-os-direitos-reservados
Requires:       %{name} = %{version}-%{release}
%description papeis
Papéis de parede em 2560x1440 (roupas, datas, Yandere, chibi e o elenco) e fundos de bloqueio.

%package firefox
Summary:        Página inicial do Sidera na nova aba do Firefox
License:        MIT
Requires:       %{name} = %{version}-%{release}
Requires:       firefox
%description firefox
Liga a página ao Firefox do Fedora. Só age para quem ligar em App Sidera, Navegador.

%package snapshots
Summary:        Snapshot do sistema antes e depois de cada dnf
License:        MIT
Requires:       %{name} = %{version}-%{release}
Requires:       snapper
Requires:       libdnf5-plugin-actions
%description snapshots
Para quem usa Btrfs com o snapper já configurado para a raiz.

%install
D=%{buildroot}%{_datadir}/sidera
install -d $D/docs
cd %{fonte}/sidera
cp -R bin config estado documentos aplicativos paginas papeis sistema imagens instalar.sh sincronizar.sh pacotes.conf LICENSE LICENCA-ARTE THIRD_PARTY_NOTICES.md $D/
cp docs/*.md $D/docs/
# tela de boot: só vai para o disco; quem aplica é o app (ou a ISO)
install -d $D/iso/plymouth-sidera
cp -R iso/plymouth-sidera/tema iso/plymouth-sidera/instalar-neste-pc.sh $D/iso/plymouth-sidera/
echo "%{version}" > $D/VERSAO
# o ajudante com senha de administrador mora em /usr/libexec, não em /usr/local
sed -i 's|/usr/local/libexec/sidera-digital-root|%{_libexecdir}/sidera/sidera-digital-root|g' $D/sistema/sidera-digital-root $D/sistema/org.sidera.digital.policy
install -Dm755 $D/sistema/sidera-digital-root %{buildroot}%{_libexecdir}/sidera/sidera-digital-root
# PC lento ou máquina virtual sem aceleração: preparar o vídeo na 1ª vez passa do limite padrão e a sessão cairia
install -d %{buildroot}/usr/lib/systemd/user/umbriel.service.d
printf '[Service]\nTimeoutStartSec=600\n' > %{buildroot}/usr/lib/systemd/user/umbriel.service.d/10-sidera.conf
install -Dm644 $D/sistema/org.sidera.digital.policy %{buildroot}%{_datadir}/polkit-1/actions/org.sidera.digital.policy
install -Dm644 $D/sistema/90-sidera-bateria.rules %{buildroot}%{_udevrulesdir}/90-sidera-bateria.rules
install -Dm644 $D/sistema/61-sidera-teclado.hwdb %{buildroot}%{_udevhwdbdir}/61-sidera-teclado.hwdb
install -Dm644 $D/sistema/snapper.actions %{buildroot}%{_sysconfdir}/dnf/libdnf5-plugins/actions.d/snapper.actions
install -Dm644 $D/sistema/firefox/sidera-nova-aba.js %{buildroot}%{ff}/defaults/pref/sidera-nova-aba.js
install -Dm644 $D/sistema/firefox/sidera-nova-aba.cfg %{buildroot}%{ff}/sidera-nova-aba.cfg
install -Dm644 "assets/marca/Fontes/Outfit/Outfit-Variable.ttf" %{buildroot}%{_datadir}/fonts/sidera-outfit/Outfit-Variable.ttf
install -Dm755 ferramentas/pacotes/sidera-preparar %{buildroot}%{_bindir}/sidera-preparar
install -Dm755 ferramentas/pacotes/sessao %{buildroot}%{_libexecdir}/sidera/sessao
install -Dm644 ferramentas/pacotes/sidera.session %{buildroot}%{_datadir}/wayland-sessions/sidera.desktop
for f in sidera sidera-app; do ln -s ../share/sidera/bin/$f %{buildroot}%{_bindir}/$f; done
install -Dm644 LICENSE %{buildroot}%{_datadir}/licenses/sidera/LICENSE
install -Dm644 LICENCA-ARTE %{buildroot}%{_datadir}/licenses/sidera/LICENCA-ARTE
install -Dm644 assets/marca/Fontes/Outfit/OFL.txt %{buildroot}%{_datadir}/licenses/sidera/OFL.txt

%check
desktop-file-validate %{buildroot}%{_datadir}/sidera/aplicativos/*.desktop
! grep -rIl "/usr/local/libexec/sidera" %{buildroot}%{_datadir}/sidera/sistema %{buildroot}%{_datadir}/polkit-1

%files
%license %{_datadir}/licenses/sidera/LICENSE
%license %{_datadir}/licenses/sidera/OFL.txt
%license %{_datadir}/licenses/sidera/LICENCA-ARTE
%{_bindir}/sidera
%{_bindir}/sidera-app
%{_bindir}/sidera-preparar
%{_libexecdir}/sidera
%{_datadir}/sidera
%exclude %{_datadir}/sidera/imagens/Wallpapers/Vesper
%exclude %{_datadir}/sidera/imagens/mascote
%{_datadir}/fonts/sidera-outfit
%{_datadir}/wayland-sessions/sidera.desktop
%{_datadir}/polkit-1/actions/org.sidera.digital.policy
%{_udevrulesdir}/90-sidera-bateria.rules
%{_udevhwdbdir}/61-sidera-teclado.hwdb
/usr/lib/systemd/user/umbriel.service.d

%files papeis
%{_datadir}/sidera/imagens/mascote
%{_datadir}/sidera/imagens/Wallpapers/Vesper

%files firefox
%{ff}/defaults/pref/sidera-nova-aba.js
%{ff}/sidera-nova-aba.cfg

%files snapshots
%config(noreplace) %{_sysconfdir}/dnf/libdnf5-plugins/actions.d/snapper.actions
