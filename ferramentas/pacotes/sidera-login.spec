%global debug_package %{nil}
Name:           sidera-login
Version:        %{versao}
Release:        1%{?dist}
Summary:        Textos da digital no seu idioma na tela de login
License:        MIT
URL:            https://github.com/sideralinux/sidera
Vendor:         EduNasc
BuildRequires:  gcc
Recommends:     greetd
Recommends:     noctalia-greeter

%description
Biblioteca mínima que faz o greetd usar o idioma do sistema. Vem desligada:
quem liga é o App Sidera, em Digital, junto com a digital no login.

%prep
%setup -q -c -T
python3 - <<'P'
import re
s = open("%{fonte}/sidera/sistema/sidera-digital-root").read()
open("idioma.c", "w").write(re.search(r'IDIOMA_FONTE = r?"""\\?\n?(.*?)"""', s, re.S)[1])
P

%build
gcc %{optflags} %{build_ldflags} -shared -fPIC -o greetd-idioma.so idioma.c

%install
install -Dm755 greetd-idioma.so %{buildroot}/usr/lib/sidera/greetd-idioma.so
install -Dm644 %{fonte}/sidera/LICENSE %{buildroot}%{_licensedir}/%{name}/LICENSE

%files
%license %{_licensedir}/%{name}/LICENSE
%dir /usr/lib/sidera
/usr/lib/sidera/greetd-idioma.so
