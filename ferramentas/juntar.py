# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""A abertura e a cartela final em volta do vídeo exportado, num arquivo só (o render não as junta).

    uv run ferramentas/juntar.py <slug> [vídeo] [--saida <arquivo>]

- `vídeo`: o export do corpo (padrão: `final/<nome>.mp4`, o que o `render.py --final` grava; ele sai de `final/` e
  fica em `.cache/final/<nome> - sem vinhetas.mp4`, para `final/` ter só o que se posta);
- a abertura e a cartela: as do projeto, se houver (`projetos/<slug>/apoio/abertura.mp4` e `cartela.mp4`), senão as da
  marca (`biblioteca/marca/abertura-sol-nascendo.mp4` e `cartela-assinatura-calma.mp4`);
- sai em `final/<nome>.mp4` (ou `--saida`), no tamanho e no fps do vídeo, com o áudio em 48 kHz estéreo. Rodar de novo
  sem um export novo usa o corpo guardado (nunca põe as vinhetas duas vezes).
Nasceu de `projetos/serie-evidencia/juntar.py` (2026-12-07): o criador odonto quer abertura, sons e cartela em todo
vídeo, e a v5 saiu sem a abertura.
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from base import BIBLIOTECA, pasta, recusar_pelo_app

MARCA = {'abertura': BIBLIOTECA / 'marca' / 'abertura-sol-nascendo.mp4',
         'cartela': BIBLIOTECA / 'marca' / 'cartela-assinatura-calma.mp4'}


def vinheta(slug: str, qual: str) -> Path:
    """A vinheta do projeto (apoio/<qual>.mp4) ou, sem ela, a da marca."""
    propria = pasta(slug) / 'apoio' / f'{qual}.mp4'
    arq = propria if propria.is_file() else MARCA[qual]
    if not arq.is_file():
        sys.exit(f'Falta a {qual}: nem {propria} nem {MARCA[qual]}')
    return arq


def juntar(corpo: Path, abertura: Path, cartela: Path, saida: Path) -> None:
    info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                      'stream=width,height,r_frame_rate', '-of', 'json', str(corpo)],
                                     capture_output=True, text=True, check=True).stdout)['streams'][0]
    w, h, fps = info['width'], info['height'], info['r_frame_rate']
    partes = [abertura, corpo, cartela]
    filtros = []
    for i in range(3):
        filtros.append(f'[{i}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},setsar=1,format=yuv420p[v{i}]')
        filtros.append(f'[{i}:a]aformat=sample_rates=48000:channel_layouts=stereo[a{i}]')
    filtros.append(''.join(f'[v{i}][a{i}]' for i in range(3)) + 'concat=n=3:v=1:a=1[v][a]')
    cmd = ['ffmpeg', '-v', 'error', '-y']
    for p in partes:
        cmd += ['-i', str(p)]
    cmd += ['-filter_complex', ';'.join(filtros), '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'slow',
            # o Instagram recomprime: quanto mais limpo o arquivo que chega, menos ele estraga (siso, 2026-12-08)
            '-crf', '16', '-profile:v', 'high', '-level', '4.1', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', str(saida)]
    subprocess.run(cmd, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('slug')
    ap.add_argument('video', nargs='?')
    ap.add_argument('--saida')
    a = ap.parse_args()
    p = pasta(a.slug)
    nome = json.loads((p / 'edicao.json').read_text(encoding='utf-8')).get('nome') or a.slug
    exportado, guardado = p / 'final' / f'{nome}.mp4', p / '.cache' / 'final' / f'{nome} - sem vinhetas.mp4'
    if a.video:
        corpo = Path(a.video)
    else:
        # um export novo (mais novo que o corpo guardado) sai de final/; senão, o guardado (o de final/ já tem vinhetas)
        if exportado.is_file() and (not guardado.is_file() or exportado.stat().st_mtime > guardado.stat().st_mtime):
            guardado.parent.mkdir(parents=True, exist_ok=True)
            exportado.replace(guardado)
        corpo = guardado
    if not corpo.is_file():
        sys.exit(f'Não achei o vídeo: {corpo} (exporte antes: uv run ferramentas/render.py {a.slug} --final)')
    saida = Path(a.saida) if a.saida else exportado
    abertura, cartela = vinheta(a.slug, 'abertura'), vinheta(a.slug, 'cartela')
    juntar(corpo, abertura, cartela, saida)
    if not a.video:
        os.utime(guardado)  # o guardado fica tão novo quanto o completo: só um export novo o passa de novo
    print(f'{saida}  (abertura: {abertura.name} · cartela: {cartela.name})')


if __name__ == '__main__':
    recusar_pelo_app('Juntar o vídeo final')
    main()
