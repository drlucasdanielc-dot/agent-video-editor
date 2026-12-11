# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy"]
# ///
"""A limpeza de voz roda neste computador? uv run ferramentas/teste_voz.py (a 1ª vez baixa o DeepFilterNet)."""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import voz  # noqa: E402


def volume(arq: Path) -> float:
    r = subprocess.run(['ffmpeg', '-i', str(arq), '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True, errors='replace')
    return float(re.search(r'mean_volume: (-?[\d.]+) dB', r.stderr).group(1))


class Limpeza(unittest.TestCase):
    def test_o_deepfilternet_baixa_o_ruido(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruido, limpo = Path(tmp) / 'ruido.wav', Path(tmp) / 'limpo.wav'
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'anoisesrc=color=pink:amplitude=0.1:duration=3:sample_rate=48000',
                            '-ac', '1', str(ruido)], check=True)
            voz.limpar(ruido, limpo, 'forte')
            self.assertLess(volume(limpo), volume(ruido) - 6)


if __name__ == '__main__':
    unittest.main()
