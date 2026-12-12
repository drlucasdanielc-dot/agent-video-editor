# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.63.0"]
# ///
"""Uma cena: o vídeo do apresentador + animações (3D ou 2D) presas às palavras, num arquivo de configuração e um comando.

    uv run ferramentas/cena.py <cena.json>               final (1080×1920, ou 1920×1080 se "formato": "16:9")
    uv run ferramentas/cena.py <cena.json> --previa      metade da resolução e 15 quadros/s, para conferir o encaixe
    uv run ferramentas/cena.py <cena.json> --quadro 4.2  um quadro (PNG) no segundo 4,2 do vídeo final

Sai ao lado do arquivo, em `saida/<nome>-final.mp4` (ou `-previa.mp4`). O formato do JSON está em `docs/cenas.md`.
O que faz: enquadra o vídeo (9:16 ou 16:9), trata a imagem (ruído, nitidez, cor, estabilização leve), recorta o apresentador
(chroma key ou uma máscara pronta, como a do `recorte.py`) e troca o fundo, desenha cada animação do catálogo
(`biblioteca/motions/presets`) com fundo transparente no navegador, sobrepõe no instante da palavra, mistura os sons
(biblioteca/sons) e a trilha, e queima a legenda em português. Os originais nunca são alterados.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import base  # noqa: E402
import servidor  # noqa: E402

PRESETS = base.BIBLIOTECA / 'motions' / 'presets'
SONS = base.BIBLIOTECA / 'sons'
INTENSIDADE = {'baixo': 0.35, 'medio': 0.6, 'alto': 0.9}


def norm(s: str) -> str:
    s = unicodedata.normalize('NFD', str(s).lower())
    return ''.join(c for c in s if c.isalnum() and not unicodedata.combining(c))


# ---------------------------------------------------------------- a configuração

def ler_cena(caminho: Path) -> dict:
    c = json.loads(caminho.read_text(encoding='utf-8'))
    pasta = caminho.parent

    def rel(v):
        return str((pasta / v).resolve()) if v and not Path(v).is_absolute() else v

    if not c.get('video'):
        raise ValueError('A cena precisa de "video" (o vídeo do apresentador).')
    c['video'] = rel(c['video'])
    if not Path(c['video']).exists():
        raise ValueError(f'Vídeo não encontrado: {c["video"]}')
    c['formato'] = c.get('formato', '9:16')
    if c['formato'] not in ('9:16', '16:9'):
        raise ValueError('"formato" é "9:16" ou "16:9".')
    for chave in ('transcricao', 'trilha'):
        v = c.get(chave)
        if isinstance(v, str):
            c[chave] = rel(v)
        elif isinstance(v, dict) and v.get('arquivo'):
            v['arquivo'] = rel(v['arquivo'])
    for chave in ('fundo', 'recorte'):
        if isinstance(c.get(chave), dict):
            for k in ('arquivo', 'mascara'):
                if c[chave].get(k):
                    c[chave][k] = rel(c[chave][k])
    c.setdefault('animacoes', [])
    c['_pasta'] = pasta
    c['_nome'] = c.get('nome') or caminho.stem
    return c


def palavras_da(cena: dict) -> list[dict]:
    t = cena.get('transcricao')
    if not t:
        return []
    dados = json.loads(Path(t).read_text(encoding='utf-8'))
    lista = dados.get('palavras', dados) if isinstance(dados, dict) else dados
    return [{'texto': p['texto'], 'ini': float(p.get('inicio', p.get('ini'))), 'fim': float(p.get('fim'))} for p in lista]


def achar_palavra(palavras: list[dict], alvo: str, ocorrencia: int = 1, depois_de: float = 0.0) -> dict:
    n, vistas = norm(alvo), 0
    for p in palavras:
        if p['ini'] >= depois_de and norm(p['texto']) == n:
            vistas += 1
            if vistas == ocorrencia:
                return p
    raise ValueError(f'A palavra "{alvo}" (ocorrência {ocorrencia}) não está na transcrição.')


def instante(q, palavras: list[dict], rotulo: str, fim: bool = False) -> float:
    """`{"palavra": "classe", "ocorrencia": 1, "antes": 0.3}` ou `{"segundo": 4.2}`; um número é um segundo."""
    if isinstance(q, (int, float)):
        return float(q)
    if 'segundo' in q:
        return float(q['segundo']) + float(q.get('depois', 0)) - float(q.get('antes', 0))
    if 'palavra' in q:
        if not palavras:
            raise ValueError(f'{rotulo}: usa uma palavra, mas a cena não tem "transcricao".')
        p = achar_palavra(palavras, q['palavra'], int(q.get('ocorrencia', 1)))
        return (p['fim'] if fim else p['ini']) + float(q.get('depois', 0)) - float(q.get('antes', 0))
    raise ValueError(f'{rotulo}: use "palavra" ou "segundo".')


def preset_info(preset: str) -> dict:
    arq = PRESETS / f'{preset}.html'
    if not arq.exists():
        raise ValueError(f'Animação "{preset}" não existe no catálogo ({PRESETS}).')
    txt = arq.read_text(encoding='utf-8')
    a = txt.index('id="preset">') + len('id="preset">')
    return json.loads(txt[a:txt.index('</script>', a)])


def planejar(cena: dict, duracao_video: float) -> list[dict]:
    """Cada animação com o instante em que entra, a duração, os valores e a fala (relativa ao começo dela)."""
    palavras = palavras_da(cena)
    plano = []
    for i, a in enumerate(cena['animacoes'], 1):
        nome = a.get('preset', 'osteotomia-3d')
        info = preset_info(nome)
        t0 = max(0.0, instante(a.get('entra', {'segundo': 0}), palavras, f'animacao {i} "entra"'))
        dur = float(a.get('duracao', info.get('duracao', 4)))
        if a.get('sai'):
            dur = max(0.5, instante(a['sai'], palavras, f'animacao {i} "sai"', fim=True) - t0)
        dur = min(dur, max(0.5, duracao_video - t0))
        valores = dict(a.get('valores', {}))
        if a.get('acao'):  # a palavra em que a ação da animação acontece (na cirurgia: o início do movimento)
            valores['palavra_cirurgia'] = a['acao']
        cheia = bool(a.get('tela_cheia'))
        if cheia:  # a animação ocupa a tela: grande e no centro, a menos que o criador diga outra coisa
            for k, v in {'posicao': 'centro', 'altura': '0.5', 'tamanho': '1.7'}.items():
                valores.setdefault(k, v)
        fala = [{'texto': p['texto'], 'ini': round(p['ini'] - t0, 3), 'fim': round(p['fim'] - t0, 3)}
                for p in palavras if p['fim'] > t0 and p['ini'] < t0 + dur]
        plano.append({'preset': nome, 'nome': info.get('nome', nome), 't0': t0, 'duracao': dur, 'valores': valores, 'fala': fala,
                      'sons': a.get('sons', True), 'posicao': a.get('posicao'),
                      'tela_cheia': cheia, 'fundo_cor': a.get('fundo_cor', '#0b1220')})
    return plano


# ---------------------------------------------------------------- as animações (navegador, fundo transparente)

def renderizar_animacao(porta: int, a: dict, formato: str, fps: int, escala: float, destino: Path, quadro: float | None = None) -> list[dict]:
    """Desenha a animação quadro a quadro, com fundo transparente, num .mov (qtrle, com alfa). Devolve os sons marcados."""
    from playwright.sync_api import sync_playwright
    largura, altura = (1920, 1080) if formato == '16:9' else (1080, 1920)
    valores = dict(a['valores'])
    if a.get('posicao'):
        valores['posicao'] = a['posicao']
    url = (f'http://127.0.0.1:{porta}/render/motion.html?preset={a["preset"]}&formato={"horizontal" if formato == "16:9" else "vertical"}'
           f'&duracao={a["duracao"]}&valores={urllib.parse.quote(json.dumps(valores))}&fala={urllib.parse.quote(json.dumps(a["fala"]))}&exportacao=1')
    total = max(1, round(a['duracao'] * fps))
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=base.CANAL)
        try:
            pg = browser.new_page(viewport={'width': largura, 'height': altura}, device_scale_factor=escala)
            erros = []
            pg.on('pageerror', lambda e: erros.append(str(e)))
            pg.goto(url)
            pg.wait_for_function('typeof window.__ir === "function"', timeout=20000)
            sons = pg.evaluate('window.__sons ? window.__sons() : []') or []
            if quadro is not None:
                pg.evaluate('t => window.__ir(t)', quadro)
                destino.write_bytes(pg.screenshot(omit_background=True))
                return sons
            ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(fps), '-c:v', 'png', '-i', '-',
                                   '-c:v', 'qtrle', '-pix_fmt', 'argb', str(destino)], stdin=subprocess.PIPE)
            for n in range(total):
                pg.evaluate('t => window.__ir(t)', n / fps)
                ff.stdin.write(pg.screenshot(omit_background=True))
            ff.stdin.close()
            if ff.wait():
                raise RuntimeError('ffmpeg falhou ao gravar a animação.')
            if erros:
                print(f'      aviso: {erros[0][:160]}', flush=True)
        finally:
            browser.close()
    return sons


# ---------------------------------------------------------------- legenda e composição

def legenda_ass(palavras: list[dict], largura: int, altura: int, ate: float) -> str:
    def t(s):
        h, r = divmod(max(0, s), 3600)
        m, r = divmod(r, 60)
        return f'{int(h)}:{int(m):02d}:{r:05.2f}'
    tam = round(altura * (0.034 if altura > largura else 0.06))
    margem = round(altura * (0.24 if altura > largura else 0.1))
    ass = ['[Script Info]', 'ScriptType: v4.00+', f'PlayResX: {largura}', f'PlayResY: {altura}', '',
           '[V4+ Styles]', 'Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV',
           f'Style: L,Arial,{tam},&H00FFFFFF,&H00000000,&H80000000,1,1,{max(2, tam // 14)},1,2,{round(largura * 0.08)},{round(largura * 0.08)},{margem}', '',
           '[Events]', 'Format: Layer,Start,End,Style,Text']
    grupo: list[dict] = []
    def fecha():
        if grupo:
            ass.append(f'Dialogue: 0,{t(grupo[0]["ini"])},{t(min(grupo[-1]["fim"] + 0.15, ate))},L,{" ".join(g["texto"] for g in grupo)}')
            grupo.clear()
    for p in palavras:
        if p['ini'] >= ate:
            break
        if grupo and (len(grupo) >= 4 or p['ini'] - grupo[-1]['fim'] > 0.6):
            fecha()
        grupo.append(p)
    fecha()
    return '\n'.join(ass) + '\n'


def cor_ffmpeg(c: str) -> str:
    return '0x' + c.lstrip('#')


def aquecer(calor: float) -> str:
    """Puxa a imagem para o quente (0 = nada, 1 = bastante), para o apresentador casar com um cenário de luz amarela."""
    k = max(-1.0, min(1.0, calor))
    return f'colorbalance=rs={0.08 * k:.3f}:bs={-0.08 * k:.3f}:rm={0.12 * k:.3f}:bm={-0.12 * k:.3f}:rh={0.05 * k:.3f}:bh={-0.06 * k:.3f}'


def compor(cena: dict, plano: list[dict], movs: list[Path], sons: list[list[dict]], previa: bool, saida: Path, duracao: float,
           info_video: dict, trab: Path) -> None:
    W, H = (1920, 1080) if cena['formato'] == '16:9' else (1080, 1920)
    k = 0.5 if previa else 1
    w, h, fps = round(W * k), round(H * k), 15 if previa else 30
    entradas: list[str] = []
    n = 0

    def entrada(*args):
        nonlocal n
        entradas.extend(args)
        n += 1
        return n - 1

    ini_video = float(cena.get('inicio', 0))
    i_ator = entrada('-ss', str(ini_video), '-t', str(duracao), '-i', cena['video'])
    rec = cena.get('recorte') or {}
    metodo = rec.get('metodo', 'nenhum')
    fundo = cena.get('fundo') or {}
    f = []
    enq = float((cena.get('enquadramento') or {}).get('x', 0.5))
    img = cena.get('imagem') or {}
    cadeia = [f'fps={fps}', f'scale={w}:{h}:force_original_aspect_ratio=increase', f'crop={w}:{h}:(iw-{w})*{enq}:(ih-{h})/2']
    if img.get('estabilizar'):
        cadeia.append('deshake=rx=12:ry=12')
    if img.get('ruido'):
        cadeia.append(f'hqdn3d={float(img["ruido"])}:{float(img["ruido"])}:3:3')
    if img.get('nitidez'):
        cadeia.append(f'unsharp=5:5:{float(img["nitidez"])}:5:5:0')
    if any(img.get(x) is not None for x in ('brilho', 'contraste', 'saturacao')):
        cadeia.append(f'eq=brightness={float(img.get("brilho", 0))}:contrast={float(img.get("contraste", 1))}:saturation={float(img.get("saturacao", 1))}')
    f.append(f'[{i_ator}:v]' + ','.join(cadeia) + '[ator]')
    atual = 'ator'
    calor = float(img.get('calor') or 0)
    if calor and metodo == 'nenhum':
        f.append(f'[ator]{aquecer(calor)}[atorq]')
        atual = 'atorq'
    if metodo != 'nenhum':
        if metodo == 'chroma':
            f.append(f'[{atual}]chromakey={cor_ffmpeg(rec.get("cor", "#00ff00"))}:{float(rec.get("similaridade", 0.12))}:{float(rec.get("mistura", 0.08))},format=rgba[rec]')
        elif metodo == 'mascara':
            i_m = entrada('-ss', str(ini_video), '-t', str(duracao), '-i', rec['mascara'])
            f.append(f'[{i_m}:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{enq}:(ih-{h})/2,format=gray[m]')
            f.append(f'[{atual}]format=rgba[ar];[ar][m]alphamerge[rec]')
        elif metodo == 'rvm':  # a máscara já vem cortada no trecho (quadro 0 = início)
            i_m = entrada('-i', rec['mascara_rvm'])
            f.append(f'[{i_m}:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})*{enq}:(ih-{h})/2,format=gray[m]')
            f.append(f'[{atual}]format=rgba[ar];[ar][m]alphamerge[rec]')
        else:
            raise ValueError('"recorte.metodo" é nenhum, chroma, mascara ou rvm.')
        tipo = fundo.get('tipo', 'cor')
        if tipo == 'imagem':
            i_f = entrada('-loop', '1', '-framerate', str(fps), '-i', fundo['arquivo'])
        elif tipo == 'video':
            i_f = entrada('-stream_loop', '-1', '-i', fundo['arquivo'])
        else:
            i_f = entrada('-f', 'lavfi', '-i', f'color=c={cor_ffmpeg(fundo.get("cor", "#0b1220"))}:s={w}x{h}:r={fps}')
        f.append(f'[{i_f}:v]fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}[fundo]')
        if calor:  # aquece só o apresentador, depois do recorte (o chroma vê a cor original)
            f.append(f'[rec]{aquecer(calor)}[recq]')
        f.append(f'[fundo]{"[recq]" if calor else "[rec]"}overlay=shortest=1:format=auto[comp]')
        atual = 'comp'
    for j, (a, mov) in enumerate(zip(plano, movs)):
        if a.get('tela_cheia'):  # um fundo liso que entra e sai suave por cima do apresentador (a voz segue)
            i_c = entrada('-itsoffset', f'{a["t0"]:.3f}', '-f', 'lavfi', '-i', f'color=c={cor_ffmpeg(a["fundo_cor"])}:s={w}x{h}:r={fps}:d={a["duracao"]}')
            f.append(f'[{i_c}:v]format=yuva420p,fade=t=in:st=0:d=0.35:alpha=1,fade=t=out:st={max(0.0, a["duracao"] - 0.35):.2f}:d=0.35:alpha=1[cx{j}]')
            f.append(f'[{atual}][cx{j}]overlay=eof_action=pass:format=auto[ct{j}]')
            atual = f'ct{j}'
        i_a = entrada('-itsoffset', f'{a["t0"]:.3f}', '-i', str(mov))
        f.append(f'[{atual}][{i_a}:v]overlay=eof_action=pass:format=auto[o{j}]')
        atual = f'o{j}'
    palavras = palavras_da(cena)
    if (cena.get('legenda') or {}).get('ligada', bool(palavras)) and palavras:
        (trab / 'legenda.ass').write_text(legenda_ass([dict(p, ini=p['ini'] - ini_video, fim=p['fim'] - ini_video) for p in palavras if p['fim'] > ini_video],
                                                      w, h, duracao), encoding='utf-8')
        f.append(f'[{atual}]ass=legenda.ass[leg]')
        atual = 'leg'
    f.append(f'[{atual}]format=yuv420p[v]')
    # áudio: a voz, os sons marcados pelas animações e a trilha
    vozes = []
    if info_video.get('tem_audio'):
        vozes.append(f'[{i_ator}:a]aresample=48000,volume={float(cena.get("volume_voz", 1))}[voz]')
    f.extend(vozes)
    mix = ['[voz]'] if vozes else []
    for j, (a, marcas) in enumerate(zip(plano, sons)):
        if not a['sons']:
            continue
        sons_a = a['sons'] if isinstance(a['sons'], dict) else {}
        declarados = preset_sons(a['preset'])
        for m in marcas:
            cfg = {**declarados.get(m['momento'], {}), **sons_a.get(m['momento'], {})}
            arq = SONS / f'{cfg.get("som", "")}.m4a'
            if not arq.exists():
                continue
            i_s = entrada('-i', str(arq))
            ms = max(0, round((a['t0'] + m['t']) * 1000))
            vol = float(cfg.get('volume', INTENSIDADE.get(cfg.get('intensidade', 'baixo'), 0.35)))
            f.append(f'[{i_s}:a]aresample=48000,adelay={ms}|{ms},volume={vol}[s{len(mix)}]')
            mix.append(f'[s{len(mix)}]')
    tr = cena.get('trilha')
    if tr:
        arq = tr if isinstance(tr, str) else tr['arquivo']
        vol = 0.12 if isinstance(tr, str) else float(tr.get('volume', 0.12))
        i_t = entrada('-stream_loop', '-1', '-i', arq)
        f.append(f'[{i_t}:a]aresample=48000,volume={vol},afade=t=in:d=1,afade=t=out:st={max(0, duracao - 1.5)}:d=1.5[tr]')
        mix.append('[tr]')
    cmd = ['ffmpeg', '-v', 'error', '-y', *entradas]
    if mix:
        f.append(''.join(mix) + f'amix=inputs={len(mix)}:normalize=0:duration=longest,atrim=0:{duracao},alimiter=limit=0.95[a]')
    cmd += ['-filter_complex', ';'.join(f), '-map', '[v]']
    cmd += ['-map', '[a]', '-c:a', 'aac', '-b:a', '160k'] if mix else ['-an']
    cmd += ['-t', str(duracao), '-r', str(fps), '-c:v', 'libx264', '-preset', 'ultrafast' if previa else 'medium', '-crf', '28' if previa else '17',
            '-movflags', '+faststart', str(saida.resolve())]
    r = subprocess.run(cmd, cwd=trab, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f'ffmpeg (código {r.returncode}): {r.stderr.strip()[-900:]}')


def preset_sons(preset: str) -> dict:
    return preset_info(preset).get('sons', {})


def mascara_rvm(cena: dict, ini: float, duracao: float, saida_dir: Path) -> Path:
    """A máscara automática (RVM) do trecho, guardada em saida/.mascaras: prévia e final, e qualquer rodada nova, reaproveitam."""
    v = Path(cena['video'])
    st = v.stat()
    chave = hashlib.sha1(f'{v.resolve()}|{st.st_size}|{st.st_mtime_ns}|{ini}|{duracao:.3f}'.encode()).hexdigest()[:12]
    destino = saida_dir / '.mascaras' / f'{chave}.mp4'
    if destino.exists():
        print('Recorte automático: reaproveitando a máscara já calculada.', flush=True)
        return destino
    print('Recorte automático (RVM): calculando a máscara, leva cerca de 1 s por segundo de vídeo…', flush=True)
    r = subprocess.run(['uv', 'run', str(Path(__file__).with_name('mascara.py')), str(v), str(destino), '--inicio', str(ini),
                        '--duracao', f'{duracao:.3f}'], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode or not destino.exists():
        destino.unlink(missing_ok=True)
        raise ValueError('O recorte automático falhou: ' + ((r.stderr or r.stdout).strip().splitlines() or ['sem detalhe'])[-1])
    return destino


# ---------------------------------------------------------------- o comando

def gerar(caminho_cena: Path, previa: bool = False, quadro: float | None = None) -> Path:
    cena = ler_cena(caminho_cena)
    info = base.inspecionar(Path(cena['video']))
    ini = float(cena.get('inicio', 0))
    duracao = min(float(cena.get('duracao') or 1e9), info['duracao'] - ini)
    if duracao <= 0:
        raise ValueError('"inicio" passa do fim do vídeo.')
    plano = planejar(cena, duracao)
    W = 0.5 if previa else 1
    fps = 15 if previa else 30
    saida_dir = cena['_pasta'] / 'saida'
    saida_dir.mkdir(exist_ok=True)
    srv = servidor.servir(0)
    porta = srv.server_address[1]
    try:
        with tempfile.TemporaryDirectory(prefix='.cena-', dir=cena['_pasta']) as tmp:
            trab = Path(tmp)
            movs, sons = [], []
            for i, a in enumerate(plano, 1):
                print(f'[{i}/{len(plano)}] Animação "{a["nome"]}" a partir de {a["t0"]:.2f} s, {a["duracao"]:.1f} s', flush=True)
                if quadro is not None:
                    if not a['t0'] <= quadro <= a['t0'] + a['duracao']:
                        continue
                    destino = saida_dir / f'{cena["_nome"]}-quadro-{quadro:g}s.png'
                    renderizar_animacao(porta, a, cena['formato'], fps, W, destino, quadro - a['t0'])
                    print(f'Quadro da animação (só ela, fundo transparente): {destino}')
                    continue
                mov = trab / f'anim{i}.mov'
                sons.append(renderizar_animacao(porta, a, cena['formato'], fps, W, mov))
                movs.append(mov)
            if quadro is not None:
                return saida_dir
            if (cena.get('recorte') or {}).get('metodo') == 'rvm':
                cena['recorte']['mascara_rvm'] = str(mascara_rvm(cena, ini, duracao, saida_dir))
            saida = saida_dir / f'{cena["_nome"]}-{"previa" if previa else "final"}.mp4'
            print('Compondo (fundo, apresentador, animações, sons, legenda)…', flush=True)
            compor(cena, plano, movs, sons, previa, saida, duracao, info, trab)
    finally:
        srv.shutdown()
        srv.server_close()
    print(f'Pronto: {saida} ({duracao:.1f} s, {"prévia" if previa else "final"})')
    return saida


def main() -> None:
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description='Gera uma cena a partir de um JSON.')
    ap.add_argument('cena', type=Path)
    ap.add_argument('--previa', action='store_true', help='metade da resolução, 15 quadros/s')
    ap.add_argument('--quadro', type=float, help='só o quadro da animação neste segundo do vídeo final (PNG)')
    a = ap.parse_args()
    try:
        gerar(a.cena, a.previa, a.quadro)
    except (ValueError, RuntimeError) as e:
        sys.exit(f'Erro: {e}')


if __name__ == '__main__':
    main()
