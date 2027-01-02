Name:           constelacao
Version:        %{versao}
Release:        %{?revisao}%{!?revisao:1}%{?dist}
Summary:        Monitor de sistema do Sidera, em janela e no terminal
License:        MIT AND LicenseRef-EduNasc-Todos-os-direitos-reservados
URL:            https://github.com/sideralinux/sidera
BuildArch:      noarch
BuildRequires:  desktop-file-utils
Requires:       python3
Requires:       python3-gobject
Requires:       python3-cairo
Requires:       python3-pillow
Requires:       gtk4
Requires:       libadwaita >= 1.7
Requires:       hicolor-icon-theme
Requires:       iproute
Requires:       util-linux
Recommends:     libnotify
Recommends:     pciutils
Recommends:     udisks2
Recommends:     NetworkManager
Recommends:     (tuned-ppd or power-profiles-daemon)
Suggests:       kitty

%description
Processador, memória, temperatura, bateria, rede e disco num desenho do
notebook, com programas, histórico, avisos e a Vésper. Não usa root nem
internet. O registro com a janela fechada vem desligado.

%install
D=%{buildroot}/usr/lib/sidera/constelacao
install -d $D %{buildroot}%{_bindir} %{buildroot}%{_datadir}/applications
cd %{fonte}
cp -R constelacao constelacao.py arte $D/
chmod 755 $D/constelacao.py
sed -i '1s|.*|#!/usr/bin/python3|' $D/constelacao.py
ln -s ../lib/sidera/constelacao/constelacao.py %{buildroot}%{_bindir}/constelacao
sed 's|@BIN@|constelacao|g' aplicativos/local.sidera.Constelacao.desktop > %{buildroot}%{_datadir}/applications/local.sidera.Constelacao.desktop
install -Dm644 aplicativos/local.sidera.Constelacao.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/local.sidera.Constelacao.svg
install -Dm644 LICENSE %{buildroot}%{_datadir}/licenses/constelacao/LICENSE
# a pasta é só leitura: os módulos já vão compilados
! command -v python3 >/dev/null || python3 -m compileall -q --invalidation-mode unchecked-hash -s %{buildroot} $D

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/*.desktop

%files
%license %{_datadir}/licenses/constelacao/LICENSE
%{_bindir}/constelacao
%dir /usr/lib/sidera
/usr/lib/sidera/constelacao
%{_datadir}/applications/local.sidera.Constelacao.desktop
%{_datadir}/icons/hicolor/scalable/apps/local.sidera.Constelacao.svg
