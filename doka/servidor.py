"""Servidor local para rodar a interface num navegador (modo reserva e testes)."""
from __future__ import annotations

import json
import logging
import os
import secrets
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from .nucleo import DADOS, WEB

log = logging.getLogger('doka.servidor')

_TIPOS = {
    '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml', '.woff2': 'font/woff2',
    '.png': 'image/png', '.ico': 'image/x-icon', '.json': 'application/json',
}


class Servidor:
    def __init__(self, api, porta: int = 0) -> None:
        self.api = api
        self.token = secrets.token_urlsafe(24)
        self.ultimo_contato = time.time()
        self.httpd = ThreadingHTTPServer(('127.0.0.1', porta), self._manipulador())
        self.httpd.daemon_threads = True
        self.porta = self.httpd.server_address[1]
        self.url = f'http://127.0.0.1:{self.porta}/'

    def _manipulador(self):
        servidor = self
        raiz = WEB.resolve()

        class Manipulador(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def _host_ok(self) -> bool:
                return self.headers.get('Host', '') in (f'127.0.0.1:{servidor.porta}', f'localhost:{servidor.porta}')

            def _responder(self, codigo: int, corpo: bytes = b'', tipo: str = 'text/plain', cache: str = 'no-store') -> None:
                self.send_response(codigo)
                self.send_header('Content-Type', tipo)
                self.send_header('Content-Length', str(len(corpo)))
                self.send_header('Cache-Control', cache)
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('X-Frame-Options', 'DENY')  # nenhum site pode embutir o Doka
                self.send_header('Referrer-Policy', 'no-referrer')
                self.end_headers()
                self.wfile.write(corpo)

            def do_GET(self) -> None:  # noqa: N802
                if not self._host_ok():
                    return self._responder(403)
                caminho = urlparse(self.path).path
                if caminho == '/':
                    caminho = '/index.html'
                alvo = (raiz / caminho.lstrip('/')).resolve()
                if raiz not in alvo.parents or not alvo.is_file():
                    return self._responder(404)
                corpo = alvo.read_bytes()
                if alvo.name == 'index.html':
                    ponte = f'<script>window.__DOKA_TOKEN={json.dumps(servidor.token)}</script>'
                    corpo = corpo.replace(b'<!--DOKA-PONTE-->', ponte.encode())
                cache = 'no-store' if alvo.suffix in ('.html', '.js', '.css') else 'max-age=86400'
                self._responder(200, corpo, _TIPOS.get(alvo.suffix, 'application/octet-stream'), cache)

            def do_POST(self) -> None:  # noqa: N802
                if not self._host_ok() or not secrets.compare_digest(self.headers.get('X-Doka-Token') or '', servidor.token):
                    return self._responder(403)
                origem = self.headers.get('Origin')
                if origem and origem not in (f'http://127.0.0.1:{servidor.porta}', f'http://localhost:{servidor.porta}'):
                    return self._responder(403)
                nome = urlparse(self.path).path.removeprefix('/api/')
                metodo = getattr(servidor.api, nome, None) if nome.isidentifier() and not nome.startswith('_') else None
                if not callable(metodo):
                    return self._responder(404)
                try:
                    tamanho = int(self.headers.get('Content-Length') or 0)
                except ValueError:
                    return self._responder(400)
                if tamanho < 0 or tamanho > 1_000_000:  # os pedidos da interface são pequenos
                    return self._responder(413)
                try:
                    argumentos = json.loads(self.rfile.read(tamanho) or b'[]') if tamanho else []
                except ValueError:  # Content-Length ou JSON inválido (JSONDecodeError é ValueError)
                    return self._responder(400)
                if not isinstance(argumentos, list):
                    argumentos = []
                servidor.ultimo_contato = time.time()
                try:
                    resposta = metodo(*argumentos)
                except Exception:
                    log.exception('erro em /api/%s', nome)
                    resposta = {'erro': 'Erro interno.'}
                corpo = json.dumps(resposta, ensure_ascii=False).encode('utf-8')
                self._responder(200, corpo, 'application/json; charset=utf-8')

            def log_message(self, *args) -> None:
                pass

        return Manipulador


def _achar_navegador() -> str | None:
    local = os.environ.get('LOCALAPPDATA', '')
    candidatos = [
        os.path.join(local, r'BraveSoftware\Brave-Browser\Application\brave.exe'),
        r'C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe',
        os.path.join(local, r'Google\Chrome\Application\chrome.exe'),
        r'C:\Program Files\Google\Chrome\Application\chrome.exe',
        r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
        r'C:\Program Files\Microsoft\Edge\Application\msedge.exe',
    ]
    return next((c for c in candidatos if os.path.isfile(c)), None)


def rodar_no_navegador(api, porta: int = 0, abrir: bool = True) -> None:
    servidor = Servidor(api, porta)
    threading.Thread(target=servidor.httpd.serve_forever, name='servidor', daemon=True).start()
    log.info('interface em %s', servidor.url)
    if not abrir:
        threading.Event().wait()  # modo de testes: roda até ser encerrado
        return
    navegador = _achar_navegador()
    if navegador:
        processo = subprocess.Popen([
            navegador, f'--app={servidor.url}', f'--user-data-dir={DADOS / "navegador"}',
            '--no-first-run', '--no-default-browser-check', '--window-size=1240,820',
        ])
        processo.wait()
        # O navegador pode repassar a janela a uma instância já aberta: espera ela parar de chamar.
        while time.time() - servidor.ultimo_contato < 20:
            time.sleep(2)
    else:
        webbrowser.open(servidor.url)
        while time.time() - servidor.ultimo_contato < 180:
            time.sleep(5)
    servidor.httpd.shutdown()
