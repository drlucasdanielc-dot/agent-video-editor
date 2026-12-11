# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["mediapipe>=1.1.0", "numpy", "httpx"]
# ///
"""O recorte 9:16 de um bruto deitado: uv run ferramentas/teste_enquadramento.py"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import enquadramento  # noqa: E402
from base import inspecionar  # noqa: E402


class Recorte(unittest.TestCase):
    def test_gera_o_9x16_com_o_caminho_do_sistema(self):
        with tempfile.TemporaryDirectory() as tmp:
            pasta = Path(tmp) / "pasta d'um teste, com [sinais]"
            pasta.mkdir()
            original, destino = pasta / 'original.mp4', pasta / 'midia' / 'bruto_9x16.mp4'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=size=848x480:rate=30:duration=1', str(original)], check=True)
            enquadramento.renderizar(original, destino, [0.3, 0.6], 2, inspecionar(original))
            saida = inspecionar(destino)
            self.assertEqual((saida['largura'], saida['altura']), (enquadramento.largura_recorte(848, 480), 480))


if __name__ == '__main__':
    unittest.main()
