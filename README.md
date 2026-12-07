<div align="center">

# doka · links youtube

Baixe vídeos, músicas e playlists do YouTube numa janela simples. Também dá para estourar o volume das suas músicas e cortar clipes.

Download YouTube videos, music and playlists through a simple window. It can also boost the volume of your songs and cut clips.

[![Baixar / Download](https://img.shields.io/github/v/release/Dokaxz/doka-baixador-youtube?label=baixar%20%2F%20download&style=for-the-badge&color=ff4d5e&labelColor=111)](https://github.com/Dokaxz/doka-baixador-youtube/releases/latest)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-111?style=for-the-badge&logo=windows)
![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-111?style=for-the-badge)

<img src="docs/opcoes.jpg" alt="Doka com um vídeo aberto, mostrando cada resolução com o tamanho do arquivo" width="800">

[Português](#português) · [English](#english)

</div>

## Português

### O que ele faz

- Baixa vídeo com som de 144p até 8K, em MP4 ou MKV. Cada opção já mostra o tamanho do arquivo.
- Baixa só o áudio, em MP3, M4A, Opus, WAV ou FLAC, de 128 kbps até a qualidade máxima.
- Baixa só a imagem, sem som, para quem vai editar.
- Aceita playlists inteiras, Shorts e vídeos dublados, e você escolhe o idioma do áudio.
- Grava a capa, as informações e as legendas em português dentro do arquivo.
- Na aba Músicas, aumenta o volume das suas músicas (até 1.000.000%) em cópias novas. Os arquivos originais ficam como estão.
- Na aba Cortar, você abre um clipe, marca o início e o fim e salva só esse trecho. O clipe original não muda.
- Aceita músicas, pastas e clipes arrastados direto para a janela.
- Atalhos: <kbd>Ctrl</kbd>+<kbd>V</kbd> cola o link de qualquer lugar, <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> trocam o tipo de download e <kbd>Ctrl</kbd>+<kbd>Enter</kbd> baixa.

<table>
<tr>
<td><img src="docs/musicas.png" alt="Aba Músicas, com o volume de 50% até 1.000.000%"></td>
<td><img src="docs/cortar.png" alt="Aba Cortar, para salvar só um trecho de um clipe"></td>
</tr>
</table>

### Como usar (sem instalar nada)

1. Baixe o **Doka-Links-YouTube.zip** em [Releases](https://github.com/Dokaxz/doka-baixador-youtube/releases/latest).
2. Clique com o botão direito no zip e escolha **Extrair tudo**.
3. Abra a pasta e dê dois cliques em **Doka Links YouTube.exe**.

Python, yt-dlp, ffmpeg e Node já vêm dentro do zip. Se o Windows avisar "O Windows protegeu o computador", clique em **Mais informações** e depois em **Executar assim mesmo**. O aviso aparece porque o programa não tem assinatura digital paga, e o código está todo aqui para você conferir.

Se o YouTube parar de baixar, clique em **Atualizar yt-dlp**, no canto de baixo da janela.

### Rodar pelo código

Você precisa do Python 3.12 ou mais novo, do [ffmpeg](https://ffmpeg.org) e do [Node.js](https://nodejs.org) instalados.

```powershell
python -m venv .venv
.venv\Scripts\pip install pywebview
mkdir bin; curl -L -o bin\yt-dlp.exe https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe
.venv\Scripts\python Doka.pyw
```

Para gerar a versão portátil (a pasta e o zip), instale também o `pyinstaller` na `.venv` e rode `empacotar.ps1`.

### Como o código está organizado

| Pasta / arquivo | O que é |
|---|---|
| `doka/` | O programa em Python: fila de downloads, leitura dos vídeos, estourador de volume, cortes e janela |
| `web/` | A interface (HTML, CSS e JavaScript) |
| `Doka.pyw` | Ponto de entrada |
| `empacotar.ps1` | Gera a versão portátil para Windows |

Feito sobre o [yt-dlp](https://github.com/yt-dlp/yt-dlp) e o [pywebview](https://github.com/r0x0r/pywebview).

> Use só para baixar conteúdo que você tem direito de baixar, como vídeos seus, de domínio público ou com licença livre.

## English

### Features

- Video with sound from 144p up to 8K, as MP4 or MKV, with the file size shown for each option.
- Audio only as MP3, M4A, Opus, WAV or FLAC, from 128 kbps up to the best quality.
- Video only, without sound, for editing.
- Whole playlists, Shorts and dubbed videos, where you pick the audio language.
- Cover art, metadata and subtitles embedded in the file.
- The Music tab boosts the volume of your own songs (up to 1,000,000%) into new copies and leaves the originals alone.
- The Cut tab saves just a part of a clip: mark the start and the end, and the original clip stays as it was.
- You can drag songs, folders and clips straight onto the window.

### Quick start (nothing to install)

1. Download **Doka-Links-YouTube.zip** from [Releases](https://github.com/Dokaxz/doka-baixador-youtube/releases/latest).
2. Extract it, then double-click **Doka Links YouTube.exe**.

Windows SmartScreen may warn you because the app isn't code-signed. Click **More info** and then **Run anyway**. The full source code is right here.

The interface is in Brazilian Portuguese. Translations are welcome!

### Run from source

You need Python 3.12+, [ffmpeg](https://ffmpeg.org) and [Node.js](https://nodejs.org). Run the commands from the Portuguese section above.

> Only download content you have the right to download.

## Contribuir / Contributing

Achou um bug ou tem uma ideia? Abra uma [issue](https://github.com/Dokaxz/doka-baixador-youtube/issues). Quer ajudar no código? Leia o [CONTRIBUTING.md](CONTRIBUTING.md).

Found a bug or have an idea? Open an [issue](https://github.com/Dokaxz/doka-baixador-youtube/issues). See [CONTRIBUTING.md](CONTRIBUTING.md) to help with code.

## Licença / License

[MIT](LICENSE)
