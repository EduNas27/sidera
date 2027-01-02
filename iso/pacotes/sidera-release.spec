# edicao e codinome vêm do pedido (programa sidera-iso, aba Editar)
%{!?edicao:%global edicao Andrômeda}
%{!?codinome:%global codinome Andromeda}
%{!?codenome:%global codenome andromeda}
# Identidade do sistema: ocupa o lugar de fedora-release*. Modelo: generic-release do Fedora.
Name:           sidera-release
Version:        45
Release:        %{rev}%{?dist}
Summary:        Identidade do Sidera 45 (%{edicao})
License:        MIT
URL:            https://github.com/sideralinux/sidera
BuildArch:      noarch
Vendor:         EduNasc
Provides:       system-release
Provides:       system-release(%{version})
Provides:       generic-release = %{version}
Provides:       generic-release-common = %{version}
Conflicts:      fedora-release
Conflicts:      fedora-release-common
Conflicts:      fedora-release-identity
Conflicts:      generic-release
Requires:       fedora-repos(%{version})
Requires:       redhat-systemd-presets
Recommends:     sidera-logos

%description
Diz ao sistema que ele é o Sidera 45. Os pacotes e as atualizações continuam vindo do Fedora 45.

%install
L=%{buildroot}/usr/lib; E=%{buildroot}/etc
install -d $L/rpm/macros.d $E %{buildroot}/usr/share/dnf/plugins %{buildroot}/usr/share/dnf5/libdnf.conf.d %{buildroot}/etc/issue.d %{buildroot}/etc/anaconda/profile.d
echo "Sidera release 45 (%{codinome})" > $L/fedora-release
echo "cpe:/o:edunasc:sidera:45" > $L/system-release-cpe
printf '\\S\nFedora Remix, sem suporte do Projeto Fedora. Fedora oficial: fedoraproject.org\nKernel \\r on an \\m (\\l)\n\n' > $L/issue
printf '\\S\nKernel \\r on an \\m (\\l)\n' > $L/issue.net
cat > $L/os-release <<'F'
NAME="Sidera"
VERSION="45 (%{edicao})"
RELEASE_TYPE=stable
ID=sidera
ID_LIKE=fedora
VERSION_ID=45
VERSION_CODENAME=%{codenome}
PRETTY_NAME="Sidera 45 (%{edicao})"
PLATFORM_ID="platform:f45"
ANSI_COLOR="0;38;2;91;140;255"
LOGO=sidera-logo-icon
CPE_NAME="cpe:/o:edunasc:sidera:45"
DEFAULT_HOSTNAME="sidera"
HOME_URL="https://github.com/sideralinux/sidera"
SUPPORT_END=2027-12-08
F
for l in fedora-release issue issue.net os-release system-release-cpe; do ln -s ../usr/lib/$l $E/$l; done
ln -s fedora-release $E/redhat-release; ln -s fedora-release $E/system-release
cat > $L/rpm/macros.d/macros.dist <<'F'
# dist macros.

%%fedora                45
%%dist                %%{?distprefix}.fc45%%{?with_bootstrap:~bootstrap}
%%fc45                1
%%dist_vendor         Sidera
%%dist_name           Sidera
F
printf '[main]\ndistribution = fedora\nreleasever = 45\n' > %{buildroot}/usr/share/dnf/plugins/copr.vendor.conf
printf '[main]\nbest=False\npkg_gpgcheck=True\nskip_if_unavailable=True\n' > %{buildroot}/usr/share/dnf5/libdnf.conf.d/20-sidera-defaults.conf
install -d $L/systemd/system-preset
printf '# Sidera: no primeiro boot o systemd reaplica as listas; sem isto a tela de login ficaria desligada\nenable greetd.service\n' > $L/systemd/system-preset/80-sidera.preset
cat > %{buildroot}/etc/anaconda/profile.d/sidera.conf <<'F'
# Instalador do Sidera: tudo do Fedora, com Btrfs, e a criação da conta no próprio instalador (etapa 1).
[Profile]
profile_id = sidera
base_profile = fedora

[Profile Detection]
os_id = sidera

[Anaconda]
# estes dois desistem logo ao abrir (um é da assinatura da Red Hat, o outro vem desligado), mas o instalador
# espera a resposta deles por 10 minutos: não chamar
forbidden_modules =
    org.fedoraproject.Anaconda.Modules.Subscription
    org.fedoraproject.Anaconda.Addons.Kdump

[Bootloader]
# o carregador assinado do Fedora procura a configuração em EFI/fedora: não mudar
efi_dir = fedora
menu_auto_hide = True

[User Interface]
webui_web_engine = firefox
F

install -d %{buildroot}/usr/share/licenses/sidera-release
cat > %{buildroot}/usr/share/licenses/sidera-release/AVISO-FEDORA-REMIX <<'F'
O Sidera é um Fedora Remix: contém software do Fedora modificado e programas de fora dele. Não é fornecido, apoiado nem
tem suporte do Projeto Fedora ou da Red Hat. O Fedora oficial, sem modificações, está em https://fedoraproject.org/

Sidera is a Fedora Remix: it contains modified Fedora software and programs from elsewhere. It is not provided, endorsed
or supported by the Fedora Project or Red Hat. Official, unmodified Fedora is available at https://fedoraproject.org/

Fedora and Fedora Remix are trademarks or registered trademarks of Red Hat, Inc., or its subsidiaries in the United States
and other countries.
F

%files
%license /usr/share/licenses/sidera-release/AVISO-FEDORA-REMIX
/etc/fedora-release
/etc/redhat-release
/etc/system-release
/etc/os-release
/etc/system-release-cpe
%config(noreplace) /etc/issue
%config(noreplace) /etc/issue.net
%dir /etc/issue.d
%config(noreplace) /etc/anaconda/profile.d/sidera.conf
/usr/lib/fedora-release
/usr/lib/os-release
/usr/lib/system-release-cpe
/usr/lib/issue
/usr/lib/issue.net
/usr/lib/rpm/macros.d/macros.dist
/usr/lib/systemd/system-preset/80-sidera.preset
/usr/share/dnf/plugins/copr.vendor.conf
/usr/share/dnf5/libdnf.conf.d/20-sidera-defaults.conf
