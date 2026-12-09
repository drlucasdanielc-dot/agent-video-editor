"""Motor compartilhado: recorte RVM, color grade cinematográfico, tipografia, easing e composição RGBA."""

from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Sequence

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30

# Identidade visual Dr. Lucas Daniel
COR_MARINHO = (13, 31, 56)       # #0d1f38
COR_VERDE = (61, 180, 137)       # #3db489
COR_VERDE_CLARO = (106, 224, 179)
COR_CREME = (244, 239, 229)      # #f4efe5
COR_ESCURO = (8, 12, 20)
COR_BRANCO = (255, 255, 255)

RAIZ = Path(__file__).resolve().parents[2]
RVM_MODELO = RAIZ / "biblioteca" / "modelos" / "rvm_mobilenetv3_fp32.onnx"
MARCA_DIR = RAIZ / "biblioteca" / "marca"


# ---------------------------------------------------------------------------
# Easing
# ---------------------------------------------------------------------------

def clamp01(t: float) -> float:
    return 0.0 if t <= 0.0 else (1.0 if t >= 1.0 else float(t))


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_cubic(t: float) -> float:
    t = clamp01(t)
    return t ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def ease_out_expo(t: float) -> float:
    t = clamp01(t)
    return 1.0 if t >= 1.0 else 1.0 - 2.0 ** (-10.0 * t)


def ease_in_expo(t: float) -> float:
    t = clamp01(t)
    return 0.0 if t <= 0.0 else 2.0 ** (10.0 * t - 10.0)


def ease_out_back(t: float, s: float = 1.45) -> float:
    t = clamp01(t)
    c3 = s + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + s * ((t - 1.0) ** 2)


def envelope(t: float, fade_in: float = 0.14, fade_out: float = 0.14) -> float:
    """Curva suave 0 -> 1 -> 0 ao longo do efeito."""
    t = clamp01(t)
    if t < fade_in and fade_in > 0:
        return ease_out_cubic(t / fade_in)
    if t > 1.0 - fade_out and fade_out > 0:
        return ease_out_cubic((1.0 - t) / fade_out)
    return 1.0


# ---------------------------------------------------------------------------
# Cores e Fontes
# ---------------------------------------------------------------------------

def hex_para_rgb(cor: str | tuple[int, int, int]) -> tuple[int, int, int]:
    if isinstance(cor, tuple):
        return cor[:3]
    s = cor.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}

FONT_CANDIDATOS = {
    "bold": [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/bahnschrift.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
    ],
    "black": [
        "C:/Windows/Fonts/ariblk.ttf",
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ],
    "regular": [
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibri.ttf",
    ],
    "hand": [
        "C:/Windows/Fonts/segoesc.ttf",
        "C:/Windows/Fonts/inkfree.ttf",
        "C:/Windows/Fonts/mvboli.ttf",
        "C:/Windows/Fonts/segoepr.ttf",
        "C:/Windows/Fonts/segoeuii.ttf",
    ],
    "serif": [
        "C:/Windows/Fonts/georgiab.ttf",
        "C:/Windows/Fonts/georgia.ttf",
        "C:/Windows/Fonts/timesbd.ttf",
    ],
    "mono": [
        "C:/Windows/Fonts/consolab.ttf",
        "C:/Windows/Fonts/consola.ttf",
        "C:/Windows/Fonts/lucon.ttf",
        "C:/Windows/Fonts/courbd.ttf",
    ],
}


def fonte(estilo: str, tamanho: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    chave = (estilo, int(tamanho))
    if chave in _FONT_CACHE:
        return _FONT_CACHE[chave]
    for cand in FONT_CANDIDATOS.get(estilo, FONT_CANDIDATOS["bold"]):
        p = Path(cand)
        if p.exists():
            try:
                f = ImageFont.truetype(str(p), int(tamanho))
                _FONT_CACHE[chave] = f
                return f
            except OSError:
                continue
    f = ImageFont.load_default()
    _FONT_CACHE[chave] = f
    return f


# ---------------------------------------------------------------------------
# Color Grade cinematográfico (estilo @beniimedia)
# ---------------------------------------------------------------------------

_VINHETA_CACHE: dict[tuple[int, int, float], np.ndarray] = {}


def mascara_vinheta(h: int, w: int, forca: float = 0.35) -> np.ndarray:
    chave = (h, w, round(forca, 2))
    if chave not in _VINHETA_CACHE:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        dx = (xx - w * 0.5) / (w * 0.62)
        dy = (yy - h * 0.46) / (h * 0.56)
        r2 = dx * dx + dy * dy
        v = np.clip(1.0 - forca * np.clip(r2 - 0.18, 0.0, 2.0), 0.35, 1.0)
        _VINHETA_CACHE[chave] = v[..., None].astype(np.float32)
    return _VINHETA_CACHE[chave]


_GRADE_LUT_CACHE: dict[float, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}


def _luts_grade_cinema(intensidade: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    chave = round(intensidade, 2)
    if chave not in _GRADE_LUT_CACHE:
        x = np.linspace(0.0, 1.0, 256, dtype=np.float32)
        y = np.clip((x - 0.02) / 0.96, 0.0, 1.0)
        y = np.power(y, 0.93)
        s = y * y * (3.0 - 2.0 * y)
        y = np.clip(y + 0.38 * (s - y), 0.0, 1.0)
        # Aquecimento nas altas/pele e sombras ligeiramente frias por canal
        r = np.clip(y * (0.96 * (1.0 - y) + 1.045 * y), 0.0, 1.0)
        g = np.clip(y * (0.99 * (1.0 - y) + 1.005 * y), 0.0, 1.0)
        b = np.clip(y * (1.05 * (1.0 - y) + 0.940 * y), 0.0, 1.0)
        if intensidade < 1.0:
            r = x * (1.0 - intensidade) + r * intensidade
            g = x * (1.0 - intensidade) + g * intensidade
            b = x * (1.0 - intensidade) + b * intensidade
        _GRADE_LUT_CACHE[chave] = (
            np.clip(r * 255.0 + 0.5, 0, 255).astype(np.uint8),
            np.clip(g * 255.0 + 0.5, 0, 255).astype(np.uint8),
            np.clip(b * 255.0 + 0.5, 0, 255).astype(np.uint8),
        )
    return _GRADE_LUT_CACHE[chave]


def grade_cinema(rgb: np.ndarray, intensidade: float = 1.0, vinheta: float = 0.28) -> np.ndarray:
    """Grade cinematográfica rápida via LUT: pretos ricos, pele quente, contraste S-curve e vinheta suave."""
    lr, lg, lb = _luts_grade_cinema(intensidade)
    out = np.empty_like(rgb)
    out[..., 0] = cv2.LUT(rgb[..., 0], lr)
    out[..., 1] = cv2.LUT(rgb[..., 1], lg)
    out[..., 2] = cv2.LUT(rgb[..., 2], lb)
    if vinheta > 0:
        v = mascara_vinheta(rgb.shape[0], rgb.shape[1], vinheta)
        v_u16 = (v * 256.0).astype(np.uint16)
        out = ((out.astype(np.uint16) * v_u16) >> 8).astype(np.uint8)
    return out


# ---------------------------------------------------------------------------
# Recorte RVM (Robust Video Matting)
# ---------------------------------------------------------------------------

class RecorteRVM:
    """Wrapper com estado recorrente do RVM (biblioteca/modelos/rvm_mobilenetv3_fp32.onnx)."""

    def __init__(self, altura_ref: int = H):
        import onnxruntime as ort

        if not RVM_MODELO.exists():
            raise SystemExit(f"Modelo RVM não encontrado em {RVM_MODELO}")
        self.sessao = ort.InferenceSession(str(RVM_MODELO), providers=["CPUExecutionProvider"])
        self.razao = np.array([min(512.0 / max(altura_ref, 1), 1.0)], np.float32)
        self.zerar()

    def zerar(self) -> None:
        self.memoria = [np.zeros((1, 1, 1, 1), np.float32)] * 4

    def mascarar(self, rgb: np.ndarray) -> np.ndarray:
        """Retorna máscara alfa float32 [0..1] no mesmo tamanho (H, W) do frame RGB."""
        x = rgb.astype(np.float32) / 255.0
        inp = x.transpose(2, 0, 1)[None]
        out = self.sessao.run(
            ["pha", "r1o", "r2o", "r3o", "r4o"],
            {
                "src": inp,
                "r1i": self.memoria[0],
                "r2i": self.memoria[1],
                "r3i": self.memoria[2],
                "r4i": self.memoria[3],
                "downsample_ratio": self.razao,
            },
        )
        self.memoria = out[1:]
        pha = np.clip((out[0][0, 0] - 0.06) / 0.88, 0.0, 1.0).astype(np.float32)
        return pha


# ---------------------------------------------------------------------------
# Leitura de vídeo e utilitários de composição
# ---------------------------------------------------------------------------

def ler_trecho_rgb(video: Path, inicio: float, duracao: float, w: int = W, h: int = H, fps: int = FPS) -> list[np.ndarray]:
    """Extrai frames RGB (H, W, 3) uint8 de um vídeo via ffmpeg."""
    cmd = [
        "ffmpeg", "-v", "error",
        "-ss", f"{max(inicio, 0.0):.4f}",
        "-i", str(video),
        "-t", f"{duracao:.4f}",
        "-an",
        "-vf", f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    frames: list[np.ndarray] = []
    tam = w * h * 3
    assert proc.stdout is not None
    while True:
        buf = proc.stdout.read(tam)
        if len(buf) < tam:
            break
        frames.append(np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy())
    proc.wait()
    if not frames:
        raise RuntimeError(f"Não consegui ler frames de {video} em {inicio:.2f}s (+{duracao:.2f}s)")
    return frames


def extrair_mascaras(frames: list[np.ndarray], aquecimento: list[np.ndarray] | None = None) -> list[np.ndarray]:
    """Roda o RVM com aquecimento prévio opcional para estabilizar bordas de cabelo/ombros."""
    h = frames[0].shape[0]
    rvm = RecorteRVM(altura_ref=h)
    if aquecimento:
        for fr in aquecimento:
            rvm.mascarar(fr)
    return [rvm.mascarar(fr) for fr in frames]


def extrair_fundo_limpo(frame: np.ndarray, alfa: np.ndarray) -> np.ndarray:
    """Cria uma placa de fundo sem o ator (inpainting rápido em meia resolução + blur suave)."""
    h, w = frame.shape[:2]
    sw, sh = w // 3, h // 3
    peq = cv2.resize(frame, (sw, sh), interpolation=cv2.INTER_AREA)
    m = cv2.resize((alfa > 0.15).astype(np.uint8) * 255, (sw, sh), interpolation=cv2.INTER_NEAREST)
    m = cv2.dilate(m, np.ones((11, 11), np.uint8))
    inp = cv2.inpaint(cv2.cvtColor(peq, cv2.COLOR_RGB2BGR), m, 9, cv2.INPAINT_TELEA)
    inp = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB)
    inp = cv2.GaussianBlur(inp, (0, 0), 2.5)
    return cv2.resize(inp, (w, h), interpolation=cv2.INTER_CUBIC)


def comp_alfa(fundo: np.ndarray, frente: np.ndarray, alfa: np.ndarray) -> np.ndarray:
    """Composição RGB com máscara alfa float32 (H, W) ou (H, W, 1)."""
    a = alfa[..., None] if alfa.ndim == 2 else alfa
    out = frente.astype(np.float32) * a + fundo.astype(np.float32) * (1.0 - a)
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def comp_rgba(base_rgb: np.ndarray, overlay_rgba: np.ndarray, x: int = 0, y: int = 0, opacidade: float = 1.0) -> np.ndarray:
    """Cola uma imagem RGBA sobre um canvas RGB (clipping seguro nas bordas)."""
    if opacidade <= 0.001:
        return base_rgb
    bh, bw = base_rgb.shape[:2]
    oh, ow = overlay_rgba.shape[:2]
    x0, y0 = max(x, 0), max(y, 0)
    x1, y1 = min(x + ow, bw), min(y + oh, bh)
    if x1 <= x0 or y1 <= y0:
        return base_rgb
    sx0, sy0 = x0 - x, y0 - y
    sx1, sy1 = sx0 + (x1 - x0), sy0 + (y1 - y0)
    patch = overlay_rgba[sy0:sy1, sx0:sx1]
    a = (patch[..., 3:4].astype(np.float32) / 255.0) * float(opacidade)
    dst = base_rgb[y0:y1, x0:x1].astype(np.float32)
    src = patch[..., :3].astype(np.float32)
    base_rgb[y0:y1, x0:x1] = np.clip(src * a + dst * (1.0 - a) + 0.5, 0, 255).astype(np.uint8)
    return base_rgb


def card_arredondado(rgb: np.ndarray, largura: int, altura: int, raio: int = 24,
                     borda_cor: tuple[int, int, int, int] = (255, 255, 255, 70), borda_px: int = 2,
                     etiqueta: str | None = None) -> np.ndarray:
    """Transforma um frame/imagem RGB em card RGBA com cantos arredondados, borda sutil e rótulo opcional."""
    img = Image.fromarray(rgb).convert("RGBA")
    # Cover crop proporcional
    iw, ih = img.size
    escala = max(largura / iw, altura / ih)
    nw, nh = max(int(round(iw * escala)), largura), max(int(round(ih * escala)), altura)
    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
    cx, cy = (nw - largura) // 2, (nh - altura) // 2
    img = img.crop((cx, cy, cx + largura, cy + altura))

    if etiqueta:
        draw = ImageDraw.Draw(img)
        # Gradiente escuro na base para legibilidade
        grad = Image.new("RGBA", (largura, altura // 3), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        gh = grad.size[1]
        for yy in range(gh):
            al = int(200 * (yy / max(gh - 1, 1)) ** 1.4)
            gd.line([(0, yy), (largura, yy)], fill=(8, 16, 30, al))
        img.alpha_composite(grad, (0, altura - gh))
        f = fonte("bold", max(18, largura // 12))
        draw = ImageDraw.Draw(img)
        bbox = draw.textbbox((0, 0), etiqueta, font=f)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(((largura - tw) // 2, altura - th - 16), etiqueta, font=f, fill=(244, 239, 229, 240))

    mask = Image.new("L", (largura, altura), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, largura - 1, altura - 1], radius=raio, fill=255)
    img.putalpha(mask)

    if borda_px > 0 and borda_cor[3] > 0:
        borda = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
        bd = ImageDraw.Draw(borda)
        bd.rounded_rectangle([borda_px // 2, borda_px // 2, largura - 1 - borda_px // 2, altura - 1 - borda_px // 2],
                             radius=raio, outline=borda_cor, width=borda_px)
        img = Image.alpha_composite(img, borda)

    return np.array(img, dtype=np.uint8)


def criar_card_editorial(titulo: str, subtitulo: str, largura: int, altura: int,
                         cor_destaque: tuple[int, int, int] = COR_VERDE, numero: str | None = None) -> np.ndarray:
    """Cria um card editorial elegante da marca Dr. Lucas (para complementar o deck de cards)."""
    img = Image.new("RGBA", (largura, altura), (*COR_MARINHO, 255))
    draw = ImageDraw.Draw(img)
    # Brilho radial sutil no topo
    glow = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-largura // 3, -altura // 5, largura + largura // 3, altura // 2],
               fill=(*cor_destaque, 46))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=largura // 5))
    img = Image.alpha_composite(img, glow)
    draw = ImageDraw.Draw(img)

    # Detalhe de linha editorial no topo
    pad = max(20, largura // 11)
    draw.rectangle([pad, pad, pad + largura // 4, pad + 5], fill=(*cor_destaque, 255))
    if numero:
        fn = fonte("mono", max(18, largura // 10))
        draw.text((largura - pad - 44, pad - 6), numero, font=fn, fill=(*cor_destaque, 220))

    ft = fonte("bold", max(24, largura // 8))
    fs = fonte("regular", max(16, largura // 14))
    y = int(altura * 0.36)
    for linha in titulo.split("\n"):
        draw.text((pad, y), linha, font=ft, fill=(*COR_CREME, 255))
        y += int(largura // 7.2)
    y += 12
    for linha in subtitulo.split("\n"):
        draw.text((pad, y), linha, font=fs, fill=(195, 212, 226, 220))
        y += int(largura // 10.5)

    mask = Image.new("L", (largura, altura), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, largura - 1, altura - 1], radius=24, fill=255)
    img.putalpha(mask)
    borda = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
    ImageDraw.Draw(borda).rounded_rectangle([1, 1, largura - 2, altura - 2], radius=24,
                                            outline=(*cor_destaque, 110), width=2)
    img = Image.alpha_composite(img, borda)
    return np.array(img, dtype=np.uint8)


def carregar_deck_cards(projeto_dir: Path | None, frames_ator: Sequence[np.ndarray],
                        largura: int = 300, altura: int = 440,
                        cor_destaque: tuple[int, int, int] = COR_VERDE) -> list[np.ndarray]:
    """Carrega um deck visual rico misturando imagens do projeto, quadros tratados do ator e cards editoriais."""
    cards: list[np.ndarray] = []

    # 1. Imagens do projeto (se houver)
    if projeto_dir is not None:
        pasta_img = projeto_dir / "apoio" / "imagens-ia"
        if pasta_img.is_dir():
            for arq in sorted(pasta_img.glob("*.png"))[:6]:
                bgr = cv2.imread(str(arq))
                if bgr is not None:
                    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                    cards.append(card_arredondado(rgb, largura, altura, raio=24))

    # 2. Quadros reais do próprio vídeo do Dr. Lucas (com variações de recorte)
    if frames_ator:
        idxs = np.linspace(0, len(frames_ator) - 1, min(4, len(frames_ator)), dtype=int)
        rotulos = ["DIAGNÓSTICO", "PLANEJAMENTO", "AVALIAÇÃO", "CONDUÇÃO"]
        for k, idx in enumerate(idxs):
            fr = grade_cinema(frames_ator[int(idx)], 0.9, 0.25)
            cards.append(card_arredondado(fr, largura, altura, raio=24, etiqueta=rotulos[k % len(rotulos)]))

    # 3. Cards editoriais limpos da marca
    editoriais = [
        ("CADA CASO É\nINDIVIDUAL", "Avaliação clínica real\nantes de decidir", "01"),
        ("BENEFÍCIOS\nE RISCOS", "Conversa honesta\nsem promessas", "02"),
        ("RESPIRAÇÃO\nE FALA", "Função vem junto\ncom a harmonia", "03"),
        ("DIAGNÓSTICO\nPRIMEIRO", "Planejamento 3D\npersonalizado", "04"),
    ]
    for tit, sub, num in editoriais:
        cards.append(criar_card_editorial(tit, sub, largura, altura, cor_destaque=cor_destaque, numero=num))

    return cards


def warpar_perspectiva_rgba(canvas_rgb: np.ndarray, card_rgba: np.ndarray,
                            dst_pts: np.ndarray, opacidade: float = 1.0) -> np.ndarray:
    """Projeta um card RGBA em 4 pontos arbitrários (perspectiva 3D) sobre o canvas RGB."""
    if opacidade <= 0.001:
        return canvas_rgb
    ch, cw = card_rgba.shape[:2]
    bh, bw = canvas_rgb.shape[:2]
    src_pts = np.array([[0, 0], [cw - 1, 0], [cw - 1, ch - 1], [0, ch - 1]], dtype=np.float32)
    dst = np.asarray(dst_pts, dtype=np.float32)
    # Bounding box para evitar warp na tela inteira quando o card é pequeno
    x0 = max(int(math.floor(dst[:, 0].min())) - 2, 0)
    y0 = max(int(math.floor(dst[:, 1].min())) - 2, 0)
    x1 = min(int(math.ceil(dst[:, 0].max())) + 2, bw)
    y1 = min(int(math.ceil(dst[:, 1].max())) + 2, bh)
    if x1 <= x0 or y1 <= y0:
        return canvas_rgb
    dst_local = dst - np.array([x0, y0], dtype=np.float32)
    M = cv2.getPerspectiveTransform(src_pts, dst_local)
    warped = cv2.warpPerspective(
        card_rgba, M, (x1 - x0, y1 - y0),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0),
    )
    return comp_rgba(canvas_rgb, warped, x0, y0, opacidade=opacidade)


def projetar_card_3d(largura_card: float, altura_card: float,
                     cx: float, cy: float, cz: float,
                     rot_x: float = 0.0, rot_y: float = 0.0, rot_z: float = 0.0,
                     focal: float = 1350.0, centro_tela: tuple[float, float] = (W / 2, H / 2)) -> np.ndarray:
    """Calcula os 4 vértices 2D projetados de um plano 3D centrado em (cx, cy, cz)."""
    hw, hh = largura_card / 2.0, altura_card / 2.0
    pts = np.array([[-hw, -hh, 0.0], [hw, -hh, 0.0], [hw, hh, 0.0], [-hw, hh, 0.0]], dtype=np.float64)

    # Rotações Rx, Ry, Rz (em radianos)
    rx, ry, rz = math.radians(rot_x), math.radians(rot_y), math.radians(rot_z)
    Rx = np.array([[1, 0, 0], [0, math.cos(rx), -math.sin(rx)], [0, math.sin(rx), math.cos(rx)]])
    Ry = np.array([[math.cos(ry), 0, math.sin(ry)], [0, 1, 0], [-math.sin(ry), 0, math.cos(ry)]])
    Rz = np.array([[math.cos(rz), -math.sin(rz), 0], [math.sin(rz), math.cos(rz), 0], [0, 0, 1]])
    pts = pts @ (Rz @ Ry @ Rx).T
    pts[:, 0] += cx
    pts[:, 1] += cy
    pts[:, 2] += cz

    z = np.maximum(focal + pts[:, 2], 60.0)
    scale = focal / z
    out = np.zeros((4, 2), dtype=np.float32)
    out[:, 0] = centro_tela[0] + pts[:, 0] * scale
    out[:, 1] = centro_tela[1] + pts[:, 1] * scale
    return out


def desenhar_badge_efeito(rgb: np.ndarray, numero: str, titulo: str,
                          cor: tuple[int, int, int] = COR_VERDE, opacidade: float = 1.0) -> np.ndarray:
    """Desenha um selo editorial discreto no topo/base para o reel demonstrativo."""
    if opacidade <= 0.01:
        return rgb
    h, w = rgb.shape[:2]
    camada = Image.new("RGBA", (w, 220), (0, 0, 0, 0))
    draw = ImageDraw.Draw(camada)
    f_num = fonte("mono", 28)
    f_tit = fonte("bold", 42)
    txt_num = f"· {numero} ·"
    b1 = draw.textbbox((0, 0), txt_num, font=f_num)
    b2 = draw.textbbox((0, 0), titulo.upper(), font=f_tit)
    nw, nh = b1[2] - b1[0], b1[3] - b1[1]
    tw, th = b2[2] - b2[0], b2[3] - b2[1]

    # Pill do número
    px = (w - nw - 34) // 2
    draw.rounded_rectangle([px, 24, px + nw + 34, 24 + nh + 18], radius=18,
                           fill=(8, 16, 30, 215), outline=(*cor, 200), width=2)
    draw.text((px + 17, 31), txt_num, font=f_num, fill=(*cor, 255))

    # Título com sombra suave
    tx = (w - tw) // 2
    ty = 24 + nh + 32
    draw.rounded_rectangle([tx - 28, ty - 10, tx + tw + 28, ty + th + 16], radius=16,
                           fill=(8, 16, 30, 185))
    draw.text((tx, ty), titulo.upper(), font=f_tit, fill=(*COR_CREME, 255))
    return comp_rgba(rgb, np.array(camada, dtype=np.uint8), 0, 110, opacidade=opacidade)


@dataclass
class ContextoEfeito:
    """Dados compartilhados passados para cada efeito."""
    frames: list[np.ndarray]
    mascaras: list[np.ndarray] | None = None
    frames_alt: list[np.ndarray] | None = None  # 2ª cena (para transições como Corte de Lâmina / Antes-Depois)
    projeto_dir: Path | None = None
    cor: tuple[int, int, int] = COR_VERDE
    opcoes: dict = field(default_factory=dict)
    fps: int = FPS
    _fundo_limpo: np.ndarray | None = None
    _deck_cache: dict = field(default_factory=dict)

    @property
    def total(self) -> int:
        return len(self.frames)

    def mascara(self, i: int) -> np.ndarray:
        if self.mascaras is None:
            self.mascaras = extrair_mascaras(self.frames)
        return self.mascaras[i]

    def fundo_limpo(self) -> np.ndarray:
        if self._fundo_limpo is None:
            mid = len(self.frames) // 2
            self._fundo_limpo = extrair_fundo_limpo(self.frames[mid], self.mascara(mid))
        return self._fundo_limpo

    def deck(self, largura: int = 300, altura: int = 440) -> list[np.ndarray]:
        chave = (largura, altura)
        if chave not in self._deck_cache:
            self._deck_cache[chave] = carregar_deck_cards(
                self.projeto_dir, self.frames, largura=largura, altura=altura, cor_destaque=self.cor
            )
        return self._deck_cache[chave]
