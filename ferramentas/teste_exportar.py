# /// script
# requires-python = ">=3.11"
# ///
"""Testes do botão "Exportar final" e do "Abrir os exports": uv run ferramentas/teste_exportar.py"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import base  # noqa: E402
import exportar  # noqa: E402


class Passos(unittest.TestCase):
    """O que o export faz, com os scripts de mentira: o render grava em final/, o juntar grava o --saida."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name) / 'v'
        (self.p / 'final').mkdir(parents=True)
        self.edicao({'nome': 'Meu video'})
        self.chamadas, self.falha = [], None
        antigo = self.p / 'final' / 'de antes.mp4'
        antigo.write_text('x')
        os.utime(antigo, (1, 1))

    def tearDown(self):
        self.tmp.cleanup()

    def edicao(self, d):
        (self.p / 'edicao.json').write_text(json.dumps(d), encoding='utf-8')

    def rodar(self, script, *args):
        self.chamadas.append((script, *args))
        if script == self.falha:
            return 1
        if script == 'render.py':
            (self.p / 'final' / 'Meu video.mp4').write_text('corpo')
            (self.p / 'final' / 'Meu video.md').write_text('fala')
        if script == 'juntar.py':
            Path(args[args.index('--saida') + 1]).write_text('completo')
        return 0

    def exportar(self, **k):
        return exportar.exportar('v', pasta=self.p, rodar=self.rodar, **k)

    def test_renderiza_confere_e_junta_em_1080(self):
        prontos = self.exportar()
        self.assertEqual([c[0] for c in self.chamadas], ['render.py', 'conferir.py', 'juntar.py'])
        self.assertEqual(self.chamadas[0], ('render.py', 'v', '--final'))
        self.assertEqual([x.name for x in prontos], ['Meu video.mp4'])
        self.assertEqual((self.p / 'final' / 'Meu video.mp4').read_text(), 'completo')
        self.assertEqual((self.p / '.cache' / 'final' / 'Meu video - sem vinhetas.mp4').read_text(), 'corpo')
        self.assertEqual((self.p / 'final' / 'de antes.mp4').read_text(), 'x')
        self.assertEqual(json.loads((self.p / 'edicao.json').read_text(encoding='utf-8'))['final'], '1080')

    def test_nao_troca_o_tamanho_ja_escolhido(self):
        self.edicao({'nome': 'Meu video', 'final': '4k'})
        self.exportar()
        self.assertEqual(json.loads((self.p / 'edicao.json').read_text(encoding='utf-8'))['final'], '4k')

    def test_conferencia_reprovada_tira_o_video_de_final(self):
        self.falha = 'conferir.py'
        with self.assertRaisesRegex(exportar.Falhou, 'conferência'):
            self.exportar()
        self.assertFalse((self.p / 'final' / 'Meu video.mp4').exists())
        self.assertTrue((self.p / '.cache' / 'final' / 'Meu video - reprovado.mp4').exists())

    def test_render_que_falha_para_tudo(self):
        self.falha = 'render.py'
        with self.assertRaises(exportar.Falhou):
            self.exportar()
        self.assertEqual(len(self.chamadas), 1)

    def test_cta_sai_sem_vinhetas(self):
        self.exportar(vinhetas=False)
        self.assertNotIn('juntar.py', [c[0] for c in self.chamadas])
        self.assertEqual((self.p / 'final' / 'Meu video.mp4').read_text(), 'corpo')

    def test_com_saidas_exporta_todas(self):
        self.edicao({'nome': 'Meu video', 'saidas': [{'id': 'a', 'destino': 'LP', 'final': {'tipo': 'nenhum'}}]})
        self.exportar()
        self.assertEqual(self.chamadas[0], ('render.py', 'v', '--saidas'))


class Envio(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        (Path(self.tmp.name) / 'v').mkdir()
        self.projetos = mock.patch.object(exportar, 'PROJETOS', Path(self.tmp.name))
        self.projetos.start()

    def tearDown(self):
        exportar.parar()
        exportar.esquecer()
        self.projetos.stop()
        for _ in range(50):
            try:
                return self.tmp.cleanup()
            except OSError:
                time.sleep(0.1)

    def iniciar(self, codigo):
        with mock.patch.object(exportar, 'comando', return_value=[sys.executable, '-c', codigo]):
            exportar.iniciar('v')

    def esperar(self):
        fim = time.time() + 15
        while exportar.estado('v')['rodando'] and time.time() < fim:
            time.sleep(0.1)
        return exportar.estado('v')

    def test_etapa_enquanto_roda_e_um_por_vez(self):
        self.iniciar('import time; print("== Renderizando", flush=True); time.sleep(30)')
        fim = time.time() + 15
        while exportar.estado('v')['etapa'] != 'Renderizando' and time.time() < fim:
            time.sleep(0.1)
        self.assertEqual(exportar.estado('v')['etapa'], 'Renderizando')
        with self.assertRaises(exportar.Ocupado):
            self.iniciar('pass')
        exportar.parar()
        e = exportar.estado('v')
        self.assertEqual((e['rodando'], e['erro']), (False, None))

    def test_pronto(self):
        self.iniciar('print("== Renderizando"); print("PRONTO Meu video.mp4")')
        e = self.esperar()
        self.assertEqual((e['erro'], e['prontos']), (None, ['Meu video.mp4']))

    def test_erro_mostra_a_ultima_linha(self):
        self.iniciar('import sys; print("== Conferindo"); sys.exit("a conferência reprovou")')
        self.assertIn('a conferência reprovou', self.esperar()['erro'])


class Pasta(unittest.TestCase):
    def test_abre_no_explorador_do_windows(self):
        with mock.patch.object(base.os, 'name', 'nt'), mock.patch.object(base.os, 'startfile', create=True) as abre:
            base.abrir_pasta(Path('x'))
        abre.assert_called_once_with('x')

    def test_vivo(self):
        self.assertTrue(base.vivo(os.getpid()))
        self.assertFalse(base.vivo(999999999))


if __name__ == '__main__':
    unittest.main()
