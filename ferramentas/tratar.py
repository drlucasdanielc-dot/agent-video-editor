# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "opencv-python", "onnxruntime-directml; sys_platform == 'win32'", "onnxruntime; sys_platform != 'win32'"]
# ///
"""Tratar a imagem do ator e desfocar o cenário (guias/odonto.md), tudo de leve, para não parecer filtro: um pouco mais
de luz e calor, a pele quase intocada, nitidez sutil, e o fundo só um pouco fora de foco, pelo recorte do RVM.

    uv run ferramentas/tratar.py <slug>             grava midia/bruto_tratado.mp4 e o render passa a usá-lo
    uv run ferramentas/tratar.py <slug> --desfazer  volta ao bruto
    uv run ferramentas/tratar.py <slug> --amostra <s no bruto>   só um quadro (midia/amostra_tratada.jpg)
    uv run ferramentas/tratar.py <slug> --luz 0.8   mais luz nele (gravação exposta pela parede, o rosto escuro e chapado):
                                                    sobe os meios-tons da pessoa, um foco suave no rosto (rosto/<fonte>.json),
                                                    contraste local no rosto e a parede um pouco contida; fica gravado na fonte

Só os trechos que entram no vídeo (os clipes da V1) são tratados; mudou os cortes, rode de novo. O original não muda.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from base import ler, pasta  # noqa: E402
from recorte import RVM  # noqa: E402

W, H, FPS = 1080, 1920, 30
AQUECE, SOBRA = 1.0, 0.6  # s antes (a memória do recorte) e depois de cada clipe


def _curvas() -> np.ndarray:
    """A curva de cada canal (clareia de leve os meios-tons, um pouco mais quente, curva em S suave) numa tabela de 256
    valores: o quadro vem de 8 bits, então a tabela dá o mesmo resultado da conta, muito mais rápido."""
    v = np.linspace(0, 1, 256, dtype=np.float32)[:, None]
    y = np.clip(np.power(v, 0.93) * np.array([1.02, 1.0, 0.98], np.float32), 0, 1)
    return (y + 0.22 * (y * y * (3 - 2 * y) - y)).astype(np.float32)


CURVAS = _curvas()
_CANAIS = np.arange(3)


def cor(x: np.ndarray) -> np.ndarray:
    """Só a cor (as curvas e um toque de saturação), sem pele nem nitidez."""
    y = CURVAS[np.clip(x * 255 + .5, 0, 255).astype(np.uint8), _CANAIS]
    cinza = cv2.cvtColor(y, cv2.COLOR_RGB2GRAY)[..., None]
    return np.clip(cinza + (y - cinza) * 1.02, 0, 1).astype(np.float32)


def _foco(rosto: tuple[float, float, float, float] | None, luz: float) -> np.ndarray | None:
    """O quanto cada ponto recebe da luz extra: o corpo todo um pouco e o rosto mais (um foco suave, como uma luz de
    preenchimento na frente dele)."""
    if luz <= 0:
        return None
    if rosto is None:
        return np.full((H, W, 1), 0.3 * luz, np.float32)
    cx, cy, w, h = rosto
    g = np.exp(-(((_xx - cx * W) / (max(w, .15) * W * 1.15)) ** 2 + ((_yy - cy * H) / (max(h, .1) * H * 1.6)) ** 2))
    return (luz * (0.3 + 0.7 * g))[..., None].astype(np.float32)


def tratar(x: np.ndarray, foco: np.ndarray | None = None) -> np.ndarray:
    y = cor(x)
    if foco is not None:
        # mais luz sem estourar: 1-(1-y)^p sobe os meios-tons e as sombras e deixa o branco no lugar
        y = 1 - np.power(np.clip(1 - y, 0, 1), 1 + 0.55 * foco)
        # contraste local suave (o rosto deixa de ficar chapado), calculado na metade do tamanho
        meio = cv2.resize(y, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
        detalhe = cv2.resize(meio - cv2.GaussianBlur(meio, (0, 0), 10), (W, H), interpolation=cv2.INTER_LINEAR)
        y = np.clip(y + 0.35 * foco * detalhe, 0, 1)
        cinza = cv2.cvtColor(y, cv2.COLOR_RGB2GRAY)[..., None]
        y = np.clip(cinza + (y - cinza) * (1 + 0.08 * foco), 0, 1).astype(np.float32)
    # a pele: alisamento leve só nos tons de pele (calculado na metade do tamanho)
    meio = cv2.resize(y, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
    ycc = cv2.cvtColor((meio * 255).astype(np.uint8), cv2.COLOR_RGB2YCrCb)
    pele = cv2.inRange(ycc, (50, 136, 80), (255, 176, 130)).astype(np.float32) / 255
    pele = cv2.GaussianBlur(pele, (0, 0), 3)[..., None] * 0.22
    liso = (cv2.bilateralFilter(meio, 7, 0.07, 5) - meio) * pele
    y = y + cv2.resize(liso, (W, H), interpolation=cv2.INTER_LINEAR)
    return np.clip(y + 0.25 * (y - cv2.GaussianBlur(y, (0, 0), 1.6)), 0, 1)


_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
LUZ = (0.86 + 0.14 * np.exp(-(((_xx - W * .5) / (W * .62)) ** 2 + ((_yy - H * .48) / (H * .42)) ** 2)))[..., None]


def fundo_desfocado(x: np.ndarray, alfa: np.ndarray) -> np.ndarray:
    """Só o cenário desfocado (a pessoa sai da conta, para não vazar halo), tratado e um pouco mais escuro nas bordas."""
    p = (W // 4, H // 4)
    mx = cv2.resize(x, p, interpolation=cv2.INTER_AREA)
    ma = cv2.dilate(cv2.resize(alfa, p, interpolation=cv2.INTER_AREA), np.ones((5, 5), np.uint8))
    peso = np.clip(1 - ma, 0, 1)[..., None].astype(np.float32)
    soma = cv2.GaussianBlur(mx * peso, (0, 0), 1.7)
    n = cv2.GaussianBlur(peso, (0, 0), 1.7).reshape(p[1], p[0], 1)
    cheio = cv2.GaussianBlur(mx, (0, 0), 3.5)
    f = np.where(n > .02, soma / np.maximum(n, 1e-4), cheio).astype(np.float32)
    # a cor no tamanho pequeno (o fundo está desfocado: pele e nitidez não mudam nada nele)
    return cv2.resize(cor(f), (W, H), interpolation=cv2.INTER_CUBIC) * LUZ


class Recorte:
    def __init__(self):
        import onnxruntime as ort
        if not RVM.exists():
            raise SystemExit(f'Falta o modelo de recorte: {RVM}')
        # na placa de vídeo quando dá (DirectML, no Windows: ~4× mais rápido, a mesma máscara); senão, no processador
        if 'DmlExecutionProvider' in ort.get_available_providers():
            opcoes = ort.SessionOptions()
            opcoes.enable_mem_pattern = False
            opcoes.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            self.sessao = ort.InferenceSession(str(RVM), opcoes, providers=['DmlExecutionProvider', 'CPUExecutionProvider'])
        else:
            self.sessao = ort.InferenceSession(str(RVM), providers=['CPUExecutionProvider'])
        print('Recorte na', 'placa de vídeo' if 'DmlExecutionProvider' in self.sessao.get_providers() else 'CPU', flush=True)
        self.razao = np.array([512 / H], np.float32)
        self.zerar()

    def zerar(self):
        self.memoria = [np.zeros((1, 1, 1, 1), np.float32)] * 4

    def __call__(self, x: np.ndarray) -> np.ndarray:
        s = self.sessao.run(['pha', 'r1o', 'r2o', 'r3o', 'r4o'], {
            'src': x.transpose(2, 0, 1)[None], 'r1i': self.memoria[0], 'r2i': self.memoria[1], 'r3i': self.memoria[2],
            'r4i': self.memoria[3], 'downsample_ratio': self.razao})
        self.memoria = s[1:]
        return np.clip((s[0][0, 0] - .08) / .88, 0, 1).astype(np.float32)


def quadro_pronto(x: np.ndarray, alfa: np.ndarray, rosto=None, luz: float = 0.0) -> np.ndarray:
    a = alfa[..., None]
    fundo = fundo_desfocado(x, alfa)
    if luz > 0:
        fundo = fundo * (1 - 0.07 * luz)  # a parede estourada um pouco contida: ele se destaca
    return tratar(x, _foco(rosto, luz)) * a + fundo * (1 - a)


def rostos(p: Path, fonte: dict):
    """O rosto no instante t do bruto (cx, cy, w, h em frações), da amostra mais próxima, suavizado; None sem medida."""
    arq = p / 'midia' / 'rosto' / f"{fonte['id']}.json"
    if not arq.exists():
        return lambda t: None
    a = [r for r in json.loads(arq.read_text(encoding='utf-8')).get('amostras', []) if r and r.get('conf', 1) > .5]
    if not a:
        return lambda t: None
    ts = np.array([r['t'] for r in a])
    vals = np.array([[r['cx'], r['cy'], r['w'], r['h']] for r in a])

    def em(t: float):
        i = int(np.searchsorted(ts, t))
        j = slice(max(0, i - 3), min(len(a), i + 3))
        return tuple(np.median(vals[j], axis=0)) if abs(ts[min(i, len(a) - 1)] - t) < 2 else None
    return em


def leitor(arq: Path, extra: list[str]) -> subprocess.Popen:
    return subprocess.Popen(['ffmpeg', '-v', 'error', *extra, '-i', str(arq), '-an', '-vf', f'fps={FPS},scale={W}:{H}',
                             '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], stdout=subprocess.PIPE)


def fazer_proxy(video: Path, destino: Path) -> None:
    parte = destino.with_name(destino.stem + '.parte.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(video), '-vf', 'scale=720:1280', '-c:v', 'libx264', '-preset', 'veryfast',
                    '-b:v', '3M', '-force_key_frames', 'expr:gte(t,n_forced*0.5)', '-c:a', 'aac', '-b:a', '128k', '-movflags',
                    '+faststart', str(parte)], check=True)
    parte.replace(destino)


def juntar_faixas(fs):
    out = []
    for i, f in sorted([list(x) for x in fs]):
        if out and i <= out[-1][1]:
            out[-1][1] = max(out[-1][1], f)
        else:
            out.append([round(i, 3), round(f, 3)])
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slug')
    ap.add_argument('--desfazer', action='store_true')
    ap.add_argument('--amostra', type=float)
    ap.add_argument('--luz', type=float, help='mais luz nele, de 0 a 1 (fica gravado na fonte)')
    a = ap.parse_args()
    p = pasta(a.slug)
    edicao = ler(a.slug)
    fonte = next(f for f in edicao['fontes'] if f.get('papel', 'bruto') == 'bruto')

    def salvar():
        (p / 'edicao.json').write_text(json.dumps(edicao, ensure_ascii=False, indent=1), encoding='utf-8')

    # os efeitos (efeitos.py) ficam por cima do tratado: sai deles antes, para o tratamento nunca partir deles
    if a.amostra is None and fonte['arquivo'] == 'midia/bruto_efeitos.mp4':
        fonte.update(fonte.pop('sem_efeitos'))
        print('Os efeitos saíram do vídeo: rode efeitos.py de novo depois.')

    if a.desfazer:
        if 'sem_tratamento' in fonte:
            fonte.update(fonte.pop('sem_tratamento'))
            salvar()
        print('De volta ao bruto:', fonte['arquivo'])
        return
    original = p / (fonte.get('sem_tratamento') or fonte)['arquivo']
    luz = a.luz if a.luz is not None else fonte.get('luz', 0.0)
    rosto_em = rostos(p, fonte)
    recorte = Recorte()

    if a.amostra is not None:
        ff = leitor(original, ['-ss', f'{max(a.amostra - AQUECE, 0):.3f}', '-t', f'{AQUECE + 0.05:.3f}'])
        ultimo = None
        while len(cru := ff.stdout.read(W * H * 3)) == W * H * 3:
            x = np.frombuffer(cru, np.uint8).reshape(H, W, 3).astype(np.float32) / 255
            ultimo = (x, recorte(x))
        q = (np.clip(quadro_pronto(*ultimo, rosto_em(a.amostra), luz), 0, 1) * 255).astype(np.uint8)
        destino = p / 'midia' / 'amostra_tratada.jpg'
        cv2.imwrite(str(destino), cv2.cvtColor(q, cv2.COLOR_RGB2BGR))
        print(destino)
        return

    faixas = []
    for c in sorted(edicao['timeline']['V1'], key=lambda c: c['inicio']):
        ini, fim = max(c['inicio'] - AQUECE, 0), c['fim'] + SOBRA
        if faixas and ini <= faixas[-1][1]:
            faixas[-1][1] = max(faixas[-1][1], fim)
        else:
            faixas.append([ini, fim])
    # o que já foi tratado (fonte['tratadas']) vem pronto do bruto_tratado: só os trechos novos passam pelo tratamento
    feitas = fonte.get('tratadas') if fonte['arquivo'] == 'midia/bruto_tratado.mp4' and abs(fonte.get('luz', 0.0) - luz) < 1e-6 else None
    pronto_em = lambda t: bool(feitas) and any(i <= t < f for i, f in feitas)  # noqa: E731
    total = sum(f - i for i, f in faixas)
    print(f'Tratando {total:.0f} s ({round(total * FPS)} quadros)…', flush=True)
    destino = p / 'midia' / 'bruto_tratado.mp4'
    parte = destino.with_name('bruto_tratado.parte.mp4')
    entra = leitor(original, [])
    ja = leitor(p / 'midia' / 'bruto_tratado.mp4', []) if feitas else None
    if feitas:
        print('Só os trechos novos; o resto vem do tratado que já existe.', flush=True)
    sai = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-i', str(original), '-map', '0:v', '-map', '1:a', '-vf', 'scale=out_color_matrix=bt709:out_range=tv',
                            '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709',
                            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-c:a', 'copy', str(parte)], stdin=subprocess.PIPE)
    k, feitos, dentro = 0, 0, None
    while len(cru := entra.stdout.read(W * H * 3)) == W * H * 3:
        t = k / FPS
        k += 1
        if ja is not None:
            velho = ja.stdout.read(W * H * 3)
            if pronto_em(t) and len(velho) == W * H * 3:
                sai.stdin.write(velho)
                continue
        faixa = next((n for n, (i, f) in enumerate(faixas) if i <= t < f), None)
        if faixa is None:
            sai.stdin.write(cru)
            continue
        if faixa != dentro:
            recorte.zerar()
            dentro = faixa
        x = np.frombuffer(cru, np.uint8).reshape(H, W, 3).astype(np.float32) / 255
        sai.stdin.write((np.clip(quadro_pronto(x, recorte(x), rosto_em(t), luz), 0, 1) * 255 + .5).astype(np.uint8).tobytes())
        feitos += 1
        if feitos % 150 == 0:
            print(f'      {feitos}/{round(total * FPS)}', flush=True)
    sai.stdin.close()
    if ja is not None:
        ja.stdout.close()
        ja.wait()
    if sai.wait() or entra.wait():
        raise SystemExit('ffmpeg (tratamento) falhou')
    parte.replace(destino)
    # o render de rascunho e o player usam o proxy: ele também sai do vídeo tratado (como o do preparar)
    proxy = p / 'midia' / 'proxy' / f"{fonte['id']}_tratado.mp4"
    fazer_proxy(destino, proxy)
    fonte.setdefault('sem_tratamento', {k: fonte[k] for k in ('arquivo', 'largura', 'altura', 'fps', 'proxy')})
    fonte.update(arquivo='midia/bruto_tratado.mp4', largura=W, altura=H, fps=f'{FPS}/1',
                 proxy=proxy.relative_to(p).as_posix())
    fonte['tratadas'] = juntar_faixas((feitas or []) + faixas)
    if luz > 0:
        fonte['luz'] = luz
    else:
        fonte.pop('luz', None)
    salvar()
    print(f'Pronto: {destino} ({feitos} quadros tratados). Renderize de novo.')


if __name__ == '__main__':
    main()
