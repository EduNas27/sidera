# Reempacota o programa já compilado (sidera-musica/dist), com as licenças das bibliotecas em Rust.
%global debug_package %{nil}
%global _build_id_links none
Name:           sidera-musica-tui
Version:        %{versao}
Release:        2%{?dist}
Summary:        Sidera Música no terminal
License:        MIT AND Apache-2.0 AND MPL-2.0 AND BSD-3-Clause AND Zlib AND Unicode-3.0 AND Unicode-DFS-2016 AND WTFPL
URL:            https://github.com/sideralinux/sidera-music
Vendor:         EduNasc
ExclusiveArch:  x86_64
BuildRequires:  desktop-file-utils
Requires:       alsa-lib
Requires:       fontconfig
Requires:       hicolor-icon-theme
Recommends:     google-noto-sans-symbols2-fonts
Recommends:     google-noto-sans-symbols-fonts
Recommends:     gvfs-smb
Recommends:     libsecret

%description
Player com biblioteca de várias fontes, equalizador, visualizador e capa do
disco, dentro do terminal.

%install
cp -a %{fonte}/tui/usr %{buildroot}/
install -Dm644 -t %{buildroot}%{_licensedir}/%{name} %{fonte}/tui/LICENSE %{fonte}/tui/LICENCAS-rust.txt

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/sidera-musica-tui.desktop

%files
%license %{_licensedir}/%{name}/*
%doc %{_docdir}/%{name}/README.md
%{_bindir}/sidera-musica-tui
%{_datadir}/applications/sidera-musica-tui.desktop
%{_datadir}/icons/hicolor/512x512/apps/sidera-musica-tui.png
