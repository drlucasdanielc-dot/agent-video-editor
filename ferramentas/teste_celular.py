# /// script
# requires-python = ">=3.11"
# ///
"""Testes do botão "Celular": uv run ferramentas/teste_celular.py"""
import http.client
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import celular  # noqa: E402

ORIGINAL = celular.ip_da_rede  # antes de cada teste trocar por um IP de mentira


class Celular(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / 'a' / 'final').mkdir(parents=True)
        (self.raiz / 'a' / 'final' / 'Video A.mp4').write_bytes(b'0123456789' * 100)
        (self.raiz / 'a' / 'final' / 'Video A - reprovado.mp4').write_bytes(b'x')
        (self.raiz / 'a' / 'final' / 'Video A.md').write_text('notas internas')
        (self.raiz / 'a' / 'legenda.md').write_text('Legenda pronta\n\n---\nRevisão do CFO: segredo interno', encoding='utf-8')
        (self.raiz / '.novos' / 'final').mkdir(parents=True)
        (self.raiz / '.novos' / 'final' / 'escondido.mp4').write_bytes(b'x')
        (self.raiz / 'segredo.txt').write_text('fora da pasta final')
        for p in (mock.patch.object(celular, 'PROJETOS', self.raiz), mock.patch.object(celular, 'ip_da_rede', return_value='127.0.0.1')):
            p.start()
            self.addCleanup(p.stop)
        self.e = celular.ligar(porta=0)
        self.addCleanup(celular.desligar)
        self.porta = int(self.e['url'].split(':')[2].split('/')[0])
        self.token = self.e['url'].rstrip('/').rsplit('/', 1)[1]

    def tearDown(self):
        celular.desligar()
        self.tmp.cleanup()

    def pega(self, caminho, metodo='GET'):
        c = http.client.HTTPConnection('127.0.0.1', self.porta, timeout=5)
        c.request(metodo, caminho)
        r = c.getresponse()
        corpo = r.read()
        c.close()
        return r.status, r, corpo

    def test_sem_o_endereco_secreto_nao_ha_nada(self):
        for caminho in ('/', '/x/', '/x/v/a/Video%20A.mp4', f'/{self.token}x/', f'/{self.token[:-1]}/', '/api/projetos'):
            self.assertEqual(self.pega(caminho)[0], 404, caminho)

    def test_lista_so_o_que_deve(self):
        st, _, corpo = self.pega(f'/{self.token}/')
        t = corpo.decode()
        self.assertEqual(st, 200)
        self.assertIn('Video A.mp4', t)
        self.assertNotIn('reprovado', t)
        self.assertNotIn('escondido', t)
        self.assertNotIn('notas internas', t)

    def test_baixa_o_video(self):
        st, r, corpo = self.pega(f'/{self.token}/v/a/Video%20A.mp4')
        self.assertEqual(st, 200)
        self.assertEqual(len(corpo), 1000)
        self.assertIn('attachment', r.getheader('Content-Disposition'))

    def test_nao_sai_da_pasta_final(self):
        for caminho in (f'/{self.token}/v/a/..%2F..%2Fsegredo.txt', f'/{self.token}/v/..%2F/segredo.txt', f'/{self.token}/v/a/%2e%2e/Video%20A.mp4',
                        f'/{self.token}/v/a/Video%20A.md', f'/{self.token}/v/.novos/escondido.mp4', f'/{self.token}/v/a/..\\..\\segredo.txt',
                        f'/{self.token}/v/a%2F..%2F/x.mp4', f'/{self.token}/l/..%2Fa', f'/{self.token}/l/.novos'):
            self.assertEqual(self.pega(caminho)[0], 404, caminho)

    def test_atalho_para_fora_nao_vale(self):
        alvo = self.raiz / 'a' / 'final' / 'atalho.mp4'
        try:
            os.symlink(self.raiz / 'segredo.txt', alvo)
        except (OSError, NotImplementedError):
            self.skipTest('sem permissão para criar atalho neste Windows')
        self.assertEqual(self.pega(f'/{self.token}/v/a/atalho.mp4')[0], 404)

    def test_legenda_sem_a_revisao_interna(self):
        st, _, corpo = self.pega(f'/{self.token}/l/a')
        self.assertEqual(st, 200)
        self.assertIn('Legenda pronta', corpo.decode())
        self.assertNotIn('segredo interno', corpo.decode())

    def test_so_aceita_get_e_o_put_do_envio(self):
        for m in ('POST', 'DELETE', 'HEAD'):
            self.assertEqual(self.pega(f'/{self.token}/', m)[0], 501, m)
        self.assertEqual(self.pega(f'/{self.token}/', 'PUT')[0], 404)

    def envia(self, caminho, corpo, nome='gravado.mp4', extra=None):
        c = http.client.HTTPConnection('127.0.0.1', self.porta, timeout=5)
        h = {'X-Nome': nome, **(extra or {})}
        c.request('PUT', caminho, body=corpo, headers=h)
        r = c.getresponse()
        r.read()
        c.close()
        return r.status

    def test_recebe_o_bruto_na_caixa_de_entrada(self):
        self.assertEqual(self.envia(f'/{self.token}/enviar', b'v' * 5000), 200)
        self.assertEqual([a['nome'] for a in celular.entrada_listar()], ['gravado.mp4'])
        self.assertEqual((self.raiz / '.entrada' / 'gravado.mp4').read_bytes(), b'v' * 5000)
        self.assertEqual(self.envia(f'/{self.token}/enviar', b'w'), 200)  # mesmo nome: não sobrescreve
        self.assertEqual(sorted(a['nome'] for a in celular.entrada_listar()), ['gravado (2).mp4', 'gravado.mp4'])

    def test_envio_sem_segredo_ou_com_nome_ruim(self):
        self.assertEqual(self.envia('/errado/enviar', b'x'), 404)
        self.assertEqual(self.envia(f'/{self.token}/enviar', b'x', nome='virus.exe'), 422)
        self.assertEqual(self.envia(f'/{self.token}/enviar', b'x', nome='sem-extensao'), 422)
        self.assertEqual(self.envia(f'/{self.token}/outro', b'x'), 404)
        self.assertEqual(celular.entrada_listar(), [])

    def test_o_nome_nao_foge_da_caixa(self):
        for nome in ('..%2F..%2Ffora.mp4', '..\\..\\fora.mp4', '%2Fetc%2Fpasswd.mp4', 'a%2F..%2F..%2Fz.mp4'):
            self.assertEqual(self.envia(f'/{self.token}/enviar', b'x', nome=nome), 200, nome)
        self.assertFalse((self.raiz.parent / 'fora.mp4').exists())
        self.assertFalse((self.raiz / 'fora.mp4').exists())
        self.assertTrue(all(p.parent == self.raiz / '.entrada' for p in (self.raiz / '.entrada').iterdir()))
        for fora in ('..%2Fsegredo.txt', '../segredo.txt', '.hidden.mp4', 'a/b.mp4'):
            self.assertIsNone(celular.entrada_arquivo(fora))

    def test_limites_de_tamanho_e_de_quantidade(self):
        with mock.patch.object(celular, 'MAX', 100):
            self.assertEqual(self.envia(f'/{self.token}/enviar', b'x' * 101), 413)
        with mock.patch.object(celular, 'MAX_ARQUIVOS', 2):
            self.assertEqual(self.envia(f'/{self.token}/enviar', b'1', nome='a.mp4'), 200)
            self.assertEqual(self.envia(f'/{self.token}/enviar', b'1', nome='b.mp4'), 200)
            self.assertEqual(self.envia(f'/{self.token}/enviar', b'1', nome='c.mp4'), 409)

    def test_envio_cortado_no_meio_nao_deixa_arquivo(self):
        c = http.client.HTTPConnection('127.0.0.1', self.porta, timeout=5)
        c.putrequest('PUT', f'/{self.token}/enviar')
        c.putheader('X-Nome', 'cortado.mp4')
        c.putheader('Content-Length', '5000')
        c.endheaders()
        c.send(b'x' * 100)
        c.close()
        time.sleep(1)
        self.assertEqual(celular.entrada_listar(), [])
        self.assertEqual(list((self.raiz / '.entrada').glob('*')) if (self.raiz / '.entrada').exists() else [], [])

    def test_a_pagina_tem_o_envio(self):
        self.assertIn('enviar', self.pega(f'/{self.token}/')[2].decode())

    def test_desligar_fecha_a_porta(self):
        celular.desligar()
        with self.assertRaises(OSError):
            http.client.HTTPConnection('127.0.0.1', self.porta, timeout=2).request('GET', '/')
        self.assertFalse(celular.estado()['ligado'])

    def test_desliga_sozinho(self):
        celular.desligar()
        with mock.patch.object(celular, 'ip_da_rede', return_value='127.0.0.1'):
            celular.ligar(minutos=0.02, porta=0)
        time.sleep(2)
        self.assertFalse(celular.estado()['ligado'])

    def test_cada_vez_ligado_tem_um_segredo_novo(self):
        celular.desligar()
        outro = celular.ligar(porta=0)['url'].rstrip('/').rsplit('/', 1)[1]
        self.assertNotEqual(outro, self.token)
        self.assertGreaterEqual(len(outro), 20)

    def test_recusa_rede_que_nao_e_privada(self):
        for ip, deve_recusar in (('8.8.8.8', True), ('127.0.0.1', True), ('192.168.0.20', False), ('10.0.0.5', False)):
            falso = mock.MagicMock()
            falso.getsockname.return_value = (ip, 1)
            with mock.patch.object(celular.socket, 'socket', return_value=falso):
                if deve_recusar:
                    with self.assertRaises(celular.Erro):
                        ORIGINAL()
                else:
                    self.assertEqual(ORIGINAL(), ip)


if __name__ == '__main__':
    unittest.main()
