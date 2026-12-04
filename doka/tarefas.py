"""Fila de downloads: monta o comando do yt-dlp, acompanha o progresso e guarda o histórico."""
from __future__ import annotations

import glob
import logging
import os
import queue
import re
import subprocess
import threading
import time
import uuid
from collections import deque
from pathlib import Path

from . import sistema
from .erros import traduzir
from .nucleo import DADOS, SEM_JANELA, Ferramentas, Historico, filtro_volume

log = logging.getLogger('doka.tarefas')

MARCA, MARCA_POS = '[DOKA]', '[DOKA-POS]'
_MODELO = MARCA + '|'.join((
    '%(progress.status)s', '%(progress.downloaded_bytes)s', '%(progress.total_bytes)s',
    '%(progress.total_bytes_estimate)s', '%(progress.speed)s', '%(progress.eta)s',
    '%(info.format_id)s', '%(info.vcodec)s', '%(info.playlist_index)s', '%(info.n_entries)s'))
_MODELO_POS = MARCA_POS + '|'.join((
    '%(progress.status)s', '%(progress.postprocessor)s', '%(info.playlist_index)s', '%(info.n_entries)s'))

_RE_DESTINO = re.compile(r'^\[(?:download|ExtractAudio|VideoRemuxer|VideoConvertor)\] .*?Destination: (.+)$')
_RE_JUNTAR = re.compile(r'^\[Merger\] Merging formats into "(.+)"$')
_RE_JA = re.compile(r'^\[download\] (.+) has already been downloaded')
_RE_INTERMEDIARIO = re.compile(r'\.f[\w-]+\.\w+$')

_POS = {
    'Merger': 'Juntando vídeo e áudio',
    'ExtractAudio': 'Convertendo o áudio',
    'EmbedThumbnail': 'Colocando a capa',
    'Metadata': 'Gravando as informações',
    'VideoRemuxer': 'Ajustando o formato',
    'VideoConvertor': 'Convertendo o vídeo',
    'EmbedSubtitle': 'Embutindo as legendas',
    'SubtitlesConvertor': 'Preparando as legendas',
    'ThumbnailsConvertor': 'Preparando a capa',
    'FixupM3u8': 'Ajustando o arquivo',
    'FixupM4a': 'Ajustando o arquivo',
    'FixupTimestamp': 'Ajustando o arquivo',
    'FixupDuplicateMoov': 'Ajustando o arquivo',
    'FixupStretched': 'Ajustando o arquivo',
}

ATIVAS = ('fila', 'baixando', 'processando')


def _num(texto: str) -> float | None:
    try:
        return float(texto)
    except (TypeError, ValueError):
        return None


def definir_etapas(p: dict) -> list[str]:
    if p.get('tipo') == 'playlist':
        return ['Início', 'Pronto']
    modo = p.get('modo', 'av')
    if modo == 'av':
        if p.get('video_id') and p.get('audio_id'):
            return ['Vídeo', 'Áudio', 'Juntar', 'Pronto']
        return ['Baixar', 'Ajustar', 'Pronto']
    if modo == 'a':
        sem_recodificar = (str(p.get('audio_qualidade')) == '0' and p.get('audio_formato') in ('m4a', 'opus')
                           and p.get('volume', 100) == 100)
        return ['Áudio', 'Extrair' if sem_recodificar else 'Converter', 'Pronto']
    return ['Vídeo', 'Ajustar', 'Pronto']


def _modelo_saida(p: dict) -> str:
    if p['tipo'] == 'playlist':
        return '%(playlist_title,playlist_id|Playlist).90B/%(playlist_index)03d - %(title).120B.%(ext)s'
    if p['modo'] == 'a':
        return '%(title).150B.%(ext)s'
    rotulo = re.sub(r'[^0-9p]', '', p.get('rotulo') or '')
    if p['modo'] == 'v':
        sufixo = f' ({rotulo}, sem som)' if rotulo else ' (sem som)'
    else:
        sufixo = f' ({rotulo})' if rotulo else ''
    return '%(title).150B' + sufixo + '.%(ext)s'


def montar_comando(f: Ferramentas, p: dict, caminhos: Path) -> list[str]:
    cmd = [f.ytdlp, *f.args_base(), '--newline', '--progress', '--progress-delta', '0.25',
           '--progress-template', 'download:' + _MODELO,
           '--progress-template', 'postprocess:' + _MODELO_POS,
           '--print-to-file', 'after_move:filepath', str(caminhos),
           '--no-mtime', '--concurrent-fragments', '4', '--paths', p['pasta']]
    cmd += ['--yes-playlist', '--ignore-errors'] if p['tipo'] == 'playlist' else ['--no-playlist']

    modo, altura = p['modo'], p.get('altura')
    ordem = [f'res:{altura}' if altura else 'res', 'fps']
    if modo in ('av', 'v'):
        recipiente = p.get('container', 'mp4')
        if recipiente == 'mp4':
            ordem += ['vcodec:h264'] + (['acodec:aac'] if modo == 'av' else [])
        if modo == 'av':
            ids, reserva = [x for x in (p.get('video_id'), p.get('audio_id')) if x], 'bv*+ba/b'
        else:
            ids, reserva = [x for x in (p.get('video_id'),) if x], 'bv/bv*'
        formato = '+'.join(ids) + '/' + reserva if ids else reserva
        cmd += ['-f', formato, '-S', ','.join(ordem),
                '--merge-output-format', recipiente, '--remux-video', recipiente]
        if p.get('legendas'):
            cmd += ['--write-subs', '--write-auto-subs', '--sub-langs', 'pt.*', '--embed-subs']
    else:
        af, q = p.get('audio_formato', 'mp3'), str(p.get('audio_qualidade', '0'))
        formato = f"{p['audio_id']}/ba/b" if p.get('audio_id') else 'ba/b'
        volume = p.get('volume', 100)
        qualidade = f'{q}K' if q != '0' and af in ('mp3', 'm4a', 'opus') else '0'
        if volume != 100 and af in ('m4a', 'opus') and q == '0':
            # Sem isso o yt-dlp copiaria o áudio (sem recodificar) e o ffmpeg recusaria o filtro de volume.
            qualidade = '320K'
        cmd += ['-f', formato, '-x', '--audio-format', af, '--audio-quality', qualidade]
        if volume != 100:
            # ffmpeg: volume=1.5 = +50%. O filtro exige recodificar o áudio.
            cmd += ['--postprocessor-args', f'ExtractAudio+ffmpeg_o:-af {filtro_volume(volume)}']

    if p.get('capa', True):
        cmd.append('--embed-metadata')
        if not (modo == 'a' and p.get('audio_formato') == 'wav'):
            cmd.append('--embed-thumbnail')
    cmd += ['-o', _modelo_saida(p)]
    if p.get('info_json') and os.path.isfile(p['info_json']):
        cmd += ['--load-info-json', p['info_json']]
    else:
        cmd += ['--', p['url']]
    return cmd


class Tarefa:
    def __init__(self, pedido: dict) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.pedido = pedido
        self.tipo = pedido.get('tipo', 'video')
        self.modo = pedido.get('modo', 'av')
        self.titulo = pedido.get('titulo') or pedido.get('url', '')
        self.miniatura = pedido.get('miniatura')
        self.resumo = pedido.get('resumo') or ''
        self.criada = time.time()
        self.reiniciar()

    def reiniciar(self) -> None:
        self.estado = 'fila'
        self.etapas = definir_etapas(self.pedido)
        self.etapa = 0
        self.fracao = 0.0
        self.pct = 0.0
        self.velocidade: float | None = None
        self.eta: float | None = None
        self.mensagem = 'Na fila'
        self.arquivo: str | None = None
        self.tamanho: int | None = None
        self.erro: str | None = None
        self.aviso: str | None = None
        self.item: list[int] | None = None
        self.fim: float | None = None
        self.proc: subprocess.Popen | None = None
        self.cancelada = False
        self.partes: dict[str, list[float]] = {}
        if len(self.etapas) == 4:  # vídeo + áudio: já conta o áudio que ainda vai vir
            self.partes = {'v': [0.0, float(self.pedido.get('tam_video') or 0)],
                           'a': [0.0, float(self.pedido.get('tam_audio') or 0)]}
        self.destinos: list[str] = []
        self.erros: list[str] = []
        self.registro: deque[str] = deque(maxlen=80)
        self.ja_existia: str | None = None

    @classmethod
    def do_historico(cls, h: dict) -> 'Tarefa':
        t = cls(h.get('pedido') or {'url': h.get('titulo', '')})
        t.id = h.get('id') or t.id
        t.criada = h.get('criada') or t.criada
        t.estado = h.get('estado', 'pronto')
        t.arquivo, t.tamanho = h.get('arquivo'), h.get('tamanho')
        t.erro, t.aviso, t.fim = h.get('erro'), h.get('aviso'), h.get('fim')
        t.mensagem = ''
        if t.estado == 'pronto':
            t.etapa, t.fracao, t.pct = len(t.etapas) - 1, 1.0, 1.0
        return t

    def para_historico(self) -> dict:
        return {'id': self.id, 'pedido': self.pedido, 'estado': self.estado, 'arquivo': self.arquivo,
                'tamanho': self.tamanho, 'erro': self.erro, 'aviso': self.aviso, 'fim': self.fim,
                'criada': self.criada}

    def como_dict(self) -> dict:
        existe = None
        if self.estado == 'pronto' and self.arquivo:
            existe = os.path.exists(self.arquivo)
        return {
            'id': self.id, 'titulo': self.titulo, 'miniatura': self.miniatura, 'modo': self.modo,
            'tipo': self.tipo, 'resumo': self.resumo, 'estado': self.estado, 'etapas': self.etapas,
            'etapa': self.etapa, 'fracao': self.fracao, 'pct': self.pct, 'velocidade': self.velocidade,
            'eta': self.eta, 'mensagem': self.mensagem, 'arquivo': self.arquivo, 'existe': existe,
            'tamanho': self.tamanho, 'erro': self.erro, 'aviso': self.aviso, 'item': self.item,
            'fim': self.fim,
        }


class Fila:
    SIMULTANEOS = 2

    def __init__(self, ferramentas: Ferramentas, historico: Historico) -> None:
        self._f = ferramentas
        self._hist = historico
        self._tarefas: dict[str, Tarefa] = {}
        self._trava = threading.RLock()
        self._pendentes: queue.Queue[Tarefa | None] = queue.Queue()
        self._tmp = DADOS / 'tmp'
        self._tmp.mkdir(parents=True, exist_ok=True)
        self.ao_concluir = None
        for h in reversed(historico.itens):
            try:
                t = Tarefa.do_historico(h)
                self._tarefas[t.id] = t
            except Exception:
                log.exception('item de histórico inválido')
        for n in range(self.SIMULTANEOS):
            threading.Thread(target=self._trabalhador, name=f'download-{n}', daemon=True).start()

    # ---- consulta -------------------------------------------------------------
    def listar(self) -> list[dict]:
        with self._trava:
            tarefas = list(self._tarefas.values())
        return [t.como_dict() for t in reversed(tarefas)]

    def obter(self, id_: str) -> Tarefa | None:
        return self._tarefas.get(id_)

    def ativas(self) -> int:
        return sum(1 for t in list(self._tarefas.values()) if t.estado in ATIVAS)

    def progresso_geral(self) -> tuple[int, float]:
        ativas = [t for t in list(self._tarefas.values()) if t.estado in ATIVAS]
        if not ativas:
            return sistema.BarraDeTarefas.NADA, 0.0
        if all(t.estado == 'processando' for t in ativas):
            return sistema.BarraDeTarefas.INDETERMINADO, 0.0
        return sistema.BarraDeTarefas.NORMAL, round(sum(t.pct for t in ativas) / len(ativas), 3)

    # ---- ações ----------------------------------------------------------------
    def adicionar(self, pedido: dict) -> Tarefa:
        t = Tarefa(pedido)
        with self._trava:
            self._tarefas[t.id] = t
        self._pendentes.put(t)
        return t

    def cancelar(self, id_: str) -> bool:
        t = self._tarefas.get(id_)
        if not t or t.estado not in ATIVAS:
            return False
        t.cancelada = True
        if t.estado == 'fila':
            t.estado, t.mensagem = 'cancelado', 'Cancelado'
        elif t.proc and t.proc.poll() is None:
            sistema.matar_arvore(t.proc.pid)
        return True

    def repetir(self, id_: str) -> bool:
        t = self._tarefas.get(id_)
        if not t or t.estado not in ('erro', 'cancelado') or not t.pedido.get('url'):
            return False
        t.pedido.pop('info_json', None)  # tenta do zero, com links novos
        t.reiniciar()
        with self._trava:  # volta para o topo da lista
            self._tarefas.pop(t.id, None)
            self._tarefas[t.id] = t
        self._pendentes.put(t)
        self._gravar_historico()
        return True

    def remover(self, id_: str) -> None:
        t = self._tarefas.get(id_)
        if not t:
            return
        if t.estado in ATIVAS:
            self.cancelar(id_)
        with self._trava:
            self._tarefas.pop(id_, None)
        self._gravar_historico()

    def limpar(self) -> None:
        with self._trava:
            for id_ in [i for i, t in self._tarefas.items() if t.estado not in ATIVAS]:
                self._tarefas.pop(id_, None)
        self._gravar_historico()

    def encerrar(self) -> None:
        for t in list(self._tarefas.values()):
            if t.estado in ATIVAS:
                self.cancelar(t.id)
        for _ in range(self.SIMULTANEOS):
            self._pendentes.put(None)

    # ---- execução -------------------------------------------------------------
    def _trabalhador(self) -> None:
        while True:
            t = self._pendentes.get()
            if t is None:
                return
            with self._trava:  # a mesma tarefa pode estar duas vezes na fila (cancelada e repetida)
                if t.cancelada or t.estado != 'fila':
                    continue
                t.estado = 'baixando'
            try:
                self._rodar(t)
            except Exception:
                log.exception('falha inesperada no download %s', t.id)
                t.estado, t.erro = 'erro', 'Algo deu errado. Tente de novo.'
            t.fim = time.time()
            t.velocidade = t.eta = None
            t.proc = None
            self._gravar_historico()
            if self.ao_concluir:
                try:
                    self.ao_concluir(t)
                except Exception:
                    log.exception('callback de conclusão falhou')

    def _rodar(self, t: Tarefa) -> None:
        caminhos = self._tmp / f'{t.id}.txt'
        caminhos.unlink(missing_ok=True)
        pasta = Path(t.pedido['pasta'])
        try:
            pasta.mkdir(parents=True, exist_ok=True)
        except OSError:
            t.estado, t.erro = 'erro', 'Não consegui criar a pasta de destino.'
            return
        comando = montar_comando(self._f, t.pedido, caminhos)
        log.info('download %s: %s', t.id, subprocess.list2cmdline(comando))
        t.estado, t.mensagem = 'baixando', 'Preparando'
        try:
            t.proc = subprocess.Popen(comando, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, creationflags=SEM_JANELA, cwd=str(pasta))
        except OSError as e:
            t.estado, t.erro = 'erro', f'Não consegui iniciar o yt-dlp ({e.strerror or e}).'
            return
        if t.cancelada:
            sistema.matar_arvore(t.proc.pid)
        assert t.proc.stdout is not None
        for bruta in t.proc.stdout:
            linha = bruta.decode('utf-8', 'replace').rstrip()
            if linha:
                self._linha(t, linha)
        rc = t.proc.wait()
        finais: list[str] = []
        try:
            finais = [l.strip() for l in caminhos.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip()]
        except FileNotFoundError:
            pass
        caminhos.unlink(missing_ok=True)
        self._finalizar(t, rc, finais)

    def _finalizar(self, t: Tarefa, rc: int, finais: list[str]) -> None:
        if t.cancelada:
            t.estado, t.mensagem = 'cancelado', 'Cancelado'
            # Numa playlist, os vídeos que já terminaram ficam; só some o que estava pela metade.
            self._limpar_parciais(t, tudo=t.tipo != 'playlist')
            return
        existentes = [c for c in finais if os.path.isfile(c)]
        if existentes:
            if t.tipo == 'playlist':
                t.arquivo = os.path.dirname(existentes[0])
                t.tamanho = sum(os.path.getsize(c) for c in existentes)
                total = int(t.pedido.get('quantidade') or 0)
                faltaram = max(0, total - len(existentes))
                t.mensagem = f'{len(existentes)} arquivos'
                if rc != 0 and faltaram:
                    t.aviso = f'{faltaram} de {total} vídeos não puderam ser baixados.'
            else:
                t.arquivo = existentes[-1]
                t.tamanho = os.path.getsize(t.arquivo)
                if rc != 0 and t.erros:
                    t.aviso = 'Baixou, mas algo falhou no final: ' + traduzir('\n'.join(t.erros)).rstrip('.') + '.'
            t.estado = 'pronto'
        elif rc == 0 and t.ja_existia and os.path.isfile(t.ja_existia):
            t.arquivo, t.tamanho = t.ja_existia, os.path.getsize(t.ja_existia)
            t.estado, t.aviso = 'pronto', 'Esse arquivo já estava na pasta.'
        else:
            t.estado = 'erro'
            t.erro = traduzir('\n'.join(t.erros) or '\n'.join(t.registro))
            log.info('download %s falhou (rc=%s): %s', t.id, rc, '\n'.join(list(t.registro)[-12:]))
            self._limpar_parciais(t, tudo=False)
            return
        t.etapa, t.fracao, t.pct = len(t.etapas) - 1, 1.0, 1.0
        t.mensagem = ''

    def _limpar_parciais(self, t: Tarefa, tudo: bool) -> None:
        for destino in t.destinos:
            alvos = [destino + '.part', destino + '.ytdl', *glob.glob(glob.escape(destino) + '.part-Frag*')]
            if tudo or _RE_INTERMEDIARIO.search(destino):
                alvos.append(destino)
            for alvo in alvos:
                try:
                    if os.path.isfile(alvo):
                        os.remove(alvo)
                except OSError:
                    log.info('não consegui apagar %s', alvo)

    def _gravar_historico(self) -> None:
        with self._trava:
            terminadas = [t.para_historico() for t in reversed(list(self._tarefas.values()))
                          if t.estado in ('pronto', 'erro')]
        self._hist.gravar(terminadas)

    # ---- leitura da saída do yt-dlp --------------------------------------------
    def _linha(self, t: Tarefa, linha: str) -> None:
        if linha.startswith(MARCA_POS):
            self._pos(t, linha[len(MARCA_POS):].split('|'))
            return
        if linha.startswith(MARCA):
            self._progresso(t, linha[len(MARCA):].split('|'))
            return
        t.registro.append(linha)
        if linha.startswith('ERROR:'):
            t.erros.append(linha)
            return
        m = _RE_DESTINO.match(linha) or _RE_JUNTAR.match(linha)
        if m:
            t.destinos.append(m.group(1))
            return
        m = _RE_JA.match(linha)
        if m:
            t.ja_existia = m.group(1)

    def _progresso(self, t: Tarefa, c: list[str]) -> None:
        if len(c) < 10:
            return
        status = c[0]
        baixado, total, estimado, velocidade, eta = (_num(x) for x in c[1:6])
        total = total or estimado
        eh_video = c[7] not in ('none', 'NA', '')
        t.estado = 'baixando'
        t.velocidade = velocidade
        if t.tipo == 'playlist':
            self._progresso_lista(t, status, baixado, total, eh_video, _num(c[8]), _num(c[9]))
            return
        dois = len(t.etapas) == 4
        chave = ('v' if eh_video else 'a') if dois else c[6]
        parte = t.partes.setdefault(chave, [0.0, 0.0])
        if total:
            parte[1] = total
        if baixado is not None:
            parte[0] = baixado
        if status == 'finished':
            parte[1] = parte[1] or parte[0]
            parte[0] = parte[1]
        t.etapa = (0 if eh_video else 1) if dois else 0
        if dois:
            t.mensagem = 'Baixando o vídeo' if eh_video else 'Baixando o áudio'
        else:
            t.mensagem = {'a': 'Baixando o áudio', 'v': 'Baixando o vídeo'}.get(t.modo, 'Baixando')
        t.fracao = min(parte[0] / parte[1], 1.0) if parte[1] else 0.0
        feito = sum(min(p[0], p[1] or p[0]) for p in t.partes.values())
        todo = sum(p[1] or p[0] for p in t.partes.values())
        t.pct = 0.98 * feito / todo if todo else 0.0
        restante = sum(max(p[1] - p[0], 0.0) for p in t.partes.values())
        t.eta = restante / velocidade if velocidade and restante else eta

    def _progresso_lista(self, t, status, baixado, total, eh_video, indice, quantos) -> None:
        i = int(indice) if indice else (t.item[0] if t.item else 1)
        n = int(quantos) if quantos else int(t.pedido.get('quantidade') or 1)
        t.item = [i, n]
        fracao = 1.0 if status == 'finished' else (min(baixado / total, 1.0) if baixado and total else 0.0)
        if t.modo == 'av':
            fracao = 0.9 * fracao if eh_video else 0.9 + 0.1 * fracao
        geral = min(((i - 1) + fracao) / max(n, 1), 1.0)
        t.etapa, t.fracao, t.pct = 0, geral, geral
        t.mensagem = f'Vídeo {i} de {n}'
        t.eta = None

    def _pos(self, t: Tarefa, c: list[str]) -> None:
        if len(c) < 2 or c[0] != 'started':
            return
        nome = re.sub(r'PP$', '', re.sub(r'^FFmpeg', '', c[1]))
        mensagem = _POS.get(nome)
        if not mensagem:
            return
        if t.tipo == 'playlist':
            if t.item:
                t.mensagem = f'Vídeo {t.item[0]} de {t.item[1]} · {mensagem.lower()}'
            return
        t.estado = 'processando'
        t.etapa, t.fracao = len(t.etapas) - 2, 0.0
        t.pct = max(t.pct, 0.98)
        t.mensagem = mensagem
        t.velocidade = t.eta = None
