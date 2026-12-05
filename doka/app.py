"""Ponto de partida: monta o núcleo e abre a interface."""
from __future__ import annotations

import logging
import os
import sys
import threading

from .api import Api
from .cortar import Cortador
from .estourar import Estourador
from .midia import Leitor, limpar_leituras_antigas
from .nucleo import Ferramentas, Historico, Preferencias, configurar_log
from .tarefas import Fila

log = logging.getLogger('doka')


class Nucleo:
    def __init__(self) -> None:
        self.encerrando = False
        self.ferramentas = Ferramentas()
        threading.Thread(target=self.ferramentas.ler_versao, name='versao', daemon=True).start()
        self.prefs = Preferencias()
        limpar_leituras_antigas()
        self.leitor = Leitor(self.ferramentas)
        self.fila = Fila(self.ferramentas, Historico())
        self.estourador = Estourador(self.ferramentas, lambda: self.prefs.dados['pasta'])
        self.cortador = Cortador(self.ferramentas, lambda: self.prefs.dados['pasta'])

    def encerrar(self) -> None:
        self.encerrando = True
        self.fila.encerrar()
        self.estourador.encerrar()
        self.cortador.encerrar()


def _argumento(args: list[str], nome: str, padrao: int) -> int:
    if nome in args:
        try:
            return int(args[args.index(nome) + 1])
        except (IndexError, ValueError):
            pass
    return padrao


def principal(args: list[str]) -> None:
    configurar_log()
    if sys.stdout is None:  # pythonw não tem console
        sys.stdout = sys.stderr = open(os.devnull, 'w', encoding='utf-8')
    nucleo = Nucleo()
    api = Api(nucleo)
    f = nucleo.ferramentas
    log.info('início: yt-dlp=%s ffmpeg=%s node=%s deno=%s', f.ytdlp, f.ffmpeg, f.node, f.deno)
    try:
        if '--navegador' in args:
            from .servidor import rodar_no_navegador
            rodar_no_navegador(api, _argumento(args, '--porta', 0), abrir='--sem-abrir' not in args)
            return
        try:
            from .janela import abrir
        except Exception:
            log.exception('pywebview indisponível; abrindo no navegador')
            from .servidor import rodar_no_navegador
            rodar_no_navegador(api)
            return
        try:
            abrir(api, nucleo)
        except Exception:
            # Ex.: PC sem o WebView2 do Edge. A interface abre no navegador padrão.
            log.exception('janela nativa falhou; abrindo no navegador')
            from .servidor import rodar_no_navegador
            rodar_no_navegador(api)
    finally:
        nucleo.encerrar()
