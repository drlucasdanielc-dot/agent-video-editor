# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""O botão "Exportar final" do app: renderiza, confere e põe a abertura e a cartela, sem o Claude.

    uv run ferramentas/exportar.py <slug> [--sem-vinhetas]

Os passos são os de `etapas/12-final.md`: `render.py <slug> --final` (ou `--saidas`, num projeto com saídas),
`conferir.py` em cada vídeo contra a última versão e `juntar.py`. Sem `edicao.final`, sai em 1080 (o que o criador
posta). Um vídeo que não passa na conferência sai de `final/` (vai para `.cache/final/… - reprovado.mp4`).
O servidor chama `iniciar`, `estado` e `parar`: um export por vez, o andamento em `.cache/exportar-app.log`.
"""
import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import avisar
import claude_app
from base import PROJETOS, RAIZ, gravar_json, ler_json, pasta as pasta_do_projeto, recusar_pelo_app, vivo


class Falhou(Exception):
    pass


class Ocupado(Exception):
    pass


def _script(script: str, *args: str) -> int:
    return subprocess.run([shutil.which('uv') or 'uv', 'run', '--quiet', str(Path(__file__).parent / script), *args], cwd=RAIZ).returncode


def _etapa(nome: str) -> None:
    print(f'== {nome}', flush=True)


def _esperar_pre_render(pasta: Path) -> None:
    """O Aprovar deixa a camada sendo fotografada em segundo plano: duas fotos juntas saem com planos vazios."""
    pid = (ler_json(pasta / '.cache' / 'exportando.json', {}) or {}).get('pid')
    if pid and vivo(pid):
        _etapa('Esperando o preparo que começou na aprovação')
        while vivo(pid):
            time.sleep(5)


def exportar(slug: str, vinhetas: bool = True, pasta: Path | None = None, rodar=_script) -> list[Path]:
    p = pasta or pasta_do_projeto(slug)
    edicao = ler_json(p / 'edicao.json', {}) or {}
    if not edicao.get('final'):
        gravar_json(p / 'edicao.json', {**edicao, 'final': '1080'})
    tem_saidas = any(isinstance(x, dict) and x.get('final') for x in edicao.get('saidas') or [])
    _esperar_pre_render(p)
    comeco = time.time() - 2  # a folga do relógio do sistema de arquivos

    _etapa('Renderizando')
    if rodar('render.py', slug, '--saidas' if tem_saidas else '--final'):
        raise Falhou('o render falhou.')
    videos = sorted(x for x in (p / 'final').glob('*.mp4') if x.stat().st_mtime >= comeco)
    if not videos:
        raise Falhou('o render não gravou nenhum vídeo em final/.')

    cache = p / '.cache' / 'final'
    cache.mkdir(parents=True, exist_ok=True)
    _etapa('Conferindo plano a plano')
    for v in videos:
        if rodar('conferir.py', slug, '--video', str(v)):
            for ruim in videos:
                ruim.replace(cache / f'{ruim.stem} - reprovado.mp4')
            raise Falhou(f'a conferência reprovou "{v.name}" (veja .cache/conferir.png). Não poste: o vídeo saiu de final/.')

    if vinhetas:
        _etapa('Juntando a abertura e a cartela')
        for v in videos:
            corpo = cache / f'{v.stem} - sem vinhetas.mp4'
            v.replace(corpo)
            if rodar('juntar.py', slug, str(corpo), '--saida', str(v)):
                corpo.replace(v)
                raise Falhou('não consegui juntar a abertura e a cartela; o vídeo ficou em final/ sem elas.')
            os.utime(corpo)  # o guardado fica tão novo quanto o completo: o juntar.py não o confunde com um export novo
    return videos


# ---------------------------------------------------------------- o lado do servidor

_trava = threading.RLock()
_envio: dict | None = None  # {'proc', 'slug', 'log', 'parado', 'job'}


def comando(slug: str, vinhetas: bool) -> list[str]:
    return [shutil.which('uv') or 'uv', 'run', '--quiet', str(Path(__file__)), slug, *([] if vinhetas else ['--sem-vinhetas'])]


def _rodando() -> bool:
    return bool(_envio) and _envio['proc'].poll() is None


def rodando() -> str | None:
    """O slug do export em andamento."""
    with _trava:
        return _envio['slug'] if _rodando() else None


def iniciar(slug: str, vinhetas: bool = True) -> None:
    global _envio
    with _trava:
        if _rodando():
            raise Ocupado(_envio['slug'])
        log = PROJETOS / slug / '.cache' / 'exportar-app.log'
        log.parent.mkdir(parents=True, exist_ok=True)
        with open(log, 'wb') as saida:
            proc = subprocess.Popen(comando(slug, vinhetas), cwd=RAIZ, stdin=subprocess.DEVNULL, stdout=saida, stderr=subprocess.STDOUT,
                                    env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONUNBUFFERED': '1'}, start_new_session=os.name != 'nt')
        _envio = {'proc': proc, 'slug': slug, 'log': log, 'parado': False, 'job': claude_app._prender(proc)}
        threading.Thread(target=_avisar_no_fim, args=[_envio], daemon=True).start()


def _avisar_no_fim(envio: dict) -> None:
    envio['proc'].wait()
    with _trava:
        if envio is not _envio or envio['parado']:
            return
        e = estado(envio['slug'])
    if e['erro']:
        avisar.avisar('O export parou', f"{envio['slug']}: {e['erro']}")
    else:
        avisar.avisar('Vídeo final pronto', ', '.join(e['prontos']) or envio['slug'])


def parar() -> None:
    with _trava:
        if not _rodando():
            return
        _envio['parado'] = True
        claude_app._matar(_envio['proc'])
        # o render morto não apaga o aviso "renderizando" que ele acendeu
        (PROJETOS / _envio['slug'] / 'revisoes' / 'trabalhando.json').unlink(missing_ok=True)


def esquecer() -> None:
    global _envio
    with _trava:
        _envio = None


def estado(slug: str) -> dict:
    with _trava:
        e = {'rodando': False, 'ocupado_por': None, 'etapa': None, 'erro': None, 'prontos': []}
        if not _envio:
            return e
        if _envio['slug'] != slug:
            e['ocupado_por'] = rodando()
            return e
        try:
            linhas = [x.strip() for x in _envio['log'].read_text(encoding='utf-8', errors='replace').splitlines() if x.strip()]
        except OSError:
            linhas = []
        if _rodando():
            etapa = next((x[3:] for x in reversed(linhas) if x.startswith('== ')), None)
            return {**e, 'rodando': True, 'etapa': etapa}
        if _envio['parado']:
            return e
        if _envio['proc'].returncode:
            e['erro'] = f'O export parou: {linhas[-1][-300:] if linhas else _envio["proc"].returncode}'
        else:
            e['prontos'] = [x[7:] for x in linhas if x.startswith('PRONTO ')]
        return e


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('slug')
    ap.add_argument('--sem-vinhetas', action='store_true')
    a = ap.parse_args()
    try:
        for v in exportar(a.slug, vinhetas=not a.sem_vinhetas):
            print(f'PRONTO {v.name}', flush=True)
    except Falhou as e:
        sys.exit(str(e))


if __name__ == '__main__':
    recusar_pelo_app('Export final')
    main()
