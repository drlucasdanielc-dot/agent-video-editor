# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.63.0"]
# ///
"""Testes da cena (cena.py): uv run ferramentas/teste_cena.py   (material 100% fictício, gerado na hora)"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import base  # noqa: E402
import cena  # noqa: E402

FRASE = 'Pessoal estão vendo esse crânio aqui Ele tem uma classe três O nosso trabalho é devolver esse paciente à classe um'.split()


def material(pasta: Path, segundos: int = 6) -> None:
    """Um vídeo 9:16 com fundo verde e um "apresentador" de caixas, com som, e uma transcrição inventada."""
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=0x00b140:s=1080x1920:r=30:d={segundos}',
                    '-f', 'lavfi', '-i', f'sine=frequency=220:duration={segundos}',
                    '-vf', 'drawbox=x=300:y=900:w=480:h=1020:color=0x2d5a8c:t=fill,drawbox=x=430:y=620:w=220:h=260:color=0xe0b090:t=fill',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', str(pasta / 'ator.mp4')], check=True)
    t, ps = 0.4, []
    for p in FRASE:
        ps.append({'texto': p, 'inicio': round(t, 2), 'fim': round(t + 0.3, 2)})
        t += 0.38
    (pasta / 'transcricao.json').write_text(json.dumps({'palavras': ps}, ensure_ascii=False), encoding='utf-8')


def cena_json(pasta: Path, **extra) -> Path:
    c = {'nome': 't', 'video': 'ator.mp4', 'transcricao': 'transcricao.json', 'formato': '9:16',
         'recorte': {'metodo': 'chroma', 'cor': '#00b140'}, 'fundo': {'tipo': 'cor', 'cor': '#14233b'},
         'animacoes': [{'preset': 'osteotomia-3d', 'entra': {'palavra': 'crânio'}, 'acao': 'devolver', 'duracao': 3,
                        'valores': {'tipo': 'classe2', 'mandibula_avanco': '9'}}], **extra}
    p = pasta / 'cena.json'
    p.write_text(json.dumps(c, ensure_ascii=False), encoding='utf-8')
    return p


class Configuracao(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Path(self.tmp.name)
        material(self.p, 3)

    def tearDown(self):
        self.tmp.cleanup()

    def test_palavra_com_acento_e_ocorrencia(self):
        ps = cena.palavras_da(cena.ler_cena(cena_json(self.p)))
        self.assertEqual(cena.achar_palavra(ps, 'cranio')['texto'], 'crânio')
        self.assertLess(cena.achar_palavra(ps, 'classe', 1)['ini'], cena.achar_palavra(ps, 'classe', 2)['ini'])
        with self.assertRaises(ValueError):
            cena.achar_palavra(ps, 'inexistente')

    def test_plano_prende_a_animacao_na_palavra_e_a_fala_fica_relativa(self):
        c = cena.ler_cena(cena_json(self.p))
        plano = cena.planejar(c, 20.0)[0]
        crânio = cena.achar_palavra(cena.palavras_da(c), 'crânio')['ini']
        self.assertAlmostEqual(plano['t0'], crânio, places=2)
        self.assertEqual(plano['valores']['palavra_cirurgia'], 'devolver')
        self.assertTrue(all(p['ini'] >= -3 for p in plano['fala']))
        self.assertEqual(plano['valores']['mandibula_avanco'], '9')  # os parâmetros passam sem mexer

    def test_entra_por_segundo_e_duracao_limitada_ao_video(self):
        c = cena.ler_cena(cena_json(self.p, animacoes=[{'preset': 'osteotomia-3d', 'entra': {'segundo': 2}, 'duracao': 50}]))
        a = cena.planejar(c, 3.0)[0]
        self.assertEqual(a['t0'], 2.0)
        self.assertLessEqual(a['duracao'], 1.0)

    def test_animacao_de_dtm_entra_pelo_catalogo(self):
        c = cena.ler_cena(cena_json(self.p, animacoes=[{'preset': 'dtm-3d', 'entra': {'palavra': 'classe'}, 'duracao': 5}]))
        a = cena.planejar(c, 20.0)[0]
        self.assertEqual(a['preset'], 'dtm-3d')
        self.assertEqual(a['nome'], 'ATM estalando (DTM)')

    def test_tela_cheia_centraliza_e_aumenta_mas_respeita_o_que_foi_pedido(self):
        c = cena.ler_cena(cena_json(self.p, animacoes=[{'preset': 'osteotomia-3d', 'entra': {'segundo': 1}, 'tela_cheia': True,
                                                         'valores': {'tamanho': '2'}}]))
        a = cena.planejar(c, 10.0)[0]
        self.assertTrue(a['tela_cheia'])
        self.assertEqual(a['valores']['posicao'], 'centro')
        self.assertEqual(a['valores']['tamanho'], '2')

    def test_mascara_rvm_reaproveita_a_ja_calculada(self):
        import hashlib
        v = Path(self.p) / 'bruto-falso.mp4'
        v.write_bytes(b'x')
        st = v.stat()
        chave = hashlib.sha1(f'{v.resolve()}|{st.st_size}|{st.st_mtime_ns}|3.0|5.000'.encode()).hexdigest()[:12]
        pasta = Path(self.p) / 'saida'
        (pasta / '.mascaras').mkdir(parents=True)
        pronta = pasta / '.mascaras' / f'{chave}.mp4'
        pronta.write_bytes(b'm')
        self.assertEqual(cena.mascara_rvm({'video': str(v)}, 3.0, 5.0, pasta), pronta)

    def test_calor_aquece_sem_passar_do_limite(self):
        self.assertIn('rm=0.072', cena.aquecer(0.6))
        self.assertEqual(cena.aquecer(5), cena.aquecer(1))

    def test_erros_claros(self):
        with self.assertRaises(ValueError):
            cena.planejar(cena.ler_cena(cena_json(self.p, animacoes=[{'preset': 'nao-existe'}])), 5)
        with self.assertRaises(ValueError):
            cena.ler_cena(cena_json(self.p, formato='4:3'))
        sem = cena_json(self.p, transcricao=None)
        c = cena.ler_cena(sem)
        with self.assertRaises(ValueError):
            cena.planejar(c, 5)  # usa palavra, mas não há transcrição

    def test_legenda_ass_agrupa_palavras(self):
        c = cena.ler_cena(cena_json(self.p))
        ass = cena.legenda_ass(cena.palavras_da(c), 1080, 1920, 10.0)
        self.assertIn('Dialogue:', ass)
        self.assertIn('Pessoal estão vendo esse', ass)


class PonteAPonta(unittest.TestCase):
    def test_previa_gera_video_9x16_com_audio(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)
            material(p, 3)
            saida = cena.gerar(cena_json(p, animacoes=[{'preset': 'osteotomia-3d', 'entra': {'segundo': 0.3}, 'duracao': 2,
                                                         'valores': {'tipo': 'classe3'}}]), previa=True)
            info = base.inspecionar(saida)
            self.assertEqual((info['largura'], info['altura']), (540, 960))
            self.assertTrue(info['tem_audio'])
            self.assertAlmostEqual(info['duracao'], 3.0, delta=0.2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
