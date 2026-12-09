# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "opencv-python", "onnxruntime", "pillow"]
# ///
"""Pacote local dos 14 efeitos visuais sobre o ator para o agent-video-editor.

Uso:
    uv run ferramentas/efeitos14.py --lista
    uv run ferramentas/efeitos14.py <slug> --demo [--dur 2.0] [--so 01,02,07]
    uv run ferramentas/efeitos14.py <slug> --efeito <nome> --ini <seg> [--dur 2.5] [--texto "..."]
    uv run ferramentas/efeitos14.py <slug>                         # aplica projetos/<slug>/efeitos14.json

Todos os efeitos rodam 100% localmente usando o RVM (biblioteca/modelos/rvm_mobilenetv3_fp32.onnx),
OpenCV/NumPy/Pillow e ffmpeg, já calibrados na paleta da marca Dr. Lucas (#0d1f38 / #3db489 / #f4efe5).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from base import BIBLIOTECA, ler, pasta  # noqa: E402
from efeitos14 import CATALOGO, REGISTRO  # noqa: E402
from efeitos14.motor import (  # noqa: E402
    COR_VERDE,
    FPS,
    H,
    W,
    ContextoEfeito,
    desenhar_badge_efeito,
    extrair_mascaras,
    grade_cinema,
    hex_para_rgb,
    ler_trecho_rgb,
)

# Sons da biblioteca combinados com cada efeito (fallback automático se o arquivo não existir)
SONS_DEMO = {
    "carrossel-vertical": "deep-low-swoosh.m4a",
    "palavras-rabiscadas": "paper2.m4a",
    "fila-de-clones": "cinematic-hit-1.m4a",
    "chuva-de-comentarios": "bubble-transition.m4a",
    "tela-dividida-3": "camera-shutter.m4a",
    "corte-de-lamina": "es-impact.m4a",
    "mergulho-na-letra": "flashback-riser.m4a",
    "camadas-explodidas": "deep-long-whoosh.m4a",
    "orbita-dupla": "deep-low-swoosh.m4a",
    "dolly-zoom": "bass-drop.m4a",
    "antes-depois-diagonal": "deep-low-swoosh.m4a",
    "tunel-de-videos": "flashback-riser.m4a",
    "sumir-com-o-vento": "deep-long-whoosh.m4a",
    "corpo-de-codigo": "data.m4a",
}

SAIDA_PROJETO = "midia/bruto_efeitos.mp4"
CAMPOS_FONTE = ("arquivo", "largura", "altura", "fps", "proxy")


def fonte_do_projeto(p: Path, edicao: dict) -> tuple[dict, Path]:
    fonte = next(f for f in edicao["fontes"] if f.get("papel", "bruto") == "bruto")
    arq = (fonte.get("sem_efeitos") or fonte)["arquivo"]
    video = p / arq
    if not video.exists():
        raise SystemExit(f"Vídeo fonte não encontrado: {video}")
    return fonte, video


def gravar_mp4_com_audio(frames: list[np.ndarray], destino: Path,
                         audio_src: Path | None = None, audio_ini: float = 0.0,
                         fps: int = FPS, som_extra: Path | None = None) -> None:
    """Codifica uma lista de frames RGB em H.264 BT.709 com áudio opcional."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parte = destino.with_name(destino.stem + ".parte.mp4")
    dur = len(frames) / fps

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
    ]
    maps = ["-map", "0:v"]
    filtros_a: list[str] = []
    idx_in = 1

    if audio_src is not None and audio_src.exists():
        cmd += ["-ss", f"{max(audio_ini, 0.0):.4f}", "-t", f"{dur:.4f}", "-i", str(audio_src)]
        idx_voz = idx_in
        idx_in += 1
    else:
        idx_voz = None

    if som_extra is not None and som_extra.exists():
        cmd += ["-i", str(som_extra)]
        idx_sfx = idx_in
        idx_in += 1
    else:
        idx_sfx = None

    if idx_voz is not None and idx_sfx is not None:
        filtros_a.append(
            f"[{idx_sfx}:a]volume=0.35,atrim=0:{dur:.3f},apad=whole_dur={dur:.3f}[sfx];"
            f"[{idx_voz}:a][sfx]amix=inputs=2:duration=first:dropout_transition=0[aout]"
        )
        cmd += ["-filter_complex", ";".join(filtros_a), "-map", "[aout]"]
    elif idx_voz is not None:
        maps += ["-map", f"{idx_voz}:a"]
    elif idx_sfx is not None:
        cmd += ["-filter_complex", f"[{idx_sfx}:a]volume=0.5,atrim=0:{dur:.3f},apad=whole_dur={dur:.3f}[aout]",
                "-map", "[aout]"]

    cmd += [
        *maps,
        "-vf", "scale=out_color_matrix=bt709:out_range=tv",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17",
        "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
    ]
    if idx_voz is not None or idx_sfx is not None:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-movflags", "+faststart", str(parte)]

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    for fr in frames:
        proc.stdin.write(fr.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError(f"ffmpeg falhou ao gravar {destino}")
    parte.replace(destino)


def montar_grade_preview(quadros: list[tuple[str, str, np.ndarray]], destino: Path) -> None:
    """Cria uma folha de contato (grade 4x4) com 1 quadro representativo de cada efeito."""
    cols = 4
    rows = (len(quadros) + cols - 1) // cols
    tw, th = 360, 640
    pad = 16
    gw = cols * tw + (cols + 1) * pad
    gh = rows * th + (rows + 1) * pad
    grade = np.full((gh, gw, 3), (10, 14, 22), dtype=np.uint8)

    for idx, (num, tit, fr) in enumerate(quadros):
        r, c = divmod(idx, cols)
        y0 = pad + r * (th + pad)
        x0 = pad + c * (tw + pad)
        com_badge = desenhar_badge_efeito(fr.copy(), num, tit, opacidade=1.0)
        mini = cv2.resize(com_badge, (tw, th), interpolation=cv2.INTER_AREA)
        grade[y0:y0 + th, x0:x0 + tw] = mini

    destino.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(destino), cv2.cvtColor(grade, cv2.COLOR_RGB2BGR), [int(cv2.IMWRITE_JPEG_QUALITY), 90])


def escolher_trecho_limpo(edicao: dict) -> float:
    """Escolhe o começo de um clipe longo da V1 para testar os efeitos sobre a fala real."""
    clipes = edicao.get("timeline", {}).get("V1") or []
    if not clipes:
        return 1.0
    melhor = max(clipes, key=lambda c: c["fim"] - c["inicio"])
    return float(melhor["inicio"]) + 0.25


def rodar_demo(slug: str, dur_cada: float, filtro_ids: set[str] | None, aplicar_grade: bool) -> None:
    p = pasta(slug)
    edicao = ler(slug)
    _, video = fonte_do_projeto(p, edicao)

    itens = [item for item in CATALOGO if not filtro_ids or item[0] in filtro_ids or item[1] in filtro_ids]
    if not itens:
        raise SystemExit("Nenhum efeito corresponde ao filtro informado.")

    # Coleta clipes da V1 para variar os trechos reais ao longo do reel
    clipes = [c for c in (edicao.get("timeline", {}).get("V1") or []) if (c["fim"] - c["inicio"]) >= dur_cada + 0.5]
    if not clipes:
        clipes = [{"inicio": 1.0, "fim": 1.0 + dur_cada + 1.0}]

    # Para economizar tempo de RVM na demo, extrai 1 trecho contínuo principal com aquecimento
    clipe_ref = max(clipes, key=lambda c: c["fim"] - c["inicio"])
    ini_ref = float(clipe_ref["inicio"]) + 0.2
    dur_base = min(float(clipe_ref["fim"] - ini_ref), max(dur_cada * 2.5, 5.0))
    print(f"Extraindo trecho real de {slug} ({ini_ref:.2f}s, {dur_base:.1f}s) e rodando RVM uma única vez…", flush=True)

    aquec = ler_trecho_rgb(video, max(ini_ref - 0.6, 0.0), 0.6)
    frames_base = ler_trecho_rgb(video, ini_ref, dur_base)
    if aplicar_grade:
        frames_base = [grade_cinema(fr, 0.72, 0.22) for fr in frames_base]
    mascaras_base = extrair_mascaras(frames_base, aquecimento=aquec)

    n_ef = max(int(round(dur_cada * FPS)), 24)
    # Garante comprimento suficiente repetindo/espelhando suavemente se o clipe for menor
    def fatia(offset_idx: int) -> tuple[list[np.ndarray], list[np.ndarray]]:
        fs, ms = [], []
        L = len(frames_base)
        for k in range(n_ef):
            pos = (offset_idx + k) % L
            fs.append(frames_base[pos])
            ms.append(mascaras_base[pos])
        return fs, ms

    # Segundo clipe alternativo para Corte de Lâmina
    clipe_alt = clipes[0] if clipes[0] is not clipe_ref else clipe_ref
    frames_alt = ler_trecho_rgb(video, float(clipe_alt["inicio"]) + 0.1, dur_cada + 0.2)[:n_ef]
    if aplicar_grade:
        frames_alt = [grade_cinema(fr, 0.85, 0.25) for fr in frames_alt]

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        partes_mp4: list[Path] = []
        quadros_grade: list[tuple[str, str, np.ndarray]] = []

        for idx, (num, nome, titulo, _) in enumerate(itens):
            print(f"[{num}/14] Renderizando {titulo} ({nome})…", flush=True)
            offset = (idx * 15) % max(len(frames_base) - 1, 1)
            fs, ms = fatia(offset)
            ctx = ContextoEfeito(
                frames=fs,
                mascaras=ms,
                frames_alt=frames_alt if nome == "corte-de-lamina" else None,
                projeto_dir=p,
                cor=COR_VERDE,
                opcoes={},
                fps=FPS,
            )
            res = REGISTRO[nome](ctx)
            # Quadro representativo para a folha de contato (45% ou 55% do efeito)
            q_idx = int(len(res) * (0.42 if nome == "mergulho-na-letra" else 0.54))
            quadros_grade.append((num, titulo, res[min(q_idx, len(res) - 1)]))

            # Adiciona badge editorial no topo do clipe da demo
            res_com_badge = [desenhar_badge_efeito(fr.copy(), num, titulo, opacidade=1.0) for fr in res]
            sfx_nome = SONS_DEMO.get(nome)
            sfx_arq = (BIBLIOTECA / "sons" / sfx_nome) if sfx_nome else None
            if sfx_arq and not sfx_arq.exists():
                sfx_arq = None

            parte_mp4 = tmp / f"{num}_{nome}.mp4"
            gravar_mp4_com_audio(
                res_com_badge,
                parte_mp4,
                audio_src=video,
                audio_ini=ini_ref + offset / FPS,
                fps=FPS,
                som_extra=sfx_arq,
            )
            partes_mp4.append(parte_mp4)

        # Concatena todos os trechos num único reel demonstrativo
        lista_txt = tmp / "concat.txt"
        lista_txt.write_text("\n".join(f"file '{x.as_posix()}'" for x in partes_mp4), encoding="utf-8")
        destino_mp4 = p / "final" / "Demo 14 efeitos.mp4"
        destino_mp4.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista_txt),
             "-c", "copy", "-movflags", "+faststart", str(destino_mp4)],
            check=True,
        )

        destino_grade = p / "final" / "Demo 14 efeitos - grade.jpg"
        montar_grade_preview(quadros_grade, destino_grade)
        print(f"Pronto!\n  Vídeo: {destino_mp4}\n  Grade: {destino_grade}")


def rodar_efeito_unico(slug: str, nome: str, ini: float | None, dur: float,
                       texto: str | None, cor_hex: str | None, opcoes_extra: dict) -> None:
    if nome not in REGISTRO:
        raise SystemExit(f"Efeito desconhecido: {nome}. Rode --lista para ver os 14 disponíveis.")
    p = pasta(slug)
    edicao = ler(slug)
    _, video = fonte_do_projeto(p, edicao)

    if ini is None:
        ini = escolher_trecho_limpo(edicao)
    print(f"Renderizando efeito '{nome}' em {slug} ({ini:.2f}s, {dur:.2f}s)…", flush=True)
    aquec = ler_trecho_rgb(video, max(ini - 0.6, 0.0), 0.6)
    frames = ler_trecho_rgb(video, ini, dur)
    mascaras = extrair_mascaras(frames, aquecimento=aquec)

    opcoes = dict(opcoes_extra)
    if texto:
        opcoes["texto"] = texto
    ctx = ContextoEfeito(
        frames=frames,
        mascaras=mascaras,
        projeto_dir=p,
        cor=hex_para_rgb(cor_hex) if cor_hex else COR_VERDE,
        opcoes=opcoes,
        fps=FPS,
    )
    res = REGISTRO[nome](ctx)
    destino = p / "final" / f"efeito-{nome}.mp4"
    sfx_nome = SONS_DEMO.get(nome)
    sfx_arq = (BIBLIOTECA / "sons" / sfx_nome) if sfx_nome else None
    if sfx_arq and not sfx_arq.exists():
        sfx_arq = None
    gravar_mp4_com_audio(res, destino, audio_src=video, audio_ini=ini, fps=FPS, som_extra=sfx_arq)
    print(f"Pronto: {destino}")


def aplicar_json_projeto(slug: str) -> None:
    """Aplica projetos/<slug>/efeitos14.json preso às palavras (mesmo padrão do efeitos.py)."""
    p = pasta(slug)
    edicao = ler(slug)
    fonte = next(f for f in edicao["fontes"] if f.get("papel", "bruto") == "bruto")
    aplicado = fonte["arquivo"] == SAIDA_PROJETO
    base = dict(fonte["sem_efeitos"]) if aplicado else {k: fonte[k] for k in CAMPOS_FONTE if k in fonte}
    video = p / base["arquivo"]

    spec_arq = p / "efeitos14.json"
    if not spec_arq.exists():
        raise SystemExit(f"Crie {spec_arq} primeiro (ou use --demo / --efeito <nome>).")
    spec = json.loads(spec_arq.read_text(encoding="utf-8"))
    trans = json.loads((p / "transcricao.json").read_text(encoding="utf-8"))
    palavras = {w["id"]: w for w in (trans["palavras"] if isinstance(trans, dict) else trans)}

    itens = spec.get("efeitos") or []
    if not itens:
        raise SystemExit("efeitos14.json sem itens.")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        prontos: list[tuple[float, float, Path]] = []
        for idx, e in enumerate(itens, 1):
            nome = e["efeito"]
            if nome not in REGISTRO:
                raise SystemExit(f"Efeito {idx} desconhecido: {nome}")
            a = float(palavras[e["ini"]]["inicio"]) - float(e.get("antes", 0.05))
            b = float(palavras[e.get("fim", e["ini"])]["fim"]) + float(e.get("sobra", 0.15))
            a = max(0.0, a)
            dur = max(0.5, b - a)
            print(f"[{idx}/{len(itens)}] Aplicando {nome} ({a:.2f}s–{b:.2f}s)…", flush=True)
            aquec = ler_trecho_rgb(video, max(a - 0.6, 0.0), 0.6)
            frames = ler_trecho_rgb(video, a, dur)
            mascaras = extrair_mascaras(frames, aquecimento=aquec)
            opcoes = dict(e.get("opcoes") or {})
            if "texto" in e:
                opcoes["texto"] = e["texto"]
            ctx = ContextoEfeito(
                frames=frames,
                mascaras=mascaras,
                projeto_dir=p,
                cor=hex_para_rgb(e["cor"]) if "cor" in e else COR_VERDE,
                opcoes=opcoes,
                fps=FPS,
            )
            res = REGISTRO[nome](ctx)
            arq_fx = tmp / f"fx_{idx}.mp4"
            gravar_mp4_com_audio(res, arq_fx, fps=FPS)
            prontos.append((a, b, arq_fx))

        destino = p / SAIDA_PROJETO
        parte = destino.with_name("bruto_efeitos.parte.mp4")
        entradas: list[str] = []
        filtro = [f"[0:v]fps={FPS},scale={W}:{H}:out_color_matrix=bt709:out_range=tv,format=yuv420p[v0]"]
        atual = "v0"
        for i, (a, b, arq_fx) in enumerate(prontos, 1):
            entradas += ["-i", str(arq_fx)]
            filtro.append(
                f"[{i}:v]setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv,format=yuv420p,"
                f"setpts=PTS-STARTPTS+{a:.4f}/TB[s{i}]"
            )
            filtro.append(f"[{atual}][s{i}]overlay=eof_action=pass:enable='between(t,{a:.4f},{b:.4f})'[v{i}]")
            atual = f"v{i}"

        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(video), *entradas,
             "-filter_complex", ";".join(filtro), "-map", f"[{atual}]", "-map", "0:a",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-c:a", "copy", "-movflags", "+faststart", str(parte)],
            check=True,
        )
        parte.replace(destino)

    proxy = p / "midia" / "proxy" / f"{fonte['id']}_efeitos.mp4"
    parte_p = proxy.with_name(proxy.stem + ".parte.mp4")
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(destino), "-vf", "scale=720:1280",
         "-c:v", "libx264", "-preset", "veryfast", "-b:v", "3M",
         "-force_key_frames", "expr:gte(t,n_forced*0.5)", "-c:a", "aac", "-b:a", "128k",
         "-movflags", "+faststart", str(parte_p)],
        check=True,
    )
    parte_p.replace(proxy)

    fonte["sem_efeitos"] = base
    fonte.update(arquivo=SAIDA_PROJETO, largura=W, altura=H, fps=f"{FPS}/1", proxy=proxy.relative_to(p).as_posix())
    (p / "edicao.json").write_text(json.dumps(edicao, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Pronto: {len(itens)} efeitos aplicados em {destino}.")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", nargs="?", help="Slug do projeto em projetos/<slug>/")
    ap.add_argument("--lista", action="store_true", help="Lista os 14 efeitos disponíveis")
    ap.add_argument("--demo", action="store_true", help="Gera um reel demonstrativo com todos os 14 efeitos")
    ap.add_argument("--so", help="Filtrar efeitos na demo por número ou nome separados por vírgula (ex: 01,02,07)")
    ap.add_argument("--dur", type=float, default=2.0, help="Duração em segundos por efeito (padrão: 2.0)")
    ap.add_argument("--sem-grade", action="store_true", help="Não aplicar color grade cinematográfico na demo")
    ap.add_argument("--efeito", help="Renderizar um único efeito em projetos/<slug>/final/")
    ap.add_argument("--ini", type=float, help="Segundo inicial no vídeo fonte (para --efeito)")
    ap.add_argument("--texto", help="Texto customizado (ex: para mergulho-na-letra ou camadas-explodidas)")
    ap.add_argument("--cor", help="Cor de destaque em hex (padrão: #3db489)")
    ap.add_argument("--opcoes", help="JSON extra de opções do efeito")
    a = ap.parse_args()

    if a.lista:
        print("Os 14 efeitos disponíveis em ferramentas/efeitos14.py:\n")
        for num, nome, titulo, desc in CATALOGO:
            print(f"  {num} · {nome:<22} — {titulo}: {desc}")
        return

    if not a.slug:
        ap.error("Informe o slug do projeto (ex: ortognatica) ou use --lista.")

    if a.demo:
        filtro = {x.strip() for x in a.so.split(",") if x.strip()} if a.so else None
        rodar_demo(a.slug, a.dur, filtro, aplicar_grade=not a.sem_grade)
        return

    if a.efeito:
        opcoes = json.loads(a.opcoes) if a.opcoes else {}
        rodar_efeito_unico(a.slug, a.efeito, a.ini, a.dur, a.texto, a.cor, opcoes)
        return

    aplicar_json_projeto(a.slug)


if __name__ == "__main__":
    main()
