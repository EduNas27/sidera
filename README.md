# Constelação

Monitor de sistema do Sidera, em janela (GTK 4) e no terminal, com a Vésper comentando o que acontece.

![Visão geral](capturas/janela-visao-geral.webp)

| | |
|---|---|
| **Visão geral** | O seu notebook por dentro, com a marca e o modelo de cada peça: clique numa delas para ver o gráfico na tela do desenho |
| **Programas** | Processos juntos por programa, com pausar, continuar e encerrar. O que derruba a sessão é protegido |
| **Histórico** | Última hora, dia, semana e mês, com os avisos marcados. Guarda 35 dias |
| **Hardware** | Peças, saúde da bateria e do SSD, e relatório em texto |

## O desenho é o seu aparelho

As marcas e os modelos vêm do próprio sistema. No **ThinkPad L14 Gen 1** as peças também ficam no lugar certo, medido no
manual de manutenção da Lenovo e visto de cima, com a tela ao fundo. Nos outros aparelhos a posição é ilustrativa; para
incluir mais um, acrescente a planta dele em `constelacao/maquina.py`. O sistema não informa em qual dos dois encaixes está
cada pente de memória: o do canal A é desenhado à direita.

Os logos são os que você escolheu em **App Sidera → Sobre o sistema → Logos…**. Sem eles, aparece o nome da marca.
O Constelação não traz logo de ninguém.

## Usar

```
./instalar.sh               # põe no menu, só para o seu usuário; --remover desfaz
constelacao                 # janela
constelacao terminal        # terminal (a imagem da Vésper aparece no Kitty)
constelacao relatorio       # só o texto do hardware
constelacao idioma en       # língua: pt, en, es, fr, de, it, zh, ja, ru ou auto; sem nada, mostra as que há
```

Teclas: `a s d f` telas, `j k` escolher, `z` pausar, `v` encerrar, `x` perfil de energia, `n` procurar, `b` ordem ou período, `m` Vésper, `h` ajuda, `c` sair.

## O que saber

- **Sem root e sem internet.** Tudo vem de `/proc`, `/sys` e D-Bus. O que o aparelho não informa aparece como "—".
- **Histórico:** só anota com o Constelação aberto. Em Histórico, "Registrar com a janela fechada" liga um serviço do usuário (8 MB, uma leitura a cada 10 s). Vem desligado.
- **Memória de cada programa** é só a parte dele, sem a que divide com outros; por isso a soma é menor que o total em uso.
- **Rede por programa** conta conexões TCP do seu usuário. QUIC (parte do YouTube, por exemplo) e chamadas em UDP não aparecem ali, só no total.
- Preferências em `~/.config/sidera/constelacao.json` (todas têm controle nas telas); histórico em `~/.local/state/constelacao/`.

## Por dentro

`nucleo.py` lê o sistema, `programas.py` junta processos e manda sinais, `historico.py` guarda e avisa, `vesper.py` escolhe a cara e a fala (regras, sem IA). `janela.py` + `desenho.py` e `terminal.py` são só telas.

Línguas: o código fica em português e `lingua.py` (cópia do `sidera_lingua.py` do Sidera) troca os textos na hora de mostrar, com os dicionários de `constelacao/idiomas/`. Vale a mesma escolha do app Sidera (`~/.config/sidera/idioma.conf`). Língua nova = um JSON a mais. `python3 testes/lingua.py` confere os dicionários.

Testes: `python3 testes/testar.py` (não mexem nas suas configurações). Dependências: python3-gobject, python3-cairo, python3-pillow, gtk4, libadwaita e a fonte Outfit.

RPM: `ferramentas/gerar-rpm.sh` (contêiner; sai em `~/.local/opt/sidera-pacotes`).

Código sob a MIT. A arte da Vésper (`arte/`), cópia reduzida da do `sidera-vesper`, fica fora dela.
