<div align="center">

# doka · links youtube

**Baixe vídeos, músicas e playlists do YouTube com uma janela bonita e simples. E ainda "estoure" o volume das suas músicas.**

**Download YouTube videos, music and playlists through a clean, simple window. Plus a music volume booster.**

[![Baixar / Download](https://img.shields.io/github/v/release/Dokaxz/doka-baixador-youtube?label=baixar%20%2F%20download&style=for-the-badge&color=c8ff3d&labelColor=111)](https://github.com/Dokaxz/doka-baixador-youtube/releases/latest)
![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-111?style=for-the-badge&logo=windows)
![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-111?style=for-the-badge)

<img src="docs/opcoes.jpg" alt="Doka mostrando as opções de download de um vídeo" width="800">

[Português](#português) · [English](#english)

</div>

---

## Português

### O que ele faz

- **Vídeo com som:** de 144p até 8K, em MP4 ou MKV. Cada opção já mostra o tamanho do arquivo.
- **Só o áudio:** MP3, M4A, Opus, WAV ou FLAC, de 128 kbps até a qualidade máxima.
- **Só o vídeo:** a imagem sem som, pronta para edição.
- **Playlists inteiras, Shorts e vídeos dublados**, com escolha do idioma do áudio.
- **Capa, informações e legendas em português** gravadas dentro do arquivo.
- **Aba Músicas:** aumenta o volume das suas músicas (até 1.000.000%) sem mexer nos arquivos originais.
- Atalhos: **Ctrl+V** cola o link de qualquer lugar, **1/2/3** troca o tipo, **Ctrl+Enter** baixa.

### Como usar (sem instalar nada)

1. Baixe o **Doka-Links-YouTube.zip** em [Releases](https://github.com/Dokaxz/doka-baixador-youtube/releases/latest).
2. Clique com o botão direito no zip e escolha **Extrair tudo**.
3. Abra a pasta e dê dois cliques em **Doka Links YouTube.exe**.

Python, yt-dlp, ffmpeg e Node já vêm dentro do zip. Se o Windows avisar "O Windows protegeu o computador", clique em **Mais informações** e depois em **Executar assim mesmo**. O aviso aparece porque o programa não tem assinatura digital paga, e o código está todo aqui para você conferir.

Se o YouTube parar de baixar, clique em **Atualizar yt-dlp**, no canto de baixo da janela.

<img src="docs/inicio.jpg" alt="Tela inicial do Doka" width="800">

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
| `doka/` | O programa em Python: fila de downloads, leitura dos vídeos, estourador de volume e janela |
| `web/` | A interface (HTML, CSS e JavaScript) |
| `Doka.pyw` | Ponto de entrada |
| `empacotar.ps1` | Gera a versão portátil para Windows |

Feito sobre o [yt-dlp](https://github.com/yt-dlp/yt-dlp) e o [pywebview](https://github.com/r0x0r/pywebview).

> Use só para baixar conteúdo que você tem direito de baixar, como vídeos seus, de domínio público ou com licença livre.

---

## English

### Features

- **Video with sound:** 144p up to 8K, MP4 or MKV, with the real file size shown for each option.
- **Audio only:** MP3, M4A, Opus, WAV or FLAC, from 128 kbps up to the best quality.
- **Video only:** the picture without sound, ready for editing.
- **Whole playlists, Shorts and dubbed videos**, where you choose the audio language.
- **Cover art, metadata and subtitles** embedded in the file.
- **Music tab:** boosts the volume of your own songs (up to 1,000,000%) without changing the originals.

### Quick start (nothing to install)

1. Download **Doka-Links-YouTube.zip** from [Releases](https://github.com/Dokaxz/doka-baixador-youtube/releases/latest).
2. Extract it, then double-click **Doka Links YouTube.exe**.

Windows SmartScreen may warn you because the app isn't code-signed. Click **More info** and then **Run anyway**. The full source code is right here.

The interface is in Brazilian Portuguese. Translations are welcome!

### Run from source

You need Python 3.12+, [ffmpeg](https://ffmpeg.org) and [Node.js](https://nodejs.org). Run the commands from the Portuguese section above.

> Only download content you have the right to download.

---

## Contribuir / Contributing

Achou um bug ou tem uma ideia? Abra uma [issue](https://github.com/Dokaxz/doka-baixador-youtube/issues). Quer ajudar no código? Leia o [CONTRIBUTING.md](CONTRIBUTING.md).

Found a bug or have an idea? Open an [issue](https://github.com/Dokaxz/doka-baixador-youtube/issues). See [CONTRIBUTING.md](CONTRIBUTING.md) to help with code.

## Licença / License

[MIT](LICENSE)
