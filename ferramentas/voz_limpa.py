# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""A voz limpa sem o DeepFilterNet (que não roda no Windows): tira o ruído constante pelo perfil medido nas pausas,
equaliza ao gosto dele (guias/odonto.md: menos médios e agudos), comprime, e o render passa a usá-la.

    uv run ferramentas/voz_limpa.py <slug>      grava midia/voz/<fonte>_leve.wav e ajusta edicao.audio

Precisa da transcrição (é por ela que se acham as pausas). O original não muda.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from base import ler, pasta  # noqa: E402

SR, N, PASSO = 48000, 2048, 512
EXCESSO, PISO_DB = 1.6, -14  # quanto do ruído estimado sai, e o mais que um trecho pode ser abaixado (fica um pouco de ar)
# corpo nos graves, médios e agudos abaixados, o S contido, volume firme
EQ = ('bass=g=2.5:f=140,equalizer=f=300:t=q:w=1.0:g=-2,equalizer=f=900:t=q:w=0.9:g=-3.5,equalizer=f=2200:t=q:w=1.0:g=-4,'
      'equalizer=f=4200:t=q:w=1.0:g=-2.5,treble=g=-4:f=6500,lowpass=f=12000,deesser=i=0.45,'
      'acompressor=threshold=-24dB:ratio=2.5:attack=10:release=140:makeup=2')


def alisar(a: np.ndarray, tempo: int, freq: int) -> np.ndarray:
    for eixo, n in ((0, tempo), (1, freq)):
        soma = np.cumsum(np.pad(a, [(n // 2 + 1, n // 2) if e == eixo else (0, 0) for e in (0, 1)], mode='edge'), axis=eixo)
        a = (np.take(soma, range(n, soma.shape[eixo]), axis=eixo) - np.take(soma, range(0, soma.shape[eixo] - n), axis=eixo)) / n
    return a


def limpar(x: np.ndarray, palavras: list[dict]) -> tuple[np.ndarray, float]:
    """O sinal sem o ruído constante e quantos segundos de pausa deram o perfil dele."""
    perto = np.zeros(len(x), bool)
    for w in palavras:
        perto[max(int((w['inicio'] - .35) * SR), 0):int((w['fim'] + .35) * SR)] = True
    janela = np.hanning(N)
    x_ = np.concatenate([np.zeros(N), x, np.zeros(N)])
    k = (len(x_) - N) // PASSO + 1
    X = np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x_, N)[::PASSO][:k] * janela, axis=1)
    mag2 = np.abs(X) ** 2
    silencio = np.array([not perto[min(max(i * PASSO - N // 2, 0), len(x) - 1)] for i in range(k)])
    if silencio.sum() * PASSO / SR < 0.5:
        raise SystemExit('Quase não há pausas na gravação para medir o ruído (grave 1 s de silêncio no começo).')
    energia = mag2.sum(1)
    quietos = silencio & (energia <= np.percentile(energia[silencio], 80))  # fora o que bate, tosse ou mexe no celular
    ruido = mag2[quietos].mean(0)
    # ganho de Wiener com a relação sinal/ruído alisada (sem o "borbulhar" da subtração direta)
    posterior = alisar(mag2, 5, 5) / (EXCESSO * ruido + 1e-12)
    ganho = np.maximum(alisar(np.clip(1 - 1 / np.maximum(posterior, 1e-9), 0, 1), 5, 3), 10 ** (PISO_DB / 20))
    quadros = np.fft.irfft(X * ganho, axis=1) * janela
    y, peso = np.zeros(len(x_)), np.zeros(len(x_))
    for i, q in enumerate(quadros):
        y[i * PASSO:i * PASSO + N] += q
        peso[i * PASSO:i * PASSO + N] += janela ** 2
    return (y / np.maximum(peso, 1e-6))[N:N + len(x)].astype(np.float32), float(quietos.sum() * PASSO / SR)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('slug')
    a = ap.parse_args()
    p = pasta(a.slug)
    edicao = ler(a.slug)
    fonte = next(f for f in edicao['fontes'] if f.get('papel', 'bruto') == 'bruto')
    original = p / (fonte.get('sem_tratamento') or fonte)['arquivo']
    palavras = json.loads((p / 'transcricao.json').read_text(encoding='utf-8'))['palavras']
    cru = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(original), '-vn', '-ac', '1', '-ar', str(SR), '-af', 'highpass=f=75',
                          '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    y, pausas = limpar(np.frombuffer(cru, np.float32).astype(np.float64), palavras)
    nome = f"{fonte['id']}_leve"
    destino = p / 'midia' / 'voz' / f'{nome}.wav'
    destino.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '1', '-i', '-', '-af', EQ, '-ar', str(SR),
                    '-c:a', 'pcm_s16le', str(destino)], input=y.tobytes(), check=True)
    log = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(destino), '-af', 'ebur128', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    lufs = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', log)[-1])
    edicao = ler(a.slug)
    edicao['audio']['voz'] = {'limpeza': 'leve', 'timbre': 'natural'}
    edicao['audio'].setdefault('voz_lufs', {})[nome] = lufs
    (p / 'edicao.json').write_text(json.dumps(edicao, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Voz limpa: {destino} ({lufs} LUFS; ruído medido em {pausas:.0f} s de pausas). Renderize.')


if __name__ == '__main__':
    main()
