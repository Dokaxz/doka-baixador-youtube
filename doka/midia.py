"""Leitura de vídeos e playlists com o yt-dlp e resumo dos formatos disponíveis."""
from __future__ import annotations

import hashlib
import json
import logging
import re
import subprocess
import threading
import time
from urllib.parse import parse_qs, urlparse

from . import sistema
from .erros import traduzir
from .nucleo import DADOS, SEM_JANELA, Ferramentas

log = logging.getLogger('doka.midia')

PASTA_INFO = DADOS / 'tmp'


class ErroLeitura(Exception):
    pass


class LeituraSubstituida(Exception):
    """Outra leitura começou antes desta terminar."""


_VCODEC = (('avc', 'H.264'), ('h264', 'H.264'), ('vp09', 'VP9'), ('vp9', 'VP9'), ('av01', 'AV1'),
           ('hev', 'H.265'), ('hvc', 'H.265'), ('h265', 'H.265'), ('vp8', 'VP8'))
_ACODEC = (('mp4a', 'AAC'), ('aac', 'AAC'), ('opus', 'Opus'), ('vorbis', 'Vorbis'), ('ec-3', 'E-AC-3'),
           ('eac3', 'E-AC-3'), ('ac-3', 'AC-3'), ('ac3', 'AC-3'), ('mp3', 'MP3'), ('flac', 'FLAC'))

# Preferência de codec por recipiente: MP4 prioriza compatibilidade, MKV prioriza qualidade.
_RANK = {
    'mp4': {'H.264': 4, 'H.265': 3, 'VP9': 2, 'AV1': 1},
    'mkv': {'AV1': 4, 'VP9': 3, 'H.265': 2, 'H.264': 1},
}

IDIOMAS = {
    'pt': 'Português', 'pt-BR': 'Português (Brasil)', 'pt-PT': 'Português (Portugal)',
    'en': 'Inglês', 'en-US': 'Inglês (EUA)', 'en-GB': 'Inglês (Reino Unido)',
    'es': 'Espanhol', 'es-419': 'Espanhol (América Latina)', 'es-US': 'Espanhol (EUA)', 'es-ES': 'Espanhol (Espanha)',
    'fr': 'Francês', 'de': 'Alemão', 'it': 'Italiano', 'ja': 'Japonês', 'ko': 'Coreano',
    'zh': 'Chinês', 'zh-Hans': 'Chinês (simplificado)', 'zh-Hant': 'Chinês (tradicional)',
    'ru': 'Russo', 'uk': 'Ucraniano', 'pl': 'Polonês', 'tr': 'Turco', 'ar': 'Árabe', 'he': 'Hebraico',
    'hi': 'Hindi', 'bn': 'Bengali', 'pa': 'Punjabi', 'mr': 'Marati', 'ta': 'Tâmil', 'te': 'Telugo',
    'ml': 'Malaiala', 'ur': 'Urdu', 'fa': 'Persa', 'id': 'Indonésio', 'ms': 'Malaio', 'th': 'Tailandês',
    'vi': 'Vietnamita', 'fil': 'Filipino', 'nl': 'Holandês', 'sv': 'Sueco', 'no': 'Norueguês',
    'da': 'Dinamarquês', 'fi': 'Finlandês', 'cs': 'Tcheco', 'el': 'Grego', 'ro': 'Romeno', 'hu': 'Húngaro',
}


def _familia(codec: str | None, tabela) -> str:
    c = (codec or '').lower()
    for prefixo, nome in tabela:
        if c.startswith(prefixo):
            return nome
    return c.split('.')[0].upper() if c and c != 'none' else '?'


def nome_idioma(codigo: str, nota: str = '') -> str:
    if not codigo:
        return 'Padrão'
    if codigo in IDIOMAS:
        return IDIOMAS[codigo]
    base = codigo.split('-')[0]
    if base in IDIOMAS:
        return IDIOMAS[base]
    if nota:
        return re.sub(r'\s*original.*$', '', nota.split(',')[0]).strip() or codigo
    return codigo


def normalizar_url(texto: str) -> str:
    t = (texto or '').strip().strip('<>"\'')
    if re.fullmatch(r'[\w-]{11}', t):
        return f'https://www.youtube.com/watch?v={t}'
    if t and not re.match(r'^[a-z][a-z0-9+.-]*://', t, re.I):
        primeiro = t.split('/')[0]
        if '.' in primeiro and ' ' not in primeiro:
            t = 'https://' + t
    return t


def parece_link(texto: str) -> bool:
    t = (texto or '').strip()
    if not t or len(t) > 2000 or '\n' in t:
        return False
    return bool(re.match(r'^(https?://)?([\w-]+\.)+[a-z]{2,}(/|$)', t, re.I))


def id_da_lista(url: str) -> str | None:
    try:
        lista = (parse_qs(urlparse(url).query).get('list') or [None])[0]
    except ValueError:
        return None
    # Mixes (RD) são infinitos; LL e WL dependem de login.
    if lista and re.fullmatch(r'[\w-]{10,64}', lista) and not lista.startswith(('RD', 'LL', 'WL')):
        return lista
    return None


def _tamanho(f: dict, duracao: float) -> int | None:
    t = f.get('filesize') or f.get('filesize_approx')
    if not t and f.get('tbr') and duracao:
        t = f['tbr'] * 1000 / 8 * duracao
    return int(t) if t else None


def _https(f: dict) -> bool:
    return (f.get('protocol') or '').lower() in ('https', 'http')


def _capas(d: dict) -> list[str]:
    capas = []
    if d.get('thumbnail'):
        capas.append(d['thumbnail'])
    if (d.get('extractor_key') or '').lower().startswith('youtube') and d.get('id'):
        capas.append(f"https://i.ytimg.com/vi/{d['id']}/hqdefault.jpg")
    for th in reversed(d.get('thumbnails') or []):
        url = th.get('url')
        if url and url not in capas and len(capas) < 4:
            capas.append(url)
    return capas


def resumir(d: dict, url: str) -> dict:
    if d.get('_type') in ('playlist', 'multi_video'):
        return _resumir_lista(d, url)
    status = d.get('live_status')
    if d.get('is_live') or status == 'is_live':
        raise ErroLeitura('Transmissões ao vivo não podem ser baixadas enquanto acontecem. Espere terminar.')
    if status == 'is_upcoming':
        raise ErroLeitura('Este vídeo ainda não foi ao ar.')

    duracao = d.get('duration') or 0
    videos: list[dict] = []
    audios: list[dict] = []
    for f in d.get('formats') or []:
        fid = str(f.get('format_id') or '')
        nota = f.get('format_note') or ''
        if not fid or 'drc' in fid.lower() or f.get('has_drm'):
            continue
        if f.get('ext') == 'mhtml' or 'storyboard' in nota:
            continue
        vc, ac = f.get('vcodec'), f.get('acodec')
        altura, largura = f.get('height'), f.get('width')
        tem_v = vc not in (None, 'none') or (vc is None and bool(altura))
        tem_a = ac not in (None, 'none')
        if tem_v and altura:
            videos.append({
                'id': fid, 'altura': altura, 'p': min(altura, largura) if largura else altura,
                'fps': round(f.get('fps') or 0), 'codec': _familia(vc, _VCODEC) if vc else '',
                'https': _https(f), 'tbr': f.get('tbr') or 0, 'tamanho': _tamanho(f, duracao),
                'com_audio': tem_a, 'hdr': (f.get('dynamic_range') or 'SDR') != 'SDR',
            })
        elif tem_a and not tem_v:
            pref = f.get('language_preference')
            audios.append({
                'id': fid, 'codec': _familia(ac, _ACODEC), 'abr': round(f.get('abr') or f.get('tbr') or 0),
                'canais': f.get('audio_channels') or 2, 'idioma': f.get('language') or '',
                'pref': pref if pref is not None else -1, 'nota': nota, 'https': _https(f),
                'tamanho': _tamanho(f, duracao),
            })

    grupos: dict[int, list[dict]] = {}
    for v in videos:
        grupos.setdefault(v['p'], []).append(v)
    resolucoes = []
    for p in sorted(grupos, reverse=True):
        candidatos = [c for c in grupos[p] if not c['hdr']] or grupos[p]
        so_video = [c for c in candidatos if not c['com_audio']] or candidatos
        item = {'p': p}
        for recipiente, rank in _RANK.items():
            m = max(so_video, key=lambda c: (c['https'], rank.get(c['codec'], 0), c['fps'], c['tbr']))
            item[recipiente] = {k: m[k] for k in ('id', 'codec', 'fps', 'tamanho', 'altura', 'com_audio')}
        resolucoes.append(item)

    por_idioma: dict[str, list[dict]] = {}
    for a in audios:
        por_idioma.setdefault(a['idioma'], []).append(a)
    idiomas, faixas = [], []
    for codigo, itens in por_idioma.items():
        notas = ' '.join(i['nota'].lower() for i in itens)
        idiomas.append({
            'codigo': codigo, 'nome': nome_idioma(codigo, itens[0]['nota']),
            'original': max(i['pref'] for i in itens) >= 10 or 'original' in notas,
        })
        vistas = set()
        for a in sorted(itens, key=lambda a: (a['https'], a['abr']), reverse=True):
            chave = (a['codec'], a['canais'], round(a['abr'] / 24))
            if chave in vistas:
                continue
            vistas.add(chave)
            faixas.append({k: a[k] for k in ('id', 'codec', 'abr', 'canais', 'idioma', 'tamanho')})
    idiomas.sort(key=lambda i: (not i['original'], not i['codigo'].startswith('pt'), i['nome']))

    return {
        'tipo': 'video',
        'id': d.get('id'),
        'url': d.get('webpage_url') or url,
        'titulo': d.get('title') or 'Sem título',
        'canal': d.get('channel') or d.get('uploader') or '',
        'duracao': duracao,
        'visualizacoes': d.get('view_count'),
        'data': d.get('upload_date'),
        'capas': _capas(d),
        'resolucoes': resolucoes,
        'audios': faixas,
        'idiomas': idiomas,
        'lista': id_da_lista(url),
    }


def _capa_entrada(e: dict) -> str | None:
    miniaturas = [t for t in (e.get('thumbnails') or []) if t.get('url')]
    if miniaturas:
        com_largura = [t for t in miniaturas if t.get('width')]
        if com_largura:
            return min(com_largura, key=lambda t: abs(t['width'] - 360))['url']
        return miniaturas[-1]['url']
    if e.get('id') and 'youtube' in (e.get('ie_key') or e.get('url') or '').lower():
        return f"https://i.ytimg.com/vi/{e['id']}/mqdefault.jpg"
    return None


def _resumir_lista(d: dict, url: str) -> dict:
    entradas = [e for e in (d.get('entries') or []) if e]
    itens, total = [], 0
    for e in entradas:
        if e.get('duration'):
            total += e['duration']
        if len(itens) < 100:
            itens.append({'titulo': e.get('title') or 'Sem título', 'duracao': e.get('duration'),
                          'capa': _capa_entrada(e)})
    return {
        'tipo': 'playlist',
        'id': d.get('id'),
        'url': d.get('webpage_url') or url,
        'titulo': d.get('title') or 'Playlist',
        'canal': d.get('channel') or d.get('uploader') or '',
        'quantidade': len(entradas) or d.get('playlist_count') or 0,
        'duracao': total,
        'itens': itens,
        'capas': [i['capa'] for i in itens[:3] if i['capa']],
    }


class Leitor:
    """Executa `yt-dlp -J`; uma leitura nova cancela a anterior."""

    def __init__(self, ferramentas: Ferramentas) -> None:
        self._f = ferramentas
        self._trava = threading.Lock()
        self._atual: subprocess.Popen | None = None

    def ler(self, url: str) -> dict:
        if not self._f.ytdlp:
            raise ErroLeitura('O yt-dlp não foi encontrado na pasta bin.')
        comando = [self._f.ytdlp, '-J', '--flat-playlist', '--no-playlist', '--no-warnings',
                   *self._f.args_base(), '--', url]
        with self._trava:
            anterior = self._atual
            processo = subprocess.Popen(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                        stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
            self._atual = processo
        if anterior and anterior.poll() is None:
            sistema.matar_arvore(anterior.pid)
        try:
            saida, erro = processo.communicate(timeout=150)
        except subprocess.TimeoutExpired:
            sistema.matar_arvore(processo.pid)
            processo.communicate()
            raise ErroLeitura('O site demorou demais para responder. Tente de novo.') from None
        if self._atual is not processo:
            raise LeituraSubstituida()
        if processo.returncode != 0 or not saida.strip():
            texto = erro.decode('utf-8', 'replace')
            log.info('leitura falhou (%s): %s', processo.returncode, texto[-600:])
            raise ErroLeitura(traduzir(texto))
        try:
            dados = json.loads(saida.decode('utf-8', 'replace'))
        except json.JSONDecodeError:
            raise ErroLeitura('O yt-dlp devolveu uma resposta que não entendi.') from None
        resumo = resumir(dados, url)
        if resumo['tipo'] == 'video':
            # Guarda a leitura: o download reaproveita e começa sem extrair tudo de novo.
            chave = 'info-' + hashlib.sha1(url.encode('utf-8')).hexdigest()[:16]
            try:
                PASTA_INFO.mkdir(parents=True, exist_ok=True)
                (PASTA_INFO / f'{chave}.json').write_bytes(saida)
                resumo['chave_info'] = chave
            except OSError:
                log.exception('não consegui guardar a leitura')
        return resumo


def caminho_info(chave, validade: float = 1500) -> str | None:
    """Arquivo da leitura guardada, se ainda estiver fresco (os links do YouTube expiram)."""
    if not isinstance(chave, str) or not re.fullmatch(r'info-[0-9a-f]{16}', chave):
        return None
    arquivo = PASTA_INFO / f'{chave}.json'
    try:
        if time.time() - arquivo.stat().st_mtime < validade:
            return str(arquivo)
    except OSError:
        pass
    return None


def limpar_leituras_antigas() -> None:
    try:
        for arquivo in PASTA_INFO.glob('info-*.json'):
            if time.time() - arquivo.stat().st_mtime > 6 * 3600:
                arquivo.unlink(missing_ok=True)
    except OSError:
        pass
