Name:           sidera-arte-vesper
Version:        %{versao}
Release:        1%{?dist}
Summary:        Desenhos da Vésper para montar papéis de parede no Sidera
License:        LicenseRef-EduNasc-Todos-os-direitos-reservados
URL:            https://github.com/sideralinux/sidera
BuildArch:      noarch

%description
Roupas, expressões, acessórios e chibis em camadas, usados em App Sidera, Papéis
da Vésper. São só imagens.

%install
install -d %{buildroot}%{_datadir}
cp -R %{fonte}/arte %{buildroot}%{_datadir}/sidera-arte-vesper
printf 'Arte da Vésper. Copyright EduNasc. Todos os direitos reservados.\n' > %{buildroot}%{_datadir}/sidera-arte-vesper/LICENCA

%files
%license %{_datadir}/sidera-arte-vesper/LICENCA
%{_datadir}/sidera-arte-vesper
