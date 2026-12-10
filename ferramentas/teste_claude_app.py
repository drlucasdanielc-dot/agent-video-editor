# /// script
# requires-python = ">=3.11"
# ///
"""Testes do botão "Enviar para o Claude": uv run ferramentas/teste_claude_app.py"""
import http.client
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import claude_app  # noqa: E402

# um "claude" de mentira: lê o pedido e faz o que o modo manda
FALSO = r'''
import json, subprocess, sys, time
modo = sys.argv[1]
pedido = sys.stdin.read()
def diz(e): print(json.dumps(e), flush=True)
if modo == 'passo':
    diz({'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'name': 'Bash', 'input': {'description': 'Lendo os comentários'}}]}})
    time.sleep(30)
if modo == 'falha':
    print('Error: not logged in', file=sys.stderr, flush=True); sys.exit(1)
if modo == 'neto':
    p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])
    open(sys.argv[2], 'w').write(str(p.pid))
    time.sleep(30)
'''


BASH = next((str(b) for b in (Path(os.environ.get('ProgramFiles', '')) / 'Git' / 'bin' / 'bash.exe',) if b.is_file()), None)


def vivo(pid: int) -> bool:
    if os.name == 'nt':
        r = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True, errors='replace')
        return str(pid) in r.stdout.split()
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def ate(condicao, segundos: float = 15):
    fim = time.time() + segundos
    while time.time() < fim:
        if condicao():
            return True
        time.sleep(0.1)
    return False


class Motor(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.raiz = Path(self.tmp.name)
        self.antes = (claude_app.PROJETOS, claude_app.COMANDO)
        claude_app.PROJETOS = self.raiz / 'projetos'
        (claude_app.PROJETOS / 'x' / 'revisoes').mkdir(parents=True)
        (self.raiz / 'falso.py').write_text(FALSO, encoding='utf-8')

    def tearDown(self):
        claude_app.parar()
        claude_app.esquecer()
        claude_app.PROJETOS, claude_app.COMANDO = self.antes
        self.tmp.cleanup()

    def falso(self, *args):
        claude_app.COMANDO = [sys.executable, str(self.raiz / 'falso.py'), *args]

    def revisao(self, v, comentarios):
        (claude_app.PROJETOS / 'x' / 'revisoes' / f'v{v}.json').write_text(json.dumps({'comentarios': comentarios}), encoding='utf-8')

    def test_conta_so_pendentes_com_conteudo(self):
        self.revisao(1, [{'texto': 'a'}, {'texto': 'b', 'status': 'aplicado'}, {'texto': '  '}])
        self.revisao(2, [{'texto': '', 'anexos': ['p.png'], 'status': 'pendente'}])
        self.assertEqual(claude_app.pendentes('x'), 2)

    def test_segundo_envio_recusado(self):
        self.falso('passo')
        claude_app.iniciar('x')
        with self.assertRaises(claude_app.Ocupado):
            claude_app.iniciar('x')
        self.assertEqual(claude_app.estado('y')['ocupado_por'], 'x')

    def test_passo_vem_do_stream_json(self):
        self.falso('passo')
        claude_app.iniciar('x')
        self.assertTrue(ate(lambda: claude_app.estado('x')['passo'] == 'Lendo os comentários'), claude_app.estado('x'))

    def test_falha_vira_erro(self):
        self.falso('falha')
        claude_app.iniciar('x')
        self.assertTrue(ate(lambda: not claude_app.estado('x')['rodando']))
        self.assertIn('not logged in', claude_app.estado('x')['erro'])

    def test_sem_cli(self):
        claude_app.COMANDO = ['claude-que-nao-existe']
        with self.assertRaises(claude_app.SemClaude):
            claude_app.iniciar('x')

    def test_parar_mata_o_filho_do_filho(self):
        marca = self.raiz / 'neto.pid'
        self.falso('neto', str(marca))
        claude_app.iniciar('x')
        self.assertTrue(ate(lambda: marca.is_file() and marca.read_text()))
        neto = int(marca.read_text())
        claude_app.parar()
        self.assertTrue(ate(lambda: not vivo(neto)), 'o neto continuou vivo')
        self.assertIsNone(claude_app.estado('x')['erro'])

    @unittest.skipUnless(os.name == 'nt' and BASH, 'só no Windows com Git Bash')
    def test_parar_mata_o_que_o_git_bash_abriu(self):
        # o Claude roda os comandos pelo Git Bash, que pode soltar o filho da árvore de processos
        marca = self.raiz / 'git.pid'
        alvo = f"import os,time; open(r'{marca}', 'w').write(str(os.getpid())); time.sleep(30)"
        (self.raiz / 'alvo.py').write_text(alvo, encoding='utf-8')
        cmd = f'"{Path(sys.executable).as_posix()}" "{(self.raiz / "alvo.py").as_posix()}"; true'
        claude_app.COMANDO = [sys.executable, '-c', 'import subprocess,sys; subprocess.run([sys.argv[1], "-lc", sys.argv[2]])', BASH, cmd]
        claude_app.iniciar('x')
        self.assertTrue(ate(lambda: marca.is_file() and marca.read_text()))
        pid = int(marca.read_text())
        claude_app.parar()
        self.assertTrue(ate(lambda: not vivo(pid)), 'o programa aberto pelo Git Bash continuou vivo')

    def test_aviso_do_chat_sobrevive_depois_do_envio(self):
        aviso = claude_app.PROJETOS / 'x' / 'revisoes' / 'trabalhando.json'
        self.falso('falha')
        claude_app.iniciar('x')
        self.assertTrue(ate(lambda: not claude_app.estado('x')['rodando']))
        time.sleep(0.5)
        aviso.write_text('{}', encoding='utf-8')  # uma revisão pedida pelo chat, depois do envio
        claude_app.estado('x')
        self.assertTrue(aviso.is_file())

    def test_fim_do_envio_tira_o_aviso_sem_ninguem_olhando(self):
        aviso = claude_app.PROJETOS / 'x' / 'revisoes' / 'trabalhando.json'
        aviso.write_text('{}', encoding='utf-8')
        self.falso('falha')
        claude_app.iniciar('x')
        self.assertTrue(ate(lambda: not aviso.is_file()))

    @unittest.skipUnless(os.name == 'nt', 'o Job Object é do Windows')
    def test_servidor_morto_leva_a_sessao_junto(self):
        marca = self.raiz / 'sessao.pid'
        (self.raiz / 'sessao.py').write_text(f"import os,time; open(r'{marca}', 'w').write(str(os.getpid())); time.sleep(30)", encoding='utf-8')
        (self.raiz / 'dono.py').write_text(f"""import sys, time
sys.path.insert(0, r'{Path(__file__).parent}')
import claude_app
from pathlib import Path
claude_app.PROJETOS = Path(r'{claude_app.PROJETOS}')
claude_app.COMANDO = [sys.executable, r'{self.raiz / 'sessao.py'}']
claude_app.iniciar('x')
time.sleep(30)
""", encoding='utf-8')
        dono = subprocess.Popen([sys.executable, str(self.raiz / 'dono.py')])
        self.assertTrue(ate(lambda: marca.is_file() and marca.read_text()))
        pid = int(marca.read_text())
        subprocess.run(['taskkill', '/F', '/PID', str(dono.pid)], capture_output=True)  # sem /T: só o servidor
        dono.wait()
        morreu = ate(lambda: not vivo(pid))
        if not morreu:
            subprocess.run(['taskkill', '/F', '/PID', str(pid)], capture_output=True)
        self.assertTrue(morreu, 'a sessão ficou órfã')

    def test_reinicio_nao_deixa_fantasma(self):
        (claude_app.PROJETOS / 'x' / 'revisoes' / 'claude.log').write_text('{"type":"assistant"}\n', encoding='utf-8')
        e = claude_app.estado('x')
        self.assertEqual((e['rodando'], e['passo'], e['erro']), (False, None, None))


class DoApp(unittest.TestCase):
    def pede(self, host, origin):
        return claude_app.do_app({k: v for k, v in (('Host', host), ('Origin', origin)) if v}, 8719)

    def test_do_app_aceita_localhost(self):
        for h in ('localhost:8719', '127.0.0.1:8719'):
            self.assertTrue(self.pede(h, f'http://{h}'))

    def test_do_app_recusa_outro_site(self):
        self.assertFalse(self.pede('localhost:8719', 'https://exemplo.com'))

    def test_do_app_recusa_rebinding(self):
        self.assertFalse(self.pede('exemplo.com:8719', 'http://exemplo.com:8719'))

    def test_do_app_recusa_sem_origin(self):
        self.assertFalse(self.pede('localhost:8719', None))


class Travas(unittest.TestCase):
    AQUI = Path(__file__).parent

    def test_permite_so_ferramentas_nomeadas_e_nao_le_o_env(self):
        regras = json.loads((self.AQUI / 'claude_app_permissoes.json').read_text(encoding='utf-8'))['permissions']
        for r in regras['allow']:
            if 'uv run' in r:
                self.assertRegex(r, r'^Bash\(uv run ferramentas/[a-z0-9_]+\.py \*\)$')
                self.assertNotIn('servidor', r)
        self.assertIn('Read(./.env)', regras['deny'])

    def test_nao_herda_o_que_foi_liberado_no_chat(self):
        self.assertEqual(claude_app.COMANDO[claude_app.COMANDO.index('--setting-sources') + 1], 'project')

    def test_ferramentas_recusam_export_pelo_app(self):
        env = {**os.environ, 'EDITOR_PELO_APP': '1', 'PYTHONUTF8': '1'}
        for args in (['render.py', '--final', 'nao-existe'], ['render.py', 'nao-existe', '--saidas'], ['render.py', 'nao-existe', '--saida', 'a'],
                     ['juntar.py', 'nao-existe'], ['revisao.py', 'encerrar', 'nao-existe', '--confirmar'], ['carrossel.py', 'exportar', 'nao-existe']):
            r = subprocess.run(['uv', 'run', str(self.AQUI / args[0]), *args[1:]], env=env, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=300)
            self.assertIn('só pelo chat', r.stdout + r.stderr, args)
            self.assertNotEqual(r.returncode, 0, args)


class Rotas(unittest.TestCase):
    def setUp(self):
        import servidor
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.antes = claude_app.PROJETOS
        claude_app.PROJETOS = Path(self.tmp.name)
        (claude_app.PROJETOS / 'x' / 'revisoes').mkdir(parents=True)
        self.srv = servidor.servir(0)
        self.base = f'127.0.0.1:{self.srv.server_address[1]}'

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        claude_app.PROJETOS = self.antes
        self.tmp.cleanup()

    def pede(self, metodo, caminho='/api/projetos/x/claude', origin=True):
        c = http.client.HTTPConnection(self.base, timeout=10)
        cab = {'Origin': f'http://{self.base}'} if origin else {}
        c.request(metodo, caminho, body=b'{}' if metodo != 'GET' else None, headers=cab)
        r = c.getresponse()
        return r.status, json.loads(r.read())

    def test_estado_do_projeto(self):
        status, e = self.pede('GET', origin=False)
        self.assertEqual((status, e['pendentes'], e['rodando']), (200, 0, False))

    def test_sem_pendentes_nao_envia(self):
        self.assertEqual(self.pede('POST')[0], 422)

    def test_gravacao_de_outro_site_recusada(self):
        for metodo, caminho in (('POST', '/api/projetos/x/claude'), ('DELETE', '/api/projetos/x/claude'), ('PUT', '/api/revisao/x/v1')):
            self.assertEqual(self.pede(metodo, caminho, origin=False)[0], 403, metodo)


if __name__ == '__main__':
    unittest.main()
