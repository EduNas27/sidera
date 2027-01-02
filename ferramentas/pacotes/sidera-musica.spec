# Reempacota o RPM do electron-builder (sidera-musica/dist) sem scripts: cada arquivo pertence ao pacote.
%global pasta /usr/lib/sidera/musica
%global debug_package %{nil}
%global __strip /bin/true
%global _build_id_links none
%global __brp_mangle_shebangs %{nil}
%global __provides_exclude_from ^%{pasta}/.*$
%global __requires_exclude ^(libffmpeg|libEGL|libGLESv2|libvulkan|libvk_swiftshader)\\.so.*$
Name:           sidera-musica
Version:        %{versao}
Release:        1%{?dist}
Summary:        Player de música do Sidera
License:        MIT AND ISC AND BlueOak-1.0.0 AND BSD-2-Clause AND BSD-3-Clause AND Apache-2.0 AND LGPL-2.1-or-later
URL:            https://github.com/sideralinux/sidera-music
Vendor:         EduNasc
ExclusiveArch:  x86_64
BuildRequires:  desktop-file-utils
Requires:       hicolor-icon-theme
Requires:       xdg-utils
Requires:       libnotify
Recommends:     sidera-musica-tui

%description
Biblioteca, playlists, letras, equalizador e várias fontes de música, com o
visual do Sidera. Feito com Electron; as licenças de terceiros vão junto.

%install
install -d %{buildroot}%{pasta} %{buildroot}%{_bindir} %{buildroot}%{_licensedir}/%{name}
cp -a "%{fonte}/musica/opt/Sidera Música/." %{buildroot}%{pasta}/
cd %{buildroot}%{pasta}
rm -f chrome-sandbox resources/sidera-musica-tui resources/sidera-musica-tui.desktop
mv LICENSE.electron.txt LICENSES.chromium.html %{buildroot}%{_licensedir}/%{name}/
cp %{fonte}/musica/LICENSE %{fonte}/musica/LICENCAS-npm.txt %{buildroot}%{_licensedir}/%{name}/
ln -s ../lib/sidera/musica/sidera-musica %{buildroot}%{_bindir}/sidera-musica
install -Dm644 %{fonte}/musica/usr/share/applications/sidera-musica.desktop %{buildroot}%{_datadir}/applications/sidera-musica.desktop
sed -i 's|^Exec=.*|Exec=sidera-musica %%U|' %{buildroot}%{_datadir}/applications/sidera-musica.desktop
install -Dm644 %{fonte}/musica/usr/share/icons/hicolor/512x512/apps/sidera-musica.png %{buildroot}%{_datadir}/icons/hicolor/512x512/apps/sidera-musica.png
chmod -R u=rwX,go=rX %{buildroot}%{pasta}

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/sidera-musica.desktop

%pre
# a 1.4.0-1 criava o comando por alternatives: solta antes de o pacote pôr o dele
if [ -L /etc/alternatives/sidera-musica ]; then alternatives --remove-all sidera-musica >/dev/null 2>&1 || :; fi
if [ -L /usr/bin/sidera-musica-tui ]; then rm -f /usr/bin/sidera-musica-tui; fi

%posttrans
# pastas vazias que o pacote 1.4.0-1 deixa para trás; com qualquer arquivo dentro, ficam
if [ -d "/opt/Sidera Música" ]; then find "/opt/Sidera Música" -depth -type d -empty -delete || :; fi

%files
%license %{_licensedir}/%{name}/*
%{_bindir}/sidera-musica
%dir /usr/lib/sidera
%{pasta}
%{_datadir}/applications/sidera-musica.desktop
%{_datadir}/icons/hicolor/512x512/apps/sidera-musica.png
