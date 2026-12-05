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
        # Sem download: confere a cada 2 s (não precisa acordar a CPU toda hora).
        time.sleep(2 if atual[0] == sistema.BarraDeTarefas.NADA else 0.5)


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

    def ao_soltar(caminhos: list) -> None:
        """Arquivos arrastados: na aba Cortar abrem o clipe; nas outras vão para Músicas."""
        log.info('arrastou %s | aba: %s', caminhos, getattr(api, 'aba', ''))
        if not caminhos:
            return
        import json
        if getattr(api, 'aba', '') == 'cortar':
            from .cortar import EXTENSOES_VIDEO
            video = next((c for c in caminhos if c.lower().endswith(EXTENSOES_VIDEO)), None)
            r = nucleo.cortador.abrir(video) if video else {'erro': 'Solte um arquivo de vídeo (MP4, MKV, MOV...).'}
            try:
                janela.evaluate_js(f'window.clipeSolto && window.clipeSolto({json.dumps(r)})')
            except Exception:
                log.exception('não consegui avisar a interface do clipe arrastado')
            return
        n = nucleo.estourador.adicionar(caminhos)
        try:
            janela.evaluate_js(f'window.musicasSoltas && window.musicasSoltas({int(n)})')
        except Exception:
            log.exception('não consegui avisar a interface do arraste')

    def ao_mensagem(_, args) -> None:
        # O app.js manda 'FilesDropped' com os arquivos soltos (postMessageWithAdditionalObjects).
        # O WebView2 só entrega o caminho completo por aqui.
        try:
            if args.get_WebMessageAsJson() != '"FilesDropped"':
                return
            objetos = args.get_AdditionalObjects()
            caminhos = [str(o.Path) for o in list(objetos or []) if getattr(o, 'Path', None)]
            threading.Thread(target=ao_soltar, args=(caminhos,), daemon=True).start()
        except Exception:
            log.exception('falha ao ler arquivos arrastados')

    def ao_carregar() -> None:
        if estado.get('arrastar'):
            return
        try:
            janela.native.browser.webview.WebMessageReceived += ao_mensagem
            estado['arrastar'] = True
            log.info('arrastar e soltar ligado')
        except Exception:
            log.exception('arrastar e soltar indisponível')

    def nivel_memoria(baixo: bool) -> None:
        # Minimizado: pede ao WebView2 para gastar pouca memória e devolve a RAM
        # parada do processo ao Windows. Ao voltar, tudo volta ao normal.
        try:
            from System import Action
            from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as Nivel
            form = janela.native

            def aplicar():
                try:
                    core = form.browser.webview.CoreWebView2
                    core.MemoryUsageTargetLevel = Nivel.Low if baixo else Nivel.Normal
                except Exception:
                    log.debug('WebView2 sem ajuste de memória', exc_info=True)
            # BeginInvoke: não espera a janela (Invoke aqui trava o app).
            form.BeginInvoke(Action(aplicar))
        except Exception:
            log.debug('não consegui mudar a memória do WebView2', exc_info=True)
        if baixo:
            try:
                k = ctypes.windll.kernel32
                k.SetProcessWorkingSetSize(k.GetCurrentProcess(), ctypes.c_size_t(-1), ctypes.c_size_t(-1))
            except Exception:
                pass

    nucleo.fila.ao_concluir = ao_concluir
    janela.events.minimized += lambda: nivel_memoria(True)
    janela.events.restored += lambda: nivel_memoria(False)
    janela.events.loaded += ao_carregar
    janela.events.shown += ao_mostrar
    janela.events.closing += ao_fechar

    _limpar_cache_se_atualizou()
    # A interface vem do servidor local do pywebview; a página não precisa ler file://.
    webview.settings['ALLOW_FILE_URLS'] = False
    icone = BASE / 'Doka.ico'
    webview.start(
        gui='edgechromium', http_server=True, private_mode=False,
        storage_path=str(DADOS / 'webview'), icon=str(icone) if icone.exists() else None,
        debug=os.environ.get('DOKA_DEBUG') == '1',
    )


def _limpar_cache_se_atualizou() -> None:
    """Se os arquivos de web/ mudaram (app atualizado), apaga o cache do WebView2,
    para ele não mostrar a tela antiga. Os dados salvos (localStorage) ficam."""
    import hashlib
    import shutil
    h = hashlib.sha1()
    for arq in sorted(WEB.rglob('*')):
        if arq.is_file():
            st = arq.stat()
            h.update(f'{arq.relative_to(WEB)}|{st.st_size}|{int(st.st_mtime)}'.encode())
    versao = h.hexdigest()
    marca = DADOS / 'webview-versao.txt'
    try:
        if marca.exists() and marca.read_text(encoding='utf-8').strip() == versao:
            return
        padrao = DADOS / 'webview' / 'EBWebView' / 'Default'
        for nome in ('Cache', 'Code Cache', 'Service Worker'):
            shutil.rmtree(padrao / nome, ignore_errors=True)
        DADOS.mkdir(parents=True, exist_ok=True)
        marca.write_text(versao, encoding='utf-8')
        log.info('interface atualizada: cache do WebView limpo')
    except Exception:
        log.exception('não consegui limpar o cache do WebView')
