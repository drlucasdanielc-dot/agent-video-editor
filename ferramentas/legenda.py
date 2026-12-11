"""O botão "Legenda do post" do app: uma sessão do Claude lê a fala do vídeo e escreve `projetos/<slug>/legenda.md`
com as skills ig-caption e ig-cfo (a revisão do CFO). O app mostra o texto e copia."""
from pathlib import Path

import claude_app
from base import PROJETOS

SKILLS = Path.home() / '.claude' / 'skills'
PEDIDO = ('Legenda do post pelo botão do app, projeto {slug}. Leia {caption} e {cfo} e siga as duas. Material: '
          'projetos/{slug}/transcricao.json (a fala), projetos/{slug}/briefing.md e projetos/{slug}/roteiro.md, se existirem. '
          'Escreva a legenda do Reel e passe pela revisão do CFO antes de salvar: sem culpar outro profissional, sem '
          'promessa de resultado, sem antes e depois proibido, sem preço. Não rode caption.py nem nenhum outro comando; '
          'só leia e escreva. Grave em projetos/{slug}/legenda.md, nesta ordem e sem mais nada: a legenda pronta para '
          'colar (primeira linha forte, corpo, um pedido, hashtags); uma linha "---"; "Revisão do CFO:" com o que mudou '
          'ou "nada a mudar", e, se houver, "Atenção:" com o que o criador precisa conferir (consentimento do paciente, '
          'dado que só ele sabe). Português do Brasil.')


def arquivo(slug: str) -> Path:
    return PROJETOS / slug / 'legenda.md'


def texto(slug: str) -> dict | None:
    """{'legenda': o texto para colar, 'notas': a revisão}, ou None se ainda não há."""
    try:
        bruto = arquivo(slug).read_text(encoding='utf-8')
    except OSError:
        return None
    legenda, _, notas = bruto.partition('\n---')
    return {'legenda': legenda.strip(), 'notas': notas.strip()}


def iniciar(slug: str) -> None:
    claude_app.iniciar(slug, pedido=PEDIDO.format(slug=slug, caption=SKILLS / 'ig-caption' / 'SKILL.md', cfo=SKILLS / 'ig-cfo' / 'SKILL.md'),
                       aviso='A legenda está pronta')
