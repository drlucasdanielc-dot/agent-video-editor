# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""O catálogo de animações (os presets de motion): o que existe, para que serve e quais parâmetros aceita.

    uv run ferramentas/animacoes.py                  lista tudo, resumido
    uv run ferramentas/animacoes.py dtm              só o que combina com "dtm" (id, nome, descrição, temas)
    uv run ferramentas/animacoes.py --ver dtm-3d     os parâmetros de uma animação, com o padrão de cada um
    uv run ferramentas/animacoes.py --json [busca]   o mesmo em JSON (para o Claude e para o app)

Cada preset declara `temas` (palavras de busca: procedimentos, estruturas, condições) e `pedido` (um exemplo de como
pedir) no JSON do topo do arquivo. Pedir "animação de X ao meu lado quando eu disser Y" = achar X aqui e escrever a
animação na cena (`docs/cenas.md`): `{"preset": "<id>", "entra": {"palavra": "Y"}, "valores": {...}}`.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import base  # noqa: E402

PRESETS = base.BIBLIOTECA / 'motions' / 'presets'
BLOCO = re.compile(r'<script type="application/json" id="%s">(.*?)</script>', re.DOTALL)


def norm(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', str(s).lower()) if not unicodedata.combining(c))


def ler(arq: Path) -> dict:
    txt = arq.read_text(encoding='utf-8')

    def bloco(nome):
        m = re.search(BLOCO.pattern % nome, txt, re.DOTALL)
        try:
            return json.loads(m.group(1)) if m else {}
        except json.JSONDecodeError:
            return {}
    meta, campos = bloco('preset'), bloco('campos')
    return {'id': arq.stem, 'nome': meta.get('nome', arq.stem), 'descricao': meta.get('descricao', ''), 'temas': meta.get('temas', []),
            'pedido': meta.get('pedido', ''), 'duracao': meta.get('duracao'), 'sons': {k: v.get('rotulo', k) for k, v in meta.get('sons', {}).items()},
            'parametros': {k: {'rotulo': v.get('rotulo', k), 'padrao': v.get('padrao', '')} for k, v in campos.items()}}


def todas() -> list[dict]:
    return [ler(a) for a in sorted(PRESETS.glob('*.html'))]


def buscar(termo: str | None) -> list[dict]:
    lista = todas()
    if not termo:
        return lista
    palavras = [norm(t) for t in termo.split()]
    def pontos(a):
        alvo = {'id': norm(a['id']), 'nome': norm(a['nome']), 'temas': norm(' '.join(a['temas'])), 'desc': norm(a['descricao'])}
        return sum((4 if p in alvo['temas'] else 0) + (3 if p in alvo['id'] or p in alvo['nome'] else 0) + (1 if p in alvo['desc'] else 0) for p in palavras)
    achadas = [(pontos(a), a) for a in lista]
    return [a for p, a in sorted(achadas, key=lambda x: -x[0]) if p > 0]


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='Catálogo de animações.')
    ap.add_argument('busca', nargs='*')
    ap.add_argument('--ver', metavar='ID', help='os parâmetros de uma animação')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if a.ver:
        achada = next((x for x in todas() if x['id'] == a.ver), None)
        if not achada:
            sys.exit(f'Animação "{a.ver}" não existe. Veja: uv run ferramentas/animacoes.py')
        if a.json:
            print(json.dumps(achada, ensure_ascii=False, indent=1))
            return
        print(f'{achada["id"]} — {achada["nome"]}  ({achada["duracao"]} s)\n{achada["descricao"]}')
        if achada['pedido']:
            print(f'Exemplo de pedido: {achada["pedido"]}')
        if achada['sons']:
            print('Sons: ' + ', '.join(achada['sons'].values()))
        print('Parâmetros (em "valores" da animação):')
        for k, v in achada['parametros'].items():
            print(f'  {k} = {v["padrao"]!r}   {v["rotulo"]}')
        return
    lista = buscar(' '.join(a.busca) or None)
    if a.json:
        print(json.dumps(lista, ensure_ascii=False, indent=1))
        return
    if not lista:
        sys.exit('Nenhuma animação combina. Sem busca, lista todas: uv run ferramentas/animacoes.py')
    for x in lista:
        print(f'{x["id"]:<22} {x["nome"]}' + (f'   [{", ".join(x["temas"][:4])}]' if x['temas'] else ''))
        if a.busca and x['descricao']:
            print(f'    {x["descricao"][:200]}')


if __name__ == '__main__':
    main()
