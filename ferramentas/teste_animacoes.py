# /// script
# requires-python = ">=3.12"
# ///
"""Testes do catálogo de animações e dos sons sintetizados: uv run ferramentas/teste_animacoes.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import animacoes  # noqa: E402


class Catalogo(unittest.TestCase):
    def test_acha_pelo_tema_mesmo_sem_acento(self):
        self.assertEqual(animacoes.buscar('ortognatica')[0]['id'], 'osteotomia-3d')
        self.assertEqual(animacoes.buscar('disfuncao temporomandibular')[0]['id'], 'dtm-3d')
        self.assertEqual(animacoes.buscar('estalo')[0]['id'], 'dtm-3d')

    def test_busca_sem_resultado_e_lista_completa(self):
        self.assertEqual(animacoes.buscar('xyzxyz'), [])
        self.assertGreater(len(animacoes.buscar(None)), 30)

    def test_acha_anestesia(self):
        self.assertEqual(animacoes.buscar('medo de anestesia')[0]['id'], 'carpule-3d')

    def test_parametros_vem_com_padrao(self):
        a = next(x for x in animacoes.todas() if x['id'] == 'dtm-3d')
        self.assertEqual(a['parametros']['abertura_max']['padrao'], '22')
        self.assertIn('estalo', a['sons'])
        self.assertTrue(a['pedido'])

    def test_todo_preset_do_catalogo_le_sem_erro(self):
        for a in animacoes.todas():
            self.assertTrue(a['nome'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
