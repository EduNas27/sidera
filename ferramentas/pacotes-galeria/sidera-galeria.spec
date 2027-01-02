Name:           sidera-galeria
Version:        %{versao}
Release:        1%{?dist}
Summary:        Galeria e editor de fotos, vídeos e áudios
License:        MIT
URL:            https://github.com/sideralinux/sidera
BuildArch:      noarch
BuildRequires:  desktop-file-utils
Requires:       python3-gobject
Requires:       gtk4
Requires:       libadwaita >= 1.7
Requires:       glycin-gtk4-libs
Requires:       glycin-loaders
Requires:       gnome-desktop4
Requires:       gstreamer1-plugin-gtk4
Requires:       gstreamer1-plugins-base
Requires:       gstreamer1-plugins-good
Requires:       gstreamer1-plugins-bad-free
Recommends:     gstreamer1-plugin-libav
Recommends:     glycin-thumbnailer
Recommends:     gst-thumbnailers
Recommends:     (ffmpeg or ffmpeg-free)

%description
Mostra as fotos, os GIFs e os vídeos de uma pasta juntos, como a galeria do
celular: abas Fotos e Álbuns, deslizar entre os itens e reproduzir tudo.

%install
install -Dm755 %{fonte}/sidera-galeria %{buildroot}/usr/lib/sidera/galeria/sidera-galeria
install -Dm644 -t %{buildroot}/usr/lib/sidera/galeria %{fonte}/sidera_lingua.py
install -Dm644 -t %{buildroot}/usr/lib/sidera/galeria/idiomas %{fonte}/idiomas/*.json
mkdir -p %{buildroot}%{_bindir}
ln -s ../lib/sidera/galeria/sidera-galeria %{buildroot}%{_bindir}/sidera-galeria
install -Dm644 %{fonte}/sidera-galeria.desktop %{buildroot}%{_datadir}/applications/sidera-galeria.desktop
install -Dm644 %{fonte}/local.sidera.Galeria.svg %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/local.sidera.Galeria.svg
install -Dm644 %{fonte}/LICENSE %{buildroot}%{_datadir}/licenses/%{name}/LICENSE

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/sidera-galeria.desktop

%files
%license %{_datadir}/licenses/%{name}/LICENSE
%{_bindir}/sidera-galeria
%dir /usr/lib/sidera
/usr/lib/sidera/galeria
%{_datadir}/applications/sidera-galeria.desktop
%{_datadir}/icons/hicolor/scalable/apps/local.sidera.Galeria.svg
