# O Sidera como sistema instalável (avaliação, 25/12/2026)

**Dá para fazer, e o caminho é uma ISO live baseada no Fedora, com nome próprio.** O que falta é principalmente empacotar o Sidera em RPM. Nada foi construído ainda: isto é só a avaliação.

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
| Sidera em RPM | **Falta.** Hoje só a Galeria tem. O resto é instalado por script a partir de um repositório privado |
| Configuração de cada pessoa | **Falta.** O script troca marcadores (pasta, tela, nome) na instalação; na ISO isso precisa acontecer no primeiro login |
| Atualizações | **Falta.** Um repositório próprio (COPR, por exemplo) para o Sidera chegar pelo `dnf` |
| Marca do sistema | **Falta.** Nome, logo, tela de início e identidade em RPM |

## Etapas

1. **Sidera em RPM**, com configuração no primeiro login. Já vale sozinha: instalar em outro PC vira um comando.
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

Começar pela etapa 1. Ela resolve o trabalho mais pesado, melhora a instalação atual e não obriga a publicar nada.
