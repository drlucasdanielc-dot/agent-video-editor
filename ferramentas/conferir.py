# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy", "pillow"]
# ///
"""Confere o export final contra a versão aprovada, plano a plano, antes de entregar.

    uv run ferramentas/conferir.py <slug> [vN] [--video <arquivo>]

Três quadros por plano (25%, 50%, 75%), do proxy da vN (padrão: a última) e do export (padrão: `final/<nome>.mp4`, ou o
corpo guardado pelo `juntar.py` em `.cache/final/`),
reduzidos a 90×160: a diferença média por pixel (0–255). Resolução e codificação dão ~2–4; uma camada que faltou (um
insert ou motion vazio) dá dezenas. Acima de 12 o plano é marcado e o comando sai com erro; a folha com os piores, lado a
lado (aprovada | export), vai para `.cache/conferir.png`.

Por quê: no serie-evidencia (2026-12-07), o 4K saiu duas vezes com planos vazios (os motions; depois o vídeo dos alunos)
porque a máquina estava sobrecarregada e a página fotografou antes de carregar, sem erro; o export foi entregue sem
conferir e o criador achou o buraco.
"""
import argparse
import json
import subprocess
import sys

import numpy as np
from PIL import Image

from base import pasta

W, H = 90, 160
LIMITE = 12


def quadro(arq: str, t: float) -> np.ndarray:
    out = subprocess.run(['ffmpeg', '-v', 'error', '-ss', f'{t:.3f}', '-i', arq, '-frames:v', '1', '-vf',
                          f'scale={W}:{H}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.uint8).reshape(H, W, 3).astype(np.int16)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('slug')
    ap.add_argument('versao', nargs='?')
    ap.add_argument('--video')
    a = ap.parse_args()
    p = pasta(a.slug)
    versoes = sorted((x for x in (p / 'versoes').iterdir() if x.name[1:].isdigit()), key=lambda x: int(x.name[1:]))
    v = p / 'versoes' / a.versao if a.versao else versoes[-1]
    nome = json.loads((p / 'edicao.json').read_text(encoding='utf-8')).get('nome') or a.slug
    # depois do juntar.py, final/<nome>.mp4 tem as vinhetas; o corpo está guardado em .cache/final/
    exportado, guardado = p / 'final' / f'{nome}.mp4', p / '.cache' / 'final' / f'{nome} - sem vinhetas.mp4'
    juntado = guardado.is_file() and (not exportado.is_file() or guardado.stat().st_mtime >= exportado.stat().st_mtime)
    final = a.video or str(guardado if juntado else exportado)
    linhas = []
    for pl in json.loads((v / 'planos.json').read_text(encoding='utf-8')):
        for f in (0.25, 0.5, 0.75):
            t = pl['ini'] + (pl['fim'] - pl['ini']) * f
            x, y = quadro(str(v / 'proxy.mp4'), t), quadro(final, t)
            linhas.append((float(np.abs(x - y).mean()), pl['id'], pl['tipo'], t, x, y))
    ruins = [x for x in linhas if x[0] > LIMITE]
    for d, pid, tipo, t, *_ in ruins:
        print(f'  {pid:4} {tipo:22} {t:6.2f} s  diferença {d:5.1f}  <<< CONFERIR')
    piores = sorted(linhas, key=lambda x: -x[0])[:8]
    img = Image.new('RGB', ((W * 2 + 4) * len(piores), H), 'red')
    for i, (_, _, _, _, x, y) in enumerate(piores):
        img.paste(Image.fromarray(x.astype(np.uint8)), (i * (W * 2 + 4), 0))
        img.paste(Image.fromarray(y.astype(np.uint8)), (i * (W * 2 + 4) + W, 0))
    (p / '.cache').mkdir(exist_ok=True)
    img.save(p / '.cache' / 'conferir.png')
    maior = piores[0]
    print(f'{len(linhas)} quadros de {v.name} contra {final}: maior diferença {maior[0]:.1f} ({maior[1]}, {maior[3]:.1f} s)')
    if ruins:
        sys.exit(f'{len({x[1] for x in ruins})} plano(s) diferente(s) da {v.name}: veja .cache/conferir.png antes de entregar')
    print('ok: nenhum plano diferente')


if __name__ == '__main__':
    main()
