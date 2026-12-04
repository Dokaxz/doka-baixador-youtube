"""Integrações com o Windows: pastas, área de transferência, Explorer, barra de tarefas."""
from __future__ import annotations

import ctypes
import logging
import os
import queue
import subprocess
import threading
from ctypes import wintypes
from pathlib import Path

log = logging.getLogger('doka.sistema')

SEM_JANELA = getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)

_user32 = ctypes.windll.user32
_kernel32 = ctypes.windll.kernel32
_shell32 = ctypes.windll.shell32
_ole32 = ctypes.windll.ole32


class _GUID(ctypes.Structure):
    _fields_ = [('Data1', wintypes.DWORD), ('Data2', wintypes.WORD),
                ('Data3', wintypes.WORD), ('Data4', ctypes.c_ubyte * 8)]


def _guid(texto: str) -> _GUID:
    g = _GUID()
    _ole32.CLSIDFromString(ctypes.c_wchar_p(texto), ctypes.byref(g))
    return g


def pasta_downloads() -> Path:
    try:
        guid = _guid('{374DE290-123F-4565-9164-39C4925E467B}')
        ponteiro = ctypes.c_wchar_p()
        if _shell32.SHGetKnownFolderPath(ctypes.byref(guid), 0, None, ctypes.byref(ponteiro)) == 0:
            caminho = ponteiro.value
            _ole32.CoTaskMemFree(ponteiro)
            if caminho:
                return Path(caminho)
    except Exception:
        log.exception('SHGetKnownFolderPath falhou')
    return Path.home() / 'Downloads'


_user32.OpenClipboard.argtypes = [wintypes.HWND]
_user32.GetClipboardData.argtypes = [wintypes.UINT]
_user32.GetClipboardData.restype = wintypes.HANDLE
_kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
_kernel32.GlobalLock.restype = ctypes.c_void_p
_kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]


def ler_area_de_transferencia() -> str:
    """Texto da área de transferência (ou vazio)."""
    for _ in range(3):
        if _user32.OpenClipboard(None):
            break
        _kernel32.Sleep(20)
    else:
        return ''
    try:
        alca = _user32.GetClipboardData(13)  # CF_UNICODETEXT
        if not alca:
            return ''
        ponteiro = _kernel32.GlobalLock(alca)
        if not ponteiro:
            return ''
        try:
            return ctypes.wstring_at(ponteiro)[:4000]
        finally:
            _kernel32.GlobalUnlock(alca)
    except Exception:
        log.exception('falha ao ler a área de transferência')
        return ''
    finally:
        _user32.CloseClipboard()


def abrir_arquivo(caminho: str) -> None:
    os.startfile(caminho)  # noqa: S606 (abre com o programa padrão do Windows)


_shell32.SHParseDisplayName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                                        wintypes.ULONG, ctypes.POINTER(wintypes.ULONG)]
_shell32.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, wintypes.DWORD]


def mostrar_no_explorer(caminho: str) -> None:
    """Abre a pasta do arquivo no Explorer com ele selecionado."""
    caminho = os.path.normpath(caminho)
    try:
        _ole32.CoInitialize(None)
        pidl = ctypes.c_void_p()
        if _shell32.SHParseDisplayName(caminho, None, ctypes.byref(pidl), 0, None) == 0 and pidl:
            try:
                if _shell32.SHOpenFolderAndSelectItems(pidl, 0, None, 0) == 0:
                    return
            finally:
                _ole32.CoTaskMemFree(pidl)
    except Exception:
        log.exception('SHOpenFolderAndSelectItems falhou')
    subprocess.Popen(f'explorer /select,"{caminho}"', creationflags=SEM_JANELA)


def matar_arvore(pid: int) -> None:
    """Encerra o processo e os filhos (o yt-dlp abre ffmpeg e o runtime JS)."""
    try:
        subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True, timeout=15,
                       stdin=subprocess.DEVNULL, creationflags=SEM_JANELA)
    except Exception:
        log.exception('taskkill falhou')


def definir_app_id(app_id: str) -> None:
    """Agrupa a janela na barra de tarefas com o ícone próprio, e não com o do Python."""
    try:
        _shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(app_id))
    except Exception:
        log.exception('SetCurrentProcessExplicitAppUserModelID falhou')


def titulo_escuro(hwnd: int) -> None:
    """Barra de título escura (Windows 10 2004+ e Windows 11)."""
    try:
        valor = ctypes.c_int(1)
        dwm = ctypes.windll.dwmapi
        if dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), 20, ctypes.byref(valor), ctypes.sizeof(valor)) != 0:
            dwm.DwmSetWindowAttribute(wintypes.HWND(hwnd), 19, ctypes.byref(valor), ctypes.sizeof(valor))
        # Força o Windows 10 a redesenhar a moldura com a cor nova.
        _user32.SetWindowPos(wintypes.HWND(hwnd), None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)
    except Exception:
        log.exception('não consegui escurecer a barra de título')


def confirmar(hwnd: int | None, texto: str, titulo: str = 'Doka Links YouTube') -> bool:
    MB_YESNO, MB_ICONWARNING, MB_DEFBUTTON2, IDYES = 0x4, 0x30, 0x100, 6
    return _user32.MessageBoxW(wintypes.HWND(hwnd or 0), texto, titulo, MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2) == IDYES


class _FLASHWINFO(ctypes.Structure):
    _fields_ = [('cbSize', wintypes.UINT), ('hwnd', wintypes.HWND), ('dwFlags', wintypes.DWORD),
                ('uCount', wintypes.UINT), ('dwTimeout', wintypes.DWORD)]


def piscar(hwnd: int) -> None:
    """Pisca o botão na barra de tarefas até a janela voltar ao primeiro plano."""
    try:
        if _user32.GetForegroundWindow() == hwnd:
            return
        info = _FLASHWINFO(ctypes.sizeof(_FLASHWINFO), wintypes.HWND(hwnd), 0x2 | 0xC, 0, 0)
        _user32.FlashWindowEx(ctypes.byref(info))
    except Exception:
        log.exception('FlashWindowEx falhou')


class BarraDeTarefas:
    """Progresso no botão da barra de tarefas (ITaskbarList3) numa thread COM própria."""

    NADA, INDETERMINADO, NORMAL, ERRO = 0, 1, 2, 4

    def __init__(self, hwnd: int) -> None:
        self._hwnd = hwnd
        self._fila: queue.Queue = queue.Queue()
        threading.Thread(target=self._laco, name='barra-de-tarefas', daemon=True).start()

    def definir(self, estado: int, fracao: float = 0.0) -> None:
        self._fila.put((estado, fracao))

    def _laco(self) -> None:
        try:
            _ole32.CoInitialize(None)
            objeto = ctypes.c_void_p()
            clsid = _guid('{56FDF344-FD6D-11d0-958A-006097C9A090}')
            iid = _guid('{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}')
            if _ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(objeto)) != 0:
                return
            tabela = ctypes.cast(objeto, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            hr_init = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(tabela[3])
            valor = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND,
                                       ctypes.c_ulonglong, ctypes.c_ulonglong)(tabela[9])
            estado = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND, ctypes.c_int)(tabela[10])
            hr_init(objeto)
        except Exception:
            log.exception('ITaskbarList3 indisponível')
            return
        hwnd = wintypes.HWND(self._hwnd)
        while True:
            pedido = self._fila.get()
            while not self._fila.empty():  # só o mais recente importa
                pedido = self._fila.get_nowait()
            tipo, fracao = pedido
            try:
                estado(objeto, hwnd, tipo)
                if tipo in (self.NORMAL, self.ERRO):
                    valor(objeto, hwnd, int(max(0.0, min(1.0, fracao)) * 1000), 1000)
            except Exception:
                log.exception('falha ao atualizar a barra de tarefas')
