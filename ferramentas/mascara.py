# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "onnxruntime"]
# ///
"""A máscara da pessoa (recorte automático, sem pano verde) de um trecho de vídeo, pelo RVM.

    uv run ferramentas/mascara.py <video> <saida.mp4> [--inicio s] [--duracao s] [--altura 720]

Sai um vídeo cinza (branco = pessoa, borda macia, com cabelo e mãos) com o trecho já cortado: o quadro 0 é o `inicio`.
Usado pelo `cena.py` com `"recorte": {"metodo": "rvm"}`. Precisa de `biblioteca/modelos/rvm_mobilenetv3_fp32.onnx`.
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import recorte  # noqa: E402


def gerar(video: Path, destino: Path, inicio: float = 0, duracao: float | None = None, altura: int = 720) -> Path:
    if not recorte.RVM.exists():
        raise SystemExit(f'Falta o modelo de recorte: {recorte.RVM}')
    destino.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        trecho = Path(t) / 'trecho.mp4'
        cmd = ['ffmpeg', '-v', 'error', '-y', '-ss', str(inicio)] + (['-t', str(duracao)] if duracao else []) + [
            '-i', str(video), '-an', '-vf', f'scale=-2:{altura},fps=30', '-c:v', 'libx264', '-crf', '12', '-preset', 'ultrafast', str(trecho)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit('ffmpeg falhou ao cortar o trecho: ' + r.stderr[-300:])
        recorte.segmentar_rvm(trecho, destino)
    return destino


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('saida')
    ap.add_argument('--inicio', type=float, default=0)
    ap.add_argument('--duracao', type=float)
    ap.add_argument('--altura', type=int, default=720)
    a = ap.parse_args()
    print(gerar(Path(a.video), Path(a.saida), a.inicio, a.duracao, a.altura))
