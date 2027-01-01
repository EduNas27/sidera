# Privacidade do sistema

O Sidera instalado no computador não envia dados de uso ao projeto e não tem conta. As configurações ficam na sua pasta pessoal.

## Conexões que os programas do Sidera fazem

Como em qualquer acesso à internet, o serviço consultado vê o seu endereço IP.

- **Atualizações:** os repositórios do Fedora Linux, o Terra, o Flathub e o RPM Fusion (se estiver ligado), o serviço de firmware e o Bodhi, do Projeto Fedora, para as datas de cada versão.
- **Logos em Sobre o sistema:** só quando você procura um logo, a busca vai para a Wikipédia, o Wikimedia Commons e o Simple Icons.
- **Sidera Música:** se você pedir o codec de M4A e AAC, ele é baixado uma vez do projeto Electron, no GitHub.
- **Página inicial do navegador:** a busca e os atalhos abrem o site que você escolher. A página em si fica no computador.

Os aplicativos de outros projetos, como o navegador e a loja, seguem a política de cada um.

## O que fica guardado no computador

- Ajustes em `~/.config/sidera` e o histórico deles em `~/.local/share/sidera/historico`, ou na pasta do repositório.
- A área de transferência do launcher guarda o que você copia, para mostrar depois. Para apagar tudo, rode `cliphist wipe` no terminal.
- O relatório de diagnóstico é um arquivo de texto. Ele só sai do computador se você o enviar.

O site do projeto tem uma política própria: https://sideralinux.com.br/privacidade

Contato: edunasc.nascimento@gmail.com
