# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "pillow", "opencv-python", "fonttools[woff]"]
# ///
"""Testes do estilo Dramático: uv run ferramentas/teste_dramatico.py"""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import dramatico as d  # noqa: E402

PLANOS = [{'id': 'p1', 'ini': 0.0, 'fim': 2.0}, {'id': 'p2', 'ini': 2.0, 'fim': 4.0}]
PALAVRAS = [{'id': 'w1', 'ini': 0.1, 'fim': 0.4, 'texto': 'siso'}]


def spec(**cena):
    return {'cenas': {'p1': {'cena': 'gancho', 'linhas': [{'texto': 'SISO', 'em': 'w1'}], **cena}}}


class Validar(unittest.TestCase):
    def falha(self, s, trecho, pedidos=('p1',)):
        with self.assertRaises(SystemExit) as e:
            d.validar(s, PLANOS, set(pedidos), PALAVRAS)
        self.assertIn(trecho, str(e.exception))

    def test_o_certo_passa(self):
        d.validar(spec(), PLANOS, {'p1'}, PALAVRAS)
        d.validar({'cenas': {'p1': {'cena': 'pb'}}}, PLANOS, {'p1'}, PALAVRAS)

    def test_erros_dizem_o_que_arrumar(self):
        self.falha({'cenas': {}}, 'vazio')
        self.falha(spec(cena='neon'), 'neon')
        self.falha(spec(), 'Insert tela cheia', pedidos=())
        self.falha(spec(linhas=[{'texto': 'X', 'em': 'w9'}]), 'w9')
        self.falha(spec(linhas=[]), 'linhas')
        self.falha(spec(linhas=[{'texto': 'X', 'em': 'w1', 'estilo': 'torta'}]), 'torta')


class Posicao(unittest.TestCase):
    def test_acha_o_topo_e_o_centro_da_cabeca(self):
        m = np.zeros((1920, 1080), np.float32)
        m[400:700, 600:800] = 1  # a cabeça
        m[700:1920, 200:1000] = 1
        topo, cx = d.posicao(m)
        self.assertAlmostEqual(topo, 400, delta=4)
        self.assertAlmostEqual(cx, 700, delta=6)

    def test_sem_ninguem_fica_no_padrao(self):
        self.assertEqual(d.posicao(np.zeros((1920, 1080), np.float32)), (d.H * 0.2, d.W / 2))

    def test_nunca_sobe_a_ponto_de_abrir_um_buraco_embaixo(self):
        z, dx, dy = d.enquadrar('close', 900, 540)
        self.assertGreaterEqual(dy, 0)
        self.assertLessEqual(abs(dx), d.W / 2 * (z - 1) + 10)


class Trechos(unittest.TestCase):
    CLIPES = [{'inicio': 10.0, 'fim': 12.0}, {'inicio': 50.0, 'fim': 53.0}]

    def test_conta_quadros_a_30_e_atravessa_o_corte(self):
        self.assertEqual(d.trechos(self.CLIPES, 1.5, 60), [(11.5, 15), (50.0, 45)])

    def test_o_que_sobra_no_fim_fica_no_ultimo(self):
        self.assertEqual(d.trechos(self.CLIPES, 4.5, 30), [(52.5, 30)])


class Texto(unittest.TestCase):
    def test_palavra_longa_encolhe_para_caber(self):
        peca = d.ajustar('OTORRINOLARINGOLOGISTA', 'verde', 250, 460)
        self.assertLessEqual(peca.width - 2 * d.MARGEM, 460)


if __name__ == '__main__':
    unittest.main()
