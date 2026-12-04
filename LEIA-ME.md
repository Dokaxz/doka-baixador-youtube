# Doka Links YouTube

Baixador de vídeos do YouTube com interface própria, feito sobre o [yt-dlp](https://github.com/yt-dlp/yt-dlp), e estourador de músicas do PC.

## Aba Músicas

Escolha músicas, uma pasta inteira ou arraste tudo para a janela, defina o volume (até 1.000.000%) e clique em **Estourar tudo**. As cópias vão para `Músicas estouradas`, dentro da pasta de downloads, e os originais não são alterados.

## Como abrir

Dois cliques em **Doka.exe**.

## O que dá para fazer

- **Vídeo com som**: escolha a resolução (de 144p até 8K, conforme o vídeo), a faixa de áudio e o formato (MP4 ou MKV). Cada opção mostra o tamanho real do arquivo.
- **Só o áudio**: MP3, M4A, Opus, WAV ou FLAC, de 128 kbps até a qualidade máxima, ou o áudio original sem recodificar.
- **Só o vídeo**: a imagem sem a faixa de som, para edição.
- Playlists inteiras (ficam numa pasta com o nome da lista), Shorts, e vídeos dublados (escolha o idioma do áudio).
- Capa e informações gravadas dentro do arquivo; legendas em português quando houver.

Atalhos: **Ctrl+V** em qualquer lugar cola o link · **1**, **2** e **3** trocam o que baixar · **Ctrl+Enter** baixa.

## Onde os arquivos vão

Na pasta Downloads. Para trocar, clique em **Salvar em** no topo da janela.

## Se parar de funcionar

O YouTube muda de tempos em tempos e o yt-dlp acompanha. Clique em **Atualizar yt-dlp**, no canto de baixo da lista de downloads.

## O que tem nesta pasta

| Item | Para que serve |
|---|---|
| `Doka.exe` | Abre o programa |
| `bin/yt-dlp.exe` | O yt-dlp oficial |
| `doka/` | O programa em Python |
| `web/` | A interface |
| `.venv/` | O Python com o pywebview, que desenha a janela. Não apague |
| `dados/` | Preferências, histórico e o registro de erros (`doka.log`). Criada ao abrir; pode apagar para zerar |

O Doka usa o **ffmpeg** e o **Node.js** já instalados neste computador. O ffmpeg junta vídeo e áudio e converte para MP3. O Node é o que o yt-dlp usa para passar pela proteção do YouTube.

## Versão para os amigos (não precisa instalar nada)

Rode `empacotar.ps1` (botão direito > Executar com o PowerShell). Ele gera a pasta **Doka-Links-YouTube** e o **Doka-Links-YouTube.zip**, com Python, pywebview, yt-dlp, ffmpeg e Node dentro. Quem recebe só extrai o zip e abre o `Doka Links YouTube.exe`. As instruções para eles estão em `LEIA-ME-AMIGOS.txt`, que vai dentro da pasta como `LEIA-ME.txt`.
