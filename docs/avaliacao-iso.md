# O Sidera como sistema instalável (avaliação, 25/12/2026)

**Dá para fazer, e o caminho é uma ISO live baseada no Fedora, com nome próprio.** Os pacotes (etapa 1) e a ISO de teste já foram feitos; a receita está em [`iso/`](../iso/README.md). O texto abaixo é a avaliação original.

## Nome e regras

- "Sabor" ou "Spin" do Fedora é título oficial, que depende de aprovação do projeto. O Sidera seria um **Fedora Remix**, que [não precisa de autorização](https://docs.fedoraproject.org/en-US/legal/trademarks/).
- Para isso: trocar os pacotes de logo e identidade do Fedora pelos nossos, deixar "Sidera" em mais destaque que "Fedora Remix" e avisar que o sistema é modificado e onde baixar o Fedora original.
- Os codecs do RPM Fusion ficam fora da ISO, por causa das patentes. O Sidera os oferece depois de instalado.

## Tamanho

Simulei a lista de pacotes no Fedora 45, sem instalar: **1.159 pacotes, cerca de 1 GiB para baixar e 4 GiB instalados**. A ISO deve ficar perto de 2 GB (estimativa). A inteligência da Vésper fica de fora: são vários GB, baixados só por quem quiser.

## O que já existe e o que falta

| Parte | Situação |
|---|---|
| Noctalia | Pronto, no repositório do Fedora |
| Umbriel, Luciole e a tela de login | Prontos, no repositório Terra |
| Ferramenta que monta a ISO | [KIWI](https://forge.fedoraproject.org/releng/kiwi-descriptions), a mesma das ISOs oficiais |
| Instalador | `anaconda-live`, o do Fedora. Falta testar dentro do Umbriel |
| Secure Boot | Deve funcionar, porque o kernel e o carregador são os do Fedora. Falta testar |
| Sidera em RPM | [Pronto para testar](pacotes-rpm.md): quatro pacotes gerados neste PC, ainda não publicados |
| Configuração de cada pessoa | Pronto: a sessão Sidera configura a conta na primeira entrada |
| Atualizações | **Falta.** Um repositório próprio (COPR, por exemplo) para o Sidera chegar pelo `dnf` |
| Marca do sistema | **Falta.** Nome, logo, tela de início e identidade em RPM |

## Etapas

1. **Sidera em RPM**, com configuração no primeiro login. Feito em 25/12/2026.
2. **ISO de teste** para uso próprio, com a descrição do KIWI.
3. **Testes** em máquina virtual e em um PC de verdade, por pendrive, incluindo o instalador.
4. **Identidade e boas-vindas**, com a Vésper apresentando o sistema.
5. **Publicação**, se quiser: repositório de atualizações, página e verificação do arquivo.

## Riscos

- **Manutenção:** o Fedora lança uma versão a cada seis meses, e cada uma pede uma ISO nova e testada.
- **Terra:** três peças centrais vêm de lá. Se uma falhar, a ISO não monta.
- **Privacidade:** publicar a ISO publica o código do Sidera, que hoje é privado.
- **Testes neste PC:** a virtualização está desligada (`/dev/kvm` não existe), então a máquina virtual seria muito lenta.
- **Montagem:** o KIWI precisa de administrador e de alguns pacotes novos.
- **Hospedagem:** o GitHub aceita até 2 GiB por arquivo; a ISO pode passar disso.

## Recomendação

Testar os pacotes em um PC ou SSD de verdade antes de montar a ISO: é onde aparecem problemas de tela, som e login que o contêiner não mostra.
