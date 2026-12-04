"""Janela nativa (WebView2) via pywebview, com ajustes do Windows."""
from __future__ import annotations

import ctypes
import logging
import os
import threading
import time
from ctypes import wintypes

import webview

from . import sistema
from .nucleo import BASE, DADOS, WEB

log = logging.getLogger('doka.janela')


def _hwnd(janela) -> int | None:
    try:
        if janela.native is not None:
            return int(janela.native.Handle.ToInt64())
    except Exception:
        log.exception('HWND indisponível pelo pywebview')
    # Reserva: a janela visível deste processo.
    user32 = ctypes.windll.user32
    achados: list[int] = []
    pid = os.getpid()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visitar(hwnd, _):
        dono = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(dono))
        if dono.value == pid and user32.IsWindowVisible(hwnd):
            achados.append(hwnd)
            return False
        return True

    user32.EnumWindows(visitar, 0)
    return achados[0] if achados else None


def _tamanho_inicial() -> tuple[int, int]:
    """1240x840, ou menos se a tela for pequena (notebook 1366x768, por exemplo)."""
    try:
        area = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(area), 0)  # SPI_GETWORKAREA
        escala = ctypes.windll.user32.GetDpiForSystem() / 96
        largura = (area.right - area.left) / escala
        altura = (area.bottom - area.top) / escala
        return int(min(1240, largura * 0.94)), int(min(840, altura * 0.94))
    except Exception:
        return 1240, 820


def _acompanhar_barra(nucleo, barra: sistema.BarraDeTarefas) -> None:
    ultimo = None
    while not nucleo.encerrando:
        atual = nucleo.fila.progresso_geral()
        if atual != ultimo:
            barra.definir(*atual)
            ultimo = atual
        time.sleep(0.5)


def abrir(api, nucleo) -> None:
    sistema.definir_app_id('Doka.Baixador')
    largura, altura = _tamanho_inicial()
    janela = webview.create_window(
        'Doka Links YouTube', url=str(WEB / 'index.html'), js_api=api,
        width=largura, height=altura, min_size=(min(940, largura), min(600, altura)),
        background_color='#000000', text_select=False,
    )
    api._janela = janela
    estado: dict = {'hwnd': None}

    def ao_mostrar() -> None:
        hwnd = _hwnd(janela)
        estado['hwnd'] = hwnd
        if not hwnd:
            return
        sistema.titulo_escuro(hwnd)
        barra = sistema.BarraDeTarefas(hwnd)
        threading.Thread(target=_acompanhar_barra, args=(nucleo, barra), name='progresso', daemon=True).start()

    def ao_concluir(tarefa) -> None:
        if estado['hwnd'] and tarefa.estado in ('pronto', 'erro'):
            sistema.piscar(estado['hwnd'])

    def ao_fechar():
        ativas = nucleo.fila.ativas()
        if not ativas:
            return True
        if ativas == 1:
            texto = 'Um download ainda está em andamento. Se fechar agora, ele será cancelado.'
        else:
            texto = f'{ativas} downloads ainda estão em andamento. Se fechar agora, eles serão cancelados.'
        if not sistema.confirmar(estado['hwnd'], texto + '\n\nFechar mesmo assim?'):
            return False
        return True

    def ao_soltar(evento) -> None:
        """Arquivos ou pastas arrastados para a janela vão para a aba Músicas."""
        arquivos = (evento.get('dataTransfer') or {}).get('files') or []
        caminhos = [f['pywebviewFullPath'] for f in arquivos if isinstance(f, dict) and f.get('pywebviewFullPath')]
        if caminhos:
            n = nucleo.estourador.adicionar(caminhos)
            try:
                janela.evaluate_js(f'window.musicasSoltas && window.musicasSoltas({int(n)})')
            except Exception:
                log.exception('não consegui avisar a interface do arraste')

    def ao_carregar() -> None:
        try:
            from webview.dom import DOMEventHandler
            doc = janela.dom.document
            doc.events.dragover += DOMEventHandler(lambda e: None, prevent_default=True)
            doc.events.drop += DOMEventHandler(ao_soltar, prevent_default=True)
        except Exception:
            log.exception('arrastar e soltar indisponível')

    nucleo.fila.ao_concluir = ao_concluir
    janela.events.loaded += ao_carregar
    janela.events.shown += ao_mostrar
    janela.events.closing += ao_fechar

    icone = BASE / 'Doka.ico'
    webview.start(
        gui='edgechromium', http_server=True, private_mode=False,
        storage_path=str(DADOS / 'webview'), icon=str(icone) if icone.exists() else None,
        debug=os.environ.get('DOKA_DEBUG') == '1',
    )
