"""O botão "Enviar para o Claude": abre uma sessão nova do Claude Code para aplicar os comentários pendentes.

Um envio por vez. O processo vive na memória do servidor; o andamento sai de `revisoes/claude.log` (stream-json).
As permissões da sessão estão em `claude_app_permissoes.json`: são uma trava, não um isolamento da máquina.
"""
import json
import os
import shutil
import signal
import subprocess
import threading
from pathlib import Path

import avisar
from base import PROJETOS, RAIZ, ler_json

COMANDO = ['claude', '-p', '--output-format', 'stream-json', '--verbose', '--permission-mode', 'dontAsk', '--permission-prompts', 'none',
           '--strict-mcp-config', '--settings', 'ferramentas/claude_app_permissoes.json', '--setting-sources', 'project']  # sem o settings.local: o que se libera no chat não vale aqui
PEDIDO = ('Comentei no app. Aplique os comentários pendentes do projeto {slug} seguindo .claude/skills/editor/etapas/11-revisao.md. '
          'Não faça export final nem commit. O que precisar de algo recusado, responda no comentário como nao_aplicado, com o motivo. '
          'Escreva em português a descrição de cada comando: o criador a vê no app.')
MINUTOS = 60


class Ocupado(Exception):
    pass


class SemClaude(Exception):
    pass


_trava = threading.RLock()
_envio: dict | None = None  # {'proc', 'slug', 'log', 'parado', 'estourou', 'relogio'}


def _prender(proc: subprocess.Popen):
    """No Windows, põe a sessão num Job Object que morre com o servidor: sem isso ela fica órfã editando o projeto."""
    if os.name != 'nt':
        return None
    import ctypes
    from ctypes import wintypes

    class Basico(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64), ('LimitFlags', wintypes.DWORD),
                    ('MinimumWorkingSetSize', ctypes.c_size_t), ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                    ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD), ('SchedulingClass', wintypes.DWORD)]

    class Estendido(ctypes.Structure):
        _fields_ = [('Basico', Basico), ('IoInfo', ctypes.c_uint64 * 6), ('ProcessMemoryLimit', ctypes.c_size_t),
                    ('JobMemoryLimit', ctypes.c_size_t), ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]

    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = k.CreateJobObjectW(None, None)
    info = Estendido()
    info.Basico.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not (job and k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
            and k.AssignProcessToJobObject(job, int(proc._handle))):
        print(f'Aviso: a sessão do Claude não ficou presa ao servidor (erro {ctypes.get_last_error()}).', flush=True)
    return job  # o identificador fica aberto enquanto o servidor viver


def _vigiar(proc: subprocess.Popen, slug: str) -> None:
    """No fim do envio, uma vez só, tira o aviso que a sessão tenha deixado (os de uma revisão pelo chat ficam)."""
    proc.wait()
    with _trava:
        if _envio and _envio['proc'] is proc:
            _envio['relogio'].cancel()
            _tirar_aviso(slug)
            if _envio['avisa'] and not _envio['parado']:
                erro = estado(slug)['erro']
                avisar.avisar('O Claude parou' if erro else _envio['aviso'], f'{slug}: {erro}' if erro else slug)


def pendentes(slug: str) -> int:
    total = 0
    for arq in (PROJETOS / slug / 'revisoes').glob('v*.json'):
        for c in (ler_json(arq, {}) or {}).get('comentarios', []):
            tem = (c.get('texto') or '').strip() or c.get('anexos')
            total += bool(tem) and c.get('status', 'pendente') == 'pendente'
    return total


def _rodando() -> bool:
    return bool(_envio) and _envio['proc'].poll() is None


def _tirar_aviso(slug: str) -> None:
    (PROJETOS / slug / 'revisoes' / 'trabalhando.json').unlink(missing_ok=True)


def rodando() -> str | None:
    """O slug da sessão em andamento."""
    with _trava:
        return _envio['slug'] if _rodando() else None


def iniciar(slug: str, pedido: str | None = None, aviso: str | None = None) -> None:
    global _envio
    with _trava:
        if _rodando():
            raise Ocupado(_envio['slug'])
        exe = shutil.which(COMANDO[0])
        if not exe:
            raise SemClaude('Não achei o Claude Code neste computador (comando "claude").')
        log = PROJETOS / slug / 'revisoes' / 'claude.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        _tirar_aviso(slug)  # sobra de um envio interrompido
        with open(log, 'wb') as saida:
            proc = subprocess.Popen([exe, *COMANDO[1:]], cwd=RAIZ, stdin=subprocess.PIPE, stdout=saida, stderr=subprocess.STDOUT,
                                    env={**os.environ, 'PYTHONUTF8': '1', 'EDITOR_PELO_APP': '1'}, start_new_session=os.name != 'nt')
        job = _prender(proc)
        try:
            proc.stdin.write((pedido or PEDIDO.format(slug=slug)).encode('utf-8'))
            proc.stdin.close()
        except OSError:  # morreu antes de ler: o erro aparece pelo log
            pass
        relogio = threading.Timer(MINUTOS * 60, _estourar, [proc])
        relogio.daemon = True
        relogio.start()
        _envio = {'proc': proc, 'slug': slug, 'log': log, 'parado': False, 'estourou': False, 'relogio': relogio, 'job': job, 'avisa': pedido is None or bool(aviso), 'aviso': aviso or 'Comentários aplicados'}
        threading.Thread(target=_vigiar, args=[proc, slug], daemon=True).start()


def _matar(proc: subprocess.Popen) -> None:
    """A árvore inteira: o render que a sessão abriu vai junto."""
    if proc.poll() is not None:
        return
    if os.name == 'nt':
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(proc.pid)], capture_output=True)
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


def _estourar(proc: subprocess.Popen) -> None:
    with _trava:
        if _envio and _envio['proc'] is proc:
            _envio['estourou'] = True
            _matar(proc)


def parar() -> None:
    with _trava:
        if not _rodando():
            return
        _envio['parado'] = True
        _envio['relogio'].cancel()
        _matar(_envio['proc'])
        _tirar_aviso(_envio['slug'])


def esquecer() -> None:
    global _envio
    with _trava:
        _envio = None


def _ler_log(log: Path) -> tuple[str | None, dict | None, str]:
    """(o passo atual, o evento final, o último texto solto: o que o CLI escreve quando nem começa)."""
    passo, fim, solto = None, None, ''
    try:
        linhas = log.read_text(encoding='utf-8', errors='replace').splitlines()
    except OSError:
        return None, None, ''
    for linha in linhas:
        try:
            e = json.loads(linha)
        except ValueError:
            solto = linha.strip() or solto
            continue
        if not isinstance(e, dict):
            continue
        if e.get('type') == 'result':
            fim = e
        elif e.get('type') == 'assistant':
            for b in e.get('message', {}).get('content') or []:
                if isinstance(b, dict) and b.get('type') == 'tool_use':
                    passo = (b.get('input') or {}).get('description') or b.get('name')
    return passo, fim, solto


def estado(slug: str) -> dict:
    with _trava:
        e = {'pendentes': pendentes(slug), 'rodando': False, 'ocupado_por': None, 'passo': None, 'erro': None}
        if not _envio:
            return e
        if _envio['slug'] != slug:
            e['ocupado_por'] = _envio['slug'] if _rodando() else None
            return e
        passo, fim, solto = _ler_log(_envio['log'])
        if _rodando():
            return {**e, 'rodando': True, 'passo': passo}
        if _envio['estourou']:
            e['erro'] = f'O envio passou de {MINUTOS} minutos e foi parado.'
        elif not _envio['parado'] and (_envio['proc'].returncode != 0 or (fim or {}).get('is_error')):
            e['erro'] = str((fim or {}).get('result') or solto or f'O Claude saiu com o código {_envio["proc"].returncode}.')[-300:]
        return e


def do_app(headers, porta: int) -> bool:
    """O pedido veio do próprio app? (outro site aberto no navegador, ou um domínio apontado para cá, não passa)."""
    host = headers.get('Host') or ''
    return host in (f'localhost:{porta}', f'127.0.0.1:{porta}') and headers.get('Origin') == f'http://{host}'
