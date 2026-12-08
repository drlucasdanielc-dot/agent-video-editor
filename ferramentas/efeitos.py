# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""Efeitos sobre o ator (palavra atrás da cabeça, lista que marca, fita, apagar a luz…), presos às palavras. Quem
desenha é o pacote externo claude-video-effects, numa pasta fora deste repositório (etapas/17-efeitos.md).

    uv run ferramentas/efeitos.py <slug>                      aplica o projetos/<slug>/efeitos.json
    uv run ferramentas/efeitos.py <slug> --quadro <n> <s>     um quadro do efeito n (do 1), s segundos depois do começo
    uv run ferramentas/efeitos.py <slug> --desfazer           volta ao vídeo sem efeitos (e tira os sons deles)

Os efeitos entram no vídeo da fonte (o tratado, se houver), em midia/bruto_efeitos.mp4: a legenda e os textos do render
continuam por cima. Só aparecem onde o ator aparece (planos Full ator). Rodar de novo parte sempre do vídeo sem efeitos.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from base import MAC, ler, pasta  # noqa: E402

W, H, FPS = 1080, 1920, 30
VERDE = '#3db489'  # a cor da marca (guias/odonto.md)
MARGEM = 0.5  # s de vídeo antes e depois de cada efeito, para o rastreio assentar
SAIDA = 'midia/bruto_efeitos.mp4'
CAMPOS = ('arquivo', 'largura', 'altura', 'fps', 'proxy')
SEM_TEXTO = {'lean-in', 'slow-push', 'moody', 'swipe', 'dot-reveal'}  # os outros trazem um texto de exemplo em inglês
LIVRAM_O_ALTO = {'lean-in', 'slow-push', 'moody', 'tape-label'}  # não escrevem acima da cabeça
PACOTE = Path(os.environ.get('EFEITOS_DIR') or Path.home() / 'claude-video-effects-teste')


def rodar(cmd: list) -> None:
    subprocess.run([str(c) for c in cmd], check=True)


def pacote(*args) -> None:
    python = PACOTE / '.venv' / ('bin/python' if MAC else 'Scripts/python.exe')
    fx = PACOTE / 'scripts' / 'fx.py'
    if not python.exists() or not fx.exists():
        raise SystemExit(f'Falta o pacote de efeitos em {PACOTE} (como instalar: etapas/17-efeitos.md).')
    # -X utf8: sem isso o Windows lê o plano em cp1252 e os acentos saem quebrados
    r = subprocess.run([str(python), '-I', '-X', 'utf8', str(fx), *map(str, args)], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    if r.returncode:
        raise SystemExit(f'O pacote de efeitos falhou:\n{(r.stdout + r.stderr)[-2000:]}')


def no_quadro(t: float) -> float:
    return round(t * FPS) / FPS


def preparar_lista(edicao: dict, itens: list[dict], palavras: dict) -> list[dict]:
    """Cada item do efeitos.json vira o efeito com `a` e `b` em segundos da fonte, dentro do clipe da 1ª palavra."""
    clipes = edicao['timeline']['V1']
    saida = []
    for n, e in enumerate(itens, 1):
        ini, fim = e['ini'], e.get('fim', e['ini'])
        if ini not in palavras or fim not in palavras:
            raise SystemExit(f'Efeito {n}: palavra desconhecida ({ini} / {fim}).')
        meio = (palavras[ini]['inicio'] + palavras[ini]['fim']) / 2
        clipe = next((c for c in clipes if c['inicio'] <= meio <= c['fim']), None)
        if clipe is None:
            print(f'Aviso: efeito {n} ({e["efeito"]}): a palavra {ini} foi cortada; pulei.')
            continue
        a = palavras[ini]['inicio'] - e.get('antes', 0.05)
        b = palavras[fim]['fim'] + e.get('sobra', 0.1)
        if b > clipe['fim'] + 0.05:
            print(f'Aviso: efeito {n} ({e["efeito"]}) passa do corte; terminei no fim do clipe.')
        a, b = no_quadro(max(a, clipe['inicio'])), no_quadro(min(b, clipe['fim']))
        if b - a < 0.3:
            print(f'Aviso: efeito {n} ({e["efeito"]}): só {b - a:.2f} s; mal dá para ver.')
        if 'texto' not in e and e['efeito'] not in SEM_TEXTO:
            raise SystemExit(f'Efeito {n} ({e["efeito"]}): falta o "texto" (sem ele sai o exemplo em inglês).')
        saida.append({**e, 'n': n, 'a': a, 'b': b})
    return sorted(saida, key=lambda e: e['a'])


def plano_do_pacote(e: dict, comeco: float, palavras: dict) -> dict:
    d = {'fx': e['efeito'], 'start': e['a'] - comeco, 'end': e['b'] - comeco, 'color': e.get('cor', VERDE)}
    if 'texto' in e:
        d['text'] = e['texto']
    if 'marcas' in e:  # a palavra em que cada item da lista é marcado
        d['ticks'] = '|'.join(f'{palavras[w]["inicio"] - comeco:.3f}' for w in e['marcas'])
    return {**d, **e.get('opcoes', {})}


def grupos(lista: list[dict]) -> list[list[dict]]:
    """Efeitos cujos trechos (com a margem) se encostam saem de uma passada só."""
    saida: list[list[dict]] = []
    for e in lista:
        if saida and e['a'] - MARGEM <= max(x['b'] for x in saida[-1]) + MARGEM:
            saida[-1].append(e)
        else:
            saida.append([e])
    return saida


def cortar(video: Path, a: float, b: float, destino: Path) -> None:
    rodar(['ffmpeg', '-v', 'error', '-y', '-ss', f'{a:.4f}', '-i', video, '-t', f'{b - a:.4f}', '-an', '-vf',
           f'fps={FPS},scale={W}:{H}:out_color_matrix=bt709:out_range=tv', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12',
           '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', destino])


def conferir_planos(p: Path, lista: list[dict]) -> None:
    """Avisa quando, na última versão renderizada, o ator não está na tela na hora do efeito."""
    versoes = sorted((p / 'versoes').glob('v*/planos.json'), key=lambda f: int(f.parent.name[1:]))
    if not versoes:
        return
    ler_json = lambda f: json.loads(f.read_text(encoding='utf-8'))
    planos = ler_json(versoes[-1])
    saida = {w['id']: w for w in ler_json(versoes[-1].parent / 'palavras.json')}
    for e in lista:
        w = saida.get(e['ini'])
        if not w:
            continue
        t = (w['ini'] + w['fim']) / 2
        plano = next((x for x in planos if x['ini'] <= t < x['fim']), None)
        if plano and plano['tipo'] != 'full_ator':
            print(f'Aviso: efeito {e["n"]} ({e["efeito"]}) cai no plano {plano["id"]} ({plano["tipo"]}): pode não aparecer.')


def conferir_textos(edicao: dict, lista: list[dict], palavras: dict) -> None:
    """Avisa quando um efeito divide o alto do quadro com o texto herói (`legenda.heroi`): um cobre o outro."""
    for e in lista:
        if e['efeito'] in LIVRAM_O_ALTO:
            continue
        for h in (edicao.get('legenda') or {}).get('heroi') or []:
            alto = any('texto' in ln and ln.get('y', 0) < 0.5 for ln in h.get('linhas', []))  # o rodapé (CRO) não conta
            if not alto or h['ini'] not in palavras or h['fim'] not in palavras:
                continue
            if palavras[h['ini']]['inicio'] < e['b'] and e['a'] < palavras[h['fim']]['fim']:
                print(f'Aviso: efeito {e["n"]} ({e["efeito"]}) divide o alto com o texto herói de {h["ini"]} a {h["fim"]}: '
                      'tire um dos dois.')


def sons(edicao: dict, lista: list[dict]) -> None:
    legenda = edicao.setdefault('legenda', {})
    outros = [f for f in legenda.get('flashes') or [] if f.get('origem') != 'efeitos']
    meus = [{'em': e['ini'], 'so_som': True, 'som': e['som'], 'ganho': e.get('ganho', 0.2), 'depois': -e.get('antes', 0.05),
             'origem': 'efeitos'} for e in lista if e.get('som')]
    if outros or meus:
        legenda['flashes'] = outros + meus
    else:
        legenda.pop('flashes', None)
    if meus and legenda.get('estilo') != 'destaque':
        print('Aviso: os sons dos efeitos só tocam com a legenda no estilo "destaque".')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slug')
    ap.add_argument('--desfazer', action='store_true')
    ap.add_argument('--quadro', nargs=2, metavar=('N', 'S'))
    a = ap.parse_args()
    p = pasta(a.slug)
    edicao = ler(a.slug)
    fonte = next(f for f in edicao['fontes'] if f.get('papel', 'bruto') == 'bruto')
    aplicado = fonte['arquivo'] == SAIDA

    def salvar():
        (p / 'edicao.json').write_text(json.dumps(edicao, ensure_ascii=False, indent=1), encoding='utf-8')

    if a.desfazer:
        if aplicado:
            fonte.update(fonte.pop('sem_efeitos'))
        sons(edicao, [])
        salvar()
        print('Sem efeitos:', fonte['arquivo'])
        return

    # com os efeitos já aplicados, a base é a guardada; senão, o vídeo atual (o tratar pode ter trocado desde então)
    base = dict(fonte['sem_efeitos']) if aplicado else {k: fonte[k] for k in CAMPOS if k in fonte}
    video = p / base['arquivo']
    if base.get('largura') and base['largura'] * 16 != base['altura'] * 9:
        raise SystemExit('Os efeitos pedem a fonte em 9:16.')
    spec = json.loads((p / 'efeitos.json').read_text(encoding='utf-8'))
    transcricao = json.loads((p / 'transcricao.json').read_text(encoding='utf-8'))
    palavras = {w['id']: w for w in (transcricao['palavras'] if isinstance(transcricao, dict) else transcricao)}
    lista = preparar_lista(edicao, spec['efeitos'], palavras)
    if not lista:
        raise SystemExit('Nenhum efeito a aplicar.')

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if a.quadro:
            e = next((x for x in lista if x['n'] == int(a.quadro[0])), None)
            if e is None:
                raise SystemExit('Não há efeito com esse número.')
            comeco = max(e['a'] - MARGEM, 0)
            cortar(video, comeco, e['b'] + MARGEM, tmp / 'trecho.mp4')
            (tmp / 'plano.json').write_text(json.dumps({'effects': [plano_do_pacote(e, comeco, palavras)]}, ensure_ascii=False),
                                            encoding='utf-8')
            destino = p / 'midia' / 'amostra_efeito.png'
            pacote('--plan', tmp / 'plano.json', tmp / 'trecho.mp4', destino, '--still', f'{e["a"] - comeco + float(a.quadro[1]):.3f}')
            print(destino)
            return

        conferir_planos(p, lista)
        conferir_textos(edicao, lista, palavras)
        prontos = []  # (começo do trecho, vídeo com os efeitos, efeitos dele)
        for i, g in enumerate(grupos(lista)):
            comeco = no_quadro(max(g[0]['a'] - MARGEM, 0))
            fim = max(e['b'] for e in g) + MARGEM
            trecho, plano, com = tmp / f't{i}.mp4', tmp / f't{i}.json', tmp / f't{i}_fx.mp4'
            cortar(video, comeco, fim, trecho)
            plano.write_text(json.dumps({'effects': [plano_do_pacote(e, comeco, palavras) for e in g]}, ensure_ascii=False),
                             encoding='utf-8')
            print(f'Efeitos {", ".join(e["efeito"] for e in g)}…', flush=True)
            pacote('--plan', plano, trecho, com)
            prontos.append((comeco, com, g))

        destino = p / SAIDA
        parte = destino.with_name('bruto_efeitos.parte.mp4')
        entradas, filtro, atual = [], [f'[0:v]fps={FPS},scale={W}:{H}:out_color_matrix=bt709:out_range=tv,format=yuv420p[v0]'], 'v0'
        for i, (comeco, com, g) in enumerate(prontos, 1):
            entradas += ['-i', com]
            quando = '+'.join(f'between(t,{e["a"] - 0.001:.4f},{e["b"] - 0.001:.4f})' for e in g)
            # o pacote não marca a cor, mas ida e volta usam a mesma matriz: só marcar como o resto, sem converter
            filtro.append(f'[{i}:v]setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv,format=yuv420p,'
                          f'setpts=PTS-STARTPTS+{comeco:.4f}/TB[s{i}]')
            filtro.append(f"[{atual}][s{i}]overlay=eof_action=pass:enable='{quando}'[v{i}]")
            atual = f'v{i}'
        print('Juntando ao vídeo…', flush=True)
        rodar(['ffmpeg', '-v', 'error', '-y', '-i', video, *entradas, '-filter_complex', ';'.join(filtro), '-map', f'[{atual}]',
               '-map', '0:a', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709',
               '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'copy', '-movflags', '+faststart', parte])
        parte.replace(destino)

    # o render de rascunho e o player usam o proxy: ele também sai do vídeo com efeitos
    from_proxy = p / 'midia' / 'proxy' / f"{fonte['id']}_efeitos.mp4"
    parte = from_proxy.with_name(from_proxy.stem + '.parte.mp4')
    rodar(['ffmpeg', '-v', 'error', '-y', '-i', destino, '-vf', 'scale=720:1280', '-c:v', 'libx264', '-preset', 'veryfast', '-b:v', '3M',
           '-force_key_frames', 'expr:gte(t,n_forced*0.5)', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', parte])
    parte.replace(from_proxy)
    fonte['sem_efeitos'] = base
    fonte.update(arquivo=SAIDA, largura=W, altura=H, fps=f'{FPS}/1', proxy=from_proxy.relative_to(p).as_posix())
    sons(edicao, lista)
    salvar()
    print(f'Pronto: {len(lista)} efeitos em {destino}. Renderize de novo.')


if __name__ == '__main__':
    main()
