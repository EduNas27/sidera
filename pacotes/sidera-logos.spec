# Logos do sistema: ocupa o lugar de fedora-logos. Os nomes "fedora-*" são só os caminhos que os programas procuram.
Name:           sidera-logos
Version:        45
Release:        %{rev}%{?dist}
Summary:        Logos do Sidera
License:        LicenseRef-EduNasc-Todos-os-direitos-reservados
BuildArch:      noarch
Vendor:         EduNasc
Provides:       system-logos = %{version}
Conflicts:      fedora-logos
Conflicts:      generic-logos

%description
Marca do Sidera nos lugares em que o sistema mostra um logo. Versão simples da etapa 1.

%install
M=%{marca}; D=%{buildroot}/usr/share
I=$M/Icone-app
for t in 16 32 48 64 128 256 512; do
  for n in sidera-logo-icon fedora-logo-icon start-here; do install -Dm644 $I/sidera-icone-$t.png $D/icons/hicolor/${t}x$t/apps/$n.png; done
done
for n in sidera-logo-icon fedora-logo-icon start-here org.fedoraproject.AnacondaInstaller-sidera; do install -Dm644 $I/sidera-icone.svg $D/icons/hicolor/scalable/apps/$n.svg; done
install -Dm644 $I/sidera-icone.svg $D/icons/hicolor/scalable/places/start-here.svg
L=$M/Logo-completo
install -Dm644 $L/sidera-logo-completo-fundo-escuro.png $D/pixmaps/fedora-logo.png
install -Dm644 $L/sidera-logo-completo-fundo-escuro.png $D/pixmaps/system-logo-white.png
install -Dm644 $I/sidera-icone-128.png $D/pixmaps/fedora-logo-small.png
install -Dm644 $I/sidera-icone.svg $D/pixmaps/fedora-logo-sprite.svg
install -Dm644 $I/sidera-icone-128.png $D/pixmaps/sidera-logo.png
install -Dm644 $M/Simbolo/sidera-simbolo-fundo-escuro.png $D/pixmaps/sidera-simbolo.png
install -Dm644 $I/sidera-icone-128.png $D/anaconda/pixmaps/sidebar-logo.png
install -Dm644 $I/sidera-icone-48.png $D/plymouth/themes/spinner/watermark.png
printf '/* Sidera: folha vazia por enquanto; o visual entra na etapa 3 */\n' > $D/anaconda/pixmaps/fedora.css

%files
/usr/share/icons/hicolor/*/apps/*
/usr/share/icons/hicolor/scalable/places/start-here.svg
/usr/share/pixmaps/*
/usr/share/anaconda/pixmaps/*
/usr/share/plymouth/themes/spinner/watermark.png
