"""Estourar músicas do próprio PC: cria cópias com o volume lá em cima, usando o ffmpeg.

Os arquivos originais nunca são alterados. As cópias vão para a pasta
"Músicas estouradas", dentro da pasta onde o Doka salva os downloads.
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import threading
import uuid
from pathlib import Path

from . import sistema
from .nucleo import SEM_JANELA, Ferramentas, filtro_volume

log = logging.getLogger('doka.estourar')

EXTENSOES = ('.mp3', '.m4a', '.aac', '.wav', '.flac', '.ogg', '.opus', '.wma', '.aiff', '.aif',
             '.mka', '.webm', '.mp4', '.mkv', '.mov')
FORMATOS_SAIDA = ('mesmo', 'mp3')
PASTA_SAIDA = 'Músicas estouradas'
LIMITE = 3000

# Formatos que a cópia pode manter; o resto (WMA, AAC solto, vídeos...) sai em MP3.
_CODEC = {
    '.mp3': ['-c:a', 'libmp3lame', '-b:a', '320k'],
    '.m4a': ['-c:a', 'aac', '-b:a', '256k'],
    '.wav': ['-c:a', 'pcm_s16le'],
    '.flac': ['-c:a', 'flac'],
    '.ogg': ['-c:a', 'libvorbis', '-q:a', '8'],
    '.opus': ['-c:a', 'libopus', '-b:a', '192k'],
}
_COM_CAPA = {'.mp3', '.m4a', '.flac'}
_RE_TEMPO = re.compile(r'^out_time_us=(\d+)')


def _rotulo_volume(volume: int) -> str:
    return f'{volume:,}%'.replace(',', '.')


def listar_audios(pasta: str) -> list[str]:
    """Músicas da pasta e das subpastas (sem entrar nas que o próprio Doka criou)."""
    achados: list[str] = []
    for raiz, pastas, arquivos in os.walk(pasta):
        pastas[:] = sorted(p for p in pastas if p != PASTA_SAIDA)
        for nome in sorted(arquivos, key=str.lower):
            if Path(nome).suffix.lower() in EXTENSOES:
                achados.append(os.path.join(raiz, nome))
                if len(achados) >= LIMITE:
                    return achados
    return achados


def _livre(destino: Path) -> Path:
    if not destino.exists():
        return destino
    for n in range(2, 1000):
        outro = destino.with_name(f'{destino.stem} ({n}){destino.suffix}')
        if not outro.exists():
            return outro
    return destino


class Musica:
    def __init__(self, caminho: str) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.caminho = caminho
        self.nome = Path(caminho).name
        try:
            self.tamanho = os.path.getsize(caminho)
        except OSError:
            self.tamanho = None
        self.estado = 'espera'  # espera, fila, processando, pronto, erro
        self.pct = 0.0
        self.volume = 100
        self.formato = 'mesmo'
        self.saida: str | None = None
        self.erro: str | None = None

    def como_dict(self) -> dict:
        return {
            'id': self.id, 'nome': self.nome, 'tamanho': self.tamanho, 'estado': self.estado,
            'pct': round(self.pct, 1), 'saida': self.saida, 'erro': self.erro,
            'volume': self.volume, 'saida_nome': Path(self.saida).name if self.saida else None,
        }


class Estourador:
    def __init__(self, ferramentas: Ferramentas, pasta_base) -> None:
        self._f = ferramentas
        self._pasta_base = pasta_base  # função que devolve a pasta onde o Doka salva
        self._trava = threading.RLock()
        self._trabalhador: threading.Thread | None = None
        self._proc: subprocess.Popen | None = None
        self._parando = False
        self.itens: list[Musica] = []

    # ---- lista ----------------------------------------------------------------
    def pasta_saida(self) -> Path:
        return Path(self._pasta_base()) / PASTA_SAIDA

    def listar(self) -> list[dict]:
        with self._trava:
            return [m.como_dict() for m in self.itens]

    def ocupado(self) -> bool:
        with self._trava:
            return any(m.estado in ('fila', 'processando') for m in self.itens)

    def adicionar(self, caminhos) -> int:
        novos: list[str] = []
        for c in caminhos or []:
            if not isinstance(c, str) or not c:
                continue
            if os.path.isdir(c):
                novos += listar_audios(c)
            elif os.path.isfile(c) and Path(c).suffix.lower() in EXTENSOES:
                novos.append(c)
        with self._trava:
            vistos = {os.path.normcase(os.path.abspath(m.caminho)) for m in self.itens}
            saida = os.path.normcase(str(self.pasta_saida()))
            n = 0
            for c in novos:
                chave = os.path.normcase(os.path.abspath(c))
                if chave in vistos or chave.startswith(saida + os.sep) or len(self.itens) >= LIMITE:
                    continue
                vistos.add(chave)
                self.itens.append(Musica(c))
                n += 1
        log.info('músicas adicionadas: %d', n)
        return n

    def remover(self, id_: str) -> None:
        with self._trava:
            self.itens = [m for m in self.itens if m.id != id_ or m.estado in ('fila', 'processando')]

    def limpar(self) -> None:
        with self._trava:
            self.itens = [m for m in self.itens if m.estado in ('fila', 'processando')]

    def obter(self, id_: str) -> Musica | None:
        with self._trava:
            return next((m for m in self.itens if m.id == id_), None)

    # ---- estourar -------------------------------------------------------------
    def estourar(self, volume: int, formato: str) -> int:
        with self._trava:
            alvo = [m for m in self.itens if m.estado in ('espera', 'erro')]
            if not alvo:  # tudo já pronto: refaz com o volume novo
                alvo = [m for m in self.itens if m.estado == 'pronto']
            for m in alvo:
                m.estado, m.pct, m.erro, m.saida = 'fila', 0.0, None, None
                m.volume, m.formato = volume, formato
            self._parando = False
            if alvo and self._trabalhador is None:
                self._trabalhador = threading.Thread(target=self._laco, name='estourar', daemon=True)
                self._trabalhador.start()
            return len(alvo)

    def parar(self) -> None:
        with self._trava:
            self._parando = True
            for m in self.itens:
                if m.estado == 'fila':
                    m.estado = 'espera'
            proc = self._proc
        if proc and proc.poll() is None:
            sistema.matar_arvore(proc.pid)

    def encerrar(self) -> None:
        self.parar()

    def _laco(self) -> None:
        while True:
            with self._trava:
                m = next((i for i in self.itens if i.estado == 'fila'), None)
                if m is None or self._parando:
                    self._trabalhador = None  # sai dentro da trava: estourar() sabe que precisa de outro
                    return
                m.estado = 'processando'
            try:
                self._processar(m)
            except Exception:
                log.exception('falha ao estourar %s', m.caminho)
                m.estado, m.erro = 'erro', 'Algo deu errado com essa música.'

    def _duracao(self, caminho: str) -> float | None:
        ffprobe = Path(self._f.ffmpeg).with_name('ffprobe.exe') if self._f.ffmpeg else None
        exe = str(ffprobe) if ffprobe and ffprobe.exists() else shutil.which('ffprobe')
        if not exe:
            return None
        try:
            p = subprocess.run([exe, '-v', 'error', '-show_entries', 'format=duration',
                                '-of', 'default=nw=1:nk=1', caminho],
                               capture_output=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
            return float(p.stdout.decode('utf-8', 'replace').strip() or 0) or None
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return None

    def _processar(self, m: Musica) -> None:
        if not self._f.ffmpeg:
            m.estado, m.erro = 'erro', 'O ffmpeg não foi encontrado na pasta bin.'
            return
        if not os.path.isfile(m.caminho):
            m.estado, m.erro = 'erro', 'O arquivo não está mais nesse lugar.'
            return
        ext = Path(m.caminho).suffix.lower()
        ext_saida = '.mp3' if m.formato == 'mp3' or ext not in _CODEC else ext
        pasta = self.pasta_saida()
        pasta.mkdir(parents=True, exist_ok=True)
        destino = _livre(pasta / f'{Path(m.caminho).stem} (estourada {_rotulo_volume(m.volume)}){ext_saida}')
        parcial = destino.with_name(destino.stem + '.parcial' + ext_saida)
        duracao = self._duracao(m.caminho)

        tentativas = (True, False) if ext in _COM_CAPA and ext_saida in _COM_CAPA else (False,)
        for com_capa in tentativas:
            cmd = [self._f.ffmpeg, '-hide_banner', '-nostdin', '-y', '-loglevel', 'error',
                   '-i', m.caminho, '-map', '0:a:0']
            if com_capa:
                cmd += ['-map', '0:v:0?', '-c:v', 'copy', '-disposition:v:0', 'attached_pic']
            cmd += ['-map_metadata', '0', '-af', filtro_volume(m.volume), *_CODEC[ext_saida],
                    '-progress', 'pipe:1', '-nostats', str(parcial)]
            erros: list[str] = []
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
            with self._trava:
                self._proc = proc
            leitor = threading.Thread(target=lambda: erros.append(proc.stderr.read().decode('utf-8', 'replace')),
                                      daemon=True)
            leitor.start()
            for bruto in proc.stdout:
                achado = _RE_TEMPO.match(bruto.decode('ascii', 'replace').strip())
                if achado and duracao:
                    m.pct = min(99.0, int(achado.group(1)) / 1e6 / duracao * 100)
            rc = proc.wait()
            leitor.join(timeout=5)
            with self._trava:
                self._proc = None
                parando = self._parando
            if parando:
                parcial.unlink(missing_ok=True)
                m.estado, m.pct = 'espera', 0.0
                return
            if rc == 0 and parcial.exists():
                os.replace(parcial, destino)
                m.estado, m.pct, m.saida = 'pronto', 100.0, str(destino)
                return
            parcial.unlink(missing_ok=True)
            log.warning('ffmpeg falhou (capa=%s) em %s: %s', com_capa, m.caminho, ''.join(erros).strip()[-600:])
        m.estado, m.erro = 'erro', 'O ffmpeg não conseguiu ler esse arquivo.'
