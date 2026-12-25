# Arquivos, galeria e revisão geral (25/12/2026)

O app passou de 293 para **391 opções em 41 grupos** e ganhou a seção **Arquivos e mídia**.

![Editor de vídeo](prints/2026-12-25-galeria-video.webp)

## O que mudou

| Parte | Novo |
|---|---|
| Gerenciador de arquivos (Luciole) | 82 opções: exibição, uso, aparência, colunas e a janela de escolher arquivo. Ele agora segue as cores do Sidera |
| Aplicativos padrão | Escolher qual programa abre cada tipo de arquivo |
| Sidera Galeria | Zoom em fotos e vídeos, áudios, e um editor de foto, vídeo e áudio que sempre salva uma cópia |
| Janelas | Vídeo destacado (canto, tamanho, áreas, foco) e a moldura de quem está sendo gravado |

![Editor de foto](prints/2026-12-25-galeria-foto.webp)

## Defeitos corrigidos

| Defeito | Efeito |
|---|---|
| Cada captura de tela deixava um processo esperando clique para sempre | Memória ocupada até sair da sessão; agora o aviso expira em 5 minutos |
| Abrir outro arquivo com a Galeria aberta deixava a tela vazia | Corrigido |
| Opções do Luciole com número quebrado eram gravadas como inteiro | Corrigido (a opacidade, por exemplo) |

## O que foi testado

- 2.018 valores das opções do app, numa sessão isolada: gravar, ler e voltar ao padrão, sem falha.
- 81 exportações do editor (cortes, giros, recortes, formatos, velocidade, som), sem falha; a prévia sai igual ao arquivo.
- Todas as telas do app e do menu de terminal, sem falha.

**Não foi testado:** arrastar com mouse ou touchpad de verdade, ouvir o resultado do som, vídeos muito grandes e fotos HEIC/AVIF.
