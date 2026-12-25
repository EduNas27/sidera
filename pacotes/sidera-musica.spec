Name:           sidera-musica
Version:        1.2.0
Release:        %{rev}%{?dist}
Summary:        Player de música do Sidera
License:        LicenseRef-EduNasc
ExclusiveArch:  x86_64
Vendor:         EduNasc
AutoReqProv:    no
%global debug_package %{nil}
%global _binary_payload w6T0.zstdio
%global __os_install_post %{nil}

%description
Sidera Música, já desempacotado: não precisa de FUSE.

%install
install -d %{buildroot}/usr/lib/sidera-musica %{buildroot}/usr/bin %{buildroot}/usr/share/applications
cd %{_builddir}; cp %{appimage} m.AppImage; chmod +x m.AppImage; ./m.AppImage --appimage-extract >/dev/null
cp -a squashfs-root/. %{buildroot}/usr/lib/sidera-musica/; chmod -R go+rX %{buildroot}/usr/lib/sidera-musica
ln -s ../lib/sidera-musica/AppRun %{buildroot}/usr/bin/sidera-musica
cat > %{buildroot}/usr/share/applications/sidera-musica.desktop <<'F'
[Desktop Entry]
Type=Application
Name=Sidera Música
Comment=Player de música do Sidera
Exec=/usr/lib/sidera-musica/AppRun %U
Icon=multimedia-audio-player
Terminal=false
Categories=AudioVideo;Audio;Player;
F

%files
/usr/lib/sidera-musica
/usr/bin/sidera-musica
/usr/share/applications/sidera-musica.desktop
