# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pillow", "opencv-python", "onnxruntime"]
# ///
"""O estilo Colagem (guias/odonto.md): de `projetos/<slug>/colagem.json` saem as cenas de fotos rasgadas (uma por plano
de Insert tela cheia, na duração exata dele), o gancho com o texto atrás do ator, os textos sobre ele e os sons.

    uv run ferramentas/colagem.py <slug>                    monta tudo e liga na edição (depois: render.py <slug>)
    uv run ferramentas/colagem.py <slug> --quadro p4 2.5    só um quadro da cena, para conferir o layout

Antes: a direção com os planos e um render (os tempos vêm do `planos.json` e do `palavras.json` da última versão).
Mudou cortes ou direção: render, colagem, render. O formato do `colagem.json`: etapas/16-colagem.md.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
import tratar  # noqa: E402  (o recorte do ator)
from base import MAC, RAIZ, ler, pasta  # noqa: E402

W, H, FPS = 1080, 1920, 24
ENTRA, SAI = 0.30, 0.26  # s do papel rasgando na chegada da cena e na volta para o ator
FONTE = '/System/Library/Fonts/Supplemental/Impact.ttf' if MAC else 'C:/Windows/Fonts/impact.ttf'
TELA_TODA = '7e1a70da01'  # o preset "Tela toda" da biblioteca
# as cores da marca: o destaque é sempre o verde (nunca laranja)
CORES = {'creme': ((255, 246, 226), (222, 200, 156)), 'verde': ((128, 232, 190), (40, 150, 112))}
VERDE, VERDE_ESCURO = (61, 180, 137), (30, 135, 98)
sorte = np.random.default_rng(7)


def fonte(tam):
    return ImageFont.truetype(FONTE, int(tam))


# ---------------------------------------------------------------- as peças

def papel():
    grao = sorte.normal(0, 7, (H, W))
    mancha = np.array(Image.fromarray((sorte.random((48, 27)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32)
    base = np.array([24, 19, 16], np.float32) + ((mancha - 128) / 128 * 9 + grao)[..., None]
    return Image.fromarray(np.clip(base, 0, 255).astype(np.uint8)).convert('RGBA')


def rasgada(w, h, folga=16, passo=22):
    """Os pontos de um retângulo com a borda irregular de papel rasgado."""
    def lado(a, b):
        n = max(int(math.dist(a, b) / passo), 2)
        nx, ny = (b[1] - a[1]) / math.dist(a, b), (a[0] - b[0]) / math.dist(a, b)
        for i in range(n):
            t = i / n
            d = sorte.uniform(-folga, folga * .4) if i else 0
            yield (a[0] + (b[0] - a[0]) * t + nx * d, a[1] + (b[1] - a[1]) * t + ny * d)
    c = [(folga, folga), (w - folga, folga), (w - folga, h - folga), (folga, h - folga)]
    return [p for i in range(4) for p in lado(c[i], c[(i + 1) % 4])]


def com_sombra(peca):
    m = 50
    s = Image.new('RGBA', (peca.width + 2 * m, peca.height + 2 * m), (0, 0, 0, 0))
    s.paste((0, 0, 0, 185), (m + 12, m + 26), peca.getchannel('A'))
    s = s.filter(ImageFilter.GaussianBlur(20))
    s.alpha_composite(peca, (m, m))
    return s


def recorte_da_imagem(arq, caixa):
    im = Image.open(arq).convert('RGB')
    iw, ih = im.size
    return im.crop((int(caixa[0] * iw), int(caixa[1] * ih), int(caixa[2] * iw), int(caixa[3] * ih)))


def foto(arq, caixa, largura, giro):
    """Um recorte de uma imagem como foto rasgada: a borda creme do papel, o tom quente e a sombra."""
    im = recorte_da_imagem(arq, caixa)
    h = int(largura * im.height / im.width)
    im = im.resize((largura, h), Image.LANCZOS)
    x = np.array(im, np.float32) * np.array([1.07, .99, .9])
    x = (x - 128) * 1.1 + 128 + sorte.normal(0, 5, x.shape[:2])[..., None]
    im = Image.fromarray(np.clip(x, 0, 255).astype(np.uint8))
    b = 22
    folha = Image.new('RGBA', (largura + 2 * b, h + 2 * b), (232, 224, 208, 255))
    folha.paste(im, (b, b))
    m = Image.new('L', folha.size, 0)
    ImageDraw.Draw(m).polygon(rasgada(*folha.size, 11), fill=255)
    folha.putalpha(m)
    return com_sombra(folha.rotate(giro, expand=True, resample=Image.BICUBIC))


def cartao(arq, caixa, numero, linhas):
    """Um tópico numa tira de papel rasgado: a foto, o número e o nome."""
    folha = Image.new('RGBA', (990, 350), (236, 227, 208, 255))
    im = recorte_da_imagem(arq, caixa)
    lado = max(300 / im.width, 300 / im.height)
    im = im.resize((int(im.width * lado) + 1, int(im.height * lado) + 1), Image.LANCZOS)
    folha.paste(im.crop(((im.width - 300) // 2, (im.height - 300) // 2, (im.width + 300) // 2, (im.height + 300) // 2)), (25, 25))
    d = ImageDraw.Draw(folha)
    d.text((420, 178), numero, font=fonte(230), fill=VERDE_ESCURO, anchor='mm')
    for k, t in enumerate(linhas):
        d.text((530, 175 + (k - (len(linhas) - 1) / 2) * 96), t, font=fonte(76), fill=(24, 19, 16), anchor='lm')
    m = Image.new('L', folha.size, 0)
    ImageDraw.Draw(m).polygon(rasgada(*folha.size, 12), fill=255)
    folha.putalpha(m)
    return com_sombra(folha.rotate(float(sorte.uniform(-2.5, 2.5)), expand=True, resample=Image.BICUBIC))


def fita(giro=-30, w=250, h=78):
    x = np.array(Image.new('RGBA', (w, h), (214, 190, 142, 205)), np.float32)
    x[..., :3] += sorte.normal(0, 9, (h, w))[..., None]
    f = Image.fromarray(np.clip(x, 0, 255).astype(np.uint8), 'RGBA')
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).polygon(rasgada(w, h, 7, 12), fill=215)
    f.putalpha(m)
    return com_sombra(f.rotate(giro, expand=True, resample=Image.BICUBIC))


def rabisco(tipo, s=1.1):
    """`raios`, `seta` ou `espiral`, em branco."""
    t = Image.new('RGBA', (360, 360), (0, 0, 0, 0))
    d, cx, cy, branco = ImageDraw.Draw(t), 180, 180, (240, 235, 222, 235)
    if tipo == 'raios':
        for a in (-70, -35, 0):
            r = math.radians(a)
            d.line([(cx + math.cos(r) * 30 * s, cy + math.sin(r) * 30 * s), (cx + math.cos(r) * 92 * s, cy + math.sin(r) * 92 * s)],
                   fill=branco, width=8)
    elif tipo == 'seta':
        d.arc([cx - 90 * s, cy - 60 * s, cx + 90 * s, cy + 100 * s], 195, 335, fill=branco, width=8)
        fx, fy = cx + 82 * s, cy - 14 * s
        d.line([(fx - 40, fy - 8), (fx, fy), (fx + 2, fy - 44)], fill=branco, width=8, joint='curve')
    else:
        pts = [(cx + math.cos(a) * (70 + 14 * math.sin(5 * a)) * s + a * .05, cy + math.sin(a) * (44 + 10 * math.cos(7 * a)) * s)
               for a in np.linspace(0, 6 * math.pi, 400)]
        d.line(pts, fill=branco, width=5, joint='curve')
    return t


def letreiro(texto, tam, cor, largura=990, sombra=(10, 7, (0, 0, 0, 240), 0)):
    """O texto em Impact, em degradê (`creme` ou `verde`), com sombra; encolhe para caber em `largura`."""
    desfoque, borda, tinta, cai = sombra
    if fonte(tam).getlength(texto) > largura:
        tam = int(tam * largura / fonte(tam).getlength(texto))
    f = fonte(tam)
    w, h = int(f.getlength(texto)) + 90, int(tam * 1.5)
    base = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(base).text((w // 2, h // 2 + cai), texto, font=f, fill=tinta, anchor='mm', stroke_width=borda, stroke_fill=tinta)
    base = base.filter(ImageFilter.GaussianBlur(desfoque))
    m = Image.new('L', (w, h), 0)
    ImageDraw.Draw(m).text((w // 2, h // 2), texto, font=f, fill=255, anchor='mm')
    alto, baixo = (np.array(c, np.float32) for c in CORES[cor])
    t = np.clip((np.arange(h) - (h - tam) / 2) / tam, 0, 1)[:, None, None]
    base.paste(Image.fromarray(np.broadcast_to(alto + (baixo - alto) * t, (h, w, 3)).astype(np.uint8)), (0, 0), m)
    return base


def curva(pontos):
    p = [pontos[0], *pontos, pontos[-1]]
    return [tuple(.5 * ((2 * p[i][k]) + (-p[i - 1][k] + p[i + 1][k]) * t
                        + (2 * p[i - 1][k] - 5 * p[i][k] + 4 * p[i + 1][k] - p[i + 2][k]) * t * t
                        + (-p[i - 1][k] + 3 * p[i][k] - 3 * p[i + 1][k] + p[i + 2][k]) * t ** 3) for k in (0, 1))
            for i in range(1, len(p) - 2) for t in np.linspace(0, 1, 120)]


def desenhar_linha(tela, pts, parte):
    """A linha pontilhada verde que se desenha."""
    n = int(len(pts) * parte)
    if n < 2:
        return
    camada = Image.new('RGBA', tela.size, (0, 0, 0, 0))
    d, andado, liga = ImageDraw.Draw(camada), 0.0, True
    for a, b in zip(pts[:n], pts[1:n]):
        andado += math.dist(a, b)
        if andado > 24:
            andado, liga = 0.0, not liga
        if liga:
            d.line([a, b], fill=(*VERDE, 255), width=8)
    if parte < 1:
        x, y = pts[n - 1]
        d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=(210, 248, 232, 255))
    tela.alpha_composite(camada.filter(ImageFilter.GaussianBlur(13)))
    tela.alpha_composite(camada)


# ---------------------------------------------------------------- os movimentos que imitam a fala

def volta(t):
    """Chegada que passa um pouco e assenta."""
    t = min(max(t, 0), 1) - 1
    return 1 + t * t * (2.7 * t + 1.7)


def pulso(d, dur):
    return math.sin(math.pi * d / dur) if 0 <= d < dur else 0.0


def gesto(tipo, d):
    """O que uma foto faz d segundos depois da palavra do gesto: (dx, dy, giro, achatar)."""
    if d < 0:
        return 0.0, 0.0, 0.0, 1.0
    if tipo == 'encaixe':  # desliza e trava no lugar
        return -90 * math.exp(-d * 6) * math.cos(d * 16), 0.0, 0.0, 1.0
    if tipo == 'balanca':  # pende para um lado e para o outro
        d -= .15
        return 0.0, 0.0, (7.5 * math.sin(d / .6 * math.pi) * math.exp(-max(d - 1.2, 0) * 5) if d >= 0 else 0.0), 1.0
    if tipo == 'folhas':  # folhas virando, no tique-taque
        return 0.0, 0.0, 0.0, 1 - .28 * pulso(d % .35, .22) if d < 1.4 else 1.0
    if tipo == 'tombar':  # a cabeça tomba de cansaço
        f = min(max((d - .2) / 1.1, 0), 1)
        f = f * f * (3 - 2 * f)
        return 0.0, 34 * f, -9 * f, 1.0
    if tipo == 'vaivem':  # vai para a frente e para trás duas vezes
        return 70 * math.sin(4 * math.pi * d / 1.4) * pulso(d, 1.4), 0.0, 0.0, 1.0
    raise SystemExit(f'Gesto desconhecido: {tipo} (encaixe, balanca, folhas, tombar, vaivem)')


def luz(tela, x, d):
    """Os brilhos por cima das fotos: `toque` (um aparelho que apita em x, y) e `scan` (a linha de escaneamento)."""
    camada = Image.new('RGBA', tela.size, (0, 0, 0, 0))
    p = ImageDraw.Draw(camada)
    if x['tipo'] == 'toque' and 0 <= d < 1.1:
        cx, cy = x['x'], x['y']
        for k in range(3):
            r = (d - k * .18) / .6
            if 0 <= r < 1:
                raio = 60 + 190 * r
                p.ellipse([cx - raio, cy - raio, cx + raio, cy + raio], outline=(150, 255, 215, int(235 * (1 - r))), width=10)
        p.ellipse([cx - 55, cy - 88, cx + 57, cy + 87], fill=(150, 255, 215, int(120 * pulso(d, 1.1))))
    elif x['tipo'] == 'scan' and 0 <= d < 1.4:
        cx = 150 + 780 * (0.5 - 0.5 * math.cos(2 * math.pi * d / 1.4))
        y0, y1 = x.get('y0', 790), x.get('y1', 1500)
        for larg, a in ((90, 34), (34, 80), (7, 235)):
            p.rectangle([cx - larg / 2, y0, cx + larg / 2, y1], fill=(170, 255, 225, a))
    else:
        return
    tela.alpha_composite(camada.filter(ImageFilter.GaussianBlur(5)))


def por(tela, sp, cx, cy, escala=1.0, giro=0.0, alfa=1.0, achatar=1.0):
    if abs(escala - 1) > .002:
        sp = sp.resize((max(int(sp.width * escala), 1), max(int(sp.height * escala), 1)), Image.BILINEAR)
    if achatar < .995:
        sp = sp.resize((sp.width, max(int(sp.height * achatar), 1)), Image.BILINEAR)
    if abs(giro) > .05:
        sp = sp.rotate(giro, expand=True, resample=Image.BICUBIC)
    if alfa < .995:
        sp = sp.copy()
        sp.putalpha(sp.getchannel('A').point(lambda v: int(v * max(alfa, 0))))
    x, y = int(cx - sp.width / 2), int(cy - sp.height / 2)
    corte = (max(-x, 0), max(-y, 0), min(W - x, sp.width), min(H - y, sp.height))
    if corte[2] > corte[0] and corte[3] > corte[1]:
        tela.alpha_composite(sp.crop(corte), (max(x, 0), max(y, 0)))


# ---------------------------------------------------------------- uma cena

PECAS = ('foto', 'fita', 'risco', 'cartao', 'texto')


def tipo_da_peca(x):
    t = next((k for k in PECAS if k in x), None)
    if t is None or 'em' not in x:
        raise SystemExit(f'Peça sem tipo ({", ".join(PECAS)}) ou sem a palavra ("em"): {x}')
    return t


def preparar_cena(spec, imagens: Path):
    """Os sprites de uma cena, feitos uma vez."""
    pecas = []
    for x in spec['pecas']:
        t = tipo_da_peca(x)
        if t in ('foto', 'cartao'):
            arq = imagens / x[t]
            if not arq.suffix:
                arq = arq.with_suffix('.png')
            if not arq.is_file():
                raise SystemExit(f'Imagem não encontrada: {arq}')
        if t == 'foto':
            sp = foto(arq, x.get('corte', [0, 0, 1, 1]), x.get('largura', 900), x.get('giro', 0))
        elif t == 'cartao':
            sp = cartao(arq, x.get('corte', [0, 0, 1, 1]), str(x['numero']), x['linhas'])
        elif t == 'fita':
            sp = fita(x['fita'])
        elif t == 'risco':
            sp = rabisco(x['risco'], x.get('tamanho', 1.1))
        else:
            sp = letreiro(x['texto'], x['tam'], x.get('cor', 'creme'))
        pecas.append((t, sp, x))
    linha = spec.get('linha')
    return {'pecas': pecas, 'linha': linha, 'curva': curva([tuple(p) for p in linha['pontos']]) if linha else None,
            'luzes': spec.get('luzes') or [], 'papel': papel()}


def quando_da_peca(cena, x):
    return max(cena['quando'](x['em']) + x.get('depois', 0), 0)


def desenhar(cena, t):
    """A cena no instante t (s desde o começo do plano)."""
    tela = cena['papel'].copy()
    textos, linha_feita, i = [], False, -1
    for tipo, sp, x in cena['pecas']:
        ini = quando_da_peca(cena, x)
        i += 1
        if tipo == 'texto':
            textos.append((sp, x, ini))
            continue
        if tipo not in ('foto', 'cartao') and not linha_feita and cena['linha']:  # a linha passa sobre as fotos já postas
            linha_feita = True
            desenhar_linha(tela, cena['curva'], min(max((t - cena['quando'](cena['linha']['em'])) / .7, 0), 1))
        d = t - ini
        if d < 0:
            continue
        px, py = x.get('x', W / 2), x['y']
        if tipo in ('foto', 'cartao'):  # cai de perto da câmera e assenta
            f = volta(d / .32)
            g = x.get('gesto')
            dx, dy, gr, ach = gesto(g['tipo'], t - cena['quando'](g['em'])) if g else (0.0, 0.0, 0.0, 1.0)
            por(tela, sp, px + dx, py - 130 * (1 - f) + dy, 1 + .45 * (1 - f), (14 if i % 2 else -14) * (1 - f) + gr, min(d / .09, 1), ach)
        elif tipo == 'fita':
            f = volta(d / .22)
            por(tela, sp, px, py, 1 + .5 * (1 - f), 0, min(d / .08, 1))
        else:  # o rabisco treme como desenho quadro a quadro
            passo = int(d * 7)
            por(tela, sp, px + (passo % 3 - 1) * 3, py + ((passo + 1) % 3 - 1) * 3, .75 + .25 * volta(d / .25), (passo % 2) * 2.2 - 1.1,
                min(d / .12, 1))
    for x in cena['luzes']:
        luz(tela, x, t - cena['quando'](x['em']) - x.get('depois', 0))
    for sp, x, ini in textos:
        d = t - ini
        if d >= 0:
            f = volta(d / .22)
            q = sp if d > .1 else sp.filter(ImageFilter.GaussianBlur(14 * (1 - d / .1)))
            por(tela, q, x.get('x', W / 2), x['y'], 1 + .35 * (1 - f), 0, min(d / .08, 1))
    z = 1 + .055 * min(max(t / max(cena['dur'], 1), 0), 1)  # a câmera se aproxima devagar
    cw, ch = W / z, H / z
    return tela.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))


RASGO = [(x, int(np.random.default_rng(3 + x).uniform(0, 46))) for x in range(0, W + 36, 36)]


def passagem(velha, nova, f):
    """A imagem nova sobe rasgando por cima da velha (f de 0 a 1)."""
    f = 1 - (1 - min(max(f, 0), 1)) ** 2
    topo = int((H + 80) * (1 - f)) - 60
    m = Image.new('L', (W, H), 0)
    ImageDraw.Draw(m).polygon([(x, topo + y) for x, y in RASGO] + [(W, H + 80), (0, H + 80)], fill=255)
    borda = Image.new('L', (W, H), 0)
    ImageDraw.Draw(borda).polygon([(x, topo + y - 30) for x, y in RASGO] + [(W, H + 80), (0, H + 80)], fill=255)
    q = velha.copy()
    q.paste((232, 224, 208, 255), (0, 0), borda)
    q.paste(nova, (0, 0), m)
    return q


# ---------------------------------------------------------------- o gancho: o texto gigante atrás do ator

_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
VINHETA = (1 - 0.22 * np.clip((((_xx - W / 2) / (W * .75)) ** 2 + ((_yy - H / 2) / (H * .65)) ** 2) - .35, 0, 1))[..., None]


def quadros_do_ator(video: Path, ini: float, n: int):
    """n quadros do vídeo a partir de `ini` (a FPS), cada um com o recorte do ator: (rgb 0–1, alfa)."""
    aquece = min(24, int(ini * FPS))
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{ini - aquece / FPS:.4f}', '-i', str(video), '-vf', f'fps={FPS},scale={W}:{H}',
                           '-frames:v', str(n + aquece), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)
    recorte = tratar.Recorte()
    k = 0
    while len(cru := ff.stdout.read(W * H * 3)) == W * H * 3:
        x = np.frombuffer(cru, np.uint8).reshape(H, W, 3).astype(np.float32) / 255
        alfa = recorte(x)
        if k >= aquece:
            yield x, alfa
        k += 1


def preparar_gancho(spec, quando):
    linhas = []
    for x in spec['linhas']:
        sp = letreiro(x['texto'], x['tam'], x.get('cor', 'creme'), W - 50, (18, 8, (20, 12, 8, 190), 14))
        linhas.append((sp, x, max(quando(x['em']) - .05, 0), x.get('bloco', 1)))
    comeco = {b: min(t for _, _, t, bl in linhas if bl == b) for b in {bl for *_, bl in linhas}}
    tremor = max(quando(spec['tremor']) - .05, 0) if spec.get('tremor') else None
    return linhas, comeco, tremor


def compor_gancho(x, alfa, t, linhas, comeco, tremor):
    """Fundo (escurecido atrás das letras) → as linhas do bloco atual → o ator recortado por cima."""
    blocos = sorted(comeco, key=comeco.get)
    atual = max((b for b in blocos if comeco[b] <= t), key=comeco.get, default=blocos[0])
    forca = min(max((t - 0.05) / .3, 0), 1)
    sombra = 1 - 0.38 * forca * np.clip((1250 - _yy) / 500, 0, 1)[..., None]
    for b in blocos[1:]:  # o suspense: o fundo afunda um instante antes de cada bloco seguinte
        s = min(max((t - (comeco[b] - .65)) / .65, 0), 1) * (1 - min(max((t - comeco[b]) / .25, 0), 1))
        sombra = sombra * (1 - 0.3 * s)
    tela = Image.fromarray((np.clip(x * sombra, 0, 1) * 255).astype(np.uint8)).convert('RGBA')
    for sp, linha, ini, bloco in linhas:
        d = t - ini
        if d < 0 or bloco != atual:
            continue
        e = 1 + .5 * (1 - volta(d / .24))
        q = sp.resize((int(sp.width * e), int(sp.height * e)), Image.BILINEAR) if abs(e - 1) > .003 else sp
        if d < .1:
            q = q.filter(ImageFilter.GaussianBlur(16 * (1 - d / .1)))
        por(tela, q, W / 2, linha['y'], 1.0, 0, min(d / .07, 1))
    atras = np.asarray(tela.convert('RGB'), np.float32) / 255
    a = alfa[..., None]
    saida = (x * a + atras * (1 - a)) * VINHETA
    if tremor is not None and 0 <= t - tremor < .28:
        d = t - tremor
        f = math.exp(-d * 12)
        saida = np.roll(saida, (int(14 * f * math.cos(d * 70)), int(18 * f * math.sin(d * 90))), axis=(0, 1))
    return Image.fromarray((np.clip(saida, 0, 1) * 255 + .5).astype(np.uint8))


# ---------------------------------------------------------------- a montagem

def gravador(destino: Path):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', str(destino)],
                            stdin=subprocess.PIPE)


def fechar(ff):
    ff.stdin.close()
    if ff.wait():
        raise SystemExit('ffmpeg (colagem) falhou')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slug')
    ap.add_argument('--quadro', nargs=2, metavar=('PLANO', 'SEGUNDOS'))
    a = ap.parse_args()
    p = pasta(a.slug)
    arq_spec = p / 'colagem.json'
    if not arq_spec.is_file():
        raise SystemExit(f'Falta {arq_spec} (o formato: etapas/16-colagem.md).')
    spec = json.loads(arq_spec.read_text(encoding='utf-8'))
    versoes = sorted((p / 'versoes').glob('v*/planos.json'), key=lambda x: int(x.parent.name[1:]))
    if not versoes:
        raise SystemExit('Renderize o projeto uma vez antes: os tempos vêm do planos.json.')
    versao = versoes[-1].parent
    planos = json.loads((versao / 'planos.json').read_text(encoding='utf-8'))
    palavras = json.loads((versao / 'palavras.json').read_text(encoding='utf-8'))
    palavras = palavras if isinstance(palavras, list) else palavras['palavras']
    no_video = {x['id']: x['ini'] for x in palavras}

    def instante(w):
        if w not in no_video:
            raise SystemExit(f'A palavra {w} não está no vídeo (cortada?).')
        return no_video[w]

    edicao = ler(a.slug)
    clipes = edicao['timeline']['V1']
    bruto = p / next(f for f in edicao['fontes'] if f.get('papel', 'bruto') == 'bruto')['arquivo']
    imagens = p / spec.get('imagens', 'apoio/imagens-ia')
    cenas, gancho = spec['cenas'], spec.get('gancho')
    ids = [x['id'] for x in planos]
    meus = {*cenas, *([gancho['plano']] if gancho else [])}
    pedidos = {x.get('plano') for x in (edicao.get('inserts') or {}).get('pedidos') or []}
    for pid in meus:
        if pid not in ids or pid not in pedidos:
            raise SystemExit(f'O plano {pid} precisa existir na direção como Insert tela cheia (e ter um render depois disso).')

    def do_ator(t):
        """O quadro do ator no instante t do vídeo (para o papel rasgar por cima ou revelar)."""
        ac = 0.0
        for c in clipes:
            d = c['fim'] - c['inicio']
            if t < ac + d:
                break
            ac += d
        cru = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f"{c['inicio'] + max(t - ac, 0):.3f}", '-i', str(bruto), '-frames:v', '1',
                              '-vf', f'scale={W}:{H}', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
        return Image.frombytes('RGB', (W, H), cru).convert('RGBA')

    def cena_do_plano(plano):
        c = preparar_cena(cenas[plano['id']], imagens)
        c.update(dur=plano['fim'] - plano['ini'], quando=lambda w, ini=plano['ini']: instante(w) - ini)
        return c

    saida = p / '.cache' / 'colagem'
    saida.mkdir(parents=True, exist_ok=True)

    if a.quadro:
        plano = next((x for x in planos if x['id'] == a.quadro[0]), None)
        if plano is None or plano['id'] not in cenas:
            raise SystemExit(f'Cena não encontrada: {a.quadro[0]}')
        destino = saida / f"{plano['id']}.jpg"
        desenhar(cena_do_plano(plano), float(a.quadro[1])).convert('RGB').save(destino, quality=92)
        print(destino)
        return

    def rodar(*args):
        r = subprocess.run(['uv', 'run', *args], capture_output=True, text=True, encoding='utf-8', cwd=RAIZ)
        if r.returncode:
            raise SystemExit(r.stderr[-2000:])
        return r.stdout.strip()

    def ligar(pid, arq, nome):
        bid = rodar('ferramentas/banco.py', 'adicionar', str(arq), '--nome', f'{a.slug} {nome} {pid}', '--descricao', 'Cena de colagem',
                    '--projeto', a.slug).splitlines()[-1].strip()
        rodar('ferramentas/inserts.py', 'ligar', a.slug, pid, bid)
        print(f'{pid}: {nome} → {bid}', flush=True)

    ultimo = {}
    for k, plano in enumerate(planos):
        pid = plano['id']
        if pid not in meus:
            continue
        ini, dur = plano['ini'], plano['fim'] - plano['ini']
        n = int(math.ceil(dur * FPS)) + 4
        arq = saida / f'{pid}.mp4'
        ff = gravador(arq)
        if gancho and pid == gancho['plano']:
            partes = preparar_gancho(gancho, lambda w, ini=ini: instante(w) - ini)
            for q_n, (x, alfa) in enumerate(quadros_do_ator(bruto, clipes[0]['inicio'] + ini, n)):
                q = compor_gancho(x, alfa, q_n / FPS, *partes)
                if q_n / FPS <= dur:
                    ultimo[pid] = q.convert('RGBA')
                ff.stdin.write(q.tobytes())
            fechar(ff)
            ligar(pid, arq, 'gancho')
            continue
        c = cena_do_plano(plano)
        antes = ultimo.get(planos[k - 1]['id']) if k else None
        if antes is None and k:
            antes = do_ator(ini - 0.05)
        depois = do_ator(plano['fim'] + 0.02) if k + 1 < len(planos) and planos[k + 1]['id'] not in meus else None
        for q_n in range(n):
            t = q_n / FPS
            q = desenhar(c, t)
            if antes is not None and t < ENTRA:
                q = passagem(antes, q, t / ENTRA)
            if depois is not None and t > dur - SAI:
                q = passagem(q, depois, (t - (dur - SAI)) / SAI)
            ff.stdin.write(q.convert('RGB').tobytes())
        fechar(ff)
        ultimo[pid] = desenhar(c, dur)
        ligar(pid, arq, 'colagem')

    escrever_edicao(p, ler(a.slug), spec, planos, palavras, meus)


def escrever_edicao(p: Path, edicao: dict, spec: dict, planos: list[dict], palavras: list[dict], meus: set) -> None:
    """Os textos sobre o ator, a legenda fora das cenas e todos os sons."""
    no_video = {x['id']: x['ini'] for x in palavras}
    gancho = spec.get('gancho')
    legenda = edicao['legenda']
    legenda['estilo'] = 'destaque'
    herois = list(spec.get('sobre_o_ator') or [])
    for plano in planos:  # nas cenas, um bloco vazio tira a legenda comum (a cena já diz)
        if plano['id'] not in meus:
            continue
        dentro = [x for x in palavras if plano['ini'] - 0.1 <= x['ini'] < plano['fim'] - 0.05]
        if dentro:
            herois.append({'ini': dentro[0]['id'], 'fim': dentro[-1]['id'], 'sobra': 0.05, 'linhas': []})
    legenda['heroi'] = herois
    legenda['titulos'] = []

    sons = []

    def som(nome, t, ganho, dur=None, do_comeco=False):
        """No instante t do vídeo, preso à última palavra que começou até ali."""
        x = ([w for w in palavras if w['ini'] <= t + 1e-3] or palavras[:1])[-1]
        sons.append({'em': x['id'], 'depois': round(t - x['ini'] + 0.1, 3), 'som': nome, 'ganho': ganho, 'so_som': True,
                     **({'dur': dur} if dur else {}), **({'do_comeco': True} if do_comeco else {})})

    # os padrões: a página virando em cada troca, e o som que cada peça pede
    ganhos = {'impact-soft': 0.10,'impact-03': 0.3, 'paper2': 0.22, 'paper-sfx': 0.22, 'paper-close-sfx': 0.22}
    for k, plano in enumerate(planos):
        troca_de_cena = plano['id'] in spec['cenas'] or (k and planos[k - 1]['id'] in spec['cenas'])
        if k and troca_de_cena:
            som('page-turn', plano['ini'] + (0.12 if plano['id'] in meus else -0.12), 0.4)
        for x in spec['cenas'].get(plano['id'], {}).get('pecas', []):
            tipo = tipo_da_peca(x)
            nome = x.get('som', {'foto': 'paper2', 'cartao': 'impact-03'}.get(tipo))
            if nome:
                t = plano['ini'] + max(no_video[x['em']] - plano['ini'] + x.get('depois', 0), 0) + 0.18
                som(nome, t, x.get('ganho', ganhos.get(nome, 0.22)), 0.7 if nome == 'impact-03' else None)
    for x in [*(spec.get('sons') or []), *((gancho or {}).get('sons') or [])]:
        som(x['som'], no_video[x['em']] + x.get('depois', 0), x.get('ganho', 0.35), x.get('dur'), x.get('do_comeco', False))
    legenda['flashes'] = sons
    for x in (edicao.get('inserts') or {}).get('pedidos') or []:
        if x.get('plano') in meus:
            x['legenda_y'] = 0.8
            x['enriquecimento'] = {**(x.get('enriquecimento') or {}), 'preset': TELA_TODA}
    (p / 'edicao.json').write_text(json.dumps(edicao, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{len(meus)} cenas, {len(sons)} sons; textos e legenda atualizados. Renderize.')


if __name__ == '__main__':
    main()
