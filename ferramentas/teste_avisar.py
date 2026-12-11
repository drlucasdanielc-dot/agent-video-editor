# /// script
# requires-python = ">=3.11"
# ///
"""Testes do aviso do Windows: uv run ferramentas/teste_avisar.py"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import avisar  # noqa: E402
import claude_app  # noqa: E402
import exportar  # noqa: E402


class Aviso(unittest.TestCase):
    def test_desligado_nao_abre_nada(self):
        with mock.patch.object(avisar.subprocess, 'Popen') as p:
            avisar.avisar('a', 'b')
        p.assert_not_called()

    def test_texto_vai_fora_do_comando(self):
        with mock.patch.object(avisar, 'LIGADO', True), mock.patch.object(avisar.os, 'name', 'nt'), \
                mock.patch.object(avisar.subprocess, 'Popen') as p:
            avisar.avisar('Pronto', "x'; Remove-Item y; '")
        self.assertNotIn('Remove-Item', ' '.join(p.call_args.args[0]))
        self.assertEqual(p.call_args.kwargs['env']['AVISO_TEXTO'], "x'; Remove-Item y; '")


class QuandoAvisa(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        (Path(self.tmp.name) / 'v').mkdir()
        self.avisos = []
        for alvo, nome, valor in [(claude_app, 'PROJETOS', Path(self.tmp.name)), (exportar, 'PROJETOS', Path(self.tmp.name)),
                                  (avisar, 'avisar', lambda t, x: self.avisos.append((t, x)))]:
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        claude_app.parar()
        exportar.parar()
        claude_app.esquecer()
        exportar.esquecer()
        time.sleep(0.3)
        try:
            self.tmp.cleanup()
        except OSError:
            pass

    def esperar(self, n=1):
        fim = time.time() + 10
        while len(self.avisos) < n and time.time() < fim:
            time.sleep(0.05)
        time.sleep(0.2)

    def claude(self, codigo, **k):
        with mock.patch.object(claude_app, 'COMANDO', [sys.executable, '-c', codigo]):
            claude_app.iniciar('v', **k)

    def export(self, codigo):
        with mock.patch.object(exportar, 'comando', return_value=[sys.executable, '-c', codigo]):
            exportar.iniciar('v')

    def test_comentarios_aplicados(self):
        self.claude('pass')
        self.esperar()
        self.assertEqual(len(self.avisos), 1)
        self.assertIn('v', self.avisos[0][1])

    def test_sessao_do_video_novo_nao_avisa_por_conta_propria(self):
        self.claude('pass', pedido='editar')
        time.sleep(1.5)
        self.assertEqual(self.avisos, [])

    def test_export_pronto_e_com_erro(self):
        self.export('print("PRONTO a.mp4")')
        self.esperar()
        self.export('import sys; sys.exit("quebrou")')
        self.esperar(2)
        self.assertEqual([t for t, _ in self.avisos], ['Vídeo final pronto', 'O export parou'])

    def test_parado_nao_avisa(self):
        self.export('import time; time.sleep(30)')
        exportar.parar()
        self.claude('import time; time.sleep(30)')
        claude_app.parar()
        time.sleep(1)
        self.assertEqual(self.avisos, [])


if __name__ == '__main__':
    unittest.main()
