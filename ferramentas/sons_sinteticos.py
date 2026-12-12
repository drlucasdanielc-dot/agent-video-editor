# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy"]
# ///
"""Sons sintetizados do zero (sem amostra de terceiros: licença própria), para as animações de anatomia.

    uv run ferramentas/sons_sinteticos.py            gera e registra os que faltam em biblioteca/sons
    uv run ferramentas/sons_sinteticos.py --refazer  gera de novo (mesma semente: sai igual)

- `crepitacao-atm`: crepitação da articulação, parecida com papel sendo amassado (rajadas de ruído curtas e brilhantes,
  que ficam mais densas e depois se espaçam).
- `estalo-atm`: o estalo seco do disco voltando ao lugar (um clique curto com um pouco de corpo grave).
Cada um vira `.m4a` e entra no `catalogo.json` com `origem` = "sintetizado (ferramentas/sons_sinteticos.py)".
"""
import argparse
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import base  # noqa: E402

SR = 48000
ORIGEM = 'sintetizado (ferramentas/sons_sinteticos.py)'


def normalizar(x: np.ndarray, pico: float = 0.8) -> np.ndarray:
    return x / max(1e-9, float(np.abs(x).max())) * pico


def crepitacao(dur: float = 1.3, semente: int = 7) -> np.ndarray:
    rng = np.random.default_rng(semente)
    n = int(SR * dur)
    saida = np.zeros(n)
    # densidade de rajadas por segundo: sobe, segura e desce (o papel sendo amassado e solto)
    t = np.linspace(0, 1, n)
    dens = 25 + 180 * np.sin(np.pi * t) ** 1.5
    quando = [0.0]
    while quando[-1] < dur:
        quando.append(quando[-1] + rng.exponential(1 / dens[min(n - 1, int(quando[-1] * SR))]))
    for q in quando[:-1]:
        i = int(q * SR)
        tam = int(SR * rng.uniform(0.0015, 0.012))
        env = np.exp(-np.arange(tam) / (tam / rng.uniform(3, 7)))
        ruido = np.diff(rng.standard_normal(tam + 1))  # derivada do ruído: mais brilho (o crepitar é agudo)
        saida[i:i + tam] += (ruido * env * rng.uniform(0.15, 1.0))[:max(0, n - i)]
    saida = np.convolve(saida, [1, -0.6])[:n]  # realça os agudos
    fade = np.minimum(1, np.minimum(np.arange(n), n - np.arange(n)) / (0.02 * SR))
    return normalizar(saida * fade, 0.7)


def estalo(dur: float = 0.22, semente: int = 3) -> np.ndarray:
    rng = np.random.default_rng(semente)
    n = int(SR * dur)
    t = np.arange(n) / SR
    clique = rng.standard_normal(n) * np.exp(-t / 0.0025)           # o estalo agudo
    corpo = np.sin(2 * np.pi * 180 * t) * np.exp(-t / 0.035) * 0.55   # o corpo grave, curto
    meio = np.sin(2 * np.pi * 1100 * t) * np.exp(-t / 0.008) * 0.35
    return normalizar(clique * 0.9 + corpo + meio, 0.85)


SONS = {
    'crepitacao-atm': ('Crepitação da articulação (papel amassado)', 'crepitacao', crepitacao, 0.05),
    'estalo-atm': ('Estalo da articulação', 'estalo', estalo, 0.003),
}


def gravar_m4a(x: np.ndarray, destino: Path) -> None:
    with tempfile.TemporaryDirectory() as t:
        wav = Path(t) / 'x.wav'
        with wave.open(str(wav), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
        r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-c:a', 'aac', '-b:a', '160k', str(destino)],
                           capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr[-400:])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--refazer', action='store_true')
    a = ap.parse_args()
    pasta = base.BIBLIOTECA / 'sons'
    pasta.mkdir(parents=True, exist_ok=True)
    cat_arq = pasta / 'catalogo.json'
    catalogo = json.loads(cat_arq.read_text(encoding='utf-8')) if cat_arq.exists() else []
    ids = {c['id']: c for c in catalogo}
    for id_, (nome, familia, f, ataque) in SONS.items():
        destino = pasta / f'{id_}.m4a'
        if destino.exists() and id_ in ids and not a.refazer:
            print(f'{id_}: já existe')
            continue
        x = f()
        gravar_m4a(x, destino)
        reg = {'id': id_, 'nome': nome, 'familia': familia, 'duracao': round(len(x) / SR, 3), 'ataque': ataque, 'origem': ORIGEM}
        if id_ in ids:
            ids[id_].update(reg)
        else:
            catalogo.append(reg)
        print(f'{id_}: {reg["duracao"]} s -> {destino.name}')
    cat_arq.write_text(json.dumps(catalogo, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
