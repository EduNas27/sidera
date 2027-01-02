# O Sidera em pacotes do Fedora (RPM)

Instalar em outro PC passa a ser: habilitar o Terra, instalar os pacotes e escolher **Sidera** na tela de login. Os pacotes prontos ficam no [Release do GitHub](https://github.com/sideralinux/sidera/releases/tag/sidera-v1.1.1).

> A versão 1.6.0, dividida em partes, está pronta neste ramo e **ainda não foi publicada**. O Release do GitHub e os comandos de instalação abaixo são da 1.1.1.

## Os pacotes

| Pacote | O que traz | Precisa? |
|---|---|---|
| `sidera` | Só junta os outros: instalar este instala o Sidera todo | Sim |
| `sidera-app` | App Sidera, menu do terminal, captura, launcher e os outros programas | Sim |
| `sidera-tema` | Visual, padrões, fonte e a sessão da tela de login | Sim |
| `sidera-boot` | Tela de boot; quem liga e desliga é o app | Sim |
| `sidera-galeria` | Visualizador e editor de imagens; funciona sozinho | Sim |
| `constelacao` | Monitor de sistema (`Ctrl+Shift+Esc`), com versão própria | Vem junto; pode tirar |
| `sidera-papeis` | Papéis de parede da Vésper | Vem junto; pode tirar |
| `sidera-arte-vesper` | Desenhos em camadas para App → Papéis da Vésper | Vem junto; pode tirar |
| `sidera-login` | Textos da digital no idioma do sistema na tela de login | Vem junto; pode tirar |
| `sidera-musica`, `sidera-musica-tui` | Sidera Música, em janela e no terminal | Vem junto; pode tirar |
| `sidera-firefox` | A ligação da página inicial com o Firefox | Opcional |
| `sidera-snapshots` | Snapshot antes e depois de cada `dnf` | Só com Btrfs e snapper prontos |

## Onde cada coisa fica

| Pasta | O quê |
|---|---|
| `/usr/bin` | Comandos |
| `/usr/libexec/sidera` | Programas que os atalhos e botões chamam |
| `/usr/lib/sidera` | Constelação, Galeria, Sidera Música e a biblioteca do login |
| `/usr/share/sidera` | Padrões, imagens, guias e modelos |
| `/usr/share/plymouth/themes/sidera`, `sidera-estrela` | Tela de boot, com a Vésper e com a estrela |
| `/etc/sidera` | Escolhas da instalação: `mascote.conf` e `codecs.conf` |
| `/var/lib/sidera/atualizacoes` | Escolhas e lista das atualizações do computador |
| `~/.config`, `~/.local/state` | Escolhas de cada pessoa: a atualização não troca |
| `~/.local/share/sidera/historico` | Histórico para desfazer |

`/usr/share/sidera/bin` só tem links, para contas da 1.1.0 que ainda não entraram de novo na sessão. Sai quando a 1.1.0 não estiver mais em uso.

## Gerar e provar

```sh
ferramentas/pacotes/gerar.sh ~/rpms                       # todos; ou: gerar.sh ~/rpms sidera sidera-musica
ferramentas/pacotes/provar.sh ~/rpms                      # conta nova, atualização, clone, pacotes e mascote, ao mesmo tempo
```

- Usa contêiner sem internet, não instala nada no PC e só inclui o que está no git.
- Mudou algo: suba a versão no começo do `gerar.sh` e escreva o resumo, em português, em `ferramentas/pacotes/novidades/<pacote>.md`. É o texto de "Ver detalhes"; sem ele, o pacote não é gerado.
- O Sidera Música é reempacotado do que está em `sidera-musica/dist`.
- A montagem falha se um padrão citar uma pasta pessoal ou se entrar arquivo `.env`, chave ou modelo `.gguf`.
- O `provar.sh` usa a imagem `sidera-prova:150`: Fedora 45 com o Sidera 1.1.0, as dependências, `kernel-core` e `cryptsetup`, para a prova do boot.

## Passar uma conta para o pacote

| De onde vem | O que acontece |
|---|---|
| Pacote 1.1.0 ou anterior | Passa sozinha na próxima entrada na sessão |
| Pasta clonada | Nada muda até você rodar `sidera-preparar --migrar`; a pasta clonada não é alterada |

Só mudam os caminhos dos programas. O que for alterado vai antes para `~/backup-sidera-<data>`. Programas de outros projetos em `~/.local/bin` ficam como estão.

## Codecs

Os pacotes trazem só codecs de código aberto. O `sidera-musica` leva a `libffmpeg.so` livre do projeto Electron, que toca MP3, FLAC, OGG, Opus e WAV. Para M4A e AAC no Sidera Música, a própria pessoa baixa a completa do Electron, pelo aviso do player ou em Configurações → Som; a soma é conferida e o arquivo fica em `~/.local/share/sidera-musica/codecs`. O `sidera-musica-tui` toca AAC com o Symphonia, um decodificador de código aberto.

## Licenças

- Código do Sidera: MIT. Fonte Outfit: OFL. Arte da Vésper: todos os direitos reservados, EduNasc.
- Sidera Música: cada pacote leva os textos das licenças das bibliotecas (118 em JavaScript, 293 em Rust) e as do Electron e do Chromium, em `/usr/share/licenses`.
- A `libffmpeg.so` com H.264 e AAC, formatos com patentes em alguns países, não vai no pacote desde o Sidera Música 1.5.0. Veja [Codecs](#codecs).

## Instalar em outro Fedora 45

```sh
mkdir -p ~/sidera-rpm && cd ~/sidera-rpm
curl -fL --remote-name-all "https://github.com/sideralinux/sidera/releases/download/sidera-v1.1.1/{SHA256SUMS,sidera-1.1.1-1.fc45.noarch.rpm,sidera-papeis-1.1.1-1.fc45.noarch.rpm,sidera-arte-vesper-1.1.1-1.fc45.noarch.rpm,constelacao-0.3.0-1.fc45.noarch.rpm}"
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
| `sidera-preparar --migrar` | Troca a pasta clonada pelo pacote (1.2.0), sem mudar as suas escolhas |
| `sidera-preparar --dry-run` | Só mostra o que faria |

A tela de boot vem no pacote, mas não é aplicada sozinha: App Sidera → Sistema → Tela de boot. O `instalar-sidera.sh` e a ISO já aplicam.

## Escolher a versão

**App → Atualizações → Versão do Sidera → Escolher**, ou a mesma opção no menu `sidera`. Aparecem as versões do repositório de pacotes; a escolhida entra ao reiniciar, com todos os pacotes do Sidera juntos. Numa antiga, a linha Sidera fica Desligada, para a nova não entrar de volta; escolher a última religa.

Pelo terminal, quando o repositório estiver no ar:

```sh
dnf list --showduplicates sidera           # o que há
sudo dnf downgrade 'sidera*-1.6.0'         # ir para uma antiga
```

## Sem pacote: pasta clonada

- A mesma tela funciona. A linha Sidera segue as etiquetas `sidera-v*` do GitHub e troca só o código: `config/`, `estado/` e a colinha ficam como estão.
- No Fedora, o botão **Ligar** (ou o `instalar.sh`) põe no sistema o mesmo serviço do pacote, com `sistema/atualizacoes/ligar.sh`. Aí entram sistema, Noctalia e segurança. `ligar.sh desligar` e o `desinstalar.sh` tiram tudo.
- No Arch e em outras distros, o sistema e o Noctalia abrem no terminal, no gerenciador de pacotes.
- Numa pasta com código mudado por quem usa, nada é tocado: o app manda atualizar pelo git.
- Cada troca é um commit, e a anterior fica em `refs/sidera/antes`.
- Para quem usa a pasta, versão nova é etiqueta nova: `git tag sidera-vX.Y.Z` e `git push origin sidera-vX.Y.Z`.

Provas: `ferramentas/sessao-teste/pasta.py` (git) e `ferramentas/pacotes/provar-versoes.sh` (serviço e troca de versão, em contêiner com systemd).

## Como funciona

- O código fica em `/usr`, igual para todos, e atualiza pelo `dnf`. Nenhum arquivo de pacote do Noctalia ou do Umbriel é alterado.
- As configurações são de cada pessoa. Uma atualização do pacote **não** muda as suas.
- O histórico para desfazer fica em `~/.local/share/sidera/historico`: um repositório git só seu, que não é enviado a lugar nenhum.
- Quem usa o Sidera por uma pasta clonada, como neste PC, não é afetado: o `sidera-preparar` percebe e não mexe, a não ser com `--migrar`.
- Os padrões são copiados na primeira entrada. Um padrão que mudar numa versão futura não chega sozinho a quem já configurou.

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

No mesmo dia, a 1.2.0 em partes. Em contêiner: conta nova, atualização a partir da 1.1.0, passagem de uma pasta clonada, arquivos, licenças e remoção, com `provar.sh`. Em máquina virtual com disco cifrado e SELinux ativo: atualização de um Sidera 1.0.5 instalado pela ISO, entrada pela tela de login, tela de boot e idioma do login, sem mudar as escolhas da conta.

![Conta nova na sessão Sidera](prints/2026-12-25-rpm-conta-nova.webp)

Ainda em 01/01/2027, a 1.3.0 com o serviço de atualizações: `provar.sh` sem falhas, e num contêiner com systemd, D-Bus e polkit de verdade, com pacotes reais do Fedora. Pacotes comuns entraram na hora; `mesa` e `wlroots` foram baixados e entraram ao reiniciar; só desligar não armou nada; uma conta comum, de fora, foi recusada. Na máquina virtual com disco cifrado e SELinux ativo, a partir do Sidera 1.0.5 da ISO: instalação sem senha por quem está na frente do PC, recusa de fora dele, e `mesa` e `wlroots` entrando ao reiniciar, com a tela de boot da Vésper.

A 1.4.0: conta nova, atualização a partir da 1.1.1 e remoção em contêiner, e as telas com um serviço de mentira. **A volta a um ponto de restauração ainda não foi testada num disco de verdade.**

A 1.5.0: conta nova, atualização, clone e remoção em contêiner. Com o dracut e o kernel do Fedora: troca do boot para a estrela e de volta, com o módulo da senha do disco presente nos dois, e uma falha do dracut que deixou o boot, o tema e a escolha como estavam. **Ligar um PC com o tema da estrela ainda não foi testado.**

A 1.5.1: o serviço de atualizações de ponta a ponta num contêiner com systemd, da 1.4.0 até a nova, com a instalação ao reiniciar (`testes/etapa8.sh`, no `sidera-repo`), e os apps abrindo com as pastas pessoais renomeadas (`ferramentas/pacotes/testar-pastas.sh`).

**Falta testar num PC de verdade:** entrar pela tela de login (inclusive se o cofre de senhas é criado sozinho), som, digital, bateria e o pacote `sidera-snapshots`.
