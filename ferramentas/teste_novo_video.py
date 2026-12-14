# /// script
# requires-python = ">=3.11"
# ///
"""Testes do botão "Novo vídeo": uv run ferramentas/teste_novo_video.py"""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import novo_video  # noqa: E402

# um "preparar" de mentira: cria o projeto com o edicao.json (ou para no meio, ou falha)
PREPARA = r'''
import sys, time, pathlib
pasta, modo = pathlib.Path(sys.argv[1]), sys.argv[2]
pasta.mkdir(parents=True, exist_ok=True)
(pasta / 'meio').write_text('x')
print('  transcrição ok', flush=True)
if modo == 'lento': time.sleep(30)
if modo == 'falha': sys.exit('sem chave da ElevenLabs')
(pasta / 'edicao.json').write_text('{}')
'''


class Novo(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.projetos = Path(self.tmp.name)
        self.sessoes, self.modo, self.entrega = [], 'ok', True
        self.lixo = []
        self.claude = {'rodando': False, 'passo': None, 'erro': None}
        for alvo, nome, valor in [
                (novo_video, 'PROJETOS', self.projetos),
                (novo_video, 'comando', lambda r: [sys.executable, '-c', PREPARA, str(self.projetos / r['slug']), self.modo]),
                (novo_video.claude_app, 'iniciar', self.sessao),
                (novo_video.claude_app, 'estado', lambda s: self.claude),
                (novo_video.claude_app, 'parar', lambda: None),
                (novo_video, 'para_lixeira', lambda pastas, *a, **k: self.lixo.extend(p.name for p in pastas))]:
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        for r in novo_video.listar():
            novo_video.parar(r['slug'])
        novo_video.esquecer()
        for _ in range(50):
            try:
                return self.tmp.cleanup()
            except OSError:
                time.sleep(0.1)

    def sessao(self, slug, pedido=None):
        self.sessoes.append((slug, pedido))
        if self.entrega:
            v = self.projetos / slug / 'versoes' / 'v1'
            v.mkdir(parents=True)
            (v / 'proxy.mp4').write_text('x')

    def novo(self, nome='Siso incluso', briefing='falar do siso'):
        slug = novo_video.criar(nome, briefing, 'bruto.MOV')
        novo_video.video(slug).write_bytes(b'video')
        return slug

    def esperar(self):
        fim = time.time() + 15
        while novo_video.rodando() and time.time() < fim:
            time.sleep(0.05)

    def test_prepara_edita_e_some_da_lista(self):
        slug = self.novo()
        self.assertEqual(slug, 'siso-incluso')
        arquivo = novo_video.video(slug)
        novo_video.iniciar(slug)
        self.esperar()
        self.assertEqual([s for s, _ in self.sessoes], [slug])
        self.assertIn(slug, self.sessoes[0][1])
        self.assertIn('odonto', self.sessoes[0][1])
        self.assertEqual(novo_video.listar(), [])
        self.assertFalse(arquivo.exists())

    def test_o_estilo_escolhido_chega_ao_pedido(self):
        slug = novo_video.criar('Siso', '', 'a.mp4', 'dramatico')
        novo_video.video(slug).write_bytes(b'video')
        novo_video.iniciar(slug)
        self.esperar()
        self.assertIn('19-dramatico.md', self.sessoes[0][1])

    def test_estilo_desconhecido_e_recusado(self):
        with self.assertRaises(ValueError):
            novo_video.criar('Siso', '', 'a.mp4', 'neon')

    def test_pedido_antigo_sem_estilo_e_automatico(self):
        self.assertEqual(novo_video.pedido({'slug': 'x'}), novo_video.PEDIDO.format(slug='x'))

    def test_nome_repetido_nao_toca_o_que_existe(self):
        (self.projetos / 'siso-incluso').mkdir()
        self.assertEqual(self.novo(), 'siso-incluso-2')

    def test_recusa_nome_vazio_e_arquivo_que_nao_e_video(self):
        with self.assertRaises(ValueError):
            novo_video.criar('  ', '', 'a.mp4')
        with self.assertRaises(ValueError):
            novo_video.criar('Siso', '', 'a.pdf')

    def test_falha_no_preparo_fica_no_card_e_tenta_de_novo(self):
        self.modo = 'falha'
        slug = self.novo()
        novo_video.iniciar(slug)
        self.esperar()
        (card,) = novo_video.listar()
        self.assertIn('ElevenLabs', card['erro'])
        self.assertEqual(self.sessoes, [])
        self.modo = 'ok'
        novo_video.iniciar(slug)
        self.esperar()
        self.assertEqual(len(self.sessoes), 1)

    def test_parar_no_preparo_nao_abre_a_sessao(self):
        self.modo = 'lento'
        slug = self.novo()
        novo_video.iniciar(slug)
        with self.assertRaises(novo_video.Ocupado):
            novo_video.iniciar(slug)
        novo_video.parar(slug)
        self.esperar()
        time.sleep(0.3)
        self.assertEqual(self.sessoes, [])
        (card,) = novo_video.listar()
        self.assertEqual((card['rodando'], card['erro']), (False, None))

    def test_sessao_que_nao_entrega_vira_erro_e_nao_prepara_de_novo(self):
        self.entrega = False
        slug = self.novo()
        novo_video.iniciar(slug)
        self.esperar()
        (card,) = novo_video.listar()
        self.assertIn('v1', card['erro'])
        self.modo = 'falha'  # se preparasse de novo, falharia
        self.entrega = True
        novo_video.iniciar(slug)
        self.esperar()
        self.assertEqual((len(self.sessoes), novo_video.listar()), (2, []))

    def test_depois_de_reiniciar_o_card_volta_parado(self):
        self.novo()
        novo_video.esquecer()
        (card,) = novo_video.listar()
        self.assertFalse(card['rodando'])

    def test_descartar_manda_o_projeto_para_a_lixeira(self):
        self.entrega = False
        slug = self.novo()
        novo_video.iniciar(slug)
        self.esperar()
        novo_video.descartar(slug)
        self.assertEqual((self.lixo, novo_video.listar()), ([slug], []))


if __name__ == '__main__':
    unittest.main()
