"""O botão "Novo vídeo" do app: prepara o bruto (`preparar.py`, sem o Claude) e abre a sessão que edita a v1.

Cada pedido fica em `projetos/.novos/<slug>.json` (o bruto enviado em `.novos/<slug>/`) até a v1 existir: é o card
"Criando…" do app, que sobrevive a um reinício do servidor. Um por vez.
"""
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import avisar
import claude_app
from base import PROJETOS, RAIZ, gravar_json, ler_json, para_lixeira

EXTENSOES = ('.mp4', '.mov', '.m4v', '.webm')
PEDIDO = ('Vídeo novo pelo botão do app. O projeto {slug} já está preparado (projetos/{slug}/): não prepare de novo. Siga '
          '.claude/skills/editor/SKILL.md ("Vídeo novo", do passo 2 em diante) com o guia guias/odonto.md e o briefing do '
          'projeto, se houver. É a base pronta: cortes, 9:16, legenda, áudio com os efeitos sonoros e o visual que as '
          'ferramentas do editor já fazem. Não crie motion novo nem escreva script de montagem, não abra subagente, não '
          'faça export final nem commit. Entregue a v1 com uv run ferramentas/render.py {slug}. Depois, grave em '
          'projetos/{slug}/revisoes/v1.json {{"projeto": "{slug}", "versao": 1, "aprovado": false, "enviado_em": null, '
          '"comentarios": [{{"id": "c1", "geral": true, "t": null, "fim": null, "palavra": null, "fala": "", "texto": '
          '"Notas do Claude sobre a v1", "criado_em": "<agora, ISO>", "status": "respondido", "resposta": "<as suas '
          'dúvidas e o que ficou de fora, curto; lembre que abertura e cartela entram no Exportar final>"}}]}}. '
          'Escreva em português a descrição de cada comando: o criador a vê no app.')


# a frase que cada estilo acrescenta ao pedido (`auto`: nenhuma, o Claude segue o guia)
ESTILOS = {
    'auto': '',
    'efeitos': ' O criador escolheu o estilo "Efeitos sobre o ator" (guia odonto; o como em etapas/17-efeitos.md).',
    'colagem': ' O criador escolheu o estilo Colagem (guia odonto; o como em etapas/16-colagem.md). Não gaste crédito gerando '
               'imagem: use o que já existe no projeto e no banco e anote nas notas da v1 quais imagens faltam.',
    'dramatico': ' O criador escolheu o estilo Dramático (guia odonto; o como em etapas/19-dramatico.md): escreva o '
                 'dramatico.json e rode ferramentas/dramatico.py, que faz as cenas, os textos e os sons.',
}


def pedido(r: dict) -> str:
    return PEDIDO.format(slug=r['slug']) + ESTILOS.get(r.get('estilo') or 'auto', '')


class Ocupado(Exception):
    pass


_trava = threading.RLock()
_atual: dict | None = None  # {'slug', 'fase', 'proc', 'parado'}
_erros: dict[str, str] = {}


def _registros() -> Path:
    return PROJETOS / '.novos'


def _arquivo(slug: str) -> Path:
    return _registros() / f'{slug}.json'


def _registro(slug: str) -> dict:
    r = ler_json(_arquivo(slug))
    if not r:
        raise KeyError(slug)
    return r


def _pronto(slug: str) -> bool:
    return any((PROJETOS / slug).glob('versoes/v*/proxy.mp4'))


def _slug(nome: str) -> str:
    s = unicodedata.normalize('NFKD', nome).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-zA-Z0-9]+', '-', s).strip('-').lower()[:60] or 'video'


def criar(nome: str, briefing: str, arquivo: str, estilo: str = 'auto') -> str:
    nome, ext = ' '.join(str(nome).split())[:60], Path(str(arquivo)).suffix.lower()
    if not nome:
        raise ValueError('Dê um nome curto ao vídeo.')
    if ext not in EXTENSOES:
        raise ValueError('Escolha um vídeo (mp4, mov, m4v ou webm).')
    if estilo not in ESTILOS:
        raise ValueError(f'Estilo desconhecido: {estilo}.')
    with _trava:
        base = slug = _slug(nome)
        n = 1
        while (PROJETOS / slug).exists() or _arquivo(slug).exists():
            n += 1
            slug = f'{base}-{n}'
        (_registros() / slug).mkdir(parents=True, exist_ok=True)
        gravar_json(_arquivo(slug), {'slug': slug, 'nome': nome, 'briefing': str(briefing or '').strip()[:20000],
                                     'video': f'bruto{ext}', 'estilo': estilo, 'criado_em': datetime.now().isoformat(timespec='seconds')})
    return slug


def video(slug: str) -> Path:
    """Onde o bruto enviado fica até o preparo acabar."""
    return _registros() / slug / _registro(slug)['video']


def comando(r: dict) -> list[str]:
    c = [shutil.which('uv') or 'uv', 'run', '--quiet', str(Path(__file__).parent / 'preparar.py'),
         str(_registros() / r['slug'] / r['video']), '--nome', r['nome'], '--slug', r['slug']]
    if r['briefing']:
        arq = _registros() / r['slug'] / 'briefing.md'
        arq.write_text(r['briefing'], encoding='utf-8')
        c += ['--briefing', str(arq)]
    return c


def _log(slug: str) -> Path:
    return _registros() / slug / 'preparar.log'


def _linhas(slug: str) -> list[str]:
    try:
        return [x.strip() for x in _log(slug).read_text(encoding='utf-8', errors='replace').splitlines() if x.strip()]
    except OSError:
        return []


def rodando() -> str | None:
    with _trava:
        return _atual['slug'] if _atual else None


def iniciar(slug: str) -> None:
    global _atual
    with _trava:
        r = _registro(slug)
        if _atual:
            raise Ocupado(_atual['slug'])
        _erros.pop(slug, None)
        meu = _atual = {'slug': slug, 'fase': 'preparando', 'proc': None, 'parado': False}
        if not (PROJETOS / slug / 'edicao.json').is_file():  # o edicao.json é o último passo do preparo
            if not video(slug).is_file():
                _atual = None
                raise ValueError('O vídeo não chegou inteiro: descarte e envie de novo.')
            shutil.rmtree(PROJETOS / slug, ignore_errors=True)  # sobra de um preparo interrompido deste pedido
            with open(_log(slug), 'wb') as saida:
                meu['proc'] = subprocess.Popen(comando(r), cwd=RAIZ, stdin=subprocess.DEVNULL, stdout=saida, stderr=subprocess.STDOUT,
                                               env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONUNBUFFERED': '1'},
                                               start_new_session=os.name != 'nt')
            meu['job'] = claude_app._prender(meu['proc'])
        threading.Thread(target=_seguir, args=[meu], daemon=True).start()


def _seguir(meu: dict) -> None:
    """Espera o preparo, abre a sessão e espera a v1."""
    global _atual
    slug, erro = meu['slug'], None
    try:
        if meu['proc'] and meu['proc'].wait() != 0:
            linhas = _linhas(slug) or ['sem detalhe']
            motivo = next((x.lstrip('✗ ') for x in reversed(linhas) if x.startswith('✗')), linhas[-1])
            erro = 'O preparo parou: ' + motivo[-300:]
            return
        with _trava:
            if meu['parado']:
                return
            video(slug).unlink(missing_ok=True)  # o projeto já tem a cópia dele em midia/
            meu['fase'] = 'editando'
            claude_app.iniciar(slug, pedido=pedido(_registro(slug)))
        while claude_app.estado(slug)['rodando']:
            time.sleep(1)
        if not meu['parado'] and not _pronto(slug):
            erro = claude_app.estado(slug)['erro'] or 'O Claude terminou sem entregar a v1.'
    except Exception as e:  # o card mostra; o servidor segue
        erro = str(e)[-300:] or type(e).__name__
    finally:
        with _trava:
            if erro and not meu['parado']:
                _erros[slug] = erro
            if not meu['parado']:
                avisar.avisar('O vídeo novo parou' if erro else 'A v1 está pronta', f'{slug}: {erro}' if erro else slug)
            if _atual is meu:
                _atual = None


def parar(slug: str) -> None:
    with _trava:
        if not _atual or _atual['slug'] != slug:
            return
        _atual['parado'] = True
        if _atual['fase'] == 'editando':
            claude_app.parar()
        elif _atual['proc']:
            claude_app._matar(_atual['proc'])


def _esquecer_pedido(slug: str) -> None:
    _arquivo(slug).unlink(missing_ok=True)
    shutil.rmtree(_registros() / slug, ignore_errors=True)
    _erros.pop(slug, None)


def descartar(slug: str) -> None:
    with _trava:
        r = _registro(slug)
        if rodando() == slug:
            raise Ocupado(slug)
        if (PROJETOS / slug).is_dir():
            para_lixeira([PROJETOS / slug], 'projeto', slug, r['nome'])
        _esquecer_pedido(slug)


def listar() -> list[dict]:
    """Os pedidos ainda sem v1; o que já ganhou a v1 vira projeto normal e sai daqui."""
    with _trava:
        out = []
        for arq in sorted(_registros().glob('*.json')):
            r = ler_json(arq) or {}
            slug = r.get('slug')
            if not slug:
                continue
            meu = _atual if _atual and _atual['slug'] == slug else None
            if not meu and _pronto(slug):
                _esquecer_pedido(slug)
                continue
            passo = None
            if meu:
                passo = claude_app.estado(slug)['passo'] if meu['fase'] == 'editando' else (_linhas(slug) or [None])[-1]
            out.append({'slug': slug, 'nome': r['nome'], 'rodando': bool(meu), 'fase': meu['fase'] if meu else None,
                        'passo': passo, 'erro': _erros.get(slug)})
        return out


def esquecer() -> None:
    global _atual
    with _trava:
        _atual = None
        _erros.clear()
