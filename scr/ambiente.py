"""Resolve the existing Windows production environment outside the Codex shell."""
import os
from pathlib import Path
import shutil


def executable(name, path=None):
    found = shutil.which(str(name), path=path)
    if not found:
        raise FileNotFoundError(f'Executável não encontrado: {name}. Confira a instalação e o PATH.')
    return found


def production_environment(root):
    env = os.environ.copy()
    base = Path(root).parent / 'transcritor'
    local_python = base / '.local/Python313/python.exe'
    python = env.get('EDITOR_PYTHON')
    if not python and local_python.is_file():
        python = str(local_python)
        modules = str(base / '.venv/Lib/site-packages')
        env['PYTHONPATH'] = os.pathsep.join(filter(None, (modules, env.get('PYTHONPATH'))))
    programs = Path.home() / 'AppData/Local/Programs'
    paths = [str(base / 'cuda'), env.get('PATH', ''), str(programs / 'Stremio'),
             str(programs / 'OpenAI/Codex/bin')]
    env['PATH'] = os.pathsep.join(filter(None, paths))
    env['PYTHONIOENCODING'] = 'utf-8'
    return executable(python or 'python', env['PATH']), env


def powershell():
    installed = shutil.which('pwsh')
    if installed:
        return installed
    system = Path(os.environ.get('SystemRoot', r'C:\Windows'))
    native = system / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    if native.is_file():
        return str(native)
    return executable('powershell')
