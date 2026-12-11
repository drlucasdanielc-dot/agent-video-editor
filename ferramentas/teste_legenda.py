# /// script
# requires-python = ">=3.11"
# ///
"""Testes do botão "Legenda do post": uv run ferramentas/teste_legenda.py"""
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import avisar  # noqa: E402
import claude_app  # noqa: E402
import legenda  # noqa: E402


class Legenda(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        (Path(self.tmp.name) / 'v').mkdir()
        self.avisos = []
        for alvo, nome, valor in [(claude_app, 'PROJETOS', Path(self.tmp.name)), (legenda, 'PROJETOS', Path(self.tmp.name)),
                                  (avisar, 'avisar', lambda t, x: self.avisos.append(t))]:
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        claude_app.parar()
        claude_app.esquecer()
        time.sleep(0.3)
        try:
            self.tmp.cleanup()
        except OSError:
            pass

    def test_sem_arquivo_nao_ha_legenda(self):
        self.assertIsNone(legenda.texto('v'))

    def test_separa_a_legenda_da_revisao(self):
        legenda.arquivo('v').write_text('Primeira linha\n\ncorpo #tag\n\n---\nRevisão do CFO: nada a mudar\nAtenção: termo de imagem', encoding='utf-8')
        t = legenda.texto('v')
        self.assertEqual(t['legenda'], 'Primeira linha\n\ncorpo #tag')
        self.assertTrue(t['notas'].startswith('Revisão do CFO'))
        self.assertNotIn('---', t['notas'])

    def test_o_pedido_manda_ler_as_duas_skills_e_nao_rodar_comandos(self):
        pedido = legenda.PEDIDO.format(slug='v', caption=legenda.SKILLS / 'ig-caption' / 'SKILL.md', cfo=legenda.SKILLS / 'ig-cfo' / 'SKILL.md')
        for trecho in ('ig-caption', 'ig-cfo', 'projetos/v/legenda.md', 'transcricao.json', 'Não rode'):
            self.assertIn(trecho, pedido)

    def test_avisa_com_o_titulo_proprio_ao_fim(self):
        capturado = []
        real = claude_app.iniciar

        def com_pedido(slug, pedido=None, aviso=None):
            capturado.append(pedido)
            with mock.patch.object(claude_app, 'COMANDO', [sys.executable, '-c', 'pass']):
                real(slug, pedido=pedido, aviso=aviso)
        with mock.patch.object(claude_app, 'iniciar', com_pedido):
            legenda.iniciar('v')
        fim = time.time() + 10
        while not self.avisos and time.time() < fim:
            time.sleep(0.05)
        self.assertIn('v', capturado[0])
        self.assertEqual(self.avisos, ['A legenda está pronta'])


if __name__ == '__main__':
    unittest.main()
