"""Caminhos, ferramentas externas (yt-dlp, ffmpeg, runtime JS), preferências e histórico."""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from . import sistema

# Empacotado (Doka.exe do PyInstaller): web/, bin/ e dados/ ficam ao lado do .exe.
if getattr(sys, 'frozen', False):
    BASE = Path(sys.executable).resolve().parent
else:
    BASE = Path(__file__).resolve().parent.parent
WEB = BASE / 'web'
BIN = BASE / 'bin'
DADOS = BASE / 'dados'
SEM_JANELA = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)

log = logging.getLogger('doka')


def configurar_log() -> None:
    DADOS.mkdir(parents=True, exist_ok=True)
    arquivo = DADOS / 'doka.log'
    try:
        if arquivo.exists() and arquivo.stat().st_size > 512_000:
            arquivo.replace(DADOS / 'doka.log.1')
    except OSError:
        pass
    logging.basicConfig(
        filename=arquivo, level=logging.INFO, encoding='utf-8',
        format='%(asctime)s %(levelname)s %(name)s: %(message)s',
    )


def _achar(nome: str) -> str | None:
    local = BIN / f'{nome}.exe'
    if local.is_file():
        return str(local)
    return shutil.which(nome)


class Ferramentas:
    """Localiza o yt-dlp, o ffmpeg e um runtime de JavaScript (o YouTube exige um)."""

    def __init__(self) -> None:
        self.ytdlp = _achar('yt-dlp')
        self.ffmpeg = _achar('ffmpeg')
        self.deno = _achar('deno')
        self.node = None if self.deno else _achar('node')
        self.versao: str | None = None

    def args_base(self) -> list[str]:
        args = ['--ignore-config', '--encoding', 'utf-8', '--no-colors']
        if self.deno:
            args += ['--js-runtimes', f'deno:{self.deno}']
        elif self.node:
            args += ['--js-runtimes', f'node:{self.node}']
        if self.ffmpeg:
            args += ['--ffmpeg-location', self.ffmpeg]
        return args

    def ler_versao(self) -> str | None:
        if not self.ytdlp:
            return None
        try:
            p = subprocess.run([self.ytdlp, '--version'], capture_output=True, timeout=30,
                               stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
            self.versao = p.stdout.decode('utf-8', 'replace').strip() or None
        except Exception:
            log.exception('não consegui ler a versão do yt-dlp')
        return self.versao

    def atualizar(self) -> tuple[bool, str]:
        if not self.ytdlp:
            return False, 'O yt-dlp não foi encontrado na pasta bin.'
        antes = self.versao
        try:
            p = subprocess.run([self.ytdlp, '-U'], capture_output=True, timeout=240,
                               stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
        except subprocess.TimeoutExpired:
            return False, 'A atualização demorou demais. Tente de novo mais tarde.'
        except OSError:
            log.exception('não consegui rodar yt-dlp -U')
            return False, 'Não consegui abrir o yt-dlp para atualizar. Veja se ele está na pasta bin.'
        saida = (p.stdout + p.stderr).decode('utf-8', 'replace')
        log.info('yt-dlp -U: %s', saida.strip())
        self.ler_versao()
        if 'up to date' in saida.lower():
            return True, f'O yt-dlp já está na versão mais nova ({self.versao}).'
        if p.returncode == 0 and self.versao != antes:
            return True, f'yt-dlp atualizado para {self.versao}.'
        if p.returncode == 0:
            return True, f'yt-dlp verificado ({self.versao}).'
        return False, 'Não consegui atualizar o yt-dlp agora. Verifique a internet.'


MODOS = ('av', 'a', 'v')
CONTAINERS = ('mp4', 'mkv')
AUDIO_FORMATOS = ('mp3', 'm4a', 'opus', 'wav', 'flac')
AUDIO_QUALIDADES = ('0', '320', '256', '192', '128', '96')
# Volume em percentual. 100 = original. O máximo (1.000.000%) vira praticamente uma onda quadrada: estouradaço.
VOLUMES = (50, 100, 200, 500, 1000, 10_000, 100_000, 1_000_000)


def filtro_volume(volume: int) -> str:
    """Filtro de áudio do ffmpeg. Acima de 100%, o corte duro segura o pico em 0 dB:
    quanto mais alto, mais estourado, sem o encoder receber amostras fora da escala."""
    return f'volume={volume / 100:g}' + (',asoftclip=type=hard' if volume > 100 else '')


PADRAO = {
    'pasta': None,
    'modo': 'av',
    'altura': 1080,
    'container': 'mp4',
    'audio_formato': 'mp3',
    'audio_qualidade': '320',
    'capa': True,
    'legendas': False,
    'idioma': None,
}


def validar_preferencias(novos: dict) -> dict:
    limpos = {}
    for chave, valor in (novos or {}).items():
        if chave == 'modo' and valor in MODOS:
            limpos[chave] = valor
        elif chave == 'container' and valor in CONTAINERS:
            limpos[chave] = valor
        elif chave == 'audio_formato' and valor in AUDIO_FORMATOS:
            limpos[chave] = valor
        elif chave == 'audio_qualidade' and str(valor) in AUDIO_QUALIDADES:
            limpos[chave] = str(valor)
        elif chave == 'altura' and isinstance(valor, int) and 0 < valor <= 10000:
            limpos[chave] = valor
        elif chave in ('capa', 'legendas') and isinstance(valor, bool):
            limpos[chave] = valor
        elif chave == 'idioma' and (valor is None or (isinstance(valor, str) and len(valor) <= 20)):
            limpos[chave] = valor
    return limpos


def _gravar_json(arquivo: Path, dados) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    temporario = arquivo.with_suffix('.tmp')
    temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding='utf-8')
    temporario.replace(arquivo)


class Preferencias:
    def __init__(self) -> None:
        self._arquivo = DADOS / 'preferencias.json'
        self._trava = threading.Lock()
        self.dados = dict(PADRAO)
        try:
            salvo = json.loads(self._arquivo.read_text(encoding='utf-8'))
            self.dados.update(validar_preferencias(salvo))
            if isinstance(salvo.get('pasta'), str):
                self.dados['pasta'] = salvo['pasta']
        except FileNotFoundError:
            pass
        except Exception:
            log.exception('preferências corrompidas; usando o padrão')
        if not self.dados['pasta'] or not Path(self.dados['pasta']).is_dir():
            self.dados['pasta'] = str(sistema.pasta_downloads())

    def atualizar(self, novos: dict) -> None:
        with self._trava:
            self.dados.update(novos)
            try:
                _gravar_json(self._arquivo, self.dados)
            except OSError:
                log.exception('não consegui salvar as preferências')


class Historico:
    """Downloads concluídos, para continuarem na lista depois de fechar o app."""

    LIMITE = 80

    def __init__(self) -> None:
        self._arquivo = DADOS / 'historico.json'
        self._trava = threading.Lock()
        self.itens: list[dict] = []
        try:
            dados = json.loads(self._arquivo.read_text(encoding='utf-8'))
            if isinstance(dados, list):
                self.itens = [i for i in dados if isinstance(i, dict)][: self.LIMITE]
        except FileNotFoundError:
            pass
        except Exception:
            log.exception('histórico corrompido; começando vazio')

    def gravar(self, itens: list[dict]) -> None:
        with self._trava:
            self.itens = itens[: self.LIMITE]
            try:
                _gravar_json(self._arquivo, self.itens)
            except OSError:
                log.exception('não consegui salvar o histórico')
