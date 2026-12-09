"""Efeitos 11 a 14 sobre o ator:
11. antes-depois-diagonal
12. tunel-de-videos
13. sumir-com-o-vento
14. corpo-de-codigo
"""

from __future__ import annotations

import math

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
    ease_out_cubic,
    envelope,
    fonte,
    grade_cinema,
    lerp,
    projetar_card_3d,
    warpar_perspectiva_rgba,
)


# ---------------------------------------------------------------------------
# 11 · Antes e Depois na Diagonal (barra diagonal com <> revelando tratamento)
# ---------------------------------------------------------------------------

def ef_antes_depois_diagonal(ctx: ContextoEfeito) -> list[np.ndarray]:
    cor = ctx.cor
    rotulo_a = str(ctx.opcoes.get("rotulo_antes", "ANTES")).upper()
    rotulo_b = str(ctx.opcoes.get("rotulo_depois", "✓ Pronto"))
    inclinacao = 0.24  # inclinação diagonal da barra
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

    f_badge = fonte("bold", 34)
    f_icon = fonte("bold", 32)
    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        # Varre de 0.85 -> 0.18 -> 0.50 (revelando dramaticamente o "Depois")
        if t < 0.62:
            pos = lerp(0.86, 0.16, ease_in_out_cubic(t / 0.62))
        else:
            pos = lerp(0.16, 0.50, ease_in_out_cubic((t - 0.62) / 0.38))

        fr = ctx.frames[i]
        # Lado "Antes": dessaturado, contraste baixo (cara de bruto cru)
        cinza = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY)[..., None].astype(np.float32)
        fr_antes = np.clip(fr.astype(np.float32) * 0.42 + cinza * 0.58, 0, 255)
        fr_antes = np.clip((fr_antes - 128.0) * 0.78 + 124.0, 0, 255).astype(np.uint8)

        # Lado "Depois": color grade cinematográfico + micro-nitidez
        if ctx.frames_alt is not None and i < len(ctx.frames_alt):
            fr_depois = ctx.frames_alt[i]
        else:
            fr_depois = grade_cinema(fr, 1.0, 0.30)

        # Equação da linha diagonal: x_linha(y) = pos*W + (y - H/2) * inclinacao
        x_linha = pos * W + (yy - H * 0.5) * inclinacao
        mask_depois = np.clip((xx - x_linha) / 3.0 + 0.5, 0.0, 1.0)[..., None].astype(np.float32)
        canvas = np.clip(
            fr_depois.astype(np.float32) * mask_depois + fr_antes.astype(np.float32) * (1.0 - mask_depois) + 0.5,
            0, 255,
        ).astype(np.uint8)

        # Desenha linha branca brilhante + alça circular <> + badges
        cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(cam)
        x_top = int(round(pos * W - H * 0.5 * inclinacao))
        x_bot = int(round(pos * W + H * 0.5 * inclinacao))
        draw.line([(x_top, 0), (x_bot, H)], fill=(*cor, 140), width=16)
        draw.line([(x_top, 0), (x_bot, H)], fill=(255, 255, 255, 248), width=6)

        # Círculo central <> na linha
        cx_h = int(round(pos * W))
        cy_h = H // 2
        r_h = 44
        draw.ellipse([cx_h - r_h, cy_h - r_h, cx_h + r_h, cy_h + r_h],
                     fill=(12, 22, 36, 235), outline=(*COR_CREME, 245), width=4)
        bb = draw.textbbox((0, 0), "< >", font=f_icon)
        draw.text((cx_h - (bb[2] - bb[0]) // 2, cy_h - (bb[3] - bb[1]) // 2 - 4), "< >",
                  font=f_icon, fill=(*cor, 255))

        # Badge ANTES (canto superior esquerdo)
        if pos > 0.24:
            b1 = draw.textbbox((0, 0), rotulo_a, font=f_badge)
            bw1, bh1 = b1[2] - b1[0], b1[3] - b1[1]
            draw.rounded_rectangle([54, 420, 54 + bw1 + 42, 420 + bh1 + 24], radius=16,
                                   fill=(20, 24, 32, 210), outline=(255, 255, 255, 110), width=2)
            draw.text((75, 430), rotulo_a, font=f_badge, fill=(220, 226, 234, 240))

        # Badge Pronto (direita inferior)
        if pos < 0.78:
            b2 = draw.textbbox((0, 0), rotulo_b, font=f_badge)
            bw2, bh2 = b2[2] - b2[0], b2[3] - b2[1]
            rx = W - bw2 - 96
            draw.rounded_rectangle([rx, 1260, rx + bw2 + 44, 1260 + bh2 + 24], radius=16,
                                   fill=(10, 24, 38, 225), outline=(*cor, 240), width=2)
            draw.text((rx + 22, 1270), rotulo_b, font=f_badge, fill=(*cor, 255))

        comp_rgba(canvas, np.array(cam, dtype=np.uint8), 0, 0, opacidade=1.0)
        out.append(canvas)

    return out


# ---------------------------------------------------------------------------
# 12 · Túnel de Vídeos 3D (corredor infinito de cards voando para a câmera)
# ---------------------------------------------------------------------------

def ef_tunel_de_videos(ctx: ContextoEfeito) -> list[np.ndarray]:
    card_w, card_h = 300, 420
    deck = ctx.deck(card_w, card_h)
    n_deck = len(deck)
    n_slots = 8
    n_ondas = 4
    z_max = 2200.0
    z_min = -450.0
    z_span = z_max - z_min

    # Pré-configura os cards do túnel em anéis radiais ao redor do eixo Z
    itens_tunel = []
    for onda in range(n_ondas):
        for s in range(n_slots):
            ang = s * (2.0 * math.pi / n_slots) + (onda % 2) * (math.pi / n_slots)
            raio_x = 560.0 + (s % 2) * 80.0
            raio_y = 740.0 + ((s + 1) % 2) * 90.0
            z_off = (onda / n_ondas + s / (n_slots * n_ondas * 1.3)) % 1.0
            card_idx = (onda * n_slots + s) % n_deck
            itens_tunel.append((ang, raio_x, raio_y, z_off, card_idx))

    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        env = envelope(t, 0.14, 0.14)
        progresso_tunel = t * 1.65  # velocidade constante e fluida

        fr = ctx.frames[i]
        alfa = ctx.mascara(i)
        canvas = np.full((H, W, 3), COR_ESCURO, dtype=np.uint8)

        # Calcula posição Z de cada card e ordena do fundo pra frente
        render_lista = []
        for ang, rx, ry, z_off, cidx in itens_tunel:
            u = (z_off + progresso_tunel) % 1.0  # 0 = fundo distante, 1 = passou da câmera
            cz = lerp(z_max, z_min, u)
            cx = math.cos(ang) * rx
            cy = math.sin(ang) * ry
            # Cards inclinam levemente para o centro do túnel
            rot_y = -math.cos(ang) * 24.0
            rot_x = math.sin(ang) * 18.0
            # Neblina de profundidade no fundo e fade rápido ao sair da lente
            op = clamp01(u / 0.22) * clamp01((1.0 - u) / 0.12) * env
            if op > 0.02:
                render_lista.append((cz, cx, cy, rot_x, rot_y, cidx, op))

        for cz, cx, cy, rot_x, rot_y, cidx, op in sorted(render_lista, key=lambda x: x[0], reverse=True):
            pts = projetar_card_3d(card_w, card_h, cx, cy, cz, rot_x=rot_x, rot_y=rot_y, focal=980.0)
            warpar_perspectiva_rgba(canvas, deck[cidx], pts, opacidade=op * 0.92)

        # Mistura fundo na entrada/saída
        fundo_final = (
            canvas.astype(np.float32) * env + fr.astype(np.float32) * (1.0 - env)
        ).astype(np.uint8)

        # Ator recortado no centro com leve redução de escala (sensação de imersão no túnel)
        esc_ator = lerp(1.0, 0.90, env)
        aw, ah = int(round(W * esc_ator)), int(round(H * esc_ator))
        fr_s = cv2.resize(fr, (aw, ah), interpolation=cv2.INTER_LINEAR)
        al_s = cv2.resize(alfa, (aw, ah), interpolation=cv2.INTER_LINEAR)
        rgba_ator = np.dstack([fr_s, np.clip(al_s * 255.0, 0, 255).astype(np.uint8)])
        comp_rgba(fundo_final, rgba_ator, (W - aw) // 2, H - ah, opacidade=1.0)
        out.append(fundo_final)

    return out


# ---------------------------------------------------------------------------
# 13 · Sumir com o Vento (desintegração do ator em partículas sopradas)
# ---------------------------------------------------------------------------

def ef_sumir_com_o_vento(ctx: ContextoEfeito) -> list[np.ndarray]:
    fundo_placa = ctx.fundo_limpo()
    cor = ctx.cor
    n = ctx.total

    # Mapa de ruído suave (turbulência) para a frente de erosão parecer orgânica e não reta
    rng = np.random.default_rng(1337)
    noise_low = rng.uniform(0.0, 1.0, (48, 27)).astype(np.float32)
    noise_map = cv2.resize(noise_low, (W, H), interpolation=cv2.INTER_CUBIC)
    noise_map = cv2.GaussianBlur(noise_map, (0, 0), 18.0)

    # Limiar de desintegração varrendo da direita para a esquerda com turbulência
    xx_norm = np.linspace(0.0, 1.0, W, dtype=np.float32)[None, :]
    yy_norm = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None]
    # Direita (x=1) desintegra primeiro -> tempo baixo; esquerda (x=0) por último
    t_erosao = (1.0 - xx_norm) * 0.62 + yy_norm * 0.10 + noise_map * 0.28
    # Normaliza para [0.10 .. 0.72] para começar limpo e terminar vazio
    t_erosao = 0.10 + (t_erosao - t_erosao.min()) / max(t_erosao.max() - t_erosao.min(), 1e-4) * 0.62

    # Amostra grade densa de partículas sobre o ator (no quadro inicial)
    stride = 7
    alfa_ref = ctx.mascara(min(5, n - 1))
    gy, gx = np.mgrid[0:H:stride, 0:W:stride]
    valido = alfa_ref[gy, gx] > 0.35
    py0 = gy[valido].astype(np.float32)
    px0 = gx[valido].astype(np.float32)
    pt0 = t_erosao[gy[valido], gx[valido]].astype(np.float32)
    cores_p = ctx.frames[min(5, n - 1)][gy[valido], gx[valido]].astype(np.float32)

    n_p = len(px0)
    vx = rng.uniform(420.0, 1180.0, n_p).astype(np.float32)
    vy = rng.uniform(-340.0, 90.0, n_p).astype(np.float32)
    turb_f = rng.uniform(2.5, 6.5, n_p).astype(np.float32)
    turb_a = rng.uniform(18.0, 62.0, n_p).astype(np.float32)
    tam_p = rng.integers(2, 5, n_p)
    vida = rng.uniform(0.22, 0.42, n_p).astype(np.float32)
    # 12% das partículas ganham leve brilho na cor da marca
    eh_brilho = rng.random(n_p) < 0.12
    cores_p[eh_brilho] = cores_p[eh_brilho] * 0.4 + np.array(cor, np.float32) * 0.6

    out: list[np.ndarray] = []

    for i in range(n):
        t = i / max(n - 1, 1)
        fr = ctx.frames[i]
        alfa = ctx.mascara(i)

        # Máscara de sobrevivência do ator (suavizada na borda de erosão)
        sobrevive = np.clip((t_erosao - t) / 0.045, 0.0, 1.0).astype(np.float32)
        alfa_ef = alfa * sobrevive

        canvas = comp_alfa(fundo_placa, fr, alfa_ef)

        # Partículas ativas: já descolaram (t >= pt0) e ainda estão vivas (t < pt0 + vida)
        dt = t - pt0
        ativo = (dt > 0.0) & (dt < vida)
        if np.any(ativo):
            d = dt[ativo]
            u = d / vida[ativo]  # 0 -> 1
            # Aceleração do vento para a direita + ondulação vertical
            cur_x = px0[ativo] + vx[ativo] * (d ** 1.25)
            cur_y = py0[ativo] + vy[ativo] * d + np.sin(d * turb_f[ativo] * 6.0) * turb_a[ativo] * u
            op_p = np.clip(1.0 - u ** 1.35, 0.0, 1.0)

            ix = np.round(cur_x).astype(np.int32)
            iy = np.round(cur_y).astype(np.int32)
            dentro = (ix >= 2) & (ix < W - 3) & (iy >= 2) & (iy < H - 3)
            ix, iy = ix[dentro], iy[dentro]
            op_p = op_p[dentro][..., None]
            cp = cores_p[ativo][dentro]
            tams = tam_p[ativo][dentro]

            # Desenho vetorizado rápido em blocos 2x2 e 3x3
            for dy_p in (0, 1):
                for dx_p in (0, 1):
                    y_idx, x_idx = iy + dy_p, ix + dx_p
                    dst = canvas[y_idx, x_idx].astype(np.float32)
                    canvas[y_idx, x_idx] = np.clip(cp * op_p + dst * (1.0 - op_p), 0, 255).astype(np.uint8)
            grandes = tams >= 4
            if np.any(grandes):
                y_g, x_g = iy[grandes] + 2, ix[grandes] + 2
                dst = canvas[y_g, x_g].astype(np.float32)
                canvas[y_g, x_g] = np.clip(cp[grandes] * op_p[grandes] + dst * (1.0 - op_p[grandes]), 0, 255).astype(np.uint8)

        out.append(canvas)

    return out


# ---------------------------------------------------------------------------
# 14 · Corpo de Código / Scanner Clínico (feixe desce transformando a silhueta)
# ---------------------------------------------------------------------------

def _gerar_textura_matriz(cor_principal: tuple[int, int, int], modo: str, seed: int) -> np.ndarray:
    """Gera uma camada densa de texto monospace para preencher a silhueta."""
    if modo == "codigo":
        tokens = [
            "const", "async", "render()", "0x3F", "motion", "=>", "scale:1.0",
            "frame++", "mask[i]", "gsap.to", "alpha", "px", "return", "true",
            "0101", "shader", "blur(0)", "vec3", "init()", "export",
        ]
    else:
        # Modo clínico / bucomaxilofacial Dr. Lucas
        tokens = [
            "DIAGNÓSTICO", "ORTOGNÁTICA", "MAXILA", "MANDÍBULA", "ATM",
            "OCLUSÃO", "3D-SCAN", "PLANEJAMENTO", "RESPIRAÇÃO", "FUNCIONAL",
            "CRO-SP", "BUCOMAXILO", "SIMETRIA", "AVALIAÇÃO", "PRECISÃO",
            "01", "02", "03", "mm", "CT-3D",
        ]
    rng = np.random.default_rng(seed)
    img = Image.new("RGB", (W, H), (4, 12, 18))
    draw = ImageDraw.Draw(img)
    f = fonte("mono", 22)
    linha_h = 26
    for y in range(6, H, linha_h):
        partes = []
        comp = 0
        while comp < 95:
            tok = tokens[int(rng.integers(0, len(tokens)))]
            partes.append(tok)
            comp += len(tok) + 1
        texto_l = " ".join(partes)
        # Alterna leve tom creme e verde da marca
        cor_l = cor_principal if (y // linha_h) % 3 != 0 else COR_CREME
        draw.text((8, y), texto_l, font=f, fill=cor_l)
    return np.array(img, dtype=np.uint8)


def ef_corpo_de_codigo(ctx: ContextoEfeito) -> list[np.ndarray]:
    cor = ctx.cor
    modo = str(ctx.opcoes.get("modo", "clinico")).lower()  # "clinico" ou "codigo"

    # Pré-gera 6 variações da matriz (cintilação estilo Matrix a ~8 fps, super rápido!)
    texturas = [_gerar_textura_matriz(cor, modo, 900 + k) for k in range(6)]
    yy = np.arange(H, dtype=np.float32)[:, None]

    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        fr = ctx.frames[i]
        alfa = ctx.mascara(i)

        # Feixe desce de 0.08*H -> 0.96*H (0..0.68), segura (0.68..0.82), volta subindo (0.82..1.0)
        if t < 0.68:
            p_scan = ease_in_out_cubic(t / 0.68)
            scan_y = lerp(H * 0.06, H * 0.96, p_scan)
            ativo_feixe = 1.0
        elif t < 0.84:
            scan_y = H * 0.96
            ativo_feixe = 0.55
        else:
            p_volta = ease_in_out_cubic((t - 0.84) / 0.16)
            scan_y = lerp(H * 0.96, H * 0.04, p_volta)
            ativo_feixe = 1.0 - p_volta * 0.5

        # Região já varrida pelo scanner (acima da barra)
        varrido = np.clip((scan_y - yy) / 24.0 + 0.5, 0.0, 1.0)  # (H, 1)

        # Brilho real do ator modula a matriz de texto (mantém o rosto reconhecível!)
        lum = cv2.cvtColor(fr, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
        lum_boost = np.clip(0.32 + np.power(lum, 0.72) * 1.15, 0.25, 1.35)[..., None]

        tex = texturas[(i // 4) % len(texturas)].astype(np.float32)
        corpo_matriz = np.clip(tex * lum_boost, 0, 255)

        # Fundo levemente escurecido na parte já varrida
        fundo = np.clip(fr.astype(np.float32) * (1.0 - 0.52 * varrido[..., None]), 0, 255).astype(np.uint8)

        # Silhueta do ator: acima do scanner vira matriz brilhante; abaixo continua real
        ator_misto = (
            corpo_matriz * varrido[..., None] + fr.astype(np.float32) * (1.0 - varrido[..., None])
        ).astype(np.uint8)

        # Contorno sutil brilhante na borda do corpo escaneado
        bin_m = (alfa > 0.45).astype(np.uint8) * 255
        borda = cv2.dilate(bin_m, np.ones((7, 7), np.uint8)) - cv2.erode(bin_m, np.ones((3, 3), np.uint8))
        borda_f = (borda.astype(np.float32) / 255.0) * varrido

        canvas = comp_alfa(fundo, ator_misto, alfa)
        canvas = np.clip(
            canvas.astype(np.float32) + borda_f[..., None] * np.array(cor, np.float32) * 0.7,
            0, 255,
        ).astype(np.uint8)

        # Feixe horizontal de scanner com glow suave
        if ativo_feixe > 0.05:
            dist_feixe = np.abs(yy - scan_y)
            glow = np.exp(-(dist_feixe / 26.0) ** 2)[..., None] * ativo_feixe
            linha = np.exp(-(dist_feixe / 4.0) ** 2)[..., None] * ativo_feixe
            canvas = np.clip(
                canvas.astype(np.float32)
                + glow * np.array(cor, np.float32) * 0.85
                + linha * np.array(COR_BRANCO, np.float32) * 0.95,
                0, 255,
            ).astype(np.uint8)

        out.append(canvas)

    return out


EFEITOS_GRUPO3 = {
    "antes-depois-diagonal": ef_antes_depois_diagonal,
    "tunel-de-videos": ef_tunel_de_videos,
    "sumir-com-o-vento": ef_sumir_com_o_vento,
    "corpo-de-codigo": ef_corpo_de_codigo,
}
