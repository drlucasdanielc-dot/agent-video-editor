# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pillow", "opencv-python", "fonttools[woff]", "onnxruntime-directml; sys_platform == 'win32'", "onnxruntime; sys_platform != 'win32'"]
# ///
"""O estilo Dramático (etapas/19-dramatico.md): cada plano de Insert tela cheia do `dramatico.json` vira uma cena com o
ator recortado, textos presos às palavras, a passagem de entrada e os sons.

    uv run ferramentas/dramatico.py <slug>                          gera as cenas, liga nos planos e põe os sons
    uv run ferramentas/dramatico.py <slug> --quadro <plano> <s>     só um quadro, para conferir

Antes: a direção aplicada e um render. Mudou cortes ou direção: render → dramatico → render.
"""
import argparse
import json
import math
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from base import BIBLIOTECA, MAC, RAIZ, ler, pasta  # noqa: E402
from cenas import TELA_TODA  # noqa: E402

W, H, FPS, MARGEM = 1080, 1920, 30, 60
VERDE, CLARO, BRANCO, NOITE = (64, 177, 135), (143, 224, 190), (255, 255, 255), (9, 22, 42)
ENTRADA = {'close': 'clarao', 'numero': 'clarao', 'fecho': 'clarao', 'pb': 'particulas'}

# onde ele fica em cada cena (zoom, topo da cabeça e centro, em fração do quadro) e onde o texto se empilha
CENAS = {
    'gancho': {'quadro': (1.28, .17, .37), 'coluna': (.80, .15, .38)},
    'atras': {'quadro': (1.05, .28, .5), 'coluna': (.5, .215, .96)},
    'close': {'quadro': (1.55, .08, .3), 'coluna': (.74, .28, .46)},
    'numero': {'quadro': (1.0, .47, .5), 'coluna': (.5, .15, .94)},
    'pb': {'quadro': (1.12, .22, .5), 'coluna': None},
    'fecho': {'quadro': (1.04, .2, .5), 'coluna': None},
}
ESTILOS = {'grossa': (150, BRANCO), 'verde': (170, VERDE), 'vazada': (130, BRANCO), 'mao': (80, CLARO), 'numero': (330, VERDE)}
SONS_DA_CENA = {'gancho': [('impact-deep', .04, .5)], 'atras': [('whoosh-suave', .05, .7)],
                'close': [('riser-short2', -.9, .35), ('cinematic-hit-1', 0, .5)], 'numero': [('swoosh-02', 0, .5)],
                'pb': [('deep-long-whoosh', -.1, .65)], 'fecho': [('cinematic-hit-2', 0, .45)]}
SONS_DA_LINHA = {'numero': ('impact-boom', .6), 'grossa': ('ui-pop-02', .4), 'verde': ('impact-soft', .5)}


# ---------------------------------------------------------------- conferências

def validar(spec: dict, planos: list[dict], pedidos: set, palavras: list[dict]) -> None:
    cenas = spec.get('cenas') or {}
    if not cenas:
        raise SystemExit('dramatico.json vazio: diga as cenas (etapas/19-dramatico.md).')
    no_video = {x['id'] for x in palavras}
    for pid, c in cenas.items():
        if c.get('cena') not in CENAS:
            raise SystemExit(f'{pid}: cena desconhecida {c.get("cena")} (há: {", ".join(CENAS)}).')
        if pid not in pedidos or pid not in {x['id'] for x in planos}:
            raise SystemExit(f'O plano {pid} precisa existir na direção como Insert tela cheia (e ter um render depois disso).')
        linhas = c.get('linhas') or []
        if CENAS[c['cena']]['coluna'] and not linhas:
            raise SystemExit(f'{pid}: a cena {c["cena"]} pede "linhas".')
        for x in linhas:
            if not str(x.get('texto') or '').strip():
                raise SystemExit(f'{pid}: linha sem texto.')
            if x.get('em') not in no_video:
                raise SystemExit(f'{pid}: a palavra {x.get("em")} não está no vídeo (cortada?).')
            if x.get('estilo', 'grossa') not in ESTILOS:
                raise SystemExit(f'{pid}: estilo de linha desconhecido {x["estilo"]} (há: {", ".join(ESTILOS)}).')


def posicao(mascara: np.ndarray) -> tuple[float, float]:
    """(topo da cabeça, centro dela) pelo recorte; sem ninguém, o padrão."""
    cheias = np.flatnonzero((mascara > .5).sum(axis=1) > W * .02)
    if not len(cheias):
        return H * 0.2, W / 2
    topo = int(cheias[0])
    cabeca = np.nonzero(mascara[topo:topo + int(H * .12)] > .5)[1]
    return float(topo), float(cabeca.mean())


def enquadrar(cena: str, topo: float, cx: float) -> tuple[float, float, float]:
    """(zoom, dx, dy) que leva a cabeça ao lugar da cena, sem abrir buraco embaixo nem dos lados."""
    z, alvo_topo, alvo_cx = CENAS[cena]['quadro']
    dx = alvo_cx * W - (W / 2 + z * (cx - W / 2))
    dy = alvo_topo * H - (H + z * (topo - H))
    lado = W / 2 * (z - 1) + 10
    return z, float(np.clip(dx, -lado, lado)), float(max(dy, 0))


# ---------------------------------------------------------------- texto

def fonte(estilo: str, tam: int):
    if estilo == 'mao':
        return ImageFont.truetype('/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf' if MAC
                                  else 'C:/Windows/Fonts/segoescb.ttf', tam)
    ttf = BIBLIOTECA / 'marca' / 'jakarta.ttf'
    if not ttf.exists():
        from fontTools.ttLib import TTFont
        f = TTFont(BIBLIOTECA / 'marca' / 'jakarta.woff2')
        f.flavor = None
        f.save(ttf)
    f = ImageFont.truetype(str(ttf), tam)
    try:
        f.set_variation_by_axes([800])
    except OSError:
        pass
    return f


def ajustar(texto: str, estilo: str, tam: int, largura: float) -> Image.Image:
    """A linha em RGBA (com sombra, ou brilho no número), encolhida até caber na largura."""
    d = ImageDraw.Draw(Image.new('RGBA', (1, 1)))
    while True:
        f = fonte(estilo, tam)
        x0, y0, x1, y1 = d.textbbox((0, 0), texto, font=f, stroke_width=4)
        if x1 - x0 <= largura or tam <= 24:
            break
        tam = int(tam * .94)
    cor = ESTILOS[estilo][1]
    t = Image.new('RGBA', (x1 - x0 + 2 * MARGEM, y1 - y0 + 2 * MARGEM), (0, 0, 0, 0))
    pos = (MARGEM - x0, MARGEM - y0)
    if estilo == 'vazada':
        ImageDraw.Draw(t).text(pos, texto, font=f, fill=(0, 0, 0, 0), stroke_width=4, stroke_fill=cor)
    else:
        ImageDraw.Draw(t).text(pos, texto, font=f, fill=cor)
    brilho = estilo == 'numero'
    fundo = Image.new('RGBA', t.size, (VERDE if brilho else (0, 0, 0)) + (0,))
    a = t.getchannel('A').filter(ImageFilter.GaussianBlur(22 if brilho else 12))
    fundo.putalpha(a.point(lambda v: min(255, int(v * (1.7 if brilho else .9)))))
    fundo.alpha_composite(t)
    return fundo


def empilhar(cena: str, linhas: list[dict], quando) -> list[tuple]:
    """[(peça, cx, cy, instante na cena, estilo)], uma linha embaixo da outra."""
    coluna = CENAS[cena]['coluna']
    if not coluna:
        return []
    cx, y, largura = coluna
    y, pecas = y * H, []
    for x in linhas:
        estilo = x.get('estilo', 'grossa')
        tam = x.get('tam') or (250 if cena == 'atras' else ESTILOS[estilo][0])
        p = ajustar(x['texto'], estilo, tam, largura * W)
        alt = p.height - 2 * MARGEM
        pecas.append((p, cx * W, y + alt / 2, quando(x['em']) + x.get('depois', 0), estilo))
        y += alt + 30
    return pecas


def por(tela, peca, cx, cy, t, entra) -> None:
    """Entra de um pouco maior e desfocada até assentar."""
    k = min(max((t - entra) / .22, 0), 1)
    if k <= 0:
        return
    k = 1 - (1 - k) ** 3
    z = 1.18 - .18 * k
    p = peca.resize((int(peca.width * z), int(peca.height * z)), Image.BILINEAR)
    if k < 1:
        p = p.filter(ImageFilter.GaussianBlur(9 * (1 - k)))
        p.putalpha(p.getchannel('A').point(lambda v: int(v * k)))
    tela.alpha_composite(p, (int(cx - p.width / 2), int(cy - p.height / 2)))


def linhas_finas(tela, t, xs, ys) -> None:
    d = ImageDraw.Draw(tela)
    k = 1 - (1 - min(t / .45, 1)) ** 3
    for y in ys:
        d.line([(0, y), (W * k, y)], fill=(255, 255, 255, 90), width=2)
    for x in xs:
        d.line([(x, 0), (x, H * .6 * k)], fill=(255, 255, 255, 90), width=2)


# ---------------------------------------------------------------- imagem

DEGRADE = np.clip((np.linspace(0, 1, H) - .66) / .3, 0, 1)[:, None, None].astype(np.float32)
GRAOS = cv2.resize(np.random.default_rng(3).random((640, 360)).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)


def fundo_noite(x, pb=False, escuro=1.0):
    """O cenário dele bem desfocado e puxado para o azul escuro da marca."""
    p = cv2.resize(cv2.GaussianBlur(cv2.resize(x, (270, 480)), (0, 0), 5), (W, H))
    cinza = p.mean(axis=2, keepdims=True)
    if pb:
        return np.repeat(cinza * .2 * escuro, 3, axis=2).astype(np.float32)
    cor = np.array(NOITE, np.float32) / 255
    return ((cor * .55 + cinza * cor * 2.6) * escuro).astype(np.float32)


def mover(img, z, dx, dy):
    m = np.float32([[z, 0, (1 - z) * W / 2 + dx], [0, z, (1 - z) * H + dy]])
    return cv2.warpAffine(img, m, (W, H), flags=cv2.INTER_LINEAR)


def rgba(f):
    return Image.fromarray((np.clip(f, 0, 1) * 255).astype(np.uint8)).convert('RGBA')


def arr(tela):
    return np.asarray(tela.convert('RGB'), np.float32) / 255


def calor(x):
    return np.clip((x - .5) * 1.08 + .49, 0, 1) * np.array([1.02, 1.0, .97], np.float32)


def particulas(velha, nova, f):
    """A velha vira grão da esquerda para a direita; a nova aparece por trás."""
    onda = f * 1.9 - np.linspace(0, .9, W)[None, :]
    virou = (GRAOS < onda)[..., None]
    brilho = ((GRAOS < onda + .14) & (GRAOS >= onda) & (onda > 0))[..., None]
    return np.where(brilho, np.float32(1), np.where(virou, nova, velha)).astype(np.float32)


class Cena:
    def __init__(self, spec: dict, plano: dict, palavras: list[dict]):
        self.tipo, self.ini, self.dur = spec['cena'], plano['ini'], plano['fim'] - plano['ini']
        no_video = {x['id']: x['ini'] for x in palavras}
        self.palavras = [x for x in palavras if plano['ini'] - .1 <= x['ini'] < plano['fim']]
        self.pecas = empilhar(self.tipo, spec.get('linhas') or [], lambda w: max(no_video[w] - plano['ini'], 0))
        self.legendas: dict[str, Image.Image] = {}
        self.lugar = None

    def legenda(self, tela, t) -> None:
        """A legenda pequena, uma palavra por vez, no peito."""
        atual = [p for p in self.palavras if p['ini'] - self.ini <= t + .04 and t < p['fim'] - self.ini + .3]
        if not atual:
            return
        texto = atual[-1]['texto'].strip('.,?!').lower()
        if texto not in self.legendas:
            self.legendas[texto] = ajustar(texto, 'grossa', 66, W * .8)
        im = self.legendas[texto]
        tela.alpha_composite(im, (int(W / 2 - im.width / 2), 1330))

    def quadro(self, x: np.ndarray, a: np.ndarray, t: float) -> np.ndarray:
        """x: o quadro do ator (rgb 0–1); a: o recorte dele; t: segundos desde o começo do plano."""
        if self.lugar is None:  # a posição vem do 1º quadro e vale o plano todo (sem tremer)
            self.lugar = enquadrar(self.tipo, *posicao(a))
        z, dx, dy = self.lugar
        z += .03 * t / max(self.dur, .1) * (-1 if self.tipo == 'atras' else 1)
        fg, al = mover(x, z, dx, dy), mover(a, z, dx, dy)[..., None]
        pb = self.tipo in ('close', 'pb')
        if self.tipo == 'numero':
            fundo = np.zeros((H, W, 3), np.float32) + np.array(NOITE, np.float32) / 255 * .35
        else:
            fundo = fundo_noite(x, pb=pb, escuro=.8 if self.tipo == 'atras' else 1.15 if self.tipo == 'fecho' else 1.0)
        if self.tipo == 'atras':
            tela = rgba(fundo)
            for p, cx, cy, q, _ in self.pecas:
                por(tela, p, cx, cy, t, q)
            return (calor(fg) * al + arr(tela) * (1 - al)) * (1 - DEGRADE)
        if self.tipo == 'close':  # o contorno branco
            m = (al[..., 0] > .5).astype(np.uint8)
            linha = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19))).astype(np.float32)
            linha = cv2.GaussianBlur(linha, (0, 0), 1.4)[..., None]
            fundo = fundo * (1 - linha) + linha
        if self.tipo == 'pb':
            ator = np.clip((np.repeat(fg.mean(axis=2, keepdims=True), 3, axis=2) - .45) * 1.2 + .42, 0, 1)
        else:
            ator = calor(fg)
        tela = rgba((ator * al + fundo * (1 - al)) * (1 - DEGRADE))
        if self.tipo in ('gancho', 'close') and self.pecas:  # as linhas finas em volta do texto
            topo = min(cy - p.height / 2 + MARGEM for p, _, cy, _, _ in self.pecas) - 40
            base = max(cy + p.height / 2 - MARGEM for p, _, cy, _, _ in self.pecas) + 40
            linhas_finas(tela, t, [W * .97] if self.tipo == 'close' else [W * .63, W * .97], [topo, base])
        for p, cx, cy, q, _ in self.pecas:
            por(tela, p, cx, cy, t, q)
        if self.tipo in ('pb', 'fecho'):
            self.legenda(tela, t)
        saida = arr(tela)
        if self.tipo == 'numero':  # o tremor do impacto
            for p, _, _, q, estilo in self.pecas:
                if estilo == 'numero' and 0 <= t - q < .45:
                    forca = 34 * math.exp(-(t - q) * 9)
                    ex, ey = np.random.default_rng(int(t * FPS)).uniform(-1, 1, 2) * forca
                    saida = mover(saida, 1.05, ex, ey)
        return saida


# ---------------------------------------------------------------- o projeto

def trechos(clipes: list[dict], ini: float, n: int) -> list[tuple[float, int]]:
    """Os pedaços contínuos do bruto para n quadros a partir de `ini` (s do vídeo final): (instante no bruto, nº de quadros)."""
    out, antes, falta, t = [], 0.0, n, ini
    for c in clipes:
        d = c['fim'] - c['inicio']
        if falta and t < antes + d - .5 / FPS:
            q = min(falta, max(round((antes + d - t) * FPS), 1))
            out.append((round(c['inicio'] + t - antes, 4), q))
            falta, t = falta - q, t + q / FPS
        antes += d
    if falta:  # passou do fim: o último quadro se repete
        r, q = out[-1] if out else (clipes[-1]['fim'] - .05, 0)
        out[-1:] = [(r, q + falta)]
    return out


def ler_quadros(video: Path, clipes: list[dict], ini: float, n: int) -> np.ndarray:
    """n quadros do ator a partir do instante `ini` do vídeo final."""
    partes = []
    for r, q in trechos(clipes, max(ini, 0), n):
        vf = f'fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},tpad=stop=-1:stop_mode=clone'
        cru = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(r, 0):.4f}', '-i', str(video), '-vf', vf, '-frames:v', str(q),
                              '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
        partes.append(np.frombuffer(cru, np.uint8).reshape((q, H, W, 3)))
    return np.concatenate(partes)


def gravador(destino: Path):
    return subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                             '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', str(destino)],
                            stdin=subprocess.PIPE)


def sons_das_cenas(spec: dict, planos: list[dict], palavras: list[dict]) -> list[dict]:
    """Os sons presos à última palavra que começou até o instante (o formato de legenda.flashes com so_som)."""
    no_video = {x['id']: x['ini'] for x in palavras}
    sons = []

    def som(nome, t, ganho):
        t = max(t, 0)
        x = ([w for w in palavras if w['ini'] <= t + 1e-3] or palavras[:1])[-1]
        sons.append({'em': x['id'], 'depois': round(t - x['ini'] + 0.1, 3), 'som': nome, 'ganho': ganho, 'so_som': True, 'dramatico': True})

    for plano in planos:
        c = spec['cenas'].get(plano['id'])
        if not c:
            continue
        for nome, depois, ganho in SONS_DA_CENA[c['cena']]:
            som(nome, plano['ini'] + depois, ganho)
        for x in c.get('linhas') or []:
            efeito = SONS_DA_LINHA.get(x.get('estilo', 'grossa'))
            if efeito:
                som(efeito[0], max(no_video[x['em']] + x.get('depois', 0), plano['ini']), efeito[1])
    for x in spec.get('sons') or []:
        som(x['som'], no_video[x['em']] + x.get('depois', 0), x.get('ganho', .35))
    return sons


def escrever_edicao(p: Path, edicao: dict, spec: dict, planos: list[dict], palavras: list[dict]) -> None:
    """A legenda comum sai nas cenas (elas já dizem), os sons entram e os planos usam a tela toda."""
    legenda = edicao['legenda']
    herois = [h for h in legenda.get('heroi') or [] if not h.get('dramatico')]
    for plano in planos:
        if plano['id'] not in spec['cenas']:
            continue
        dentro = [x for x in palavras if plano['ini'] - 0.1 <= x['ini'] < plano['fim'] - 0.05]
        if dentro:
            herois.append({'ini': dentro[0]['id'], 'fim': dentro[-1]['id'], 'sobra': 0.05, 'linhas': [], 'dramatico': True})
    legenda['heroi'] = herois
    legenda['flashes'] = [f for f in legenda.get('flashes') or [] if not f.get('dramatico')] + sons_das_cenas(spec, planos, palavras)
    for x in (edicao.get('inserts') or {}).get('pedidos') or []:
        if x.get('plano') in spec['cenas']:
            x['legenda_y'] = 0.8
            x['enriquecimento'] = {**(x.get('enriquecimento') or {}), 'preset': TELA_TODA}
    (p / 'edicao.json').write_text(json.dumps(edicao, ensure_ascii=False, indent=1), encoding='utf-8')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slug')
    ap.add_argument('--quadro', nargs=2, metavar=('PLANO', 'SEGUNDOS'))
    a = ap.parse_args()
    p = pasta(a.slug)
    arq = p / 'dramatico.json'
    if not arq.is_file():
        raise SystemExit(f'Falta {arq} (o formato: etapas/19-dramatico.md).')
    spec = json.loads(arq.read_text(encoding='utf-8'))
    versoes = sorted((p / 'versoes').glob('v*/planos.json'), key=lambda x: int(x.parent.name[1:]))
    if not versoes:
        raise SystemExit('Renderize o projeto uma vez antes: os tempos vêm do planos.json.')
    planos = json.loads(versoes[-1].read_text(encoding='utf-8'))
    palavras = json.loads((versoes[-1].parent / 'palavras.json').read_text(encoding='utf-8'))
    palavras = palavras if isinstance(palavras, list) else palavras['palavras']
    edicao = ler(a.slug)
    pedidos = {x.get('plano') for x in (edicao.get('inserts') or {}).get('pedidos') or []}
    validar(spec, planos, pedidos, palavras)
    clipes = edicao['timeline']['V1']
    bruto = p / next(f for f in edicao['fontes'] if f.get('papel', 'bruto') == 'bruto')['arquivo']
    from tratar import Recorte
    saida = p / '.cache' / 'dramatico'
    saida.mkdir(parents=True, exist_ok=True)

    def rodar(*args: str) -> str:
        r = subprocess.run(['uv', 'run', *args], capture_output=True, text=True, encoding='utf-8', cwd=RAIZ)
        if r.returncode:
            raise SystemExit(r.stderr[-2000:])
        return r.stdout.strip()

    def recortar(recorte, cru):
        x = cru.astype(np.float32) / 255
        return x, np.clip((recorte(x).astype(np.float32) - .1) / .8, 0, 1)

    if a.quadro:
        pid, s = a.quadro[0], float(a.quadro[1])
        plano = next((x for x in planos if x['id'] == pid and pid in spec['cenas']), None)
        if plano is None:
            raise SystemExit(f'Cena não encontrada: {pid}')
        cena, recorte = Cena(spec['cenas'][pid], plano, palavras), Recorte()
        cru = ler_quadros(bruto, clipes, plano['ini'] + s, 1)[0]
        for _ in range(4):
            x, al = recortar(recorte, cru)
        destino = saida / f'{pid}.jpg'
        Image.fromarray((np.clip(cena.quadro(x, al, s), 0, 1) * 255).astype(np.uint8)).save(destino, quality=92)
        print(destino)
        return

    ultimo: dict[str, np.ndarray] = {}
    for k, plano in enumerate(planos):
        pid = plano['id']
        if pid not in spec['cenas']:
            continue
        cena, recorte = Cena(spec['cenas'][pid], plano, palavras), Recorte()
        entrada = ENTRADA.get(cena.tipo)
        antes = ultimo.get(planos[k - 1]['id']) if k else None
        if antes is None and k and entrada == 'particulas':
            antes = ler_quadros(bruto, clipes, plano['ini'] - .05, 1)[0].astype(np.float32) / 255
        quadros = ler_quadros(bruto, clipes, plano['ini'], int(math.ceil(cena.dur * FPS)) + 4)
        for _ in range(4):  # a memória do recorte se acerta antes do 1º quadro
            recortar(recorte, quadros[0])
        video = saida / f'{pid}.mp4'
        ff = gravador(video)
        for n, cru in enumerate(quadros):
            x, al = recortar(recorte, cru)
            q = cena.quadro(x, al, n / FPS)
            if entrada == 'particulas' and antes is not None and n < 14:
                q = particulas(antes, q, (n + 1) / 14)
            if entrada == 'clarao' and n < 7:
                forca = (1 - n / 7) ** 2
                q = q * (1 - forca) + forca
            if n / FPS <= cena.dur:
                ultimo[pid] = q
            ff.stdin.write((np.clip(q, 0, 1) * 255).astype(np.uint8).tobytes())
        ff.stdin.close()
        if ff.wait():
            raise SystemExit('ffmpeg (dramatico) falhou')
        bid = rodar('ferramentas/banco.py', 'adicionar', str(video), '--nome', f'{a.slug} dramatico {pid}', '--descricao',
                    f'Cena {cena.tipo} (dramatico.py)', '--projeto', a.slug).splitlines()[-1].strip()
        rodar('ferramentas/inserts.py', 'ligar', a.slug, pid, bid)
        print(f'{pid}: {cena.tipo} → {bid}', flush=True)

    escrever_edicao(p, ler(a.slug), spec, planos, palavras)
    print(f'{len(spec["cenas"])} cenas; sons e legenda atualizados. Renderize.')


if __name__ == '__main__':
    main()
