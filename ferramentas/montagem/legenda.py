"""A legenda no render (do 18: backend/app/legenda.py; SPEC §8.10, docs/legenda.md): o ASS que o libass desenha por cima
de tudo, no fim da montagem. Os blocos (quais palavras, o texto, quando e onde) são montados pela página de render (a
mesma conta da prévia) e chegam em `__render.legenda`; o estilo é o medido nas referências: SF Pro Display Bold branca
com sombra difusa, centralizada."""
import sys
from pathlib import Path

# o tamanho: medido nas referências (OCR), 2,92% da altura no Chrome (56 px num 1080×1920) = 66 no libass (que mede a
# fonte de outro jeito); conferido pela largura de uma palavra lida pelo OCR nos dois
FONTE = 'SF Pro Display' if sys.platform == 'darwin' else 'Segoe UI'  # a SF Pro só vem no Mac
TAMANHO_ASS = 66 / 1920
SOMBRA_Y = 3 / 1920  # a sombra difusa: um pouco para baixo, borrada
SOMBRA_BLUR = 6 / 1920  # o blur em fração da altura (6 num 1080×1920, conferido lado a lado com a prévia; 12 em 4K)
SOMBRA_ALFA = 0x55  # 0 = opaca, 255 = invisível (ASS)
# o espaço entre as letras: a prévia aperta 0,01em; no libass, sem nada, a palavra sai 2 px mais larga num 1080×1920
# ("vulnerabilidades": 413 × 411 px); −0,13 px por letra (`\fsp`) iguala as duas
ESPACO = -0.13 / 1920


def _tempo(t: float) -> str:
    cs = max(round(t * 100), 0)
    return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


def _texto(s: str) -> str:
    """O texto num evento do ASS: sem chaves (abririam um bloco de tags) e com as quebras de linha do formato."""
    return s.replace('\\', '\\\\').replace('{', '(').replace('}', ')').replace('\n', '\\N')


# o estilo "destaque" (`legenda.estilo`): caixa alta, até 3 palavras, a falada na cor da marca; e as caixas de título
VERDE = '&H89B43D&'  # #3DB489, em BGR
CAIXA = '&H004B3B17'  # #173B4B
MARINHO = '&H381F0D&'  # #0D1F38: o texto dos cartões de tópico
FONTE_DESTAQUE = 'SF Pro Display' if sys.platform == 'darwin' else 'Segoe UI Black'  # mais encorpada
GRUPO = {'palavras': 3, 'letras': 26, 'pausa': 0.6}
TITULO_Y = 0.16


# o texto herói (`legenda.heroi`): palavras empilhadas, cada linha entrando na palavra dela, com fontes que se misturam
HEROI_FONTES = {'forte': ('Segoe UI Black', 0), 'fina': ('Segoe UI Semilight', 0), 'serifa': ('Georgia', 1), 'alta': ('Impact', 0)}
HEROI_CORES = {'branco': '&HFFFFFF&', 'verde': VERDE, 'ouro': '&H8FD6F2&', 'marinho': '&H381F0D&',
               'creme': '&HDCF4FF&', 'coral': '&H466AF0&'}


def _retangulo(x0: float, y0: float, x1: float, y1: float) -> str:
    return f'm {x0:.0f} {y0:.0f} l {x1:.0f} {y0:.0f} {x1:.0f} {y1:.0f} {x0:.0f} {y1:.0f}'


def heroi(blocos_heroi: list[dict], flashes: list[dict], tempos: dict) -> list[dict]:
    """`heroi`: `[{ini, fim, sobra?, escurece?, linhas: [{texto, em, y, tam, fonte?, cor?, caixa?, som?, impacto?}]}]`
    (ids de palavras; `y` e `tam` em frações da altura; `escurece`: `[y0, y1]`, uma sombra atrás do texto; `impacto`: a
    palavra de peso entra enorme e bate, para ir junto de um clarão em `flashes` e de um som de impacto). `flashes`:
    `[{em, depois?, som?}]`, um clarão branco curto no começo da palavra (`depois`: s a mais ou a menos); com `so_som`,
    só o som (`ganho`; `dur`: corta o som; `do_comeco`: o som começa ali, em vez de o golpe dele cair ali). Os eventos saem prontos para o `ass` (`livre`)."""
    saida = []
    for h in blocos_heroi:
        if h['ini'] not in tempos or h['fim'] not in tempos:
            continue
        a, b = tempos[h['ini']]['ini'], tempos[h['fim']]['fim'] + h.get('sobra', 0)
        if h.get('escurece'):
            y0, y1 = h['escurece']
            saida.append({'ini': a, 'fim': b, 'livre': (0, 'Forma'), 'desenho': (0.0, y0, 1.0, y1),
                          'tags': r'{\an7\pos(0,0)\1c&H1A0F07&\1a&H70&\blur60\fad(200,150)\p1}'})
        for ln in h['linhas']:
            if ln['em'] not in tempos:
                continue
            if ln.get('icone') == 'salvar':  # a fita de "salvar" que pulsa
                pulsa = ''.join(rf'\t({k},{k + 220},\fscx128\fscy128)\t({k + 220},{k + 480},\fscx100\fscy100)' for k in (260, 1000, 1740, 2480))
                saida.append({'ini': tempos[ln['em']]['ini'], 'fim': b, 'x': ln['x'], 'y': ln['y'], 'livre': (4, 'Forma'),
                              'caminho': 'm 0 0 l 96 0 96 138 48 100 0 138',
                              'tags': rf'\1c{HEROI_CORES[ln.get("cor", "verde")]}\3c&HFFFFFF&\bord5\fad(120,150)\fscx40\fscy40\t(0,240,\fscx100\fscy100){pulsa}'})
                continue
            ini = max(tempos[ln['em']]['ini'] - 0.05, a)
            fonte, italico = HEROI_FONTES[ln.get('fonte', 'forte')]
            cor = HEROI_CORES[ln.get('cor', 'branco')]
            base = {'ini': ini, 'fim': b, 'x': ln.get('x', 0.5), 'y': ln['y'], 'tam': ln['tam']}
            entra = r'\fad(110,130)\blur16\t(0,240,\blur0.6)\fscx135\fscy135\t(0,240,0.5,\fscx100\fscy100)'
            escala_sombra = ''
            if ln.get('impacto'):  # a palavra de peso: vem enorme, bate, passa um pouco do ponto e assenta
                escala = r'\fscx250\fscy250\t(0,150,0.6,\fscx90\fscy90)\t(150,290,\fscx100\fscy100)'
                entra = r'\fad(40,130)\blur6\t(0,150,\blur0.6)' + escala
                escala_sombra = escala
            comum = rf'\fn{fonte}\i{italico}'
            texto = _texto(ln['texto'])
            if ln.get('caixa'):
                saida.append({**base, 'livre': (3, 'HeroiCaixa'), 'texto': texto, 'tags': rf'{comum}\1c{cor}{entra}'})
            else:
                # a sombra larga e macia segura o texto claro na parede clara
                saida.append({**base, 'livre': (2, 'Heroi'), 'texto': texto,
                              'tags': rf'{comum}\1c&H000000&\3c&H000000&\1a&H60&\3a&H80&\bord9\blur14\fad(180,130){escala_sombra}'})
                saida.append({**base, 'livre': (3, 'Heroi'), 'texto': texto, 'tags': rf'{comum}\1c{cor}\bord0{entra}'})
            if ln.get('som'):
                saida[-1]['som'] = ln['som']
    for fl in flashes:
        if fl['em'] in tempos and fl.get('so_som'):  # só o som, sem clarão: um bloco invisível no instante dele
            t = max(tempos[fl['em']]['ini'] - 0.1 + fl.get('depois', 0), 0)
            saida.append({'ini': t, 'fim': t + 0.05, 'livre': (0, 'Forma'), 'desenho': (0.0, 0.0, 0.0, 0.0), 'tags': r'{\p1}',
                          'som': fl['som'], 'ganho': fl.get('ganho'), 'do_comeco': fl.get('do_comeco', False), 'dur': fl.get('dur')})
        elif fl['em'] in tempos:
            t = max(tempos[fl['em']]['ini'] - 0.1 + fl.get('depois', 0), 0)
            saida.append({'ini': t, 'fim': t + 0.3, 'livre': (6, 'Forma'), 'desenho': (0.0, 0.0, 1.0, 1.0),
                          'tags': r'{\an7\pos(0,0)\1c&HFFFFFF&\1a&H18&\fad(80,200)\p1}', 'som': fl.get('som')})
    return saida


def destacar(blocos: list[dict], palavras: list[dict], titulos: list[dict] | None = None, extra: list[dict] | None = None,
             flashes: list[dict] | None = None) -> list[dict]:
    """Os blocos de uma palavra viram grupos em caixa alta, um evento por palavra falada (ela em destaque); os `titulos`
    (`{ini, fim, texto, y?, x?, numero?, sobra?}`, presos aos ids das palavras) viram caixas no alto ou, com `x`,
    cartões de tópico ao lado dele. `sobra`: segundos a mais depois da última palavra."""
    vis = [b for b in blocos if str(b.get('texto') or '').strip()]
    grupos: list[list[dict]] = []
    for b in vis:
        g = grupos[-1] if grupos else None
        if (g and len(g) < GRUPO['palavras'] and b['ini'] - g[-1]['fim'] < GRUPO['pausa']
                and not g[-1]['texto'].rstrip('"').endswith(('.', '?', '!', ':'))
                and sum(len(x['texto']) + 1 for x in g) + len(b['texto']) <= GRUPO['letras']):
            g.append(b)
        else:
            grupos.append([b])
    saida = []
    for g in grupos:
        for i, b in enumerate(g):
            partes = []
            for j, x in enumerate(g):
                p = _texto(x['texto'].strip(' ."').upper())
                partes.append(f'{{\\c{VERDE}}}{p}{{\\c&HFFFFFF&}}' if i == j else p)
            fim = g[i + 1]['ini'] if i + 1 < len(g) else b['fim']
            saida.append({'ini': b['ini'], 'fim': fim, 'y': b['y'], 'texto': ' '.join(partes), 'estilo': 'Destaque'})
    tempos = {p['id']: p for p in palavras}
    for t in titulos or []:
        if t['ini'] in tempos and t['fim'] in tempos:
            item = {'ini': tempos[t['ini']]['ini'], 'fim': tempos[t['fim']]['fim'] + t.get('sobra', 0), 'y': t.get('y', TITULO_Y),
                    'texto': _texto(t['texto']), 'estilo': 'Titulo'}
            if 'x' in t:  # um tópico ao lado dele: o cartão termina em (x, y), a ponta do dedo
                n = f"{{\\c{VERDE}}}{_texto(str(t['numero']))}  {{\\c{MARINHO}}}" if 'numero' in t else ''
                item.update(x=t['x'], estilo='Topico', texto=n + item['texto'])
            saida.append(item)
    # a legenda sai de cena enquanto o texto herói ou os tópicos estão na tela (eles já dizem a fala)
    cobertos = []
    for h in [*(extra or []), *[t for t in titulos or [] if 'x' in t]]:
        if h['ini'] in tempos and h['fim'] in tempos:
            cobertos.append((tempos[h['ini']]['ini'] - 0.2, tempos[h['fim']]['fim'] + h.get('sobra', 0) - 0.05))
    saida = [b for b in saida if b['estilo'] != 'Destaque' or not any(x <= b['ini'] < y for x, y in cobertos)]
    saida += heroi(extra or [], flashes or [], tempos)
    return sorted(saida, key=lambda b: b['ini'])


def ass(blocos: list[dict], w: int, h: int) -> str:
    """O ASS dos blocos (`{ini, fim, texto, y}`, no tempo do vídeo final; `y`: o centro do texto, fração da altura).
    Cada bloco são dois eventos: a sombra (o texto em preto, borrado e um pouco abaixo) e o texto branco por cima."""
    tam = round(TAMANHO_ASS * h)
    esp = f'\\fsp{ESPACO * h:.2f}'  # no evento: o Spacing negativo do estilo o libass ignora
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Legenda,{FONTE},{tam},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,{round(w * 0.06)},{round(w * 0.06)},0,1
Style: Sombra,{FONTE},{tam},&H{SOMBRA_ALFA:02X}000000,&H{SOMBRA_ALFA:02X}000000,&H{SOMBRA_ALFA:02X}000000,&HFF000000,-1,0,0,0,100,100,0,0,1,0,0,5,{round(w * 0.06)},{round(w * 0.06)},0,1
Style: Destaque,{FONTE_DESTAQUE},{round(h * 0.046)},&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,{h * 0.0026:.1f},{h * 0.0015:.1f},5,{round(w * 0.08)},{round(w * 0.08)},0,1
Style: Titulo,{FONTE},{round(h * 0.034)},&H00FFFFFF,&H00FFFFFF,{CAIXA},{CAIXA},-1,0,0,0,100,100,0,0,3,{h * 0.006:.1f},0,5,{round(w * 0.06)},{round(w * 0.06)},0,1
Style: Topico,{FONTE_DESTAQUE},{round(h * 0.033)},&H00381F0D,&H00381F0D,&H00F8F6F4,&H00F8F6F4,-1,0,0,0,100,100,0,0,4,0,{h * 0.009:.1f},6,0,0,0,1
Style: Heroi,Segoe UI Black,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1
Style: HeroiCaixa,Segoe UI Black,40,&H00FFFFFF,&H00FFFFFF,&H0089B43D,&H0089B43D,-1,0,0,0,100,100,0,0,4,0,{h * 0.007:.1f},5,0,0,0,1
Style: Forma,Arial,20,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    linhas = []
    for b in blocos:
        if b.get('livre'):  # o texto herói e as formas: posição e tags próprias
            if float(b['fim']) > float(b['ini']):
                camada, estilo = b['livre']
                if 'caminho' in b:
                    corpo = f"{{\\an5\\pos({b['x'] * w:.0f},{b['y'] * h:.0f}){b['tags']}\\p1}}{b['caminho']}"
                elif 'desenho' in b:
                    x0, y0, x1, y1 = b['desenho']
                    corpo = b['tags'] + _retangulo(x0 * w, y0 * h, x1 * w, y1 * h)
                else:
                    corpo = f"{{\\an5\\pos({b['x'] * w:.0f},{b['y'] * h:.0f})\\fs{b['tam'] * h:.0f}{b['tags']}}}{b['texto']}"
                linhas.append(f"Dialogue: {camada},{_tempo(float(b['ini']))},{_tempo(float(b['fim']))},{estilo},,0,0,0,,{corpo}")
            continue
        texto = str(b.get('texto') or '').strip()
        if not texto or float(b['fim']) <= float(b['ini']):
            continue
        x, y = float(b.get('x', 0.5)) * w, float(b['y']) * h
        ini, fim = _tempo(float(b['ini'])), _tempo(float(b['fim']))
        if b.get('estilo'):  # o texto já vem pronto, com as tags dele
            fade = '\\fad(150,100)' if b['estilo'] == 'Titulo' else ''
            if b['estilo'] == 'Topico':  # salta da ponta do dedo (o ponto de apoio é o lado direito do cartão)
                fade = '\\fad(80,150)\\fscx55\\fscy55\\t(0,170,\\fscx108\\fscy108)\\t(170,260,\\fscx100\\fscy100)'
            linhas.append(f"Dialogue: 2,{ini},{fim},{b['estilo']},,0,0,0,,{{\\pos({x:.0f},{y:.0f}){fade}}}{texto}")
            continue
        linhas.append(f'Dialogue: 0,{ini},{fim},Sombra,,0,0,0,,{{\\pos({x:.0f},{y + SOMBRA_Y * h:.0f})\\blur{SOMBRA_BLUR * h:.1f}{esp}}}{_texto(texto)}')
        linhas.append(f'Dialogue: 1,{ini},{fim},Legenda,,0,0,0,,{{\\pos({x:.0f},{y:.0f}){esp}}}{_texto(texto)}')
    return cab + '\n'.join(linhas) + '\n'


def escrever(legenda: dict | None, w: int, h: int, destino: Path) -> Path | None:
    """Grava o ASS de `__render.legenda` (`{blocos}`) em `destino`; sem blocos (ou desligada), nada."""
    blocos = (legenda or {}).get('blocos') or []
    if not blocos:
        return None
    destino.write_text(ass(blocos, w, h), encoding='utf-8')
    return destino


def filtro(arquivo: Path) -> str:
    """O filtro do ffmpeg que desenha o ASS. O caminho vem do nome da exportação (texto do criador: espaços, apóstrofo,
    vírgula…), escapado nos dois níveis do ffmpeg, sem aspas (dentro delas um apóstrofo não tem escape): primeiro o
    valor da opção (`\\ ' :`), depois o grafo de filtros (`\\ ' [ ] , ;`)."""
    caminho = str(arquivo)
    for nivel in ("\\':", "\\'[],;"):
        for c in nivel:
            caminho = caminho.replace(c, '\\' + c)
    return f'ass=filename={caminho}'
