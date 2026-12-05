"""Cortar clipes: abre um vídeo do PC, mostra no player e salva trechos com o ffmpeg.

O clipe original nunca é alterado. Os cortes vão para "Clipes cortados", dentro da
pasta onde o Doka salva os downloads.
"""
from __future__ import annotations

import json
import logging
import mimetypes
import os
import re
import secrets
import subprocess
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote, urlparse

from . import sistema
from .nucleo import DADOS, SEM_JANELA, Ferramentas, filtro_volume

log = logging.getLogger('doka.cortar')

EXTENSOES_VIDEO = ('.mp4', '.mkv', '.mov', '.webm', '.m4v', '.avi', '.flv', '.ts', '.wmv')
PASTA_SAIDA = 'Clipes cortados'
MODOS = ('rapido', 'preciso')
_RE_TEMPO = re.compile(r'^out_time_us=(\d+)')
_TIPOS = {'.mp4': 'video/mp4', '.m4v': 'video/mp4', '.mov': 'video/quicktime', '.webm': 'video/webm',
          '.mkv': 'video/x-matroska'}


def _rotulo_tempo(s: float) -> str:
    s = int(s)
    h, m, seg = s // 3600, s % 3600 // 60, s % 60
    return f'{h}h{m:02d}m{seg:02d}s' if h else f'{m}m{seg:02d}s'


def _livre(destino: Path) -> Path:
    if not destino.exists():
        return destino
    for n in range(2, 1000):
        outro = destino.with_name(f'{destino.stem} ({n}){destino.suffix}')
        if not outro.exists():
            return outro
    return destino


class ServidorMidia:
    """Serve o clipe aberto para o player (com Range, para dar para pular no vídeo)."""

    def __init__(self) -> None:
        self._arquivos: dict[str, str] = {}
        midia = self

        class Manipulador(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                # Só atende 127.0.0.1 com o Host certo (bloqueia DNS rebinding de sites).
                if self.headers.get('Host', '') != f'127.0.0.1:{midia.porta}':
                    self.send_error(403)
                    return
                partes = urlparse(self.path).path.strip('/').split('/', 1)
                caminho = midia._arquivos.get(unquote(partes[0])) if partes else None
                if not caminho or not os.path.isfile(caminho):
                    self.send_error(404)
                    return
                total = os.path.getsize(caminho)
                inicio, fim = 0, total - 1
                faixa = re.match(r'bytes=(\d*)-(\d*)', self.headers.get('Range') or '')
                if faixa:
                    a, b = faixa.groups()
                    if a:
                        inicio = int(a)
                        fim = int(b) if b else total - 1
                    elif b:
                        inicio = max(0, total - int(b))
                    fim = min(fim, total - 1)
                    if inicio > fim:
                        self.send_response(416)
                        self.send_header('Content-Range', f'bytes */{total}')
                        self.end_headers()
                        return
                    self.send_response(206)
                    self.send_header('Content-Range', f'bytes {inicio}-{fim}/{total}')
                else:
                    self.send_response(200)
                tipo = _TIPOS.get(Path(caminho).suffix.lower()) or mimetypes.guess_type(caminho)[0] or 'application/octet-stream'
                self.send_header('Content-Type', tipo)
                self.send_header('Accept-Ranges', 'bytes')
                self.send_header('Content-Length', str(fim - inicio + 1))
                self.send_header('Cache-Control', 'no-store')
                self.end_headers()
                try:
                    with open(caminho, 'rb') as f:
                        f.seek(inicio)
                        falta = fim - inicio + 1
                        while falta > 0:
                            bloco = f.read(min(1 << 20, falta))
                            if not bloco:
                                break
                            self.wfile.write(bloco)
                            falta -= len(bloco)
                except (ConnectionError, OSError):
                    pass  # o player cancelou o pedido (normal ao pular no vídeo)

            def log_message(self, *args) -> None:
                pass

        self._http = ThreadingHTTPServer(('127.0.0.1', 0), Manipulador)
        self._http.daemon_threads = True
        self.porta = self._http.server_address[1]
        threading.Thread(target=self._http.serve_forever, name='midia', daemon=True).start()

    def publicar(self, caminho: str) -> str:
        token = secrets.token_urlsafe(18)
        self._arquivos = {token: caminho}  # só o clipe aberto fica acessível
        return f'http://127.0.0.1:{self.porta}/{token}/{quote(Path(caminho).name)}'

    def encerrar(self) -> None:
        self._http.shutdown()


class Corte:
    def __init__(self, origem: str, ini: float, fim: float, modo: str, volume: int) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.origem = origem
        self.ini, self.fim = ini, fim
        self.modo, self.volume = modo, volume
        self.estado = 'fila'  # fila, processando, pronto, erro
        self.pct = 0.0
        self.saida: str | None = None
        self.erro: str | None = None

    def como_dict(self) -> dict:
        return {
            'id': self.id, 'origem': Path(self.origem).name, 'ini': self.ini, 'fim': self.fim,
            'modo': self.modo, 'volume': self.volume, 'estado': self.estado, 'pct': round(self.pct, 1),
            'saida_nome': Path(self.saida).name if self.saida else None, 'erro': self.erro,
        }


class Cortador:
    def __init__(self, ferramentas: Ferramentas, pasta_base) -> None:
        self._f = ferramentas
        self._pasta_base = pasta_base
        self._trava = threading.RLock()
        self._midia: ServidorMidia | None = None
        self._trabalhador: threading.Thread | None = None
        self._proc: subprocess.Popen | None = None
        self._encerrando = False
        self.clipe: dict | None = None
        self.cortes: list[Corte] = []

    def pasta_saida(self) -> Path:
        return Path(self._pasta_base()) / PASTA_SAIDA

    def _ffprobe(self) -> str | None:
        if not self._f.ffmpeg:
            return None
        p = Path(self._f.ffmpeg).with_name('ffprobe.exe')
        return str(p) if p.exists() else None

    # ---- abrir ----------------------------------------------------------------
    def abrir(self, caminho: str) -> dict:
        if not os.path.isfile(caminho) or Path(caminho).suffix.lower() not in EXTENSOES_VIDEO:
            return {'erro': 'Esse arquivo não é um vídeo que o Doka abre (MP4, MKV, MOV, WEBM, AVI...).'}
        info = self._sondar(caminho)
        if not info.get('duracao'):
            return {'erro': 'Não consegui ler esse vídeo. Ele pode estar corrompido ou ainda sendo gravado.'}
        if self._midia is None:
            self._midia = ServidorMidia()
        self.clipe = {
            'id': uuid.uuid4().hex[:12], 'caminho': caminho, 'nome': Path(caminho).name,
            'tamanho': os.path.getsize(caminho), 'url': self._midia.publicar(caminho), 'previa': False, **info,
        }
        log.info('clipe aberto: %s (%.1fs, %s)', caminho, info['duracao'], info.get('vcodec'))
        return {'ok': True, 'clipe': self.clipe}

    def _sondar(self, caminho: str) -> dict:
        exe = self._ffprobe()
        if not exe:
            return {}
        try:
            p = subprocess.run([exe, '-v', 'error', '-print_format', 'json', '-show_format', '-show_streams', caminho],
                               capture_output=True, timeout=30, stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
            d = json.loads(p.stdout.decode('utf-8', 'replace') or '{}')
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return {}
        video = next((s for s in d.get('streams', []) if s.get('codec_type') == 'video'
                      and not (s.get('disposition') or {}).get('attached_pic')), {})
        audios = [s for s in d.get('streams', []) if s.get('codec_type') == 'audio']
        try:
            duracao = float((d.get('format') or {}).get('duration') or video.get('duration') or 0)
        except ValueError:
            duracao = 0
        fps = 0.0
        try:
            n, q = (video.get('avg_frame_rate') or '0/1').split('/')
            fps = round(float(n) / float(q), 2) if float(q) else 0.0
        except ValueError:
            pass
        return {'duracao': duracao, 'largura': video.get('width'), 'altura': video.get('height'),
                'vcodec': video.get('codec_name'), 'fps': fps, 'audios': len(audios)}

    def previa(self) -> dict:
        """Gera uma cópia leve em MP4 (H.264) quando o player não abre o formato original."""
        c = self.clipe
        if not c or not self._f.ffmpeg:
            return {'erro': 'Abra um clipe primeiro.'}
        destino = DADOS / 'tmp' / f'previa-{c["id"]}.mp4'
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not destino.exists():
            cmd = [self._f.ffmpeg, '-hide_banner', '-nostdin', '-y', '-loglevel', 'error', '-i', c['caminho'],
                   '-map', '0:v:0', '-map', '0:a:0?', '-vf', 'scale=-2:min(720\\,ih)', '-c:v', 'libx264',
                   '-preset', 'ultrafast', '-crf', '26', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
                   '-movflags', '+faststart', str(destino)]
            p = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
            if p.returncode != 0:
                destino.unlink(missing_ok=True)
                log.warning('prévia falhou: %s', p.stderr.decode('utf-8', 'replace')[-600:])
                return {'erro': 'Não consegui preparar esse vídeo para o player.'}
        c['url'] = self._midia.publicar(str(destino))
        c['previa'] = True
        return {'ok': True, 'clipe': c}

    # ---- cortes ---------------------------------------------------------------
    def listar(self) -> list[dict]:
        with self._trava:
            return [x.como_dict() for x in self.cortes]

    def ocupado(self) -> bool:
        with self._trava:
            return any(x.estado in ('fila', 'processando') for x in self.cortes)

    def obter(self, id_: str) -> Corte | None:
        with self._trava:
            return next((x for x in self.cortes if x.id == id_), None)

    def remover(self, id_: str) -> None:
        with self._trava:
            self.cortes = [x for x in self.cortes if x.id != id_ or x.estado in ('fila', 'processando')]

    def exportar(self, trechos: list[tuple[float, float]], modo: str, volume: int) -> int:
        c = self.clipe
        if not c:
            return 0
        with self._trava:
            for ini, fim in trechos:
                self.cortes.append(Corte(c['caminho'], ini, fim, modo, volume))
            if self._trabalhador is None or not self._trabalhador.is_alive():
                self._trabalhador = threading.Thread(target=self._laco, name='cortar', daemon=True)
                self._trabalhador.start()
        return len(trechos)

    def encerrar(self) -> None:
        self._encerrando = True
        with self._trava:
            proc = self._proc
        if proc and proc.poll() is None:
            sistema.matar_arvore(proc.pid)
        if self._midia:
            self._midia.encerrar()

    def _laco(self) -> None:
        while not self._encerrando:
            with self._trava:
                x = next((i for i in self.cortes if i.estado == 'fila'), None)
                if x is None:
                    return
                x.estado = 'processando'
            try:
                self._processar(x)
            except Exception:
                log.exception('falha ao cortar %s', x.origem)
                x.estado, x.erro = 'erro', 'Algo deu errado com esse corte.'

    def _processar(self, x: Corte) -> None:
        if not self._f.ffmpeg:
            x.estado, x.erro = 'erro', 'O ffmpeg não foi encontrado na pasta bin.'
            return
        if not os.path.isfile(x.origem):
            x.estado, x.erro = 'erro', 'O clipe não está mais nesse lugar.'
            return
        ext = Path(x.origem).suffix.lower()
        if x.modo == 'preciso':
            ext_saida = '.mp4'
        else:
            ext_saida = ext if ext in ('.mp4', '.mov', '.m4v', '.mkv') else '.mkv'
        pasta = self.pasta_saida()
        pasta.mkdir(parents=True, exist_ok=True)
        nome = f'{Path(x.origem).stem} (corte {_rotulo_tempo(x.ini)}-{_rotulo_tempo(x.fim)}){ext_saida}'
        destino = _livre(pasta / nome)
        parcial = destino.with_name(destino.stem + '.parcial' + ext_saida)
        duracao = max(0.05, x.fim - x.ini)

        cmd = [self._f.ffmpeg, '-hide_banner', '-nostdin', '-y', '-loglevel', 'error',
               '-ss', f'{x.ini:.3f}', '-i', x.origem, '-t', f'{duracao:.3f}',
               '-map', '0:v:0', '-map', '0:a?']
        if x.modo == 'preciso':
            cmd += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p']
        else:
            cmd += ['-c:v', 'copy', '-avoid_negative_ts', 'make_zero']
        if x.volume != 100:
            cmd += ['-af', filtro_volume(x.volume), '-c:a', 'aac', '-b:a', '192k']
        elif x.modo == 'preciso':
            cmd += ['-c:a', 'aac', '-b:a', '192k']
        else:
            cmd += ['-c:a', 'copy']
        if ext_saida in ('.mp4', '.mov', '.m4v'):
            cmd += ['-movflags', '+faststart']
        cmd += ['-progress', 'pipe:1', '-nostats', str(parcial)]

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
            if achado:
                x.pct = min(99.0, int(achado.group(1)) / 1e6 / duracao * 100)
        rc = proc.wait()
        leitor.join(timeout=5)
        with self._trava:
            self._proc = None
        if rc == 0 and parcial.exists() and parcial.stat().st_size > 0:
            os.replace(parcial, destino)
            x.estado, x.pct, x.saida = 'pronto', 100.0, str(destino)
            log.info('corte pronto: %s', destino)
            return
        parcial.unlink(missing_ok=True)
        log.warning('ffmpeg falhou ao cortar %s: %s', x.origem, ''.join(erros).strip()[-800:])
        x.estado, x.erro = 'erro', 'O ffmpeg não conseguiu cortar esse trecho.'
