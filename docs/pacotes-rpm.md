# O Sidera em pacotes do Fedora (RPM)

Instalar em outro PC passa a ser: habilitar o Terra, instalar os pacotes e escolher **Sidera** na tela de login. Os pacotes prontos ficam no [Release do GitHub](https://github.com/EduNas27/sidera/releases/tag/sidera-v1.1.1).

## Os pacotes

| Pacote | O que traz | Precisa? |
|---|---|---|
| `sidera` | Tudo: app, menu do terminal, configurações, fonte, sessão e as dependências | Sim |
| `sidera-papeis` | Os papéis de parede da Vésper | Vem junto; pode tirar |
| `sidera-arte-vesper` | Os desenhos em camadas para App → Papéis da Vésper (12 MB) | Vem junto; sem ele, a seção avisa que falta a arte |
| `constelacao` | O monitor de sistema (`Ctrl+Shift+Esc`), com versão própria | Recomendado |
| `sidera-firefox` | A ligação da página inicial com o Firefox | Opcional |
| `sidera-snapshots` | Snapshot antes e depois de cada `dnf` | Só com Btrfs e snapper prontos |

A Sidera Galeria também tem [pacote próprio](guia-de-uso.md#sidera-galeria), para quem quer só ela.

## Gerar

```sh
ferramentas/pacotes/gerar.sh
constelacao/ferramentas/gerar-rpm.sh
```

Sai em `~/.local/opt/sidera-pacotes`. Usa um contêiner, não instala nada no PC e só inclui o que está no git. A arte em camadas está em `papeis/arte`. Mudou o Sidera: suba `VERSAO` no começo do script.

## Instalar em outro Fedora 45

```sh
mkdir -p ~/sidera-rpm && cd ~/sidera-rpm
curl -fL --remote-name-all "https://github.com/EduNas27/sidera/releases/download/sidera-v1.1.1/{SHA256SUMS,sidera-1.1.1-1.fc45.noarch.rpm,sidera-papeis-1.1.1-1.fc45.noarch.rpm,sidera-arte-vesper-1.1.1-1.fc45.noarch.rpm,constelacao-0.3.0-1.fc45.noarch.rpm}"
sha256sum -c --ignore-missing SHA256SUMS
sudo dnf install --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
sudo rpm --import $(rpm -ql terra-gpg-keys | grep 'terra45$')
sudo dnf install ./sidera-1.1.1-*.rpm ./sidera-papeis-1.1.1-*.rpm ./sidera-arte-vesper-1.1.1-*.rpm ./constelacao-0.3.0-*.rpm
```

A linha `rpm --import` é necessária desde 31/12/2026: o Terra mudou a chave de pasta e, sem ela, o `dnf` para com
“cannot open file … RPM-GPG-KEY-terra45”.

Para atualizar, baixe o Release novo e rode o último comando de novo: as suas configurações não mudam. Se você usa o `sidera-firefox` ou o `sidera-snapshots`, inclua o arquivo deles no mesmo comando: todos os `sidera-*` precisam ser da mesma versão, senão o `dnf` recusa.

Saia da sessão e escolha **Sidera** na tela de login. A conta é configurada na primeira entrada; o que existia vai para `~/backup-sidera-<data>`. Para preparar antes de sair: `sidera-preparar`.

| Comando | O que faz |
|---|---|
| `sidera-preparar` | Configura a sua conta, uma vez só |
| `sidera-preparar --refazer` | Volta tudo ao de fábrica, com backup |
| `sidera-preparar --dry-run` | Só mostra o que faria |

A tela de boot vem no pacote, mas não é aplicada sozinha: App Sidera → Sistema → Tela de boot. O `instalar-sidera.sh` e a ISO já aplicam.

## Como funciona

- O código fica em `/usr/share/sidera`, igual para todos, e atualiza pelo `dnf`.
- As configurações são de cada pessoa. Uma atualização do pacote **não** muda as suas.
- O histórico para desfazer fica em `~/.local/share/sidera/historico`: um repositório git só seu, que não é enviado a lugar nenhum.
- Quem usa o Sidera por uma pasta clonada, como neste PC, não é afetado: o `sidera-preparar` percebe e não mexe.

## O que ainda fica com o instalador

- A tela de login (Noctalia Greeter), os codecs e drivers do RPM Fusion, o zsh como shell padrão, o Sidera Música e a Vésper no terminal: use `instalar-sidera.sh`.
- Remover o pacote não desfaz a configuração das contas; restaure pelo backup.
- Os pacotes não são assinados (o Release traz o `SHA256SUMS`) e não há repositório do `dnf`: a atualização é baixar o Release novo.

## O que foi testado

Em 25/12/2026, num Fedora 45 limpo dentro de um contêiner, com `ferramentas/pacotes/testar.sh`:

- instalar, configurar contas novas, mudar uma opção, voltar ao último que funcionou e voltar ao de fábrica;
- atualizar de uma versão para outra sem perder a configuração da pessoa;
- abrir a sessão Sidera e o app com uma conta zerada, sem monitor.

Em 26/12/2026, a versão 1.0.8 no mesmo teste: os seis modelos dos Papéis da Vésper montados só com a arte do pacote.

No mesmo dia, a 1.0.9 com o Constelação 0.2.0: instalação nova com os comandos acima e atualização a partir da 1.0.3, com uma conta nova em cada caso.

Em 01/01/2027, a 1.1.0 com o teste ampliado (as nove línguas): instalação nova e atualização a partir da 1.0.3 e da 1.0.9, com as configurações da conta antiga intactas, e o app aberto em russo numa tela de teste.

No mesmo dia, a 1.1.1 (licenças e privacidade): instalação nova e atualização a partir da 1.0.3 e da 1.1.0, sem mudar nada nas configurações da conta.

![Conta nova na sessão Sidera](prints/2026-12-25-rpm-conta-nova.webp)

**Falta testar num PC de verdade:** entrar pela tela de login (inclusive se o cofre de senhas é criado sozinho), som, digital, bateria e o pacote `sidera-snapshots`.
