"""O look do ator (do 18: backend/app/look.py; docs/preprocessamento.md, "Look"): um LUT 3D (em `biblioteca/luts/`) com
intensidade e a vinheta (bordas escurecidas), só no ator. Vale para o projeto inteiro; a prévia (WebGL) e o render
(ffmpeg) usam a mesma tabela e a mesma fórmula da vinheta, para ficarem iguais."""
from pathlib import Path

from base import BIBLIOTECA

LUTS = BIBLIOTECA / 'luts'
NOMES = {'claro': 'Claro', 'natural': 'Natural', 'casa': 'Casa', 'frio': 'Frio / limpo'}
# a vinheta: o quanto as bordas escurecem (0 = sem) e a forma (uma elipse do quadro 9:16, centro um pouco acima do meio,
# borda bem suave). A mesma fórmula no shader da prévia e na máscara do render (`mascara_vinheta`).
VINHETAS = {'sem': 0.0, 'leve': 0.25, 'normal': 0.4, 'forte': 0.55}
# a nitidez (unsharp na luma): a força de cada opção; o tamanho da máscara acompanha a altura do vídeo (5 px a 720p)
NITIDEZ = {'sem': 0.0, 'leve': 0.45, 'mais': 0.8}
FORMA = {'cy': 0.45, 'rx': 0.62, 'ry': 0.62, 'ini': 0.45, 'fim': 1.25}
PADRAO = {'lut': None, 'intensidade': 1.0, 'vinheta': 'leve', 'nitidez': 'sem'}  # sem LUT e vinheta Leve (o criador, mvi-0719: o LUT estragava a cor); o preparar.py dá nitidez Leve aos novos


def arquivo_lut(lut: str) -> Path:
    if lut not in NOMES:
        raise FileNotFoundError(lut)
    return LUTS / f'{lut}.cube'


def do_projeto(p: dict) -> dict:
    """O look do projeto (o padrão onde nada foi escolhido)."""
    return {**PADRAO, **(p.get('look') or {})}


def ativo(look: dict | None) -> bool:
    return bool(look) and ((look.get('lut') and look.get('intensidade', 1) > 0) or VINHETAS.get(look.get('vinheta'), 0) > 0
                           or NITIDEZ.get(look.get('nitidez') or 'sem', 0) > 0 or bool(look.get('cor')))


def mascara_vinheta(w: int, h: int, forca: float, destino: Path) -> Path:
    """A máscara da vinheta (cinza, 16 bits) no tamanho do vídeo, para o ffmpeg multiplicar sobre o ator. (No 18, gravada
    pelo OpenCV; aqui pelo Pillow, o mesmo PNG de 16 bits, sem mais uma dependência.)"""
    import numpy as np
    from PIL import Image
    x = (np.arange(w) + 0.5) / w
    y = (np.arange(h) + 0.5) / h
    xx, yy = np.meshgrid(x, y)
    d = np.hypot((xx - 0.5) / FORMA['rx'], (yy - FORMA['cy']) / FORMA['ry'])
    t = np.clip((d - FORMA['ini']) / (FORMA['fim'] - FORMA['ini']), 0, 1)
    m = 1 - forca * t * t * (3 - 2 * t)
    destino.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round(m * 65535).astype(np.uint16)).save(destino)
    return destino


def filtros(look: dict, entrada: str, saida: str, idx_mascara: int | None, altura: int = 1280) -> list[str]:
    """Os filtros do ffmpeg do look, de `[entrada]` para `[saida]`, em RGB (gbrp: o LUT e a multiplicação da vinheta
    valem por canal de cor, não em YUV): o LUT (trilinear, como o WebGL), misturado com o original pela intensidade, e a
    máscara da vinheta (a entrada `idx_mascara` do ffmpeg: a imagem, decodificada e convertida uma vez só e repetida
    pelo `loop`; o `-loop 1` na entrada a decodificava de novo a cada quadro) multiplicada."""
    forca = NITIDEZ.get(look.get('nitidez') or 'sem', 0)
    if forca > 0:  # antes do RGB: o unsharp só na luma (sem halo de cor)
        m = min(max(round(5 * altura / 1280) // 2 * 2 + 1, 3), 13)  # o ffmpeg aceita até 13×13 (lx/2+ly/2)*2 ≤ 25
        f = [f'[{entrada}]unsharp=luma_msize_x={m}:luma_msize_y={m}:luma_amount={forca}:chroma_amount=0,format=gbrp[lk0]']
    else:
        f = [f'[{entrada}]format=gbrp[lk0]']
    atual = 'lk0'
    cor = look.get('cor')
    if cor:  # `cor`: {gama, saturacao, temperatura (K), mistura}: a pele mais quente e com cor (siso, v8: "branco demais")
        f.append(f"[{atual}]eq=gamma={cor.get('gama', 1):.3f}:saturation={cor.get('saturacao', 1):.3f},"
                 f"colortemperature=temperature={int(cor.get('temperatura', 6500))}:mix={cor.get('mistura', 0.6):.2f},format=gbrp[lkcor]")
        atual = 'lkcor'
    k = float(look.get('intensidade', 1))
    if look.get('lut') and k > 0:
        cube = str(arquivo_lut(look['lut'])).replace("'", r"'\''")
        if k >= 0.999:
            f.append(f"[{atual}]lut3d=file='{cube}':interp=trilinear[lk1]")
        else:
            f.append(f'[{atual}]split=2[lka][lkb]')
            f.append(f"[lkb]lut3d=file='{cube}':interp=trilinear[lkc]")
            # o blend normal dá primeira·opacity + segunda·(1 − opacity): o LUT vai primeiro, para sair
            # LUT·k + original·(1 − k), a mesma conta do mix() do shader da prévia
            f.append(f'[lkc][lka]blend=all_mode=normal:all_opacity={k:.3f}[lk1]')
        atual = 'lk1'
    if idx_mascara is not None:
        f.append(f'[{idx_mascara}:v]format=gray16le,format=gbrp,loop=loop=-1:size=1[lkm]')
        f.append(f'[{atual}][lkm]blend=all_mode=multiply:shortest=1[lk2]')
        atual = 'lk2'
    f.append(f'[{atual}]null[{saida}]')
    return f
