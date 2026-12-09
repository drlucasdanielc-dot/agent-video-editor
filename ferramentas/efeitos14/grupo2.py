"""Efeitos 06 a 10 sobre o ator:
06. corte-de-lamina
07. mergulho-na-letra
08. camadas-explodidas
09. orbita-dupla
10. dolly-zoom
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
    ease_in_expo,
    ease_in_out_cubic,
    ease_out_cubic,
    ease_out_expo,
    envelope,
    fonte,
    grade_cinema,
    lerp,
    mascara_vinheta,
    projetar_card_3d,
    warpar_perspectiva_rgba,
)


# ---------------------------------------------------------------------------
# 06 · Corte de Lâmina (corte diagonal luminoso separando a tela em 2 metades)
# ---------------------------------------------------------------------------

def ef_corte_de_lamina(ctx: ContextoEfeito) -> list[np.ndarray]:
    cor = ctx.cor
    # Reta diagonal de (W, 0.34*H) até (0, 0.66*H)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    y_linha = 0.66 * H - 0.32 * H * (xx / W)
    # Metade superior (acima da linha) e inferior (abaixo da linha)
    mask_sup = (yy < y_linha).astype(np.float32)
    # Direção tangente ao corte (para deslizar ao longo da diagonal) + afastamento normal
    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        fr_a = ctx.frames[i]
        if ctx.frames_alt is not None and i < len(ctx.frames_alt):
            fr_b = ctx.frames_alt[i]
        else:
            # Revela plano mais fechado + color grade cinematográfico
            z = 1.18
            ch, cw = int(H / z), int(W / z)
            y0, x0 = (H - ch) // 2 - 40, (W - cw) // 2
            y0 = max(0, min(H - ch, y0))
            fr_b = cv2.resize(fr_a[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)
            fr_b = grade_cinema(fr_b, 1.0, 0.30)

        # Fase 1 (0.00 - 0.28): linha da lâmina risca a diagonal rapidamente
        # Fase 2 (0.28 - 0.85): metades deslizam abrindo a cena B por baixo
        # Fase 3 (0.85 - 1.00): cena B limpa
        if t < 0.28:
            p_risca = ease_out_expo(t / 0.28)
            canvas = fr_a.copy()
            # Micro-tremor de impacto perto do corte
            if t > 0.20:
                sh = int(round(math.sin(i * 2.5) * 10 * ((t - 0.20) / 0.08)))
                canvas = np.roll(canvas, sh, axis=1)
            # Traço luminoso correndo na diagonal
            cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dr = ImageDraw.Draw(cam)
            x_end = int(W * (1.0 - p_risca))
            y_end = int(0.66 * H - 0.32 * H * (x_end / W))
            dr.line([(W, int(0.34 * H)), (x_end, y_end)], fill=(*cor, 210), width=26)
            cam_blur = cam.filter(ImageFilter.GaussianBlur(radius=14))
            dr2 = ImageDraw.Draw(cam_blur)
            dr2.line([(W, int(0.34 * H)), (x_end, y_end)], fill=(255, 255, 255, 255), width=8)
            comp_rgba(canvas, np.array(cam_blur, dtype=np.uint8), 0, 0, opacidade=1.0)
            out.append(canvas)
            continue

        p_abre = ease_in_out_cubic(clamp01((t - 0.28) / 0.56))
        if p_abre >= 0.999:
            out.append(fr_b)
            continue

        # Começa com cena B revelada ao fundo
        canvas = fr_b.copy()
        # Sombra sutil de recorte na cena B
        dist_slide = p_abre * 1180.0
        # Desloca metade superior para direita-cima e metade inferior para esquerda-baixo
        dx_sup = int(round(dist_slide * 0.86))
        dy_sup = int(round(-dist_slide * 0.52))
        dx_inf = -dx_sup
        dy_inf = -dy_sup

        # Aplica translação via warpAffine em cada metade com alfa
        rgba_sup = np.dstack([fr_a, (mask_sup * 255).astype(np.uint8)])
        rgba_inf = np.dstack([fr_a, ((1.0 - mask_sup) * 255).astype(np.uint8)])

        M_sup = np.array([[1, 0, dx_sup], [0, 1, dy_sup]], dtype=np.float32)
        M_inf = np.array([[1, 0, dx_inf], [0, 1, dy_inf]], dtype=np.float32)
        w_sup = cv2.warpAffine(rgba_sup, M_sup, (W, H), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        w_inf = cv2.warpAffine(rgba_inf, M_inf, (W, H), borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))

        comp_rgba(canvas, w_sup, 0, 0, opacidade=1.0)
        comp_rgba(canvas, w_inf, 0, 0, opacidade=1.0)

        # Linha brilhante acompanhando as duas bordas no início da abertura
        brilho = clamp01(1.0 - p_abre * 2.2)
        if brilho > 0.02:
            cam = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            dr = ImageDraw.Draw(cam)
            dr.line([(W + dx_sup, int(0.34 * H) + dy_sup), (dx_sup, int(0.66 * H) + dy_sup)],
                    fill=(*cor, int(230 * brilho)), width=12)
            dr.line([(W + dx_inf, int(0.34 * H) + dy_inf), (dx_inf, int(0.66 * H) + dy_inf)],
                    fill=(255, 255, 255, int(240 * brilho)), width=8)
            comp_rgba(canvas, np.array(cam, dtype=np.uint8), 0, 0, opacidade=1.0)

        out.append(canvas)

    return out


# ---------------------------------------------------------------------------
# 07 · Mergulho na Letra (vídeo dentro do texto gigante + zoom atravessando)
# ---------------------------------------------------------------------------

def ef_mergulho_na_letra(ctx: ContextoEfeito) -> list[np.ndarray]:
    texto = str(ctx.opcoes.get("texto", "DECISÃO")).upper().strip() or "DECISÃO"
    cor = ctx.cor

    # Calcula maior tamanho de fonte que cabe confortavelmente em 88% da largura (e <= 42% da altura)
    multilinha = "\n" in texto
    tam = 290
    while tam > 90:
        f = fonte("black", tam)
        tmp = Image.new("L", (W, H), 0)
        dr = ImageDraw.Draw(tmp)
        bb = dr.multiline_textbbox((0, 0), texto, font=f, align="center", spacing=18) if multilinha else dr.textbbox((0, 0), texto, font=f)
        if (bb[2] - bb[0]) <= int(W * 0.88) and (bb[3] - bb[1]) <= int(H * 0.42):
            break
        tam -= 12

    f = fonte("black", tam)
    mask_base = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask_base)
    bb = md.multiline_textbbox((0, 0), texto, font=f, align="center", spacing=18) if multilinha else md.textbbox((0, 0), texto, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (W - tw) // 2 - bb[0]
    ty = (H - th) // 2 - bb[1]
    if multilinha:
        md.multiline_text((tx, ty), texto, font=f, fill=255, align="center", spacing=18)
    else:
        md.text((tx, ty), texto, font=f, fill=255)
    mask_arr = np.array(mask_base, dtype=np.uint8)

    # Encontra o pixel branco mais próximo do centro para mirar o "mergulho" da câmera
    ys, xs = np.where(mask_arr > 200)
    if len(xs) > 0:
        dists = (xs - W / 2.0) ** 2 + (ys - H / 2.0) ** 2
        idx_c = int(np.argmin(dists))
        pivot_x, pivot_y = float(xs[idx_c]), float(ys[idx_c])
    else:
        pivot_x, pivot_y = W / 2.0, H / 2.0

    # Contorno sutil das letras
    borda_base = cv2.dilate(mask_arr, np.ones((7, 7), np.uint8)) - cv2.erode(mask_arr, np.ones((3, 3), np.uint8))
    borda_f = (borda_base.astype(np.float32) / 255.0)[..., None]

    # Fundo escuro com leve gradiente radial
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r2 = ((xx - W * 0.5) / (W * 0.7)) ** 2 + ((yy - H * 0.5) / (H * 0.5)) ** 2
    glow_bg = np.clip(1.0 - r2, 0.0, 1.0)[..., None]
    fundo_esc = np.clip(
        np.array(COR_ESCURO, np.float32) + glow_bg * np.array([14, 28, 44], np.float32),
        0, 255,
    ).astype(np.uint8)

    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        fr = ctx.frames[i]

        # 0.00 - 0.14: letras entram com leve zoom-out de assentamento (0.86 -> 1.0)
        # 0.14 - 0.48: segura lendo o texto com o vídeo vivo dentro (leve respiração 1.0 -> 1.08)
        # 0.48 - 0.90: mergulho exponencial (1.08 -> 32.0) atravessando a letra
        # 0.90 - 1.00: vídeo em tela cheia limpo
        if t < 0.14:
            p = ease_out_cubic(t / 0.14)
            escala = lerp(0.84, 1.0, p)
            borda_op = 0.85 * p
        elif t < 0.48:
            p = (t - 0.14) / 0.34
            escala = lerp(1.0, 1.08, p)
            borda_op = 0.85
        elif t < 0.90:
            p = (t - 0.48) / 0.42
            escala = 1.08 * (30.0 ** ease_in_expo(p))
            borda_op = 0.85 * clamp01(1.0 - p * 2.5)
        else:
            out.append(fr)
            continue

        # Transforma a máscara centrada no pivot da letra
        M = np.array([
            [escala, 0.0, W * 0.5 - pivot_x * escala],
            [0.0, escala, H * 0.5 - pivot_y * escala],
        ], dtype=np.float32)
        m_w = cv2.warpAffine(mask_arr, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
        a = (m_w.astype(np.float32) / 255.0)[..., None]

        # Vídeo dentro das letras com leve contraste extra
        canvas = (fr.astype(np.float32) * a + fundo_esc.astype(np.float32) * (1.0 - a))

        if borda_op > 0.02:
            b_w = cv2.warpAffine(borda_base, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
            ba = (b_w.astype(np.float32) / 255.0)[..., None] * borda_op
            cor_b = np.array(COR_CREME, np.float32) * 0.75 + np.array(cor, np.float32) * 0.25
            canvas = canvas * (1.0 - ba) + cor_b * ba

        out.append(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))

    return out


# ---------------------------------------------------------------------------
# 08 · Camadas Explodidas 3D (Cenário -> Pessoa -> Texto -> Interface)
# ---------------------------------------------------------------------------

def _criar_plano_vidro(largura: int, altura: int, rotulo: str, cor: tuple[int, int, int],
                       conteudo_rgba: np.ndarray | None = None, fundo_opacidade: int = 18) -> np.ndarray:
    img = Image.new("RGBA", (largura, altura), (255, 255, 255, fundo_opacidade))
    if conteudo_rgba is not None:
        cont = Image.fromarray(conteudo_rgba).resize((largura, altura), Image.Resampling.BILINEAR)
        img = Image.alpha_composite(img, cont)
    # Máscara arredondada
    mask = Image.new("L", (largura, altura), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, largura - 1, altura - 1], radius=34, fill=255)
    # Multiplica o alfa existente pela máscara arredondada
    arr = np.array(img, dtype=np.uint8)
    m_arr = np.array(mask, dtype=np.float32) / 255.0
    arr[..., 3] = np.clip(arr[..., 3].astype(np.float32) * m_arr, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr, mode="RGBA")

    # Borda translúcida estilo vidro + pílula de rótulo
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([2, 2, largura - 3, altura - 3], radius=34,
                           outline=(255, 255, 255, 130), width=4)
    f = fonte("bold", 34)
    bb = draw.textbbox((0, 0), rotulo, font=f)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = 36, 36
    draw.rounded_rectangle([px, py, px + tw + 40, py + th + 22], radius=16,
                           fill=(10, 18, 30, 230), outline=(*cor, 220), width=2)
    draw.text((px + 20, py + 9), rotulo, font=f, fill=(*COR_CREME, 255))
    return np.array(img, dtype=np.uint8)


def ef_camadas_explodidas(ctx: ContextoEfeito) -> list[np.ndarray]:
    cor = ctx.cor
    titulo_camada = str(ctx.opcoes.get("texto", "CADA\nCASO")).upper()

    # Pré-renderiza camada de Texto e camada de Interface (limpas, reutilizadas)
    pw, ph = 720, 1280
    # Camada 3: Texto
    txt_img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt_img)
    f_big = fonte("black", 116)
    y_t = 220
    for idx_l, linha in enumerate(titulo_camada.split("\n")):
        td.text((64, y_t), linha, font=f_big, fill=(*cor, 255) if idx_l % 2 else (*COR_CREME, 255))
        y_t += 126
    cam_texto = _criar_plano_vidro(pw, ph, "Texto", cor, np.array(txt_img, dtype=np.uint8), fundo_opacidade=12)

    # Camada 4: Interface (player / timeline minimalista)
    ui_img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    ud = ImageDraw.Draw(ui_img)
    # Barra de player limpa na metade inferior
    ud.rounded_rectangle([60, ph - 260, pw - 60, ph - 110], radius=24,
                         fill=(12, 22, 38, 190), outline=(*cor, 180), width=2)
    ud.polygon([(115, ph - 205), (115, ph - 165), (152, ph - 185)], fill=(*cor, 255))
    ud.rounded_rectangle([185, ph - 190, pw - 100, ph - 180], radius=5, fill=(255, 255, 255, 70))
    ud.rounded_rectangle([185, ph - 190, int(pw * 0.62), ph - 180], radius=5, fill=(*cor, 255))
    ud.ellipse([int(pw * 0.62) - 12, ph - 197, int(pw * 0.62) + 12, ph - 173], fill=(*COR_CREME, 255))
    cam_ui = _criar_plano_vidro(pw, ph, "Interface", cor, np.array(ui_img, dtype=np.uint8), fundo_opacidade=10)

    fundo_base = np.full((H, W, 3), COR_ESCURO, dtype=np.uint8)
    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        # Abre para 3D (0..0.28), flutua em 3D (0.28..0.74), remonta para 2D (0.74..1.0)
        if t < 0.28:
            p = ease_out_cubic(t / 0.28)
        elif t > 0.74:
            p = 1.0 - ease_in_out_cubic((t - 0.74) / 0.26)
        else:
            p = 1.0

        drift = math.sin(t * math.pi * 2.0) * 4.5 * p
        rot_y = -34.0 * p + drift
        rot_x = 10.0 * p
        sep = 165.0 * p  # distância entre camadas em Z e deslocamento X

        fr = ctx.frames[i]
        alfa = ctx.mascara(i)

        if p <= 0.01:
            out.append(fr)
            continue

        # Fundo escuro cinematográfico com leve mistura do frame na entrada/saída
        canvas = (
            fundo_base.astype(np.float32) * min(1.0, p * 1.4)
            + fr.astype(np.float32) * max(0.0, 1.0 - p * 1.4)
        ).astype(np.uint8)

        # Camada 1: Cenário (fundo escurecido)
        cen_small = cv2.resize(cv2.GaussianBlur(fr, (0, 0), 7), (pw, ph), interpolation=cv2.INTER_AREA)
        cen_rgba = np.dstack([cen_small, np.full((ph, pw), 235, dtype=np.uint8)])
        cam_cenario = _criar_plano_vidro(pw, ph, "Cenário", cor, cen_rgba, fundo_opacidade=0)

        # Camada 2: Pessoa (recorte RVM real!)
        pes_small = cv2.resize(fr, (pw, ph), interpolation=cv2.INTER_AREA)
        alf_small = cv2.resize(alfa, (pw, ph), interpolation=cv2.INTER_AREA)
        pes_rgba = np.dstack([pes_small, np.clip(alf_small * 255.0, 0, 255).astype(np.uint8)])
        cam_pessoa = _criar_plano_vidro(pw, ph, "Pessoa", cor, pes_rgba, fundo_opacidade=8)

        camadas = [
            (cam_cenario, -1.5, 0.92),
            (cam_pessoa, -0.5, 1.0),
            (cam_texto, 0.5, 0.95),
            (cam_ui, 1.5, 0.92),
        ]

        # Projeta de trás pra frente
        for img_c, idx_z, op in camadas:
            dx = idx_z * sep * 0.92
            dy = idx_z * 26.0 * p
            cz = 240.0 * p - idx_z * sep * 0.75
            pts = projetar_card_3d(pw * lerp(1.5, 0.96, p), ph * lerp(1.5, 0.96, p),
                                   dx, dy, cz, rot_x=rot_x, rot_y=rot_y, focal=1500.0)
            warpar_perspectiva_rgba(canvas, img_c, pts, opacidade=op * clamp01(p * 1.6))

        out.append(canvas)

    return out


# ---------------------------------------------------------------------------
# 09 · Órbita Dupla 3D (cards girando atrás e na frente do ator recortado)
# ---------------------------------------------------------------------------

def ef_orbita_dupla(ctx: ContextoEfeito) -> list[np.ndarray]:
    card_w, card_h = 260, 380
    deck = ctx.deck(card_w, card_h)
    n_cards = 8  # 4 em cada anel
    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        env = envelope(t, 0.14, 0.14)
        ang_base = t * math.pi * 2.15  # pouco mais de 1 volta completa

        fr = ctx.frames[i]
        alfa = ctx.mascara(i)
        # Fundo levemente escurecido para os cards destacarem
        canvas = np.clip(fr.astype(np.float32) * (1.0 - 0.42 * env), 0, 255).astype(np.uint8)

        atras: list[tuple[float, np.ndarray, np.ndarray, float]] = []
        frente: list[tuple[float, np.ndarray, np.ndarray, float]] = []

        for k in range(n_cards):
            anel = k % 2  # 0 = anel inclinado p/ direita; 1 = inclinado p/ esquerda
            sentido = 1.0 if anel == 0 else -0.88
            theta = sentido * ang_base + (k // 2) * (math.pi / 2.0) + anel * 0.4
            rx_orb = (430.0 if anel == 0 else 480.0) * ease_out_cubic(min(t / 0.22, 1.0))
            rz_orb = 460.0
            cx = math.cos(theta) * rx_orb
            cz = math.sin(theta) * rz_orb
            # Inclinação suave ao redor do tronco/ombros (y deslocado p/ baixo p/ não cobrir os olhos)
            inclinacao = 0.30 if anel == 0 else -0.26
            cy = 180.0 + cx * inclinacao + cz * 0.14

            rot_y = -math.degrees(math.atan2(cx, 900.0)) * 0.8
            pts = projetar_card_3d(card_w, card_h, cx, cy, -cz + 180.0,
                                   rot_x=4.0, rot_y=rot_y, focal=1300.0)
            card = deck[k % len(deck)]
            op = env * lerp(0.58, 0.98, (cz / rz_orb + 1.0) * 0.5)
            item = (cz, card, pts, op)
            if cz < 0:
                atras.append(item)
            else:
                frente.append(item)

        # Renderiza cards atrás do ator (do mais longe pro mais perto)
        for _, card, pts, op in sorted(atras, key=lambda x: x[0]):
            warpar_perspectiva_rgba(canvas, card, pts, opacidade=op)

        # Ator recortado no centro
        canvas = comp_alfa(canvas, fr, alfa)

        # Renderiza cards na frente do ator
        for _, card, pts, op in sorted(frente, key=lambda x: x[0]):
            warpar_perspectiva_rgba(canvas, card, pts, opacidade=op)

        out.append(canvas)

    return out


# ---------------------------------------------------------------------------
# 10 · Dolly Zoom (Efeito Vertigo real separando fundo e ator via RVM)
# ---------------------------------------------------------------------------

def ef_dolly_zoom(ctx: ContextoEfeito) -> list[np.ndarray]:
    fundo_placa = ctx.fundo_limpo()
    vinheta = mascara_vinheta(H, W, forca=0.48)
    out: list[np.ndarray] = []
    n = ctx.total

    for i in range(n):
        t = i / max(n - 1, 1)
        # Puxada forte até 62% do clipe, depois retorno elástico suave
        if t < 0.62:
            p = ease_in_out_cubic(t / 0.62)
        else:
            p = 1.0 - ease_in_out_cubic((t - 0.62) / 0.38)

        fr = ctx.frames[i]
        alfa = ctx.mascara(i)

        # Fundo expande bastante (1.0 -> 1.72) com desfoque progressivo de profundidade
        z_bg = lerp(1.0, 1.72, p)
        bw = int(round(W / z_bg))
        bh = int(round(H / z_bg))
        x0 = (W - bw) // 2
        y0 = max(0, int(round((H - bh) * 0.44)))
        bg_crop = cv2.resize(fundo_placa[y0:y0 + bh, x0:x0 + bw], (W, H), interpolation=cv2.INTER_LINEAR)
        if p > 0.05:
            sigma = 1.5 + 8.0 * p
            bg_crop = cv2.GaussianBlur(bg_crop, (0, 0), sigma)
        # Grade dramática sutil no fundo durante o pico do Vertigo
        bg_crop = np.clip(bg_crop.astype(np.float32) * (1.0 - 0.24 * p) * (1.0 - p + p * vinheta), 0, 255).astype(np.uint8)

        # Ator faz micro contra-zoom (1.03 -> 0.94) para acentuar a sensação ótica de Vertigo
        z_fg = lerp(1.0, 0.94, p)
        fw, fh = int(round(W * z_fg)), int(round(H * z_fg))
        fg_s = cv2.resize(fr, (fw, fh), interpolation=cv2.INTER_LINEAR)
        al_s = cv2.resize(alfa, (fw, fh), interpolation=cv2.INTER_LINEAR)
        rgba_fg = np.dstack([fg_s, np.clip(al_s * 255.0, 0, 255).astype(np.uint8)])

        canvas = bg_crop
        comp_rgba(canvas, rgba_fg, (W - fw) // 2, H - fh, opacidade=1.0)
        out.append(canvas)

    return out


EFEITOS_GRUPO2 = {
    "corte-de-lamina": ef_corte_de_lamina,
    "mergulho-na-letra": ef_mergulho_na_letra,
    "camadas-explodidas": ef_camadas_explodidas,
    "orbita-dupla": ef_orbita_dupla,
    "dolly-zoom": ef_dolly_zoom,
}
