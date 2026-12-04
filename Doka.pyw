"""Doka: baixador de vídeos do YouTube com yt-dlp.

Abra com dois cliques (ou pelo Doka.exe). Opções para testes:
    --navegador            abre a interface no navegador em vez da janela nativa
    --porta N              porta do servidor local no modo navegador
    --sem-abrir            só sobe o servidor local, sem abrir janela
"""
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))


def _usar_venv() -> None:
    """Se foi aberto por um Python sem as dependências, reabre com o da pasta .venv."""
    try:
        import webview  # noqa: F401
        return
    except ImportError:
        pass
    venv = BASE / '.venv' / 'Scripts' / 'pythonw.exe'
    if venv.exists() and Path(sys.executable).resolve() != venv.resolve():
        subprocess.Popen([str(venv), str(Path(__file__).resolve()), *sys.argv[1:]], cwd=str(BASE))
        sys.exit(0)


if __name__ == '__main__':
    if '--navegador' not in sys.argv:
        _usar_venv()
    from doka.app import principal

    principal(sys.argv[1:])
