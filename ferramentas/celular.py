"""O botão "Celular" do app: abre, por um tempo, uma página só com os vídeos prontos (`projetos/*/final/*.mp4`) e as
legendas (`projetos/*/legenda.md`) para baixar no celular pelo wifi de casa.

É um servidor à parte, que nunca é o do app (o app não sai do computador): só lê esses arquivos, só responde a GET, só
no endereço do wifi (nunca em todas as interfaces) e só com um endereço secreto novo a cada vez ligado
(`http://<ip>:<porta>/<segredo>/`, 128 bits). Desliga sozinho em `MINUTOS` ou pelo botão. Sem HTTPS: vale numa rede
de confiança (o wifi de casa), por isso recusa IP que não seja de rede privada.
"""
import hmac
import html
import ipaddress
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, unquote

from base import PROJETOS

PORTA = 8720
MINUTOS = 30

_trava = threading.RLock()
_atual: dict | None = None  # {'srv', 'token', 'ip', 'fim', 'relogio'}


class Erro(Exception):
    pass


def ip_da_rede() -> str:
    """O IP deste computador na rede local (sem mandar pacote nenhum), ou Erro se não for uma rede privada."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
    except OSError:
        raise Erro('Este computador não está numa rede wifi ou cabo. Conecte ao wifi de casa.') from None
    finally:
        s.close()
    if not ipaddress.ip_address(ip).is_private or ip.startswith('127.'):
        raise Erro('Este computador não está numa rede privada (wifi de casa). Por segurança, não abro em outra rede.')
    return ip


def _videos() -> list[dict]:
    achados = []
    for arq in PROJETOS.glob('*/final/*.mp4'):
        if arq.name.endswith('reprovado.mp4') or arq.parent.parent.name.startswith('.'):
            continue
        achados.append({'slug': arq.parent.parent.name, 'nome': arq.name, 'tam': arq.stat().st_size, 'quando': arq.stat().st_mtime})
    return sorted(achados, key=lambda v: -v['quando'])


def _legendas() -> list[str]:
    return sorted(a.parent.name for a in PROJETOS.glob('*/legenda.md') if not a.parent.name.startswith('.'))


def _arquivo(slug: str, nome: str) -> Path | None:
    """O mp4 pedido, só se for de fato um arquivo direto de `projetos/<slug>/final/` (nada de .. nem de atalho)."""
    if not slug or not nome or '/' in slug + nome or '\\' in slug + nome or slug.startswith('.') or not nome.endswith('.mp4'):
        return None
    arq = PROJETOS / slug / 'final' / nome
    try:
        if arq.is_symlink() or not arq.is_file() or arq.resolve().parent != (PROJETOS / slug / 'final').resolve():
            return None
    except OSError:
        return None
    return arq


def _mb(n: int) -> str:
    return f'{n / 1e6:.0f} MB'


PAGINA = ('<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
          '<title>Vídeos prontos</title><style>body{font:16px system-ui;margin:16px;background:#101a17;color:#f1ece2}'
          'a{display:block;padding:14px;margin:8px 0;background:#1d2b26;border-radius:10px;color:#f1ece2;text-decoration:none}'
          'small{opacity:.7;display:block;margin-top:4px}h1{font-size:20px}h2{font-size:15px;opacity:.7;margin-top:24px}pre{white-space:pre-wrap;'
          'background:#1d2b26;padding:14px;border-radius:10px}</style></head><body>{corpo}</body></html>')


def _pagina_inicial(token: str) -> str:
    vs = _videos()
    itens = ''.join(
        f'<a href="/{token}/v/{quote(v["slug"])}/{quote(v["nome"])}" download>{html.escape(v["nome"])}<small>{html.escape(v["slug"])} · {_mb(v["tam"])}</small></a>'
        for v in vs) or '<p>Nenhum vídeo exportado ainda.</p>'
    legs = ''.join(f'<a href="/{token}/l/{quote(s)}">Legenda · {html.escape(s)}</a>' for s in _legendas())
    return PAGINA.replace('{corpo}', f'<h1>Vídeos prontos</h1>{itens}' + (f'<h2>Legendas do post</h2>{legs}' if legs else ''))


class _Handler(BaseHTTPRequestHandler):
    server_version = 'celular'
    protocol_version = 'HTTP/1.1'

    def log_message(self, *a):
        pass

    def _fim(self, codigo: int, corpo: bytes = b'', tipo: str = 'text/plain; charset=utf-8', extra: dict | None = None):
        self.send_response(codigo)
        self.send_header('Content-Type', tipo)
        self.send_header('Content-Length', str(len(corpo)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'no-referrer')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(corpo)

    # só GET: qualquer outro método cai no 501 do BaseHTTPRequestHandler

    def do_GET(self):
        with _trava:
            atual = _atual
        partes = self.path.split('?', 1)[0].split('/')  # ['', token, ...]
        if not atual or len(partes) < 2 or not hmac.compare_digest(partes[1].encode(), atual['token'].encode()):
            return self._fim(404, b'Nao encontrado')
        resto = [unquote(p) for p in partes[2:]]
        if resto in ([], ['']):
            return self._fim(200, _pagina_inicial(atual['token']).encode('utf-8'), 'text/html; charset=utf-8')
        if len(resto) == 2 and resto[0] == 'l':
            slug = resto[1]
            if slug in _legendas():
                try:
                    bruto = (PROJETOS / slug / 'legenda.md').read_text(encoding='utf-8')
                except OSError:
                    return self._fim(404, b'Nao encontrado')
                legenda = bruto.partition('\n---')[0].strip()
                corpo = PAGINA.replace('{corpo}', f'<h1>Legenda · {html.escape(slug)}</h1><pre>{html.escape(legenda)}</pre>')
                return self._fim(200, corpo.encode('utf-8'), 'text/html; charset=utf-8')
            return self._fim(404, b'Nao encontrado')
        if len(resto) == 3 and resto[0] == 'v':
            arq = _arquivo(resto[1], resto[2])
            if arq:
                return self._enviar_arquivo(arq)
        return self._fim(404, b'Nao encontrado')

    def _enviar_arquivo(self, arq: Path):
        try:
            tam = arq.stat().st_size
            with open(arq, 'rb') as f:
                self.send_response(200)
                self.send_header('Content-Type', 'video/mp4')
                self.send_header('Content-Length', str(tam))
                self.send_header('Content-Disposition', f"attachment; filename*=UTF-8''{quote(arq.name)}")
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.end_headers()
                while bloco := f.read(1 << 20):
                    self.wfile.write(bloco)
        except OSError:  # o celular cancelou ou o arquivo sumiu: não há o que responder
            self.close_connection = True


def ligar(minutos: int = MINUTOS, porta: int = PORTA) -> dict:
    global _atual
    with _trava:
        if _atual:
            return estado()
        ip = ip_da_rede()
        try:
            srv = ThreadingHTTPServer((ip, porta), _Handler)
        except OSError as e:
            raise Erro(f'Não consegui abrir a porta {porta}: {e}') from None
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        relogio = threading.Timer(minutos * 60, desligar)
        relogio.daemon = True
        relogio.start()
        _atual = {'srv': srv, 'token': secrets.token_urlsafe(16), 'ip': ip, 'porta': srv.server_address[1], 'fim': time.time() + minutos * 60, 'relogio': relogio}
        return estado()


def desligar() -> None:
    global _atual
    with _trava:
        if not _atual:
            return
        a, _atual = _atual, None
    a['relogio'].cancel()
    a['srv'].shutdown()
    a['srv'].server_close()


def estado() -> dict:
    with _trava:
        if not _atual:
            return {'ligado': False}
        return {'ligado': True, 'url': f'http://{_atual["ip"]}:{_atual["porta"]}/{_atual["token"]}/', 'restam': max(0, int(_atual['fim'] - time.time()))}
