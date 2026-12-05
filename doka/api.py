"""Funções que a interface chama (pela ponte do pywebview ou pelo servidor local)."""
from __future__ import annotations

import logging
import os
import re
import threading
from pathlib import Path

from . import sistema
from .midia import ErroLeitura, LeituraSubstituida, caminho_info, normalizar_url, parece_link
from .cortar import EXTENSOES_VIDEO
from .cortar import MODOS as MODOS_CORTE
from .estourar import EXTENSOES, FORMATOS_SAIDA
from .nucleo import AUDIO_FORMATOS, AUDIO_QUALIDADES, CONTAINERS, MODOS, VOLUMES, validar_preferencias

log = logging.getLogger('doka.api')


def _url_segura(url: str) -> bool:
    """Só http(s), com um host de verdade e sem espaços/quebras de linha escondidos."""
    from urllib.parse import urlparse
    if not re.match(r'^https?://', url, re.I) or re.search(r'[\s\x00-\x1f\x7f\\]', url):
        return False
    try:
        host = urlparse(url).hostname or ''
    except ValueError:
        return False
    return bool(re.fullmatch(r'[a-z0-9.-]+', host, re.I)) and '.' in host

_ID_FORMATO = re.compile(r'^[\w.+-]{1,40}$')


def _texto(valor, limite: int) -> str:
    return str(valor)[:limite] if isinstance(valor, str) else ''


def _inteiro(valor, maximo: int = 10**13) -> int | None:
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return None
    valor = int(valor)
    return valor if 0 < valor <= maximo else None


def _nome_pasta(caminho: str) -> str:
    p = Path(caminho)
    return p.name or str(p)


class Api:
    def __init__(self, nucleo) -> None:
        self._n = nucleo
        self._janela = None  # definido pela janela nativa
        self.aba = 'youtube'  # aba aberta na interface (decide para onde vai o que for arrastado)

    # ---- início e preferências ------------------------------------------------
    def inicio(self) -> dict:
        n = self._n
        f = n.ferramentas
        if f.versao is None:
            f.ler_versao()
        return {
            'preferencias': n.prefs.dados,
            'pasta_nome': _nome_pasta(n.prefs.dados['pasta']),
            'versao': f.versao,
            'faltando': [nome for nome, ok in (('yt-dlp', f.ytdlp), ('ffmpeg', f.ffmpeg),
                                              ('Node ou Deno', f.node or f.deno)) if not ok],
        }

    def preferencias(self, novos) -> dict:
        limpos = validar_preferencias(novos if isinstance(novos, dict) else {})
        if limpos:
            self._n.prefs.atualizar(limpos)
        return {'ok': True}

    # ---- leitura do link ------------------------------------------------------
    def info(self, texto) -> dict:
        url = normalizar_url(_texto(texto, 2000))
        if not url:
            return {'erro': 'Cole um link primeiro.'}
        if not re.match(r'^https?://', url, re.I):
            return {'erro': 'Isso não parece um link. Copie o endereço do vídeo no navegador ou no app do YouTube.'}
        try:
            return {'ok': True, 'dados': self._n.leitor.ler(url)}
        except LeituraSubstituida:
            return {'substituida': True}
        except ErroLeitura as e:
            return {'erro': str(e)}
        except Exception:
            log.exception('falha ao ler %s', url)
            return {'erro': 'Algo deu errado ao ler o link. Tente de novo.'}

    def area_de_transferencia(self) -> str:
        texto = sistema.ler_area_de_transferencia().strip()
        return texto if parece_link(texto) else ''

    # ---- downloads ------------------------------------------------------------
    def baixar(self, pedido) -> dict:
        if not isinstance(pedido, dict):
            return {'erro': 'Pedido inválido.'}
        url = normalizar_url(_texto(pedido.get('url'), 2000))
        if not _url_segura(url):
            return {'erro': 'Link inválido.'}
        modo = pedido.get('modo') if pedido.get('modo') in MODOS else 'av'
        limpo = {
            'url': url,
            'tipo': 'playlist' if pedido.get('tipo') == 'playlist' else 'video',
            'modo': modo,
            'pasta': self._n.prefs.dados['pasta'],
            'titulo': _texto(pedido.get('titulo'), 300),
            'miniatura': _texto(pedido.get('miniatura'), 1500) or None,
            'resumo': _texto(pedido.get('resumo'), 80),
            'rotulo': _texto(pedido.get('rotulo'), 20),
            'altura': _inteiro(pedido.get('altura'), 10000),
            'container': pedido.get('container') if pedido.get('container') in CONTAINERS else 'mp4',
            'audio_formato': pedido.get('audio_formato') if pedido.get('audio_formato') in AUDIO_FORMATOS else 'mp3',
            'audio_qualidade': str(pedido.get('audio_qualidade')) if str(pedido.get('audio_qualidade')) in AUDIO_QUALIDADES else '0',
            'volume': _inteiro(pedido.get('volume')) if _inteiro(pedido.get('volume')) in VOLUMES else 100,
            'capa': pedido.get('capa') is not False,
            'legendas': pedido.get('legendas') is True,
            'tam_video': _inteiro(pedido.get('tam_video')),
            'tam_audio': _inteiro(pedido.get('tam_audio')),
            'quantidade': _inteiro(pedido.get('quantidade'), 100000),
        }
        for chave in ('video_id', 'audio_id'):
            valor = pedido.get(chave)
            limpo[chave] = valor if isinstance(valor, str) and _ID_FORMATO.match(valor) else None
        if modo == 'a':
            limpo['video_id'] = None
        elif modo == 'v':
            limpo['audio_id'] = None
        if limpo['tipo'] == 'playlist':
            limpo['video_id'] = limpo['audio_id'] = None
        else:
            limpo['info_json'] = caminho_info(pedido.get('chave_info'))
        if not self._n.ferramentas.ytdlp:
            return {'erro': 'O yt-dlp não foi encontrado na pasta bin.'}
        t = self._n.fila.adicionar(limpo)
        return {'ok': True, 'id': t.id}

    def estado(self) -> dict:
        return {'tarefas': self._n.fila.listar()}

    def cancelar(self, id_) -> dict:
        return {'ok': self._n.fila.cancelar(_texto(id_, 40))}

    def repetir(self, id_) -> dict:
        return {'ok': self._n.fila.repetir(_texto(id_, 40))}

    def remover(self, id_) -> dict:
        self._n.fila.remover(_texto(id_, 40))
        return {'ok': True}

    def limpar(self) -> dict:
        self._n.fila.limpar()
        return {'ok': True}

    # ---- arquivos e pastas ----------------------------------------------------
    def _arquivo(self, id_) -> str | None:
        t = self._n.fila.obter(_texto(id_, 40))
        if t and t.arquivo and os.path.exists(t.arquivo):
            return t.arquivo
        return None

    def abrir(self, id_) -> dict:
        caminho = self._arquivo(id_)
        if not caminho:
            return {'erro': 'O arquivo não está mais nesse lugar.'}
        try:
            sistema.abrir_arquivo(caminho)
        except OSError:
            return {'erro': 'O Windows não encontrou um programa para abrir esse arquivo.'}
        return {'ok': True}

    def mostrar(self, id_) -> dict:
        caminho = self._arquivo(id_)
        if not caminho:
            return {'erro': 'O arquivo não está mais nesse lugar.'}
        threading.Thread(target=sistema.mostrar_no_explorer, args=(caminho,), daemon=True).start()
        return {'ok': True}

    def abrir_pasta(self) -> dict:
        try:
            sistema.abrir_arquivo(self._n.prefs.dados['pasta'])
        except OSError:
            return {'erro': 'Não consegui abrir a pasta.'}
        return {'ok': True}

    def escolher_pasta(self) -> dict:
        atual = self._n.prefs.dados['pasta']
        escolhida = None
        if self._janela is not None:
            import webview
            resultado = self._janela.create_file_dialog(webview.FileDialog.FOLDER, directory=atual)
            if resultado:
                escolhida = resultado[0] if isinstance(resultado, (list, tuple)) else resultado
        else:
            escolhida = _escolher_pasta_tk(atual)
        if not escolhida or not os.path.isdir(escolhida):
            return {'ok': False}
        self._n.prefs.atualizar({'pasta': escolhida})
        return {'ok': True, 'pasta': escolhida, 'nome': _nome_pasta(escolhida)}

    # ---- músicas do PC (estourar) ----------------------------------------------
    def musicas_estado(self) -> dict:
        e = self._n.estourador
        return {'itens': e.listar(), 'ocupado': e.ocupado(), 'pasta': str(e.pasta_saida())}

    # Os seletores do pywebview voltavam vazios no Windows (a pasta escolhida se perdia).
    # Aqui usamos os seletores nativos via tkinter, que abrem a janela padrão do Windows.
    def musicas_escolher_arquivos(self) -> dict:
        with _TRAVA_SELETOR:
            try:
                caminhos = _escolher_arquivos_tk(self._ultima_pasta_musicas())
            except Exception:
                log.exception('seletor de músicas falhou')
                return {'erro': 'Não consegui abrir a janela de escolher músicas.'}
        log.info('seletor de músicas devolveu %d arquivo(s)', len(caminhos))
        if not caminhos:
            return {'ok': False}
        self._pasta_musicas = os.path.dirname(caminhos[0])
        return {'ok': True, 'adicionadas': self._n.estourador.adicionar(caminhos)}

    def musicas_escolher_pasta(self) -> dict:
        # O seletor de PASTA do Windows voltava vazio em alguns PCs. Então a pasta é escolhida
        # pelo seletor de arquivos (que funciona): clicar em qualquer música traz a pasta inteira.
        with _TRAVA_SELETOR:
            try:
                escolhidos = _escolher_arquivos_tk(
                    self._ultima_pasta_musicas(), multiplos=False,
                    titulo='Entre na pasta e clique em QUALQUER música: a pasta inteira entra')
            except Exception:
                log.exception('seletor de pasta falhou')
                return {'erro': 'Não consegui abrir a janela de escolher pasta.'}
        log.info('seletor de pasta devolveu: %r', escolhidos)
        if not escolhidos:
            return {'ok': False}
        pasta = os.path.dirname(escolhidos[0])
        self._pasta_musicas = os.path.dirname(pasta) or pasta
        return {'ok': True, 'adicionadas': self._n.estourador.adicionar([os.path.normpath(pasta)])}

    def _ultima_pasta_musicas(self) -> str:
        return getattr(self, '_pasta_musicas', None) or self._n.prefs.dados['pasta']

    def musicas_adicionar(self, caminhos) -> dict:
        lista = [_texto(c, 2000) for c in caminhos] if isinstance(caminhos, list) else []
        return {'ok': True, 'adicionadas': self._n.estourador.adicionar(lista)}

    def musicas_estourar(self, volume, formato) -> dict:
        volume = _inteiro(volume, 10**7)
        if volume not in VOLUMES:
            return {'erro': 'Volume inválido.'}
        formato = formato if formato in FORMATOS_SAIDA else 'mesmo'
        n = self._n.estourador.estourar(volume, formato)
        if not n:
            return {'erro': 'Escolha algumas músicas primeiro.'}
        return {'ok': True, 'quantidade': n}

    def musicas_parar(self) -> dict:
        self._n.estourador.parar()
        return {'ok': True}

    def musicas_remover(self, id_) -> dict:
        self._n.estourador.remover(_texto(id_, 40))
        return {'ok': True}

    def musicas_limpar(self) -> dict:
        self._n.estourador.limpar()
        return {'ok': True}

    def musicas_abrir(self, id_) -> dict:
        m = self._n.estourador.obter(_texto(id_, 40))
        if not m or not m.saida or not os.path.exists(m.saida):
            return {'erro': 'O arquivo não está mais nesse lugar.'}
        try:
            sistema.abrir_arquivo(m.saida)
        except OSError:
            return {'erro': 'O Windows não encontrou um programa para abrir esse arquivo.'}
        return {'ok': True}

    def musicas_abrir_pasta(self) -> dict:
        pasta = self._n.estourador.pasta_saida()
        try:
            pasta.mkdir(parents=True, exist_ok=True)
            sistema.abrir_arquivo(str(pasta))
        except OSError:
            return {'erro': 'Não consegui abrir a pasta.'}
        return {'ok': True}

    # ---- cortar clipes ---------------------------------------------------------
    def definir_aba(self, aba) -> dict:
        self.aba = aba if aba in ('youtube', 'musicas', 'cortar') else 'youtube'
        return {'ok': True}

    def cortar_escolher(self) -> dict:
        with _TRAVA_SELETOR:
            try:
                escolhidos = _escolher_arquivos_tk(
                    getattr(self, '_pasta_clipes', None) or self._n.prefs.dados['pasta'], multiplos=False,
                    titulo='Escolha o clipe para cortar',
                    tipos=[('Vídeos', ' '.join(f'*{x}' for x in EXTENSOES_VIDEO)), ('Todos os arquivos', '*.*')])
            except Exception:
                log.exception('seletor de clipe falhou')
                return {'erro': 'Não consegui abrir a janela de escolher o clipe.'}
        if not escolhidos:
            return {'ok': False}
        self._pasta_clipes = os.path.dirname(escolhidos[0])
        return self._n.cortador.abrir(escolhidos[0])

    def cortar_abrir_caminho(self, caminho) -> dict:
        return self._n.cortador.abrir(_texto(caminho, 2000))

    def cortar_atual(self) -> dict:
        return {'clipe': self._n.cortador.clipe}

    def cortar_previa(self) -> dict:
        return self._n.cortador.previa()

    def cortar_exportar(self, trechos, modo, volume) -> dict:
        c = self._n.cortador.clipe
        if not c:
            return {'erro': 'Abra um clipe primeiro.'}
        volume = _inteiro(volume, 10**7) or 100
        if volume not in VOLUMES:
            volume = 100
        modo = modo if modo in MODOS_CORTE else 'rapido'
        limpos = []
        for t in trechos if isinstance(trechos, list) else []:
            try:
                ini, fim = float(t[0]), float(t[1])
            except (TypeError, ValueError, IndexError, KeyError):
                continue
            ini, fim = max(0.0, ini), min(float(c['duracao']), fim)
            if fim - ini >= 0.1:
                limpos.append((ini, fim))
        if not limpos:
            return {'erro': 'Marque um trecho com pelo menos um décimo de segundo.'}
        return {'ok': True, 'quantidade': self._n.cortador.exportar(limpos[:200], modo, volume)}

    def cortar_estado(self) -> dict:
        k = self._n.cortador
        return {'cortes': k.listar(), 'ocupado': k.ocupado(), 'pasta': str(k.pasta_saida())}

    def cortar_remover(self, id_) -> dict:
        self._n.cortador.remover(_texto(id_, 40))
        return {'ok': True}

    def cortar_abrir(self, id_) -> dict:
        x = self._n.cortador.obter(_texto(id_, 40))
        if not x or not x.saida or not os.path.exists(x.saida):
            return {'erro': 'O arquivo não está mais nesse lugar.'}
        try:
            sistema.abrir_arquivo(x.saida)
        except OSError:
            return {'erro': 'O Windows não encontrou um programa para abrir esse arquivo.'}
        return {'ok': True}

    def cortar_mostrar(self, id_) -> dict:
        x = self._n.cortador.obter(_texto(id_, 40))
        if not x or not x.saida or not os.path.exists(x.saida):
            return {'erro': 'O arquivo não está mais nesse lugar.'}
        threading.Thread(target=sistema.mostrar_no_explorer, args=(x.saida,), daemon=True).start()
        return {'ok': True}

    def cortar_abrir_pasta(self) -> dict:
        pasta = self._n.cortador.pasta_saida()
        try:
            pasta.mkdir(parents=True, exist_ok=True)
            sistema.abrir_arquivo(str(pasta))
        except OSError:
            return {'erro': 'Não consegui abrir a pasta.'}
        return {'ok': True}

    # ---- manutenção -----------------------------------------------------------
    def atualizar_ytdlp(self) -> dict:
        if self._n.fila.ativas():
            return {'ok': False, 'mensagem': 'Espere os downloads terminarem para atualizar o yt-dlp.'}
        ok, mensagem = self._n.ferramentas.atualizar()
        return {'ok': ok, 'mensagem': mensagem, 'versao': self._n.ferramentas.versao}


def _escolher_pasta_tk(inicial: str, titulo: str = 'Onde salvar os arquivos') -> str | None:
    """Seletor de pasta para o modo navegador (sem a janela nativa)."""
    import tkinter as tk
    from tkinter import filedialog

    raiz = tk.Tk()
    raiz.withdraw()
    raiz.attributes('-topmost', True)
    try:
        return filedialog.askdirectory(parent=raiz, initialdir=inicial, title=titulo) or None
    finally:
        raiz.destroy()


_TRAVA_SELETOR = threading.Lock()


def _escolher_arquivos_tk(inicial: str | None = None, multiplos: bool = True,
                         titulo: str = 'Escolha as músicas (Ctrl+A marca todas)', tipos=None) -> list[str]:
    """Seletor de músicas (janela padrão do Windows), dá para marcar várias com Ctrl+A."""
    import tkinter as tk
    from tkinter import filedialog

    raiz = tk.Tk()
    raiz.withdraw()
    raiz.attributes('-topmost', True)
    try:
        tipos = tipos or [('Músicas', ' '.join(f'*{x}' for x in EXTENSOES)), ('Todos os arquivos', '*.*')]
        if multiplos:
            escolhidos = filedialog.askopenfilenames(parent=raiz, title=titulo, initialdir=inicial, filetypes=tipos)
            if isinstance(escolhidos, str):  # o Tk às vezes devolve tudo numa string só
                escolhidos = raiz.tk.splitlist(escolhidos)
        else:
            um = filedialog.askopenfilename(parent=raiz, title=titulo, initialdir=inicial, filetypes=tipos)
            escolhidos = [um] if um else []
        return [os.path.normpath(c) for c in escolhidos]
    finally:
        raiz.destroy()
