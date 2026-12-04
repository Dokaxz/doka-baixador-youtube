"""Tradução das mensagens de erro do yt-dlp para algo que se entenda."""
from __future__ import annotations

import re

_REGRAS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("confirm you’re not a bot", "confirm you're not a bot", 'not a bot'),
     'O YouTube pediu uma verificação anti-robô. Espere uns minutos e tente de novo.'),
    (('confirm your age', 'age-restricted', 'inappropriate for some users', 'age restricted'),
     'Este vídeo tem restrição de idade e só abre com login no YouTube.'),
    (('private video', 'video is private'), 'Este vídeo é privado.'),
    (('members-only', 'join this channel', 'available to this channel'),
     'Este vídeo é exclusivo para membros do canal.'),
    (('premieres in', 'live event will begin', 'this live event', 'scheduled'),
     'Este vídeo ainda não foi ao ar.'),
    (('not available in your country', 'geo restrict', 'blocked it in your country', 'from your location'),
     'Este vídeo não está disponível na sua região.'),
    (('video unavailable', 'this video is unavailable', 'has been removed', 'no longer available',
      'account associated with this video', 'does not exist'),
     'Vídeo indisponível ou removido.'),
    (('drm protected', 'drm-protected', 'is drm'), 'Este conteúdo tem proteção (DRM) e não pode ser baixado.'),
    (('http error 403', '403: forbidden'),
     'O YouTube recusou o download (erro 403). Atualizar o yt-dlp costuma resolver.'),
    (('http error 429', 'too many requests'),
     'Muitos pedidos em sequência. O YouTube pediu uma pausa; tente daqui a pouco.'),
    (('unsupported url', 'is not a valid url', "isn't a valid url", 'no video formats found',
      'not a valid url'),
     'Esse link não é de um vídeo que eu consiga baixar.'),
    (('getaddrinfo', 'failed to resolve', 'name or service not known', 'unable to connect',
      'timed out', 'connection reset', 'network is unreachable', 'urlopen error', 'connection aborted'),
     'Sem conexão com a internet, ou o site não respondeu.'),
    (('no space left', 'errno 28', 'disk full', 'not enough space'), 'Acabou o espaço no disco.'),
    (('permission denied', 'errno 13', 'access is denied'),
     'Sem permissão para gravar na pasta escolhida.'),
    (('requested format is not available', 'requested format not available'),
     'Esse formato não está disponível para este vídeo.'),
    (('ffmpeg not found', 'ffprobe not found', 'ffmpeg is not installed', 'ffprobe and ffmpeg not found'),
     'O ffmpeg não foi encontrado; ele é necessário para juntar vídeo e áudio.'),
    (('challenge solving failed', 'signature solving failed', 'n challenge', 'js runtime',
      'javascript runtime', 'nsig extraction failed'),
     'Não consegui decifrar a proteção do YouTube. Atualize o yt-dlp e tente de novo.'),
)


def traduzir(texto: str) -> str:
    linhas = [linha.strip() for linha in (texto or '').splitlines() if linha.strip()]
    erros = [linha for linha in linhas if linha.startswith('ERROR:')] or linhas[-3:]
    minusculo = '\n'.join(erros).lower()
    for chaves, mensagem in _REGRAS:
        if any(chave in minusculo for chave in chaves):
            return mensagem
    if erros:
        mensagem = re.sub(r'^ERROR:\s*', '', erros[-1])
        mensagem = re.sub(r'^\[[^\]]+\]\s*[\w-]+:\s*', '', mensagem)
        return mensagem[:220] or 'Algo deu errado. Tente de novo.'
    return 'Algo deu errado. Tente de novo.'
