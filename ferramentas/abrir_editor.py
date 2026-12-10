"""O ícone da área de trabalho (Windows): liga o servidor sem terminal, se preciso, e abre o editor numa janela própria.

    uvw run ferramentas/abrir_editor.py            # abrir o editor
    uv run ferramentas/abrir_editor.py --atalho    # criar o ícone na área de trabalho
"""
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
URL = 'http://localhost:8719/app/'
LOG = RAIZ / 'projetos' / '.servidor.log'
SEM_JANELA = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def no_ar() -> bool:
    try:
        with urllib.request.urlopen(URL, timeout=2) as r:
            return r.status == 200
    except OSError:
        return False


def abrir() -> None:
    if not no_ar():
        LOG.parent.mkdir(exist_ok=True)
        with open(LOG, 'ab') as saida:
            subprocess.Popen([shutil.which('uv') or 'uv', 'run', 'ferramentas/servidor.py'], cwd=RAIZ, stdin=subprocess.DEVNULL,
                             stdout=saida, stderr=subprocess.STDOUT, env={**os.environ, 'PYTHONUTF8': '1'}, creationflags=SEM_JANELA)
        fim = time.time() + 120  # a primeira vez o uv pode baixar dependências
        while not no_ar():
            if time.time() > fim:
                os.startfile(LOG)  # sem terminal, o erro só aparece assim
                return
            time.sleep(0.5)
    for base in ('ProgramFiles(x86)', 'ProgramFiles'):
        edge = Path(os.environ.get(base, '')) / 'Microsoft' / 'Edge' / 'Application' / 'msedge.exe'
        if edge.is_file():
            subprocess.Popen([str(edge), f'--app={URL}'])
            return
    webbrowser.open(URL)


def criar_atalho() -> None:
    icone = RAIZ / 'app' / 'icone.ico'
    if not icone.is_file():
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(RAIZ / 'app' / 'icone.png'), '-vf', 'scale=256:256', str(icone)], check=True)
    uvw = shutil.which('uvw')
    if not uvw:
        raise SystemExit('Não achei o uvw (vem junto com o uv).')
    roteiro = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop') + '\\Editor de Reels.lnk'); "
               "$s.TargetPath = $env:A_ALVO; $s.Arguments = 'run ferramentas/abrir_editor.py'; $s.WorkingDirectory = $env:A_PASTA; "
               "$s.IconLocation = $env:A_ICONE; $s.Save(); $s.FullName")
    subprocess.run(['powershell', '-NoProfile', '-Command', roteiro], check=True,
                   env={**os.environ, 'A_ALVO': uvw, 'A_PASTA': str(RAIZ), 'A_ICONE': str(icone)})


if __name__ == '__main__':
    criar_atalho() if '--atalho' in sys.argv else abrir()
