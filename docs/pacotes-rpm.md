# O Sidera em pacotes do Fedora (RPM)

Instalar em outro PC passa a ser: habilitar o Terra, instalar os pacotes e escolher **Sidera** na tela de login. Por enquanto os pacotes só existem neste computador; nada foi publicado.

## Os pacotes

| Pacote | O que traz | Precisa? |
|---|---|---|
| `sidera` | Tudo: app, menu do terminal, configurações, fonte, sessão e as dependências | Sim |
| `sidera-papeis` | Os papéis de parede da Vésper | Vem junto; pode tirar |
| `sidera-arte-vesper` | Os desenhos em camadas para App → Papéis da Vésper (12 MB) | Vem junto; sem ele, a seção avisa que falta a arte |
| `sidera-firefox` | A ligação da página inicial com o Firefox | Opcional |
| `sidera-snapshots` | Snapshot antes e depois de cada `dnf` | Só com Btrfs e snapper prontos |

O Constelação, o monitor de sistema, tem pacote próprio, recomendado pelo `sidera`: `constelacao/ferramentas/gerar-rpm.sh`. Instale o arquivo dele junto.

A Sidera Galeria também tem [pacote próprio](guia-de-uso.md#sidera-galeria), para quem quer só ela.

## Gerar

```sh
ferramentas/pacotes/gerar.sh
```

Sai em `~/.local/opt/sidera-pacotes`. Usa um contêiner, não instala nada no PC e só inclui o que está no git. A arte em camadas vem do repositório da Vésper, ao lado deste (`VESPER=pasta` para outro lugar). Mudou o Sidera: suba `VERSAO` no começo do script.

## Instalar em outro Fedora 45

```sh
sudo dnf install --nogpgcheck --repofrompath 'terra,https://repos.fyralabs.com/terra$releasever' terra-release
sudo dnf install ./sidera-1.0.8-*.rpm ./sidera-papeis-1.0.8-*.rpm ./sidera-arte-vesper-1.0.8-*.rpm
```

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
- Os pacotes não são assinados. Para publicar será preciso assinar e ter um repositório.

## O que foi testado

Em 25/12/2026, num Fedora 45 limpo dentro de um contêiner, com `ferramentas/pacotes/testar.sh`:

- instalar, configurar contas novas, mudar uma opção, voltar ao último que funcionou e voltar ao de fábrica;
- atualizar de uma versão para outra sem perder a configuração da pessoa;
- abrir a sessão Sidera e o app com uma conta zerada, sem monitor.

Em 26/12/2026, a versão 1.0.8 no mesmo teste: os seis modelos dos Papéis da Vésper montados só com a arte do pacote.

![Conta nova na sessão Sidera](prints/2026-12-25-rpm-conta-nova.webp)

**Falta testar num PC de verdade:** entrar pela tela de login (inclusive se o cofre de senhas é criado sozinho), som, digital, bateria e o pacote `sidera-snapshots`.
