"""Efeitos 01 a 05 sobre o ator:
01. carrossel-vertical
02. palavras-rabiscadas
03. fila-de-clones
04. chuva-de-comentarios
05. tela-dividida-3
"""

from __future__ import annotations

import math
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .motor import (
    COR_BRANCO,
    COR_CREME,
    COR_ESCURO,
    COR_MARINHO,
    COR_VERDE,
    ContextoEfeito,
    H,
    W,
    clamp01,
    comp_alfa,
    comp_rgba,
    ease_in_out_cubic,
    ease_out_back,
    ease_out_cubic,
    envelope,
    fonte,
    lerp,
    mascara_vinheta,
)


# ---------------------------------------------------------------------------
# 01 · Carrossel Vertical (parallax de 3 colunas atrás do ator recortado)
# ---------------------------------------------------------------------------

def ef_carrossel_vertical(ctx: ContextoEfeito) -> list[np.ndarray]:
    card_w, card_h = 316, 460
    gap_x, gap_y = 28, 28
    deck = ctx.deck(card_w, card_h)
    passo_y = card_h + gap_y
    n_deck = len(deck)

    # 3 colunas centralizadas no palco 1080x1920
    largura_total = 3 * card_w + 2 * gap_x
    x0 = (W - largura_total) // 2
    col_xs = [x0 + c * (card_w + gap_x) for c in range(3)]
    # Velocidades alternadas (sobe / desce / sobe)
    vel_cols = [float(ctx.opcoes.get("velocidade", 420.0)) * d for d in (-1.0, 0.85, -1.15)]
    offsets_ini = [0, 3, 6]

    vinheta = mascara_vinheta(H, W, forca=0.52)
    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        env = envelope(t, 0.14, 0.14)
        tempo = i / ctx.fps

        # Fundo do carrossel em azul-marinho profundo
        fundo = np.full((H, W, 3), COR_ESCURO, dtype=np.uint8)
        for c in range(3):
            desloc = tempo * vel_cols[c]
            # Quantos cards cobrem a altura toda
            base_idx = int(math.floor(-desloc / passo_y))
            for k in range(-1, 6):
                idx_card = (base_idx + k + offsets_ini[c]) % n_deck
                cy = int(round((base_idx + k) * passo_y + desloc))
                if cy + card_h < 0 or cy > H:
                    continue
                comp_rgba(fundo, deck[idx_card], col_xs[c], cy, opacidade=0.72 if c == 1 else 0.88)

        # Leve escurecimento e vinheta para destacar o ator na frente
        fundo = np.clip(fundo.astype(np.float32) * 0.78 * vinheta, 0, 255).astype(np.uint8)

        # Mistura suave com o frame original na entrada/saída
        base_mist = (
            fundo.astype(np.float32) * env + ctx.frames[i].astype(np.float32) * (1.0 - env)
        ).astype(np.uint8)

        alfa = ctx.mascara(i)
        frame = comp_alfa(base_mist, ctx.frames[i], alfa)
        out.append(frame)

    return out


# ---------------------------------------------------------------------------
# 02 · Palavras Rabiscadas (contorno desenhado + doodles & palavras tremendo)
# ---------------------------------------------------------------------------

def _desenhar_polilinha_tremida(draw: ImageDraw.ImageDraw, pts: list[tuple[float, float]],
                                cor: tuple[int, int, int, int], largura: int,
                                rng: random.Random, jitter: float = 2.5, fechar: bool = False) -> None:
    if len(pts) < 2:
        return
    p_j = [(x + rng.uniform(-jitter, jitter), y + rng.uniform(-jitter, jitter)) for x, y in pts]
    if fechar:
        p_j.append(p_j[0])
    draw.line(p_j, fill=cor, width=largura, joint="curve")


def _desenhar_livro(draw: ImageDraw.ImageDraw, cx: float, cy: float, esc: float,
                    cor: tuple[int, int, int, int], rng: random.Random) -> None:
    """Um livro aberto rabiscado (no lugar da coroa: o criador odonto não quer coroa na cabeça)."""
    e = esc * 1.1
    esq = [(cx, cy + 30 * e), (cx - 70 * e, cy + 14 * e), (cx - 74 * e, cy - 40 * e), (cx - 4 * e, cy - 26 * e), (cx, cy + 30 * e)]
    dir_ = [(cx, cy + 30 * e), (cx + 70 * e, cy + 14 * e), (cx + 74 * e, cy - 40 * e), (cx + 4 * e, cy - 26 * e), (cx, cy + 30 * e)]
    _desenhar_polilinha_tremida(draw, esq, cor, 7, rng, jitter=1.8)
    _desenhar_polilinha_tremida(draw, dir_, cor, 7, rng, jitter=1.8)
    for k in (0, 1, 2):
        y = cy - 14 * e + k * 13 * e
        _desenhar_polilinha_tremida(draw, [(cx - 58 * e, y - 6 * e), (cx - 14 * e, y + 2 * e)], cor, 4, rng, jitter=1.2)
        _desenhar_polilinha_tremida(draw, [(cx + 14 * e, y + 2 * e), (cx + 58 * e, y - 6 * e)], cor, 4, rng, jitter=1.2)


def _desenhar_coroa(draw: ImageDraw.ImageDraw, cx: float, cy: float, esc: float,
                    cor: tuple[int, int, int, int], rng: random.Random) -> None:
    pts = [
        (cx - 58 * esc, cy + 28 * esc),
        (cx - 72 * esc, cy - 22 * esc),
        (cx - 24 * esc, cy + 4 * esc),
        (cx, cy - 42 * esc),
        (cx + 24 * esc, cy + 4 * esc),
        (cx + 72 * esc, cy - 22 * esc),
        (cx + 58 * esc, cy + 28 * esc),
        (cx - 58 * esc, cy + 28 * esc),
    ]
    _desenhar_polilinha_tremida(draw, pts, cor, max(5, int(7 * esc)), rng, jitter=2.2)


def _desenhar_estrela(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float,
                      cor: tuple[int, int, int, int], rng: random.Random) -> None:
    pts = []
    for k in range(10):
        ang = -math.pi / 2 + k * math.pi / 5
        rad = r if k % 2 == 0 else r * 0.42
        pts.append((cx + math.cos(ang) * rad, cy + math.sin(ang) * rad))
    _desenhar_polilinha_tremida(draw, pts, cor, 6, rng, jitter=2.0, fechar=True)


def _desenhar_seta_curva(draw: ImageDraw.ImageDraw, x0: float, y0: float, x1: float, y1: float,
                         curva: float, cor: tuple[int, int, int, int], rng: random.Random) -> None:
    mx, my = (x0 + x1) / 2 + curva, (y0 + y1) / 2 - abs(curva) * 0.4
    pts = []
    for k in range(13):
        u = k / 12.0
        px = (1 - u) ** 2 * x0 + 2 * (1 - u) * u * mx + u ** 2 * x1
        py = (1 - u) ** 2 * y0 + 2 * (1 - u) * u * my + u ** 2 * y1
        pts.append((px, py))
    _desenhar_polilinha_tremida(draw, pts, cor, 6, rng, jitter=1.8)
    # Ponta da seta
    ang = math.atan2(pts[-1][1] - pts[-2][1], pts[-1][0] - pts[-2][0])
    for d in (-2.55, 2.55):
        hx = x1 + math.cos(ang + d) * 26
        hy = y1 + math.sin(ang + d) * 26
        _desenhar_polilinha_tremida(draw, [(x1, y1), (hx, hy)], cor, 6, rng, jitter=1.5)


def ef_palavras_rabiscadas(ctx: ContextoEfeito) -> list[np.ndarray]:
    palavras = ctx.opcoes.get("palavras") or ["diagnóstico", "clareza", "decisão", "seu caso"]
    if isinstance(palavras, str):
        palavras = [p.strip() for p in palavras.split("|") if p.strip()]
    cor_destaque = ctx.cor

    esc = float(ctx.opcoes.get("escala", 1.0))  # letras maiores (siso v8: o nome da série grande)
    f_hand_g = fonte("hand", int(74 * esc))
    f_hand_m = fonte("hand", int(60 * esc))

    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        env = envelope(t, 0.12, 0.14)
        # Seed em 6 fps (efeito "boil" de animação desenhada à mão)
        boil_step = i // 5
        rng = random.Random(4200 + boil_step)

        frame = ctx.frames[i].copy()
        alfa = ctx.mascara(i)

        # Leve escurecimento só do fundo para o rabisco brilhar
        fundo_esc = (frame.astype(np.float32) * (1.0 - float(ctx.opcoes.get("escurece", 0.34)) * env)).astype(np.uint8)
        frame = comp_alfa(fundo_esc, frame, alfa)

        # Extrai maior contorno da silhueta para o traço branco desenhado
        bin_m = (alfa > 0.45).astype(np.uint8) * 255
        bin_m = cv2.dilate(bin_m, np.ones((15, 15), np.uint8))
        contornos, _ = cv2.findContours(bin_m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

        camada = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(camada)

        cx_ator, topo_cabeca = W // 2, int(H * 0.25)
        if contornos:
            maior = max(contornos, key=cv2.contourArea)
            x_b, y_b, w_b, h_b = cv2.boundingRect(maior)
            cx_ator = x_b + w_b // 2
            topo_cabeca = max(y_b, 180)
            # Aproximação suave do contorno + subamostragem
            eps = 0.004 * cv2.arcLength(maior, True)
            aprox = cv2.approxPolyDP(maior, eps, True).reshape(-1, 2)
            # Filtra pontos da borda inferior (não desenha linha reta na base da tela)
            pts_cont = [(float(px), float(py)) for px, py in aprox if py < H - 14]
            # Ordena ao longo da silhueta e desenha progressivamente
            progresso = ease_out_cubic(min(t / 0.45, 1.0))
            k_max = max(2, int(len(pts_cont) * progresso))
            if k_max >= 2:
                # Traço com leve glow + linha branca principal
                _desenhar_polilinha_tremida(draw, pts_cont[:k_max], (*cor_destaque, int(110 * env)), 16, rng, jitter=3.0)
                _desenhar_polilinha_tremida(draw, pts_cont[:k_max], (*COR_CREME, int(245 * env)), 8, rng, jitter=2.2)

        # Coroa acima da cabeça + estrela + setas
        al_coroa = clamp01((t - 0.14) / 0.16) * env
        if al_coroa > 0.02:
            (_desenhar_livro if ctx.opcoes.get('simbolo') == 'livro' else _desenhar_coroa)(draw, cx_ator + 18, topo_cabeca - 75, 0.95 + 0.08 * ease_out_back(al_coroa),
                            (*COR_CREME, int(245 * al_coroa)), rng)
        al_est = clamp01((t - 0.22) / 0.16) * env
        if al_est > 0.02:
            _desenhar_estrela(draw, 145, topo_cabeca + 210, 56, (*cor_destaque, int(245 * al_est)), rng)
            _desenhar_seta_curva(draw, W - 175, topo_cabeca + 115, cx_ator + 195, topo_cabeca + 225,
                                 55, (*COR_CREME, int(235 * al_est)), rng)

        # Palavras manuscritas entrando em sequência ao redor do ator (afastadas do rosto)
        posicoes = [
            (48, max(240, topo_cabeca - 140), f_hand_g, COR_CREME, -7),
            (W - 390, max(260, topo_cabeca - 120), f_hand_g, cor_destaque, 6),
            (54, topo_cabeca + 290, f_hand_m, COR_CREME, -4),
            (W - 360, topo_cabeca + 280, f_hand_m, COR_CREME, 5),
        ]
        for idx_p, texto in enumerate(palavras[:4]):
            t_in = 0.08 + idx_p * 0.14
            ap = clamp01((t - t_in) / 0.14) * env
            if ap <= 0.02:
                continue
            px, py, fnt, cor_t, ang = posicoes[idx_p]
            jx, jy = rng.uniform(-3, 3), rng.uniform(-3, 3)
            # Desenha em patch rotacionado com contorno escuro para contraste forte
            patch = Image.new("RGBA", (int(540 * max(esc, 1) * 1.25), int(150 * max(esc, 1))), (0, 0, 0, 0))
            pd = ImageDraw.Draw(patch)
            for ox, oy in ((-3, 0), (3, 0), (0, -3), (0, 3), (4, 4)):
                pd.text((18 + ox, 18 + oy), texto, font=fnt, fill=(8, 14, 24, int(190 * ap)))
            pd.text((18, 18), texto, font=fnt, fill=(*cor_t, int(252 * ap)))
            # Sublinhado rabiscado na palavra em destaque
            if idx_p in (0, 1):
                bb = pd.textbbox((18, 18), texto, font=fnt)
                _desenhar_polilinha_tremida(
                    pd,
                    [(bb[0], bb[3] + 10), ((bb[0] + bb[2]) / 2, bb[3] + 4), (bb[2], bb[3] + 11)],
                    (*cor_destaque, int(235 * ap)), 5, rng, jitter=1.6,
                )
            rot = patch.rotate(ang + rng.uniform(-1.2, 1.2), resample=Image.Resampling.BICUBIC, expand=True)
            bbr = rot.getbbox() or (0, 0, rot.width, rot.height)
            px = max(20 - bbr[0], min(px, W - 20 - bbr[2]))  # a palavra grande nunca sai da tela
            camada.alpha_composite(rot, (int(px + jx), int(py + jy)))

        frame = comp_rgba(frame, np.array(camada, dtype=np.uint8), 0, 0, opacidade=1.0)
        out.append(frame)

    return out


# ---------------------------------------------------------------------------
# 03 · Fila de Clones (clones simétricos abrindo em leque atrás do ator)
# ---------------------------------------------------------------------------

def ef_fila_de_clones(ctx: ContextoEfeito) -> list[np.ndarray]:
    n_pares = int(ctx.opcoes.get("pares", 3))
    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        # Abre com spring no começo, segura e fecha suavemente no fim
        if t < 0.28:
            abertura = ease_out_back(t / 0.28, s=1.2)
        elif t > 0.78:
            abertura = 1.0 - ease_in_out_cubic((t - 0.78) / 0.22)
        else:
            abertura = 1.0 + 0.03 * math.sin((t - 0.28) * math.pi * 3.0)

        frame_orig = ctx.frames[i]
        alfa = ctx.mascara(i)
        # Fundo levemente escurecido e desfocado para dar profundidade dramática
        env = clamp01(abertura)
        fundo = cv2.GaussianBlur(frame_orig, (0, 0), 9.0)
        fundo = np.clip(fundo.astype(np.float32) * (1.0 - 0.55 * env), 0, 255).astype(np.uint8)
        canvas = (
            fundo.astype(np.float32) * env + frame_orig.astype(np.float32) * (1.0 - env)
        ).astype(np.uint8)

        # Desenha clones do mais distante (n_pares) até o mais próximo (1)
        for camada in range(n_pares, 0, -1):
            esc = 1.0 - camada * 0.065 * env
            dx = int(round(camada * 175 * abertura))
            dy = int(round(camada * 28 * env))
            brilho = max(0.45, 1.0 - camada * 0.17 * env)

            nw, nh = max(1, int(round(W * esc))), max(1, int(round(H * esc)))
            ator_s = cv2.resize(frame_orig, (nw, nh), interpolation=cv2.INTER_LINEAR)
            ator_s = np.clip(ator_s.astype(np.float32) * brilho, 0, 255).astype(np.uint8)
            alfa_s = cv2.resize(alfa, (nw, nh), interpolation=cv2.INTER_LINEAR) * (0.95 - camada * 0.06)
            rgba_s = np.dstack([ator_s, np.clip(alfa_s * 255.0, 0, 255).astype(np.uint8)])

            base_x = (W - nw) // 2
            base_y = (H - nh) // 2 + dy
            for sinal in (-1, 1):
                comp_rgba(canvas, rgba_s, base_x + sinal * dx, base_y, opacidade=env)

        # Ator principal nítido na frente
        canvas = comp_alfa(canvas, frame_orig, alfa)
        out.append(canvas)

    return out


# ---------------------------------------------------------------------------
# 04 · Chuva de Comentários (balões de perguntas/comentários atrás do ator)
# ---------------------------------------------------------------------------

def _criar_pilula_comentario(texto: str, destaque: bool = False,
                             cor: tuple[int, int, int] = COR_VERDE) -> np.ndarray:
    f = fonte("bold", 34)
    tmp = Image.new("RGBA", (10, 10))
    bb = ImageDraw.Draw(tmp).textbbox((0, 0), texto, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    pad_x, pad_y = 32, 20
    pw, ph = tw + pad_x * 2 + 44, th + pad_y * 2

    img = Image.new("RGBA", (pw + 16, ph + 16), (0, 0, 0, 0))
    # Sombra suave
    sombra = Image.new("RGBA", (pw + 16, ph + 16), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([8, 12, pw + 8, ph + 12], radius=ph // 2, fill=(0, 0, 0, 120))
    sombra = sombra.filter(ImageFilter.GaussianBlur(radius=6))
    img = Image.alpha_composite(img, sombra)

    draw = ImageDraw.Draw(img)
    bg = (*cor, 240) if destaque else (246, 244, 240, 238)
    fg = (10, 20, 32, 255) if destaque else (18, 26, 40, 255)
    borda = (255, 255, 255, 190) if destaque else (*cor, 120)
    draw.rounded_rectangle([8, 6, pw + 8, ph + 6], radius=ph // 2, fill=bg, outline=borda, width=2)

    # Bolinha de avatar estilizada (anônima / segura pro CFO)
    ax, ay, ar = 8 + 16, 6 + ph // 2 - 14, 14
    av_cor = (13, 31, 56, 230) if destaque else (*cor, 235)
    draw.ellipse([ax, ay, ax + ar * 2, ay + ar * 2], fill=av_cor)
    draw.text((8 + 56, 6 + pad_y - 2), texto, font=f, fill=fg)
    return np.array(img, dtype=np.uint8)


def ef_chuva_de_comentarios(ctx: ContextoEfeito) -> list[np.ndarray]:
    frases = ctx.opcoes.get("comentarios") or [
        "Dói muito?",
        "Precisa de aparelho?",
        "Já salvei!",
        "Quanto tempo recupera?",
        "Explicação clara demais",
        "Muda a respiração?",
        "Faz mais assim!",
        "Tirei minha dúvida",
        "Quero avaliar",
        "Sem enrolação",
        "Muito didático",
        "Nunca tinham explicado assim",
    ]
    if isinstance(frases, str):
        frases = [s.strip() for s in frases.split("|") if s.strip()]

    cor = ctx.cor
    pilulas_rot = []
    rng = random.Random(77)
    for idx, txt in enumerate(frases):
        raw = _criar_pilula_comentario(txt, destaque=(idx % 4 == 0), cor=cor)
        ang = rng.uniform(-18.0, 18.0)
        pil_img = Image.fromarray(raw).rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
        arr = np.array(pil_img, dtype=np.uint8)
        # Distribui já espalhadas pela altura toda desde o início do clipe
        col = idx % 3
        bx = int(lerp(18, W - arr.shape[1] - 18, col / 2.0) + rng.uniform(-55, 55))
        by_ini = int(lerp(60, H - 120, idx / max(len(frases) - 1, 1)) + rng.uniform(-90, 90))
        vel_y = rng.uniform(320.0, 560.0)
        frente = idx in (1, 6)  # 2 pílulas passam nas bordas na frente para profundidade
        if frente:
            bx = -30 if idx == 1 else W - arr.shape[1] + 30
        pilulas_rot.append((arr, bx, by_ini, vel_y, frente))

    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        env = envelope(t, 0.12, 0.14)
        tempo = i / ctx.fps

        frame = ctx.frames[i]
        alfa = ctx.mascara(i)
        canvas = np.clip(frame.astype(np.float32) * (1.0 - 0.35 * env), 0, 255).astype(np.uint8)

        # Camada atrás do ator
        for arr, bx, by_ini, vel_y, frente in pilulas_rot:
            if frente:
                continue
            cy = int((by_ini + tempo * vel_y) % (H + 900)) - 320
            comp_rgba(canvas, arr, bx, cy, opacidade=0.92 * env)

        # Ator recortado
        canvas = comp_alfa(canvas, frame, alfa)

        # 2 pílulas nas extremidades na frente (nunca cobrindo o rosto)
        for arr, bx, by_ini, vel_y, frente in pilulas_rot:
            if not frente:
                continue
            cy = int((by_ini + tempo * vel_y * 1.15) % (H + 900)) - 220
            comp_rgba(canvas, arr, bx, cy, opacidade=0.82 * env)

        out.append(canvas)

    return out


# ---------------------------------------------------------------------------
# 05 · Tela Dividida em Três (faixas sincronizadas + timeline editorial no topo)
# ---------------------------------------------------------------------------

def _crop_escala(frame: np.ndarray, largura: int, altura: int, zoom: float = 1.0,
                 off_x: float = 0.0, off_y: float = 0.0) -> np.ndarray:
    fh, fw = frame.shape[:2]
    # Calcula janela proporcional ao destino com zoom
    ratio_dst = largura / altura
    ratio_src = fw / fh
    if ratio_src > ratio_dst:
        ch = fh / zoom
        cw = ch * ratio_dst
    else:
        cw = fw / zoom
        ch = cw / ratio_dst
    cx = fw * (0.5 + off_x)
    cy = fh * (0.5 + off_y)
    x0 = int(round(max(0, min(fw - cw, cx - cw / 2))))
    y0 = int(round(max(0, min(fh - ch, cy - ch / 2))))
    x1 = int(round(min(fw, x0 + cw)))
    y1 = int(round(min(fh, y0 + ch)))
    rec = frame[y0:y1, x0:x1]
    return cv2.resize(rec, (largura, altura), interpolation=cv2.INTER_LINEAR)


def ef_tela_dividida_3(ctx: ContextoEfeito) -> list[np.ndarray]:
    cor = ctx.cor
    tags = ctx.opcoes.get("tags") or ["Diagnóstico", "Planejamento", "Execução", "Cuidado"]
    if isinstance(tags, str):
        tags = [x.strip() for x in tags.split("|") if x.strip()]

    # Pré-gera mini strip de timeline com thumbnails do vídeo
    strip_h = 250
    thumb_w, thumb_h = 110, 74
    n_thumbs = W // thumb_w + 2
    thumbs = [
        cv2.resize(ctx.frames[int(k * (ctx.total - 1) / max(n_thumbs - 1, 1))], (thumb_w, thumb_h),
                   interpolation=cv2.INTER_AREA)
        for k in range(n_thumbs)
    ]

    # 3 painéis abaixo da timeline (ou ocupando toda a tela de modo equilibrado)
    faixa_h = (H - strip_h - 16) // 3
    f_tag = fonte("bold", 26)

    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        env = envelope(t, 0.12, 0.12)
        slide = ease_out_cubic(min(t / 0.25, 1.0))

        canvas = np.full((H, W, 3), COR_ESCURO, dtype=np.uint8)

        # 3 faixas sincronizadas com enquadramentos e leves variações de zoom/offset
        fr_atual = ctx.frames[i]
        fr_ant = ctx.frames[max(0, i - 8)]
        fr_dep = ctx.frames[min(n - 1, i + 8)]

        paineis = [
            (_crop_escala(fr_ant, W, faixa_h, zoom=1.18 + 0.06 * t, off_x=-0.03, off_y=-0.16), -1),
            (_crop_escala(fr_atual, W, faixa_h, zoom=1.05 + 0.04 * t, off_x=0.0, off_y=-0.12), 1),
            (_crop_escala(fr_dep, W, faixa_h, zoom=1.35 + 0.08 * t, off_x=0.03, off_y=-0.16), -1),
        ]

        y_cur = strip_h + 8
        for idx_p, (painel, direcao) in enumerate(paineis):
            # Leve grade diferencial nas faixas secundárias para destaque central
            if idx_p != 1:
                painel = np.clip(painel.astype(np.float32) * 0.84, 0, 255).astype(np.uint8)
            dx = int(round((1.0 - slide) * 280 * direcao))
            x_dst0 = max(dx, 0)
            x_dst1 = min(W + dx, W)
            x_src0 = max(-dx, 0)
            x_src1 = x_src0 + (x_dst1 - x_dst0)
            if x_dst1 > x_dst0:
                canvas[y_cur:y_cur + faixa_h, x_dst0:x_dst1] = painel[:, x_src0:x_src1]
            # Linha divisória fina na cor da marca
            if idx_p < 2:
                canvas[y_cur + faixa_h:y_cur + faixa_h + 4, :] = cor
            y_cur += faixa_h + 4

        # Barra superior estilo timeline de edição
        barra = Image.new("RGBA", (W, strip_h), (10, 14, 22, 248))
        draw = ImageDraw.Draw(barra)
        # Filmstrip
        scroll_x = int(t * 140)
        for k, th in enumerate(thumbs):
            tx = k * (thumb_w + 4) - scroll_x
            if tx + thumb_w < 0 or tx > W:
                continue
            barra.paste(Image.fromarray(th).convert("RGBA"), (tx, 26))
        # Marcadores de trilha + pílulas de ação
        tx_pill = 38
        for idx_t, tag in enumerate(tags[:4]):
            ativo = int(t * len(tags[:4])) == idx_t
            pw = 235
            bg = (*cor, 230) if ativo else (28, 36, 52, 230)
            fg = (10, 20, 32, 255) if ativo else (*COR_CREME, 220)
            draw.rounded_rectangle([tx_pill, 126, tx_pill + pw, 186], radius=14, fill=bg,
                                   outline=(*cor, 180) if ativo else (255, 255, 255, 45), width=2)
            bb = draw.textbbox((0, 0), tag, font=f_tag)
            draw.text((tx_pill + (pw - (bb[2] - bb[0])) // 2, 141), tag, font=f_tag, fill=fg)
            tx_pill += pw + 18
        # Agulha de playhead andando na timeline
        px_play = int(lerp(40, W - 40, t))
        draw.rectangle([px_play - 2, 16, px_play + 2, strip_h - 10], fill=(*COR_CREME, 245))
        draw.polygon([(px_play - 12, 12), (px_play + 12, 12), (px_play, 28)], fill=(*cor, 255))
        draw.line([(0, strip_h - 2), (W, strip_h - 2)], fill=(*cor, 180), width=3)

        comp_rgba(canvas, np.array(barra, dtype=np.uint8), 0, 0, opacidade=1.0)

        # Mistura na entrada/saída
        out_f = (canvas.astype(np.float32) * env + fr_atual.astype(np.float32) * (1.0 - env)).astype(np.uint8)
        out.append(out_f)

    return out


EFEITOS_GRUPO1 = {
    "carrossel-vertical": ef_carrossel_vertical,
    "palavras-rabiscadas": ef_palavras_rabiscadas,
    "fila-de-clones": ef_fila_de_clones,
    "chuva-de-comentarios": ef_chuva_de_comentarios,
    "tela-dividida-3": ef_tela_dividida_3,
}
