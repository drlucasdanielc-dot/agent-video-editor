# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pillow", "opencv-python"]
# ///
"""As cenas compostas com o ator (guias/odonto.md): cada uma vira um vídeo 9:16 do banco, ligado a um plano de Insert
tela cheia. A legenda e os títulos continuam por cima, no render.

    uv run ferramentas/cenas.py <slug> <plano> recorte --fundo <vídeo>      o ator recortado, com contorno branco, sobre o fundo
                                                       [--desde <s>]        a partir de que instante do fundo
    uv run ferramentas/cenas.py <slug> <plano> numero --texto 14            o número despenca, bate e a tela treme
    … --saida <arquivo.mp4>                                                 só gera o vídeo, sem mexer no projeto

Antes: o projeto renderizado uma vez (os tempos do plano vêm do `planos.json` da última versão) e, no recorte,
`recorte.py <slug>`. Mudou os cortes ou a direção, gere as cenas de novo.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from base import MAC, ler, pasta  # noqa: E402

W, H, FPS = 1080, 1920, 24
VERDE = (61, 180, 137)  # a cor da marca
FONTE = '/System/Library/Fonts/Supplemental/Arial Black.ttf' if MAC else 'C:/Windows/Fonts/seguibl.ttf'
TELA_TODA = '7e1a70da01'  # o preset "Tela toda" da biblioteca


def tempos_do_plano(p: Path, plano: str) -> tuple[float, float]:
    versoes = sorted((p / 'versoes').glob('v*/planos.json'), key=lambda a: int(a.parent.name[1:]))
    if not versoes:
        raise SystemExit('Renderize o projeto uma vez antes (render.py): os tempos do plano vêm do planos.json.')
    x = next((x for x in json.loads(versoes[-1].read_text(encoding='utf-8')) if x['id'] == plano), None)
    if x is None:
        raise SystemExit(f'O plano {plano} não está em {versoes[-1]}.')
    return float(x['ini']), float(x['fim'])


def trechos_do_bruto(clipes: list[dict], a: float, b: float) -> list[tuple[float, int]]:
    """Os pedaços contínuos do bruto que cobrem [a, b) do vídeo final: (instante no bruto, nº de quadros)."""
    def cru(t: float) -> float:
        ac = 0.0
        for c in clipes:
            d = c['fim'] - c['inicio']
            if t < ac + d:
                return c['inicio'] + t - ac
            ac += d
        return clipes[-1]['fim'] - 0.05
    ts = [cru(a + i / FPS) for i in range(int(np.ceil((b - a) * FPS)) + 2)]
    saida = [[ts[0], 1]]
    for x, y in zip(ts, ts[1:]):
        if abs(y - x - 1 / FPS) > 0.01:
            saida.append([y, 1])
        else:
            saida[-1][1] += 1
    return [(r, n) for r, n in saida]


def quadros(arq: Path, ini: float, n: int, cinza: bool = False) -> np.ndarray:
    vf = f'fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},tpad=stop=-1:stop_mode=clone'
    cru = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{max(ini, 0):.4f}', '-i', str(arq), '-vf', vf, '-frames:v', str(n),
                          '-f', 'rawvideo', '-pix_fmt', 'gray' if cinza else 'rgb24', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(cru, np.uint8).reshape((n, H, W) if cinza else (n, H, W, 3))


def juntar(arq: Path, trechos: list[tuple[float, int]], cinza: bool = False) -> np.ndarray:
    return np.concatenate([quadros(arq, r, n, cinza) for r, n in trechos])


def recortado(ator: np.ndarray, mascara: np.ndarray, fundo: np.ndarray):
    elipse = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
    for a, m, f in zip(ator, mascara, fundo):
        # a borda firme (um resto fraco do cenário atrás da cabeça sai) e só a maior mancha: a pessoa
        alfa = np.clip((m.astype(np.float32) / 255 - .45) / .4, 0, 1)
        duro = (alfa > .5).astype(np.uint8)
        qt, rotulos, dados, _ = cv2.connectedComponentsWithStats(duro)
        if qt > 1:
            maior = cv2.dilate((rotulos == 1 + dados[1:, cv2.CC_STAT_AREA].argmax()).astype(np.uint8), np.ones((9, 9), np.uint8))
            alfa, duro = alfa * maior, duro & maior
        linha = cv2.dilate(cv2.morphologyEx(duro * 255, cv2.MORPH_CLOSE, elipse(9)), elipse(19))
        linha = cv2.GaussianBlur(linha, (0, 0), 1.2)
        tela = Image.fromarray(f)
        tela.paste((255, 255, 255), (0, 0), Image.fromarray(linha))
        tela.paste(Image.fromarray(a), (0, 0), Image.fromarray((alfa * 255).astype(np.uint8)))
        yield tela


def numero(ator: np.ndarray, texto: str):
    """O destaque de número: o fundo escurece em volta de uma moldura verde, o número despenca, bate (achata, clarão) e
    a tela treme, morrendo; um segundo tremor no meio do que sobra."""
    fonte = ImageFont.truetype(FONTE, 620)
    letras = Image.new('RGBA', (W, 900), (0, 0, 0, 0))
    ImageDraw.Draw(letras).text((W // 2, 450), texto, font=fonte, fill=(255, 255, 255), anchor='mm', stroke_width=14, stroke_fill=VERDE)
    dur = len(ator) / FPS
    bate = min(0.6, dur * 0.4)
    segundo = bate + (dur - bate) * 0.5
    sorte = np.random.default_rng(14)
    for i, cru in enumerate(ator):
        t = i / FPS
        q = Image.fromarray(cru)
        peso = min(t / 0.3, 1)
        f = q.filter(ImageFilter.GaussianBlur(24 * peso)).point(lambda v: int(v * (1 - .45 * peso)))
        caixa = (int(W * .09), int(H * .06), int(W * .91), int(H * .985))
        f.paste(q.crop(caixa), caixa[:2])
        ImageDraw.Draw(f).rectangle(caixa, outline=VERDE, width=6)
        queda = min(max((t - (bate - .38)) / .38, 0), 1)
        if queda > 0:
            d = max(t - bate, 0)
            amassa = np.exp(-d * 9) * np.cos(d * 38) if t >= bate else 0
            k = 1.55 - .55 * queda if t < bate else 1 + .04 * d
            n = letras.resize((int(W * k * (1 + .16 * amassa)), int(900 * k * (1 - .2 * amassa))), Image.LANCZOS)
            f.paste(n, ((W - n.width) // 2, int(-375 + (H * .36 + 375) * queda ** 3 - n.height / 2)), n)
        forca = sum(a * np.exp(-(t - m) * r) for m, a, r in ((bate, 57, 3.0), (segundo, 36, 4.0)) if t >= m)
        if forca > .8:
            z = 1 + forca / 57 * .1
            dx, dy = sorte.uniform(-1, 1, 2) * forca
            g = f.resize((int(W * z), int(H * z)), Image.BILINEAR)
            ex, ey = (g.width - W) // 2, (g.height - H) // 2
            x, y = int(ex + np.clip(dx, -ex, ex)), int(ey + np.clip(dy, -ey, ey))
            f = g.crop((x, y, x + W, y + H))
        clarao = .55 * np.exp(-(t - bate) * 16) if t >= bate else 0
        yield Image.blend(f, Image.new('RGB', (W, H), (255, 255, 255)), float(clarao)) if clarao > .02 else f


def gravar(destino: Path, telas) -> None:
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', str(destino)], stdin=subprocess.PIPE)
    for t in telas:
        ff.stdin.write(t.tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit('ffmpeg (cena) falhou')


def ligar_no_projeto(slug: str, plano: str, arq: Path, nome: str) -> None:
    ferramentas = Path(__file__).parent

    def rodar(*args: str) -> str:
        return subprocess.run(['uv', 'run', *args], capture_output=True, text=True, encoding='utf-8', check=True).stdout.strip()

    bid = rodar(str(ferramentas / 'banco.py'), 'adicionar', str(arq), '--nome', nome, '--descricao', 'Cena composta (cenas.py)',
                '--projeto', slug).splitlines()[-1].strip()
    print(rodar(str(ferramentas / 'inserts.py'), 'ligar', slug, plano, bid))
    edicao_arq = pasta(slug) / 'edicao.json'
    edicao = json.loads(edicao_arq.read_text(encoding='utf-8'))
    for x in edicao['inserts']['pedidos']:
        if x['plano'] == plano:
            x['legenda_y'] = 0.775
            x['enriquecimento'] = {**(x.get('enriquecimento') or {}), 'preset': TELA_TODA}
    edicao_arq.write_text(json.dumps(edicao, ensure_ascii=False, indent=1), encoding='utf-8')


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slug')
    ap.add_argument('plano')
    ap.add_argument('cena', choices=['recorte', 'numero'])
    ap.add_argument('--fundo', type=Path)
    ap.add_argument('--desde', type=float, default=0.0)
    ap.add_argument('--texto')
    ap.add_argument('--saida', type=Path)
    a = ap.parse_args()
    p = pasta(a.slug)
    edicao = ler(a.slug)
    fonte = next(f for f in edicao['fontes'] if f.get('papel', 'bruto') == 'bruto')
    ini, fim = tempos_do_plano(p, a.plano)
    trechos = trechos_do_bruto(edicao['timeline']['V1'], ini, fim)
    ator = juntar(p / fonte['arquivo'], trechos)
    if a.cena == 'recorte':
        mascara = p / 'midia' / 'recorte' / f"{fonte['id']}_mascara.mp4"
        if not a.fundo or not a.fundo.is_file():
            raise SystemExit('Diga o fundo: --fundo <vídeo>.')
        if not mascara.exists():
            raise SystemExit(f'Falta o recorte: uv run ferramentas/recorte.py {a.slug}')
        telas = recortado(ator, juntar(mascara, trechos, cinza=True), quadros(a.fundo, a.desde, len(ator)))
    else:
        if not a.texto:
            raise SystemExit('Diga o número: --texto 14.')
        telas = numero(ator, a.texto)
    destino = a.saida or p / '.cache' / 'cenas' / f'{a.plano}-{a.cena}.mp4'
    destino.parent.mkdir(parents=True, exist_ok=True)
    gravar(destino, telas)
    print(f'{a.plano}: {a.cena}, {fim - ini:.2f} s → {destino}')
    if not a.saida:
        ligar_no_projeto(a.slug, a.plano, destino, f'{a.slug} · {a.cena} {a.plano}')


if __name__ == '__main__':
    main()
